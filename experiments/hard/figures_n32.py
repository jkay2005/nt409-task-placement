"""N32 figures from the frozen exact test table."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from experiments.hard_figures import ENCODING_COLORS, apply_style, footer, save


ROOT = Path(__file__).resolve().parents[2]


def build(run, folder):
    if folder.exists():
        raise FileExistsError(folder)
    folder.mkdir(parents=True)
    with (run / "results.csv").open(encoding="utf-8", newline="") as inp:
        rows = list(csv.DictReader(inp))
    apply_style()
    levels = [f"L{i}" for i in range(5)]
    fig, ax = plt.subplots(figsize=(10, 4))
    for j, encoding in enumerate(ENCODING_COLORS):
        values = [int(next(r["qubits"] for r in rows if r["level"] == level and r["encoding"] == encoding)) for level in levels]
        bars = ax.bar(np.arange(5) + (j - 1) * .26, values, .25, color=ENCODING_COLORS[encoding], label=encoding)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 1, str(value) + ("\nBLOCKED" if value > 27 else ""), ha="center", fontsize=7)
    ax.axhline(27, color="red", ls="--", label="27 qubit")
    ax.set(xticks=range(5), xticklabels=levels, ylim=(0, 92), xlabel="Cấp độ", ylabel="Số qubit",
           title="Số qubit theo mã hóa; RAM statevector = 16 × 2^n byte")
    ax.legend(fontsize=8)
    footer(fig, "Nguồn: N32; log₂ RAM (byte) = n + 4; BLOCKED nếu vượt 27 qubit")
    save(fig, folder / "qubits")

    fig, ax = plt.subplots(figsize=(9, 4))
    colors = ("#2E7D32", "#E6B85C", "#A75A43")
    names = ("Tối ưu", "Khả thi, kém tối ưu", "Không khả thi")
    for j, trap in enumerate((True, False)):
        x = np.arange(3) + (j - .5) * .38
        groups = [[r for r in rows if r["level"] == level and r["encoding"] == "Q-DW-UP" and r["trap"] == str(trap) and r["status"] == "EXACT"] for level in levels[:3]]
        bottom = np.zeros(3)
        for k, (name, color) in enumerate(zip(names, colors)):
            values = [sum(r["ground_optimal"] == "True" if k == 0 else
                          r["feasible"] == "True" and r["ground_optimal"] != "True" if k == 1 else
                          r["feasible"] != "True" for r in group) for group in groups]
            ax.bar(x, values, .35, bottom=bottom, color=color, label=name if j == 0 else None)
            bottom += values
        for xi, group in zip(x, groups):
            ax.text(xi, len(group) + .2, f"n={len(group)}", ha="center", fontsize=8)
    ax.set(xticks=range(3), xticklabels=[f"{level}\nbẫy | không bẫy" for level in levels[:3]],
           ylim=(0, 18), ylabel="Số bài", title="Trạng thái cực tiểu Q-DW-UP")
    ax.legend(fontsize=8)
    footer(fig, "Nguồn: N32 test; bẫy theo nhãn N31; toàn bộ 24 bài mỗi cấp độ")
    save(fig, folder / "ground_outcomes")

    fig, ax = plt.subplots(figsize=(8, 4))
    for key, name, color in (("p_uniform_opt", "P_uniform(opt)", "#2F6DB5"),
                              ("p_opt_given_feasible", "P(opt | khả thi)", "#2E7D32")):
        values = [np.mean([float(r[key]) for r in rows if r["level"] == level and r["encoding"] == "Q-DW-UP"]) for level in levels[:3]]
        ax.plot(range(3), values, marker="o", label=name, color=color)
        for x, value in enumerate(values):
            ax.annotate(f"{value:.2g}", (x, value), xytext=(3, 5), textcoords="offset points", fontsize=8)
    ax.set(xticks=range(3), xticklabels=levels[:3], yscale="log", xlabel="Cấp độ", ylabel="Xác suất",
           title="Xác suất tìm nghiệm tối ưu khi lấy mẫu đều")
    ax.legend(fontsize=8)
    footer(fig, "Nguồn: N32 test; trung bình 24 bài mỗi cấp độ; tất cả bitstring gồm cả y")
    save(fig, folder / "uniform_opt")
    paths = [folder / f"{stem}.{ext}" for stem in ("qubits", "ground_outcomes", "uniform_opt") for ext in ("png", "svg")]
    (folder / "figure_manifest.json").write_text(json.dumps({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "figures/n32")
    args = parser.parse_args()
    build(args.run, args.output)
