"""Frozen, resumable QAOA benchmark on nt409_hard_v1."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter
import traceback

import numpy as np
import psutil

from experiments.hard.encoding import build_dw_up
from experiments.hard.encoding_study import states
from experiments.hard.qaoa_circuits import Evaluator
from src.qaoa_optimizer import RecordingCOBYLA

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / 'data/benchmarks/nt409_hard_v1'
N32 = ROOT / 'data/reference_results/phase7_hard/n32_encoding/protocol.json'
OUTPUT = ROOT / 'data/reference_results/phase7_hard/n33_qaoa'
VARIANTS = ('standard_x', 'valid_dw')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False) as file:
        json.dump(value, file, indent=2, allow_nan=False)
        file.write('\n')
        temporary = file.name
    os.replace(temporary, path)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def frozen_n32():
    protocol = read(N32)
    if protocol['status'] != 'FROZEN' or protocol['choice'] != {'A': 4, 'lam1': 4, 'lam2': 8}:
        raise ValueError('N32 penalty protocol is not frozen as expected')
    for name, digest in protocol['sources_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f'N32 frozen source changed: {name}')
    return protocol


def source_hashes():
    return {str(p.relative_to(ROOT)).replace('\\', '/'): sha(p) for folder in ('experiments/hard', 'src')
            for p in sorted((ROOT / folder).glob('*.py'))}


def matrix(cases, candidates):
    small = [c for c in cases if c['level'] in ('L0', 'L1', 'L2')]
    lookup = {c['instance_id']: c for c in small}
    if len(candidates) != 12 or len(small) != 72 or not set(candidates) <= set(lookup):
        raise ValueError('Unexpected N31 benchmark matrix')
    seen, rows = set(), []
    tiers = [(1, candidates, VARIANTS, (1, 2)), (2, [c['instance_id'] for c in small], ('valid_dw',), (2,)),
             (3, [c['instance_id'] for c in small], ('standard_x',), (2,)),
             (4, candidates, VARIANTS, (3,)),
             (5, [c['instance_id'] for c in small], ('valid_dw',), (1,))]
    for tier, ids, variants, depths in tiers:
        for name in ids:
            for variant in variants:
                for p in depths:
                    for seed in range(5):
                        key = (name, variant, p, seed)
                        if key not in seen:
                            rows.append(dict(tier=tier, case=name, variant=variant, p=p, seed=seed))
                            seen.add(key)
    return rows


def freeze():
    n32 = frozen_n32()
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    cases = read(BENCH / 'dataset.json')
    candidates = read(BENCH / 'protocol.json')['qaoa_candidates']
    protocol = dict(status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(),
                    benchmark='nt409_hard_v1', cases=[c['instance_id'] for c in cases],
                    variants=list(VARIANTS), depths=[1, 2, 3], seeds=list(range(5)),
                    matrix=matrix(cases, candidates), blocked_levels=['L3', 'L4'], max_qubits=27,
                    maxiter=200, rhobeg=1., tol=1e-4,
                    initial_point_rule='beta then gamma: [0.3]*p + [0.7]*p; independent of oracle and seed',
                    shots=1024, evaluation_seed_rule='optimization seed + 100000',
                    max_seconds_per_run=3600, memory_cap_gib=4, min_available_gib=4,
                    threads=4, simulator='AerSimulator statevector probabilities',
                    n32_protocol_sha256=sha(N32), penalties=n32['choice'],
                    benchmark_sha256={name: sha(BENCH / name) for name in ('dataset.json', 'labels.json', 'protocol.json')},
                    source_sha256=source_hashes(),
                    package_versions={name: version(name) for name in
                                      ('numpy', 'scipy', 'qiskit', 'qiskit-aer', 'qiskit-optimization', 'psutil')})
    OUTPUT.mkdir(parents=True, exist_ok=False)
    write(OUTPUT / 'protocol.json', protocol)
    write(OUTPUT / 'ledger.json', {})
    return protocol


def checked():
    protocol = read(OUTPUT / 'protocol.json')
    frozen_n32()
    if protocol['status'] != 'FROZEN' or protocol['n32_protocol_sha256'] != sha(N32):
        raise ValueError('Frozen protocol changed')
    if protocol['source_sha256'] != source_hashes():
        raise ValueError('Source changed since freeze')
    for name, digest in protocol['benchmark_sha256'].items():
        if digest != sha(BENCH / name):
            raise ValueError('Benchmark changed')
    return protocol


def classification(case, optimum, parameters, cache):
    """Full N32 classification, cached by input and penalty hash."""
    key = hashlib.sha256((json.dumps(case, sort_keys=True) + json.dumps(parameters, sort_keys=True)
                          + str(optimum)).encode()).hexdigest()
    path = cache / f'{key}.npz'
    if path.exists():
        with np.load(path) as data:
            return {name: data[name] for name in data.files}
    cache.mkdir(parents=True, exist_ok=True)
    energy, domain, feasible, optimal, hosts = [], [], [], [], []
    for ids, base, invalid, neg_g, g2, good, count, _ in states(case):
        energy.append((base + parameters['A'] * invalid + parameters['lam1'] * neg_g
                       + parameters['lam2'] * g2).astype(np.float64))
        domain.append(invalid == 0)
        feasible.append(good)
        optimal.append(good & (count == optimum))
        hosts.append(count.astype(np.uint8))
    data = dict(energy=np.concatenate(energy), domain=np.concatenate(domain),
                feasible=np.concatenate(feasible), optimal=np.concatenate(optimal),
                hosts=np.concatenate(hosts))
    data['ground'] = np.isclose(data['energy'], data['energy'].min(), atol=1e-8, rtol=0)
    with tempfile.NamedTemporaryFile(dir=cache, suffix='.npz', delete=False) as file:
        temporary = file.name
    try:
        np.savez(temporary, **data)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return data


def metrics(probabilities, data):
    if len(probabilities) != len(data['energy']):
        raise ValueError('Classification length mismatch')
    p_domain = float(probabilities[data['domain']].sum())
    p_feasible = float(probabilities[data['feasible']].sum())
    p_opt = float(probabilities[data['optimal']].sum())
    uniform_opt = float(data['optimal'].mean())
    uniform_cond = float(data['optimal'].sum() / data['feasible'].sum())
    return dict(p_domain=p_domain, p_feasible=p_feasible, p_opt=p_opt,
                p_ground=float(probabilities[data['ground']].sum()),
                p_opt_given_feasible=p_opt / p_feasible if p_feasible else 0.,
                amplification_vs_uniform=p_opt / uniform_opt if uniform_opt else None,
                amplification_vs_uniform_feasible=(p_opt / p_feasible / uniform_cond
                                                    if p_feasible and uniform_cond else None))


def run_one(row, case, label, protocol, cache):
    started = perf_counter()
    report = dict(**row, status='running', history=[])
    process = psutil.Process()
    baseline = process.memory_info().rss

    def guard():
        if psutil.virtual_memory().available < protocol['min_available_gib'] * 2**30:
            raise MemoryError('Available RAM below 4 GiB')
        if process.memory_info().rss > protocol['memory_cap_gib'] * 2**30:
            raise MemoryError('Process RSS above 4 GiB')
        if perf_counter() - started > protocol['max_seconds_per_run']:
            raise TimeoutError('Run time limit reached')

    try:
        guard()
        bundle = build_dw_up(case, **protocol['penalties'])
        data = classification(case, label['milp_hosts'], protocol['penalties'], cache)
        evaluator = Evaluator(bundle, row['p'], row['variant'], protocol['threads'])
        report.update(qubits=evaluator.nbits, depth=evaluator.depth, gate_counts=evaluator.gates,
                      scaling=evaluator.scaling, simulator=protocol['simulator'])
        point = [0.3] * row['p'] + [0.7] * row['p']
        def objective(angles):
            guard()
            tick = perf_counter()
            probabilities = evaluator.probabilities(angles)
            value = float(probabilities @ data['energy'])
            report['history'].append(dict(eval=len(report['history']) + 1, energy=value,
                                          seconds=perf_counter() - tick))
            guard()
            return (value - evaluator.offset) / evaluator.scaling['scale']
        optimizer = RecordingCOBYLA(protocol['maxiter'], protocol['rhobeg'], protocol['tol'])
        answer = optimizer(objective, point)
        guard()
        probabilities = evaluator.probabilities(answer.x)
        report.update(metrics(probabilities, data))
        sampled = np.random.default_rng((row['seed'] + 100000) % 2**32).choice(
            probabilities.size, size=protocol['shots'], p=probabilities)
        best = int(sampled[np.argmin(data['energy'][sampled])])
        feasible_shots = sampled[data['feasible'][sampled]]
        bits = (best >> np.arange(evaluator.nbits)) & 1
        from experiments.hard.encoding import decode
        decoded = decode(bundle, bits)
        report.update(status='done', point=answer.x.tolist(), nfev=optimizer.stop['nfev'],
                      shot_index=best, placement=decoded['placement'],
                      hosts=decoded['objective'], feasible=decoded['feasible'],
                      optimal=bool(data['optimal'][best]), milp_hosts=label['milp_hosts'],
                      best_shot_hosts=int(data['hosts'][feasible_shots].min()) if feasible_shots.size else None,
                      energy=float(data['energy'][best]),
                      optimizer_stop=optimizer.stop)
    except (Exception, KeyboardInterrupt) as error:
        report.update(status='failed', error=f'{type(error).__name__}: {error}', traceback=traceback.format_exc())
    report.update(time_s=perf_counter() - started,
                  peak_rss_mb=max(baseline, getattr(process.memory_info(), 'peak_wset', process.memory_info().rss)) / 2**20,
                  nfev=len(report['history']))
    return report


def path_for(row, root=None):
    root = OUTPUT if root is None else root
    return root / 'runs' / row['case'] / f"{row['variant']}_p{row['p']}_s{row['seed']}.json"


def run(max_minutes=None, tier=5):
    protocol = checked()
    lock = OUTPUT / 'run.lock'
    if lock.exists():
        old = read(lock)
        if old.get('pid') and psutil.pid_exists(old['pid']) and old['pid'] != os.getpid():
            raise RuntimeError('Campaign already running')
        lock.unlink()
    write(lock, {'pid': os.getpid(), 'utc': datetime.now(timezone.utc).isoformat()})
    cases = {c['instance_id']: c for c in read(BENCH / 'dataset.json')}
    labels = read(BENCH / 'labels.json')['test']
    ledger = read(OUTPUT / 'ledger.json')
    deadline = perf_counter() + max_minutes * 60 if max_minutes is not None else float('inf')
    try:
        for row in protocol['matrix']:
            if row['tier'] > tier or perf_counter() >= deadline:
                break
            path = path_for(row)
            previous = read(path) if path.exists() else None
            if previous and (previous['status'] == 'done' or previous.get('attempt', 1) >= 2):
                continue
            if psutil.virtual_memory().available < protocol['min_available_gib'] * 2**30:
                print('Available RAM below 4 GiB; stopped cleanly')
                break
            report = run_one(row, cases[row['case']], labels[row['case']], protocol, OUTPUT / 'classification')
            report['attempt'] = previous.get('attempt', 1) + 1 if previous else 1
            if previous:
                report['previous_failure'] = {k: previous.get(k) for k in ('error', 'time_s', 'attempt')}
            write(path, report)
            ledger[str(path.relative_to(OUTPUT))] = {'status': report['status'], 'attempt': report['attempt'],
                                                      'sha256': sha(path)}
            write(OUTPUT / 'ledger.json', ledger)
            print(f"tier {row['tier']} {row['case']} {row['variant']} p{row['p']} s{row['seed']}: {report['status']} {report['time_s']:.1f}s", flush=True)
    finally:
        lock.unlink(missing_ok=True)


def status():
    protocol = checked()
    for tier in range(1, 6):
        rows = [r for r in protocol['matrix'] if r['tier'] == tier]
        reports = [read(path_for(r)) if path_for(r).exists() else None for r in rows]
        done = sum(r is not None and r['status'] == 'done' for r in reports)
        failed = sum(r is not None and r['status'] == 'failed' for r in reports)
        measured = [r['time_s'] for r in reports if r is not None]
        eta = (len(rows) - done - failed) * np.mean(measured) / 3600 if measured else None
        print(f'tier {tier}: done={done} failed={failed} pending={len(rows)-done-failed} eta_h={eta}')


def summarize():
    protocol = checked()
    cases = {c['instance_id']: c for c in read(BENCH / 'dataset.json')}
    labels = read(BENCH / 'labels.json')['test']
    fields = ('instance_id level rho_target correlation trap policy p seed hosts feasible milp_hosts gap optimal '
              'best_shot_hosts p_feasible p_opt p_opt_given_feasible amplification_vs_uniform '
              'amplification_vs_uniform_feasible nfev time_s peak_rss_mb qubits status').split()
    rows = []
    for item in protocol['matrix']:
        case = cases[item['case']]
        report = read(path_for(item)) if path_for(item).exists() else {'status': 'pending'}
        hosts = report.get('hosts')
        rows.append(dict(instance_id=item['case'], level=case['level'], rho_target=case['rho_target'],
                         correlation=case['correlation'], trap=labels[item['case']]['trap'],
                         policy='qaoa_' + item['variant'], p=item['p'], seed=item['seed'],
                         hosts=hosts, feasible=report.get('feasible'), milp_hosts=labels[item['case']]['milp_hosts'],
                         gap=hosts - labels[item['case']]['milp_hosts'] if hosts is not None else None,
                         **{name: report.get(name) for name in fields[12:] if name != 'status'},
                         status=report['status']))
    for case in cases.values():
        if case['level'] in ('L3', 'L4'):
            for variant in VARIANTS:
                for p in (1, 2, 3):
                    for seed in range(5):
                        rows.append(dict(instance_id=case['instance_id'], level=case['level'],
                                         rho_target=case['rho_target'], correlation=case['correlation'],
                                         trap=labels[case['instance_id']]['trap'], policy='qaoa_' + variant,
                                         p=p, seed=seed, milp_hosts=labels[case['instance_id']]['milp_hosts'],
                                         qubits=(len(case['tasks']) * (len(case['hosts']) - 1) + len(case['hosts'])),
                                         status='BLOCKED'))
    with (OUTPUT / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows([{key: row.get(key) for key in fields} for row in rows])
    counts = {status: sum(row['status'] == status for row in rows) for status in ('done', 'failed', 'pending', 'BLOCKED')}
    write(OUTPUT / 'summary.json', {'counts': counts, 'total': len(rows)})
    files = [p for p in OUTPUT.rglob('*') if p.is_file() and p.name != 'manifest.json']
    write(OUTPUT / 'manifest.json', {'files_sha256': {str(p.relative_to(OUTPUT)).replace('\\', '/'): sha(p)
                                                    for p in sorted(files)}})
    print(counts)


def pilot():
    protocol = checked()
    cases = {c['instance_id']: c for c in read(BENCH / 'dataset.json')}
    labels = read(BENCH / 'labels.json')['test']
    selected = []
    for level in ('L0', 'L1', 'L2'):
        candidate = next(r['case'] for r in protocol['matrix'] if r['tier'] == 1 and cases[r['case']]['level'] == level)
        for variant in VARIANTS:
            for p in (1, 2):
                selected.append(dict(tier=1, case=candidate, variant=variant, p=p, seed=0))
    with tempfile.TemporaryDirectory(prefix='n33_pilot_') as folder:
        cache = Path(folder) / 'classification'
        reports = [run_one(r, cases[r['case']], labels[r['case']], protocol, cache) for r in selected]
        for r in reports:
            r['seconds_per_energy_evaluation'] = (sum(h['seconds'] for h in r['history']) / len(r['history'])
                                                  if r['history'] else None)
        estimates = {}
        for tier in range(1, 6):
            durations = []
            for item in protocol['matrix']:
                if item['tier'] != tier:
                    continue
                matched = [r for r in reports if r['variant'] == item['variant'] and r['p'] == item['p']
                           and cases[r['case']]['level'] == cases[item['case']]['level']]
                if not matched:
                    matched = [r for r in reports if r['variant'] == item['variant']
                               and cases[r['case']]['level'] == cases[item['case']]['level']]
                durations.append(np.mean([r['time_s'] for r in matched]) if matched else 0)
            estimates[str(tier)] = {'runs': len(durations), 'seconds': float(sum(durations)),
                                    'hours': float(sum(durations) / 3600)}
        result = {'simulator': protocol['simulator'], 'runs': reports, 'tier_eta': estimates}
        write(Path(folder) / 'pilot.json', result)
        destination = ROOT / 'tasks/n33_pilot.json'
        write(destination, result)
        print(f'pilot: {destination}')
        for tier, estimate in estimates.items():
            print(f"tier {tier}: {estimate['runs']} runs, {estimate['hours']:.2f} h")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('freeze', 'pilot', 'run', 'status', 'summarize'))
    parser.add_argument('--max-minutes', type=float)
    parser.add_argument('--tier', type=int, default=5)
    args = parser.parse_args()
    if args.command == 'freeze':
        freeze()
    elif args.command == 'pilot':
        pilot()
    elif args.command == 'run':
        run(args.max_minutes, args.tier)
    elif args.command == 'status':
        status()
    else:
        summarize()


if __name__ == '__main__':
    main()
