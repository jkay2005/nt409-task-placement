"""Exact classical sampling decisions from frozen N33 classifications."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from experiments.hard_figures import apply_style, policy_color, save


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/reference_results/phase7_hard"
N33 = BASE / "n33_qaoa"
OUT = BASE / "n33c_sampling_baseline"
FIGURES = ROOT / "figures/n33c"
BENCH = ROOT / "data/benchmarks/nt409_hard_v1"
K_LIST = (1, 8, 64, 256, 1024)
POLICIES = ("sample_uniform", "sample_valid_dw", "qaoa_valid_dw p2",
            "qaoa_standard_x p2", "qaoa_valid_dw p1", "FirstFit", "BFD",
            "dqn", "ppo", "linear_q", "random")
COLORS = {"sample_uniform": policy_color("uniform_encoded"),
          "sample_valid_dw": "#B9A9D0"}
LABELS = {"sample_uniform": "Lấy mẫu đều mã hóa",
          "sample_valid_dw": "Lấy mẫu valid_dw (p=0)"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def case_files():
    protocol = read(N33 / "protocol.json")
    manifest = read(N33 / "manifest.json")["files_sha256"]
    cases = {case["instance_id"]: case for case in read(BENCH / "dataset.json")}
    labels = read(BENCH / "labels.json")["test"]
    selected = [name for name in protocol["cases"] if name.startswith(("L0_", "L1_", "L2_"))]
    if len(selected) != 72 or len(set(selected)) != 72:
        raise ValueError("Expected 72 distinct N33 L0–L2 cases")
    found = []
    for name in selected:
        case = cases[name]
        key = hashlib.sha256((json.dumps(case, sort_keys=True)
                              + json.dumps(protocol["penalties"], sort_keys=True)
                              + str(labels[name]["milp_hosts"])).encode()).hexdigest()
        relative = f"classification/{key}.npz"
        path = N33 / relative
        if not path.is_file():
            raise FileNotFoundError(path)
        actual = digest(path)
        if relative in manifest and actual != manifest[relative]:
            raise ValueError(f"N33 NPZ SHA256 mismatch: {relative}")
        found.append((case, labels[name], path, actual))
    return found


def freeze():
    if OUT.exists():
        raise FileExistsError(OUT)
    found = case_files()
    comparison = max((BASE / "comparison").glob("run_*/combined.csv"))
    source = {"experiments/sampling_baseline.py": digest(__file__)}
    inputs = [N33 / "protocol.json", N33 / "manifest.json", comparison,
              comparison.with_name("summary.json"), BENCH / "dataset.json", BENCH / "labels.json"]
    protocol = {
        "status": "FROZEN", "created_utc": datetime.now(timezone.utc).isoformat(),
        "K": list(K_LIST), "rule": "K iid samples; first minimum QUBO energy in sample order; energy ties |dE|<=1e-9; score cached flags",
        "policies": {"sample_uniform": "uniform over all Q-DW-UP bitstrings",
                     "sample_valid_dw": "uniform over domain states; wall codes per task and independent uniform y bits"},
        "npz_sha256": {str(path.relative_to(N33)).replace("\\", "/"): sha for _, _, path, sha in found},
        "source_sha256": source,
        "input_sha256": {str(path.relative_to(ROOT)).replace("\\", "/"): digest(path) for path in inputs},
        "comparison_csv": str(comparison.relative_to(ROOT)).replace("\\", "/"),
    }
    OUT.mkdir(parents=True, exist_ok=False)
    write(OUT / "protocol.json", protocol)
    return protocol


def checked():
    protocol = read(OUT / "protocol.json")
    if protocol["status"] != "FROZEN" or protocol["K"] != list(K_LIST):
        raise ValueError("N33c protocol changed")
    for name, expected in {**protocol["source_sha256"], **protocol["input_sha256"]}.items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"Frozen source/input changed: {name}")
    found = case_files()
    if {str(path.relative_to(N33)).replace("\\", "/"): sha for _, _, path, sha in found} != protocol["npz_sha256"]:
        raise ValueError("Frozen NPZ set changed")
    return protocol, found


def exact_decisions(energy, domain, feasible, optimal, hosts, optimum, ks=K_LIST):
    """Mass in each energy tie group, then survival difference for its first hit."""
    energy = np.asarray(energy)
    domain = np.asarray(domain, dtype=bool)
    feasible = np.asarray(feasible, dtype=bool)
    optimal = np.asarray(optimal, dtype=bool)
    hosts = np.asarray(hosts)
    if not (len(energy) == len(domain) == len(feasible) == len(optimal) == len(hosts)) or not np.isfinite(energy).all():
        raise ValueError("Invalid classification arrays")
    order = np.argsort(energy, kind="stable")
    starts = np.r_[0, np.flatnonzero(np.diff(energy[order]) > 1e-9) + 1]
    counts = np.diff(np.r_[starts, len(order)])
    dom = np.add.reduceat(domain[order], starts)
    opt = np.add.reduceat(optimal[order], starts)
    feas = np.add.reduceat(feasible[order], starts)
    dom_opt = np.add.reduceat((domain & optimal)[order], starts)
    dom_feas = np.add.reduceat((domain & feasible)[order], starts)
    gap = np.where(feasible, (hosts.astype(float) - optimum) / optimum, 0.)
    gaps = np.add.reduceat(gap[order], starts)
    dom_gaps = np.add.reduceat((gap * domain)[order], starts)
    result = {}
    for policy, mass, good_opt, good_feas, gap_sum, total in (
        ("sample_uniform", counts, opt, feas, gaps, len(order)),
        ("sample_valid_dw", dom, dom_opt, dom_feas, dom_gaps, int(domain.sum())),
    ):
        if total == 0:
            raise ValueError("No states in sampling support")
        below = np.cumsum(mass) - mass
        for k in ks:
            decision = ((1 - below / total) ** k - (1 - (below + mass) / total) ** k)
            fraction = np.divide(good_opt, mass, out=np.zeros(len(mass), float), where=mass != 0)
            p_opt = float(decision @ fraction)
            fraction = np.divide(good_feas, mass, out=np.zeros(len(mass), float), where=mass != 0)
            p_feas = float(decision @ fraction)
            conditional_gap = float(decision @ np.divide(gap_sum, mass, out=np.zeros(len(mass), float), where=mass != 0))
            result[(policy, k)] = (p_opt, p_feas, conditional_gap / p_feas if p_feas else None)
    return result


def comparison_rates(rows, sampler_rows):
    lookup = {}
    for row in rows:
        if row["level"] not in ("L0", "L1", "L2") or row["status"] == "BLOCKED":
            continue
        policy = row["policy"] + (" p" + row["p"] if row["policy"].startswith("qaoa_") else "")
        if policy not in POLICIES:
            continue
        key = (row["instance_id"], policy)
        lookup.setdefault(key, []).append(float(row["optimal"] == "True"))
    per_case = {key: float(np.mean(values)) for key, values in lookup.items()}
    for row in sampler_rows:
        if row["K"] == 1024:
            per_case[(row["instance_id"], row["policy"])] = row["p_opt_decision"]
    metadata = {row["instance_id"]: row for row in sampler_rows}
    table, paired = [], []
    for level in ("L0", "L1", "L2"):
        for trap in ("all", "True", "False"):
            names = [name for name, row in metadata.items() if row["level"] == level and (trap == "all" or row["trap"] == trap)]
            if not names:
                raise ValueError(f"Empty comparison slice: {level} {trap}")
            for policy in POLICIES:
                values = [per_case[(name, policy)] for name in names]
                table.append({"level": level, "trap": trap, "policy": policy,
                              "p_opt_decision": float(np.mean(values)), "cases": len(names)})
            diffs = [per_case[(name, "qaoa_valid_dw p2")] - per_case[(name, "sample_valid_dw")] for name in names]
            paired.append({"level": level, "trap": trap, "mean_difference": float(np.mean(diffs)),
                           "higher": sum(d > 1e-9 for d in diffs),
                           "equal": sum(abs(d) < 1e-9 for d in diffs),
                           "lower": sum(d < -1e-9 for d in diffs), "cases": len(names)})
    return table, paired


def plot(table, sampler_rows):
    apply_style()
    FIGURES.mkdir(parents=True, exist_ok=False)
    fig, axes = plt.subplots(3, 1, figsize=(15, 12), gridspec_kw={"height_ratios": [1, 1, 1.2]})
    palette = [COLORS[p] if p in COLORS else policy_color(p.split()[0]) for p in POLICIES]
    for ax, trap, title in zip(axes[:2], ("True", "False"), ("Bẫy", "Không bẫy")):
        width = .075
        for i, policy in enumerate(POLICIES):
            values = [next(r["p_opt_decision"] for r in table if r["level"] == level and r["trap"] == trap and r["policy"] == policy)
                      for level in ("L0", "L1", "L2")]
            ax.bar(np.arange(3) + (i - 5) * width, values, width, color=palette[i], label=LABELS.get(policy, policy))
        ax.set(xticks=np.arange(3), xticklabels=("L0", "L1", "L2"), ylim=(0, 1.05), ylabel="Tỉ lệ tối ưu", title=f"A — K=1024, {title}")
    axes[0].legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(.5, 1.42))
    ax = axes[2]
    styles = {"L0": "-", "L1": "--", "L2": ":"}
    for level in styles:
        for policy in ("sample_uniform", "sample_valid_dw"):
            values = [np.mean([r["p_opt_decision"] for r in sampler_rows if r["level"] == level and r["policy"] == policy and r["K"] == k]) for k in K_LIST]
            ax.plot(K_LIST, values, linestyle=styles[level], marker="o", color=COLORS[policy], label=f"{level} {LABELS[policy]}")
        for policy in ("qaoa_valid_dw p2", "qaoa_standard_x p2"):
            value = next(r["p_opt_decision"] for r in table if r["level"] == level and r["trap"] == "all" and r["policy"] == policy)
            ax.axhline(value, linestyle=styles[level], color=policy_color(policy.split()[0]), label=f"{level} {policy}")
    ax.set(xscale="log", xticks=K_LIST, xticklabels=K_LIST, xlim=(1, 1024), ylim=(0, 1.05), xlabel="Số mẫu K", ylabel="Xác suất quyết định tối ưu", title="B — Lấy mẫu chính xác và mốc QAOA (1024 shots)")
    ax.legend(ncol=3, fontsize=7, loc="upper center", bbox_to_anchor=(.5, -.2))
    fig.tight_layout(h_pad=2)
    save(fig, FIGURES / "sampling_baseline")


def run():
    protocol, found = checked()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = OUT / f"run_{stamp}"
    if folder.exists() or FIGURES.exists():
        raise FileExistsError(folder if folder.exists() else FIGURES)
    rows = []
    for case, label, path, _ in found:
        with np.load(path) as data:
            nstates = len(data["energy"])
            if nstates != 1 << (len(case["tasks"]) * (len(case["hosts"]) - 1) + len(case["hosts"])):
                raise ValueError(f"Unexpected Q-DW-UP size: {path}")
            exact = exact_decisions(data["energy"], data["domain"], data["feasible"], data["optimal"], data["hosts"], label["milp_hosts"])
        for (policy, k), (popt, pfeas, gap) in exact.items():
            rows.append({"instance_id": case["instance_id"], "level": case["level"],
                         "rho_target": case["rho_target"], "correlation": case["correlation"],
                         "trap": str(label["trap"]), "policy": policy, "K": k,
                         "p_opt_decision": popt, "p_feasible_decision": pfeas,
                         "expected_gap_feasible": gap, "n_states": nstates,
                         "qubits": nstates.bit_length() - 1})
    with open(ROOT / protocol["comparison_csv"], newline="", encoding="utf-8") as file:
        combined = list(csv.DictReader(file))
    table, paired = comparison_rates(combined, rows)
    folder.mkdir(parents=True)
    with (folder / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(folder / "summary.json", {"K": list(K_LIST), "cases": len(found), "comparison_K1024": table, "paired_qaoa_valid_dw_p2_minus_sample_valid_dw": paired})
    plot(table, rows)
    figures = [FIGURES / f"sampling_baseline.{suffix}" for suffix in ("png", "svg")]
    write(FIGURES / "figure_manifest.json", {"script": "experiments/sampling_baseline.py", "files_sha256": {p.name: digest(p) for p in figures}})
    outputs = [folder / "results.csv", folder / "summary.json", FIGURES / "figure_manifest.json", *figures]
    write(folder / "manifest.json", {"protocol_sha256": digest(OUT / "protocol.json"),
                                     "files_sha256": {str(p.relative_to(ROOT)).replace("\\", "/"): digest(p) for p in outputs}})
    return folder


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("freeze", "run"))
    command = parser.parse_args().command
    print(freeze() if command == "freeze" else run())


if __name__ == "__main__":
    main()
