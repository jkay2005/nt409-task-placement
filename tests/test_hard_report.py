"""Small data-shape checks; no campaign runs."""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from experiments.hard_report import build, normalized, rate, win_tie_loss


class HardReportTests(unittest.TestCase):
    def test_blocked_and_infeasible_kept(self):
        q = pd.DataFrame([{"instance_id":"a", "policy":"qaoa_valid_dw", "status":"BLOCKED", "feasible":"", "gap":"", "p":"2"}])
        r = pd.DataFrame([{"instance_id":"a", "policy":"masked_random", "feasible":"False", "gap":"", "hosts":"", "optimal":"False"}])
        both = normalized(q, r)
        self.assertEqual(len(both), 2)
        self.assertEqual(both.iloc[0].status, "BLOCKED")
        self.assertEqual(both.iloc[1].gap, "infeasible")
        self.assertEqual(both.iloc[1].policy, "random")

    def test_win_tie_loss_and_infeasible_loss(self):
        q = pd.DataFrame([{"instance_id":"a","feasible":"True","hosts":"2"},
                          {"instance_id":"b","feasible":"True","hosts":"3"},
                          {"instance_id":"c","feasible":"False","hosts":""}])
        b = pd.DataFrame([{"instance_id":"a","feasible":"True","hosts":"3"},
                          {"instance_id":"b","feasible":"True","hosts":"3"},
                          {"instance_id":"c","feasible":"False","hosts":""}])
        self.assertEqual(win_tie_loss(q,b), {"win":1,"tie":1,"loss":1,"runs":3})

    def test_case_first_rate(self):
        rows = pd.DataFrame([{"instance_id":"a","optimal":"True"}]*9 +
                            [{"instance_id":"b","optimal":"False"}])
        got = rate(rows)
        self.assertEqual(got["rate"], .5)
        self.assertEqual((got["successes"],got["runs"]),(9,10))

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "figures"
            folder.mkdir()
            with self.assertRaises(FileExistsError):
                build(figures=folder)


if __name__ == "__main__":
    unittest.main()
