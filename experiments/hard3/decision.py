"""N38: decision version "do all tasks fit on host subset S?" with domain-wall QAOA.

The QAOA only sees task/host input. The search loop raises k from an input-only
lower bound and, for each k, tries every host subset whose summed capacity covers
total demand. A shot counts as a solution only after a classical CPU/RAM check.
"""
from itertools import combinations

import numpy as np
from qiskit_optimization import QuadraticProgram

from experiments.hard.encoding import _affine, _wall_penalty
from experiments.hard2.subspace import BlockedMemory, memory_guard
from src.ising import build_ising, scale_ising
from src.qaoa_optimizer import RecordingCOBYLA

PENALTIES = dict(A=4, lam1=4, lam2=8)
SHOTS = 1024
MAXITER = 200

def arrays(case):
    demand = np.array([[t['cpu'], t['ram']] for t in case['tasks']], dtype=np.int64)
    capacity = np.array([[h['cpu'], h['ram']] for h in case['hosts']], dtype=np.int64)
    return demand, capacity


def lower_bound(case):
    """Smallest k such that, per resource, the k largest hosts cover total demand."""
    demand, capacity = arrays(case)
    total = demand.sum(axis=0)
    bound = 1
    for r in range(2):
        cumulative = np.cumsum(np.sort(capacity[:, r])[::-1])
        bound = max(bound, int(np.searchsorted(cumulative, total[r], side='left')) + 1)
    return bound


def subsets(case, k):
    """Host subsets of size k that cover total demand, largest total capacity first."""
    demand, capacity = arrays(case)
    total = demand.sum(axis=0)
    valid = [s for s in combinations(range(len(capacity)), k)
             if (capacity[list(s)].sum(axis=0) >= total).all()]
    return sorted(valid, key=lambda s: (-int(capacity[list(s)].sum()), s))


def bundle(case, subset):
    """Q-DW-UP QUBO over wall bits only, every host in subset switched on (y=1)."""
    demand, capacity = arrays(case)
    capacity = capacity[list(subset)]
    n, k = len(demand), len(subset)
    if k < 2:
        raise ValueError('A QUBO needs at least two hosts; k=1 is checked directly')
    width = n * (k - 1)
    c, t = _affine(n, k)
    t = t[:, :, :width]
    qp = QuadraticProgram(name=f"{case['instance_id']}_n38_{'-'.join(map(str, subset))}")
    for i in range(n):
        for h in range(k - 1):
            qp.binary_var(name=f'b_{i}_{h}')
    linear, quadratic, constant = np.zeros(width), np.zeros((width, width)), 0.
    _wall_penalty(linear, quadratic, n, k, PENALTIES['A'])
    lam1, lam2 = PENALTIES['lam1'], PENALTIES['lam2']
    for h in range(k):
        for r in range(2):
            cap = capacity[h, r]
            g0 = 1 - float(demand[:, r] @ c[:, h]) / cap
            gv = -np.einsum('i,ij->j', demand[:, r], t[:, h, :]) / cap
            constant += -lam1 * g0 + lam2 * g0 * g0
            linear += (-lam1 + 2 * lam2 * g0) * gv
            quadratic += lam2 * np.outer(gv, gv)
    qp.minimize(constant=constant, linear=linear, quadratic=quadratic)
    return {'qubo': qp, 'n': n, 'm': k, 'subset': list(subset)}


def enumerate_subset(case, subset):
    """All k**n valid domain-wall states; code = sum(host_i * k**i)."""
    demand, capacity = arrays(case)
    capacity = capacity[list(subset)]
    n, k = len(demand), len(subset)
    total = k ** n
    memory_guard(total)
    index = np.empty(total, dtype=np.uint64)
    energy = np.empty(total, dtype=np.float64)
    feasible = np.empty(total, dtype=bool)
    used = np.empty(total, dtype=np.uint8)
    for start in range(0, total, 1 << 16):
        stop = min(start + (1 << 16), total)
        codes = np.arange(start, stop, dtype=np.int64)
        wall = np.zeros(stop - start, dtype=np.uint64)
        usage = np.zeros((stop - start, k, 2), dtype=np.int64)
        rows = np.arange(stop - start)
        for task in range(n):
            host = (codes // k ** task) % k
            wall |= ((np.uint64(1) << host.astype(np.uint64)) - np.uint64(1)) << np.uint64(task * (k - 1))
            usage[rows, host] += demand[task]
        g = 1 - usage / capacity[None]
        energy[start:stop] = (-PENALTIES['lam1'] * g + PENALTIES['lam2'] * g * g).sum(axis=(1, 2))
        feasible[start:stop] = (usage <= capacity[None]).all(axis=(1, 2))
        used[start:stop] = (usage.sum(axis=2) > 0).sum(axis=1)
        index[start:stop] = wall
    return dict(index=index, energy=energy, feasible=feasible, used=used)


def placement(code, n, k, subset, case):
    """Host ids in the original instance for domain code `code`."""
    return [case['hosts'][subset[(int(code) // k ** task) % k]]['id'] for task in range(n)]


class SubsetEvaluator:
    """Exact valid_dw QAOA restricted to the k**n domain-wall states (no y qubits)."""

    def __init__(self, case, subset, energy, p):
        if p < 1:
            raise ValueError('p must be positive')
        self.n, self.k, self.p = len(case['tasks']), len(subset), p
        self.shape = (self.k,) * self.n
        self.size = self.k ** self.n
        if len(energy) != self.size:
            raise ValueError('Domain size mismatch')
        memory_guard(self.size)
        raw, self.offset = build_ising(bundle(case, subset))
        _, self.scaling = scale_ising(raw, method='max_abs')
        self.energy = (np.asarray(energy) - self.offset) / self.scaling['scale']
        self.qubits = self.n * (self.k - 1)

    def _state(self, angles):
        angles = np.asarray(angles, dtype=float)
        if angles.shape != (2 * self.p,) or not np.isfinite(angles).all():
            raise ValueError('Invalid angles')
        state = np.full(self.shape, 1 / np.sqrt(self.size), dtype=np.complex128)
        for beta, gamma in zip(angles[:self.p], angles[self.p:]):
            state *= np.exp(-1j * gamma * self.energy).reshape(self.shape)
            c, s = np.cos(beta), -1j * np.sin(beta)
            for task in range(self.n):
                view = np.moveaxis(state, self.n - 1 - task, 0)
                for host in range(self.k - 1):
                    left, right = view[host].copy(), view[host + 1].copy()
                    view[host] = c * left + s * right
                    view[host + 1] = s * left + c * right
        return state

    def probabilities(self, angles):
        return np.abs(self._state(angles).ravel()) ** 2

    def expectation(self, angles):
        return float(self.probabilities(angles) @ self.energy)


def optimize(evaluator, guard=None, maxiter=MAXITER):
    """COBYLA on the scaled expected energy, as in N36."""
    history = []

    def objective(point):
        if guard:
            guard()
        value = evaluator.expectation(point)
        history.append(value)
        return value

    optimizer = RecordingCOBYLA(maxiter, 1., 1e-4)
    answer = optimizer(objective, [0.3] * evaluator.p + [0.7] * evaluator.p)
    return {'point': answer.x.tolist(), 'nfev': answer.nfev, 'scaled_energy': float(answer.fun),
            'optimizer_stop': optimizer.stop, 'history': history}


def sample_seed(seed, subset):
    return [seed + 100000, len(subset), *subset]


def sample(probabilities, domain, seed, subset, shots=SHOTS):
    """Draw shots; keep the lowest-energy shot that passes the CPU/RAM check."""
    probabilities = np.asarray(probabilities, dtype=float)
    probabilities = probabilities / probabilities.sum()
    rng = np.random.default_rng(sample_seed(seed, subset))
    shots_drawn = rng.choice(len(probabilities), shots, p=probabilities)
    good = shots_drawn[domain['feasible'][shots_drawn]]
    result = {'found': bool(len(good)), 'feasible_shots': int(len(good)),
              'p_feasible': float(probabilities @ domain['feasible'])}
    if len(good):
        best = int(min(good, key=lambda s: (domain['energy'][s], s)))
        result.update(code=best, used=int(domain['used'][best]), energy=float(domain['energy'][best]))
    return result


def search(case, solve_subset):
    """Raise k from the lower bound; stop at the first subset solve_subset solves.

    solve_subset(subset) returns a dict with at least 'found' (and 'code', 'used'
    when found). Every attempt is kept in the record.
    """
    n, m = len(case['tasks']), len(case['hosts'])
    attempts = []
    for k in range(lower_bound(case), m + 1):
        for subset in subsets(case, k):
            result = solve_subset(subset)
            attempts.append(dict(k=k, subset=list(subset), **result))
            if result['found']:
                return {'found': True, 'k': k, 'subset': list(subset), 'hosts': result['used'],
                        'placement': placement(result['code'], n, k, subset, case), 'attempts': attempts}
    return {'found': False, 'k': None, 'subset': None, 'hosts': None, 'placement': None, 'attempts': attempts}


def trivial(case, subset):
    """k=1: the single state puts every task on that host."""
    demand, capacity = arrays(case)
    ok = bool((demand.sum(axis=0) <= capacity[subset[0]]).all())
    return dict(index=np.zeros(1, dtype=np.uint64), energy=np.zeros(1), feasible=np.array([ok]),
                used=np.array([1], dtype=np.uint8))
