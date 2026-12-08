"""N36 generator, bit order, energy, and overwrite checks."""
import itertools
import tempfile
import unittest
from pathlib import Path

import numpy as np

from experiments.hard.encoding import build_dw_up, decode
from experiments.hard2 import baselines, domain, instances


class Hard2DataTests(unittest.TestCase):
    def setUp(self):
        self.case = {"schema_version": 1, "instance_id": "tiny", "objective": "min_active_hosts",
                     "tasks": [{"id": f"t{i}", "cpu": 1, "ram": 1} for i in range(3)],
                     "hosts": [{"id": f"h{i}", "cpu": 2, "ram": 2} for i in range(3)]}

    def test_generator_deterministic(self):
        a = instances.generate_instance("S21", 0.9, "anti", 5_000_000)
        self.assertEqual(a, instances.generate_instance("S21", 0.9, "anti", 5_000_000))
        self.assertEqual((len(a["tasks"]), len(a["hosts"])), (9, 3))

    def test_domain_matches_qubo_and_decode(self):
        bundle = build_dw_up(self.case, A=4, lam1=4, lam2=8)
        got = domain.enumerate_domain(self.case, 2)
        objective = bundle["qubo"].objective
        self.assertEqual(len(got["index"]), 3 ** 3 * 2 ** 3)
        domain_indices = set(got["index"])
        for bits in itertools.product((0, 1), repeat=9):
            # product order is immaterial; only domain indices are tested.
            index = sum(bit << k for k, bit in enumerate(bits))
            if index not in domain_indices:
                continue
            row = np.flatnonzero(got["index"] == index)[0]
            vector = np.asarray(bits, dtype=int)
            decoded = decode(bundle, vector)
            expected_feasible = all(decoded["usage"][h][r] <= 2 * vector[6 + h]
                                    for h in range(3) for r in range(2))
            self.assertEqual(bool(got["feasible"][row]), expected_feasible)
            self.assertEqual(int(got["hosts"][row]), int(vector[-3:].sum()))
            self.assertAlmostEqual(float(got["energy"][row]), objective.evaluate(vector), places=8)

    def test_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                baselines.run(output=Path(tmp))


if __name__ == "__main__":
    unittest.main()
