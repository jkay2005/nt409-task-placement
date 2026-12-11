"""N39c trial: fixed-angle loop and label-free angle choice."""
import inspect
import unittest

import numpy as np

from experiments.hard3.decision import SubsetEvaluator, enumerate_subset
from experiments.hard6 import transfer


def case(name='c'):
    return {'schema_version': 1, 'objective': 'min_active_hosts', 'instance_id': name,
            'tasks': [{'id': f't{i}', 'cpu': c, 'ram': r} for i, (c, r) in
                      enumerate([(5, 2), (4, 3), (3, 5), (2, 6), (4, 4)])],
            'hosts': [{'id': f'h{i}', 'cpu': c, 'ram': r} for i, (c, r) in
                      enumerate([(10, 9), (9, 10), (8, 8), (11, 8)])]}


class TransferTest(unittest.TestCase):
    def test_choose_picks_lowest_mean_energy(self):
        points = [dict(point=[0.0, 0.0, 0.0, 0.0]), dict(point=[0.3, 0.3, 0.7, 0.7])]
        chosen, scores = transfer.choose(points, [case('a'), case('b')])
        self.assertEqual(chosen, int(np.argmin(scores)))
        self.assertEqual(len(scores), 2)

    def test_zero_angles_equal_uniform_sampler(self):
        c = case()
        fixed = transfer.solve_fixed(c, [0.0, 0.0, 0.0, 0.0])
        for seed, outcome in fixed.items():
            for attempt in outcome['attempts']:
                d = enumerate_subset(c, attempt['subset'])
                self.assertAlmostEqual(attempt['p_feasible'], float(d['feasible'].mean()), places=12)

    def test_fixed_angles_used_without_training(self):
        c = case()
        point = [0.4, 0.2, 0.6, 0.3]
        outcome = transfer.solve_fixed(c, point)['0']
        subset = outcome['attempts'][0]['subset']
        d = enumerate_subset(c, subset)
        expected = SubsetEvaluator(c, subset, d['energy'], 2).probabilities(point)
        self.assertAlmostEqual(outcome['attempts'][0]['p_feasible'], float(expected @ d['feasible']), places=12)

    def test_first_subset_skips_empty_lower_bound(self):
        # LB=2 per resource (CPU from h0+h1, RAM from h2+h3) but no 2-host subset covers both.
        c = {'schema_version': 1, 'objective': 'min_active_hosts', 'instance_id': 'x',
             'tasks': [{'id': 't0', 'cpu': 9, 'ram': 9}],
             'hosts': [{'id': 'h0', 'cpu': 9, 'ram': 1}, {'id': 'h1', 'cpu': 9, 'ram': 1},
                       {'id': 'h2', 'cpu': 1, 'ram': 9}, {'id': 'h3', 'cpu': 1, 'ram': 9}]}
        c['tasks'] = [{'id': 't0', 'cpu': 15, 'ram': 15}]
        self.assertEqual(transfer.lower_bound(c), 2)
        self.assertEqual(transfer.subsets(c, 2), [])
        self.assertEqual(len(transfer.first_subset(c)), 4)

    def test_selection_reads_no_labels(self):
        for function in (transfer.choose, transfer.candidates, transfer.solve_fixed):
            self.assertNotIn('labels.json', inspect.getsource(function))
            self.assertNotIn('milp', inspect.getsource(function))


if __name__ == '__main__':
    unittest.main()
