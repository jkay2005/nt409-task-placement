"""Frozen, disjoint 5-task by 3-host placement splits."""

from itertools import combinations_with_replacement, permutations, product
import hashlib
import json
from math import gcd
from pathlib import Path
from random import Random

import numpy as np

from src.independent_campaign import canonical_hash
from src.three_host_benchmark import _instance, signature
from src.validation5x3 import ASSIGNMENTS, HOT, USED, load_dataset


SEED = 20261204
SPLITS_PATH = Path('data/benchmarks/nt409_rl5x3_v1/splits.json')
SPLITS_HASH = '2a87b30f767342528754e1a853599bdf82a27210c3c8402d15a73bfd6e1cfc70'


def _structure(mask, relabelings, cache):
    packed = np.packbits(mask).tobytes()
    if packed not in cache:
        variants = np.packbits(mask[relabelings], axis=1).view('S31').ravel()
        variants.sort()
        cache[packed] = hashlib.sha256(variants[0].tobytes()).hexdigest()
    return cache[packed]


def _rows(instance, key):
    return [(row['cpu'], row['ram']) for row in instance[key]]


def build_splits(root):
    dataset = load_dataset(root)
    frozen = [dataset['development_instance'], *dataset['validation_instances']]
    frozen += [json.loads((Path(root) / 'data/benchmarks/nt409_three_host_v2/instances' /
                           f'a3_test_n5_{n}.json').read_text(encoding='utf-8')) for n in (1, 2, 3)]
    relabelings = np.asarray([np.take(hosts, ASSIGNMENTS[:, tasks]).dot([81, 27, 9, 3, 1])
                              for tasks in permutations(range(5))
                              for hosts in permutations(range(3))])
    structure_cache = {}
    forbidden = set()
    for case in frozen:
        demand, capacity = np.asarray(_rows(case, 'tasks')), np.asarray(_rows(case, 'hosts'))
        mask = (np.einsum('anh,nr->ahr', HOT, demand) <= capacity[None, :, :]).all(axis=(1, 2))
        forbidden.add(_structure(mask, relabelings, structure_cache))
    exclusions = sorted(set(dataset['excluded_signatures']) |
                        {signature(_rows(case, 'tasks'), _rows(case, 'hosts')) for case in frozen})
    if len(exclusions) != 7:
        raise ValueError('Expected seven excluded signatures.')
    excluded = set(exclusions)
    host_sets = list(combinations_with_replacement(product((2, 3, 4), repeat=2), 3))
    capacities = np.asarray(host_sets)
    demand_sets = combinations_with_replacement(product((1, 2, 3), repeat=2), 5)
    unique = {}
    negatives = {}
    counts = dict(raw=0, feasible=0, primitive=0, unique_feasible=0,
                  excluded=0, excluded_structure=0, negative_candidates=0)
    for tasks in demand_sets:
        demand = np.asarray(tasks)
        usage = np.einsum('anh,nr->ahr', HOT, demand)
        valid = (usage[None, :, :, :] <= capacities[:, None, :, :]).all(axis=(2, 3))
        totals = demand.sum(axis=0)
        for h, hosts in enumerate(host_sets):
            counts['raw'] += 1
            feasible = int(valid[h].sum())
            if feasible:
                counts['feasible'] += 1
            elif not (np.all(totals <= capacities[h].sum(axis=0)) and
                      all(any(all(t[r] <= host[r] for r in (0, 1)) for host in hosts)
                          for t in tasks)):
                continue
            if any(gcd(*(t[r] for t in tasks), *(host[r] for host in hosts)) > 1
                   for r in (0, 1)):
                continue
            if feasible:
                counts['primitive'] += 1
            sig = signature(tasks, hosts)
            if sig in excluded:
                counts['excluded'] += 1
                continue
            target = unique if feasible else negatives
            if sig in target:
                continue
            structure = _structure(valid[h], relabelings, structure_cache)
            if structure in forbidden:
                counts['excluded_structure'] += 1
                continue
            optimum = int(USED[valid[h]].min()) if feasible else None
            target[sig] = dict(id='', tasks=tasks, hosts=hosts, signature=sig,
                               structure=structure, optimum=optimum, feasible=feasible, stratum='')
    counts['unique_feasible'] = len(unique)
    counts['negative_candidates'] = len(negatives)
    strata = {}
    for optimum in (2, 3):
        groups = {}
        for record in unique.values():
            if record['optimum'] == optimum:
                groups.setdefault(record['structure'], []).append(record)
        ordered = sorted(groups.values(), key=lambda group: (group[0]['feasible'],
                                                               group[0]['structure']))
        half = len(ordered) // 2
        strata[f'{optimum}_tight'] = ordered[:half]
        strata[f'{optimum}_loose'] = ordered[half:]
    sizes = {name: len(pool) for name, pool in strata.items()}
    counts['structures_per_stratum'] = sizes
    if any(size < 40 for size in sizes.values()):
        raise ValueError(f'Stratum too small: {sizes}')
    ordered_strata = {name: sorted(pool, key=lambda group: canonical_hash(dict(
        seed=SEED, structure=group[0]['structure']))) for name, pool in strata.items()}
    train_size = min(600, min(sum(map(len, pool[40:])) // 50 * 50
                              for pool in ordered_strata.values()))
    splits = dict(seed=SEED, pool_counts=counts, stratum_sizes=sizes,
                  exclusion_signatures=exclusions, train=[], tune=[], heldout=[], negative=[])

    def store(part, record):
        record = record.copy()
        record['id'] = f'{part}_{len(splits[part]):04d}'
        tasks, hosts = list(record['tasks']), list(record['hosts'])
        rng = Random(canonical_hash(dict(seed=SEED, signature=record['signature'])))
        rng.shuffle(tasks)
        rng.shuffle(hosts)
        record['tasks'], record['hosts'] = [list(row) for row in tasks], [list(row) for row in hosts]
        splits[part].append(record)

    rank = lambda r: canonical_hash(dict(seed=SEED, signature=r['signature']))
    for name, ordered in ordered_strata.items():
        for part, groups in (('heldout', ordered[:20]), ('tune', ordered[20:40])):
            for group in groups:
                record = min(group, key=rank)
                record['stratum'] = name
                store(part, record)
        remaining = [sorted(group, key=rank) for group in ordered[40:]]
        taken = 0
        for layer in range(max(map(len, remaining))):
            for group in remaining:
                if layer < len(group) and taken < train_size:
                    record = group[layer]
                    record['stratum'] = name
                    store('train', record)
                    taken += 1
    for record in sorted(negatives.values(), key=rank)[:2]:
        record['stratum'] = 'negative'
        store('negative', record)
    return splits


def load_splits(root):
    data = json.loads((Path(root) / SPLITS_PATH).read_text(encoding='utf-8'))
    if canonical_hash(data) != SPLITS_HASH:
        raise ValueError('Frozen RL splits changed.')
    return data


def to_instance(record):
    return _instance(record['id'], record['tasks'], record['hosts'])


def augment(instance, rng):
    tasks, hosts = _rows(instance, 'tasks'), _rows(instance, 'hosts')
    rng.shuffle(tasks)
    rng.shuffle(hosts)
    if rng.randrange(2):
        tasks = [(ram, cpu) for cpu, ram in tasks]
        hosts = [(ram, cpu) for cpu, ram in hosts]
    return _instance(instance['instance_id'], tasks, hosts)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    data = build_splits(root)
    path = root / SPLITS_PATH
    if path.exists():
        print('Existing splits match:', data == json.loads(path.read_text(encoding='utf-8')))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n',
                        encoding='utf-8')
        print('Wrote', path, canonical_hash(data))
    print('Pool:', data['pool_counts'], 'Strata:', data['stratum_sizes'])
