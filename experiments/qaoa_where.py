"""Paired N33c breakdown from frozen comparison and sampling results."""

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np

from experiments.hard_figures import apply_style, footer, policy_color, save


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/reference_results/phase7_hard"
FIGURES = ROOT / "figures/n33c"
LEVELS = ("L0", "L1", "L2")
GROUPS = (("level",), ("level", "trap"), ("rho_target",), ("correlation",),
          ("level", "rho_target"), ("rho_target", "correlation"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def source_csv(area, name, manifest_key):
    paths = list((BASE / area).glob(f"run_*/{name}"))
    if len(paths) != 1:
        raise ValueError(f"Expected one {area}/{name}; found {len(paths)}")
    path = paths[0]
    manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))
    expected = manifest[manifest_key][name if manifest_key == "output_sha256" else path.relative_to(ROOT).as_posix()]
    actual = digest(path)
    if actual != expected:
        raise ValueError(f"SHA256 mismatch: {path}")
    return path, actual


def case_rows(combined, sampling):
    """Match draft means: QAOA and RL per seed, then one value per case."""
    rates = {}
    for row in combined:
        if row["level"] not in LEVELS:
            continue
        policy = row["policy"]
        if policy not in ("qaoa_valid_dw", "FirstFit", "BFD", "dqn", "ppo"):
            continue
        if policy == "qaoa_valid_dw" and row["p"] != "2":
            continue
        rates.setdefault((row["instance_id"], policy), []).append(float(row["optimal"] == "True"))
    means = {key: sum(values) / len(values) for key, values in rates.items()}
    cases = {}
    for row in sampling:
        if row["K"] != "1024" or row["level"] not in LEVELS:
            continue
        name = row["instance_id"]
        if name in cases:
            continue
        q, ff, bfd, dqn, ppo = (means[(name, policy)] for policy in
                                 ("qaoa_valid_dw", "FirstFit", "BFD", "dqn", "ppo"))
        cases[name] = {"instance_id": name, "level": row["level"],
                       "rho_target": row["rho_target"], "correlation": row["correlation"],
                       "trap": row["trap"], "qaoa": q, "ff": ff, "bfd": bfd,
                       "best_ffbfd": max(ff, bfd), "rl": max(dqn, ppo)}
    for row in sampling:
        if row["policy"] == "sample_valid_dw" and row["K"] == "1024" and row["instance_id"] in cases:
            cases[row["instance_id"]]["p0"] = float(row["p_opt_decision"])
    result = sorted(cases.values(), key=lambda row: row["instance_id"])
    for row in result:
        row["vs_classic"] = row["qaoa"] - row["best_ffbfd"]
        row["vs_p0"] = row["qaoa"] - row["p0"]
        row["vs_ff"] = row["qaoa"] - row["ff"]
    return result


def grouped(rows):
    output = {}
    metrics = ("qaoa", "ff", "bfd", "best_ffbfd", "rl", "p0",
               "vs_classic", "vs_p0", "vs_ff")
    for keys in GROUPS:
        buckets = {}
        for row in rows:
            buckets.setdefault(tuple(row[key] for key in keys), []).append(row)
        records = []
        for values, cases in sorted(buckets.items()):
            record = dict(zip(keys, values))
            record["n_cases"] = len(cases)
            record.update({key + ("_points" if key.startswith("vs_") else "_pct"):
                           100 * sum(row[key] for row in cases) / len(cases) for key in metrics})
            for label, diff in (("classic", "vs_classic"), ("p0", "vs_p0")):
                record.update({f"{label}_{sign}": sum((row[diff] > 1e-9) if sign == "higher"
                                                       else (row[diff] < -1e-9) if sign == "lower"
                                                       else abs(row[diff]) <= 1e-9 for row in cases)
                               for sign in ("higher", "equal", "lower")})
            records.append(record)
        output["_x_".join(keys)] = records
    return output


def plot(groups, stem, source):
    apply_style()
    fig, axes = plt.subplots(1, 3, figsize=(16, 5), gridspec_kw={"width_ratios": [1, 1, 1.35]})
    grid = groups["rho_target_x_correlation"]
    rhos = sorted({r["rho_target"] for r in grid}, key=float)
    correlations = sorted({r["correlation"] for r in grid})
    for ax, field, title in zip(axes[:2], ("vs_classic_points", "vs_p0_points"),
                                ("A — QAOA trừ FF/BFD tốt nhất", "B — QAOA trừ p=0")):
        data = np.array([[next(r[field] for r in grid if r["rho_target"] == rho and r["correlation"] == corr)
                          for corr in correlations] for rho in rhos])
        limit = max(1, np.abs(data).max())
        image = ax.imshow(data, cmap="PuOr", norm=TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit), aspect="auto")
        for i, rho in enumerate(rhos):
            for j, corr in enumerate(correlations):
                n = next(r["n_cases"] for r in grid if r["rho_target"] == rho and r["correlation"] == corr)
                ax.text(j, i, f"{data[i, j]:+.1f}\nn={n}", ha="center", va="center", fontsize=9,
                        color="white" if abs(data[i, j]) > .5 * limit else "black")
        ax.set(xticks=range(len(correlations)), xticklabels=correlations,
               yticks=range(len(rhos)), yticklabels=rhos, xlabel="Tương quan CPU/RAM",
               ylabel="ρ mục tiêu", title=title)
        fig.colorbar(image, ax=ax, shrink=.7, label="Điểm phần trăm")
    ax = axes[2]
    records = groups["level_x_rho_target"]
    x = np.arange(len(rhos))
    for i, level in enumerate(LEVELS):
        values = [next(r["vs_p0_points"] for r in records if r["level"] == level and r["rho_target"] == rho)
                  for rho in rhos]
        ax.bar(x + (i - 1) * .24, values, .24, label=level,
               color=("#B9A9D0", policy_color("qaoa_valid_dw"), "#2F6DB5")[i])
    ax.axhline(0, color="#555", linewidth=.8)
    ax.set(xticks=x, xticklabels=rhos, xlabel="ρ mục tiêu", ylabel="Điểm phần trăm",
           title="C — QAOA trừ p=0 theo cấp và ρ")
    ax.legend(title="Cấp")
    footer(fig, f"Nguồn: {source}; 72 bài L0–L2; K=1024. Bẫy chỉ biết sau MILP.")
    fig.tight_layout()
    save(fig, stem)


def main():
    comparison, comparison_hash = source_csv("comparison", "combined.csv", "output_sha256")
    sampling, sampling_hash = source_csv("n33c_sampling_baseline", "results.csv", "files_sha256")
    with comparison.open(newline="", encoding="utf-8") as file:
        combined = list(csv.DictReader(file))
    with sampling.open(newline="", encoding="utf-8") as file:
        sampled = list(csv.DictReader(file))
    rows = case_rows(combined, sampled)
    if len(rows) != 72 or any(sum(r["level"] == level for r in rows) != 24 for level in LEVELS):
        raise ValueError("Expected 72 cases, 24 per level")
    groups = grouped(rows)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = BASE / "n33c_sampling_baseline" / f"where_{stamp}"
    stem = FIGURES / "where_qaoa_helps"
    figures = [stem.with_suffix(suffix) for suffix in (".png", ".svg")]
    if folder.exists() or any(path.exists() for path in figures):
        raise FileExistsError(folder if folder.exists() else stem)
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "where.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(folder / "groups.json", {"note": "Bẫy chỉ biết sau MILP, không dùng để chọn phương pháp; ρ và tương quan biết từ đầu vào.",
                                        "groups": groups})
    plot(groups, stem, f"comparison/{comparison.parent.name}/combined.csv; n33c/{sampling.parent.name}/results.csv")
    figure_manifest = FIGURES / "figure_manifest.json"
    current = json.loads(figure_manifest.read_text(encoding="utf-8"))
    current["files_sha256"].update({path.name: digest(path) for path in figures})
    write_json(figure_manifest, current)
    write_json(folder / "manifest.json", {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "input_sha256": {comparison.relative_to(ROOT).as_posix(): comparison_hash,
                         sampling.relative_to(ROOT).as_posix(): sampling_hash},
        "files_sha256": {path.relative_to(ROOT).as_posix(): digest(path) for path in
                         (folder / "where.csv", folder / "groups.json", *figures)},
    })
    print(folder)


if __name__ == "__main__":
    main()
