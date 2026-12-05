"""N31 frozen data checks."""

import json
from pathlib import Path
import tempfile
import unittest

from experiments.hard.instances import SEED_RANGES, build, digest, generate_instance, load_solver_input, _diversity
from experiments.hard.figures import heuristic_outcomes
from src.classical_baselines import solve_heuristic, solve_milp
from src.placement import _arrays, evaluate_placement


ROOT = Path(__file__).resolve().parents[1] / "data/benchmarks/nt409_hard_v1"


class HardInstancesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test = json.loads((ROOT / "dataset.json").read_text(encoding="utf-8"))
        cls.validation = json.loads((ROOT / "validation.json").read_text(encoding="utf-8"))
        cls.labels = json.loads((ROOT / "labels.json").read_text(encoding="utf-8"))

    def test_determinism(self):
        self.assertEqual(digest(generate_instance("L2", 0.75, "anti", 12345)), digest(generate_instance("L2", 0.75, "anti", 12345)))

    def test_feasible_and_schema(self):
        for split, cases in (("test", self.test), ("validation", self.validation)):
            for case in cases:
                source = load_solver_input(case)
                _arrays(source)
                label = self.labels[split][case["instance_id"]]
                checked = evaluate_placement(source, label["milp_placement"])
                self.assertTrue(checked["feasible"], case["instance_id"])
                self.assertEqual(checked["objective"], label["milp_hosts"])

    def test_seed_ranges(self):
        ranges = list(SEED_RANGES.values())
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])))
        self.assertEqual(len({c["seed"] for c in self.test + self.validation}), 320)
        for split, cases in (("test", self.test), ("validation", self.validation)):
            self.assertTrue(all(SEED_RANGES[split][0] <= c["seed"] < SEED_RANGES[split][1] for c in cases))

    def test_correlation(self):
        for split, cases in (("test", self.test), ("validation", self.validation)):
            for case in cases:
                measured = _diversity(case)
                self.assertEqual(measured, {key: case[key] for key in measured})
                self.assertGreaterEqual(measured["pearson_r"] if case["correlation"] == "pos" else -measured["pearson_r"], 0.6, case["instance_id"])
                self.assertLess(measured["duplicate_pair_rate"], 0.4, case["instance_id"])
                self.assertTrue(all(1 <= task[resource] <= 8 for task in case["tasks"] for resource in ("cpu", "ram")))

    def test_figure_outcomes_include_failures(self):
        outcomes = heuristic_outcomes(self.test, self.labels["test"])
        for level, policies in outcomes.items():
            for name, counts in policies.items():
                self.assertEqual(sum(counts), 24)
                self.assertEqual(counts[3], sum(self.labels["test"][c["instance_id"]][f"{name}_hosts"] == "no_placement" for c in self.test if c["level"] == level))

    def test_labels_recomputed(self):
        for case in (self.test[0], self.test[23], self.test[119], self.validation[0]):
            source = load_solver_input(case)
            label = self.labels["test" if case in self.test else "validation"][case["instance_id"]]
            milp = solve_milp(source, time_limit_seconds=30)
            self.assertEqual((milp["status"], milp["objective"]), (label["milp_status"], label["milp_hosts"]))
            for name in ("FirstFit", "BFD"):
                result = solve_heuristic(source, name)
                self.assertEqual(result["objective"] if result["found_valid"] else "no_placement", label[f"{name}_hosts"])

    def test_solver_input_excludes_labels(self):
        self.assertEqual(set(load_solver_input(self.test[0])), {"schema_version", "instance_id", "objective", "tasks", "hosts"})

    def test_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileExistsError):
                build(directory)
