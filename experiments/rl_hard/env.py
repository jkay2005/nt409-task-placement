"""Padded sequential placement environment."""
import numpy as np
from src.placement import _arrays, evaluate_placement

N_MAX, M_MAX = 10, 4

class PlacementEnv:
    def __init__(self, instance):
        self.instance = instance
        self.demand, self.capacity = _arrays(instance)
        self.n, self.m = len(self.demand), len(self.capacity)
        if not (1 <= self.n <= N_MAX and 1 <= self.m <= M_MAX):
            raise ValueError('Instance exceeds padded shape.')
        self.reset()

    def reset(self):
        self.placement = [-1] * self.n
        self.remaining = self.capacity.copy()
        self.done = not self.action_mask().any()
        self.status = 'no_placement_found' if self.done else 'running'
        return self._observation()

    def action_mask(self):
        mask = np.zeros((N_MAX, M_MAX), dtype=bool)
        for t in range(self.n):
            if self.placement[t] < 0:
                mask[t, :self.m] = np.all(self.demand[t] <= self.remaining, axis=1)
        return mask.ravel()

    def step(self, action):
        mask = self.action_mask()
        if self.done or not isinstance(action, (int, np.integer)) or not 0 <= action < len(mask) or not mask[action]:
            raise ValueError('Illegal action or episode already finished.')
        task, host = divmod(action, M_MAX)
        was_unused = host not in self.placement
        self.placement[task] = host
        self.remaining[host] -= self.demand[task]
        reward = -1 if was_unused else 0
        if -1 not in self.placement:
            self.done, self.status = True, 'feasible'
        elif not self.action_mask().any():
            reward -= 4
            self.done, self.status = True, 'no_placement_found'
        return self._observation(), reward, self.done

    def result(self):
        if self.status == 'feasible':
            evaluated = evaluate_placement(self.instance, self.placement)
            if not evaluated['feasible']:
                raise ValueError('Completed placement is infeasible.')
            return dict(status=self.status, found_valid=True, objective=evaluated['objective'], placement=self.placement.copy())
        return dict(status=self.status, found_valid=False, objective=None, placement=None)

    def _observation(self):
        largest_cpu, largest_ram = self.capacity.max(axis=0)
        active = len(set(self.placement) - {-1})
        mask = self.action_mask().reshape(N_MAX, M_MAX)
        values = []
        for host in range(M_MAX):
            if host < self.m:
                cpu, ram = self.capacity[host]
                rem_cpu, rem_ram = self.remaining[host]
                values.extend((rem_cpu / cpu, rem_ram / ram, cpu / largest_cpu,
                               ram / largest_ram, float(host in self.placement),
                               rem_cpu / largest_cpu, rem_ram / largest_ram))
            else:
                values.extend((0,) * 7)
        for task in range(N_MAX):
            if task < self.n:
                cpu, ram = self.demand[task]
                values.extend((float(self.placement[task] < 0), cpu / largest_cpu,
                               ram / largest_ram, mask[task].sum() / self.m))
            else:
                values.extend((0,) * 4)
        pending = self.demand[np.array(self.placement) < 0].sum(axis=0)
        remaining = self.remaining.sum(axis=0)
        values.extend((sum(p < 0 for p in self.placement) / self.n,
                       pending[0] / max(1, remaining[0]), pending[1] / max(1, remaining[1]), active / self.m))
        return np.asarray(values, dtype=np.float32)
