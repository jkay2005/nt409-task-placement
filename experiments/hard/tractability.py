"""N34 statevector tractability sweep; run only on a quiet machine."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from statistics import median
from threading import Event, Thread
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np
import psutil

from experiments.hard.encoding import build_dw_up, qubit_counts
from experiments.hard.instances import LEVELS, load_solver_input
from experiments.hard.qaoa_circuits import Evaluator
from experiments.hard_figures import ENCODING_COLORS, apply_style, footer, save


ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "data/benchmarks/nt409_hard_v1/dataset.json"
OUTPUT = ROOT / "data/reference_results/phase7_hard/n34_tractability"
FIGURES = ROOT / "figures/n34"
CAP = 4 * 2**30
FIELDS = ("level", "encoding", "n_qubits", "kind", "p", "sec_per_eval",
          "peak_rss_mb", "theory_bytes", "status")


def theory_bytes(n):
    if n < 0:
        raise ValueError("Negative qubit count")
    return 16 * 2**n


def guard(n, available=None, cap=CAP):
    """Check before creating a circuit or allocating a statevector."""
    if n > 27:
        return "BLOCKED_QUBITS"
    available = psutil.virtual_memory().available if available is None else available
    if theory_bytes(n) * 2 > available or theory_bytes(n) * 2 > cap:
        return "BLOCKED_MEMORY"
    return "OK"


def selected_cases(dataset):
    return {level: min((case for case in dataset if case["level"] == level),
                       key=lambda case: case["instance_id"]) for level in LEVELS}


def synthetic_case(n):
    hosts = 4 if (n - 4) % 3 == 0 else 2
    tasks = (n - hosts) // (hosts - 1)
    if tasks * (hosts - 1) + hosts != n or tasks < 1:
        raise ValueError("No valid domain-wall layout for synthetic size")
    return {"schema_version": 1, "instance_id": f"synthetic_{n}",
            "objective": "min_active_hosts",
            "tasks": [{"id": f"t{i}", "cpu": 1, "ram": 1} for i in range(tasks)],
            "hosts": [{"id": f"h{i}", "cpu": tasks, "ram": tasks} for i in range(hosts)]}


def measure(case, p, synthetic=False):
    bundle = build_dw_up(load_solver_input(case), A=4, lam1=4, lam2=8)
    if synthetic:
        energy = None  # Z on qubit zero; no full QUBO diagonal allocation.
    else:
        from experiments.hard.encoding_study import states
        energy = np.concatenate([(base + 4 * invalid + 4 * neg_g + 8 * g2).astype(np.float64)
                                 for _, base, invalid, neg_g, g2, *_ in states(case)])
    evaluator = Evaluator(bundle, p, "valid_dw", threads=4)
    rng = np.random.default_rng(34 + evaluator.nbits + p)
    elapsed = []
    process = psutil.Process()
    peak = [process.memory_info().rss]
    stop = Event()

    def sample_rss():
        while not stop.wait(0.01):
            peak[0] = max(peak[0], process.memory_info().rss)

    monitor = Thread(target=sample_rss, daemon=True)
    monitor.start()
    try:
        for _ in range(5):
            point = rng.uniform(-1, 1, 2 * p) if synthetic else np.full(2 * p, 0.1)
            tick = perf_counter()
            probabilities = evaluator.probabilities(point)
            value = float(probabilities @ energy) if energy is not None else float(probabilities[::2].sum() - probabilities[1::2].sum())
            if not np.isfinite(value):
                raise ValueError("Nonfinite energy")
            elapsed.append(perf_counter() - tick)
            peak[0] = max(peak[0], process.memory_info().rss)
            if peak[0] > CAP:
                raise MemoryError("Process RSS above 4 GiB")
    finally:
        stop.set()
        monitor.join()
    return median(elapsed), peak[0] / 2**20


def draw(rows, folder, source):
    apply_style()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    counts = [r for r in rows if r["kind"] == "count_only"]
    hi = max([int(r["n_qubits"]) for r in rows] + [27])
    xs = list(range(min(int(r["n_qubits"]) for r in rows), hi + 1))
    axes[0].plot(xs, [theory_bytes(n) / 2**20 for n in xs], color="black", label="Statevector lý thuyết")
    for encoding, color in ENCODING_COLORS.items():
        subset = [r for r in counts if r["encoding"] == encoding]
        axes[0].scatter([r["n_qubits"] for r in subset],
                        [r["theory_bytes"] / 2**20 for r in subset],
                        color=color, marker="x", label=encoding)
    for p, marker in ((1, "o"), (2, "s")):
        for kind, face in (("measured", ENCODING_COLORS["Q-DW-UP"]), ("synthetic", "none")):
            subset = [r for r in rows if r["kind"] == kind and r["p"] == p and r["status"] == "OK"]
            axes[0].scatter([r["n_qubits"] for r in subset], [r["peak_rss_mb"] for r in subset],
                            edgecolor=ENCODING_COLORS["Q-DW-UP"], facecolor=face,
                            marker=marker, label=f"RSS {kind} p={p}")
            axes[1].scatter([r["n_qubits"] for r in subset], [r["sec_per_eval"] for r in subset],
                            edgecolor=ENCODING_COLORS["Q-DW-UP"], facecolor=face,
                            marker=marker, label=f"{kind} p={p}")
    axes[0].axhline(CAP / 2**20, color="red", linestyle="--", label="Trần 4 GiB")
    for ax in axes:
        ax.axvline(27, color="gray", linestyle=":", label="Trần 27 qubit")
        ax.set_xlabel("Số qubit")
        ax.legend(fontsize=7)
    axes[0].set(yscale="log", ylabel="Bộ nhớ (MiB)", title="RAM statevector và RSS")
    axes[1].set(yscale="log", ylabel="Giây / lần tính năng lượng", title="Thời gian đánh giá")
    footer(fig, f"Nguồn: N31 test, N32 Q-DW-UP, N34 {source}; synthetic: Z₀")
    fig.tight_layout()
    save(fig, folder / "tractability")
    paths = [folder / f"tractability.{ext}" for ext in ("png", "svg")]
    write_json(folder / "figure_manifest.json", {p.name: sha(p) for p in paths})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def run(output=None, figures=None, dataset=None, synthetic_sizes=(20, 22, 24, 26)):
    output = Path(output) if output is not None else OUTPUT / ("run_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    figures = Path(figures) if figures is not None else FIGURES
    if output.exists() or figures.exists():
        raise FileExistsError(output if output.exists() else figures)
    cases = selected_cases(json.loads(BENCH.read_text(encoding="utf-8")) if dataset is None else dataset)
    output.mkdir(parents=True)
    figures.mkdir(parents=True)
    rows = []
    for level, case in cases.items():
        for encoding, n in qubit_counts(case).items():
            rows.append(dict(level=level, encoding=encoding, n_qubits=n, kind="count_only", p="",
                             sec_per_eval="", peak_rss_mb="", theory_bytes=theory_bytes(n),
                             status="COUNT_ONLY"))
    targets = {}
    for level, case in cases.items():
        n = qubit_counts(case)["Q-DW-UP"]
        targets.setdefault(n, [(level, case, "measured")])
    for n in synthetic_sizes:
        targets.setdefault(n, []).append(("", synthetic_case(n), "synthetic"))
    blocked = None
    for n in sorted(targets):
        blocked = guard(n)
        for level, case, kind in targets[n]:
            for p in (1, 2):
                status = blocked
                seconds = rss = ""
                if status == "OK":
                    try:
                        seconds, rss = measure(case, p, synthetic=kind == "synthetic")
                    except MemoryError:
                        status = "BLOCKED_MEMORY"
                    except Exception:
                        status = "FAILED"
                        raise
                rows.append(dict(level=level, encoding="Q-DW-UP", n_qubits=n, kind=kind, p=p,
                                 sec_per_eval=seconds, peak_rss_mb=rss,
                                 theory_bytes=theory_bytes(n), status=status))
                if status != "OK":
                    blocked = status
            if blocked != "OK":
                break
        if blocked != "OK":
            break
    with (output / "results.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    completed = {r["n_qubits"] for r in rows if r["kind"] == "measured" and r["p"] == 2 and r["status"] == "OK"}
    eligible = [(level, case) for level, case in cases.items()
                if qubit_counts(case)["Q-DW-UP"] in completed]
    limit = max(eligible, key=lambda item: (len(item[1]["tasks"]), len(item[1]["hosts"]))) if eligible else None
    answer = (f"laptop limit: largest {len(limit[1]['tasks'])} x {len(limit[1]['hosts'])} "
              "runnable with encoding Q-DW-UP under 4 GiB / 27 qubits" if limit else
              "laptop limit: no N31 level runnable with Q-DW-UP under 4 GiB / 27 qubits")
    write_json(output / "summary.json", {"answer": answer, "level": limit[0] if limit else None,
                                         "qubits": qubit_counts(limit[1])["Q-DW-UP"] if limit else None,
                                         "measurement_stop": blocked, "source": str(BENCH)})
    draw(rows, figures, output.name)
    paths = [output / "results.csv", output / "summary.json", figures / "tractability.png",
             figures / "tractability.svg", figures / "figure_manifest.json"]
    paths += [BENCH, Path(__file__)]
    write_json(output / "manifest.json", {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p): sha(p) for p in paths})
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("run",))
    args = parser.parse_args()
    if args.command == "run":
        print(run())
