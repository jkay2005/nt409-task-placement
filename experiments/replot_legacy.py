"""Restyle N27–N30 figures using committed, frozen results only."""

import argparse
import ast
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from experiments.hard_figures import apply_style, footer, policy_color, policy_label, save, wilson


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/reference_results"
CASES = ("a3_dev_n5", "v5x3_1", "v5x3_2", "v5x3_3")
STRATA = (("2_tight", "2 host, chặt"), ("2_loose", "2 host, lỏng"),
          ("3_tight", "3 host, chặt"), ("3_loose", "3 host, lỏng"))
RL = ("linear_q", "dqn", "ppo")
QUANTUM = ("qaoa_standard_x", "qaoa_valid_x", "qaoa_valid_dw")


class Frozen:
    def __init__(self):
        self.hashes = {}

    def read(self, path):
        path = Path(path).resolve()
        if not path.is_relative_to(DATA.resolve()):
            raise ValueError(f"Input outside frozen results: {path}")
        raw = path.read_bytes()
        rel = path.relative_to(ROOT).as_posix()
        self.hashes[rel] = hashlib.sha256(raw).hexdigest()
        return raw.decode("utf-8-sig")

    def json(self, path):
        return json.loads(self.read(path))

    def csv(self, path):
        return list(csv.DictReader(self.read(path).splitlines()))

    def active(self, phase, pointer):
        path = self.json(DATA / phase / pointer)["relative_folder"]
        folder = (ROOT / path).resolve()
        if not folder.is_relative_to(DATA.resolve()):
            raise ValueError("Active pointer outside frozen results")
        return folder


def _figure(out, manifest, frozen, name, draw):
    before = set(frozen.hashes)
    fig = draw()
    save(fig, out / name)
    manifest[name] = {
        "files": [name + ".svg", name + ".png"],
        "inputs": [{"path": p, "sha256": frozen.hashes[p]}
                   for p in sorted(set(frozen.hashes) - before)],
        "script": "experiments/replot_legacy.py",
        "git_commit": manifest["_commit"],
    }


def heldout(rows):
    policies = ("random", "FirstFit", "BFD", *RL, "MILP")
    by_name = {r["method"]: r for r in rows}
    fig, (a, b) = plt.subplots(1, 2, figsize=(12.5, 4.8),
                               gridspec_kw={"width_ratios": [1, 1.5]})
    width = 0.8 / len(policies)
    for i, key in enumerate(policies):
        members = [by_name[f"{key}_s{s}"] for s in range(70, 75)] if key in RL else [by_name[key]]
        rates = [float(r["optimal_count"]) / 80 * 100 for r in members]
        mean = sum(rates) / len(rates)
        a.bar(i, mean, color=policy_color(key), width=0.7, zorder=2)
        if len(members) == 1 and key != "random":
            lo, hi = wilson(int(float(members[0]["optimal_count"])), 80)
            a.errorbar(i, mean, yerr=[[mean - lo * 100], [hi * 100 - mean]],
                       color="#333", capsize=3, lw=1, zorder=3)
        if key in RL:
            a.scatter([i] * 5, rates, s=14, color="white", edgecolor="#222", zorder=4)
        a.text(i, max(rates) + 3, f"{mean:.0f}%", ha="center", fontsize=8)
        counts = [ast.literal_eval(r["strata"].replace("np.float64(", "").replace(")", ""))
                  for r in members]
        xs = [j + (i - 3) * width for j in range(4)]
        vals = [sum(float(c[s]) for c in counts) / len(counts) / 20 * 100 for s, _ in STRATA]
        b.bar(xs, vals, width=width, color=policy_color(key), label=policy_label(key), zorder=2)
    a.set_xticks(range(7), [policy_label(k) for k in policies], rotation=30, ha="right")
    a.set_ylim(0, 112)
    a.set_ylabel("Tỉ lệ đạt tối ưu (%)")
    a.set_title("A. Tổng thể (n=80)")
    b.set_xticks(range(4), [s[1] for s in STRATA])
    b.set_ylim(0, 110)
    b.set_ylabel("Tỉ lệ đạt tối ưu (%)")
    b.set_title("B. Theo nhóm độ khó (n=20/nhóm)")
    for ax in (a, b):
        ax.grid(axis="y", alpha=0.25, zorder=0)
    b.legend(ncol=4, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15))
    fig.suptitle("So sánh held-out: 5 task × 3 host", x=0.01, ha="left", fontweight="bold")
    footer(fig, "RL: trung bình 5 seed; chấm trắng: từng seed. Thanh lỗi: Wilson 95%. Nguồn: N30 heldout_comparison.csv (frozen).")
    fig.tight_layout()
    return fig


def three_families(rows):
    def get(case, key):
        return [r for r in rows if r["case"] == case and
                (r["method"] == key or r["method"].startswith(key + "_s"))]
    decid = ("FirstFit", "BFD", *RL, "MILP")
    sample = ("uniform_encoded", *QUANTUM, "random")
    grid, labels = [], []
    for case in CASES:
        line, words = [], []
        for key in decid:
            rs = get(case, key)
            hits = sum(r["optimal"] == "True" for r in rs)
            line.append(hits / len(rs))
            words.append(f"{hits}/{len(rs)}" if len(rs) > 1 else
                         "tối ưu" if hits else "không xếp được" if rs[0]["status"] == "no_placement_found"
                         else f"{rs[0]['objective']} host")
        grid.append(line)
        labels.append(words)
    fig, (a, b) = plt.subplots(1, 2, figsize=(13.5, 5.2),
                               gridspec_kw={"width_ratios": [1, 1.25]})
    cmap = LinearSegmentedColormap.from_list("hit", ["#F4C7C3", "#FFF3C4", "#B7E1B0"])
    a.imshow(grid, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i, line in enumerate(labels):
        for j, word in enumerate(line):
            a.text(j, i, word, ha="center", va="center", fontsize=8,
                   fontweight="bold" if grid[i][j] == 1 else "normal")
    a.set_xticks(range(6), [policy_label(k) for k in decid], rotation=25, ha="right")
    a.set_yticks(range(4), CASES)
    a.tick_params(length=0)
    for spine in a.spines.values():
        spine.set_visible(False)
    a.axvline(1.5, color="white", lw=4)
    a.axvline(4.5, color="white", lw=4)
    a.set_title("A. Quyết định có đạt tối ưu? (n=4 case)")
    width = 0.8 / len(sample)
    for i, key in enumerate(sample):
        source = key + "_p2" if key.startswith("qaoa_") else key
        vals = [float(get(case, source)[0]["p_opt"]) * 100 for case in CASES]
        xs = [j + (i - 2) * width for j in range(4)]
        b.bar(xs, vals, width=width, color=policy_color(key), label=policy_label(key))
    b.set_yscale("log")
    b.set_ylim(0.005, 150)
    b.set_xticks(range(4), CASES)
    b.set_ylabel("P(một mẫu đạt tối ưu) (%) — log")
    b.set_title("B. Xác suất đo trúng tối ưu (n=4 case)")
    b.grid(axis="y", alpha=0.25, which="both")
    b.legend(ncol=3, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15))
    fig.suptitle("Heuristic, RL và QAOA trên cùng bốn bài 5 × 3", x=0.01, ha="left", fontweight="bold")
    footer(fig, "RL: tỷ lệ seed đạt tối ưu (n=5). QAOA: p=2, xác suất một mẫu. Random có mask khác không gian mã hóa. Nguồn: N30 frozen_comparison.csv.")
    fig.tight_layout()
    return fig


def learning(runs):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for key in RL:
        curves = [r["curve"] for r in runs if r["agent"] == key]
        steps = [p["step"] for p in curves[0]]
        mean = [sum(c[i]["optimal_rate"] for c in curves) / len(curves) * 100 for i in range(len(steps))]
        ax.plot(steps, mean, color=policy_color(key), label=policy_label(key), lw=2)
        for curve in curves:
            ax.plot(steps, [p["optimal_rate"] * 100 for p in curve], color=policy_color(key), alpha=0.12)
    ax.set(xlabel="Bước huấn luyện", ylabel="Tỉ lệ đạt tối ưu (%)", title="Đường học RL trên tập tune (n=80, 5 seed/thuật toán)")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False)
    footer(fig, "Đường đậm: trung bình 5 seed; đường mờ: từng seed. Nguồn: N30 official/runs/*.json (frozen).")
    fig.tight_layout()
    return fig


def timing(training, results):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4))
    train = training["runs"]
    inference = results["timing"]["inference_seconds"]
    for i, key in enumerate(RL):
        values = [r["train_seconds"] / 60 for r in train if r["agent"] == key]
        a.bar(i, sum(values) / len(values), color=policy_color(key))
        a.scatter([i] * len(values), values, color="white", edgecolor="#222", s=15, zorder=3)
        samples = [v * 1000 for case in inference.values() for name, v in case.items() if name.startswith(key + "_s")]
        b.bar(i, sum(samples) / len(samples), color=policy_color(key))
    for ax in (a, b):
        ax.set_xticks(range(3), [policy_label(k) for k in RL])
        ax.grid(axis="y", alpha=0.25)
    a.set(ylabel="Thời gian huấn luyện (phút)", title="Huấn luyện (n=5 seed/thuật toán)")
    b.set(ylabel="Suy luận mỗi case (ms)", title="Suy luận (n=20 lượt/thuật toán)")
    fig.suptitle("Chi phí RL 5 × 3", x=0.01, ha="left", fontweight="bold")
    footer(fig, "Đo trên 4 tiến trình song song; suy luận gồm 4 case × 5 seed. Nguồn: N30 training.json, results.json.")
    fig.tight_layout()
    return fig


def qaoa_metrics(rows):
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.3))
    width = 0.75 / 3
    for i, key in enumerate(QUANTUM):
        variant = key.removeprefix("qaoa_")
        selected = {r["instance_id"]: r for r in rows if r["variant"] == variant}
        xs = [j + (i - 1) * width for j in range(4)]
        for ax, field in ((a, "p_valid"), (b, "p_opt")):
            values = [float(selected[c][field]) * 100 for c in CASES]
            ax.bar(xs, values, width,
                   color=policy_color(key), label=policy_label(key))
            for x, value in zip(xs, values):
                ax.annotate(f"{value:.2g}%", (x, value), xytext=(0, 3),
                            textcoords="offset points", ha="center", va="bottom",
                            rotation=90, fontsize=7)
    for ax in (a, b):
        ax.set_xticks(range(4), CASES)
        ax.set_ylabel("Xác suất một mẫu (%)")
        ax.grid(axis="y", alpha=0.25)
    a.set_title("Nghiệm hợp lệ (n=4 case)")
    b.set_title("Nghiệm tối ưu (n=4 case)")
    b.legend(ncol=3, fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15))
    fig.suptitle("Ba biến thể QAOA, độ sâu p=2", x=0.01, ha="left", fontweight="bold")
    footer(fig, "N27: case dev; N28: 3 case validation. Nguồn: N29 quantum_comparison.csv (frozen).")
    fig.tight_layout()
    return fig


def classical(rows):
    fig, ax = plt.subplots(figsize=(8, 4))
    methods = ("FirstFit", "BFD", "MILP")
    width = 0.75 / 3
    for i, key in enumerate(methods):
        selected = {r["instance_id"]: r for r in rows if r["algorithm"] == key}
        xs = [j + (i - 1) * width for j in range(4)]
        values = [float(selected[c]["oracle_objective_gap"] or 0) for c in CASES]
        ax.bar(xs, values, width,
               color=policy_color(key), label=policy_label(key))
        for x, case, value in zip(xs, CASES, values):
            if value == 0:
                ax.scatter(x, 0, marker="_", s=100, linewidths=3,
                           color=policy_color(key), zorder=3)
            label = "+1 host" if value == 1 else "0" if selected[case]["oracle_objective_gap"] else "không xếp được"
            ax.annotate(label, (x, value), xytext=(0, 4), textcoords="offset points",
                        rotation=90, ha="center", va="bottom", fontsize=7)
    ax.set_xticks(range(4), CASES)
    ax.set(ylabel="Chênh lệch so với tối ưu (host)", title="Kết quả classical trên 4 bài 5 × 3 (n=4 case)")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    ax.set_ylim(0, 1.4)
    footer(fig, "Chênh lệch 0 = đúng số host tối thiểu; MILP có chứng nhận. Nguồn: N29 classical_comparison.csv (frozen).")
    fig.tight_layout()
    return fig


def tuning(data):
    fig, ax = plt.subplots(figsize=(8, 4))
    for i, key in enumerate(RL):
        runs = [r for r in data["runs"] if r["agent"] == key and r["seed"] == 70]
        by_config = {r["config_index"]: r["curve"][-1]["optimal_rate"] * 100 for r in runs}
        ax.plot(sorted(by_config), [by_config[j] for j in sorted(by_config)], "o-",
                color=policy_color(key), label=policy_label(key))
    ax.set(xlabel="Chỉ số cấu hình", ylabel="Tỉ lệ đạt tối ưu (%)",
           title="Sàng lọc cấu hình RL (n=80 tune, seed 70)")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False)
    footer(fig, "Chỉ so sánh stage 1 cùng seed 70; không suy ra độ ổn định giữa seed. Nguồn: N30 tuning.json (frozen).")
    fig.tight_layout()
    return fig


def pilot(data):
    fig, ax = plt.subplots(figsize=(8, 4))
    for key in RL:
        points = data["agents"][key]["evaluations"]
        ax.plot([p["step"] for p in points], [p["optimal_rate"] * 100 for p in points],
                color=policy_color(key), label=policy_label(key))
    ax.axhline(data["baselines"]["FirstFit"]["optimal_rate"] * 100,
               color=policy_color("FirstFit"), linestyle="--", label=policy_label("FirstFit"))
    ax.set(xlabel="Bước huấn luyện", ylabel="Tỉ lệ đạt tối ưu (%)",
           title="Chạy thử RL trên tập tune (n=80, 1 seed)")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False)
    footer(fig, "Chỉ một seed; thời gian pilot gồm cả chấm điểm. Nguồn: N30 pilot.json (frozen).")
    fig.tight_layout()
    return fig


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "figures/legacy_restyled")
    args = parser.parse_args(argv)
    out = args.output.resolve()
    if out.is_relative_to(DATA.resolve()):
        parser.error("Output cannot be inside data/reference_results")
    apply_style()
    frozen = Frozen()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    manifest = {"_commit": commit}
    rl = DATA / "phase6_rl5x3"
    n29 = frozen.active("phase5_classical_validation", "N29_ACTIVE.json")
    _figure(out, manifest, frozen, "heldout", lambda: heldout(frozen.csv(rl / "evaluation/heldout_comparison.csv")))
    _figure(out, manifest, frozen, "three_families", lambda: three_families(frozen.csv(rl / "evaluation/frozen_comparison.csv")))
    def learning_input():
        runs = [frozen.json(p) for p in sorted((rl / "official/runs").glob("*.json"))]
        return learning(runs)
    _figure(out, manifest, frozen, "learning", learning_input)
    _figure(out, manifest, frozen, "rl_time", lambda: timing(frozen.json(rl / "official/training.json"),
                                                               frozen.json(rl / "evaluation/results.json")))
    _figure(out, manifest, frozen, "qaoa_variants", lambda: qaoa_metrics(frozen.csv(n29 / "quantum_comparison.csv")))
    _figure(out, manifest, frozen, "classical", lambda: classical(frozen.csv(n29 / "classical_comparison.csv")))
    _figure(out, manifest, frozen, "tuning", lambda: tuning(frozen.json(rl / "tuning/tuning.json")))
    _figure(out, manifest, frozen, "pilot", lambda: pilot(frozen.json(rl / "pilot/pilot.json")))
    for name, phase, pointer in (("qaoa_variants", "phase5_classical_validation", "N29_ACTIVE.json"),
                                 ("classical", "phase5_classical_validation", "N29_ACTIVE.json")):
        path = (DATA / phase / pointer).relative_to(ROOT).as_posix()
        manifest[name]["inputs"].insert(0, {"path": path, "sha256": frozen.hashes[path]})
    manifest["NOT_AVAILABLE"] = [
        "N27–N30 hardware timing or quantum advantage: no calibrated hardware log",
        "N30 pilot training-only time: pilot.json includes evaluation time",
    ]
    manifest["inputs"] = [{"path": p, "sha256": h} for p, h in sorted(frozen.hashes.items())]
    manifest["script"] = "experiments/replot_legacy.py"
    manifest["git_commit"] = commit
    del manifest["_commit"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "figure_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len([k for k in manifest if isinstance(manifest[k], dict) and 'files' in manifest[k]])} figures to {out}")


if __name__ == "__main__":
    main()
