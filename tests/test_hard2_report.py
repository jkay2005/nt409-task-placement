import tempfile
import unittest
from pathlib import Path

import pandas as pd

from experiments import hard2_report as report


class Hard2ReportTest(unittest.TestCase):
    def test_sign_test_ignores_ties_and_uses_one_sided_tail(self):
        frame = pd.DataFrame({"q": [1, 1, 0, 1], "b": [0, 0, 1, 1]})
        result = report.sign_test(frame, "q", "b", "greater")
        self.assertEqual((result["n"], result["win"], result["tie"], result["loss"]), (4, 2, 1, 1))
        self.assertEqual(result["p_value"], 0.5)

    def test_seed_mean_excludes_pending(self):
        rows = pd.DataFrame({"instance_id": ["a", "a", "a", "b"],
                             "policy": ["q"] * 4, "status": ["done", "done", "pending", "done"],
                             "p": [2] * 4, "angle_mode": ["cobyla"] * 4,
                             "seed": [0, 1, 2, 0], "optimal": [1., 0., 0., 1.]})
        rates = report.seed_mean(rows, "q", 2, "cobyla")
        self.assertEqual(rates.to_dict(), {"a": .5, "b": 1.})

    def test_pending_kept_and_refuses_overwrite(self):
        protocol, (q, b, sampler, comparison), _ = report.load_inputs()
        cases = report.build_cases(q, b, sampler, comparison, protocol)
        l4 = cases[(cases.benchmark == "v1") & (cases["size"] == "L4")]
        self.assertEqual(len(l4), 24)
        self.assertEqual(int(l4.qaoa_p1_pending.sum()), 17)
        self.assertEqual(int(l4.qaoa_p1.notna().sum()), 7)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileExistsError):
                report.run(Path(folder), make_figures=False)


if __name__ == "__main__":
    unittest.main()
