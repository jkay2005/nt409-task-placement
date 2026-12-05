import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.hard import tractability


def case(level):
    return {"schema_version": 1, "instance_id": level + "_tiny", "level": level,
            "objective": "min_active_hosts",
            "tasks": [{"id": "t0", "cpu": 1, "ram": 1}],
            "hosts": [{"id": f"h{i}", "cpu": 2, "ram": 2} for i in range(2)]}


class TractabilityTests(unittest.TestCase):
    def test_theory_bytes(self):
        self.assertEqual(tractability.theory_bytes(0), 16)
        self.assertEqual(tractability.theory_bytes(26), 16 * 2**26)

    def test_guard_refuses_before_allocation(self):
        with patch.object(tractability, "measure", side_effect=AssertionError("allocated")):
            self.assertEqual(tractability.guard(28, available=2**50), "BLOCKED_QUBITS")
            self.assertEqual(tractability.guard(26, available=2**50, cap=2**30), "BLOCKED_MEMORY")
            self.assertEqual(tractability.guard(3, available=0), "BLOCKED_MEMORY")

    def test_tiny_sweep_writes_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "run"
            figures = root / "figures"
            tractability.run(output, figures, [case(level) for level in tractability.LEVELS], ())
            with (output / "results.csv").open(encoding="utf-8", newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 17)
            self.assertEqual([r["status"] for r in rows if r["kind"] == "measured"], ["OK", "OK"])
            self.assertEqual(json.loads((output / "summary.json").read_text(encoding="utf-8"))["qubits"], 3)
            for path in (output / "manifest.json", figures / "figure_manifest.json",
                         figures / "tractability.png", figures / "tractability.svg"):
                self.assertTrue(path.is_file(), path)
            with self.assertRaises(FileExistsError):
                tractability.run(output, figures, [case(level) for level in tractability.LEVELS], ())


if __name__ == "__main__":
    unittest.main()
