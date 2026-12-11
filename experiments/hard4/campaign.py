"""N39: confirm the N38 p2 signal on fresh four-host cases, p2 frozen as primary.

Same search loop and solver as N38 (experiments.hard3, unchanged). MILP labels and
baselines are read in summarize() only.
"""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np

from experiments.hard2.campaign import Lock, hashes, read, recorded, write
from experiments.hard3.campaign import run_one, sign_test
from experiments.hard3.decision import MAXITER, PENALTIES, SHOTS
from experiments.hard4.data import BASELINES, BENCH, GROUPS

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'data/reference_results/phase8_decision/n39_qaoa'
SEEDS = (0, 1, 2)
HYPOTHESES = {
    'H1': 'N39 QAOA p2 optimal rate > p=0 sampler in the same search loop',
    'H2': 'N39 QAOA p2 optimal rate > max(FF, BFD)',
    'H3': 'N39 QAOA p2 optimal rate > best RL per case: max(DQN, PPO mean over seeds 70-72)',
}


def cases():
    return read(BENCH / 'dataset.json')


def matrix(selected):
    plan = [(1, 'exhaustive', 0), (2, 'p0', 0), (3, 'qaoa', 2), (4, 'qaoa', 1)]
    return [dict(tier=tier, benchmark='v3', case=c['instance_id'], method=method, p=p)
            for tier, method, p in plan for c in selected]


def source_hashes():
    return hashes(p for folder in ('experiments/hard4', 'experiments/hard3', 'experiments/hard2',
                                   'experiments/hard', 'src')
                  for p in sorted((ROOT / folder).glob('*.py')))


def input_hashes():
    return hashes(sorted(BENCH.glob('*.json')) + sorted(BASELINES.glob('*')))


def freeze(output=OUTPUT):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    if not (BASELINES / 'results.csv').exists():
        raise FileNotFoundError('Run the N39 baselines before freezing')
    selected = cases()
    protocol = dict(
        status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(), step='N39',
        question='confirm N38 post hoc p2 signal on fresh cases; same search loop as N38',
        benchmark='nt409_hard_v3', cases=[c['instance_id'] for c in selected], groups=list(GROUPS),
        matrix=matrix(selected), penalties=PENALTIES, shots=SHOTS, seeds=list(SEEDS), maxiter=MAXITER,
        solver='experiments.hard3 solve_case, unchanged from N38 (see its protocol for the loop rules)',
        hypotheses=HYPOTHESES, primary='N39 QAOA p2',
        hypothesis_test='paired per case on the mean optimal indicator over seeds; '
                        'one-sided sign test (ties dropped), alpha 0.05; report all outcomes',
        secondary='QAOA p1, p2 vs p1; descriptive only',
        memory_cap_gib=6, precision='double', simulator='exact domain subspace (no slack, no y qubits)',
        input_sha256=input_hashes(), source_sha256=source_hashes(),
        package_versions={name: version(name) for name in
                          ('numpy', 'scipy', 'qiskit', 'qiskit-optimization', 'psutil', 'torch')})
    output.mkdir(parents=True, exist_ok=False)
    write(output / 'protocol.json', protocol)
    write(output / 'ledger.json', {})
    return protocol


def checked(output=OUTPUT):
    protocol = read(Path(output) / 'protocol.json')
    if protocol['status'] != 'FROZEN' or protocol['source_sha256'] != source_hashes():
        raise ValueError('Frozen source changed')
    if protocol['input_sha256'] != input_hashes():
        raise ValueError('Frozen input changed')
    return protocol


def path_for(row, output=OUTPUT):
    return Path(output) / 'runs' / row['case'] / f"{row['method']}_p{row['p']}.json"


def run(tier, max_minutes=None, output=OUTPUT):
    output = Path(output)
    protocol = checked(output)
    pool = {c['instance_id']: c for c in cases()}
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
            report = run_one(row, pool[row['case']])
            report['attempt'] = previous.get('attempt', 1) + 1 if previous else 1
            if previous:
                report['previous_failure'] = {k: previous.get(k) for k in ('status', 'error', 'time_s')}
            recorded(output, ledger, path, report)
            print(f"tier {row['tier']} {row['case']} {row['method']} p{row['p']}: "
                  f"{report['status']} {report['time_s']:.1f}s", flush=True)


def status(output=OUTPUT):
    protocol = checked(output)
    for tier in sorted({r['tier'] for r in protocol['matrix']}):
        rows = [r for r in protocol['matrix'] if r['tier'] == tier]
        reports = [read(path_for(r, output)) if path_for(r, output).exists() else None for r in rows]
        counts = {state: sum(r is not None and r['status'] == state for r in reports)
                  for state in ('done', 'failed', 'BLOCKED_MEMORY')}
        counts['pending'] = len(rows) - sum(counts.values())
        print(f'tier {tier}: {counts}')


def baseline_rates(labels):
    """Per-case optimal rate of FF, BFD and each RL policy (mean over its seeds)."""
    values = defaultdict(list)
    for row in csv.DictReader((BASELINES / 'results.csv').open(encoding='utf-8')):
        optimum = labels[row['instance_id']]['milp_hosts']
        values[(row['policy'], row['instance_id'])].append(row['hosts'] != '' and int(row['hosts']) == optimum)
    rate = {key: float(np.mean(v)) for key, v in values.items()}
    out = {}
    for case in labels:
        ff, bfd = rate[('FirstFit', case)], rate[('BFD', case)]
        dqn, ppo, lq = rate[('dqn', case)], rate[('ppo', case)], rate[('linear_q', case)]
        out[case] = dict(FirstFit=ff, BFD=bfd, best_ffbfd=max(ff, bfd), dqn=dqn, ppo=ppo, linear_q=lq,
                         best_rl=max(dqn, ppo))
    return out


def summarize(output=OUTPUT):
    output = Path(output)
    protocol = checked(output)
    labels = read(BENCH / 'labels.json')['test']
    pool = {c['instance_id']: c for c in cases()}
    fields = ('group instance_id rho_target correlation method p seed status found hosts milp_hosts optimal gap k '
              'attempts qaoa_runs nfev_total time_s').split()
    rows, score = [], {}
    for item in protocol['matrix']:
        report = read(path_for(item, output)) if path_for(item, output).exists() else {'status': 'pending'}
        case, milp = pool[item['case']], labels[item['case']]['milp_hosts']
        for seed, result in (report.get('seeds') or {'-': {}}).items():
            hosts = result.get('hosts')
            optimal = hosts == milp if report['status'] == 'done' else None
            rows.append(dict(group=case['group'], instance_id=item['case'], rho_target=case['rho_target'],
                             correlation=case['correlation'], method=item['method'], p=item['p'], seed=seed,
                             status=report['status'], found=result.get('found'), hosts=hosts, milp_hosts=milp,
                             optimal=optimal, gap=hosts - milp if hosts is not None else None, k=result.get('k'),
                             attempts=len(result.get('attempts', [])), qaoa_runs=report.get('qaoa_runs'),
                             nfev_total=report.get('nfev_total'), time_s=report.get('time_s')))
            score.setdefault((item['method'], item['p'], item['case']), []).append(optimal)
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    def rate(method, p, case):
        values = score.get((method, p, case), [None])
        return None if any(v is None for v in values) else float(np.mean(values))

    base = baseline_rates(labels)
    ids = protocol['cases']
    p2, p1, p0 = ([rate(m, p, c) for c in ids] for m, p in (('qaoa', 2), ('qaoa', 1), ('p0', 0)))
    hypotheses = {}
    if all(v is not None for v in p2 + p0):
        hypotheses = {'H1': sign_test(p2, p0),
                      'H2': sign_test(p2, [base[c]['best_ffbfd'] for c in ids]),
                      'H3': sign_test(p2, [base[c]['best_rl'] for c in ids])}
        for key in hypotheses:
            hypotheses[key]['statement'] = HYPOTHESES[key]
    secondary = {}
    if all(v is not None for v in p1 + p2):
        secondary = {'p2_vs_p1': sign_test(p2, p1), 'p1_vs_p0': sign_test(p1, p0),
                     'p1_vs_best_ffbfd': sign_test(p1, [base[c]['best_ffbfd'] for c in ids])}
    groups = {}
    for group in list(GROUPS) + ['all']:
        members = [c for c in ids if group == 'all' or pool[c]['group'] == group]
        entry = {}
        for method, p in (('exhaustive', 0), ('p0', 0), ('qaoa', 1), ('qaoa', 2)):
            values = [rate(method, p, c) for c in members]
            entry[f'{method}_p{p}'] = float(np.mean(values)) if all(v is not None for v in values) else None
        for column in ('FirstFit', 'BFD', 'best_ffbfd', 'linear_q', 'dqn', 'ppo', 'best_rl'):
            entry[column] = float(np.mean([base[c][column] for c in members]))
        groups[group] = entry
    outcome = defaultdict(lambda: defaultdict(int))
    for r in rows:
        if r['method'] != 'exhaustive' and r['status'] == 'done':
            kind = 'optimal' if r['optimal'] else ('NOT_FOUND' if not r['found'] else f"gap{r['gap']}")
            outcome[f"{r['method']}_p{r['p']}"][kind] += 1
    diagnostics = [d for c in ids if path_for(dict(case=c, method='exhaustive', p=0), output).exists()
                   for d in read(path_for(dict(case=c, method='exhaustive', p=0), output)).get('diagnostics', [])]
    encoding = dict(subsets=len(diagnostics), with_feasible=sum(d['feasible_states'] > 0 for d in diagnostics),
                    false_minimum=sum(d['false_minimum'] for d in diagnostics))
    counts = {state: sum(r['status'] == state for r in rows) for state in ('done', 'failed', 'BLOCKED_MEMORY', 'pending')}
    write(output / 'summary.json', dict(counts=counts, optimal_rate=groups, outcomes=outcome,
                                        encoding=encoding, secondary=secondary))
    write(output / 'hypotheses.json', hypotheses or {'status': 'INCOMPLETE'})
    files = [p for p in output.rglob('*') if p.is_file() and p.name not in ('manifest.json', 'run.lock')]
    write(output / 'manifest.json', {'files_sha256': hashes(sorted(files))})
    print(counts)
    return groups, hypotheses


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('freeze', 'run', 'status', 'summarize'))
    parser.add_argument('--tier', type=int, choices=range(1, 5), default=4)
    parser.add_argument('--max-minutes', type=float)
    args = parser.parse_args()
    {'freeze': freeze, 'run': lambda: run(args.tier, args.max_minutes),
     'status': status, 'summarize': summarize}[args.command]()


if __name__ == '__main__':
    main()
