"""B2: base variant reproduces B1; each variant fixes a case where the B1 loop strands tasks."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from experiments.knapsack_b import campaign as b1
from experiments.knapsack_b.core import solve as solve_b1
from experiments.knapsack_b2 import campaign
from experiments.knapsack_b2.core import solve
from src.placement import evaluate_placement


def case(tasks, hosts):
    return {'schema_version': 1, 'objective': 'min_active_hosts', 'instance_id': 'toy',
            'tasks': [{'id': f't{i}', 'cpu': c, 'ram': r} for i, (c, r) in enumerate(tasks)],
            'hosts': [{'id': f'h{i}', 'cpu': c, 'ram': r} for i, (c, r) in enumerate(hosts)]}


# Found by random search: the B1 loop (exact) ends NOT_PLACED, the named variant places everything.
FIXED = {
    'lookahead': case([(6, 4), (2, 7), (4, 6), (4, 6), (6, 1), (3, 4)], [(10, 10)] * 3),
    'largest': case([(3, 7), (5, 2), (6, 6), (2, 4), (4, 6), (3, 3)], [(10, 10)] * 3),
    'retry': case([(2, 4), (4, 7), (4, 2), (1, 5), (7, 4)], [(6, 6), (10, 7), (8, 11)]),
}


class VariantTest(unittest.TestCase):
    def test_base_reproduces_b1(self):
        for item in [b1.cases('dev')[0]['case'], FIXED['lookahead']]:
            for method, p in (('exact', None), ('p0', None), ('qaoa', 1)):
                old, new = solve_b1(item, method, 4, p, seed=1), solve(item, method, 4, p, seed=1)
                self.assertEqual((old['placement'], old['nfev'], old['fallbacks']),
                                 (new['placement'], new['nfev'], new['fallbacks']))

    def test_each_variant_fixes_its_case(self):
        for variant, item in FIXED.items():
            self.assertEqual(solve(item, 'exact', 4)['status'], 'NOT_PLACED')
            result = solve(item, 'exact', 4, variant=variant)
            self.assertEqual(result['status'], 'PLACED', variant)
            check = evaluate_placement(item, np.array(result['placement']))
            self.assertTrue(check['feasible'])
            self.assertEqual(check['objective'], result['hosts'])
        self.assertGreater(solve(FIXED['retry'], 'exact', 4, variant='retry')['attempts_used'], 1)

    def test_retry_counts_budget_over_attempts(self):
        result = solve(FIXED['retry'], 'qaoa', 4, 1, variant='retry')
        self.assertEqual(result['nfev'], sum(s['nfev'] for a in result['attempts'] for s in a['steps']))

    def test_unknown_variant(self):
        with self.assertRaises(ValueError):
            solve(FIXED['retry'], 'exact', 4, variant='nope')


class CampaignTest(unittest.TestCase):
    def test_freeze_and_summary_with_pending_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            campaign.write(root / 'variant_selection.json', {'variant': 'lookahead'})
            campaign.write(root / 'dev_review.json', {'approved_by': 'test'})
            protocol = campaign.freeze('test', root / 'test')
            self.assertEqual(len(protocol['matrix']), 96 * 7)
            summary = campaign.summarize('test', root / 'test')
            self.assertEqual(summary['counts']['qaoa']['pending'], 96 * 3)
            self.assertGreater(summary['mean_rate']['b1_qaoa'], 0)
            self.assertIn('H1', summary['hypotheses'])

    def test_freeze_refuses_when_no_variant_won(self):
        with tempfile.TemporaryDirectory() as folder:
            campaign.write(Path(folder) / 'variant_selection.json', {'variant': None})
            with self.assertRaises(ValueError):
                campaign.freeze('dev', Path(folder) / 'dev')


if __name__ == '__main__':
    unittest.main()
