import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from experiments import sampling_baseline as baseline


class SamplingBaselineTests(unittest.TestCase):
    def test_exact_with_ties_and_monte_carlo(self):
        energy = np.array([0., .004, 1., 1.003, 2., 3.])
        domain = np.array([1, 1, 1, 1, 0, 0], bool)
        feasible = np.array([0, 1, 1, 1, 0, 1], bool)
        optimal = np.array([0, 1, 0, 1, 0, 0], bool)
        hosts = np.array([0, 2, 3, 2, 0, 4])
        # Shift tied energies within the 1e-9 rule.
        energy[[1, 3]] = [5e-10, 1 + 5e-10]
        exact = baseline.exact_decisions(energy, domain, feasible, optimal, hosts, 2, (1, 8))
        self.assertAlmostEqual(exact["sample_uniform", 1][0], optimal.mean())
        self.assertAlmostEqual(exact["sample_valid_dw", 1][0], optimal[domain].mean())
        rng = np.random.default_rng(183)
        for policy, support in (("sample_uniform", np.arange(6)), ("sample_valid_dw", np.flatnonzero(domain))):
            draws = rng.choice(support, size=(20000, 8))
            # First minimum energy group in sample order.
            groups = np.searchsorted([.5, 1.5, 2.5], energy[draws])
            first = draws[np.arange(len(draws)), groups.argmin(axis=1)]
            self.assertAlmostEqual(exact[policy, 8][0], optimal[first].mean(), delta=.015)
            self.assertAlmostEqual(exact[policy, 8][1], feasible[first].mean(), delta=.015)

    def test_freeze_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(baseline, "OUT", Path(tmp)):
            with self.assertRaises(FileExistsError):
                baseline.freeze()

    def test_all_cached_keys(self):
        found = baseline.case_files()
        self.assertEqual(len(found), 72)
        self.assertEqual(len({path for _, _, path, _ in found}), 72)


if __name__ == "__main__":
    unittest.main()
