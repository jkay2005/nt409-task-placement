"""N40: the confirmation uses the frozen N39c angle, the N39 loop, and exact budget arithmetic."""
import inspect
from pathlib import Path
import tempfile
import unittest

import numpy as np

from experiments.hard2.campaign import read
from experiments.hard3.campaign import solve_case
from experiments.hard5.budget import p0_rate
from experiments.hard6 import transfer
from experiments.hard7 import confirm
from tests.test_n39c_transfer import case


class ConfirmTest(unittest.TestCase):
    def test_solve_matches_earlier_loops(self):
        point = read(confirm.ANGLES)['point']
        report = confirm.solve(case(), point)
        self.assertEqual(report['transfer'], transfer.solve_fixed(case(), point))
        self.assertEqual(report['p0'], solve_case(case(), 'p0', 0)['seeds'])
        first = report['transfer']['0']['attempts'][0]
        diagnostic = next(d for d in report['diagnostics'] if d['subset'] == first['subset'])
        self.assertAlmostEqual(diagnostic['p_feasible_transfer'], first['p_feasible'], places=12)

    def test_zero_angle_gives_uniform_mass(self):
        for d in confirm.solve(case(), [0.] * 4)['diagnostics']:
            self.assertAlmostEqual(d['p_feasible_transfer'], d['p_feasible_uniform'], places=12)

    def test_break_even_is_smallest_k(self):
        fractions = [[0.001], [0.0005, 0.002]]
        k = confirm.break_even(fractions, 0.6)
        mean = lambda n: np.mean([p0_rate(f, n) for f in fractions])
        self.assertGreaterEqual(mean(k), 0.6)
        self.assertLess(mean(k - 1), 0.6)
        self.assertIsNone(confirm.break_even([[0.0]], 0.5))

    def test_solver_side_reads_no_labels(self):
        for function in (confirm.solve, confirm.run, confirm.freeze):
            self.assertNotIn('labels', inspect.getsource(function).replace('no labels', ''))

    def test_seeds_are_unused(self):
        earlier = [c['seed'] for path in confirm.EARLIER for c in read(path)]
        self.assertGreater(confirm.SEED_START, max(earlier))
        self.assertEqual(confirm.TOTAL, sum(confirm.PER_CELL[g] for g, *_ in confirm.n39_data.cells()))

    def test_hash_ignores_line_endings(self):
        with tempfile.TemporaryDirectory(dir=confirm.ROOT) as folder:
            a, b = Path(folder) / 'a', Path(folder) / 'b'
            a.write_bytes(b'x\ny\n')
            b.write_bytes(b'x\r\ny\r\n')
            self.assertEqual(*confirm.hashes([a, b]).values())


if __name__ == '__main__':
    unittest.main()
