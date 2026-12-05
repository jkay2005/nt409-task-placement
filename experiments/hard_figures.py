"""Shared presentation policy for frozen N27–N30 results."""

import math
from pathlib import Path

import matplotlib.pyplot as plt


POLICIES = (
    ("random", "Ngẫu nhiên có mask", "#9AA0A6"),
    ("uniform_encoded", "Đều trên mã hóa", "#C9CDD2"),
    ("FirstFit", "First-Fit", "#F2A541"),
    ("BFD", "BFD", "#E07A2F"),
    ("linear_q", "Linear Q", "#4C9BE8"),
    ("dqn", "Double DQN", "#2F6DB5"),
    ("ppo", "PPO", "#1B3F73"),
    ("qaoa_standard_x", "QAOA standard_x", "#C9A7E8"),
    ("qaoa_valid_x", "QAOA valid_x", "#9B6BD3"),
    ("qaoa_valid_dw", "QAOA valid_dw", "#6A3FA0"),
    ("MILP", "MILP (tối ưu)", "#2E7D32"),
)


ENCODING_COLORS = {"Q-std": "#6A3FA0", "Q-DW": "#2F6DB5", "Q-DW-UP": "#2E7D32"}


def apply_style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.titlesize": 11,
    })


def _policy(key):
    key = key.removesuffix("_p2")
    for i, (name, label, color) in enumerate(POLICIES):
        if key == name or key.startswith(name + "_s"):
            return i, label, color
    raise KeyError(key)


def policy_color(key):
    return _policy(key)[2]


def policy_label(key):
    return _policy(key)[1]


def policy_order(key):
    return _policy(key)[0]


def wilson(k, n):
    if not 0 <= k <= n or n == 0:
        raise ValueError("Expected 0 <= k <= n and n > 0")
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    center = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return center - half, center + half


def footer(fig, note):
    fig.text(0.01, -0.04, note, fontsize=8, color="#555", va="top")


def save(fig, path_stem):
    stem = Path(path_stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    for suffix, options in ((".svg", {}), (".png", {"dpi": 300})):
        fig.savefig(stem.with_suffix(suffix), bbox_inches="tight", **options)
    plt.close(fig)
