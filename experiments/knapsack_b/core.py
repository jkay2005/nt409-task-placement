"""Direction B: fill one host at a time with a knapsack QUBO solved by QAOA.

Solvers here read only the task/host input. MILP labels are used by the campaign summary only.
Bit order is Qiskit little-endian: bit i of a state index is remaining task i.
"""
import numpy as np
from qiskit_optimization import QuadraticProgram

from src.ising import build_ising, scale_ising
from src.qaoa_optimizer import RecordingCOBYLA

LAM1, LAM2 = 4, 8
RESOURCES = ('cpu', 'ram')


def arrays(case):
    demand = np.array([[t[r] for r in RESOURCES] for t in case['tasks']], dtype=float)
    capacity = np.array([[h[r] for r in RESOURCES] for h in case['hosts']], dtype=float)
    return demand, capacity


def host_order(case):
    """Q2: largest cpu/max_cpu + ram/max_ram first, ties by host index."""
    _, capacity = arrays(case)
    score = (capacity / capacity.max(axis=0)).sum(axis=1)
    return sorted(range(len(capacity)), key=lambda h: (-score[h], h))


def states(n):
    return ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1).astype(float)


def step_tables(demand, capacity, alpha):
    """Raw QUBO energy, feasibility and fill value for every subset of the remaining tasks."""
    w = demand / capacity
    bits = states(len(demand))
    g = 1 - bits @ w
    fill = bits @ w.sum(axis=1)
    energy = -alpha * fill + (-LAM1 * g + LAM2 * g * g).sum(axis=1)
    feasible = (g >= -1e-12).all(axis=1) & (bits.sum(axis=1) > 0)
    return energy, feasible, fill


def step_program(demand, capacity, alpha):
    """The same QUBO as a QuadraticProgram, for Ising scaling and the Qiskit cross-check."""
    w = demand / capacity
    n = len(w)
    qp = QuadraticProgram()
    for i in range(n):
        qp.binary_var(f'x{i}')
    linear = -alpha * w.sum(axis=1) + (LAM1 * w - 2 * LAM2 * w + LAM2 * w * w).sum(axis=1)
    quadratic = {(i, j): 2 * LAM2 * float(w[i] @ w[j]) for i in range(n) for j in range(i + 1, n)}
    qp.minimize(constant=float(len(RESOURCES) * (LAM2 - LAM1)), linear=linear.tolist(), quadratic=quadratic)
    return qp


class QAOASim:
    """Exact 2^n statevector QAOA with X mixer; angles are [beta]*p + [gamma]*p."""

    def __init__(self, demand, capacity, alpha, p):
        self.n, self.p = len(demand), p
        raw, offset = build_ising({'qubo': step_program(demand, capacity, alpha)})
        _, self.scaling = scale_ising(raw, method='max_abs')
        self.energy = (step_tables(demand, capacity, alpha)[0] - offset) / self.scaling['scale']

    def probabilities(self, angles):
        angles = np.asarray(angles, dtype=float)
        if angles.shape != (2 * self.p,) or not np.isfinite(angles).all():
            raise ValueError('Invalid angles')
        state = np.full((2,) * self.n, 2 ** (-self.n / 2), dtype=np.complex128)
        for beta, gamma in zip(angles[:self.p], angles[self.p:]):
            state *= np.exp(-1j * gamma * self.energy).reshape(state.shape)
            c, s = np.cos(beta), -1j * np.sin(beta)
            for axis in range(self.n):  # RX(2 beta) on every qubit
                view = np.moveaxis(state, axis, 0)
                zero, one = view[0].copy(), view[1].copy()
                view[0], view[1] = c * zero + s * one, s * zero + c * one
        return np.abs(state.ravel()) ** 2

    def expectation(self, angles):
        return float(self.probabilities(angles) @ self.energy)


def train(sim, maxiter=200):
    history = []

    def objective(point):
        value = sim.expectation(point)
        history.append(value)
        return value

    optimizer = RecordingCOBYLA(maxiter, 1., 1e-4)
    answer = optimizer(objective, [0.3] * sim.p + [0.7] * sim.p)
    return answer.x, int(answer.nfev), optimizer.stop, history


def solve(case, method, alpha, p=None, seed=0, shots=1024, maxiter=200):
    """Run the B loop. method: 'qaoa', 'p0' (uniform samples) or 'exact' (all 2^k subsets)."""
    demand, capacity = arrays(case)
    remaining = list(range(len(demand)))
    placement = [-1] * len(demand)
    rng = np.random.default_rng(seed + 100000)
    steps = []
    for host in host_order(case):
        if not remaining:
            break
        d, cap = demand[remaining], capacity[host]
        energy, feasible, fill = step_tables(d, cap, alpha)
        step = dict(host=host, k=len(remaining), nfev=0, shots=0)
        if method == 'exact':
            candidates = np.arange(len(energy))
        else:
            probabilities = np.full(len(energy), 1 / len(energy))
            if method == 'qaoa':
                sim = QAOASim(d, cap, alpha, p)
                point, nfev, stop, history = train(sim, maxiter)
                probabilities = sim.probabilities(point)
                # Full energy history is not stored: thousands of dev runs would add tens of MB to git.
                step.update(point=point.tolist(), nfev=nfev, optimizer_stop=stop,
                            expected_energy=float(probabilities @ sim.energy), first_energy=history[0])
            elif method != 'p0':
                raise ValueError(f'Unknown method {method}')
            candidates = rng.choice(len(energy), shots, p=probabilities / probabilities.sum())
            step.update(shots=shots, p_feasible=float(probabilities @ feasible),
                        feasible_shots=int(feasible[candidates].sum()))
        good = candidates[feasible[candidates]]
        if len(good):
            best = good[np.lexsort((good, -fill[good]))[0]]  # max fill, then smallest index
            chosen = [remaining[i] for i in range(len(remaining)) if best >> i & 1]
            step['source'] = 'sample' if method != 'exact' else 'exact'
        else:
            fits = [i for i in range(len(remaining)) if (d[i] <= cap).all()]
            if not fits:
                step.update(source='skip', chosen=[])
                steps.append(step)
                continue
            size = (d / cap).sum(axis=1)
            chosen = [remaining[min(fits, key=lambda i: (-size[i], i))]]
            step['source'] = 'fallback'
        # Diagnostics only (scoring, never fed back): best fill reachable at this step.
        step.update(chosen=chosen, fill=float(fill[sum(1 << remaining.index(t) for t in chosen)]),
                    exact_fill=float(fill[feasible].max()) if feasible.any() else None)
        for task in chosen:
            placement[task] = host
        remaining = [t for t in remaining if t not in chosen]
        steps.append(step)
    placed = not remaining
    return dict(status='PLACED' if placed else 'NOT_PLACED', placement=placement,
                hosts=len({h for h in placement if h >= 0}) if placed else None,
                unplaced=remaining, fallbacks=sum(s['source'] == 'fallback' for s in steps),
                nfev=sum(s['nfev'] for s in steps), total_shots=sum(s['shots'] for s in steps), steps=steps)


def ground_state_match(case, alpha):
    """Q1 selection: along the B-exact trajectory, does the QUBO ground state equal the knapsack optimum?"""
    demand, capacity = arrays(case)
    trajectory = solve(case, 'exact', alpha)
    remaining = list(range(len(demand)))
    rows = []
    for step in trajectory['steps']:
        if step['source'] != 'exact':  # skipped host: nothing fits, remaining unchanged
            continue
        energy, feasible, fill = step_tables(demand[remaining], capacity[step['host']], alpha)
        ground = int(np.argmin(energy))
        rows.append(dict(host=step['host'], k=len(remaining), ground_feasible=bool(feasible[ground]),
                         match=bool(feasible[ground] and fill[ground] >= fill[feasible].max() - 1e-12)))
        remaining = [t for t in remaining if t not in step['chosen']]
    return rows
