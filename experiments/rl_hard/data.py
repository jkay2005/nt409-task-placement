"""Deterministic N31 train generation, disjoint from frozen evaluation data."""
import hashlib
import json
from pathlib import Path
from random import Random

from experiments.hard.instances import (LEVELS, RHOS, CORRELATIONS, SEED_RANGES,
                                        generate_instance, _diversity, load_solver_input)
from src.classical_baselines import solve_milp

TRAIN_COUNT = 600  # same order as N30 (<=600 train cases); 20 per (level, rho, correlation) cell


def train_cases(path, count=TRAIN_COUNT, seed=0):
    path = Path(path)
    if path.exists():
        raw = path.read_bytes()
        cases = json.loads(raw)
    else:
        rng = Random(seed)
        cells = [(level, rho, corr) for level in LEVELS for rho in RHOS for corr in CORRELATIONS]
        cases, seen = [], set()
        for i in range(count):
            level, rho, corr = cells[i % len(cells)]
            cell = i % len(cells)
            first = SEED_RANGES['train'][0] + cell * 10000
            while True:
                candidate_seed = first + rng.randrange(10000)
                if candidate_seed in seen:
                    continue
                seen.add(candidate_seed)
                case = generate_instance(level, rho, corr, candidate_seed)
                diversity = _diversity(case)
                if (diversity['pearson_r'] if corr == 'pos' else -diversity['pearson_r']) < .6 or diversity['duplicate_pair_rate'] >= .4:
                    continue
                if solve_milp(load_solver_input(case), time_limit_seconds=30)['status'] == 'optimal':
                    cases.append(case)
                    break
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = (json.dumps(cases, sort_keys=True, separators=(',', ':')) + '\n').encode()
        path.write_bytes(raw)
    if not all(SEED_RANGES['train'][0] <= int(c['instance_id'].rsplit('_', 1)[1]) < SEED_RANGES['train'][1] for c in cases):
        raise ValueError('Train cache contains out-of-range seed.')
    return cases, hashlib.sha256(raw).hexdigest()
