"""Domain-subspace QAOA optimization and angle transfer."""
from time import perf_counter

import numpy as np

from experiments.hard2.subspace import BlockedMemory, DomainEvaluator
from src.qaoa_optimizer import RecordingCOBYLA


PENALTIES = dict(A=4, lam1=4, lam2=8)


def simulate(case, angles, p, domain=None):
    if domain is None:
        from experiments.hard2.campaign import domain as load_domain
        domain = load_domain(case)
    probabilities = DomainEvaluator(case, domain['energy'], p).probabilities(angles)
    return probabilities, 1 - float(probabilities.sum())


def optimize(case, energy, p, seed, maxiter=200, guard=None):
    evaluator = DomainEvaluator(case, energy, p)
    history = []

    def objective(point):
        if guard:
            guard()
        start = perf_counter()
        value = evaluator.expectation(point)
        history.append({'energy': value, 'seconds': perf_counter() - start})
        return value

    optimizer = RecordingCOBYLA(maxiter, 1., 1e-4)
    answer = optimizer(objective, [0.3] * p + [0.7] * p)
    return {'point': answer.x.tolist(), 'seed': seed, 'p': p, 'nfev': answer.nfev,
            'optimizer_stop': optimizer.stop, 'history': history,
            'scaled_energy': float(answer.fun)}


def choose_angles(candidates, cases, energies, p):
    """Rank source points by mean scaled energy on source instances only."""
    evaluators = [DomainEvaluator(c, energy, p) for c, energy in zip(cases, energies)]
    scores = [float(np.mean([e.expectation(candidate['point']) for e in evaluators]))
              for candidate in candidates]
    return int(np.argmin(scores)), scores


def decision(probabilities, domain, seed, shots=1024, case=None):
    probabilities = probabilities / probabilities.sum()
    samples = np.random.default_rng(seed + 100000).choice(len(probabilities), shots, p=probabilities)
    best = int(samples[np.argmin(domain['energy'][samples])])
    feasible_samples = samples[domain['feasible'][samples]]
    placement = None
    if case is not None:
        from experiments.hard.encoding import wall_placement
        n, m = len(case['tasks']), len(case['hosts'])
        bits = (int(domain['index'][best]) >> np.arange(n * (m - 1))) & 1
        placement = wall_placement(bits, n, m)[1]
    return {'shot_index': int(domain['index'][best]), 'placement': placement,
            'hosts': int(domain['hosts'][best]) if domain['feasible'][best] else None,
            'feasible': bool(domain['feasible'][best]), 'optimal': bool(domain['optimal'][best]),
            'best_shot_hosts': int(domain['hosts'][feasible_samples].min()) if len(feasible_samples) else None,
            'energy': float(domain['energy'][best]),
            'p_feasible': float(probabilities @ domain['feasible']),
            'p_opt': float(probabilities @ domain['optimal']),
            'expected_energy': float(probabilities @ domain['energy'])}
