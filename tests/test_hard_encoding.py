import itertools
import json
from pathlib import Path
import statistics
import unittest

import numpy as np

from experiments.hard.encoding import build_dw, build_dw_up, build_std, decode, qubit_counts, wall_code, wall_placement
from src.placement import evaluate_placement
from src.qubo import complete_with_best_slack
from src.three_host_encoding import build_three_host_qubo


ROOT = Path(__file__).resolve().parents[1]


def tiny(m):
    return {"schema_version": 1, "instance_id": f"tiny_{m}", "objective": "min_active_hosts",
            "tasks": [{"id": f"t{i}", "cpu": v, "ram": v} for i, v in enumerate((2, 1, 1))],
            "hosts": [{"id": f"h{h}", "cpu": 3, "ram": 3} for h in range(m)]}


def best_slack(bundle, base):
    bits = np.zeros(bundle["qubo"].get_num_vars(), dtype=int)
    bits[:len(base)] = base
    valid, placement = wall_placement(base, bundle["n"], bundle["m"])
    assert valid
    for group in bundle["slack_groups"]:
        h, r = group["host"], group["resource"]
        used = sum(bundle["instance"]["tasks"][i][r] for i, where in enumerate(placement) if where == h)
        target = max(0, group["capacity"] * base[bundle["base_count"] - bundle["m"] + h] - used)
        for values in itertools.product((0, 1), repeat=len(group["weights"])):
            if sum(v * w for v, w in zip(values, group["weights"])) == target:
                bits[group["indices"]] = values
                break
    return bits


class HardEncoding(unittest.TestCase):
    def test_wall_codes(self):
        for m in (2, 3, 4):
            valid_codes = []
            for code in itertools.product((0, 1), repeat=m - 1):
                valid, placement = wall_placement(code, 1, m)
                if valid:
                    valid_codes.append(tuple(code))
                    self.assertEqual(wall_code(placement[0], m), list(code))
            self.assertEqual(len(valid_codes), m)
            for code in itertools.product((0, 1), repeat=m - 1):
                if code not in valid_codes:
                    penalty = sum(code[k + 1] * (1 - code[k]) for k in range(m - 2))
                    self.assertGreaterEqual(penalty * (m + 1), m + 1)

    def test_exact_slack(self):
        for m in (2, 3):
            case = tiny(m)
            std, dw = build_std(case), build_dw(case)
            best = m + 1
            for placement in itertools.product(range(m), repeat=3):
                truth = evaluate_placement(case, placement)
                y = [int(h in placement) for h in range(m)]
                base_std = [int(where == h) for where in placement for h in range(m)] + y
                std_bits = complete_with_best_slack(std, base_std)
                base_dw = [bit for h in placement for bit in wall_code(h, m)] + y
                dw_bits = best_slack(dw, base_dw)
                for bundle, bits in ((std, std_bits), (dw, dw_bits)):
                    energy = bundle["qubo"].objective.evaluate(bits)
                    if truth["feasible"]:
                        self.assertAlmostEqual(energy, truth["objective"])
                    else:
                        self.assertGreater(energy, m)
                    best = min(best, energy)
            self.assertEqual(best, 2)

    def test_up_decoder(self):
        case = tiny(2)
        bundle = build_dw_up(case, A=3, lam1=1, lam2=2)
        self.assertEqual(bundle["qubo"].get_num_vars(), 3 * (2 - 1) + 2)
        for values in itertools.product((0, 1), repeat=5):
            result = decode(bundle, values)
            self.assertEqual(result["feasible"], evaluate_placement(case, result["placement"])["feasible"])

    def test_three_host_regression(self):
        data = json.loads((ROOT / "data/benchmarks/nt409_validation5x3_v1/dataset.json").read_text(encoding="utf-8"))
        case = data["development_instance"]
        old, new = build_three_host_qubo(case), build_dw(case)
        for placement in itertools.product(range(3), repeat=5):
            for y in itertools.product((0, 1), repeat=3):
                base = [bit for h in placement for bit in wall_code(h, 3)] + list(y)
                bits_new = best_slack(new, base)
                bits_old = best_slack(old, base)
                self.assertAlmostEqual(new["qubo"].objective.evaluate(bits_new),
                                       old["qubo"].objective.evaluate(bits_old))

    def test_qubit_counts(self):
        folder = ROOT / "data/benchmarks/nt409_hard_v1"
        cases = json.loads((folder / "dataset.json").read_text(encoding="utf-8"))
        stats = json.loads((folder / "stats.json").read_text(encoding="utf-8"))
        for level, encodings in stats["qubits"].items():
            for encoding, values in encodings.items():
                counts = [qubit_counts(c)[encoding] for c in cases if c["level"] == level]
                self.assertEqual((min(counts), statistics.median(counts), max(counts)),
                                 (values["min"], values["median"], values["max"]))
