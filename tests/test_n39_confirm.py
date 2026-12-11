"""N39: fresh dataset generator, frozen matrix and per-case baseline scoring."""
import inspect
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.hard4 import campaign, data


class N39Test(unittest.TestCase):
    def test_generator_shapes_and_seed_range(self):
        for group, ((n, m), rhos, _) in data.GROUPS.items():
            case = data.generate(group, rhos[0], 'anti', data.SEED_START + 1)
            self.assertEqual((len(case['tasks']), len(case['hosts'])), (n, m))
            self.assertTrue(case['instance_id'].startswith(group + '_'))
        self.assertGreater(data.SEED_START, 7_000_000)  # v1 used 1M-4M, v2 5M-7M
        self.assertEqual(sum(len(r) * 2 * c for _, r, c in data.GROUPS.values()), 96)

    def test_same_generator_as_n31(self):
        from experiments.hard import instances as n31
        a = data.generate('L3', 0.75, 'pos', 9_123_456)
        b = n31.generate_instance('L3', 0.75, 'pos', 9_123_456)
        self.assertEqual((a['tasks'], a['hosts']), (b['tasks'], b['hosts']))

    def test_matrix_puts_p2_before_p1(self):
        rows = campaign.matrix([{'instance_id': 'a'}, {'instance_id': 'b'}])
        self.assertEqual([(r['tier'], r['method'], r['p']) for r in rows[::2]],
                         [(1, 'exhaustive', 0), (2, 'p0', 0), (3, 'qaoa', 2), (4, 'qaoa', 1)])

    def test_freeze_needs_baselines(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(campaign, 'BASELINES', Path(folder) / 'none'):
                with self.assertRaises(FileNotFoundError):
                    campaign.freeze(Path(folder) / 'n39')

    def test_baseline_rates(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            rows = ['instance_id,policy,seed,hosts,feasible,time_s', 'c,FirstFit,,3,True,0', 'c,BFD,,4,True,0']
            rows += [f'c,{name},{s},{h},True,0' for name, hs in
                     (('dqn', (3, 4, 3)), ('ppo', (4, 4, 4)), ('linear_q', (3, 3, 3))) for s, h in zip((70, 71, 72), hs)]
            (path / 'results.csv').write_text('\n'.join(rows) + '\n', encoding='utf-8')
            with patch.object(campaign, 'BASELINES', path):
                rate = campaign.baseline_rates({'c': {'milp_hosts': 3}})['c']
        self.assertEqual((rate['FirstFit'], rate['BFD'], rate['best_ffbfd']), (1.0, 0.0, 1.0))
        self.assertAlmostEqual(rate['dqn'], 2 / 3)
        self.assertEqual((rate['ppo'], rate['best_rl']), (0.0, 2 / 3))

    def test_run_path_reads_no_labels(self):
        for function in (campaign.run, data.baselines):
            self.assertNotIn('labels.json', inspect.getsource(function))


if __name__ == '__main__':
    unittest.main()
