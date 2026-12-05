"""N32 validation-only tuning and one frozen test evaluation."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import itertools
import json
from pathlib import Path
import time

import numpy as np

from .encoding import build_dw_up, qubit_counts


ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "data/benchmarks/nt409_hard_v1"
OUTPUT = ROOT / "data/reference_results/phase7_hard/n32_encoding"
GRID = {"A_factor": [1, 2], "lam1": [0.5, 1, 2, 4], "lam2": [0.5, 1, 2, 4, 8]}
LEVELS = ("L0", "L1", "L2")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def states(case, chunk=1 << 17):
    """Yield all bits with exact placement masks and unbalanced energy terms."""
    n, m = len(case["tasks"]), len(case["hosts"])
    size = n * (m - 1) + m
    demand = np.array([[t[r] for r in ("cpu", "ram")] for t in case["tasks"]])
    capacity = np.array([[h[r] for r in ("cpu", "ram")] for h in case["hosts"]])
    for start in range(0, 1 << size, chunk):
        ids = np.arange(start, min(start + chunk, 1 << size), dtype=np.uint32)
        bits = ((ids[:, None] >> np.arange(size)) & 1).astype(np.int8)
        wall = bits[:, :n * (m - 1)].reshape(-1, n, m - 1)
        y = bits[:, n * (m - 1):]
        invalid = np.maximum(wall[:, :, 1:] - wall[:, :, :-1], 0).sum(axis=(1, 2))
        place = wall.sum(axis=2)
        valid = invalid == 0
        x = np.concatenate((1 - wall[:, :, :1], wall[:, :, :-1] - wall[:, :, 1:], wall[:, :, -1:]), axis=2)
        usage = np.einsum("bnh,nr->bhr", x, demand, optimize=True)
        g = (capacity[None, :, :] * y[:, :, None] - usage) / capacity[None, :, :]
        ground_feasible = valid & (usage <= capacity[None, :, :]).all(axis=(1, 2))
        inferred_hosts = (np.arange(m)[None, None, :] == place[:, :, None]).any(axis=1).sum(axis=1)
        yield ids, y.sum(axis=1), invalid, -g.sum(axis=(1, 2)), (g * g).sum(axis=(1, 2)), ground_feasible, inferred_hosts, place


def features(case):
    parts = list(states(case))
    return tuple(np.concatenate([p[i] for p in parts]) for i in range(7))


def candidate_score(data, optimum, A, lam1, lam2):
    _, base, invalid, neg_g, g2, feasible, hosts = data
    optimal = feasible & (hosts == optimum)
    energy = base + A * invalid + lam1 * neg_g + lam2 * g2
    best_opt = float(energy[optimal].min())
    best_other = float(energy[~optimal].min())
    return best_other > best_opt + 1e-8, best_other - best_opt


def coefficients(case, params):
    obj = build_dw_up(case, **params)["qubo"].objective
    return float(max(np.max(np.abs(obj.linear.to_array())),
                     np.max(np.abs(obj.quadratic.to_array())), abs(obj.constant)))


def tune():
    OUTPUT.mkdir(parents=True, exist_ok=False)
    protocol = {"status": "TUNING", "grid": GRID,
                "selection": "maximize all-ground-optimal cases; then mean (best non-optimal - best optimal) energy gap; then minimize maximum absolute QUBO coefficient",
                "validation_levels": list(LEVELS), "enumeration_max_qubits": 22,
                "sources_sha256": {str(p.relative_to(ROOT)): sha(p) for p in
                                   (ROOT / "experiments/hard/encoding.py", BENCH / "validation.json", BENCH / "dataset.json")},
                "package_versions": {p: version(p) for p in ("numpy", "qiskit", "qiskit-optimization")}}
    write(OUTPUT / "protocol.json", protocol)
    started = time.perf_counter()
    cases = [c for c in json.loads((BENCH / "validation.json").read_text(encoding="utf-8")) if c["level"] in LEVELS]
    labels = json.loads((BENCH / "labels.json").read_text(encoding="utf-8"))["validation"]
    candidates = [(factor, lam1, lam2) for factor, lam1, lam2 in itertools.product(*GRID.values())]
    scores = {key: [0, 0.] for key in candidates}
    for index, case in enumerate(cases, 1):
        data = features(case)
        optimum = labels[case["instance_id"]]["milp_hosts"]
        for key in candidates:
            good, gap = candidate_score(data, optimum, key[0] * (len(case["hosts"]) + 1), key[1], key[2])
            scores[key][0] += good
            scores[key][1] += gap
        if index % 20 == 0:
            print(f"validation {index}/{len(cases)}", flush=True)
    best = max((s[0], s[1]) for s in scores.values())
    tied = [key for key, value in scores.items() if tuple(value) == best]
    def max_coeff(key):
        params = {"A": key[0] * 4, "lam1": key[1], "lam2": key[2]}
        return max(coefficients(case, params) for case in cases)
    chosen = min(tied, key=lambda key: (max_coeff(key), key))
    protocol.update(status="FROZEN", choice={"A": chosen[0] * 4, "lam1": chosen[1], "lam2": chosen[2]},
                    validation_cases=len(cases), validation_ground_optimal=best[0],
                    validation_mean_gap=best[1] / len(cases), max_abs_coefficient=max_coeff(chosen),
                    tune_seconds=round(time.perf_counter() - started, 3))
    write(OUTPUT / "protocol.json", protocol)
    print(f"frozen {protocol['choice']} optimal {best[0]}/{len(cases)}")


def assess(case, label, params):
    nbits = qubit_counts(case)["Q-DW-UP"]
    optimum = label["milp_hosts"]
    minimum = float("inf")
    degeneracy = feasible_count = optimal_count = 0
    best_opt = best_other = float("inf")
    winning = None
    for ids, base, invalid, neg_g, g2, feasible, hosts, place in states(case):
        optimal = feasible & (hosts == optimum)
        energy = base + params["A"] * invalid + params["lam1"] * neg_g + params["lam2"] * g2
        local_min = float(energy.min())
        best_opt = min(best_opt, float(energy[optimal].min()))
        best_other = min(best_other, float(energy[~optimal].min()))
        feasible_count += int(feasible.sum())
        optimal_count += int(optimal.sum())
        if local_min < minimum - 1e-8:
            minimum = local_min
            degeneracy = int(np.isclose(energy, minimum, atol=1e-8, rtol=0).sum())
            k = int(np.flatnonzero(np.isclose(energy, minimum, atol=1e-8, rtol=0))[0])
            winning = (int(ids[k]), place[k].tolist(), bool(feasible[k]), int(hosts[k]))
        elif abs(local_min - minimum) <= 1e-8:
            degeneracy += int(np.isclose(energy, minimum, atol=1e-8, rtol=0).sum())
    ground_optimal = best_other > best_opt + 1e-8
    return {"status": "EXACT", "qubits": nbits, "ground_energy": minimum,
            "ground_bits_integer": winning[0], "decoded_placement": json.dumps(winning[1]),
            "feasible": winning[2], "hosts": winning[3] if winning[2] else "",
            "milp_hosts": optimum, "ground_optimal": ground_optimal,
            "false_minimum": not ground_optimal, "ground_degeneracy": degeneracy,
            "energy_gap": best_other - best_opt, "feasible_bitstrings": feasible_count,
            "feasible_fraction": feasible_count / (1 << nbits),
            "optimal_bitstrings": optimal_count, "p_uniform_opt": optimal_count / (1 << nbits),
            "p_opt_given_feasible": optimal_count / feasible_count if feasible_count else 0.}


def evaluate():
    protocol = json.loads((OUTPUT / "protocol.json").read_text(encoding="utf-8"))
    if protocol["status"] != "FROZEN":
        raise RuntimeError("Parameters not frozen")
    for name, digest in protocol["sources_sha256"].items():
        if sha(ROOT / name) != digest:
            raise RuntimeError(f"Frozen source changed: {name}")
    folder = OUTPUT / ("run_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    folder.mkdir(exist_ok=False)
    started = time.perf_counter()
    cases = json.loads((BENCH / "dataset.json").read_text(encoding="utf-8"))
    labels = json.loads((BENCH / "labels.json").read_text(encoding="utf-8"))["test"]
    rows = []
    for index, case in enumerate(cases, 1):
        label = labels[case["instance_id"]]
        for encoding, count in qubit_counts(case).items():
            common = {"instance_id": case["instance_id"], "level": case["level"], "trap": label["trap"], "encoding": encoding}
            if encoding != "Q-DW-UP" or count > 27:
                rows.append({**common, "qubits": count, "status": "BLOCKED", "milp_hosts": label["milp_hosts"]})
            else:
                rows.append({**common, **assess(case, label, protocol["choice"])})
        if index % 6 == 0:
            print(f"test {index}/{len(cases)}", flush=True)
    csv_path = folder / "results.csv"
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with csv_path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fields)
        writer.writeheader()
        writer.writerows(rows)
    summary = {"runtime_seconds": round(time.perf_counter() - started, 3), "frozen_choice": protocol["choice"], "levels": {}}
    for level in (f"L{i}" for i in range(5)):
        group = [row for row in rows if row["level"] == level and row["encoding"] == "Q-DW-UP"]
        summary["levels"][level] = {"cases": len(group), "status": group[0]["status"],
            "ground_optimal": sum(row.get("ground_optimal", False) for row in group),
            "false_minimum": sum(row.get("false_minimum", False) for row in group),
            "trap": {str(trap): {"cases": sum(row["trap"] == trap for row in group),
                "ground_optimal": sum(row["trap"] == trap and row.get("ground_optimal", False) for row in group)} for trap in (True, False)}}
    write(folder / "summary.json", summary)
    write(folder / "manifest.json", {"files_sha256": {str(p.relative_to(ROOT)): sha(p) for p in (csv_path, folder / "summary.json")},
        "sources_sha256": {**protocol["sources_sha256"], str((OUTPUT / "protocol.json").relative_to(ROOT)): sha(OUTPUT / "protocol.json")}})
    print(folder.relative_to(ROOT))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("tune", "evaluate"))
    action = parser.parse_args().action
    tune() if action == "tune" else evaluate()
