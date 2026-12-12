"""N40: confirm the N39c transferred-angle signal on fresh cases, hypotheses frozen first.

One p2 angle vector, chosen in N39c from N38 runs without labels, is used on every case.
The search loop, shots and seeds are those of N38/N39 (experiments.hard3, unchanged), so a
target case costs QAOA and the p=0 sampler the same shots per subset. MILP labels and
baselines are read in summarize() only.
"""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np

from experiments.hard import instances as n31
from experiments.hard2.campaign import read, write
from experiments.hard3 import campaign as n38
from experiments.hard3.campaign import sign_test, solve_case
from experiments.hard3.decision import PENALTIES, SHOTS, SubsetEvaluator, enumerate_subset, trivial
from experiments.hard4 import data as n39_data
from experiments.hard5.budget import p0_rate
from experiments.hard6 import transfer
from src.classical_baselines import solve_milp

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / 'data/benchmarks/nt409_hard_v4'
PHASE = ROOT / 'data/reference_results/phase8_decision'
BASELINES = PHASE / 'n40_baselines'
OUTPUT = PHASE / 'n40_transfer'
ANGLES = transfer.OUTPUT / 'angles.json'
EARLIER = tuple(ROOT / f'data/benchmarks/nt409_hard_{v}/dataset.json' for v in ('v1', 'v2', 'v3'))
# Same group mix as N39, three times the cases per (rho, correlation) cell.
PER_CELL = {group: 3 * count for group, (_, _, count) in n39_data.GROUPS.items()}
TOTAL = 288
SEED_START, STRIDE = 40_000_000, 10_000
SHOTS_PER_EVALUATION = (100, 1024)
HYPOTHESES = {
    'H1': 'QAOA p2 with the one transferred angle > p=0 sampler, same loop and shots per subset',
    'H2': 'QAOA p2 with the one transferred angle > max(FF, BFD)',
    'H3': 'QAOA p2 with the one transferred angle > best RL per case: max(DQN, PPO mean over seeds 70-72)',
}


def hashes(paths):
    """SHA256 with CRLF read as LF, so a fresh Git checkout does not break the check."""
    return {Path(p).relative_to(ROOT).as_posix():
            hashlib.sha256(Path(p).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for p in paths}


def build(output=BENCH):
    """Fresh cases: N39 generator and acceptance rule, unused seeds, no copy of v1-v3."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = perf_counter()
    seen = {n39_data.signature(c) for path in EARLIER for c in read(path)}
    cases, labels, counts = [], {}, {}
    for number, (group, rho, correlation, _) in enumerate(n39_data.cells()):
        first, accepted, rejected = SEED_START + number * STRIDE, 0, Counter()
        for seed in range(first, first + STRIDE):
            case = n39_data.generate(group, rho, correlation, seed)
            diversity = n31._diversity(case)
            if ((diversity['pearson_r'] if correlation == 'pos' else -diversity['pearson_r']) < 0.6
                    or diversity['duplicate_pair_rate'] >= 0.4):
                rejected['diversity'] += 1
                continue
            if n39_data.signature(case) in seen:
                rejected['duplicate_of_earlier_benchmark'] += 1
                continue
            milp = solve_milp(case, time_limit_seconds=30)
            if milp['status'] != 'optimal':
                rejected[milp['status']] += 1
                continue
            n, m = n39_data.GROUPS[group][0]
            case.update(group=group, size=group, rho_target=rho, correlation=correlation, seed=seed,
                        qubits=n * (m - 1) + m,
                        rho_achieved=max(sum(t[r] for t in case['tasks']) / sum(h[r] for h in case['hosts'])
                                         for r in ('cpu', 'ram')), **diversity)
            labels[case['instance_id']] = n31._label(n31.load_solver_input(case), milp)
            seen.add(n39_data.signature(case))
            cases.append(case)
            accepted += 1
            if accepted == PER_CELL[group]:
                break
        if accepted != PER_CELL[group]:
            raise RuntimeError(f'Insufficient accepted cases: {group}/{rho}/{correlation}')
        counts[f'{group}_{rho}_{correlation}'] = dict(accepted=accepted, first_seed=first, rejected=dict(rejected))
        print(f'{group} {rho} {correlation}: {accepted} accepted', flush=True)
    assert len(cases) == TOTAL
    write(output / 'dataset.json', cases)
    write(output / 'labels.json', {'test': labels})
    write(output / 'protocol.json', dict(
        status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(), step='N40',
        generator=n31.GENERATOR_VERSION, per_cell=PER_CELL, seed_start=SEED_START, cell_seed_stride=STRIDE,
        acceptance='N31 diversity rule, not identical to any v1/v2/v3 case, MILP optimal within 30 s',
        counts=counts, runtime_seconds=perf_counter() - started))
    return cases


def source_hashes():
    folders = [f'experiments/hard{i}' for i in ('', 2, 3, 4, 5, 6, 7)] + ['src']
    return hashes(p for f in folders for p in sorted((ROOT / f).glob('*.py')))


def input_hashes():
    return hashes(sorted(BENCH.glob('*.json')) + sorted(BASELINES.glob('*')) + [ANGLES, n38.OUTPUT / 'protocol.json'])


def freeze(output=OUTPUT):
    output = Path(output)
    if not (BASELINES / 'results.csv').exists():
        raise FileNotFoundError('Run the N40 baselines before freezing')
    output.mkdir(parents=True, exist_ok=False)
    write(output / 'protocol.json', dict(
        status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(), step='N40',
        question='does QAOA p2 with one transferred angle beat p=0 at equal target shots on fresh cases?',
        benchmark='nt409_hard_v4', cases=[c['instance_id'] for c in read(BENCH / 'dataset.json')],
        point=read(ANGLES)['point'], angle_source='N39c choice from N38 runs, no labels; not re-chosen here',
        methods=['exhaustive', 'p0', 'transfer'], penalties=PENALTIES, shots=SHOTS, seeds=list(transfer.SEEDS),
        hypotheses=HYPOTHESES, primary='H1',
        hypothesis_test='paired per case on the mean optimal indicator over seeds; one-sided sign test (ties '
                        'dropped), alpha 0.05; H2 counts only if H1 passes, H3 only if H2 passes',
        sample_size='288: power 0.87 at 22% wins / 12% losses, ~1.00 at the N39c rates (26% / 9%)',
        failures='a failed run stays in the record and scores as not optimal',
        secondary='descriptive: exact rates without shot noise, feasible-shot amplification, p=0 break-even '
                  'shots, and the one-time angle cost spread over target cases; COBYLA per case is not rerun',
        shots_per_evaluation=list(SHOTS_PER_EVALUATION),
        simulator='exact domain subspace, no noise', input_sha256=input_hashes(), source_sha256=source_hashes(),
        package_versions={n: version(n) for n in ('numpy', 'scipy', 'qiskit', 'qiskit-optimization', 'torch')}))


def checked(output=OUTPUT):
    protocol = read(Path(output) / 'protocol.json')
    if protocol['status'] != 'FROZEN' or protocol['source_sha256'] != source_hashes():
        raise ValueError('Frozen source changed')
    if protocol['input_sha256'] != input_hashes():
        raise ValueError('Frozen input changed')
    return protocol


def solve(case, point):
    """Every method on one case, from task/host input only, plus feasible mass per subset."""
    exhaustive = solve_case(case, 'exhaustive', 0)
    diagnostics = []
    for d in exhaustive['diagnostics']:
        subset = d['subset']
        domain = trivial(case, subset) if len(subset) == 1 else enumerate_subset(case, subset)
        angled = (np.ones(1) if len(subset) == 1 else
                  SubsetEvaluator(case, subset, domain['energy'], transfer.P).probabilities(point))
        diagnostics.append(dict(d, p_feasible_uniform=d['feasible_states'] / d['states'],
                                p_feasible_transfer=float(angled @ domain['feasible'])))
    return dict(exhaustive=exhaustive['seeds'], p0=solve_case(case, 'p0', 0)['seeds'],
                transfer=transfer.solve_fixed(case, point), diagnostics=diagnostics)


def run(output=OUTPUT):
    output = Path(output)
    protocol = checked(output)
    for case in read(BENCH / 'dataset.json'):
        path = output / 'runs' / f"{case['instance_id']}.json"
        if path.exists():
            continue
        started = perf_counter()
        try:
            report = dict(status='done', **solve(case, protocol['point']))
        except Exception as error:  # kept in the record, scored as not optimal
            report = dict(status='failed', error=f'{type(error).__name__}: {error}')
        path.parent.mkdir(exist_ok=True)
        write(path, dict(report, instance_id=case['instance_id'], time_s=perf_counter() - started))
        print(case['instance_id'], report['status'], f'{perf_counter() - started:.1f}s', flush=True)


def baseline_rates(labels):
    values = defaultdict(list)
    with (BASELINES / 'results.csv').open(encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            values[row['policy'], row['instance_id']].append(
                row['hosts'] != '' and int(row['hosts']) == labels[row['instance_id']]['milp_hosts'])
    rate = {key: float(np.mean(v)) for key, v in values.items()}
    return {c: dict(best_ffbfd=max(rate['FirstFit', c], rate['BFD', c]),
                    best_rl=max(rate['dqn', c], rate['ppo', c])) for c in labels}


def break_even(fractions, target):
    """Smallest K where the exact mean p=0 rate reaches target; fractions is one list per case."""
    def mean(k):
        return float(np.mean([p0_rate(f, k) for f in fractions]))
    low, high = 0, 1
    while mean(high) < target:
        low, high = high, high * 2
        if high > 1 << 40:
            return None
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if mean(middle) >= target else (middle, high)
    return high


def angle_evaluations():
    """Energy evaluations spent once on the angle: N38 p2 COBYLA runs plus the N39c choice."""
    cobyla = sum(read(n38.path_for(row, n38.OUTPUT)).get('nfev_total') or 0
                 for row in read(n38.OUTPUT / 'protocol.json')['matrix']
                 if row['method'] == 'qaoa' and row['p'] == transfer.P)
    sources = len(read(n38.OUTPUT / 'protocol.json')['cases'])
    return dict(cobyla=cobyla, choice=len(read(ANGLES)['candidates']) * sources)


def summarize(output=OUTPUT):
    output = Path(output)
    protocol = checked(output)
    labels = read(BENCH / 'labels.json')['test']
    base = baseline_rates(labels)
    methods = ('exhaustive', 'p0', 'transfer')
    rows, ratios, outcomes = [], [], defaultdict(Counter)
    subsets = false_minimum = 0
    for case in read(BENCH / 'dataset.json'):
        cid = case['instance_id']
        optimum = labels[cid]['milp_hosts']
        report = read(output / 'runs' / f'{cid}.json')  # raises while a run is pending
        row = dict(instance_id=cid, group=case['group'], optimum=optimum, status=report['status'], **base[cid])
        for method in methods:
            seeds = report.get(method, {})
            row[method] = float(np.mean([s['hosts'] == optimum for s in seeds.values()])) if seeds else 0.
            for s in seeds.values():
                outcomes[method]['NOT_FOUND' if not s['found'] else f"gap{s['hosts'] - optimum}"] += 1
        diagnostics = report.get('diagnostics', [])
        subsets += len(diagnostics)
        false_minimum += sum(d['false_minimum'] for d in diagnostics)
        ratios += [d['p_feasible_transfer'] / d['p_feasible_uniform'] for d in diagnostics
                   if d['feasible_states'] and len(d['subset']) > 1]
        for name in ('uniform', 'transfer'):
            row[f'fractions_{name}'] = [d[f'p_feasible_{name}'] for d in diagnostics if d['k'] == optimum]
            row[f'exact_{name}'] = p0_rate(row[f'fractions_{name}'], SHOTS)
        row['attempts'] = float(np.mean([len(s['attempts']) for s in report['transfer'].values()])
                                ) if 'transfer' in report else 0.
        rows.append(row)
    columns = methods + ('best_ffbfd', 'best_rl', 'exact_uniform', 'exact_transfer')
    rates = {g: {c: float(np.mean([r[c] for r in rows if g in ('all', r['group'])])) for c in columns}
             for g in (*PER_CELL, 'all')}
    ours = [r['transfer'] for r in rows]
    hypotheses, gate = {}, True
    for key, rival in (('H1', 'p0'), ('H2', 'best_ffbfd'), ('H3', 'best_rl')):
        test = sign_test(ours, [r[rival] for r in rows])
        gate = gate and test['passed']
        hypotheses[key] = dict(test, statement=HYPOTHESES[key], confirmed=gate)
    exact = rates['all']['exact_transfer']
    fractions = [r['fractions_uniform'] for r in rows]
    even = break_even(fractions, exact)
    evaluations, attempts = angle_evaluations(), float(np.mean([r['attempts'] for r in rows]))
    amortised = {}
    for s in SHOTS_PER_EVALUATION:
        once = s * sum(evaluations.values())
        matched = SHOTS + once / len(rows) / attempts
        amortised[str(s)] = dict(one_time_shots=once, p0_shots_per_subset_matched=matched,
                                 p0_rate_matched=float(np.mean([p0_rate(f, matched) for f in fractions])),
                                 cases_to_repay=once / ((even - SHOTS) * attempts) if even > SHOTS else None)
    summary = dict(
        cases=len(rows), failed=sum(r['status'] != 'done' for r in rows), optimal_rate=rates, outcomes=outcomes,
        encoding=dict(subsets=subsets, false_minimum=false_minimum),
        amplification=dict(median=float(np.median(ratios)), p10=float(np.percentile(ratios, 10)),
                           p90=float(np.percentile(ratios, 90)), above_one=float(np.mean(np.array(ratios) > 1)),
                           subsets=len(ratios)),
        p0_break_even_shots=even, mean_attempts=attempts, angle_evaluations=evaluations, amortised=amortised)
    write(output / 'hypotheses.json', hypotheses)
    write(output / 'summary.json', summary)
    write(output / 'per_case.json', rows)
    write(output / 'manifest.json', {'files_sha256': hashes(
        sorted(p for p in output.rglob('*.json') if p.name != 'manifest.json'))})
    return hypotheses, summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('build', 'baselines', 'freeze', 'run', 'summarize'))
    command = parser.parse_args().command
    if command == 'baselines':
        n39_data.baselines(BASELINES, BENCH)
    elif command == 'summarize':
        hypotheses, summary = summarize()
        for key, h in hypotheses.items():
            print(key, {k: h[k] for k in ('win', 'tie', 'loss', 'ours_mean', 'theirs_mean', 'p', 'confirmed')})
        for key, value in summary.items():
            print(key, value)
    else:
        {'build': build, 'freeze': freeze, 'run': run}[command]()


if __name__ == '__main__':
    main()
