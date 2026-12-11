"""N39 fresh four-host dataset (nt409_hard_v3) and its classical/RL baselines.

Same generator and acceptance rule as N31/N36, a seed range no earlier step used,
and the same group mix as N38. Baselines see solver input only.
"""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from experiments.hard import instances as n31
from experiments.hard2 import instances as n36
from experiments.hard2.campaign import hashes, read, write
from src.classical_baselines import solve_heuristic, solve_milp

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / 'data/benchmarks/nt409_hard_v3'
BASELINES = ROOT / 'data/reference_results/phase8_decision/n39_baselines'
RL = ROOT / 'data/reference_results/phase7_hard/n33b_rl'
OLD = (ROOT / 'data/benchmarks/nt409_hard_v1/dataset.json', ROOT / 'data/benchmarks/nt409_hard_v2/dataset.json')
# group: ((tasks, hosts), rho targets, cases per (rho, correlation) cell)
GROUPS = {'S25': ((7, 4), (0.9, 0.95), 6), 'L3H': ((8, 4), (0.9, 0.95), 6),
          'L3': ((8, 4), (0.6, 0.75, 0.9), 4), 'L4': ((10, 4), (0.6, 0.75, 0.9), 4)}
CORRELATIONS = ('anti', 'pos')
SEED_START, STRIDE = 9_000_000, 10_000


def generate(group, rho, correlation, seed):
    """The N31 generator; N36's copy only adds size keys, L4 comes from N31."""
    case = (n31.generate_instance('L4', rho, correlation, seed) if group == 'L4'
            else n36.generate_instance('S25' if group == 'S25' else 'L3', rho, correlation, seed))
    assert (len(case['tasks']), len(case['hosts'])) == GROUPS[group][0]
    case['instance_id'] = f'{group}_{rho}_{correlation}_{seed}'
    return case


def signature(case):
    return json.dumps([case['tasks'], case['hosts']], sort_keys=True)


def cells():
    for group, (_, rhos, count) in GROUPS.items():
        for rho in rhos:
            for correlation in CORRELATIONS:
                yield group, rho, correlation, count


def build(output=BENCH):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    seen = {signature(c) for path in OLD for c in read(path)}
    cases, labels, counts = [], {}, {}
    for number, (group, rho, correlation, count) in enumerate(cells()):
        first = SEED_START + number * STRIDE
        accepted, rejected = [], {}
        for seed in range(first, first + STRIDE):
            case = generate(group, rho, correlation, seed)
            diversity = n31._diversity(case)
            if ((diversity['pearson_r'] if correlation == 'pos' else -diversity['pearson_r']) < 0.6
                    or diversity['duplicate_pair_rate'] >= 0.4):
                rejected['diversity'] = rejected.get('diversity', 0) + 1
                continue
            if signature(case) in seen:
                rejected['duplicate_of_earlier_benchmark'] = rejected.get('duplicate_of_earlier_benchmark', 0) + 1
                continue
            milp = solve_milp(case, time_limit_seconds=30)
            if milp['status'] != 'optimal':
                rejected[milp['status']] = rejected.get(milp['status'], 0) + 1
                continue
            n, m = GROUPS[group][0]
            case.update(group=group, size=group, rho_target=rho, correlation=correlation, seed=seed, qubits=n * (m - 1) + m,
                        rho_achieved=max(sum(t[r] for t in case['tasks']) / sum(h[r] for h in case['hosts'])
                                         for r in ('cpu', 'ram')), **diversity)
            labels[case['instance_id']] = n31._label(n31.load_solver_input(case), milp)
            seen.add(signature(case))
            accepted.append(case)
            if len(accepted) == count:
                break
        if len(accepted) != count:
            raise RuntimeError(f'Insufficient accepted cases: {group}/{rho}/{correlation}')
        cases.extend(accepted)
        counts[f'{group}_{rho}_{correlation}'] = dict(accepted=count, first_seed=first, rejected=rejected)
        print(f'{group} {rho} {correlation}: {count} accepted', flush=True)
    assert len(cases) == 96
    write(output / 'dataset.json', cases)
    write(output / 'labels.json', {'test': labels})
    write(output / 'protocol.json', dict(
        status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(), step='N39',
        generator=n31.GENERATOR_VERSION, groups={k: dict(shape=v[0], rho_targets=v[1], per_cell=v[2])
                                                 for k, v in GROUPS.items()},
        correlations=CORRELATIONS, seed_start=SEED_START, cell_seed_stride=STRIDE,
        acceptance='N31 diversity rule, not identical to any v1/v2 case, MILP optimal within 30 s',
        counts=counts, runtime_seconds=time.perf_counter() - started))
    write(output / 'manifest.json', {'files_sha256': hashes(sorted(output.glob('*.json')))})
    return cases


def baselines(output=BASELINES, bench=BENCH):
    """FF, BFD and the frozen N33b RL policies (greedy), on solver input only."""
    import torch  # RL policies need torch; imported here so the rest runs without it
    from experiments.rl_hard import agents
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    protocol = read(RL / 'protocol.json')
    models = {(name, seed): torch.load(RL / f'{name}_s{seed}.pt', map_location='cpu', weights_only=False)['model']
              for name in protocol['algorithms'] for seed in protocol['seeds']}
    rows = []
    for case in read(Path(bench) / 'dataset.json'):
        instance = n31.load_solver_input(case)
        for name in ('FirstFit', 'BFD'):
            start = time.perf_counter()
            result = solve_heuristic(instance, name)
            rows.append(dict(instance_id=case['instance_id'], policy=name, seed='',
                             hosts=result['objective'] if result['found_valid'] else '',
                             feasible=bool(result['found_valid']), time_s=time.perf_counter() - start))
        for (name, seed), model in models.items():
            start = time.perf_counter()
            result = agents.greedy(model, instance)
            rows.append(dict(instance_id=case['instance_id'], policy=name, seed=seed,
                             hosts=result['objective'] if result['found_valid'] else '',
                             feasible=bool(result['found_valid']), time_s=time.perf_counter() - start))
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(output / 'manifest.json', dict(
        bench_sha256=hashes([Path(bench) / 'dataset.json']),
        rl_sha256=hashes([RL / 'protocol.json'] + [RL / f'{n}_s{s}.pt' for n, s in models]),
        files_sha256=hashes([output / 'results.csv'])))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('build', 'baselines'))
    args = parser.parse_args()
    if args.command == 'build':
        build()
    else:
        baselines()


if __name__ == '__main__':
    main()
