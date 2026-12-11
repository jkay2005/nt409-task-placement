"""N39c trial: QAOA p2 with transferred angles (no COBYLA on the target case).

Source: the p2 angles COBYLA found on the N38 cases. One point is chosen by mean scaled
expected energy on the N38 cases (first subset the loop tries); no labels. Target: the
N39 cases, same search loop, seeds and shots; the only cost on a target is its shots.
Exploratory: the comparison is not a pre-registered hypothesis.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import numpy as np

from experiments.hard2.campaign import hashes, read, write
from experiments.hard3 import campaign as n38
from experiments.hard3.campaign import sign_test
from experiments.hard3.decision import (SubsetEvaluator, enumerate_subset, lower_bound, sample, search,
                                        subsets, trivial)
from experiments.hard4 import campaign as n39
from experiments.hard4.data import BENCH

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'data/reference_results/phase8_decision/n39c_transfer'
P = 2
SEEDS = (0, 1, 2)


def candidates(output=n38.OUTPUT):
    """Every p2 point COBYLA trained in N38, in a fixed order, duplicates removed."""
    points, seen = [], set()
    for row in read(Path(output) / 'protocol.json')['matrix']:
        if row['method'] != 'qaoa' or row['p'] != P:
            continue
        report = read(n38.path_for(row, output))
        for subset, trained in sorted(report.get('training', {}).items()):
            key = tuple(np.round(trained['point'], 12))
            if key not in seen:
                seen.add(key)
                points.append(dict(case=row['case'], subset=subset, point=trained['point']))
    return points


def first_subset(case):
    """The first subset the search loop tries: smallest k >= LB that has a covering subset."""
    return next(subsets(case, k)[0] for k in range(lower_bound(case), len(case['hosts']) + 1)
                if subsets(case, k))


def choose(points, sources):
    """Lowest mean scaled expected energy over source cases; uses no labels."""
    evaluators = []
    for case in sources:
        subset = first_subset(case)
        evaluators.append(SubsetEvaluator(case, subset, enumerate_subset(case, subset)['energy'], P))
    scores = [float(np.mean([e.expectation(c['point']) for e in evaluators])) for c in points]
    return int(np.argmin(scores)), scores


def solve_fixed(case, point):
    """The N38 search loop with fixed angles; task/host input only."""
    domains, probabilities = {}, {}

    def distribution(subset):
        key = tuple(subset)
        if key not in domains:
            domains[key] = trivial(case, subset) if len(subset) == 1 else enumerate_subset(case, subset)
            size = len(domains[key]['energy'])
            probabilities[key] = (np.ones(1) if size == 1 else
                                  SubsetEvaluator(case, subset, domains[key]['energy'], P).probabilities(point))
        return probabilities[key], domains[key]

    return {str(seed): search(case, lambda s: sample(*distribution(s), seed, s)) for seed in SEEDS}


def run(output=OUTPUT):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    n38.checked()
    n39.checked()
    points = candidates()
    started = perf_counter()
    chosen, scores = choose(points, n38.cases())
    point = points[chosen]['point']
    write(output / 'protocol.json', dict(
        status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(), step='N39c (trial)',
        question='QAOA p2 with transferred angles vs p=0 at the same 1024 final shots',
        source='N38 COBYLA p2 points; choose lowest mean scaled expected energy on the N38 cases '
               '(first subset the loop tries); no labels', target='N39 cases, same search loop, seeds 0..2, 1024 shots',
        exploratory=True, input_sha256=hashes([n38.OUTPUT / 'protocol.json', n39.OUTPUT / 'protocol.json']),
        source_sha256=hashes(sorted((ROOT / 'experiments/hard6').glob('*.py')))))
    write(output / 'angles.json', dict(candidates=points, scores=scores, chosen=chosen, point=point,
                                       selection_seconds=perf_counter() - started))
    labels = read(BENCH / 'labels.json')['test']
    rows = []
    for case in n39.cases():
        cid = case['instance_id']
        started = perf_counter()
        outcome = solve_fixed(case, point)
        optimum = labels[cid]['milp_hosts']
        loaded = {m: read(n39.path_for(dict(case=cid, method=m, p=p), n39.OUTPUT))['seeds']
                  for m, p in (('p0', 0), ('qaoa', 2))}
        rows.append(dict(instance_id=cid, group=case['group'], optimum=optimum, time_s=perf_counter() - started,
                         transfer=float(np.mean([o['hosts'] == optimum for o in outcome.values()])),
                         p0=float(np.mean([o['hosts'] == optimum for o in loaded['p0'].values()])),
                         cobyla=float(np.mean([o['hosts'] == optimum for o in loaded['qaoa'].values()])),
                         p_feasible=[a['p_feasible'] for o in outcome.values() for a in o['attempts']],
                         seeds=outcome))
    groups = {}
    for group in sorted({r['group'] for r in rows}) + ['all']:
        members = [r for r in rows if group == 'all' or r['group'] == group]
        groups[group] = {m: float(np.mean([r[m] for r in members])) for m in ('transfer', 'p0', 'cobyla')}
    result = dict(point=point, optimal_rate=groups,
                  transfer_vs_p0=sign_test([r['transfer'] for r in rows], [r['p0'] for r in rows]),
                  transfer_vs_cobyla=sign_test([r['transfer'] for r in rows], [r['cobyla'] for r in rows]),
                  not_found=sum(o['found'] is False for r in rows for o in r['seeds'].values()))
    write(output / 'result.json', result)
    write(output / 'per_case.json', rows)
    write(output / 'manifest.json', {'files_sha256': hashes(sorted(p for p in output.glob('*.json')
                                                                   if p.name != 'manifest.json'))})
    return result


def main():
    argparse.ArgumentParser().parse_args()
    result = run()
    print(result['optimal_rate']['all'], result['transfer_vs_p0'], result['transfer_vs_cobyla'])


if __name__ == '__main__':
    main()
