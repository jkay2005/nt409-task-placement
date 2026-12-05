"""N33b frozen sequential training and evaluation."""
import argparse
import csv
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import random
import time

import numpy as np
import torch

from experiments.hard.instances import load_solver_input, SEED_RANGES
from experiments.rl_hard import agents
from experiments.rl_hard.data import TRAIN_COUNT, train_cases
from src.classical_baselines import solve_heuristic, solve_milp

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'data/reference_results/phase7_hard/n33b_rl'
BENCH = ROOT / 'data/benchmarks/nt409_hard_v1'
N30 = ROOT / 'data/benchmarks/nt409_rl5x3_v1/protocol.json'
ORDER = ('dqn', 'ppo', 'linear_q')

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, path)

def freeze(output=DEFAULT, steps=300000, seeds=(70, 71, 72)):
    output = Path(output)
    path = output / 'protocol.json'
    if path.exists():
        raise FileExistsError(path)
    prior = json.loads(N30.read_text(encoding='utf-8'))
    source = sorted((ROOT / 'experiments/rl_hard').glob('*.py')) + sorted((ROOT / 'experiments/rl_5x3').glob('*.py'))
    protocol = dict(algorithms=list(ORDER), configs=prior['configs'], n30_protocol_sha256=digest(N30),
                    train_steps=steps, seeds=list(seeds), N_max=10, M_max=4, train_count=TRAIN_COUNT,
                    train_seed_range=SEED_RANGES['train'],
                    source_sha256={str(p.relative_to(ROOT)): digest(p) for p in source},
                    package_versions={p: version(p) for p in ('numpy', 'torch', 'ortools')},
                    dataset_sha256={p.name: digest(p) for p in BENCH.glob('*.json')})
    atomic_json(path, protocol)
    return protocol

def protocol_at(output):
    output = Path(output)
    protocol = json.loads((output / 'protocol.json').read_text(encoding='utf-8'))
    for name, expected in protocol['source_sha256'].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f'Source changed: {name}')
    for name, expected in protocol['dataset_sha256'].items():
        if digest(BENCH / name) != expected:
            raise ValueError(f'Dataset changed: {name}')
    if digest(N30) != protocol['n30_protocol_sha256']:
        raise ValueError('N30 protocol changed')
    return protocol

def _rss():
    import psutil
    return psutil.Process().memory_info().rss / 1048576

def _lock(output):
    path = output / 'runner.lock'
    if path.exists():
        old = json.loads(path.read_text(encoding='utf-8'))
        import psutil
        if psutil.pid_exists(old['pid']) and time.time() - old['time'] < 86400:
            raise RuntimeError(f'Runner active: {old["pid"]}')
        path.unlink()
    path.write_text(json.dumps(dict(pid=os.getpid(), time=time.time())))
    return path

def run(output=DEFAULT, only=None, max_minutes=None, checkpoint_every=25000):
    output = Path(output)
    protocol = protocol_at(output)
    lock = _lock(output)
    started = time.perf_counter()
    try:
        cases, cache_hash = train_cases(output / 'train_cases.json', protocol.get('train_count', TRAIN_COUNT))
        validation = json.loads((BENCH / 'validation.json').read_text(encoding='utf-8'))
        validation_labels = json.loads((BENCH / 'labels.json').read_text(encoding='utf-8'))['validation']
        for name in ORDER:
            for seed in protocol['seeds']:
                key = f'{name}:{seed}'
                if only and only != key:
                    continue
                ledger_path = output / f'{name}_s{seed}.json'
                checkpoint_path = output / f'{name}_s{seed}.pt'
                ledger = json.loads(ledger_path.read_text()) if ledger_path.exists() else dict(step=0, curve=[], train_seconds=0, peak_rss_mb=0, train_cache_sha256=cache_hash)
                if ledger['train_cache_sha256'] != cache_hash:
                    raise ValueError('Train cache changed')
                if ledger['step'] == protocol['train_steps']:
                    continue
                resume = torch.load(checkpoint_path, map_location='cpu', weights_only=False) if checkpoint_path.exists() else None
                if ledger['step'] != (resume['step'] if resume else 0):
                    raise ValueError('Ledger and checkpoint differ')
                segment = time.perf_counter()
                def evaluate(step, model):
                    results = [agents.greedy(model, load_solver_input(c)) for c in validation]
                    ledger['curve'].append(dict(step=step, feasible=sum(r['found_valid'] for r in results),
                                                optimal=sum(r['objective'] == validation_labels[c['instance_id']]['milp_hosts']
                                                            for r, c in zip(results, validation))))
                def checkpoint(state):
                    nonlocal segment
                    ledger['step'] = state['step']
                    ledger['train_seconds'] += time.perf_counter() - segment
                    segment = time.perf_counter()
                    ledger['peak_rss_mb'] = max(ledger['peak_rss_mb'], _rss())
                    tmp = checkpoint_path.with_suffix('.pt.tmp')
                    torch.save(state, tmp)
                    os.replace(tmp, checkpoint_path)
                    atomic_json(ledger_path, ledger)
                    print(f'{key}: {state["step"]}/{protocol["train_steps"]}', flush=True)
                    if max_minutes is not None and (time.perf_counter() - started) / 60 >= max_minutes:
                        raise StopIteration('Time budget reached at checkpoint')
                try:
                    agents.train(name, cases, seed, protocol['train_steps'], protocol['configs'][name], evaluate,
                                 resume=resume, on_checkpoint=checkpoint, checkpoint_every=checkpoint_every)
                except StopIteration:
                    return
    finally:
        lock.unlink(missing_ok=True)

def status(output=DEFAULT):
    output = Path(output)
    protocol = protocol_at(output)
    for name in ORDER:
        for seed in protocol['seeds']:
            path = output / f'{name}_s{seed}.json'
            step = json.loads(path.read_text())['step'] if path.exists() else 0
            print(f'{name}:{seed} {step}/{protocol["train_steps"]}')

def evaluate(output=DEFAULT, limit=None):
    output = Path(output)
    protocol = protocol_at(output)
    cases = json.loads((BENCH / 'dataset.json').read_text(encoding='utf-8'))[:limit]
    labels = json.loads((BENCH / 'labels.json').read_text(encoding='utf-8'))['test']
    columns = ('instance_id','level','rho_target','correlation','trap','policy','seed','hosts','feasible','milp_hosts','gap','optimal','time_s','peak_rss_mb','qubits')
    rows = []
    for name in ORDER:
        for seed in protocol['seeds']:
            path = output / f'{name}_s{seed}.pt'
            if not path.exists():
                continue
            model = torch.load(path, map_location='cpu', weights_only=False)['model']
            for case in cases:
                start = time.perf_counter()
                result = agents.greedy(model, load_solver_input(case))
                rows.append(_row(case, labels, name, seed, result, time.perf_counter()-start))
    for case in cases:
        instance = load_solver_input(case)
        for name in ('FirstFit','BFD','MILP'):
            start = time.perf_counter()
            result = solve_milp(instance, time_limit_seconds=30) if name == 'MILP' else solve_heuristic(instance, name)
            rows.append(_row(case, labels, name, '', result, time.perf_counter()-start))
        for seed in range(100):
            start = time.perf_counter()
            env = agents.PlacementEnv(instance)
            rng = random.Random(seed)
            while not env.done:
                env.step(rng.choice(np.flatnonzero(env.action_mask()).tolist()))
            rows.append(_row(case, labels, 'masked_random', seed, env.result(), time.perf_counter()-start))
    path = output / 'results.csv'
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, columns)
        writer.writeheader()
        writer.writerows(rows)
    return path

def _row(case, labels, name, seed, result, elapsed):
    label = labels[case['instance_id']]
    hosts = result['objective']
    optimum = label['milp_hosts']
    return dict(instance_id=case['instance_id'], level=case['level'], rho_target=case['rho_target'],
                correlation=case['correlation'], trap=label['trap'], policy=name, seed=seed,
                hosts=hosts if hosts is not None else '', feasible=result['found_valid'],
                milp_hosts=optimum, gap=hosts-optimum if hosts is not None else '',
                optimal=hosts == optimum, time_s=elapsed, peak_rss_mb=_rss(), qubits='')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('freeze','run','status','evaluate'))
    parser.add_argument('--output', type=Path, default=DEFAULT)
    parser.add_argument('--steps', type=int, default=300000)
    parser.add_argument('--only')
    parser.add_argument('--max-minutes', type=float)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--checkpoint-every', type=int, default=25000)
    args = parser.parse_args()
    if args.command == 'freeze': freeze(args.output, args.steps)
    elif args.command == 'run': run(args.output, args.only, args.max_minutes, args.checkpoint_every)
    elif args.command == 'status': status(args.output)
    else: print(evaluate(args.output, args.limit))

if __name__ == '__main__': main()
