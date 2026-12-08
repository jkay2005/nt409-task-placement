"""Enumerate valid domain-wall states and N32 Q-DW-UP energies."""
import hashlib
import json
from pathlib import Path

import numpy as np


PENALTIES = {"A": 4, "lam1": 4, "lam2": 8}


def case_hash(case):
    payload = {"case": {k: case[k] for k in ("tasks", "hosts")}, "penalties": PENALTIES,
               "index_format": "uint64"}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def enumerate_domain(case, optimum, cache=None):
    """Return arrays in domain-state order; index is little-endian Qiskit order."""
    path = Path(cache) / (case_hash(case) + ".npz") if cache is not None else None
    if path is not None and path.exists():
        with np.load(path) as saved:
            return {key: saved[key] for key in saved.files}
    demand = np.array([[t[r] for r in ("cpu", "ram")] for t in case["tasks"]], dtype=np.int16)
    capacity = np.array([[h[r] for r in ("cpu", "ram")] for h in case["hosts"]], dtype=np.int16)
    n, m = len(demand), len(capacity)
    width, total = n * (m - 1), m ** n * (1 << m)
    indices = np.empty(total, dtype=np.uint64)
    energy = np.empty(total, dtype=np.float64)
    feasible = np.empty(total, dtype=bool)
    hosts = np.empty(total, dtype=np.uint8)
    ybits = np.arange(1 << m, dtype=np.uint64)
    y = ((ybits[:, None] >> np.arange(m, dtype=np.uint64)) & 1).astype(np.int16)
    ycount = y.sum(axis=1).astype(np.uint8)
    for start in range(0, m ** n, 32768):
        stop = min(start + 32768, m ** n)
        codes = np.arange(start, stop, dtype=np.uint32)
        wall_index = np.zeros(stop - start, dtype=np.uint64)
        usage = np.zeros((stop - start, m, 2), dtype=np.int16)
        for task in range(n):
            host = ((codes // (m ** task)) % m).astype(np.uint8)
            wall_index |= ((1 << host) - 1).astype(np.uint64) << (task * (m - 1))
            usage[np.arange(stop - start), host] += demand[task]
        limits = capacity[None, :, :] * y[:, :, None]
        valid = (usage[:, None, :, :] <= limits[None, :, :, :]).all(axis=(2, 3))
        g = y[None, :, :, None] - usage[:, None, :, :] / capacity[None, None, :, :]
        e = ycount[None, :] + (-PENALTIES["lam1"] * g + PENALTIES["lam2"] * g * g).sum(axis=(2, 3))
        span = slice(start * len(y), stop * len(y))
        indices[span] = (wall_index[:, None] | (ybits[None, :] << width)).ravel()
        energy[span] = e.ravel()
        feasible[span] = valid.ravel()
        hosts[span] = np.broadcast_to(ycount, valid.shape).ravel()
    optimal = feasible & (hosts == optimum)
    minimum = energy.min()
    false_minimum = np.array(bool(np.any((energy <= minimum + 1e-9) & ~optimal)))
    result = dict(index=indices, energy=energy, feasible=feasible, hosts=hosts, optimal=optimal,
                  false_minimum=false_minimum)
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, **result)
    return result
