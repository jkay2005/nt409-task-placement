"""Final, locked zero-shot evaluation for the RL 5x3 study."""

import csv
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from experiments.rl_5x3 import agents, official
from experiments.rl_5x3.data import load_splits, to_instance
from experiments.rl_5x3.env import PlacementEnv
from experiments.rl_5x3.tune import ROOT, atomic_json
from src.classical_baselines import solve_heuristic, solve_milp
from src.placement import evaluate_placement
from src.validation5x3 import assignment_audit, load_dataset

N29 = ROOT / 'data/reference_results/phase5_classical_validation/t5_20261027T070824197389Z'
OUT = ROOT / 'data/reference_results/phase6_rl5x3/evaluation'
AGENTS = ('linear_q', 'dqn', 'ppo')


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def load_checked_model(agent, seed, root=ROOT):
    """Reject a changed checkpoint before deserializing it."""
    root = Path(root)
    official.read_protocol(root)
    stem = f'{agent}_s{seed}'
    run_path = root / 'data/reference_results/phase6_rl5x3/official/runs' / f'{stem}.json'
    run = json.loads(run_path.read_text(encoding='utf-8'))
    path = run_path.with_suffix('.pt')
    if (run.get('agent') != agent or run.get('seed') != seed or
            run.get('checkpoint') != path.name or
            digest(path) != run.get('checkpoint_sha256')):
        raise ValueError(f'Checkpoint or run mismatch: {stem}')
    model = agents.load(path)
    if model['name'] != agent:
        raise ValueError(f'Checkpoint agent mismatch: {stem}')
    return model, digest(path)


def checked(result, instance, optimum):
    if result['found_valid']:
        audit = evaluate_placement(instance, result['placement'])
        if not audit['feasible'] or audit['objective'] != result['objective']:
            raise ValueError('Placement validation mismatch')
        gap = audit['objective'] - optimum
        if gap < 0:
            raise ValueError('Negative oracle gap')
    else:
        if result['objective'] is not None or result['placement'] is not None:
            raise ValueError('Invalid result contains placement')
        gap = None
    return dict(status=result['status'], objective=result['objective'],
                valid=bool(result['found_valid']), optimal=gap == 0, gap=gap)


def random_exact(instance, optimum):
    """Enumerate legal PlacementEnv actions, with each action equiprobable."""
    env = PlacementEnv(instance)
    cache = {}

    def visit():
        key = tuple(env.placement)
        if key in cache:
            return cache[key]
        if env.done:
            row = checked(env.result(), instance, optimum)
            answer = (float(row['valid']), float(row['optimal']),
                      float(row['gap'] or 0))
        else:
            choices = np.flatnonzero(env.action_mask())
            total = np.zeros(3)
            for action in choices:
                placement, remaining, done, status = (env.placement.copy(),
                    env.remaining.copy(), env.done, env.status)
                env.step(int(action))
                total += visit()
                env.placement, env.remaining, env.done, env.status = (
                    placement, remaining, done, status)
            answer = tuple(total / len(choices))
        cache[key] = answer
        return answer

    valid, optimal, gap_sum = visit()
    return dict(p_valid=valid, p_opt=optimal,
                mean_gap_valid=gap_sum / valid if valid else None)


def wilson(success, n):
    p, z = success / n, 1.959963984540054
    denom = 1 + z*z/n
    half = z * np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / denom
    center = (p + z*z/(2*n)) / denom
    return [float(center-half), float(center+half)]


def bootstrap(values, seed=20261205, baseline=None, samples=10000):
    """Instance resampling; rows are instances, columns are training seeds."""
    values = np.asarray(values, dtype=float)
    if values.ndim == 2:
        values = values.mean(axis=1)
    if baseline is not None:
        values = values - np.asarray(baseline, dtype=float)
    indices = np.random.default_rng(seed).integers(0, len(values), size=(samples, len(values)))
    return np.quantile(values[indices].mean(axis=1), [.025, .975]).tolist()


def summary(rows, records):
    valid = sum(r['valid'] for r in rows)
    optimal = sum(r['optimal'] for r in rows)
    return dict(valid_count=valid, optimal_count=optimal,
                mean_gap_valid=sum(r['gap'] or 0 for r in rows)/valid if valid else None,
                strata={s: sum(r['optimal'] for r, record in zip(rows, records)
                               if record['stratum'] == s)
                        for s in sorted({record['stratum'] for record in records})})


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)


def main(root=ROOT, output=OUT):
    start = perf_counter()
    root, output = Path(root), Path(output)
    protocol = official.read_protocol(root)
    splits = load_splits(root)
    seeds = protocol['official_seeds']
    models, hashes, run_hashes = {}, {}, {}
    for agent in AGENTS:
        for seed in seeds:
            models[agent, seed], hashes[f'{agent}_s{seed}.pt'] = load_checked_model(agent, seed, root)
            run_hashes[f'{agent}_s{seed}.json'] = digest(root / 'data/reference_results/phase6_rl5x3/official/runs' / f'{agent}_s{seed}.json')
    training_path = root / 'data/reference_results/phase6_rl5x3/official/training.json'
    training = json.loads(training_path.read_text(encoding='utf-8'))
    if training['protocol_sha256'] != official.text_sha256(root / 'data/benchmarks/nt409_rl5x3_v1/protocol.json'):
        raise ValueError('Training protocol mismatch')
    train_cost = {f"{r['agent']}_s{r['seed']}": r['train_seconds'] for r in training['runs']}
    if set(train_cost) != {k[:-3] for k in hashes}:
        raise ValueError('Training run set mismatch')
    if any(r['checkpoint_sha256'] != hashes[f"{r['agent']}_s{r['seed']}.pt"]
           for r in training['runs']):
        raise ValueError('Training checkpoint mismatch')
    inputs = {name: digest(path) for name, path in {
        'protocol.json': root / 'data/benchmarks/nt409_rl5x3_v1/protocol.json',
        'splits.json': root / 'data/benchmarks/nt409_rl5x3_v1/splits.json',
        'training.json': training_path,
        **{name: N29 / name for name in ('classical_comparison.csv', 'quantum_comparison.csv', 'control_comparison.csv')},
    }.items()}
    inputs['checkpoints'] = hashes
    inputs['run_json'] = run_hashes
    held = splits['heldout']
    cases = [to_instance(r) for r in held]
    methods = {}
    for method in ('FirstFit', 'BFD', 'MILP'):
        methods[method] = [checked(solve_milp(case) if method == 'MILP' else
                                   solve_heuristic(case, method), case, record['optimum'])
                           for case, record in zip(cases, held)]
        if method == 'MILP' and any(not r['optimal'] for r in methods[method]):
            raise ValueError('Held-out MILP disagrees with oracle')
    for agent in AGENTS:
        for seed in seeds:
            methods[f'{agent}_s{seed}'] = [checked(agents.greedy(models[agent, seed], case),
                                                   case, record['optimum'])
                                          for case, record in zip(cases, held)]
    random_rows = [random_exact(case, record['optimum']) for case, record in zip(cases, held)]
    heldout = {}
    csv_rows = []
    for method, rows in methods.items():
        metrics = summary(rows, held)
        metrics['ci95'] = wilson(metrics['optimal_count'], len(held))
        heldout[method] = metrics
        csv_rows.append(dict(method=method, **metrics))
    heldout['random'] = dict(valid_count=sum(r['p_valid'] for r in random_rows),
                              optimal_count=sum(r['p_opt'] for r in random_rows),
                              mean_gap_valid=sum(r['p_valid']*r['mean_gap_valid'] for r in random_rows if r['p_valid']) / sum(r['p_valid'] for r in random_rows),
                              strata={s: sum(r['p_opt'] for r, record in zip(random_rows, held) if record['stratum'] == s)
                                      for s in sorted({x['stratum'] for x in held})}, ci95=None)
    csv_rows.append(dict(method='random', **heldout['random']))
    paired = {}
    ff = np.array([r['optimal'] for r in methods['FirstFit']], dtype=float)
    for agent in AGENTS:
        group = [methods[f'{agent}_s{seed}'] for seed in seeds]
        optimal = np.array([[r['optimal'] for r in rows] for rows in group], dtype=float).T
        valid = np.array([[r['valid'] for r in rows] for rows in group], dtype=float).T
        counts = np.sum(optimal, axis=0).tolist()
        valids = np.sum(valid, axis=0).tolist()
        gaps = [r['gap'] for rows in group for r in rows if r['valid']]
        strata = {s: [heldout[f'{agent}_s{seed}']['strata'][s] for seed in seeds]
                  for s in heldout['FirstFit']['strata']}
        metrics = dict(per_seed_optimal_counts=dict(zip(map(str, seeds), counts)),
                       per_seed_valid_counts=dict(zip(map(str, seeds), valids)),
                       valid_count=float(np.mean(valids)), optimal_count=float(np.mean(counts)),
                       mean_gap_valid=float(np.mean(gaps)) if gaps else None,
                       median_optimal_count=float(np.median(counts)), mean_optimal_count=float(np.mean(counts)),
                       median_valid_count=float(np.median(valids)), mean_valid_count=float(np.mean(valids)),
                       strata={s: dict(per_seed=dict(zip(map(str, seeds), values)),
                                       median=float(np.median(values)), mean=float(np.mean(values)))
                               for s, values in strata.items()},
                       ci95=bootstrap(optimal))
        heldout[agent] = metrics
        csv_rows.append(dict(method=agent, valid_count=metrics['mean_valid_count'],
                             optimal_count=metrics['mean_optimal_count'], mean_gap_valid=metrics['mean_gap_valid'],
                             strata={s: metrics['strata'][s]['mean'] for s in strata}, ci95=metrics['ci95'],
                             median_optimal_count=metrics['median_optimal_count'],
                             median_valid_count=metrics['median_valid_count']))
        majority = optimal.sum(axis=1) >= 3
        paired[agent] = dict(difference=float(optimal.mean()-ff.mean()),
                             ci95=bootstrap(optimal, baseline=ff),
                             rl_majority_only=int(np.sum(majority & (ff == 0))),
                             firstfit_only=int(np.sum(~majority & (ff == 1))))
    dataset = load_dataset(root)
    frozen_cases = [dataset['development_instance'], *dataset['validation_instances']]
    classical = {(r['instance_id'], r['algorithm']): r for r in csv.DictReader(
        (N29 / 'classical_comparison.csv').open(newline='', encoding='utf-8-sig'))}
    frozen, frozen_csv, timing = {}, [], {}
    for case in frozen_cases:
        case_id = case['instance_id']
        optimum = assignment_audit(case)['optimum']
        frozen[case_id], timing[case_id] = {}, {}
        for method in ('FirstFit', 'BFD', 'MILP'):
            row = checked(solve_milp(case) if method == 'MILP' else solve_heuristic(case, method), case, optimum)
            source = classical[case_id, method]
            expected = int(source['objective']) if source['objective'] else None
            if row['objective'] != expected:
                raise ValueError(f'Frozen classical mismatch: {case_id} {method}')
            frozen[case_id][method] = row
            frozen_csv.append(dict(case=case_id, method=method, **row))
        frozen[case_id]['random'] = random_exact(case, optimum)
        frozen_csv.append(dict(case=case_id, method='random', **frozen[case_id]['random']))
        for agent in AGENTS:
            for seed in seeds:
                name = f'{agent}_s{seed}'
                model = models[agent, seed]
                row = checked(agents.greedy(model, case), case, optimum)
                checked(agents.greedy(model, case), case, optimum)  # warm-up before timing
                repeats = []
                for _ in range(5):
                    tick = perf_counter()
                    timed = agents.greedy(model, case)
                    repeats.append(perf_counter()-tick)
                    checked(timed, case, optimum)
                timing[case_id][name] = float(np.median(repeats))
                frozen[case_id][name] = row
                frozen_csv.append(dict(case=case_id, method=name, **row,
                                       inference_seconds=timing[case_id][name]))
        ppo = {}
        for seed in seeds:
            rolls = [checked(agents.sample(models['ppo', seed], case, seed*100000+k), case, optimum)
                     for k in range(1024)]
            ppo[str(seed)] = dict(p_valid=sum(r['valid'] for r in rolls)/1024,
                                  p_opt=sum(r['optimal'] for r in rolls)/1024,
                                  best_valid_objective=min((r['objective'] for r in rolls if r['valid']), default=None))
        frozen[case_id]['ppo_stochastic'] = dict(per_seed=ppo,
            mean_p_valid=float(np.mean([r['p_valid'] for r in ppo.values()])),
            mean_p_opt=float(np.mean([r['p_opt'] for r in ppo.values()])),
            best_valid_objective=min((r['best_valid_objective'] for r in ppo.values()
                                      if r['best_valid_objective'] is not None), default=None))
        frozen_csv.append(dict(case=case_id, method='ppo_stochastic', **{
            k: v for k, v in frozen[case_id]['ppo_stochastic'].items() if k != 'per_seed'}))
        frozen_csv.extend(dict(case=case_id, method=f'ppo_stochastic_s{seed}', **ppo[str(seed)])
                          for seed in seeds)
    quantum = [dict(instance_id=r['instance_id'], variant=r['variant'], p_valid=float(r['p_valid']),
                    p_opt=float(r['p_opt']), source_campaign=r['source_campaign'])
               for r in csv.DictReader((N29 / 'quantum_comparison.csv').open(newline='', encoding='utf-8-sig'))
               if r['p'] == '2']
    controls = [dict(instance_id=r['instance_id'], method=r['method'], p_valid=float(r['p_valid']),
                     p_opt=float(r['p_opt'])) for r in csv.DictReader(
                         (N29 / 'control_comparison.csv').open(newline='', encoding='utf-8-sig'))]
    frozen_csv.extend(dict(case=r['instance_id'], method=f"qaoa_{r['variant']}_p2",
                           p_valid=r['p_valid'], p_opt=r['p_opt'], source_campaign=r['source_campaign'])
                      for r in quantum)
    frozen_csv.extend(dict(case=r['instance_id'], method=r['method'],
                           p_valid=r['p_valid'], p_opt=r['p_opt']) for r in controls)
    negatives = {}
    for record in splits['negative']:
        case = to_instance(record)
        rows = {method: solve_milp(case) if method == 'MILP' else solve_heuristic(case, method)
                for method in ('FirstFit', 'BFD', 'MILP')}
        rows.update({f'{agent}_s{seed}': agents.greedy(models[agent, seed], case)
                     for agent in AGENTS for seed in seeds})
        if any(row['found_valid'] for row in rows.values()):
            raise ValueError(f'Feasible negative case: {record["id"]}')
        negatives[record['id']] = {name: row['status'] for name, row in rows.items()}
    output.mkdir(parents=True, exist_ok=True)
    result = dict(inputs_sha256=inputs, train_cost=dict(parallel_workers=training['parallel_workers'],
                  train_seconds=train_cost), heldout=heldout, paired=paired, frozen=frozen,
                  quantum_p2=quantum, controls=controls, negatives=negatives,
                  timing=dict(inference_seconds=timing, evaluation_seconds=perf_counter()-start))
    atomic_json(output / 'results.json', result)
    write_csv(output / 'heldout_comparison.csv', csv_rows)
    write_csv(output / 'frozen_comparison.csv', frozen_csv)
    print(f'Evaluation complete: {len(held)} held-out, {len(frozen_cases)} frozen, {len(negatives)} negative; {result["timing"]["evaluation_seconds"]:.1f}s')
    return result


if __name__ == '__main__':
    main()
