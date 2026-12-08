"""Frozen N36 dataset, using the N31 generator and acceptance rule."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import time

from experiments.hard import instances as n31
from src.classical_baselines import solve_milp


ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "data/benchmarks/nt409_hard_v2"
SIZES = {"S21": (9, 3), "S23": (10, 3), "S25": (7, 4), "L3": (8, 4)}
SOURCE_SIZES = {"M3": (6, 3), "M4": (5, 4)}
RHOS = (0.9, 0.95)
SOURCE_RHOS = (0.6, 0.75)
CORRELATIONS = ("anti", "pos")
SEED_RANGES = {"test": (5_000_000, 6_000_000), "source": (6_000_000, 7_000_000)}


def generate_instance(size, rho, correlation, seed):
    """N31's generator with only its size map parameterized."""
    n, m = {**SIZES, **SOURCE_SIZES}[size]
    rng = random.Random(seed)
    hosts = [{"id": f"h{i}", "cpu": rng.randint(8, 12), "ram": rng.randint(8, 12)} for i in range(m)]
    if len({(h["cpu"], h["ram"]) for h in hosts}) == 1:
        hosts[-1]["cpu"] = 8 if hosts[-1]["cpu"] != 8 else 12
    order = list(range(n))
    rng.shuffle(order)
    magnitudes = [rng.randint(1, 8) for _ in range(n)]
    cpu_weights = [magnitudes[i] for i in order]
    ram_weights = cpu_weights if correlation == "pos" else [9 - weight for weight in cpu_weights]
    cpu = n31._apportion(round(rho * sum(h["cpu"] for h in hosts)), cpu_weights)
    ram = n31._apportion(round(rho * sum(h["ram"] for h in hosts)), ram_weights)
    tasks = [{"id": f"t{i}", "cpu": cpu[i], "ram": ram[i]} for i in range(n)]
    return {"schema_version": 1, "instance_id": f"{size}_{rho}_{correlation}_{seed}",
            "objective": "min_active_hosts", "tasks": tasks, "hosts": hosts}


def _pool(split, size, rho, correlation, count):
    sizes = SIZES if split == "test" else SOURCE_SIZES
    rhos = RHOS if split == "test" else SOURCE_RHOS
    cell = list(sizes).index(size) * 4 + rhos.index(rho) * 2 + CORRELATIONS.index(correlation)
    first = SEED_RANGES[split][0] + cell * 10_000
    cases, labels, rejected = [], {}, Counter()
    for seed in range(first, first + 10_000):
        try:
            case = generate_instance(size, rho, correlation, seed)
        except ValueError as error:
            if "max() iterable argument is empty" not in str(error):
                raise
            rejected["unapportionable"] += 1
            continue
        diversity = n31._diversity(case)
        if (diversity["pearson_r"] if correlation == "pos" else -diversity["pearson_r"]) < 0.6 or diversity["duplicate_pair_rate"] >= 0.4:
            rejected["diversity"] += 1
            continue
        milp = solve_milp(case, time_limit_seconds=30)
        if milp["status"] != "optimal":
            rejected[milp["status"]] += 1
            continue
        case.update(size=size, level=size, rho_target=rho,
                    rho_achieved=max(sum(t[r] for t in case["tasks"]) / sum(h[r] for h in case["hosts"]) for r in ("cpu", "ram")),
                    correlation=correlation, seed=seed, qubits=len(case["tasks"]) * (len(case["hosts"]) - 1) + len(case["hosts"]), **diversity)
        labels[case["instance_id"]] = n31._label(n31.load_solver_input(case), milp)
        cases.append(case)
        if len(cases) == count:
            break
    if len(cases) != count:
        raise RuntimeError(f"Insufficient accepted cases: {split}/{size}/{rho}/{correlation}")
    return cases, labels, {"accepted": count, "draws": count + sum(rejected.values()), "rejection_reasons": dict(rejected)}


def _write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build(output=DEFAULT):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    datasets, labels, counts = {}, {}, {}
    for split, sizes, per_cell in (("test", SIZES, 6), ("source", SOURCE_SIZES, 2)):
        datasets[split], labels[split], counts[split] = [], {}, {}
        for size in sizes:
            for rho in (RHOS if split == "test" else SOURCE_RHOS):
                for correlation in CORRELATIONS:
                    cell = f"{size}_{rho}_{correlation}"
                    cases, cell_labels, stats = _pool(split, size, rho, correlation, per_cell)
                    datasets[split].extend(cases)
                    labels[split].update(cell_labels)
                    counts[split][cell] = stats
    assert len(datasets["test"]) == 96 and len(datasets["source"]) == 16
    assert all(SEED_RANGES[split][0] <= c["seed"] < SEED_RANGES[split][1] for split in datasets for c in datasets[split])
    protocol = {"status": "FROZEN", "generator": n31.GENERATOR_VERSION, "sizes": SIZES, "source_sizes": SOURCE_SIZES,
                "rho_targets": RHOS, "source_rho_targets": SOURCE_RHOS,
                "correlations": CORRELATIONS, "seed_ranges": SEED_RANGES,
                "cell_seed_stride": 10_000, "acceptance": "N31 diversity and MILP optimal", "test_per_cell": 6,
                "source_per_cell": 2, "penalties": {"A": 4, "lam1": 4, "lam2": 8},
                "hypotheses": {"H1": "anti: valid_dw p2 > max(FF,BFD), paired one-sided sign test",
                               "H2": "anti: valid_dw p2 > p0 sampler", "H3": "pos: valid_dw p2 <= max(FF,BFD)"},
                "source_rule": "Select lowest mean expected energy on source cases only; no oracle"}
    _write(output / "dataset.json", datasets["test"])
    _write(output / "source.json", datasets["source"])
    _write(output / "labels.json", labels)
    _write(output / "protocol.json", protocol)
    elapsed = time.perf_counter() - start
    manifest = {"counts": counts, "runtime_seconds": elapsed,
                "files_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in output.glob("*.json")}}
    _write(output / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    args = parser.parse_args()
    result = build(args.output)
    print(f"N36 dataset: 96 test, 16 source; {result['runtime_seconds']:.2f} seconds")


if __name__ == "__main__":
    main()
