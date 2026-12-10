import json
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
        reverse = report.sign_test(frame, "q", "b", "less")
        self.assertEqual(reverse["p_value"], 0.875)

    def test_seed_mean_excludes_pending(self):
        rows = pd.DataFrame({"instance_id": ["a", "a", "a", "b"],
                             "policy": ["q"] * 4, "status": ["done", "done", "pending", "done"],
                             "p": [2] * 4, "angle_mode": ["cobyla"] * 4,
                             "seed": [0, 1, 2, 0], "optimal": [1., 0., 0., 1.]})
        rates = report.seed_mean(rows, "q", 2, "cobyla")
        self.assertEqual(rates.to_dict(), {"a": .5, "b": 1.})

    def test_pending_kept_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            matrix = [dict(case="a", p=p, seed=seed, angle_mode="cobyla")
                      for p, seed in ((1, 1), (1, 2), (2, 1))]
            (root / "protocol.json").write_text(json.dumps({"status": "FROZEN", "matrix": matrix}))
            path = root / "runs/v1/a/cobyla_p1_s1.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"status": "done", "optimal": False, "feasible": True, "hosts": 3}))
            failed = root / "runs/v1/a/cobyla_p2_s1.json"
            failed.write_text(json.dumps({"status": "failed", "error": "test"}))
            extra, hashes, _ = report.load_n37b(root)
            self.assertEqual([r["status"] for r in extra], ["done", "pending", "failed"])
            self.assertEqual(len(hashes), 3)

            q = pd.DataFrame([dict(instance_id="a", size="L3", rho_target=.6,
                                   correlation="pos", trap=False, milp_hosts=3, policy="qaoa_valid_dw",
                                   p=p, seed=0, angle_mode="cobyla", status="done", optimal=optimal,
                                   feasible=True, hosts=3) for p, optimal in ((1, True), (2, False))])
            comparison = pd.DataFrame([dict(instance_id="a", level="L3", policy=policy,
                                            optimal=policy == "FirstFit", hosts=3, status="done", p=1)
                                       for policy in ("FirstFit", "BFD", "MILP", "dqn", "ppo", "linear_q", "random")])
            empty = pd.DataFrame(columns=["status", "p", "optimal"])
            sampler = pd.DataFrame([dict(instance_id="a", policy="sample_valid_dw", K=k,
                                         p_opt_decision=.25) for k in (1, 64, 1024)])
            cases = report.build_cases(q, empty, sampler, comparison,
                                       {"cases": [], "matrix": [{"benchmark": "v1", "case": "a"}]}, extra)
            case = cases.iloc[0]
            self.assertEqual((case.qaoa_p1, case.qaoa_p1_s0, case.qaoa_p1_n_seeds,
                              case.qaoa_p1_pending, case.qaoa_p2_pending), (.5, 1., 2, 1, 0))
            self.assertEqual(case.qaoa_p2_failed, 1)
            n37 = report.make_n37(cases)["L3"]
            self.assertEqual((n37["configs"]["p1"]["runs_done"],
                              n37["configs"]["p1"]["runs_pending"]), (2, 1))
            self.assertEqual(n37["configs"]["p1"]["seeds_available"], 2)
            self.assertEqual(n37["configs"]["p1"]["feasible_rate"], 1.)
            self.assertEqual((n37["p1_vs_p2"]["one_sided_p1_greater"]["win"],
                              n37["p1_vs_p2"]["one_sided_p1_greater"]["loss"]), (1, 0))


if __name__ == "__main__":
    unittest.main()
