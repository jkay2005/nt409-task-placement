"""Compact placement QUBOs. Bit order follows QuadraticProgram.variables."""

import numpy as np
from qiskit_optimization import QuadraticProgram

from src.placement import _arrays, evaluate_placement
from src.qubo import build_qubo, slack_weights


def qubit_counts(instance):
    n, m = len(instance["tasks"]), len(instance["hosts"])
    slack = sum(len(slack_weights(host[r])) for host in instance["hosts"] for r in ("cpu", "ram"))
    return {"Q-std": n * m + m + slack, "Q-DW": n * (m - 1) + m + slack,
            "Q-DW-UP": n * (m - 1) + m}


def wall_code(host, m):
    if not 0 <= host < m or m < 2:
        raise ValueError("Invalid host or host count")
    return [int(k < host) for k in range(m - 1)]


def wall_placement(bits, n, m):
    wall = np.asarray(bits[:n * (m - 1)]).reshape(n, m - 1)
    if not np.isin(wall, (0, 1)).all():
        raise ValueError("Expected binary wall bits")
    valid = bool((wall[:, 1:] <= wall[:, :-1]).all())
    return valid, wall.sum(axis=1).astype(int).tolist()


def decode(bundle, bits):
    n, m = bundle["n"], bundle["m"]
    if len(bits) != bundle["qubo"].get_num_vars() or not np.isin(bits, (0, 1)).all():
        raise ValueError("Incorrect bit vector")
    valid, placement = wall_placement(bits, n, m)
    result = evaluate_placement(bundle["instance"], placement)
    result["domain_valid"] = valid
    result["feasible"] &= valid
    if not result["feasible"]:
        result["objective"] = None
    return result


def build_std(instance):
    bundle = build_qubo(instance)
    bundle["encoding"] = "Q-std"
    return bundle


def _affine(n, m):
    """x[i,h] = c[i,h] + T[i,h] @ wall bits."""
    width = n * (m - 1) + m
    c = np.zeros((n, m))
    t = np.zeros((n, m, width))
    for i in range(n):
        c[i, 0] = 1
        t[i, 0, i * (m - 1)] = -1
        for h in range(1, m - 1):
            t[i, h, i * (m - 1) + h - 1] = 1
            t[i, h, i * (m - 1) + h] = -1
        t[i, m - 1, (i + 1) * (m - 1) - 1] = 1
    return c, t


def _wall_penalty(linear, quadratic, n, m, weight):
    for i in range(n):
        for k in range(m - 2):
            a = i * (m - 1) + k
            linear[a + 1] += weight
            quadratic[a, a + 1] -= weight


def build_dw(instance, penalty=None):
    demand, capacity = _arrays(instance)
    n, m = len(demand), len(capacity)
    if m < 2:
        raise ValueError("At least two hosts required")
    p = m + 1 if penalty is None else float(penalty)
    if not np.isfinite(p) or p <= 0:
        raise ValueError("Penalty must be positive and finite")
    old = build_qubo(instance, penalty=p)
    base = n * (m - 1) + m
    qp = QuadraticProgram(name=instance["instance_id"] + "_dw")
    for i in range(n):
        for k in range(m - 1):
            qp.binary_var(name=f"b_{i}_{k}")
    for h in range(m):
        qp.binary_var(name=f"y_{h}")
    for group in old["slack_groups"]:
        for name in group["names"]:
            qp.binary_var(name=name)
    size = qp.get_num_vars()
    c, xt = _affine(n, m)
    transform = np.zeros((old["qubo"].get_num_vars(), size))
    transform[:n * m, :base] = xt.reshape(n * m, base)
    transform[n * m:, base - m:] = np.eye(size - base + m)
    offset = np.zeros(len(transform))
    offset[:n * m] = c.ravel()
    obj = old["qubo"].objective
    q, l = obj.quadratic.to_array(), obj.linear.to_array()
    linear = transform.T @ l + transform.T @ (q + q.T) @ offset
    quadratic = transform.T @ q @ transform
    _wall_penalty(linear, quadratic, n, m, p)
    qp.minimize(constant=float(obj.constant + offset @ l + offset @ q @ offset),
                linear=linear, quadratic=quadratic)
    groups = [{**group, "indices": list(range(base + group["indices"][0] - old["base_count"],
                                             base + group["indices"][0] - old["base_count"] + len(group["indices"]))) }
              for group in old["slack_groups"]]
    return {"qubo": qp, "instance": instance, "encoding": "Q-DW", "n": n, "m": m,
            "base_count": base, "penalty": p, "slack_groups": groups}


def build_dw_up(instance, *, A, lam1, lam2):
    demand, capacity = _arrays(instance)
    n, m = len(demand), len(capacity)
    if m < 2 or any(not np.isfinite(v) or v <= 0 for v in (A, lam1, lam2)):
        raise ValueError("Expected >=2 hosts and positive finite penalties")
    qp = QuadraticProgram(name=instance["instance_id"] + "_dw_up")
    for i in range(n):
        for k in range(m - 1):
            qp.binary_var(name=f"b_{i}_{k}")
    for h in range(m):
        qp.binary_var(name=f"y_{h}")
    size = qp.get_num_vars()
    c, xt = _affine(n, m)
    linear = np.zeros(size)
    quadratic = np.zeros((size, size))
    constant = 0.
    linear[-m:] = 1
    _wall_penalty(linear, quadratic, n, m, A)
    for h in range(m):
        for r in range(2):
            cap = capacity[h, r]
            g0 = -float(demand[:, r] @ c[:, h]) / cap
            gv = -np.einsum("i,ij->j", demand[:, r], xt[:, h, :]) / cap
            gv[size - m + h] += 1
            constant += -lam1 * g0 + lam2 * g0 * g0
            linear += (-lam1 + 2 * lam2 * g0) * gv
            quadratic += lam2 * np.outer(gv, gv)
    qp.minimize(constant=constant, linear=linear, quadratic=quadratic)
    return {"qubo": qp, "instance": instance, "encoding": "Q-DW-UP", "n": n, "m": m,
            "A": A, "lam1": lam1, "lam2": lam2}
