"""Frozen and resumable N36 domain-wall QAOA campaign."""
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

from experiments.hard2.qaoa_transfer import (BlockedMemory, DomainEvaluator, choose_angles,
                                              decision, optimize, PENALTIES)

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / 'data/benchmarks/nt409_hard_v2'
BENCH_V1 = ROOT / 'data/benchmarks/nt409_hard_v1'
OUTPUT = ROOT / 'data/reference_results/phase7_hard/n36_qaoa'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False) as file:
        json.dump(value, file, indent=2, allow_nan=False)
        file.write('\n')
        temporary = file.name
    os.replace(temporary, path)


def hashes(paths):
    return {str(p.relative_to(ROOT)).replace('\\', '/'): sha(p) for p in paths}


def source_hashes():
    return hashes(p for folder in ('experiments/hard2', 'experiments/hard', 'src')
                  for p in sorted((ROOT / folder).glob('*.py')))


def matrix(cases):
    # Priority order for one overnight budget (~7 h, pilot 2026-12-08): the primary
    # hypothesis config first, then cheap transfer runs, then more seeds and sizes.
    v1 = [c for c in read(BENCH_V1 / 'dataset.json') if c['level'] in ('L3', 'L4')]
    l3 = [c for c in v1 if c['level'] == 'L3']
    l4 = [c for c in v1 if c['level'] == 'L4']
    plan = [  # (tier, benchmark, cases, angle_mode, p, seed)
        (1, 'v2', cases, 'cobyla', 2, 0),
        (2, 'v2', cases, 'transfer', 1, 0), (2, 'v2', cases, 'transfer', 2, 0),
        (2, 'v1', v1, 'transfer', 1, 0), (2, 'v1', v1, 'transfer', 2, 0),
        (3, 'v2', cases, 'cobyla', 2, 1),
        (4, 'v2', cases, 'cobyla', 1, 0),
        (5, 'v1', l3, 'cobyla', 2, 0),
        (6, 'v2', cases, 'cobyla', 2, 2),
        (7, 'v1', l3, 'cobyla', 1, 0),
        (8, 'v1', l4, 'cobyla', 1, 0),
    ]
    return [dict(tier=tier, benchmark=bench, case=case['instance_id'], p=p, angle_mode=mode, seed=seed)
            for tier, bench, group, mode, p, seed in plan for case in group]


def freeze(output=OUTPUT):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    cases = read(BENCH / 'dataset.json')
    protocol = dict(status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(),
                    benchmark='nt409_hard_v2', cases=[c['instance_id'] for c in cases],
                    matrix=matrix(cases), penalties=PENALTIES, shots=1024,
                    seeds=list(range(3)), maxiter=200, rhobeg=1., tol=1e-4,
                    initial_point_rule='beta then gamma: [0.3]*p + [0.7]*p',
                    angles_rule='source 8 cases per M, COBYLA seeds 0..2; lowest mean scaled expected energy',
                    primary='valid_dw p2 COBYLA',
                    memory_cap_gib=6, precision='double', simulator='exact domain subspace',
                    hypotheses={
                        'H1': {'subset': 'rho_target >= 0.9 and correlation == anti',
                               'comparison': 'valid_dw p2 optimal decision rate > max(FF,BFD)'},
                        'H2': {'subset': 'rho_target >= 0.9 and correlation == anti',
                               'comparison': 'valid_dw p2 optimal decision rate > p=0 sampler'},
                        'H3': {'subset': 'correlation == pos',
                               'comparison': 'valid_dw p2 optimal decision rate <= max(FF,BFD)'},
                        'H4': {'subset': 'rho_target >= 0.9 and correlation == anti',
                               'comparison': 'valid_dw p2 optimal decision rate > best RL per case: max(DQN, PPO mean over seeds)'},
                    }, hypothesis_test='paired per case, one-sided sign test, alpha 0.05; report all outcomes',
                    dataset_sha256=hashes(sorted(BENCH.glob('*.json')) + sorted(BENCH_V1.glob('*.json'))),
                    source_sha256=source_hashes(),
                    package_versions={name: version(name) for name in
                                      ('numpy', 'scipy', 'qiskit', 'qiskit-optimization', 'psutil')})
    output.mkdir(parents=True, exist_ok=False)
    write(output / 'protocol.json', protocol)
    write(output / 'ledger.json', {})
    return protocol


def checked(output=OUTPUT, angles=False):
    output = Path(output)
    protocol = read(output / 'protocol.json')
    if protocol['status'] != 'FROZEN' or protocol['source_sha256'] != source_hashes():
        raise ValueError('Frozen source changed')
    if protocol['dataset_sha256'] != hashes(sorted(BENCH.glob('*.json')) + sorted(BENCH_V1.glob('*.json'))):
        raise ValueError('Frozen dataset changed')
    if angles and sha(output / 'angles.json') != read(output / 'ledger.json')['angles.json']['sha256']:
        raise ValueError('Frozen angles changed')
    return protocol


class Lock:
    def __init__(self, output):
        self.path = Path(output) / 'run.lock'

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            old = read(self.path)
            if old.get('pid') and psutil.pid_exists(old['pid']):
                raise RuntimeError('Campaign already running')
            self.path.unlink()
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, 'w') as file:
            json.dump({'pid': os.getpid(), 'utc': datetime.now(timezone.utc).isoformat()}, file)
        return self

    def __exit__(self, *_):
        self.path.unlink(missing_ok=True)


def recorded(output, ledger, path, report):
    write(path, report)
    ledger[str(path.relative_to(output)).replace('\\', '/')] = {
        'sha256': sha(path), 'status': report['status'], 'attempt': report.get('attempt', 1)}
    write(output / 'ledger.json', ledger)


def domain(case, cache=None):
    from experiments.hard2.domain import enumerate_domain
    bench = BENCH if 'size' in case else BENCH_V1
    labels = read(bench / 'labels.json')
    label = labels['test'].get(case['instance_id']) or labels.get('source', {}).get(case['instance_id'])
    optimum = label['milp_hosts']
    return enumerate_domain(case, optimum, cache=cache)


def guard(start, max_seconds=3600):
    process = psutil.Process()
    if process.memory_info().rss > 6 * 2**30 or psutil.virtual_memory().available < 2**30:
        raise BlockedMemory('ResourceGuard: RSS or available RAM limit')
    if perf_counter() - start > max_seconds:
        raise TimeoutError('ResourceGuard: run time limit')


def angles(output=OUTPUT):
    output = Path(output)
    checked(output)
    sources = read(BENCH / 'source.json')
    ledger = read(output / 'ledger.json')
    with Lock(output):
        if (output / 'angles.json').exists():
            checked(output, angles=True)
            return read(output / 'angles.json')
        candidates = []
        for m in (3, 4):
            group = [c for c in sources if len(c['hosts']) == m]
            if len(group) != 8:
                raise ValueError(f'Expected 8 source cases for M={m}')
            for p in (1, 2):
                for case in group:
                    for seed in range(3):
                        path = output / 'angle_runs' / f"{case['instance_id']}_p{p}_s{seed}.json"
                        previous = read(path) if path.exists() else None
                        if previous and (previous['status'] == 'done' or previous.get('attempt', 1) >= 2):
                            if previous['status'] == 'done':
                                candidates.append(previous)
                            continue
                        started = perf_counter()
                        try:
                            result = optimize(case, domain(case, output / 'domain_cache')['energy'], p, seed,
                                              guard=lambda: guard(started))
                            report = dict(status='done', case=case['instance_id'], m=m, **result)
                        except Exception as error:
                            report = dict(status='BLOCKED_MEMORY' if isinstance(error, BlockedMemory) else 'failed',
                                          case=case['instance_id'], m=m, p=p, seed=seed,
                                          error=f'{type(error).__name__}: {error}', traceback=traceback.format_exc(limit=8))
                        report['attempt'] = previous.get('attempt', 1) + 1 if previous else 1
                        report['time_s'] = perf_counter() - started
                        recorded(output, ledger, path, report)
                        if report['status'] == 'done':
                            candidates.append(report)
                        print(f"source {case['instance_id']} p{p} s{seed}: {report['status']}", flush=True)
        choices = {}
        for m in (3, 4):
            group = [c for c in sources if len(c['hosts']) == m]
            for p in (1, 2):
                subset = [c for c in candidates if c['m'] == m and c['p'] == p]
                if len(subset) != 24:
                    raise RuntimeError(f'Incomplete source angles M={m} p={p}')
                selected, scores = choose_angles(subset, group,
                                                  [domain(c, output / 'domain_cache')['energy'] for c in group], p)
                choices[f'{m}_p{p}'] = dict(candidate=selected, point=subset[selected]['point'], scores=scores)
        result = dict(candidates=candidates, choices=choices)
        write(output / 'angles.json', result)
        ledger['angles.json'] = {'status': 'FROZEN', 'sha256': sha(output / 'angles.json')}
        write(output / 'ledger.json', ledger)
        return result


def path_for(row, output=OUTPUT):
    return Path(output) / 'runs' / row.get('benchmark', 'v2') / row['case'] / f"{row['angle_mode']}_p{row['p']}_s{row['seed']}.json"


def run_one(row, case, point, shots=1024, cache=None):
    started = perf_counter()
    process = psutil.Process()
    report = dict(row, status='running')
    try:
        guard(started)
        d = domain(case, cache)
        evaluator = DomainEvaluator(case, d['energy'], row['p'])
        report.update(qubits=evaluator.qubits, scaling=evaluator.scaling)
        if row['angle_mode'] == 'cobyla':
            trained = optimize(case, d['energy'], row['p'], row['seed'], guard=lambda: guard(started))
            point = trained['point']
            report.update(history=trained['history'], optimizer_stop=trained['optimizer_stop'],
                          nfev=trained['nfev'])
        else:
            report['nfev'] = 0
        probabilities = evaluator.probabilities(np.asarray(point, dtype=float))
        leakage = 1 - float(probabilities.sum())
        report.update(point=point, leakage=leakage,
                      expected_energy=float(probabilities @ d['energy']), status='done')
        report.update(decision(probabilities, d, row['seed'], shots, case))
    except Exception as error:
        report.update(status='BLOCKED_MEMORY' if isinstance(error, BlockedMemory) else 'failed',
                      error=f'{type(error).__name__}: {error}', traceback=traceback.format_exc(limit=8))
    report.update(time_s=perf_counter() - started,
                  peak_rss_mb=getattr(process.memory_info(), 'peak_wset', process.memory_info().rss) / 2**20)
    return report


def run(tier, max_minutes=None, output=OUTPUT):
    output = Path(output)
    protocol = checked(output, angles=(output / 'angles.json').exists())
    selected = read(output / 'angles.json')['choices'] if (output / 'angles.json').exists() else {}
    cases = {c['instance_id']: c for bench in (BENCH, BENCH_V1)
             for c in read(bench / 'dataset.json')}
    deadline = perf_counter() + 60 * max_minutes if max_minutes is not None else float('inf')
    ledger = read(output / 'ledger.json')
    with Lock(output):
        for row in protocol['matrix']:
            if row['tier'] > tier or perf_counter() >= deadline:
                break
            path = path_for(row, output)
            previous = read(path) if path.exists() else None
            if previous and (previous['status'] == 'done' or previous.get('attempt', 1) >= 2):
                continue
            case = cases[row['case']]
            try:
                point = selected[f"{len(case['hosts'])}_p{row['p']}"]['point'] if row['angle_mode'] == 'transfer' else None
                report = run_one(row, case, point, protocol['shots'], output / 'domain_cache')
            except Exception as error:
                report = dict(row, status='failed', error=f'{type(error).__name__}: {error}',
                              traceback=traceback.format_exc(limit=8), time_s=0, peak_rss_mb=None)
            report['attempt'] = previous.get('attempt', 1) + 1 if previous else 1
            if previous:
                report['previous_failure'] = {k: previous.get(k) for k in ('status', 'error', 'time_s')}
            recorded(output, ledger, path, report)
            print(f"tier {row['tier']} {row['case']} p{row['p']} {row['angle_mode']}: {report['status']} {report['time_s']:.1f}s", flush=True)


def status(output=OUTPUT):
    protocol = checked(output)
    for tier in sorted({r['tier'] for r in protocol['matrix']}):
        rows = [r for r in protocol['matrix'] if r['tier'] == tier]
        reports = [read(path_for(r, output)) if path_for(r, output).exists() else None for r in rows]
        counts = {state: sum(r is not None and r['status'] == state for r in reports)
                  for state in ('done', 'failed', 'BLOCKED_MEMORY')}
        counts['pending'] = len(rows) - sum(counts.values())
        print(f'tier {tier}: {counts}')


def summarize(output=OUTPUT):
    output = Path(output)
    protocol = checked(output)
    cases = {c['instance_id']: c for bench in (BENCH, BENCH_V1)
             for c in read(bench / 'dataset.json')}
    labels = {key: value for bench in (BENCH, BENCH_V1)
              for key, value in read(bench / 'labels.json')['test'].items()}
    fields = ('instance_id size n m rho_target correlation trap policy p seed hosts feasible milp_hosts '
              'gap optimal best_shot_hosts p_feasible p_opt expected_energy nfev time_s peak_rss_mb '
              'qubits precision angle_mode leakage status').split()
    rows = []
    for item in protocol['matrix']:
        case = cases[item['case']]
        report = read(path_for(item, output)) if path_for(item, output).exists() else {'status': 'pending'}
        hosts = report.get('hosts')
        label = labels[item['case']]
        rows.append(dict(instance_id=item['case'], size=case.get('size', case.get('level')), n=len(case['tasks']),
                         m=len(case['hosts']), rho_target=case['rho_target'],
                         correlation=case['correlation'], trap=label.get('trap'), policy='qaoa_valid_dw',
                         p=item['p'], seed=item['seed'], hosts=hosts, feasible=report.get('feasible'),
                         milp_hosts=label['milp_hosts'], gap=hosts - label['milp_hosts'] if hosts is not None else None,
                         optimal=report.get('optimal'),
                         **{key: report.get(key) for key in fields[15:]
                            if key not in ('status', 'precision', 'angle_mode')},
                         precision='double', angle_mode=item['angle_mode'], status=report['status']))
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows([{key: row.get(key) for key in fields} for row in rows])
    counts = {state: sum(r['status'] == state for r in rows) for state in
              ('done', 'failed', 'BLOCKED_MEMORY', 'pending')}
    write(output / 'summary.json', {'counts': counts, 'total': len(rows)})
    files = [p for p in output.rglob('*') if p.is_file() and p.name != 'manifest.json']
    write(output / 'manifest.json', {'files_sha256': hashes(sorted(files))})
    print(counts)


def pilot():
    """Time real objective calls and project 200-evaluation runs."""
    rows = []
    cases = read(BENCH / 'dataset.json') + [c for c in read(BENCH_V1 / 'dataset.json') if c['level'] == 'L4']
    output = ROOT / 'tasks/n36_c_pilot'
    output.mkdir(parents=True, exist_ok=True)
    for size in ('S21', 'S23', 'S25', 'L3', 'L4'):
        case = next(c for c in cases if c.get('size', c.get('level')) == size)
        started = perf_counter()
        d = domain(case, output / 'domain_cache')
        setup_seconds = perf_counter() - started
        for p in (1, 2):
            evaluator = DomainEvaluator(case, d['energy'], p)
            point = [0.3] * p + [0.7] * p
            samples = []
            for _ in range(3):
                started = perf_counter()
                evaluator.expectation(point)
                samples.append(perf_counter() - started)
            seconds_eval = float(np.median(samples))
            row = dict(size=size, p=p, states=evaluator.size, qubits=evaluator.qubits,
                       setup_seconds=setup_seconds, seconds_eval=seconds_eval,
                       seconds_run_estimate=setup_seconds + 200 * seconds_eval,
                       peak_rss_mb=getattr(psutil.Process().memory_info(), 'peak_wset',
                                           psutil.Process().memory_info().rss) / 2**20)
            rows.append(row)
            print(row, flush=True)
    by_size = {(r['size'], r['p']): r['seconds_run_estimate'] for r in rows}
    estimates = {1: sum(24 * 3 * by_size[s, p] for s in ('S21', 'S23', 'S25', 'L3') for p in (1, 2)),
                 2: sum(24 * by_size[s, p] for s in ('S21', 'S23', 'S25', 'L3') for p in (1, 2)),
                 3: sum(24 * 3 * by_size['L3', p] for p in (1, 2)),
                 4: sum(24 * by_size['L4', p] for p in (1, 2))}
    write(output / 'pilot.json', {'rows': rows, 'tier_eta_seconds': estimates})
    for tier, seconds in estimates.items():
        print(f'tier {tier} ETA: {seconds / 3600:.2f} h', flush=True)
    return rows, estimates


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('freeze', 'angles', 'pilot', 'run', 'status', 'summarize'))
    parser.add_argument('--tier', type=int, choices=range(1, 9), default=8)
    parser.add_argument('--max-minutes', type=float)
    args = parser.parse_args()
    {'freeze': freeze, 'angles': angles, 'pilot': pilot, 'run': lambda: run(args.tier, args.max_minutes),
     'status': status, 'summarize': summarize}[args.command]()


if __name__ == '__main__':
    main()
