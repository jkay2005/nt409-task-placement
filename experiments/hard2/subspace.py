"""Exact valid domain-wall QAOA in the task-host and activation subspace."""
import numpy as np
import psutil

from experiments.hard.encoding import build_dw_up
from src.ising import build_ising, scale_ising


class BlockedMemory(MemoryError):
    pass


def memory_guard(states, available=None):
    available = psutil.virtual_memory().available if available is None else available
    needed = states * (16 + 8) * 4
    if needed > min(6 * 2**30, available - 2**30):
        raise BlockedMemory(f'need {needed / 2**30:.3f} GiB; available {available / 2**30:.3f} GiB')
    return needed


class DomainEvaluator:
    def __init__(self, case, energy, p):
        if p < 1:
            raise ValueError('p must be positive')
        self.n, self.m, self.p = len(case['tasks']), len(case['hosts']), p
        self.shape = (self.m,) * self.n + (2,) * self.m
        self.size = self.m ** self.n * 2 ** self.m
        if len(energy) != self.size:
            raise ValueError('Domain size mismatch')
        memory_guard(self.size)
        bundle = build_dw_up(case, A=4, lam1=4, lam2=8)
        raw, self.offset = build_ising(bundle)
        _, self.scaling = scale_ising(raw, method='max_abs')
        self.energy = (energy - self.offset) / self.scaling['scale']
        self.qubits = self.n * (self.m - 1) + self.m

    def _state(self, angles):
        angles = np.asarray(angles, dtype=float)
        if angles.shape != (2 * self.p,) or not np.isfinite(angles).all():
            raise ValueError('Invalid angles')
        memory_guard(self.size)
        state = np.full(self.shape, 1 / np.sqrt(self.size), dtype=np.complex128)
        for beta, gamma in zip(angles[:self.p], angles[self.p:]):
            state *= np.exp(-1j * gamma * self.energy).reshape(self.shape)
            c, s = np.cos(beta), -1j * np.sin(beta)
            for task in range(self.n):
                axis = self.n - 1 - task
                view = np.moveaxis(state, axis, 0)
                for host in range(self.m - 1):
                    left = view[host].copy()
                    right = view[host + 1].copy()
                    view[host] = c * left + s * right
                    view[host + 1] = s * left + c * right
            for bit in range(self.m):
                view = np.moveaxis(state, self.n + self.m - 1 - bit, 0)
                zero = view[0].copy()
                one = view[1].copy()
                view[0] = c * zero + s * one
                view[1] = s * zero + c * one
        return state

    def probabilities(self, angles):
        state = self._state(angles)
        return np.abs(state.ravel()) ** 2

    def expectation(self, angles):
        return float(self.probabilities(angles) @ self.energy)
