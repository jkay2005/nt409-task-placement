"""N39b: budget-matched comparison of QAOA p2 and the p=0 sampler on the N39 cases.

Reads finished N39 runs only; no new simulation. For the p=0 sampler in the N38/N39
search loop, the chance to return the optimum with K uniform shots per subset is exact:
every subset with k < OPT has no feasible state, so the loop always reaches k = OPT, and
it returns OPT hosts iff some size-OPT subset yields a feasible shot:

    P_opt(K) = 1 - prod_s (1 - f_s)^K,   f_s = feasible states / states of subset s.

QAOA's budget counts COBYLA's energy estimates at S shots each, plus the final shots.
MILP labels are used for scoring, as in every summarize step.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from experiments.hard2.campaign import hashes, read, write
from experiments.hard3.campaign import sign_test
from experiments.hard4 import campaign as n39
from experiments.hard4.data import BENCH

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'data/reference_results/phase8_decision/n39b_budget'
SHOTS = 1024
SHOTS_PER_EVALUATION = (100, 1024)
GRID = tuple(SHOTS * 2 ** j for j in range(11))  # 1024 .. 1,048,576


def p0_rate(fractions, shots):
    """Exact P(the p=0 loop returns OPT) given feasible fractions of the size-OPT subsets."""
    fractions = np.asarray(fractions, dtype=float)
    return float(1 - np.prod((1 - fractions) ** shots)) if len(fractions) else 0.0


def qaoa_budget(report, shots_per_evaluation, shots=SHOTS):
    """Shots one seed of the QAOA loop costs: COBYLA estimates plus final shots per attempt."""
    attempts = np.mean([len(seed['attempts']) for seed in report['seeds'].values()])
    return shots_per_evaluation * report['nfev_total'] + shots * attempts


def case_inputs(output=n39.OUTPUT):
    n39.checked(output)
    labels = read(BENCH / 'labels.json')['test']
    rows = []
    for case in n39.cases():
        cid = case['instance_id']
        optimum = labels[cid]['milp_hosts']
        exhaustive = read(n39.path_for(dict(case=cid, method='exhaustive', p=0), output))
        fractions = [d['feasible_states'] / d['states'] for d in exhaustive['diagnostics'] if d['k'] == optimum]
        qaoa = read(n39.path_for(dict(case=cid, method='qaoa', p=2), output))
        p0 = read(n39.path_for(dict(case=cid, method='p0', p=0), output))
        rows.append(dict(instance_id=cid, group=case['group'], optimum=optimum, fractions=fractions,
                         qaoa_p2=float(np.mean([s['hosts'] == optimum for s in qaoa['seeds'].values()])),
                         p0_observed=float(np.mean([s['hosts'] == optimum for s in p0['seeds'].values()])),
                         budget={str(s): qaoa_budget(qaoa, s) for s in SHOTS_PER_EVALUATION},
                         nfev_total=qaoa['nfev_total']))
    return rows


def run(output=OUTPUT):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    write(output / 'protocol.json', dict(
        status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(), step='N39b',
        question='does QAOA p2 beat the p=0 sampler when p=0 gets the same total shot budget?',
        source='N39 runs (exhaustive diagnostics, qaoa_p2, p0); no new simulation',
        p0_rate='exact: 1 - prod over size-OPT subsets of (1 - feasible fraction)^K',
        qaoa_budget='S * nfev_total + 1024 * mean attempts per seed; S in shots_per_evaluation',
        shots_per_evaluation=list(SHOTS_PER_EVALUATION), grid=list(GRID),
        decision='paired one-sided sign test, QAOA p2 > p=0 at matched budget, alpha 0.05, per S; '
                 'break-even K = smallest grid K where mean p=0 rate >= QAOA p2 mean rate',
        input_sha256=hashes(sorted(n39.OUTPUT.glob('*.json')) + [BENCH / 'labels.json']),
        source_sha256=hashes(sorted((ROOT / 'experiments/hard5').glob('*.py')))))
    rows = case_inputs()
    qaoa = [r['qaoa_p2'] for r in rows]
    curve = {str(k): float(np.mean([p0_rate(r['fractions'], k) for r in rows])) for k in GRID}
    by_group = {}
    for group in sorted({r['group'] for r in rows}):
        members = [r for r in rows if r['group'] == group]
        by_group[group] = dict(qaoa_p2=float(np.mean([r['qaoa_p2'] for r in members])),
                               **{f'p0_K{k}': float(np.mean([p0_rate(r['fractions'], k) for r in members]))
                                  for k in (GRID[0], GRID[1], GRID[2], GRID[4])})
    matched = {}
    for s in SHOTS_PER_EVALUATION:
        rates = [p0_rate(r['fractions'], r['budget'][str(s)]) for r in rows]
        matched[str(s)] = dict(mean_budget_shots=float(np.mean([r['budget'][str(s)] for r in rows])),
                               p0_matched_mean=float(np.mean(rates)), test=sign_test(qaoa, rates))
    target = float(np.mean(qaoa))
    break_even = next((k for k in GRID if curve[str(k)] >= target), None)
    check = dict(p0_exact_K1024=curve[str(GRID[0])],
                 p0_observed_3_seeds=float(np.mean([r['p0_observed'] for r in rows])))
    result = dict(qaoa_p2_mean=target, mean_nfev_total=float(np.mean([r['nfev_total'] for r in rows])),
                  p0_curve=curve, break_even_shots=break_even, matched=matched, by_group=by_group,
                  formula_check=check)
    write(output / 'result.json', result)
    write(output / 'per_case.json', [dict(r, p0_exact={str(k): p0_rate(r['fractions'], k) for k in GRID})
                                     for r in rows])
    write(output / 'manifest.json', {'files_sha256': hashes(sorted(p for p in output.glob('*.json')
                                                                   if p.name != 'manifest.json'))})
    return result


def main():
    argparse.ArgumentParser().parse_args()
    result = run()
    print({k: result[k] for k in ('qaoa_p2_mean', 'break_even_shots', 'formula_check')})
    for s, m in result['matched'].items():
        print(f"S={s}: budget {m['mean_budget_shots']:.0f} shots, p0 {m['p0_matched_mean']:.3f}, "
              f"QAOA wins/ties/losses {m['test']['win']}/{m['test']['tie']}/{m['test']['loss']}, p={m['test']['p']}")


if __name__ == '__main__':
    main()
