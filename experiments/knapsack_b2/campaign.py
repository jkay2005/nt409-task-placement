"""B2 campaign: select-variant (dev, exact only) -> freeze/run/summarize dev -> user review -> freeze/run/summarize test.

B1 settings are kept: alpha=4, p1, 1024 shots. Results go to data/reference_results/phase8_knapsack_b2/.
"""
import argparse
import csv
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
import traceback

import numpy as np

from experiments.hard2.campaign import Lock, hashes, read, recorded, sha, write
from experiments.knapsack_b import campaign as b1
from experiments.knapsack_b2.core import VARIANTS, solve
from src.placement import evaluate_placement

ROOT = b1.ROOT
OUT = ROOT / 'data/reference_results/phase8_knapsack_b2'
B1_TEST = ROOT / 'data/reference_results/phase8_knapsack_b/test/per_case.csv'
ALPHA, P, SHOTS, MAXITER, SEEDS = 4, 1, 1024, 200, (0, 1, 2)
PREFERENCE = ('lookahead', 'largest', 'retry')  # tie order, simplest first
HYPOTHESES = {'H1': ('qaoa', 'b1_qaoa'), 'H2': ('qaoa', 'best_ffbfd'), 'H3': ('qaoa', 'best_rl')}


def input_hashes():
    return dict(b1.input_hashes(), **hashes([B1_TEST]))


def source_hashes():
    files = [*sorted((ROOT / 'experiments/knapsack_b2').glob('*.py')), *sorted((ROOT / 'experiments/knapsack_b').glob('*.py')),
             ROOT / 'experiments/hard2/campaign.py', *sorted((ROOT / 'src').glob('*.py'))]
    return hashes(files)


def stamp():
    return dict(created_utc=datetime.now(timezone.utc).isoformat(), source_sha256=source_hashes(),
                input_sha256=input_hashes(),
                package_versions={n: version(n) for n in ('numpy', 'scipy', 'qiskit', 'qiskit-optimization', 'psutil')})


def select_variant(output=OUT):
    """B-exact on dev for base and each variant; strict improvement over base required."""
    path = Path(output) / 'variant_selection.json'
    if path.exists():
        raise FileExistsError(path)
    labels = b1.milp('dev')
    dev = b1.cases('dev')
    scores = {}
    for variant in VARIANTS:
        hosts = {c['case']['instance_id']: solve(c['case'], 'exact', ALPHA, variant=variant)['hosts'] for c in dev}
        scores[variant] = dict(rate=float(np.mean([hosts[i] == labels[i] for i in hosts])),
                               not_placed=sum(h is None for h in hosts.values()), per_case=hosts)
        print(variant, scores[variant]['rate'], scores[variant]['not_placed'], flush=True)
    best = max(PREFERENCE, key=lambda v: (scores[v]['rate'], -PREFERENCE.index(v)))
    chosen = best if scores[best]['rate'] > scores['base']['rate'] else None
    write(path, dict(stamp(), rule='max dev B-exact rate, ties lookahead > largest > retry; must beat base strictly, '
                                   'otherwise B2 stops', scores=scores, variant=chosen))
    return chosen


def freeze(stage, output=None):
    output = Path(output or OUT / stage)
    if (output / 'protocol.json').exists():
        raise FileExistsError(output)
    selection = output.parent / 'variant_selection.json'
    variant = read(selection)['variant']
    if variant is None:
        raise ValueError('No variant beat base on dev; B2 stops')
    extra = {}
    if stage == 'test':
        review = output.parent / 'dev_review.json'
        extra.update(dev_review_sha256=sha(review), note='B1 test results were seen before B2 was designed; '
                     'this test run is post-hoc, not an independent confirmation',
                     hypotheses={k: f'per-case optimal rate (mean over seeds {list(SEEDS)}): B2-{a} > {b}'
                                 for k, (a, b) in HYPOTHESES.items()},
                     hypothesis_test='paired one-sided sign test, ties dropped, alpha 0.05, Holm over H1-H3')
    matrix = []
    for c in b1.cases(stage):
        base = dict(benchmark=c['benchmark'], case=c['case']['instance_id'], variant=variant)
        matrix.append(dict(base, method='exact', p=None, seed=0, shots=0))
        for seed in SEEDS:
            matrix.append(dict(base, method='p0', p=None, seed=seed, shots=SHOTS))
            matrix.append(dict(base, method='qaoa', p=P, seed=seed, shots=SHOTS))
    protocol = dict(stamp(), status='FROZEN', stage=stage, variant=variant, alpha=ALPHA, p=P, shots=SHOTS,
                          maxiter=MAXITER, seeds=list(SEEDS), variant_selection_sha256=sha(selection),
                          kept_from_b1='QUBO, alpha, p, shots, COBYLA settings, host order, fallback', matrix=matrix, **extra)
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
    return {'qaoa': 'qaoa', 'p0': 'p0', 'exact': 'exact'}[row['method']]


def path_for(row, output):
    return Path(output) / 'runs' / row['benchmark'] / row['case'] / f"{label(row)}_s{row['seed']}.json"


def run_one(row, case, protocol):
    started = perf_counter()
    report = dict(row, status='running')
    try:
        result = solve(case, row['method'], protocol['alpha'], row['p'], row['seed'], row['shots'],
                       protocol['maxiter'], row['variant'])
        if result['status'] == 'PLACED':
            check = evaluate_placement(case, np.array(result['placement']))
            if not check['feasible'] or check['objective'] != result['hosts']:
                raise AssertionError('B2 placement failed ground-truth evaluation')
        report.update(result, status='done', outcome=result['status'])
    except Exception as error:
        report.update(status='failed', error=f'{type(error).__name__}: {error}', traceback=traceback.format_exc(limit=8))
    report['time_s'] = perf_counter() - started
    return report


def run(stage, output=None):
    output = Path(output or OUT / stage)
    protocol = checked(output)
    by_id = {c['case']['instance_id']: c['case'] for c in b1.cases(stage)}
    ledger = read(output / 'ledger.json')
    with Lock(output):
        for row in protocol['matrix']:
            path = path_for(row, output)
            previous = read(path) if path.exists() else None
            if previous and (previous['status'] == 'done' or previous.get('attempt', 1) >= 2):
                continue
            report = run_one(row, by_id[row['case']], protocol)
            report['attempt'] = previous.get('attempt', 1) + 1 if previous else 1
            recorded(output, ledger, path, report)
            print(f"{row['case']} {label(row)} s{row['seed']}: {report['status']} {report.get('hosts')}", flush=True)


def summarize(stage, output=None):
    output = Path(output or OUT / stage)
    protocol = checked(output)
    labels = b1.milp(stage)
    by_id = {c['case']['instance_id']: c['case'] for c in b1.cases(stage)}
    fields = ('benchmark instance_id size variant method seed status outcome hosts milp_hosts optimal fallbacks '
              'attempts_used nfev total_shots time_s').split()
    rows = []
    for item in protocol['matrix']:
        path = path_for(item, output)
        report = read(path) if path.exists() else {'status': 'pending'}
        case = by_id[item['case']]
        rows.append(dict(item, instance_id=item['case'], size=case.get('size', case.get('level')), method=label(item),
                         status=report['status'], outcome=report.get('outcome'), hosts=report.get('hosts'),
                         milp_hosts=labels[item['case']], optimal=report.get('hosts') == labels[item['case']],
                         **{k: report.get(k) for k in ('fallbacks', 'attempts_used', 'nfev', 'total_shots', 'time_s')}))
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows([{k: r.get(k) for k in fields} for r in rows])
    methods = ('exact', 'p0', 'qaoa')
    ids = list(by_id)
    rate = {m: np.array([np.mean([r['optimal'] for r in rows if r['method'] == m and r['instance_id'] == i])
                         for i in ids]) for m in methods}
    if stage == 'test':
        base = {r['instance_id']: r for r in csv.DictReader(B1_TEST.open(encoding='utf-8'))}
        for column, key in (('b1_exact', 'exact'), ('b1_p0', 'p0'), ('b1_qaoa', 'qaoa'),
                            ('best_ffbfd', 'best_ffbfd'), ('best_rl', 'best_rl')):
            rate[column] = np.array([float(base[i][key]) for i in ids])
    with (output / 'per_case.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(['instance_id', 'size', 'milp_hosts', *rate])
        for n, i in enumerate(ids):
            writer.writerow([i, by_id[i].get('size', by_id[i].get('level')), labels[i], *[rate[k][n] for k in rate]])
    summary = dict(stage=stage, variant=protocol['variant'], cases=len(ids),
                   counts={m: {s: sum(r['status'] == s for r in rows if r['method'] == m)
                               for s in ('done', 'failed', 'pending')} for m in methods},
                   not_placed={m: sum(r['outcome'] == 'NOT_PLACED' for r in rows if r['method'] == m) for m in methods},
                   mean_rate={k: float(v.mean()) for k, v in rate.items()},
                   mean_nfev={m: float(np.mean([r['nfev'] or 0 for r in rows if r['method'] == m])) for m in methods},
                   mean_attempts={m: float(np.mean([r['attempts_used'] or 0 for r in rows if r['method'] == m])) for m in methods})
    if stage == 'test':
        tests = {k: b1.sign_test(rate[a], rate[b]) for k, (a, b) in HYPOTHESES.items()}
        adjusted = b1.holm({k: t['p'] for k, t in tests.items()})
        for k, t in tests.items():
            t.update(p_holm=adjusted[k], supported=adjusted[k] <= .05)
        summary['hypotheses'] = tests
    write(output / 'summary.json', summary)
    files = [p for p in output.rglob('*') if p.is_file() and p.name not in ('manifest.json', 'run.lock')]
    write(output / 'manifest.json', {'files_sha256': {
        str(p.relative_to(output)).replace('\\', '/'): sha(p) for p in sorted(files)}})
    print(summary['mean_rate'], flush=True)
    return summary


def dev_review(approved_by, note, output=OUT):
    """Record the user's go-ahead after the dev run, before the test protocol is frozen."""
    path = Path(output) / 'dev_review.json'
    if path.exists():
        raise FileExistsError(path)
    summary_file = Path(output) / 'dev' / 'summary.json'
    if any(v['pending'] for v in read(summary_file)['counts'].values()):
        raise ValueError('dev campaign is not finished')
    write(path, dict(stamp(), approved_by=approved_by, note=note, dev_summary_sha256=sha(summary_file)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('select-variant', 'freeze', 'run', 'summarize', 'dev-review'))
    parser.add_argument('--stage', choices=('dev', 'test'))
    parser.add_argument('--approved-by')
    parser.add_argument('--note')
    args = parser.parse_args()
    if args.command in ('freeze', 'run', 'summarize') and not args.stage:
        parser.error('--stage is required')
    {'select-variant': select_variant, 'freeze': lambda: freeze(args.stage), 'run': lambda: run(args.stage),
     'summarize': lambda: summarize(args.stage),
     'dev-review': lambda: dev_review(args.approved_by, args.note)}[args.command]()


if __name__ == '__main__':
    main()
