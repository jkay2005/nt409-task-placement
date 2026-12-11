"""Frozen and resumable N38 campaign: decision version "fits in k hosts?" on 4-host cases.

Solvers (QAOA, p=0 sampler, exhaustive) receive only task/host input. MILP labels
are read in summarize() only, to score finished runs.
"""
import argparse
import csv
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
import traceback

import numpy as np
import psutil
from scipy.stats import binomtest

from experiments.hard2.campaign import Lock, guard, hashes, read, recorded, sha, write
from experiments.hard3.decision import (MAXITER, PENALTIES, SHOTS, BlockedMemory, SubsetEvaluator,
                                        enumerate_subset, lower_bound, optimize, sample, search,
                                        subsets, trivial)

ROOT = Path(__file__).resolve().parents[2]
BENCH_V2 = ROOT / 'data/benchmarks/nt409_hard_v2'
BENCH_V1 = ROOT / 'data/benchmarks/nt409_hard_v1'
N36_PER_CASE = ROOT / 'data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/per_case.csv'
OUTPUT = ROOT / 'data/reference_results/phase8_decision/n38_qaoa'
SEEDS = (0, 1, 2)
GROUPS = (('v2', 'S25'), ('v2', 'L3'), ('v1', 'L3'), ('v1', 'L4'))
HYPOTHESES = {
    'H1': 'N38 QAOA p1 optimal rate > N36/N37 valid_dw COBYLA p1 (per_case.csv qaoa_p1)',
    'H2': 'N38 QAOA p1 optimal rate > N38 p=0 sampler in the same search loop',
    'H3': 'N38 QAOA p1 optimal rate > max(FF, BFD) (per_case.csv best_ffbfd)',
}


def group_of(case):
    return case.get('size', case.get('level'))


def cases():
    """The 96 four-host test cases, in GROUPS order."""
    pools = {'v2': read(BENCH_V2 / 'dataset.json'), 'v1': read(BENCH_V1 / 'dataset.json')}
    selected = []
    for bench, group in GROUPS:
        chosen = [dict(c, benchmark=bench) for c in pools[bench] if group_of(c) == group]
        if len(chosen) != 24 or any(len(c['hosts']) != 4 for c in chosen):
            raise ValueError(f'Expected 24 four-host cases in {bench}/{group}')
        selected.extend(chosen)
    return selected


def matrix(selected):
    plan = [(1, 'exhaustive', 0), (2, 'p0', 0), (3, 'qaoa', 1), (4, 'qaoa', 2)]
    return [dict(tier=tier, benchmark=c['benchmark'], case=c['instance_id'], method=method, p=p)
            for tier, method, p in plan for c in selected]


def source_hashes():
    return hashes(p for folder in ('experiments/hard3', 'experiments/hard2', 'experiments/hard', 'src')
                  for p in sorted((ROOT / folder).glob('*.py')))


def input_hashes():
    return hashes(sorted(BENCH_V2.glob('*.json')) + sorted(BENCH_V1.glob('*.json')) + [N36_PER_CASE])


def freeze(output=OUTPUT):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    selected = cases()
    protocol = dict(
        status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(), step='N38',
        question='decision version: do all tasks fit on host subset S? raise k from an input-only lower bound',
        cases=[c['instance_id'] for c in selected], groups=[list(g) for g in GROUPS],
        matrix=matrix(selected), penalties=PENALTIES, shots=SHOTS, seeds=list(SEEDS),
        maxiter=MAXITER, rhobeg=1., tol=1e-4, initial_point_rule='beta then gamma: [0.3]*p + [0.7]*p',
        objective='mean scaled energy (as N36); one COBYLA run per (case, subset, p), shared by seeds',
        lower_bound_rule='max over CPU/RAM of the smallest k whose k largest capacities cover total demand',
        subset_rule='size-k subsets whose summed CPU and RAM cover total demand; '
                    'order by total capacity descending, then host indices',
        energy='Q-DW-UP with y=1 on the subset: sum_h,r -lam1*g + lam2*g^2, g = 1 - usage/capacity',
        acceptance='a shot counts only after a classical CPU/RAM check; keep the lowest-energy accepted shot',
        sample_rng='numpy default_rng([seed + 100000, k, *subset])',
        k1_rule='k=1 has one state; it is checked directly, no QAOA',
        stop_rule='first subset with an accepted shot; hosts = non-empty hosts in that placement; '
                  'no accepted shot up to k=M is NOT_FOUND and stays in the record',
        methods={'qaoa': 'valid_dw initial state and domain-wall mixer, exact subspace simulation',
                 'p0': 'uniform over the same k**n domain, same shots and seeds',
                 'exhaustive': 'all k**n states of each subset; ceiling and encoding diagnostics'},
        hypotheses=HYPOTHESES, primary='N38 QAOA p1',
        hypothesis_test='paired per case on the mean optimal indicator over seeds; '
                        'one-sided sign test (ties dropped), alpha 0.05; report all outcomes',
        comparison_source=str(N36_PER_CASE.relative_to(ROOT)).replace('\\', '/'),
        memory_cap_gib=6, precision='double', simulator='exact domain subspace (no slack, no y qubits)',
        input_sha256=input_hashes(), source_sha256=source_hashes(),
        package_versions={name: version(name) for name in
                          ('numpy', 'scipy', 'qiskit', 'qiskit-optimization', 'psutil')})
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
    return Path(output) / 'runs' / row['benchmark'] / row['case'] / f"{row['method']}_p{row['p']}.json"


def solve_case(case, method, p, check=None):
    """Run one method on one case for every seed. Uses task/host input only."""
    domains, trained = {}, {}

    def domain(subset):
        key = tuple(subset)
        if key not in domains:
            domains[key] = trivial(case, subset) if len(subset) == 1 else enumerate_subset(case, subset)
        return domains[key]

    if method == 'exhaustive':
        def solve(subset):
            d = domain(subset)
            if not d['feasible'].any():
                return {'found': False}
            best = int(np.flatnonzero(d['feasible'])[np.argmin(d['energy'][d['feasible']])])
            return {'found': True, 'code': best, 'used': int(d['used'][best])}

        diagnostics = []
        for k in range(lower_bound(case), len(case['hosts']) + 1):
            for subset in subsets(case, k):
                d = domain(subset)
                ground = int(np.argmin(d['energy']))
                diagnostics.append(dict(k=k, subset=list(subset), states=len(d['energy']),
                                        feasible_states=int(d['feasible'].sum()),
                                        ground_feasible=bool(d['feasible'][ground]),
                                        false_minimum=bool(d['feasible'].any() and not d['feasible'][ground])))
        return {'seeds': {'all': search(case, solve)}, 'diagnostics': diagnostics}

    def probabilities(subset):
        d = domain(subset)
        if method == 'p0' or len(subset) == 1:
            return np.full(len(d['energy']), 1 / len(d['energy']))
        key = tuple(subset)
        if key not in trained:
            evaluator = SubsetEvaluator(case, subset, d['energy'], p)
            result = optimize(evaluator, guard=check)
            trained[key] = dict(result, qubits=evaluator.qubits, scaling=evaluator.scaling,
                                probabilities=evaluator.probabilities(result['point']))
        return trained[key]['probabilities']

    outcome = {}
    for seed in SEEDS:
        outcome[str(seed)] = search(case, lambda subset: sample(probabilities(subset), domain(subset),
                                                               seed, subset))
    training = {'-'.join(map(str, k)): {key: v for key, v in value.items() if key != 'probabilities'}
                for k, value in trained.items()}
    return {'seeds': outcome, 'training': training,
            'qaoa_runs': len(trained), 'nfev_total': sum(v['nfev'] for v in trained.values())}


def run_one(row, case):
    started = perf_counter()
    process = psutil.Process()
    report = dict(row, status='running')
    try:
        guard(started)
        report.update(solve_case(case, row['method'], row['p'], check=lambda: guard(started)), status='done')
    except Exception as error:
        report.update(status='BLOCKED_MEMORY' if isinstance(error, BlockedMemory) else 'failed',
                      error=f'{type(error).__name__}: {error}', traceback=traceback.format_exc(limit=8))
    report.update(time_s=perf_counter() - started,
                  peak_rss_mb=getattr(process.memory_info(), 'peak_wset', process.memory_info().rss) / 2**20)
    return report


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


def sign_test(ours, theirs):
    win = sum(a > b for a, b in zip(ours, theirs))
    loss = sum(a < b for a, b in zip(ours, theirs))
    tie = len(ours) - win - loss
    p = float(binomtest(win, win + loss, alternative='greater').pvalue) if win + loss else None
    return dict(n=len(ours), win=win, tie=tie, loss=loss, ours_mean=float(np.mean(ours)),
                theirs_mean=float(np.mean(theirs)), p=p, passed=bool(p is not None and p < 0.05))


def summarize(output=OUTPUT):
    """Score finished runs against MILP labels and test the frozen hypotheses."""
    output = Path(output)
    protocol = checked(output)
    labels = {key: value for bench in (BENCH_V2, BENCH_V1) for key, value in read(bench / 'labels.json')['test'].items()}
    pool = {c['instance_id']: c for c in cases()}
    fields = ('benchmark group instance_id method p seed status found hosts milp_hosts optimal gap k '
              'attempts qaoa_runs nfev_total time_s').split()
    rows, score = [], {}
    for item in protocol['matrix']:
        report = read(path_for(item, output)) if path_for(item, output).exists() else {'status': 'pending'}
        milp = labels[item['case']]['milp_hosts']
        for seed, result in (report.get('seeds') or {'-': {}}).items():
            hosts = result.get('hosts')
            optimal = hosts == milp if report['status'] == 'done' else None
            rows.append(dict(benchmark=item['benchmark'], group=group_of(pool[item['case']]),
                             instance_id=item['case'], method=item['method'], p=item['p'], seed=seed,
                             status=report['status'], found=result.get('found'), hosts=hosts, milp_hosts=milp,
                             optimal=optimal, gap=hosts - milp if hosts is not None else None,
                             k=result.get('k'), attempts=len(result.get('attempts', [])),
                             qaoa_runs=report.get('qaoa_runs'), nfev_total=report.get('nfev_total'),
                             time_s=report.get('time_s')))
            score.setdefault((item['method'], item['p'], item['case']), []).append(optimal)
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    def rate(method, p, case):
        values = score.get((method, p, case), [None])
        return None if any(v is None for v in values) else float(np.mean(values))

    old = {r['instance_id']: r for r in csv.DictReader(N36_PER_CASE.open(encoding='utf-8'))}
    ids = protocol['cases']
    mine = [rate('qaoa', 1, c) for c in ids]
    complete = all(v is not None for v in mine) and all(rate('p0', 0, c) is not None for c in ids)
    hypotheses = {}
    if complete:
        hypotheses = {
            'H1': sign_test(mine, [float(old[c]['qaoa_p1']) for c in ids]),
            'H2': sign_test(mine, [rate('p0', 0, c) for c in ids]),
            'H3': sign_test(mine, [float(old[c]['best_ffbfd']) for c in ids]),
        }
        for key in hypotheses:
            hypotheses[key]['statement'] = HYPOTHESES[key]
    groups = {}
    for bench, group in GROUPS + (('all', 'all'),):
        members = [c for c in ids if bench == 'all' or (pool[c]['benchmark'] == bench and group_of(pool[c]) == group)]
        entry = {}
        for method, p in (('exhaustive', 0), ('p0', 0), ('qaoa', 1), ('qaoa', 2)):
            values = [rate(method, p, c) for c in members]
            entry[f'{method}_p{p}'] = float(np.mean(values)) if all(v is not None for v in values) else None
        for column in ('qaoa_p1', 'qaoa_p2', 'best_ffbfd', 'best_rl', 'p0'):
            values = [old[c][column] for c in members]
            entry[f'n36_{column}'] = float(np.mean([float(v) for v in values])) if all(values) else None
        groups[f'{bench}/{group}'] = entry
    diagnostics = []
    for c in ids:
        path = path_for(dict(benchmark=pool[c]['benchmark'], case=c, method='exhaustive', p=0), output)
        if path.exists():
            diagnostics.extend(read(path).get('diagnostics', []))
    encoding = dict(subsets=len(diagnostics), with_feasible=sum(d['feasible_states'] > 0 for d in diagnostics),
                    false_minimum=sum(d['false_minimum'] for d in diagnostics))
    counts = {state: sum(r['status'] == state for r in rows) for state in ('done', 'failed', 'BLOCKED_MEMORY', 'pending')}
    write(output / 'summary.json', dict(counts=counts, optimal_rate=groups, encoding=encoding))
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
