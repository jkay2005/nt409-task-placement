"""N31 figures from frozen test inputs and labels."""

import hashlib
import json

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from experiments.hard_figures import ENCODING_COLORS, apply_style, footer, policy_color, policy_label, save


def heuristic_outcomes(cases, labels):
    outcomes = {}
    for level in (f"L{i}" for i in range(5)):
        rows = [labels[case["instance_id"]] for case in cases if case["level"] == level]
        outcomes[level] = {}
        for name in ("FirstFit", "BFD"):
            counts = [0, 0, 0, 0]
            for row in rows:
                value = row[f"{name}_hosts"]
                index = 3 if value == "no_placement" else min(value - row["milp_hosts"], 2)
                counts[index] += 1
            assert sum(counts) == len(rows)
            outcomes[level][name] = counts
    return outcomes


def build_figures(cases, labels, stats, folder):
    apply_style()
    files = []
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, corr in zip(axes, ("pos", "anti")):
        matrix = [[stats["trap_rates"][f"L{i}_{rho}_{corr}"]["test"]["count"] / 4 for rho in (0.6, 0.75, 0.9)] for i in range(5)]
        image = ax.imshow(matrix, vmin=0, vmax=1, cmap=LinearSegmentedColormap.from_list("trap", ["#FFFFFF", policy_color("BFD")]), aspect="auto")
        ax.set_xticks(range(3), ["0,60", "0,75", "0,90"])
        ax.set_yticks(range(5), [f"L{i}" for i in range(5)])
        ax.set_title("Cùng chiều" if corr == "pos" else "Ngược chiều")
        ax.set_xlabel("Mật độ mục tiêu ρ")
        for i in range(5):
            for j in range(3):
                ax.text(j, i, f"{matrix[i][j]:.0%}", ha="center", va="center")
    axes[0].set_ylabel("Cấp độ")
    fig.colorbar(image, ax=axes, label="Tỉ lệ bẫy")
    fig.suptitle("Tỉ lệ heuristic mắc bẫy")
    footer(fig, "Nguồn: N31 test; 4 bài mỗi ô")
    save(fig, folder / "trap_rate")

    fig, ax = plt.subplots(figsize=(9, 4))
    for j, (rho, color) in enumerate(zip((0.6, 0.75, 0.9), ("#9AA0A6", "#4C9BE8", "#1B3F73"))):
        for i in range(5):
            values = [c["rho_achieved"] for c in cases if c["level"] == f"L{i}" and c["rho_target"] == rho]
            x = i + (j - 1) * 0.25
            ax.scatter([x + (k - 3.5) * 0.018 for k in range(len(values))], values, s=14, color=color,
                       label=f"ρ mục tiêu {rho:g}" if i == 0 else None, zorder=3)
            ax.hlines(rho, x - 0.1, x + 0.1, color=color, lw=1, linestyle="--", zorder=2)
    ax.set(xticks=range(5), xticklabels=[f"L{i}" for i in range(5)], title="Mật độ đạt được so với mục tiêu", xlabel="Cấp độ", ylabel="ρ đạt được")
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    footer(fig, "Nguồn: N31 test; 8 bài mỗi (cấp, ρ); nét đứt = ρ mục tiêu")
    save(fig, folder / "achieved_rho")

    fig, ax = plt.subplots(figsize=(10, 4))
    for j, encoding in enumerate(ENCODING_COLORS):
        positions = [i + (j - 1) * 0.26 for i in range(5)]
        values = [stats["qubits"][f"L{i}"][encoding]["median"] for i in range(5)]
        bars = ax.bar(positions, values, width=0.25, color=ENCODING_COLORS[encoding], label=encoding)
        for bar, value in zip(bars, values):
            ax.annotate(f"{value:g}" + ("\nBLOCKED" if value > 27 else ""),
                        (bar.get_x() + bar.get_width() / 2, value), ha="center", va="bottom", fontsize=7)
    ax.axhline(27, color="red", linestyle="--", label="27 qubit")
    ax.set(xticks=range(5), xticklabels=[f"L{i}" for i in range(5)], ylim=(0, 92), xlabel="Cấp độ", ylabel="Số qubit (trung vị)", title="Số qubit theo mã hóa")
    ax.legend(fontsize=8)
    footer(fig, "Nguồn: N31 stats.json; BLOCKED vượt ngân sách 27 qubit")
    save(fig, folder / "qubits")

    fig, ax = plt.subplots(figsize=(10, 4))
    outcomes = heuristic_outcomes(cases, labels)
    colors = (policy_color("MILP"), "#E6B85C", "#A75A43", "#686868")
    names = ("Tối ưu", "+1 host", "+2 host trở lên", "Không đặt được")
    for j, policy in enumerate(("FirstFit", "BFD")):
        positions = [i + (j - 0.5) * 0.34 for i in range(5)]
        bottoms = [0] * 5
        for k, (name, color) in enumerate(zip(names, colors)):
            heights = [outcomes[f"L{i}"][policy][k] for i in range(5)]
            ax.bar(positions, heights, width=0.32, bottom=bottoms, color=color, label=name if j == 0 else None)
            bottoms = [a + b for a, b in zip(bottoms, heights)]
        for x in positions:
            ax.text(x, -1.5, policy_label(policy), ha="center", fontsize=7, color=policy_color(policy))
    ax.set(xticks=range(5), xticklabels=[f"L{i}\n(n={sum(outcomes[f'L{i}']['FirstFit'])})" for i in range(5)], ylim=(-2, 28), xlabel="Cấp độ", ylabel="Số bài", title="Kết quả heuristic so với MILP")
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    footer(fig, "Nguồn: N31 test labels; tất cả kết quả FirstFit và BFD, kể cả thất bại")
    save(fig, folder / "host_comparison")

    for stem in ("trap_rate", "achieved_rho", "qubits", "host_comparison"):
        files.extend((folder / f"{stem}.png", folder / f"{stem}.svg"))
    manifest = folder / "figure_manifest.json"
    manifest.write_text(json.dumps({path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files}, indent=2) + "\n", encoding="utf-8")
    files.append(manifest)
    return files
