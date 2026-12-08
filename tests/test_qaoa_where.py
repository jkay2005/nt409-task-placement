import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from experiments import qaoa_where


class QaoaWhereTest(unittest.TestCase):
    def test_case_means_and_signs(self):
        combined = []
        for name, qaoa, ff, bfd, dqn, ppo in (
            ("one", (True, False, True, True, True), False, True, (False, True), (False, False)),
            ("two", (False, False, False, True, True), True, False, (True, True), (False, True)),
        ):
            for policy, values in (("qaoa_valid_dw", qaoa), ("FirstFit", (ff,)),
                                   ("BFD", (bfd,)), ("dqn", dqn), ("ppo", ppo)):
                for value in values:
                    combined.append({"instance_id": name, "level": "L0", "policy": policy,
                                     "p": "2" if policy == "qaoa_valid_dw" else "", "optimal": str(value)})
        sampling = [{"instance_id": name, "level": "L0", "rho_target": "0.9",
                     "correlation": "anti", "trap": "True", "K": "1024",
                     "policy": "sample_valid_dw", "p_opt_decision": str(p0)}
                    for name, p0 in (("one", .6), ("two", .6))]
        rows = qaoa_where.case_rows(combined, sampling)
        self.assertEqual(len(rows), 2)
        self.assertAlmostEqual(rows[0]["qaoa"], .8)
        self.assertAlmostEqual(rows[0]["rl"], .5)
        self.assertAlmostEqual(rows[0]["vs_classic"], -.2)
        self.assertAlmostEqual(rows[0]["vs_p0"], .2)
        group = qaoa_where.grouped(rows)["level"][0]
        self.assertEqual((group["classic_higher"], group["classic_lower"]), (0, 2))
        self.assertEqual((group["p0_higher"], group["p0_lower"]), (1, 1))

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(qaoa_where, "FIGURES", Path(directory)):
                (Path(directory) / "where_qaoa_helps.png").touch()
                with self.assertRaises(FileExistsError):
                    qaoa_where.main()


if __name__ == "__main__":
    unittest.main()
