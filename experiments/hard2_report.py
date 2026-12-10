"""Read-only N36/N37 report from frozen campaign and baseline CSVs."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np
import pandas as pd
from scipy.stats import binomtest

from experiments.hard_figures import apply_style, footer, policy_color, save


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/reference_results/phase7_hard"
FIGURES = ROOT / "figures/n37"  # final run with N37b seeds; figures/n36 keeps the first run
POLICIES = ("qaoa_p2", "qaoa_p2_s0", "qaoa_p1", "qaoa_p1_s0", "transfer_p1", "transfer_p2",
            "best_ffbfd", "FirstFit", "BFD", "MILP", "p0", "p0_k1", "p0_k64",
            "linear_q", "dqn", "ppo", "best_rl", "masked_random")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def one_csv(folder):
    paths = sorted(folder.glob("run_*/results.csv"))
    if len(paths) != 1:
        raise ValueError(f"Expected one results.csv in {folder}: {len(paths)}")
    return paths[0]


def load_inputs():
    qdir = BASE / "n36_qaoa"
    paths = [qdir / name for name in ("protocol.json", "results.csv", "manifest.json", "angles.json")]
    paths += [one_csv(BASE / "n36_baselines")]
    sampler = sorted((BASE / "n36_baselines").glob("v1_sampler_*/results.csv"))
    comparison = sorted((BASE / "comparison").glob("run_*/combined.csv"))
    if len(sampler) != 1 or len(comparison) != 1:
        raise ValueError("Expected one v1 sampler and one N33 comparison")
    paths += sampler + comparison
    hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    manifest = json.loads(paths[2].read_text(encoding="utf-8"))["files_sha256"]
    for path in paths[:2] + paths[3:4]:
        key = path.relative_to(ROOT).as_posix()
        if key in manifest and hashes[key] != manifest[key]:
            raise ValueError(f"SHA256 mismatch: {path}")
    protocol = json.loads(paths[0].read_text(encoding="utf-8"))
    if protocol["status"] != "FROZEN" or "one-sided sign test, alpha 0.05" not in protocol["hypothesis_test"]:
        raise ValueError("Unexpected protocol")
    return protocol, [pd.read_csv(p) for p in (paths[1], paths[4], paths[5], paths[6])], hashes


def load_n37b(folder=None):
    folder = Path(folder) if folder else BASE / "n37b_seeds"
    protocol_path = folder / "protocol.json"
    if not protocol_path.exists():
        return [], {}, []
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    if protocol["status"] != "FROZEN":
        raise ValueError("Unexpected N37b protocol")
    hashes = {protocol_path.relative_to(ROOT).as_posix(): sha(protocol_path)} if protocol_path.is_relative_to(ROOT) else {str(protocol_path): sha(protocol_path)}
    reports = []
    for row in protocol["matrix"]:
        path = folder / "runs" / "v1" / row["case"] / f"cobyla_p{row['p']}_s{row['seed']}.json"
        data = path.read_bytes() if path.exists() else None
        report = json.loads(data) if data is not None else {"status": "pending"}
        if any(report.get(key, row[key]) != row[key] for key in ("case", "p", "seed", "angle_mode")):
            raise ValueError(f"N37b report does not match matrix: {path}")
        if data is not None:
            hashes[path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)] = hashlib.sha256(data).hexdigest()
        reports.append({**row, **report, "instance_id": row["case"], "policy": "qaoa_valid_dw"})
    return reports, hashes, protocol["matrix"]


def seed_mean(rows, policy, p=None, mode=None, seed=None, field="optimal"):
    """One mean per case; pending runs do not become failures or zeros."""
    part = rows[rows.policy.eq(policy) & rows.status.eq("done")]
    if p is not None:
        part = part[part.p.eq(p)]
    if mode is not None:
        part = part[part.angle_mode.eq(mode)]
    if seed is not None:
        part = part[part.seed.eq(seed)]
    return part.groupby("instance_id")[field].mean()


def sign_test(frame, left, right, alternative):
    pair = frame[[left, right]].dropna()
    diff = pair[left] - pair[right]
    win, loss = int((diff > 1e-12).sum()), int((diff < -1e-12).sum())
    p = float(binomtest(win, win + loss, alternative=alternative).pvalue) if win + loss else None
    bootstrap = (np.random.default_rng(0).choice(diff.to_numpy(), (10000, len(diff)), replace=True).mean(axis=1)
                 if len(diff) else None)
    return {"n": len(pair), "win": win, "tie": len(pair) - win - loss, "loss": loss,
            "mean_qaoa": float(pair[left].mean()) if len(pair) else None,
            "mean_comparison": float(pair[right].mean()) if len(pair) else None,
            "p_value": p, "pass": p is not None and p < 0.05,
            "mean_difference": float(diff.mean()) if len(diff) else None,
            "bootstrap_95_ci": [float(x) for x in np.quantile(bootstrap, [.025, .975])] if len(diff) else None}


def build_cases(q, b, sampler, comparison, protocol, extra=None):
    q = q.copy()
    if extra:
        q = pd.concat([q, pd.DataFrame(extra)], ignore_index=True)
    b = b.copy()
    comparison = comparison.copy()
    for frame in (q, b, comparison):
        frame["optimal"] = frame.optimal.astype(str).eq("True").astype(float)
    q["status"] = q.status.astype(str)
    b["status"] = "done"
    b["angle_mode"] = ""
    b["p"] = pd.to_numeric(b.get("p", pd.Series(index=b.index)), errors="coerce")
    comparison["status"] = comparison.status.astype(str)
    comparison["angle_mode"] = ""
    comparison["p"] = pd.to_numeric(comparison.p, errors="coerce")
    sources = (("v2", b), ("v1", comparison[comparison.level.isin(["L3", "L4"]) &
                                          comparison.policy.isin(["FirstFit", "BFD", "MILP", "dqn", "ppo", "linear_q", "random"]) ]))
    records = []
    for benchmark, base in sources:
        ids = list(protocol["cases"]) if benchmark == "v2" else sorted({item["case"] for item in protocol["matrix"] if item["benchmark"] == "v1"})
        for name in ids:
            qr = q[q.instance_id.eq(name)]
            br = base[base.instance_id.eq(name)]
            if qr.empty or br.empty:
                raise ValueError(f"Missing case: {name}")
            first = qr.iloc[0]
            row = {"benchmark": benchmark, "instance_id": name, "size": first["size"],
                   "rho_target": float(first.rho_target), "correlation": first.correlation,
                   "trap": str(first.trap) == "True", "milp_hosts": int(first.milp_hosts)}
            for label, p, mode, seed in (("qaoa_p2", 2, "cobyla", None),
                                          ("qaoa_p2_s0", 2, "cobyla", 0),
                                          ("qaoa_p1", 1, "cobyla", None),
                                          ("qaoa_p1_s0", 1, "cobyla", 0),
                                          ("transfer_p1", 1, "transfer", 0),
                                          ("transfer_p2", 2, "transfer", 0)):
                chosen = qr[qr.p.eq(p) & qr.angle_mode.eq(mode) & (qr.seed.eq(seed) if seed is not None else True)]
                done = chosen[chosen.status.eq("done")]
                available = len(done) and (benchmark == "v1" or len(done) == len(chosen))
                row[label] = float(done.optimal.mean()) if available else None
                row[label + "_done"] = len(done)
                row[label + "_pending"] = int(chosen.status.eq("pending").sum())
                row[label + "_failed"] = int((~chosen.status.isin(["done", "pending"])).sum())
                row[label + "_hosts"] = float(pd.to_numeric(done.hosts).mean()) if available else None
                if mode == "cobyla" and seed is None:
                    row[label + "_n_seeds"] = int(done.seed.nunique())
                    row[label + "_feasible"] = float(done.feasible.astype(str).eq("True").mean()) if available else None
                    row[label + "_seed_min"] = float(done.optimal.min()) if available else None
                    row[label + "_seed_max"] = float(done.optimal.max()) if available else None
            for policy in ("FirstFit", "BFD", "MILP", "linear_q", "dqn", "ppo", "masked_random"):
                source_policy = "random" if benchmark == "v1" and policy == "masked_random" else policy
                chosen = br[br.policy.eq(source_policy)]
                row[policy] = float(chosen.optimal.mean()) if len(chosen) else None
            row["best_ffbfd"] = max(row["FirstFit"], row["BFD"])
            row["best_rl"] = max(row["dqn"], row["ppo"])
            samples = br if benchmark == "v2" else sampler[sampler.instance_id.eq(name)]
            for k, label in ((1024, "p0"), (1, "p0_k1"), (64, "p0_k64")):
                chosen = samples[samples.policy.eq("sample_valid_dw") & samples.K.eq(k)]
                row[label] = float(chosen.iloc[0].p_opt_decision) if len(chosen) == 1 else None
            row["best_ffbfd_hosts"] = min(pd.to_numeric(br[br.policy.isin(["FirstFit", "BFD"])].hosts))
            records.append(row)
    return pd.DataFrame(records)


def make_hypotheses(cases, protocol):
    v2 = cases[cases.benchmark.eq("v2")]
    results = {}
    for label, subset, other, alt in (
        ("H1", v2.correlation.eq("anti"), "best_ffbfd", "greater"),
        ("H2", v2.correlation.eq("anti"), "p0", "greater"),
        ("H3", v2.correlation.eq("pos"), "best_ffbfd", "less"),
        ("H4", v2.correlation.eq("anti"), "best_rl", "greater")):
        selected = v2[subset & (v2.rho_target.ge(.9) if label != "H3" else True)]
        results[label] = {"protocol": protocol["hypotheses"][label], "alternative": alt,
                          "primary": sign_test(selected, "qaoa_p2", other, alt),
                          "secondary_seed0": sign_test(selected, "qaoa_p2_s0", other, alt)}
    return results


def make_scenarios(cases):
    rows = []
    for (bench, size, rho, corr), group in cases.groupby(["benchmark", "size", "rho_target", "correlation"], sort=True):
        row = {"benchmark": bench, "size": size, "rho_target": rho, "correlation": corr,
               "n": len(group), "trap_count": int(group.trap.sum()),
               "pending": int(group.qaoa_p1_pending.sum())}
        row.update({key: float(group[key].mean()) if group[key].notna().any() else None for key in POLICIES})
        for key in ("qaoa_p1", "qaoa_p2"):
            row[key + "_n_seeds"] = int(group[key + "_n_seeds"].max())
            row[key + "_pending"] = int(group[key + "_pending"].sum())
            row[key + "_failed"] = int(group[key + "_failed"].sum())
        row["qaoa_p2_gap_hosts"] = float((group.qaoa_p2_hosts - group.milp_hosts).mean()) if group.qaoa_p2_hosts.notna().any() else None
        row["best_ffbfd_gap_hosts"] = float((group.best_ffbfd_hosts - group.milp_hosts).mean())
        rows.append(row)
    return pd.DataFrame(rows)


def make_n37(cases):
    v1 = cases[cases.benchmark.eq("v1")].copy()
    by_size = {}
    for size, group in v1.groupby("size"):
        configs = {}
        for p in (1, 2):
            key = f"qaoa_p{p}"
            configs[f"p{p}"] = {"cases": len(group),
                                "seeds_available": int(group[key + "_n_seeds"].max()),
                                "runs_done": int(group[key + "_done"].sum()),
                                "runs_pending": int(group[key + "_pending"].sum()),
                                "runs_failed": int(group[key + "_failed"].sum()),
                                "optimal_rate": float(group[key].mean()) if group[key].notna().any() else None,
                                "feasible_rate": float(group[key + "_feasible"].mean()) if group[key + "_feasible"].notna().any() else None}
        group["best_cobyla"] = group[["qaoa_p1", "qaoa_p2"]].max(axis=1)
        by_size[size] = {"configs": configs, "comparisons": {
            other: {"alternative": "two-sided", "descriptive_only": True,
                    **sign_test(group, "best_cobyla", other, "two-sided")}
            for other in ("best_ffbfd", "best_rl")}}
        if size == "L3":
            by_size[size]["p1_vs_p2"] = {
                "one_sided_p1_greater": sign_test(group, "qaoa_p1", "qaoa_p2", "greater"),
                "two_sided": sign_test(group, "qaoa_p1", "qaoa_p2", "two-sided")}
    return by_size


def make_metrics(q, protocol):
    done = q[q.status.eq("done")].copy()
    rows = []
    v1_ids = {item["case"] for item in protocol["matrix"] if item["benchmark"] == "v1"}
    for (bench, size, p, mode), group in done.assign(benchmark=np.where(done.instance_id.isin(v1_ids), "v1", "v2")).groupby(["benchmark", "size", "p", "angle_mode"]):
        rows.append({"benchmark": bench, "size": size, "p": int(p), "mode": mode,
                     "runs": len(group), "optimal_rate": float(group.optimal.astype(str).eq("True").mean()),
                     "feasible_rate": float(group.feasible.astype(str).eq("True").mean()),
                     "expected_energy": float(group.expected_energy.mean()),
                     "qubits": int(group.qubits.iloc[0]), "mean_time_s": float(group.time_s.mean()),
                     "max_time_s": float(group.time_s.max()), "max_peak_rss_mb": float(group.peak_rss_mb.max()),
                     "max_leakage": float(group.leakage.abs().max())})
    metrics = pd.DataFrame(rows)
    pairs = []
    for (bench, size, p), group in metrics.groupby(["benchmark", "size", "p"]):
        if set(group["mode"]) == {"cobyla", "transfer"}:
            c, t = (group[group["mode"].eq(x)].iloc[0] for x in ("cobyla", "transfer"))
            pairs.append({"benchmark": bench, "size": size, "p": int(p),
                          "cobyla_optimal": c.optimal_rate, "transfer_optimal": t.optimal_rate,
                          "transfer_minus_cobyla_energy": t.expected_energy - c.expected_energy,
                          "cobyla_feasible": c.feasible_rate, "transfer_feasible": t.feasible_rate,
                          "cobyla_mean_time_s": c.mean_time_s, "transfer_mean_time_s": t.mean_time_s})
    return metrics, pairs


def figures(scenarios, hypotheses, metrics, cases, source, seed_rows=None, replace=False):
    if FIGURES.exists() and not replace:
        raise FileExistsError(FIGURES)
    FIGURES.mkdir(parents=True, exist_ok=replace)
    apply_style()
    l4_pending = int(cases[cases["size"].eq("L4")].qaoa_p1_pending.sum())
    note = "Nguồn: " + source + f"; 6 bài/ô; L4 COBYLA p1: {l4_pending} pending"
    made = []
    def finish(fig, name):
        footer(fig, note)
        save(fig, FIGURES / name)
        made.extend([FIGURES / (name + ext) for ext in (".png", ".svg")])
    v2 = scenarios[scenarios.benchmark.eq("v2")]
    labels = [f"{r.size}\n{r.rho_target:g} {r.correlation}" for r in v2.itertuples()]
    fig, ax = plt.subplots(figsize=(19, 6))
    bars = (("qaoa_p2", "QAOA p2", "#6A3FA0"), ("best_ffbfd", "FF/BFD", policy_color("BFD")),
            ("p0", "p=0", "#9B6BD3"), ("best_rl", "RL tốt nhất", policy_color("dqn")),
            ("masked_random", "Ngẫu nhiên mask", policy_color("random")))
    for i, (key, label, color) in enumerate(bars):
        ax.bar(np.arange(16) + (i - 2) * .16, v2[key], .155, label=label, color=color)
    ax.set(xticks=range(16), xticklabels=labels, ylim=(0, 1.08), ylabel="Tỉ lệ tối ưu", title="N36: 16 kịch bản")
    ax.legend(ncol=5, loc="upper center")
    finish(fig, "scenario_optimal_rate")

    fig, ax = plt.subplots(figsize=(9, 5))
    for i, key in enumerate(hypotheses):
        h = hypotheses[key]["primary"]
        left = 0
        for part, label, color in (("win", "Thắng", "#2E7D32"), ("tie", "Hòa", "#9AA0A6"), ("loss", "Thua", "#B85043")):
            ax.barh(i, h[part], left=left, color=color, label=label if i == 0 else None)
            left += h[part]
        ax.text(49, i, f"p={h['p_value']:.3g}  {'ĐẠT' if h['pass'] else 'KHÔNG ĐẠT'}", va="center")
    ax.set(yticks=range(4), yticklabels=list(hypotheses), xlim=(0, 70), xlabel="Số bài", title="Kiểm định dấu một phía; α=0,05")
    ax.invert_yaxis(); ax.legend()
    finish(fig, "hypotheses")

    fig, axes = plt.subplots(1, 2, figsize=(12, 6))
    sizes = ["S21", "S23", "S25", "L3"]
    columns = [(rho, corr) for rho in (.9, .95) for corr in ("anti", "pos")]
    for ax, other, title in zip(axes, ("best_ffbfd", "p0"), ("QAOA − FF/BFD", "QAOA − p=0")):
        data = np.array([[float(v2[(v2["size"].eq(size)) & v2.rho_target.eq(rho) & v2.correlation.eq(corr)].iloc[0].qaoa_p2 -
                                v2[(v2["size"].eq(size)) & v2.rho_target.eq(rho) & v2.correlation.eq(corr)].iloc[0][other])
                          for rho, corr in columns] for size in sizes])
        limit = max(.01, float(np.abs(data).max()))
        image = ax.imshow(data, cmap="PuOr", norm=TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit))
        for i in range(4):
            for j in range(4):
                ax.text(j, i, f"{data[i,j]:+.2f}\nn=6", ha="center", va="center")
        ax.set(xticks=range(4), xticklabels=[f"{r:g}\n{c}" for r, c in columns],
               yticks=range(4), yticklabels=sizes, title=title, xlabel="ρ, tương quan")
        fig.colorbar(image, ax=ax, shrink=.7)
    finish(fig, "heatmap_vs_classic")

    fig, ax = plt.subplots(figsize=(10, 5))
    subset = metrics[metrics.benchmark.eq("v2")]
    positions = np.arange(8)
    for offset, mode, color in ((-.18, "cobyla", "#6A3FA0"), (.18, "transfer", "#9B6BD3")):
        rates = [float(subset[(subset["size"].eq(size)) & subset.p.eq(p) & subset["mode"].eq(mode)].iloc[0].optimal_rate)
                 for size in sizes for p in (1, 2)]
        ax.bar(positions + offset, rates, .34, color=color, label=mode)
    ax.set(xticks=positions, xticklabels=[f"{size} p{p}" for size in sizes for p in (1, 2)],
           ylim=(0, 1.05), ylabel="Tỉ lệ tối ưu", title="Góc chuyển và COBYLA")
    ax.legend(); finish(fig, "transfer_vs_cobyla")

    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for (mode, p), group in metrics.groupby(["mode", "p"]):
        axes[0].plot(group.qubits, group.mean_time_s, "o-", label=f"{mode} p{p}")
        axes[1].plot(group.qubits, group.max_peak_rss_mb, "o-", label=f"{mode} p{p}")
    axes[0].set(ylabel="Thời gian trung bình (s)", xlabel="Qubit", yscale="log", title="Thời gian")
    axes[1].set(ylabel="RSS đỉnh (MiB)", xlabel="Qubit", yscale="log", title="Bộ nhớ")
    axes[1].axhline(4096, color="red", linestyle="--", label="4 GiB")
    axes[1].legend(fontsize=8); finish(fig, "resources")

    fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)
    names = ["qaoa_p1", "qaoa_p2", "transfer_p1", "transfer_p2", "best_ffbfd", "p0", "best_rl", "linear_q", "masked_random"]
    for ax, size in zip(axes, ("L3", "L4")):
        group = cases[(cases.benchmark.eq("v1")) & cases["size"].eq(size)]
        values = [group[name].mean() if group[name].notna().any() else 0 for name in names]
        ax.bar(range(len(names)), values, color=["#6A3FA0"] * 4 + [policy_color("BFD"), "#9B6BD3", policy_color("dqn"), policy_color("linear_q"), policy_color("random")])
        for p in (1, 2):
            key = f"qaoa_p{p}"
            n = int(group[key + "_n_seeds"].max())
            ax.text(p - 1, -.12, f"{n} seeds", ha="center", transform=ax.get_xaxis_transform(), fontsize=8)
            pending = int(group[key + "_pending"].sum())
            if pending:
                ax.text(p - 1, 1.02, f"{pending} pending", ha="center", fontsize=8)
            if seed_rows is not None and n > 1:
                selected = seed_rows[(seed_rows["size"].eq(size)) & seed_rows.p.eq(p) &
                                     seed_rows.angle_mode.eq("cobyla") & seed_rows.status.eq("done")]
                rates = selected.groupby("seed").optimal.mean()
                if len(rates) > 1:
                    ax.errorbar(p - 1, values[p - 1],
                                yerr=[[max(0, values[p - 1] - rates.min())],
                                      [max(0, rates.max() - values[p - 1])]],
                                fmt="none", ecolor="black", capsize=4)
        ax.set(xticks=range(len(names)), xticklabels=["C p1", "C p2", "T p1", "T p2",
               "FF/BFD", "p=0", "RL", "Linear Q", "Mask"], ylim=(0, 1.1),
               title=f"v1 {size}: {len(group)} bài", ylabel="Tỉ lệ tối ưu")
    fig.subplots_adjust(bottom=.2)
    fig.text(.5, .01, "C = COBYLA; T = góc chuyển", ha="center", fontsize=9)
    finish(fig, "n37_large")
    return {p.name: sha(p) for p in made}


def run(output=None, make_figures=True):
    protocol, (q, b, sampler, comparison), hashes = load_inputs()
    extra, extra_hashes, _ = load_n37b()
    hashes.update(extra_hashes)
    output = Path(output) if output else BASE / "n36_report" / ("run_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    if output.exists() or (make_figures and FIGURES.exists()):
        raise FileExistsError(output if output.exists() else FIGURES)
    cases = build_cases(q, b, sampler, comparison, protocol, extra)
    scenarios = make_scenarios(cases)
    hypotheses = make_hypotheses(cases, protocol)
    metrics, transfers = make_metrics(q, protocol)
    if len(cases[cases.benchmark.eq("v2")]) != 96 or len(scenarios[scenarios.benchmark.eq("v2")]) != 16:
        raise ValueError("Expected 96 v2 cases and 16 scenarios")
    counts = q.status.value_counts().to_dict()
    summary = {"counts": counts, "v2_cases": 96, "v1_cases": int(cases.benchmark.eq("v1").sum()),
               "v2_traps": int(cases[cases.benchmark.eq("v2")].trap.sum()),
               "v1_l4_cobyla_p1_pending": int(cases[cases["size"].eq("L4")].qaoa_p1_pending.sum()),
               "method": {"simulator": "exact classical domain-subspace", "aer_max_difference": 1e-10,
                          "qubit_formula": "N(M-1)+M", "transfer_source_rho": [0.6, 0.75]},
               "dataset_caveats": {"s25_accepted": 24, "s25_candidates": 2727,
                                   "false_minimum_rate_s25": 0.125, "false_minimum_rate_l3": 0.083},
               "resources": metrics.to_dict("records"), "transfer_vs_cobyla": transfers,
               "n37": make_n37(cases),
               "scenarios": scenarios.astype(object).where(pd.notna(scenarios), None).to_dict("records")}
    output.mkdir(parents=True)
    cases.to_csv(output / "per_case.csv", index=False)
    scenarios.to_csv(output / "scenarios.csv", index=False)
    write_json(output / "hypotheses.json", hypotheses)
    write_json(output / "summary.json", summary)
    figure_hashes = {}
    if make_figures:
        seed_rows = pd.concat([q, pd.DataFrame(extra)], ignore_index=True) if extra else q.copy()
        size_by_case = cases.set_index("instance_id")["size"]
        seed_rows["size"] = seed_rows.instance_id.map(size_by_case)
        seed_rows["optimal"] = seed_rows.optimal.astype(str).eq("True").astype(float)
        figure_hashes = figures(scenarios, hypotheses, metrics, cases,
                                (output / "per_case.csv").relative_to(ROOT).as_posix(), seed_rows)
    generated = {p.relative_to(ROOT).as_posix(): sha(p) for p in output.iterdir()}
    write_json(output / "manifest.json", {"input_sha256": hashes, "output_sha256": generated,
                                                  "figures_sha256": figure_hashes})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(run(args.output))


if __name__ == "__main__":
    main()

