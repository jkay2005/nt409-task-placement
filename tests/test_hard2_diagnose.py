import tempfile
import unittest
from pathlib import Path

import numpy as np

from experiments.hard2_diagnose import classify, run


class DiagnoseTests(unittest.TestCase):
    def test_classification(self):
        base = dict(energy=np.array([1., 2., 3.]),
                    optimal=np.array([True, False, False]))
        report = dict(optimal=False, p_opt=.2, energy=2.)
        found = classify(report, base, .1)
        self.assertEqual(found['class_'], 'S')
        self.assertEqual(found['energy_rank'], 2)
        self.assertAlmostEqual(found['amplification'], 2)
        self.assertFalse(found['O'])
        self.assertAlmostEqual(found['hit'], 1 - .8**1024)
        self.assertEqual(classify({**report, 'optimal': True}, base, .3)['class_'], 'OK')
        self.assertEqual(classify(report, {**base, 'energy': np.array([2., 1., 3.])}, .3)['class_'], 'E')
        tied = classify(report, {**base, 'energy': np.array([1., 1., 3.])}, .3)
        self.assertEqual(tied['class_'], 'E_tie')
        self.assertTrue(tied['O'])

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileExistsError):
                run([], Path(folder))


if __name__ == '__main__':
    unittest.main()
