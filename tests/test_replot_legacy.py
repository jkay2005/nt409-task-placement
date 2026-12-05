"""Frozen-input checks for N31a figures."""

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from experiments.replot_legacy import ROOT, classical, heldout, main, qaoa_metrics


class ReplotLegacyTest(unittest.TestCase):
    def test_figures_and_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            main(["--output", tmp])
            manifest = json.loads((Path(tmp) / "figure_manifest.json").read_text(encoding="utf-8"))
            figures = {k: v for k, v in manifest.items() if isinstance(v, dict) and "files" in v}
            self.assertEqual(len(figures), 8)
            self.assertNotIn("domainwall", manifest)
            self.assertFalse(any("phase5_domainwall_validation" in entry["path"]
                                 for entry in manifest["inputs"]))
            for entry in manifest["inputs"]:
                self.assertEqual(hashlib.sha256((ROOT / entry["path"]).read_bytes()).hexdigest(),
                                 entry["sha256"])
            for name, info in figures.items():
                self.assertTrue(info["inputs"], name)
                self.assertEqual(info["git_commit"], manifest["git_commit"])
                for entry in info["inputs"]:
                    self.assertEqual(hashlib.sha256((ROOT / entry["path"]).read_bytes()).hexdigest(),
                                     entry["sha256"])
                for file in info["files"]:
                    self.assertTrue((Path(tmp) / file).is_file(), file)
            source = ROOT / "data/reference_results/phase6_rl5x3/evaluation/heldout_comparison.csv"
            with source.open(encoding="utf-8", newline="") as stream:
                rows = {r["method"]: r for r in csv.DictReader(stream)}
            self.assertEqual(int(rows["MILP"]["optimal_count"]), 80)
            self.assertEqual(int(rows["BFD"]["optimal_count"]), 40)
            self.assertEqual(int(rows["MILP"]["valid_count"]), 80)
            fig = heldout(list(rows.values()))
            bars = fig.axes[0].patches
            self.assertEqual(bars[6].get_height(), 100)
            self.assertEqual(bars[2].get_height(), 50)
            import matplotlib.pyplot as plt
            plt.close(fig)

    def test_small_and_zero_values_are_labeled(self):
        pointer = ROOT / "data/reference_results/phase5_classical_validation/N29_ACTIVE.json"
        folder = ROOT / json.loads(pointer.read_text(encoding="utf-8"))["relative_folder"]
        with (folder / "classical_comparison.csv").open(encoding="utf-8-sig", newline="") as stream:
            fig = classical(list(csv.DictReader(stream)))
        ax = fig.axes[0]
        self.assertEqual(len(ax.patches), 12)
        self.assertEqual(len(ax.collections), 8)
        self.assertEqual([t.get_text() for t in ax.texts].count("0"), 6)
        self.assertEqual([t.get_text() for t in ax.texts].count("không xếp được"), 2)
        self.assertEqual([t.get_text() for t in ax.texts].count("+1 host"), 4)
        import matplotlib.pyplot as plt
        plt.close(fig)

        with (folder / "quantum_comparison.csv").open(encoding="utf-8-sig", newline="") as stream:
            fig = qaoa_metrics(list(csv.DictReader(stream)))
        for ax in fig.axes:
            self.assertEqual(len(ax.texts), 12)
            self.assertIn("0.037%", [t.get_text() for t in ax.texts])
        plt.close(fig)


if __name__ == "__main__":
    unittest.main()
