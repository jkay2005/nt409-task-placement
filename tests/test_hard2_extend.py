import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments import n37b_extend as extend
from experiments.hard2 import campaign


class ExtendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / 'n37b'

    def test_matrix(self):
        rows = extend.matrix()
        self.assertEqual(len(rows), 120)
        self.assertEqual([sum(row['tier'] == tier for row in rows) for tier in (1, 2, 3)],
                         [48, 48, 24])
        self.assertEqual(set(rows[0]), set(campaign.matrix([])[0]))
        self.assertEqual([row['seed'] for row in rows[:48]], [1] * 24 + [2] * 24)

    def test_freeze_parameters_and_source_check(self):
        protocol = extend.freeze(self.output)
        n36 = extend.read(extend.N36_PROTOCOL)
        for key in ('penalties', 'shots', 'maxiter', 'rhobeg', 'tol',
                    'initial_point_rule', 'precision', 'simulator',
                    'memory_cap_gib', 'package_versions'):
            self.assertEqual(protocol[key], n36[key])
        self.assertEqual(protocol['n36_protocol_sha256'], extend.sha(extend.N36_PROTOCOL))
        with patch.object(extend, 'source_hashes', return_value={}):
            with self.assertRaisesRegex(ValueError, 'Frozen source changed'):
                extend.checked(self.output)

    def test_run_skips_done_and_retries_failed_once(self):
        protocol = extend.freeze(self.output)
        done, failed = protocol['matrix'][:2]
        protocol['matrix'] = [done, failed]
        extend.write(self.output / 'protocol.json', protocol)
        extend.write(extend.path_for(done, self.output), dict(done, status='done', attempt=1))
        extend.write(extend.path_for(failed, self.output),
                     dict(failed, status='failed', attempt=1, error='old', time_s=2))
        with patch.object(extend, 'run_one', return_value=dict(failed, status='done', time_s=0)) as mock:
            with contextlib.redirect_stdout(io.StringIO()):
                extend.run(1, output=self.output)
                extend.run(1, output=self.output)
        mock.assert_called_once()
        self.assertEqual(mock.call_args.args[0]['seed'], failed['seed'])
        report = extend.read(extend.path_for(failed, self.output))
        self.assertEqual(report['attempt'], 2)
        self.assertEqual(report['previous_failure'], {'status': 'failed', 'error': 'old', 'time_s': 2})
        self.assertEqual(extend.read(extend.path_for(done, self.output))['attempt'], 1)

    def test_status_and_summary_on_empty_freeze(self):
        extend.freeze(self.output)
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            extend.status(self.output)
            extend.summarize(self.output)
        self.assertIn("tier 1: {'done': 0, 'failed': 0, 'BLOCKED_MEMORY': 0, 'pending': 48}",
                      stream.getvalue())
        self.assertEqual(extend.read(self.output / 'summary.json')['counts']['pending'], 120)
        with (self.output / 'results.csv').open(encoding='utf-8') as file:
            self.assertEqual(file.readline().strip().split(','),
                             ('instance_id size n m rho_target correlation trap policy p seed hosts feasible '
                              'milp_hosts gap optimal best_shot_hosts p_feasible p_opt expected_energy nfev '
                              'time_s peak_rss_mb qubits precision angle_mode leakage status').split())
        manifest = extend.read(self.output / 'manifest.json')['files_sha256']
        self.assertIn('results.csv', manifest)
        self.assertIn('protocol.json', manifest)


if __name__ == '__main__':
    unittest.main()
