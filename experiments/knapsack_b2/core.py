"""B2: the B1 loop with one change to its greediness. B1 code is reused, never modified.

Variants: 'base' (B1 rule), 'lookahead', 'largest' (shot ranking) and 'retry' (rotated host orders).
Solvers read only the task/host input.
"""
import numpy as np

from experiments.knapsack_b.core import QAOASim, arrays, host_order, states, step_tables, train

VARIANTS = ('base', 'lookahead', 'largest', 'retry')


def _priority(variant, d, cap, later, scale):
    """Per-subset flag (1 = preferred) for the remaining tasks d; ranked before fill."""
    bits = states(len(d))
    if variant == 'lookahead':
        if not len(later):
            return (bits.sum(axis=1) == len(d)).astype(int)  # last host: prefer taking everything
        left = d.sum(axis=0) - bits @ d
        room = (left <= later.sum(axis=0)).all(axis=1)
        fits_later = (d[:, None, :] <= later[None, :, :]).all(axis=2).any(axis=1)
        stranded = ((1 - bits) * ~fits_later).any(axis=1)
        return (room & ~stranded).astype(int)
    if variant == 'largest':
        size = (d / scale).sum(axis=1)
        big = min(range(len(d)), key=lambda i: (-size[i], i))
        return bits[:, big].astype(int) if (d[big] <= cap).all() else np.zeros(len(bits), int)
    return np.zeros(len(bits), int)


def _loop(case, order, method, alpha, p, rng, shots, maxiter, variant):
    demand, capacity = arrays(case)
    scale = capacity.max(axis=0)
    remaining = list(range(len(demand)))
    placement = [-1] * len(demand)
    steps = []
    for position, host in enumerate(order):
        if not remaining:
            break
        d, cap = demand[remaining], capacity[host]
        energy, feasible, fill = step_tables(d, cap, alpha)
        prefer = _priority(variant, d, cap, capacity[order[position + 1:]], scale)
        step = dict(host=host, k=len(remaining), nfev=0, shots=0)
        if method == 'exact':
            candidates = np.arange(len(energy))
        else:
            probabilities = np.full(len(energy), 1 / len(energy))
            if method == 'qaoa':
                sim = QAOASim(d, cap, alpha, p)
                point, nfev, stop, history = train(sim, maxiter)
                probabilities = sim.probabilities(point)
                step.update(point=point.tolist(), nfev=nfev, optimizer_stop=stop,
                            expected_energy=float(probabilities @ sim.energy), first_energy=history[0])
            elif method != 'p0':
                raise ValueError(f'Unknown method {method}')
            candidates = rng.choice(len(energy), shots, p=probabilities / probabilities.sum())
            step.update(shots=shots, p_feasible=float(probabilities @ feasible),
                        feasible_shots=int(feasible[candidates].sum()))
        good = candidates[feasible[candidates]]
        if len(good):
            best = good[np.lexsort((good, -fill[good], -prefer[good]))[0]]  # preferred, max fill, smallest index
            chosen = [remaining[i] for i in range(len(remaining)) if best >> i & 1]
            step.update(source='sample' if method != 'exact' else 'exact', preferred=bool(prefer[best]))
        else:
            fits = [i for i in range(len(remaining)) if (d[i] <= cap).all()]
            if not fits:
                step.update(source='skip', chosen=[])
                steps.append(step)
                continue
            size = (d / cap).sum(axis=1)
            chosen = [remaining[min(fits, key=lambda i: (-size[i], i))]]
            step['source'] = 'fallback'
        step.update(chosen=chosen, fill=float(fill[sum(1 << remaining.index(t) for t in chosen)]))
        for task in chosen:
            placement[task] = host
        remaining = [t for t in remaining if t not in chosen]
        steps.append(step)
    return placement, remaining, steps


def solve(case, method, alpha, p=None, seed=0, shots=1024, maxiter=200, variant='base'):
    if variant not in VARIANTS:
        raise ValueError(f'Unknown variant {variant}')
    order = host_order(case)
    rng = np.random.default_rng(seed + 100000)  # same stream as B1 for the first attempt
    orders = [order[i:] + order[:i] for i in range(len(order))] if variant == 'retry' else [order]
    attempts = []
    for attempt in orders:
        placement, remaining, steps = _loop(case, attempt, method, alpha, p, rng, shots, maxiter, variant)
        attempts.append(dict(order=attempt, unplaced=remaining, steps=steps))
        if not remaining:
            break
    placed = not remaining
    every = [s for a in attempts for s in a['steps']]
    return dict(status='PLACED' if placed else 'NOT_PLACED', placement=placement, variant=variant,
                hosts=len({h for h in placement if h >= 0}) if placed else None, unplaced=remaining,
                fallbacks=sum(s['source'] == 'fallback' for s in every), attempts_used=len(attempts),
                nfev=sum(s['nfev'] for s in every), total_shots=sum(s['shots'] for s in every), attempts=attempts)
