"""Sequential placement environment for the fixed five-task, three-host study."""

import numpy as np

from src.placement import _arrays, evaluate_placement


class PlacementEnv:
    def __init__(self, instance):
        self.instance = instance
        self.demand, self.capacity = _arrays(instance)
        if self.demand.shape != (5, 2) or self.capacity.shape != (3, 2):
            raise ValueError('Exactly five tasks and three hosts are required.')
        self.reset()

    def reset(self):
        self.placement = [-1] * 5
        self.remaining = self.capacity.copy()
        self.done = not self.action_mask().any()
        self.status = 'no_placement_found' if self.done else 'running'
        return self._observation()

    def action_mask(self):
        return np.array([self.placement[t] < 0 and
                         np.all(self.demand[t] <= self.remaining[h])
                         for t in range(5) for h in range(3)], dtype=bool)

    def step(self, action):
        if (self.done or not isinstance(action, (int, np.integer)) or
                not 0 <= action < 15 or not self.action_mask()[action]):
            raise ValueError('Illegal action or episode already finished.')
        task, host = divmod(action, 3)
        was_unused = host not in self.placement
        self.placement[task] = host
        self.remaining[host] -= self.demand[task]
        reward = -1 if was_unused else 0
        if -1 not in self.placement:
            self.done = True
            self.status = 'feasible'
        elif not self.action_mask().any():
            reward -= 4
            self.done = True
            self.status = 'no_placement_found'
        return self._observation(), reward, self.done

    def result(self):
        if self.status == 'feasible':
            evaluated = evaluate_placement(self.instance, self.placement)
            if not evaluated['feasible']:
                raise ValueError('Completed placement is infeasible.')
            return dict(status=self.status, found_valid=True,
                        objective=evaluated['objective'], placement=self.placement.copy())
        return dict(status=self.status, found_valid=False, objective=None, placement=None)

    def _observation(self):
        largest_cpu, largest_ram = self.capacity.max(axis=0)
        active = len(set(self.placement) - {-1})
        mask = self.action_mask().reshape(5, 3)
        values = []
        for host in range(3):
            cpu, ram = self.capacity[host]
            rem_cpu, rem_ram = self.remaining[host]
            values.extend((rem_cpu / cpu, rem_ram / ram, cpu / largest_cpu,
                           ram / largest_ram, float(host in self.placement),
                           rem_cpu / largest_cpu, rem_ram / largest_ram))
        for task in range(5):
            cpu, ram = self.demand[task]
            values.extend((float(self.placement[task] < 0), cpu / largest_cpu,
                           ram / largest_ram, mask[task].sum() / 3))
        unplaced = np.array([p < 0 for p in self.placement])
        pending = self.demand[unplaced].sum(axis=0)
        remaining = self.remaining.sum(axis=0)
        values.extend((unplaced.sum() / 5, pending[0] / max(1, remaining[0]),
                       pending[1] / max(1, remaining[1]), active / 3))
        return np.asarray(values, dtype=np.float32)
