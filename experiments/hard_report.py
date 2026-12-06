"""Read-only N33/N33b/N34 comparison and figures."""

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.hard_figures import POLICIES, apply_style, footer, policy_color, policy_label, save, wilson


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/reference_results/phase7_hard"
FIGURES = ROOT / "figures/n33"
COLUMNS = ("instance_id level rho_target correlation trap policy p seed hosts feasible milp_hosts gap optimal time_s peak_rss_mb qubits status source").split()
MAIN = (("qaoa_valid_dw", "2"), ("qaoa_standard_x", "2"), ("qaoa_valid_dw", "1"))
LEVELS = [f"L{i}" for i in range(5)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def normalized(q, r):
    """Preserve every source row, including blocked and failed decisions."""
    q, r = q.copy(), r.copy()
    q["source"], r["source"] = "n33_qaoa", "n33b_rl"
    r["p"] = ""
    r["status"] = "done"
    r.loc[r.feasible != "True", "status"] = "infeasible"
    r.loc[r.policy == "masked_random", "policy"] = "random"
    both = pd.concat([q, r], ignore_index=True)
    both.loc[(both.feasible == "False") & (both.status != "BLOCKED"), "gap"] = "infeasible"
    return both.reindex(columns=COLUMNS, fill_value="").fillna("")


def config_rows(df, policy, p="", levels=None, trap=None):
    rows = df[(df.policy == policy) & (df.p == p) & (df.status != "BLOCKED")]
    if levels is not None:
        rows = rows[rows.level.isin(levels)]
    if trap is not None:
        rows = rows[rows.trap == str(trap)]
    return rows


def rate(rows, field="optimal"):
    """Mean seed/sample rate per case, then mean over cases; Wilson uses all runs."""
    if rows.empty:
        return None
    binary = rows[field].eq("True").astype(float)
    case = binary.groupby(rows.instance_id).mean()
    k, n = int(binary.sum()), len(binary)
    lo, hi = wilson(k, n)
    return {"rate": float(case.mean()), "cases": len(case), "runs": n,
            "successes": k, "wilson95": [lo, hi]}


def win_tie_loss(q, baseline):
    """Compare each QAOA seed with the deterministic baseline on its case."""
    lookup = baseline.set_index("instance_id")
    result = {"win": 0, "tie": 0, "loss": 0}
    for row in q.itertuples():
        b = lookup.loc[row.instance_id]
        if row.feasible != "True":
            outcome = "loss"
        elif b.feasible != "True":
            outcome = "win"
        else:
            delta = int(row.hosts) - int(b.hosts)
            outcome = "win" if delta < 0 else "tie" if delta == 0 else "loss"
        result[outcome] += 1
    result["runs"] = len(q)
    return result


def make_summary(df, raw_q, rl_runs, n34):
    configs = [(name, "") for name, _, _ in POLICIES if name in df.policy.unique() and not name.startswith("qaoa_")]
    configs += list(MAIN)
    table = []
    for level in LEVELS:
        for trap in (None, True, False):
            for policy, p in configs:
                rows = config_rows(df, policy, p, [level], trap)
                entry = {"level": level, "trap": "all" if trap is None else str(trap), "policy": policy, "p": p,
                         "optimal": rate(rows), "feasible": rate(rows, "feasible")}
                if policy.startswith("qaoa_") and level in ("L3", "L4"):
                    entry["status"] = "BLOCKED"
                table.append(entry)
    comparisons = []
    for policy, p in MAIN[:2]:
        for level in LEVELS[:3]:
            for trap in (None, True, False):
                q = config_rows(df, policy, p, [level], trap)
                for base in ("FirstFit", "BFD"):
                    b = config_rows(df, base, "", [level], trap)
                    comparisons.append({"level": level, "trap": "all" if trap is None else str(trap),
                                        "policy": policy, "p": p, "vs": base, **win_tie_loss(q, b)})
    fair = []
    for policy, p in configs:
        rows = config_rows(df, policy, p, LEVELS[:3])
        fair.append({"policy": policy, "p": p, "optimal": rate(rows), "feasible": rate(rows, "feasible")})
    metrics = []
    for policy in ("qaoa_valid_dw", "qaoa_standard_x"):
        for p in ("1", "2", "3"):
            for level in LEVELS[:3]:
                rows = raw_q[(raw_q.policy == policy) & (raw_q.p == p) & (raw_q.level == level) & (raw_q.status == "done")]
                if rows.empty:
                    continue
                metrics.append({"policy": policy, "p": p, "level": level, "cases": rows.instance_id.nunique(),
                                "median_amplification_vs_uniform": float(pd.to_numeric(rows.amplification_vs_uniform).median()),
                                "median_amplification_vs_uniform_feasible": float(pd.to_numeric(rows.amplification_vs_uniform_feasible).median()),
                                "mean_p_feasible": float(pd.to_numeric(rows.p_feasible).groupby(rows.instance_id).mean().mean()),
                                "mean_p_opt": float(pd.to_numeric(rows.p_opt).groupby(rows.instance_id).mean().mean())})
    depth = []
    candidate_ids = set(raw_q[(raw_q.p == "3") & (raw_q.status == "done")].instance_id)
    for policy in ("qaoa_valid_dw", "qaoa_standard_x"):
        for p in ("1", "2", "3"):
            rows = raw_q[(raw_q.policy == policy) & (raw_q.p == p) & raw_q.instance_id.isin(candidate_ids)]
            depth.append({"policy": policy, "p": p, "optimal": rate(rows),
                          "mean_p_opt": float(pd.to_numeric(rows.p_opt).groupby(rows.instance_id).mean().mean())})
    sanity = [x for x in table if x["level"] == "L0" and x["trap"] == "all" and x["policy"] in ("linear_q", "dqn", "ppo")]
    amp_feasible = pd.to_numeric(raw_q.loc[raw_q.status == "done", "amplification_vs_uniform_feasible"])
    return {"counts": {"qaoa_done": int((raw_q.status == "done").sum()),
                       "qaoa_blocked": int((raw_q.status == "BLOCKED").sum()), "rl_rows": int((df.source == "n33b_rl").sum())},
            "rates": table, "comparisons": comparisons, "fair_l0_l2": fair, "qaoa_metrics": metrics,
            "depth_candidates": {"cases": len(candidate_ids), "rates": depth},
            "rl_training": rl_runs, "l0_rl_sanity": sanity,
            "n34": n34, "uniform_feasible_all_one": bool((amp_feasible == 1).all()),
            "uniform_feasible_distribution": {"equal_one": int((amp_feasible == 1).sum()), "runs": len(amp_feasible),
                                               "min": float(amp_feasible.min()), "median": float(amp_feasible.median()),
                                               "max": float(amp_feasible.max())},
            "n30_l0_heldout_optimal": {"linear_q": 0.775, "dqn": 0.768, "ppo": 0.720,
                                       "FirstFit": 0.562, "BFD": 0.500,
                                       "note": "N30 B6 held-out 5×3, 80 cases; distinct from N33b L0"}}


def plot_all(df, raw_q, summary, folder, run):
    if folder.exists():
        raise FileExistsError(folder)
    folder.mkdir(parents=True)
    apply_style()
    order = [name for name, _, _ in POLICIES if name in df.policy.unique() and name != "MILP"] + ["MILP"]
    note = f"Nguồn: {run.relative_to(ROOT).as_posix()}; N33/N33b; gồm cả lượt lỗi và BLOCKED"
    def finish(fig, stem):
        footer(fig, note)
        save(fig, folder / stem)
    def rows_for(policy, level, trap=None):
        return config_rows(df, policy, "2" if policy.startswith("qaoa_") else "", [level], trap)

    # 1. Optimal rate: each panel has the same policy order and explicit blocked marks.
    fig, axes = plt.subplots(1, 2, figsize=(17, 6), sharey=True)
    for ax, trap in zip(axes, (True, False)):
        for j, policy in enumerate(order):
            x = np.arange(5) + (j - (len(order)-1)/2) * .083
            vals = [rate(rows_for(policy, level, trap)) for level in LEVELS]
            yy = [v["rate"] if v else 0 for v in vals]
            bars = ax.bar(x, yy, .078, color=policy_color(policy), label=policy_label(policy))
            for i, v in enumerate(vals):
                if v:
                    ax.errorbar(x[i], yy[i], yerr=[[yy[i]-v["wilson95"][0]], [v["wilson95"][1]-yy[i]]], fmt="none", ecolor="#333", lw=.5)
                elif policy.startswith("qaoa_"):
                    bars[i].set_facecolor("none"); bars[i].set_hatch("///"); bars[i].set_edgecolor(policy_color(policy))
                    ax.text(x[i], .02, "BLOCKED", rotation=90, fontsize=5, ha="center")
        ax.set(xticks=range(5), xticklabels=LEVELS, ylim=(0, 1.08), xlabel="Cấp", title="Bẫy" if trap else "Không bẫy")
    axes[0].set_ylabel("Tỉ lệ tối ưu")
    axes[1].legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8)
    fig.suptitle("Tỉ lệ tối ưu theo cấp và chính sách; Wilson 95%")
    finish(fig, "optimal_rate")

    # 2. Win/tie/loss against deterministic heuristics.
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, trap in zip(axes, (True, False)):
        entries = [x for x in summary["comparisons"] if x["trap"] == str(trap)]
        for i, item in enumerate(entries):
            bottom = 0
            for key, color in (("win", "#2E7D32"), ("tie", "#9AA0A6"), ("loss", "#B24B3A")):
                value = item[key] / item["runs"]
                ax.bar(i, value, bottom=bottom, color=color, label={"win":"Thắng","tie":"Hòa","loss":"Thua"}[key] if i == 0 else None)
                bottom += value
        ax.set(xticks=range(len(entries)), xticklabels=[f"{x['level']} {x['policy'].removeprefix('qaoa_')}\nvs {x['vs']}" for x in entries], ylim=(0,1), title="Bẫy" if trap else "Không bẫy")
        ax.tick_params(axis="x", labelrotation=70, labelsize=7)
    axes[0].set_ylabel("Tỉ lệ lượt chạy")
    axes[1].legend()
    finish(fig, "win_tie_loss")

    # 3. Gap ECDF with a separate infeasible mass.
    fig, (ax, mass) = plt.subplots(1, 2, figsize=(12, 4), gridspec_kw={"width_ratios":[3,1]})
    for policy in order:
        rows = config_rows(df, policy, "2" if policy.startswith("qaoa_") else "", LEVELS[:3])
        numeric = pd.to_numeric(rows.loc[rows.feasible == "True", "gap"]).sort_values().to_numpy()
        if len(numeric):
            ax.step(numeric, np.arange(1,len(numeric)+1)/len(rows), where="post", color=policy_color(policy), label=policy_label(policy))
        mass.bar(policy_label(policy), (rows.feasible != "True").mean(), color=policy_color(policy))
    ax.set(xlabel="Gap (host)", ylabel="Phần tích lũy trên mọi lượt", ylim=(0,1), title="Gap khả thi")
    mass.set(ylabel="Tỉ lệ không khả thi", title="Không khả thi", ylim=(0,1))
    mass.tick_params(axis="x", labelrotation=80, labelsize=7)
    ax.legend(fontsize=7)
    finish(fig, "gap_ecdf")

    # 4. Feasibility by level.
    fig, ax = plt.subplots(figsize=(12, 5))
    for j, policy in enumerate(order):
        vals = [rate(rows_for(policy, level), "feasible") for level in LEVELS]
        bars = ax.bar(np.arange(5)+(j-(len(order)-1)/2)*.083, [v["rate"] if v else 0 for v in vals], .078, color=policy_color(policy), label=policy_label(policy))
        for i, v in enumerate(vals):
            if v is None and policy.startswith("qaoa_"):
                bars[i].set_facecolor("none"); bars[i].set_hatch("///"); bars[i].set_edgecolor(policy_color(policy))
                ax.text(bars[i].get_x(), .02, "BLOCKED", rotation=90, fontsize=5)
    ax.set(xticks=range(5), xticklabels=LEVELS, ylim=(0,1.08), ylabel="Tỉ lệ khả thi", title="Khả thi theo cấp")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01,1), fontsize=8)
    finish(fig, "feasibility")

    # 5. Amplification; feasible baseline claim checked from all completed rows.
    fig, axes = plt.subplots(1, 2, figsize=(18, 5))
    for ax, col in zip(axes, ("amplification_vs_uniform", "amplification_vs_uniform_feasible")):
        groups = []
        labels = []
        colors = []
        for level in LEVELS[:3]:
            for policy in ("qaoa_standard_x", "qaoa_valid_dw"):
                for p in ("1","2","3"):
                    rr = raw_q[(raw_q.level == level)&(raw_q.policy == policy)&(raw_q.p == p)&(raw_q.status == "done")]
                    groups.append(pd.to_numeric(rr[col]).to_numpy())
                    labels.append(f"{level} {'DW' if policy == 'qaoa_valid_dw' else 'X'} p{p}")
                    colors.append(policy_color(policy))
        ax.boxplot(groups, showfliers=False)
        for i, (values, color) in enumerate(zip(groups,colors), 1):
            ax.scatter(np.full(len(values), i), values, s=3, alpha=.12, color=color)
        title = "So với lấy mẫu đều trên mã" if col == "amplification_vs_uniform" else "So với lấy mẫu đều trong nghiệm khả thi"
        ax.set(xticks=range(1,19), xticklabels=labels, yscale="log", ylabel="Hệ số khuếch đại", title=title)
        ax.tick_params(axis="x", labelrotation=60, labelsize=7)
    axes[1].text(.02,.98, "Không đồng nhất 1,0 trên mọi lượt" if not summary["uniform_feasible_all_one"] else "Mọi lượt = 1,0", transform=axes[1].transAxes, va="top", fontsize=8)
    finish(fig, "amplification")

    # 6. Depth study on the fixed twelve candidates.
    fig, axes = plt.subplots(1, 2, figsize=(10,4))
    for ax, (key, title) in zip(axes, (("optimal","Tỉ lệ tối ưu"),("mean_p_opt","P_opt trung bình"))):
        for j, policy in enumerate(("qaoa_standard_x","qaoa_valid_dw")):
            vals = [next(x for x in summary["depth_candidates"]["rates"] if x["policy"]==policy and x["p"]==str(p)) for p in (1,2,3)]
            ax.bar(np.arange(3)+(j-.5)*.35, [v[key]["rate"] if key=="optimal" else v[key] for v in vals], .34, color=policy_color(policy), label=policy_label(policy))
        ax.set(xticks=range(3), xticklabels=["p=1","p=2","p=3"], ylim=(0,1.05), ylabel=title, title=title)
    axes[1].legend(fontsize=8)
    finish(fig, "depth")

    # 7. Solve-time Pareto, with training time kept separate.
    fig, ax = plt.subplots(figsize=(10,5))
    for policy in order:
        rows = config_rows(df, policy, "2" if policy.startswith("qaoa_") else "", LEVELS[:3])
        case_time = pd.to_numeric(rows.time_s).groupby(rows.instance_id).median()
        rr = rate(rows)
        if rr and case_time.median() > 0:
            ax.scatter(case_time.median(), rr["rate"], color=policy_color(policy), s=60)
            ax.annotate(policy_label(policy), (case_time.median(), rr["rate"]), fontsize=7)
    for item in summary["rl_training"]:
        rr = next(x for x in summary["fair_l0_l2"] if x["policy"] == item["agent"])
        ax.scatter(item["train_seconds"], rr["optimal"]["rate"], facecolors="none", edgecolors=policy_color(item["agent"]), s=70)
    ax.set(xscale="log", ylim=(0,1.05), xlabel="Thời gian giải trung vị mỗi bài (s); vòng rỗng: huấn luyện (s)", ylabel="Tỉ lệ tối ưu", title="Chất lượng và thời gian L0–L2")
    finish(fig, "pareto")

    # 8. Same color scale, infeasible separately in cell annotation.
    fig, axes = plt.subplots(1, 2, figsize=(10,4), sharey=True)
    matrices = []
    counts = []
    for policy in ("BFD", "qaoa_valid_dw"):
        matrix, bad = np.zeros((3,2)), np.zeros((3,2), dtype=int)
        for i, rho in enumerate(("0.6","0.75","0.9")):
            for j, corr in enumerate(("pos","anti")):
                rows = config_rows(df, policy, "2" if policy.startswith("qaoa_") else "", LEVELS[:3])
                rows = rows[(rows.rho_target == rho)&(rows.correlation == corr)]
                matrix[i,j] = pd.to_numeric(rows.loc[rows.feasible == "True", "gap"]).mean()
                bad[i,j] = (rows.feasible != "True").sum()
        matrices.append(matrix); counts.append(bad)
    vmax = max(float(np.nanmax(m)) for m in matrices)
    for ax, policy, matrix, bad in zip(axes, ("BFD","qaoa_valid_dw"), matrices, counts):
        im = ax.imshow(matrix, vmin=0, vmax=max(vmax,1), cmap="Oranges", aspect="auto")
        ax.set(xticks=range(2), xticklabels=["Cùng chiều","Ngược chiều"], yticks=range(3), yticklabels=["0,60","0,75","0,90"], title=policy_label(policy), xlabel="Tương quan")
        for i in range(3):
            for j in range(2):
                ax.text(j,i,f"{matrix[i,j]:.2f}\n{bad[i,j]} không khả thi",ha="center",va="center",fontsize=8)
    axes[0].set_ylabel("ρ mục tiêu")
    fig.colorbar(im, ax=axes, label="Gap trung bình, lượt khả thi")
    finish(fig, "difficulty_heatmap")
    return [folder / f"{stem}.{ext}" for stem in ("optimal_rate","win_tie_loss","gap_ecdf","feasibility","amplification","depth","pareto","difficulty_heatmap") for ext in ("png","svg")]


def build(base=BASE, figures=FIGURES, now=None):
    qpath, rpath = base / "n33_qaoa/results.csv", base / "n33b_rl/results.csv"
    qmanifest = json.loads((base / "n33_qaoa/manifest.json").read_text(encoding="utf-8"))
    if digest(qpath) != qmanifest["files_sha256"]["results.csv"]:
        raise ValueError("N33 results.csv SHA256 differs from manifest")
    rmanifest = base / "n33b_rl/manifest.json"
    if rmanifest.exists():
        expected = json.loads(rmanifest.read_text(encoding="utf-8"))["files_sha256"]["results.csv"]
        if digest(rpath) != expected:
            raise ValueError("N33b results.csv SHA256 differs from manifest")
    n34_path = max((base / "n34_tractability").glob("run_*/summary.json"))
    n34_csv = n34_path.with_name("results.csv")
    rl_paths = sorted((base / "n33b_rl").glob("*_s*.json"))
    inputs = [qpath, rpath, base / "n33_qaoa/manifest.json", base / "n33_qaoa/protocol.json",
              base / "n33_qaoa/summary.json", base / "n33b_rl/protocol.json", n34_path, n34_csv,
              ROOT / "data/benchmarks/nt409_hard_v1/labels.json", ROOT / "N30_VALIDATION.md", *rl_paths]
    if rmanifest.exists():
        inputs.append(rmanifest)
    hashes = {str(path.relative_to(ROOT)).replace("\\","/"): digest(path) for path in inputs}
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%S%fZ")
    run = base / "comparison" / f"run_{stamp}"
    if run.exists() or figures.exists():
        raise FileExistsError(run if run.exists() else figures)
    raw_q, raw_r = read_csv(qpath), read_csv(rpath)
    df = normalized(raw_q, raw_r)
    qprotocol = json.loads((base / "n33_qaoa/protocol.json").read_text(encoding="utf-8"))
    rprotocol = json.loads((base / "n33b_rl/protocol.json").read_text(encoding="utf-8"))
    changed = [name for name, expected in qprotocol["source_sha256"].items()
               if digest(ROOT / name.replace("\\", "/")) != expected]
    if changed:
        raise ValueError(f"Frozen N33 source hashes changed: {changed}")
    rl_runs = []
    for path in rl_paths:
        item = json.loads(path.read_text(encoding="utf-8"))
        agent, seed = path.stem.rsplit("_s",1)
        rl_runs.append({"agent":agent,"seed":int(seed),"train_seconds":item["train_seconds"],"peak_rss_mb":item["peak_rss_mb"],"steps":item["step"]})
    n34 = {"answer":json.loads(n34_path.read_text(encoding="utf-8")), "measurements":list(csv.DictReader(n34_csv.open(encoding="utf-8",newline="")))}
    summary = make_summary(df, raw_q, rl_runs, n34)
    summary["protocol"] = {"qaoa_matrix_runs":len(qprotocol["matrix"]), "qaoa_seeds":qprotocol["seeds"],
                           "qaoa_shots":qprotocol["shots"], "qaoa_maxiter":qprotocol["maxiter"],
                           "qaoa_blocked_levels":qprotocol["blocked_levels"],
                           "rl_train_count":rprotocol["train_count"], "rl_train_seed_range":rprotocol["train_seed_range"],
                           "rl_train_steps":rprotocol["train_steps"], "rl_seeds":rprotocol["seeds"]}
    summary["frozen_source_audit"] = {"unchanged":len(qprotocol["source_sha256"]),
                                       "added_after_freeze":"experiments/hard/tractability.py"}
    run.mkdir(parents=True)
    df.to_csv(run / "combined.csv", index=False)
    (run / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (run / "manifest.json").write_text(json.dumps({"input_sha256":hashes,"output_sha256":{name:digest(run/name) for name in ("combined.csv","summary.json")},"n33b_results_manifest":rmanifest.exists()}, indent=2)+"\n",encoding="utf-8")
    files = plot_all(df, raw_q, summary, figures, run)
    (figures / "figure_manifest.json").write_text(json.dumps({"script":"experiments/hard_report.py", "input_sha256":hashes,
       "n_cases":int(df.instance_id.nunique()),"n_seeds":{"qaoa":5,"rl":3,"random_samples_per_case":100},
       "n_failed":int(df.status.isin(("failed", "error")).sum()),
       "n_infeasible":int((df.feasible == "False").sum()),
       "n_blocked":int((df.status == "BLOCKED").sum()),
       "files_sha256":{p.name:digest(p) for p in files}},indent=2)+"\n",encoding="utf-8")
    return run


if __name__ == "__main__":
    print(build())
