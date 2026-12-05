"""Build the frozen N31 benchmark; run with python -m experiments.hard.instances."""

import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import random
import statistics
import subprocess
import time

from src.classical_baselines import solve_heuristic, solve_milp
from src.qubo import slack_weights


LEVELS = {"L0": (5, 3), "L1": (6, 3), "L2": (8, 3), "L3": (8, 4), "L4": (10, 4)}
RHOS = (0.6, 0.75, 0.9)
CORRELATIONS = ("pos", "anti")
SEED_RANGES = {"test": (1_000_000, 2_000_000), "validation": (2_000_000, 3_000_000), "train": (3_000_000, 4_000_000)}
GENERATOR_VERSION = "n31_v2"


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def load_solver_input(case):
    """Return a fresh solver input; never expose labels or sampling metadata."""
    return {key: json.loads(json.dumps(case[key])) for key in ("schema_version", "instance_id", "objective", "tasks", "hosts")}


def _apportion(total, weights):
    values = [1] * len(weights)
    for _ in range(total - len(weights)):
        i = max((i for i in range(len(weights)) if values[i] < 8), key=lambda i: (weights[i] / values[i], -i))
        values[i] += 1
    return values


def _diversity(case):
    pairs = [(task["cpu"], task["ram"]) for task in case["tasks"]]
    cpu, ram = zip(*pairs)
    mean_cpu, mean_ram = statistics.mean(cpu), statistics.mean(ram)
    numerator = sum((a - mean_cpu) * (b - mean_ram) for a, b in pairs)
    denominator = (sum((a - mean_cpu) ** 2 for a in cpu) * sum((b - mean_ram) ** 2 for b in ram)) ** 0.5
    return {"pearson_r": numerator / denominator if denominator else 0.0,
            "duplicate_pair_rate": 1 - len(set(pairs)) / len(pairs)}


def generate_instance(level, rho, correlation, seed):
    n, m = LEVELS[level]
    rng = random.Random(seed)
    hosts = [{"id": f"h{i}", "cpu": rng.randint(8, 12), "ram": rng.randint(8, 12)} for i in range(m)]
    if len({(h["cpu"], h["ram"]) for h in hosts}) == 1:
        hosts[-1]["cpu"] = 8 if hosts[-1]["cpu"] != 8 else 12
    order = list(range(n))
    rng.shuffle(order)
    magnitudes = [rng.randint(1, 8) for _ in range(n)]
    cpu_weights = [magnitudes[i] for i in order]
    ram_weights = cpu_weights if correlation == "pos" else [9 - weight for weight in cpu_weights]
    cpu = _apportion(round(rho * sum(h["cpu"] for h in hosts)), cpu_weights)
    ram = _apportion(round(rho * sum(h["ram"] for h in hosts)), ram_weights)
    tasks = [{"id": f"t{i}", "cpu": cpu[i], "ram": ram[i]} for i in range(n)]
    return {"schema_version": 1, "instance_id": f"{level}_{rho}_{correlation}_{seed}", "objective": "min_active_hosts", "tasks": tasks, "hosts": hosts}


def _label(instance, milp):
    heuristics = {name: solve_heuristic(instance, name) for name in ("FirstFit", "BFD")}
    optimum = milp["objective"]
    values = {name: result["objective"] if result["found_valid"] else "no_placement" for name, result in heuristics.items()}
    return {"milp_hosts": optimum, "milp_status": milp["status"], "milp_placement": milp["placement"],
            "FirstFit_hosts": values["FirstFit"], "BFD_hosts": values["BFD"],
            "trap": any(value == "no_placement" or value > optimum for value in values.values())}


def _pool(split, level, rho, correlation, count):
    start, end = SEED_RANGES[split]
    cell = (list(LEVELS).index(level) * 6 + RHOS.index(rho) * 2 + CORRELATIONS.index(correlation))
    first = start + cell * 10_000
    cases, labels, rejected = [], {}, []
    for seed in range(first, first + 10_000):
        case = generate_instance(level, rho, correlation, seed)
        diversity = _diversity(case)
        if (diversity["pearson_r"] if correlation == "pos" else -diversity["pearson_r"]) < 0.6 or diversity["duplicate_pair_rate"] >= 0.4:
            rejected.append({"seed": seed, "reason": "diversity"})
            continue
        milp = solve_milp(case, time_limit_seconds=30)
        if milp["status"] != "optimal":
            rejected.append({"seed": seed, "reason": milp["status"]})
            continue
        case["level"] = level
        case["rho_target"] = rho
        case["rho_achieved"] = max(sum(t[r] for t in case["tasks"]) / sum(h[r] for h in case["hosts"]) for r in ("cpu", "ram"))
        case["correlation"] = correlation
        case.update(diversity)
        case["seed"] = seed
        labels[case["instance_id"]] = _label(load_solver_input(case), milp)
        cases.append(case)
        if len(cases) == count:
            break
    if len(cases) != count:
        raise RuntimeError(f"Insufficient feasible instances: {split}/{level}/{rho}/{correlation}")
    assert first + len(cases) + len(rejected) <= end
    return cases, labels, rejected


def _qubits(case):
    n, m = len(case["tasks"]), len(case["hosts"])
    slack = sum(len(slack_weights(h[r])) for h in case["hosts"] for r in ("cpu", "ram"))
    return {"Q-std": n * m + m + slack, "Q-DW": n * (m - 1) + m + slack, "Q-DW-UP": n * (m - 1) + m}


def _write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(output, figures="figures/n31"):
    ranges = sorted(SEED_RANGES.values())
    assert all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:]))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    datasets = {"test": [], "validation": []}
    labels = {"test": {}, "validation": {}}
    pools = {}
    for level in LEVELS:
        for rho in RHOS:
            for correlation in CORRELATIONS:
                cell = f"{level}_{rho}_{correlation}"
                pools[cell] = {}
                for split in datasets:
                    count = 4 if split == "test" else (7 if RHOS.index(rho) * 2 + CORRELATIONS.index(correlation) < 4 else 6)
                    cases, cell_labels, rejected = _pool(split, level, rho, correlation, count)
                    datasets[split].extend(cases)
                    labels[split].update(cell_labels)
                    pools[cell][split] = {"accepted": count, "draws": count + len(rejected), "rejected": rejected,
                                          "rejection_reasons": dict(Counter(row["reason"] for row in rejected))}
    assert len(datasets["test"]) == 120 and len(datasets["validation"]) == 200
    assert set(c["seed"] for c in datasets["test"]).isdisjoint(c["seed"] for c in datasets["validation"])
    assert all(SEED_RANGES[split][0] <= c["seed"] < SEED_RANGES[split][1] for split, cases in datasets.items() for c in cases)
    candidates, missing = [], []
    for level in list(LEVELS)[:3]:
        for rho in (0.75, 0.9):
            subset = sorted((c for c in datasets["test"] if c["level"] == level and c["rho_target"] == rho), key=lambda c: c["instance_id"])
            for trap in (True, False):
                found = next((c for c in subset if labels["test"][c["instance_id"]]["trap"] == trap), None)
                (candidates if found else missing).append(found["instance_id"] if found else {"level": level, "rho": rho, "trap": trap})
    qubits = {level: {encoding: {"min": min(v), "median": statistics.median(v), "max": max(v)}
                       for encoding in ("Q-std", "Q-DW", "Q-DW-UP")
                       for v in [[_qubits(c)[encoding] for c in datasets["test"] if c["level"] == level]]}
              for level in LEVELS}
    traps = {cell: {split: {"count": sum(labels[split][c["instance_id"]]["trap"] for c in datasets[split] if f'{c["level"]}_{c["rho_target"]}_{c["correlation"]}' == cell),
                            "total": pools[cell][split]["accepted"]} for split in datasets} for cell in pools}
    protocol = {"generator_version": GENERATOR_VERSION, "levels": LEVELS, "rho_targets": RHOS, "correlations": CORRELATIONS,
                "host_capacity_range": [8, 12], "task_weight_range": [1, 8], "demand_rounding": "Python round, then bounded weighted apportionment (1..8)",
                "seeds": SEED_RANGES, "cell_seed_stride": 10_000,
                "train": {"materialized": False, "regeneration": "generate_instance(level, rho, correlation, seed); accept only MILP optimal"},
                "qaoa_candidate_rule": "L0-L2; each rho 0.75/0.9; first trap and first non-trap by case id", "qaoa_candidates": candidates,
                "qaoa_missing_cells": missing, "labels_file": "labels.json"}
    diversity = {cell: {split: {key: statistics.mean(c[key] for c in datasets[split] if f'{c["level"]}_{c["rho_target"]}_{c["correlation"]}' == cell)
                                for key in ("pearson_r", "duplicate_pair_rate")} for split in datasets} for cell in pools}
    stats = {"pools": pools, "trap_rates": traps, "qubits": qubits, "diversity": diversity,
             "runtime_seconds": round(time.perf_counter() - started, 3)}
    _write(output / "protocol.json", protocol)
    _write(output / "dataset.json", datasets["test"])
    _write(output / "validation.json", datasets["validation"])
    _write(output / "labels.json", labels)
    _write(output / "stats.json", stats)
    from .figures import build_figures
    figure_dir = Path(figures)
    figure_dir.mkdir(parents=True, exist_ok=False)
    figures = build_figures(datasets["test"], labels["test"], stats, figure_dir)
    source = Path(__file__).parent
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    manifest = {"git_commit": commit, "package_versions": {name: version(name) for name in ("numpy", "ortools", "matplotlib", "qiskit-optimization")},
                "files_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(list(output.glob("*")) + figures)},
                "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(source.glob("*.py"))}}
    _write(output / "manifest.json", manifest)
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/benchmarks/nt409_hard_v1")
    parser.add_argument("--figures", default="figures/n31")
    args = parser.parse_args()
    stats = build(args.output, args.figures)
    print(f"N31: 120 test, 200 validation; {stats['runtime_seconds']} seconds")


if __name__ == "__main__":
    main()
