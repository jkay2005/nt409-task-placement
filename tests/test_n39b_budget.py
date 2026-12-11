"""N39b: exact p=0 loop rate and QAOA budget accounting."""
import unittest

import numpy as np

from experiments.hard3.campaign import solve_case
from experiments.hard3.decision import enumerate_subset, subsets
from experiments.hard5.budget import p0_rate, qaoa_budget


class BudgetTest(unittest.TestCase):
    def test_p0_rate_formula(self):
        self.assertEqual(p0_rate([], 1024), 0.0)
        self.assertAlmostEqual(p0_rate([0.5], 1), 0.5)
        self.assertAlmostEqual(p0_rate([0.5, 0.5], 1), 0.75)
        self.assertAlmostEqual(p0_rate([1e-3], 1024), 1 - (1 - 1e-3) ** 1024)
        self.assertLess(p0_rate([1e-4], 1024), p0_rate([1e-4], 4096))

    def test_formula_matches_simulated_loop(self):
        # A tight 4-host case: the loop must reach k=OPT; compare exact rate with many seeds.
        case = {'schema_version': 1, 'objective': 'min_active_hosts', 'instance_id': 'tight',
                'tasks': [{'id': f't{i}', 'cpu': c, 'ram': r} for i, (c, r) in
                          enumerate([(5, 2), (4, 3), (3, 5), (2, 6), (4, 4), (3, 3)])],
                'hosts': [{'id': f'h{i}', 'cpu': c, 'ram': r} for i, (c, r) in
                          enumerate([(8, 8), (8, 7), (7, 8), (8, 8)])]}
        exhaustive = solve_case(case, 'exhaustive', 0)
        optimum = exhaustive['seeds']['all']['hosts']
        fractions = [d['feasible_states'] / d['states'] for d in exhaustive['diagnostics'] if d['k'] == optimum]
        hits = []
        for seed in range(300):
            rng = np.random.default_rng(seed)
            found = False
            for subset in subsets(case, optimum):
                d = enumerate_subset(case, subset)
                if d['feasible'][rng.integers(len(d['feasible']), size=4)].any():
                    found = True
                    break
            hits.append(found)
        self.assertAlmostEqual(np.mean(hits), p0_rate(fractions, 4), delta=0.09)

    def test_qaoa_budget(self):
        report = {'nfev_total': 200, 'seeds': {'0': {'attempts': [1]}, '1': {'attempts': [1, 2, 3]}}}
        self.assertEqual(qaoa_budget(report, 100), 100 * 200 + 1024 * 2)


if __name__ == '__main__':
    unittest.main()
