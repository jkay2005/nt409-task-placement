"""Direction B campaign: select alpha, run dev, select p, freeze test, run, summarize.

Order: select-alpha -> freeze --stage dev -> run --stage dev -> summarize --stage dev
       -> select-config --p P --shots K --reason "..." (chosen from the dev table)
       -> freeze --stage test (commit first) -> run --stage test -> summarize --stage test
"""
import argparse
import csv
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
import traceback

import numpy as np
from scipy.stats import binomtest

from experiments.hard2.campaign import Lock, hashes, read, recorded, sha, write
from experiments.knapsack_b.core import ground_state_match, solve
from src.placement import evaluate_placement

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/reference_results/phase8_knapsack_b'
V1 = ROOT / 'data/benchmarks/nt409_hard_v1'
V2 = ROOT / 'data/benchmarks/nt409_hard_v2'
PER_CASE = ROOT / 'data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/per_case.csv'
SOURCES = {  # (benchmark, folder, file, labels key, filter)
    'dev': [('v1', V1, 'validation.json', 'validation', lambda c: c['level'] in ('L3', 'L4')),
            ('v2', V2, 'source.json', 'source', lambda c: c['size'] == 'M4')],
    'test': [('v1', V1, 'dataset.json', 'test', lambda c: c['level'] in ('L3', 'L4')),
             ('v2', V2, 'dataset.json', 'test', lambda c: c['size'] in ('S25', 'L3'))],
}
EXPECTED = {'dev': 88, 'test': 96}
ALPHAS, DEV_PS, SEEDS, SHOT_GRID, MAXITER = (2, 3, 4, 5, 6), (1, 2, 3), (0, 1, 2), (16, 64, 1024), 200
CAP_SHOTS = 1024 * (1 + MAXITER)
BASELINES = ('FirstFit', 'BFD', 'best_ffbfd', 'linear_q', 'dqn', 'ppo', 'best_rl')
HYPOTHESES = {'H1': ('qaoa', 'p0'), 'H2': ('qaoa', 'best_ffbfd'), 'H3': ('qaoa', 'best_rl')}


def cases(stage):
    rows = [dict(benchmark=b, case=c) for b, folder, name, _, keep in SOURCES[stage]
            for c in read(folder / name) if keep(c)]
    if len(rows) != EXPECTED[stage]:
        raise ValueError(f'{stage}: expected {EXPECTED[stage]} cases, got {len(rows)}')
    return rows


def milp(stage):
    return {i: v['milp_hosts'] for b, folder, _, key, _ in SOURCES[stage]
            for i, v in read(folder / 'labels.json')[key].items()}


def input_hashes():
    return hashes(sorted(V1.glob('*.json')) + sorted(V2.glob('*.json')) + [PER_CASE])


def source_hashes():
    files = sorted((ROOT / 'experiments/knapsack_b').glob('*.py')) + [ROOT / 'experiments/hard2/campaign.py']
    return hashes(files + sorted((ROOT / 'src').glob('*.py')))


def stamp():
    return dict(created_utc=datetime.now(timezone.utc).isoformat(), source_sha256=source_hashes(),
                input_sha256=input_hashes(),
                package_versions={n: version(n) for n in ('numpy', 'scipy', 'qiskit', 'qiskit-optimization', 'psutil')})


def select_alpha(output=OUT):
    """Q1: no QAOA, no labels. Steps of the B-exact trajectory where the QUBO ground state is the knapsack optimum."""
    path = Path(output) / 'alpha_selection.json'
    if path.exists():
        raise FileExistsError(path)
    dev = cases('dev')
    scores = {}
    for alpha in ALPHAS:
        rows = [r for c in dev for r in ground_state_match(c['case'], alpha)]
        scores[alpha] = dict(steps=len(rows), match_rate=float(np.mean([r['match'] for r in rows])),
                             ground_feasible_rate=float(np.mean([r['ground_feasible'] for r in rows])))
        print(alpha, scores[alpha], flush=True)
    chosen = max(ALPHAS, key=lambda a: (scores[a]['match_rate'], -a))
    write(path, dict(stamp(), rule='max match_rate over dev, ties -> smaller alpha', alphas=list(ALPHAS),
                     scores={str(a): s for a, s in scores.items()}, alpha=chosen))
    return chosen


def freeze(stage, output=None):
    output = Path(output or OUT / stage)
    if (output / 'protocol.json').exists():
        raise FileExistsError(output)
    alpha_file = output.parent / 'alpha_selection.json'
    alpha = read(alpha_file)['alpha']
    extra = dict(alpha_selection_sha256=sha(alpha_file))
    if stage == 'test':
        config_file = output.parent / 'config_selection.json'
        config = read(config_file)
        ps = [config['p']]
        extra.update(config_selection_sha256=sha(config_file), selected=dict(p=config['p'], shots=config['shots']),
                     hypotheses={k: f"per-case optimal rate (mean over seeds {list(SEEDS)}), p={config['p']}, "
                                    f"shots={config['shots']} per step: B-{a} > {b}" for k, (a, b) in HYPOTHESES.items()},
                     hypothesis_test='paired one-sided sign test, ties dropped, alpha 0.05, Holm over H1-H3',
                     descriptive=['exact', 'p0_cap', 'other shot levels', *BASELINES])
    else:
        ps = list(DEV_PS)
    matrix = []
    for c in cases(stage):
        base = dict(benchmark=c['benchmark'], case=c['case']['instance_id'])
        matrix.append(dict(base, method='exact', p=None, seed=0, shots=0))
        for seed in SEEDS:
            matrix.append(dict(base, method='p0_cap', p=None, seed=seed, shots=CAP_SHOTS))
            for shots in SHOT_GRID:
                matrix.append(dict(base, method='p0', p=None, seed=seed, shots=shots))
                matrix += [dict(base, method='qaoa', p=p, seed=seed, shots=shots) for p in ps]
    protocol = dict(stamp(), status='FROZEN', stage=stage, alpha=alpha, ps=ps, seeds=list(SEEDS), shot_grid=list(SHOT_GRID),
                    cap_shots=CAP_SHOTS, maxiter=MAXITER, rhobeg=1., tol=1e-4, penalties=dict(lam1=4, lam2=8),
                    initial_point='[0.3]*p + [0.7]*p (beta then gamma)', scaling='max_abs Ising coefficient',
                    host_order='cpu/max_cpu + ram/max_ram descending, ties by host index',
                    shot_rule='feasible non-empty shot with max fill, ties smallest index; else largest fitting task (fallback); '
                              'no fitting task -> skip host; tasks left after all hosts -> NOT_PLACED',
                    simulator='exact 2^n statevector, X mixer', matrix=matrix, **extra)
    output.mkdir(parents=True, exist_ok=True)
    write(output / 'protocol.json', protocol)
    write(output / 'ledger.json', {})
    return protocol


def checked(output):
    protocol = read(Path(output) / 'protocol.json')
    if protocol['status'] != 'FROZEN' or protocol['source_sha256'] != source_hashes():
        raise ValueError('Frozen source changed')
    if protocol['input_sha256'] != input_hashes():
        raise ValueError('Frozen input changed')
    return protocol


def label(row):
    if row['method'] == 'qaoa':
        return f"qaoa_p{row['p']}_k{row['shots']}"
    return f"p0_k{row['shots']}" if row['method'] == 'p0' else row['method']


def path_for(row, output):
    return Path(output) / 'runs' / row['benchmark'] / row['case'] / f"{label(row)}_s{row['seed']}.json"


def run_one(row, case, protocol):
    started = perf_counter()
    report = dict(row, status='running')
    try:
        result = solve(case, row['method'].replace('p0_cap', 'p0'), protocol['alpha'], row['p'], row['seed'],
                       row['shots'], protocol['maxiter'])
        if result['status'] == 'PLACED':
            check = evaluate_placement(case, np.array(result['placement']))
            if not check['feasible'] or check['objective'] != result['hosts']:
                raise AssertionError('B placement failed ground-truth evaluation')
        report.update(result, status='done', outcome=result['status'])
    except Exception as error:
        report.update(status='failed', error=f'{type(error).__name__}: {error}', traceback=traceback.format_exc(limit=8))
    report['time_s'] = perf_counter() - started
    return report


def run(stage, max_minutes=None, output=None):
    output = Path(output or OUT / stage)
    protocol = checked(output)
    by_id = {c['case']['instance_id']: c['case'] for c in cases(stage)}
    deadline = perf_counter() + 60 * max_minutes if max_minutes is not None else float('inf')
    ledger = read(output / 'ledger.json')
    with Lock(output):
        for row in protocol['matrix']:
            if perf_counter() >= deadline:
                break
            path = path_for(row, output)
            previous = read(path) if path.exists() else None
            if previous and (previous['status'] == 'done' or previous.get('attempt', 1) >= 2):
                continue
            report = run_one(row, by_id[row['case']], protocol)
            report['attempt'] = previous.get('attempt', 1) + 1 if previous else 1
            if previous:
                report['previous_failure'] = {k: previous.get(k) for k in ('status', 'error', 'time_s')}
            recorded(output, ledger, path, report)
            print(f"{row['case']} {label(row)} s{row['seed']}: {report['status']} {report.get('hosts')} "
                  f"{report['time_s']:.1f}s", flush=True)


def status(stage, output=None):
    output = Path(output or OUT / stage)
    protocol = checked(output)
    counts = {}
    for row in protocol['matrix']:
        path = path_for(row, output)
        state = read(path)['status'] if path.exists() else 'pending'
        counts.setdefault(label(row), {}).setdefault(state, 0)
        counts[label(row)][state] += 1
    for key, value in counts.items():
        print(key, value)
    return counts


def holm(pvalues):
    order = sorted(pvalues, key=pvalues.get)
    adjusted, running = {}, 0.
    for rank, key in enumerate(order):
        running = max(running, min(1., (len(order) - rank) * pvalues[key]))
        adjusted[key] = running
    return adjusted


def sign_test(a, b):
    wins, losses = int(np.sum(a > b)), int(np.sum(a < b))
    p = binomtest(wins, wins + losses, .5, alternative='greater').pvalue if wins + losses else 1.
    return dict(wins=wins, losses=losses, ties=len(a) - wins - losses, p=float(p))


def summarize(stage, output=None):
    output = Path(output or OUT / stage)
    protocol = checked(output)
    labels = milp(stage)
    by_id = {c['case']['instance_id']: c for c in cases(stage)}
    fields = ('benchmark instance_id size method p seed status outcome hosts milp_hosts optimal fallbacks '
              'nfev total_shots time_s').split()
    rows = []
    for item in protocol['matrix']:
        path = path_for(item, output)
        report = read(path) if path.exists() else {'status': 'pending'}
        case = by_id[item['case']]['case']
        hosts = report.get('hosts')
        rows.append(dict(item, instance_id=item['case'], size=case.get('size', case.get('level')), method=label(item),
                         status=report['status'], outcome=report.get('outcome'), hosts=hosts,
                         milp_hosts=labels[item['case']], optimal=hosts == labels[item['case']],
                         **{k: report.get(k) for k in ('fallbacks', 'nfev', 'total_shots', 'time_s')}))
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows([{k: r.get(k) for k in fields} for r in rows])
    methods = sorted({r['method'] for r in rows})
    ids = list(by_id)
    # Failed, pending and NOT_PLACED runs count as not optimal; counts are reported beside the rates.
    rate = {m: np.array([np.mean([r['optimal'] for r in rows if r['method'] == m and r['instance_id'] == i])
                         for i in ids]) for m in methods}
    if stage == 'test':
        baseline = {r['instance_id']: r for r in csv.DictReader(PER_CASE.open(encoding='utf-8'))}
        for i in ids:
            if int(baseline[i]['milp_hosts']) != labels[i]:
                raise ValueError(f'MILP label mismatch for {i}')
        for b in BASELINES:
            rate[b] = np.array([float(baseline[i][b]) for i in ids])
        k = protocol['selected']['shots']
        rate['qaoa'] = rate[f"qaoa_p{protocol['selected']['p']}_k{k}"]
        rate['p0'] = rate[f'p0_k{k}']
    with (output / 'per_case.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(['instance_id', 'size', 'milp_hosts', *rate])
        for n, i in enumerate(ids):
            case = by_id[i]['case']
            writer.writerow([i, case.get('size', case.get('level')), labels[i], *[rate[k][n] for k in rate]])
    summary = dict(stage=stage, cases=len(ids),
                   counts={m: {s: sum(r['status'] == s for r in rows if r['method'] == m)
                               for s in ('done', 'failed', 'pending')} for m in methods},
                   not_placed={m: sum(r['outcome'] == 'NOT_PLACED' for r in rows if r['method'] == m) for m in methods},
                   mean_rate={k: float(v.mean()) for k, v in rate.items()},
                   mean_fallbacks={m: float(np.mean([r['fallbacks'] or 0 for r in rows if r['method'] == m])) for m in methods},
                   mean_nfev={m: float(np.mean([r['nfev'] or 0 for r in rows if r['method'] == m])) for m in methods})
    if stage == 'test':
        tests = {k: sign_test(rate[a], rate[b]) for k, (a, b) in HYPOTHESES.items()}
        adjusted = holm({k: t['p'] for k, t in tests.items()})
        for k, t in tests.items():
            t.update(p_holm=adjusted[k], supported=adjusted[k] <= .05)
        summary['hypotheses'] = tests
    write(output / 'summary.json', summary)
    files = [p for p in output.rglob('*') if p.is_file() and p.name not in ('manifest.json', 'run.lock')]
    write(output / 'manifest.json', {'files_sha256': {
        str(p.relative_to(output)).replace('\\', '/'): sha(p) for p in sorted(files)}})
    print(summary['mean_rate'], flush=True)
    return summary


def select_config(p, shots, reason, output=OUT):
    """Record the (p, shots) chosen from the finished dev table, with the reason and the dev summary hash."""
    path = Path(output) / 'config_selection.json'
    if path.exists():
        raise FileExistsError(path)
    if p not in DEV_PS or shots not in SHOT_GRID or not reason:
        raise ValueError('p and shots must come from the dev grid, and a reason is required')
    summary_file = Path(output) / 'dev' / 'summary.json'
    summary = read(summary_file)
    if any(v['pending'] for v in summary['counts'].values()):
        raise ValueError('dev campaign is not finished')
    write(path, dict(stamp(), p=p, shots=shots, reason=reason, dev_summary_sha256=sha(summary_file),
                     dev_mean_rate=summary['mean_rate']))
    return p, shots


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('select-alpha', 'freeze', 'run', 'status', 'summarize', 'select-config'))
    parser.add_argument('--stage', choices=('dev', 'test'))
    parser.add_argument('--max-minutes', type=float)
    parser.add_argument('--p', type=int)
    parser.add_argument('--shots', type=int)
    parser.add_argument('--reason')
    args = parser.parse_args()
    if args.command in ('freeze', 'run', 'status', 'summarize') and not args.stage:
        parser.error('--stage is required')
    {'select-alpha': select_alpha, 'select-config': lambda: select_config(args.p, args.shots, args.reason),
     'freeze': lambda: freeze(args.stage),
     'run': lambda: run(args.stage, args.max_minutes), 'status': lambda: status(args.stage),
     'summarize': lambda: summarize(args.stage)}[args.command]()


if __name__ == '__main__':
    main()
