"""Two-stage, frozen-grid tuning on train and tune only."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from experiments.rl_5x3.agents import DEFAULTS, merged_config, train
from experiments.rl_5x3.data import SPLITS_HASH, load_splits, to_instance
from experiments.rl_5x3.figures import plot_tuning
from experiments.rl_5x3.pilot import greedy_episode, rates
from src.classical_baselines import solve_heuristic
from src.validation5x3 import assignment_audit, load_dataset


ROOT = Path(__file__).resolve().parents[2]
STEPS = 300000
EVAL_EVERY = 25000
GRID_VALUES = {
    'linear_q': {'linear_lr': (.03, .01), 'epsilon_end': (.05, .2),
                 'epsilon_half_fraction': (.5, .8)},
    'dqn': {'dqn_lr': (1e-3, 3e-4), 'dqn_target_sync': (500, 2000),
            'dqn_update_every': (2, 1)},
    'ppo': {'ppo_lr': (3e-4, 1e-3), 'ppo_entropy': (.01, .001),
            'ppo_epochs': (4, 10)},
}
GRID = {agent: [dict(zip(values, choice)) for choice in product(*values.values())]
        for agent, values in GRID_VALUES.items()}
RULE = ('Stage 1: seed 70; descending final tune optimal count, valid count, '
        'mean return; then lower config index. Stage 2: config 0 plus two best '
        'others; seeds 60 and 61 only; descending summed final optimal count, '
        'summed valid count, mean return; then lower config index.')


def text_sha256(path):
    return sha256(Path(path).read_text(encoding='utf-8').encode('utf-8')).hexdigest()


def source_hashes(root):
    return {name: text_sha256(Path(root) / 'experiments/rl_5x3' / name)
            for name in ('agents.py', 'env.py', 'data.py')}


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def final_score(run):
    return run['curve'][-1]


def stage1_ranking(runs):
    return sorted(runs, key=lambda r: (-final_score(r)['optimal_count'],
                                      -final_score(r)['valid_count'],
                                      -final_score(r)['mean_return'], r['config_index']))


def finalists(runs):
    ranked = stage1_ranking(runs)
    return [0, *[r['config_index'] for r in ranked if r['config_index'] != 0][:2]]


def stage2_ranking(runs):
    groups = {}
    for run in runs:
        if run['seed'] in (60, 61):
            groups.setdefault(run['config_index'], []).append(run)
    if any(sorted(r['seed'] for r in rows) != [60, 61] for rows in groups.values()):
        raise ValueError('Stage 2 needs seeds 60 and 61 for every finalist.')
    def key(item):
        index, rows = item
        return (-sum(final_score(r)['optimal_count'] for r in rows),
                -sum(final_score(r)['valid_count'] for r in rows),
                -sum(final_score(r)['mean_return'] for r in rows) / 2, index)
    return [index for index, _ in sorted(groups.items(), key=key)]


def run_one(agent, index, seed, steps=STEPS, root=ROOT, output=None,
            config_override=None):
    root = Path(root)
    output = Path(output) if output is not None else root / 'data/reference_results/phase6_rl5x3/tuning'
    config = merged_config(agent, {'eval_every': EVAL_EVERY, **GRID[agent][index],
                                   **(config_override or {})})
    hashes = source_hashes(root)
    path = output / 'runs' / f'{agent}_c{index}_s{seed}.json'
    identity = dict(agent=agent, config_index=index, config=config, seed=seed,
                    steps=steps, source_hashes=hashes, splits_hash=SPLITS_HASH)
    if path.exists():
        saved = json.loads(path.read_text(encoding='utf-8'))
        if any(saved.get(key) != value for key, value in identity.items()):
            raise ValueError(f'Existing run mismatch: {path}')
        return saved
    splits = load_splits(root)
    train_cases = [to_instance(r) for r in splits['train']]
    tune = splits['tune']
    tune_cases = [to_instance(r) for r in tune]
    development = load_dataset(root)['development_instance']
    development_optimum = assignment_audit(development)['optimum']
    curve = []
    evaluation_seconds = 0.0

    def evaluate(step, model):
        nonlocal evaluation_seconds
        start = perf_counter()
        episodes = [greedy_episode(model, case) for case in tune_cases]
        results = [result for result, _ in episodes]
        counts = {'valid_count': sum(r['found_valid'] for r in results),
                  'optimal_count': sum(r['objective'] == record['optimum']
                                       for r, record in zip(results, tune))}
        curve.append(dict(step=step, **counts, **rates(results, tune),
                          mean_return=float(np.mean([total for _, total in episodes]))))
        if step == steps:
            strata = sorted(set(record['stratum'] for record in tune))
            final_strata.update({s: sum(result['objective'] == record['optimum']
                                         for result, record in zip(results, tune)
                                         if record['stratum'] == s) for s in strata})
        evaluation_seconds += perf_counter() - start

    final_strata = {}
    start = perf_counter()
    model = train(agent, train_cases, seed, steps, config, evaluate)
    train_seconds = perf_counter() - start - evaluation_seconds
    dev_result, dev_return = greedy_episode(model, development)
    run = dict(**identity, curve=curve, final_strata=final_strata,
               a3_dev=dict(result=dev_result, optimum=development_optimum,
                           optimal=dev_result['objective'] == development_optimum,
                           episode_return=dev_return), train_seconds=train_seconds)
    atomic_json(path, run)
    return run


def run_batch(specs, steps=STEPS, root=ROOT, output=None, config_override=None):
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(run_one, agent, index, seed, steps, root, output,
                               config_override): (agent, index, seed)
                   for agent, index, seed in specs}
        runs = []
        for future in as_completed(futures):
            run = future.result()
            runs.append(run)
            print(f"{run['agent']} c{run['config_index']} s{run['seed']}: "
                  f"{final_score(run)['optimal_count']}/80", flush=True)
    return runs


def main():
    output = ROOT / 'data/reference_results/phase6_rl5x3/tuning'
    first = run_batch([(agent, index, 70) for agent in GRID for index in range(8)])
    selected = {agent: finalists([r for r in first if r['agent'] == agent]) for agent in GRID}
    second = run_batch([(agent, index, seed) for agent, indices in selected.items()
                        for index in indices for seed in (60, 61)])
    ranks = {agent: stage2_ranking([r for r in second if r['agent'] == agent])
             for agent in GRID}
    winners = {agent: indices[0] for agent, indices in ranks.items()}
    splits = load_splits(ROOT)
    tune = splits['tune']
    first_fit = rates([solve_heuristic(to_instance(r), 'FirstFit') for r in tune], tune)
    tuning = dict(grid=GRID, rule=RULE, stage1_ranking={agent: [r['config_index'] for r in
                  stage1_ranking([r for r in first if r['agent'] == agent])] for agent in GRID},
                  finalists=selected, stage2_ranking=ranks, winners=winners,
                  first_fit=first_fit, runs=sorted(first + second,
                  key=lambda r: (r['agent'], r['config_index'], r['seed'])))
    tuning_path = output / 'tuning.json'
    atomic_json(tuning_path, tuning)
    protocol_path = ROOT / 'data/benchmarks/nt409_rl5x3_v1/protocol.json'
    protocol = dict(configs={agent: merged_config(agent, {'eval_every': EVAL_EVERY,
                     **GRID[agent][index]}) for agent, index in winners.items()},
                    train_steps=STEPS, official_seeds=list(range(70, 75)),
                    final_model_rule='Score the final model after 300000 steps.',
                    splits_hash=SPLITS_HASH, source_hashes=source_hashes(ROOT),
                    tuning_sha256=text_sha256(tuning_path))
    if protocol_path.exists():
        if json.loads(protocol_path.read_text(encoding='utf-8')) != protocol:
            raise ValueError(f'Existing protocol mismatch: {protocol_path}')
    else:
        atomic_json(protocol_path, protocol)
    plot_tuning(tuning, ROOT / 'data/reference_results/phase6_rl5x3/figures/b4_tuning.png')


if __name__ == '__main__':
    main()
