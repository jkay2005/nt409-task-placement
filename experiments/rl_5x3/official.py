"""Locked official training on the train split, evaluated on tune."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from experiments.rl_5x3.agents import save, train
from experiments.rl_5x3.data import SPLITS_HASH, load_splits, to_instance
from experiments.rl_5x3.figures import plot_learning
from experiments.rl_5x3.pilot import greedy_episode, rates
from experiments.rl_5x3.tune import ROOT, atomic_json, source_hashes, text_sha256


def read_protocol(root=ROOT):
    root = Path(root)
    path = root / 'data/benchmarks/nt409_rl5x3_v1/protocol.json'
    protocol = json.loads(path.read_text(encoding='utf-8'))
    for key, value in (('source_hashes', source_hashes(root)),
                       ('splits_hash', SPLITS_HASH)):
        if protocol[key] != value:
            raise ValueError(f'Protocol {key} mismatch: {path}')
    if protocol['tuning_sha256'] != text_sha256(root / 'data/reference_results/phase6_rl5x3/tuning/tuning.json'):
        raise ValueError(f'Protocol tuning_sha256 mismatch: {path}')
    load_splits(root)  # Verify the actual frozen file, not just its declared hash.
    return protocol


def run_one(agent, seed, steps=None, root=ROOT, output=None):
    root = Path(root)
    protocol = read_protocol(root)
    if agent not in protocol['configs'] or seed not in protocol['official_seeds']:
        raise ValueError(f'Run outside locked protocol: {agent} s{seed}')
    tuning = json.loads((root / 'data/reference_results/phase6_rl5x3/tuning/tuning.json').read_text(encoding='utf-8'))
    steps = protocol['train_steps'] if steps is None else steps
    output = Path(output) if output is not None else root / 'data/reference_results/phase6_rl5x3/official'
    name = f'{agent}_s{seed}'
    path = output / 'runs' / f'{name}.json'
    checkpoint = path.with_suffix('.pt')
    identity = dict(agent=agent, config_index=tuning['winners'][agent],
                    config=protocol['configs'][agent], seed=seed,
                    steps=steps, source_hashes=protocol['source_hashes'],
                    splits_hash=protocol['splits_hash'])
    if path.exists():
        saved = json.loads(path.read_text(encoding='utf-8'))
        if (any(saved.get(key) != value for key, value in identity.items())
                or saved.get('checkpoint') != checkpoint.name
                or not checkpoint.exists()
                or saved.get('checkpoint_sha256') != sha256(checkpoint.read_bytes()).hexdigest()):
            raise ValueError(f'Existing run or checkpoint mismatch: {path} / {checkpoint}')
        return saved
    splits = load_splits(root)
    train_cases = [to_instance(r) for r in splits['train']]
    tune = splits['tune']
    tune_cases = [to_instance(r) for r in tune]
    curve, final_strata = [], {}
    evaluation_seconds = 0.0

    def evaluate(step, model):
        nonlocal evaluation_seconds
        start = perf_counter()
        episodes = [greedy_episode(model, case) for case in tune_cases]
        results = [result for result, _ in episodes]
        curve.append(dict(step=step,
                          valid_count=sum(r['found_valid'] for r in results),
                          optimal_count=sum(r['objective'] == record['optimum']
                                            for r, record in zip(results, tune)),
                          **rates(results, tune),
                          mean_return=float(np.mean([total for _, total in episodes]))))
        if step == steps:
            final_strata.update({s: sum(result['objective'] == record['optimum']
                                         for result, record in zip(results, tune)
                                         if record['stratum'] == s)
                                 for s in sorted({r['stratum'] for r in tune})})
        evaluation_seconds += perf_counter() - start

    start = perf_counter()
    model = train(agent, train_cases, seed, steps, identity['config'], evaluate)
    train_seconds = perf_counter() - start - evaluation_seconds
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    temporary = checkpoint.with_suffix('.pt.tmp')
    save(model, temporary)
    temporary.replace(checkpoint)
    run = dict(**identity, curve=curve, final_strata=final_strata,
               train_seconds=train_seconds, checkpoint=checkpoint.name,
               checkpoint_sha256=sha256(checkpoint.read_bytes()).hexdigest())
    atomic_json(path, run)
    return run


def run_batch(specs, workers=4, steps=None, root=ROOT, output=None):
    read_protocol(root)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_one, agent, seed, steps, root, output)
                   for agent, seed in specs]
        runs = []
        for future in as_completed(futures):
            run = future.result()
            runs.append(run)
            print(f"{run['agent']} s{run['seed']}: {run['curve'][-1]['optimal_count']}/80",
                  flush=True)
    return runs


def finish(runs, workers, root=ROOT, output=None):
    root = Path(root)
    protocol = read_protocol(root)
    output = Path(output) if output is not None else root / 'data/reference_results/phase6_rl5x3/official'
    tuning = json.loads((root / 'data/reference_results/phase6_rl5x3/tuning/tuning.json').read_text(encoding='utf-8'))
    for agent in protocol['configs']:
        official = next(r for r in runs if r['agent'] == agent and r['seed'] == 70)
        tuned = next(r for r in tuning['runs'] if r['agent'] == agent and r['seed'] == 70
                     and r['config_index'] == tuning['winners'][agent])
        if official['curve'] != tuned['curve']:
            raise ValueError(f'Seed 70 curve differs from tuning: {agent}')
    summary = dict(protocol_sha256=text_sha256(root / 'data/benchmarks/nt409_rl5x3_v1/protocol.json'),
                   parallel_workers=workers,
                   runs=[dict(agent=r['agent'], seed=r['seed'],
                              valid_count=r['curve'][-1]['valid_count'],
                              optimal_count=r['curve'][-1]['optimal_count'],
                              final_strata=r['final_strata'], train_seconds=r['train_seconds'],
                              checkpoint_sha256=r['checkpoint_sha256'])
                         for r in sorted(runs, key=lambda r: (r['agent'], r['seed']))])
    atomic_json(output / 'training.json', summary)
    plot_learning(runs, tuning['first_fit']['optimal_rate'],
                  root / 'data/reference_results/phase6_rl5x3/figures/b5_learning.png')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('--workers must be positive')
    protocol = read_protocol(ROOT)
    specs = [(agent, seed) for agent in ('dqn', 'linear_q', 'ppo')
             for seed in protocol['official_seeds']]
    finish(run_batch(specs, args.workers), args.workers)


if __name__ == '__main__':
    main()
