"""One-seed training pilot on the frozen train and tune splits."""

import json
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np

from experiments.rl_5x3.agents import merged_config, scores, train
from experiments.rl_5x3.data import load_splits, to_instance
from experiments.rl_5x3.env import PlacementEnv
from experiments.rl_5x3.figures import plot_curves
from src.classical_baselines import solve_heuristic


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/reference_results/phase6_rl5x3'


def random_result(instance, rng):
    env = PlacementEnv(instance)
    while not env.done:
        env.step(rng.choice(np.flatnonzero(env.action_mask()).tolist()))
    return env.result()


def greedy_episode(model, instance):
    env = PlacementEnv(instance)
    total = 0
    while not env.done:
        values = scores(model, env).copy()
        values[~env.action_mask()] = -np.inf
        _, reward, _ = env.step(int(np.argmax(values)))
        total += reward
    return env.result(), total


def rates(results, records):
    valid = sum(x['found_valid'] for x in results)
    optimal = sum(x['objective'] == r['optimum'] for x, r in zip(results, records))
    return dict(valid_rate=valid/len(results), optimal_rate=optimal/len(results))


def main():
    splits = load_splits(ROOT)
    train_cases = [to_instance(r) for r in splits['train']]
    tune = splits['tune']
    tune_cases = [to_instance(r) for r in tune]
    baselines = {}
    for method in ('FirstFit', 'BFD'):
        baselines[method] = rates([solve_heuristic(x, method) for x in tune_cases], tune)
    rng = Random(70)
    random_rows = [random_result(x, rng) for x in tune_cases for _ in range(100)]
    baselines['random'] = rates(random_rows, [r for r in tune for _ in range(100)])
    config = dict(eval_every=5000)
    pilot = dict(seed=70, split='tune', tune_count=len(tune), steps=100000,
                 config=config, baselines=baselines, agents={})
    for name in ('linear_q', 'dqn', 'ppo'):
        curve = []
        start = perf_counter()

        def evaluate(step, model):
            episodes = [greedy_episode(model, x) for x in tune_cases]
            results = [result for result, _ in episodes]
            row = dict(step=step, **rates(results, tune),
                       mean_return=float(np.mean([total for _, total in episodes])))
            curve.append(row)
            print(name, step, row['optimal_rate'], row['valid_rate'], flush=True)

        train(name, train_cases, 70, pilot['steps'], config, evaluate)
        pilot['agents'][name] = dict(evaluations=curve, wall_seconds=perf_counter()-start,
                                     environment_steps=pilot['steps'], config=merged_config(name, config))
        OUT.joinpath('pilot').mkdir(parents=True, exist_ok=True)
        OUT.joinpath('pilot/pilot.json').write_text(
            json.dumps(pilot, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    plot_curves(pilot, OUT / 'figures/b3_pilot.png')


if __name__ == '__main__':
    main()
