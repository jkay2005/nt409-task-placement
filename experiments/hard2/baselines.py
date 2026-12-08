"""Frozen classical baselines on the N36 test split."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import time

import numpy as np
import torch

from experiments.hard.instances import load_solver_input
from experiments.hard2.domain import enumerate_domain
from experiments.rl_hard import agents
from experiments.sampling_baseline import exact_decisions
from src.classical_baselines import solve_heuristic, solve_milp


ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "data/benchmarks/nt409_hard_v2"
RL = ROOT / "data/reference_results/phase7_hard/n33b_rl"
BASE = ROOT / "data/reference_results/phase7_hard/n36_baselines"
BENCH_V1 = ROOT / "data/benchmarks/nt409_hard_v1"
COLUMNS = ("instance_id", "size", "n", "m", "rho_target", "correlation", "trap", "policy", "seed", "K",
           "hosts", "feasible", "milp_hosts", "gap", "optimal", "p_opt_decision", "time_s", "qubits")


def _row(case, label, policy, result, elapsed, seed="", K="", p_opt=""):
    objective = result["objective"]
    optimum = label["milp_hosts"]
    return dict(instance_id=case["instance_id"], size=case["size"], n=len(case["tasks"]), m=len(case["hosts"]),
                rho_target=case["rho_target"], correlation=case["correlation"], trap=label["trap"],
                policy=policy, seed=seed, K=K, hosts=objective if objective is not None else "",
                feasible=bool(result["found_valid"]), milp_hosts=optimum,
                gap=objective - optimum if objective is not None else "", optimal=objective == optimum,
                p_opt_decision=p_opt, time_s=elapsed, qubits=case["qubits"])


def run(output=None, bench=BENCH, rl=RL):
    output = Path(output) if output is not None else BASE / ("run_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    bench, rl = Path(bench), Path(rl)
    cases = json.loads((bench / "dataset.json").read_text(encoding="utf-8"))
    labels = json.loads((bench / "labels.json").read_text(encoding="utf-8"))["test"]
    protocol = json.loads((rl / "protocol.json").read_text(encoding="utf-8"))
    models = {(name, seed): torch.load(rl / f"{name}_s{seed}.pt", map_location="cpu", weights_only=False)["model"]
              for name in protocol["algorithms"] for seed in protocol["seeds"]}
    rows, false_minima = [], defaultdict(list)
    for number, case in enumerate(cases, 1):
        instance = load_solver_input(case)
        label = labels[case["instance_id"]]
        for name in ("FirstFit", "BFD", "MILP"):
            start = time.perf_counter()
            result = solve_milp(instance, time_limit_seconds=30) if name == "MILP" else solve_heuristic(instance, name)
            rows.append(_row(case, label, name, result, time.perf_counter() - start))
        for (name, seed), model in models.items():
            start = time.perf_counter()
            rows.append(_row(case, label, name, agents.greedy(model, instance), time.perf_counter() - start, seed=seed))
        for seed in range(100):
            start = time.perf_counter()
            env = agents.PlacementEnv(instance)
            rng = random.Random(seed)
            while not env.done:
                env.step(rng.choice(np.flatnonzero(env.action_mask()).tolist()))
            rows.append(_row(case, label, "masked_random", env.result(), time.perf_counter() - start, seed=seed))
        start = time.perf_counter()
        domain = enumerate_domain(case, label["milp_hosts"], output / "domain_cache")
        false_minima[case["size"]].append(bool(domain["false_minimum"]))
        sampled = exact_decisions(domain["energy"], np.ones(len(domain["energy"]), bool),
                                  domain["feasible"], domain["optimal"], domain["hosts"],
                                  label["milp_hosts"], ks=(1, 64, 1024))
        elapsed = time.perf_counter() - start
        for K in (1, 64, 1024):
            p_opt, p_feas, gap = sampled[("sample_valid_dw", K)]
            rows.append(_row(case, label, "sample_valid_dw", {"objective": None, "found_valid": False},
                             elapsed, K=K, p_opt=p_opt))
        print(f"{number}/{len(cases)} {case['instance_id']} {elapsed:.2f}s", flush=True)
    with (output / "results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    rates = defaultdict(dict)
    for size in sorted({c["size"] for c in cases}):
        subset = [r for r in rows if r["size"] == size]
        for policy in sorted({r["policy"] for r in subset}):
            group = [r for r in subset if r["policy"] == policy and (r["K"] in ("", 1))]
            rates[size][policy] = sum(float(r["p_opt_decision"]) if r["p_opt_decision"] != "" else float(r["optimal"]) for r in group) / len(group)
    summary = {"cases": len(cases), "rows": len(rows), "optimal_rate_by_size": rates,
               "false_minimum_rate_by_size": {s: sum(v) / len(v) for s, v in false_minima.items()},
               "runtime_seconds": time.perf_counter() - started}
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    manifest = {"bench_sha256": hashlib.sha256((bench / "dataset.json").read_bytes()).hexdigest(),
                "rl_protocol_sha256": hashlib.sha256((rl / "protocol.json").read_bytes()).hexdigest(),
                "files_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (output / "results.csv", output / "summary.json")}}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return output


def run_v1_sampler(output=None, bench=BENCH_V1):
    """Exact p=0 decision rates for N31 L3/L4; other baselines already exist."""
    output = Path(output) if output is not None else BASE / ("v1_sampler_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    output.mkdir(parents=True, exist_ok=False)
    bench = Path(bench)
    cases = [c for c in json.loads((bench / 'dataset.json').read_text(encoding='utf-8'))
             if c['level'] in ('L3', 'L4')]
    labels = json.loads((bench / 'labels.json').read_text(encoding='utf-8'))['test']
    rows = []
    for case in cases:
        start = time.perf_counter()
        label = labels[case['instance_id']]
        domain = enumerate_domain(case, label['milp_hosts'], output / 'domain_cache')
        sampled = exact_decisions(domain['energy'], np.ones(len(domain['energy']), bool),
                                  domain['feasible'], domain['optimal'], domain['hosts'],
                                  label['milp_hosts'], ks=(1, 64, 1024))
        for K in (1, 64, 1024):
            p_opt, p_feasible, gap = sampled[('sample_valid_dw', K)]
            rows.append(dict(instance_id=case['instance_id'], size=case['level'],
                             K=K, policy='sample_valid_dw', p_opt_decision=p_opt,
                             p_feasible_decision=p_feasible, expected_gap=gap,
                             time_s=time.perf_counter() - start))
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, ('instance_id', 'size', 'K', 'policy', 'p_opt_decision',
                                         'p_feasible_decision', 'expected_gap', 'time_s'))
        writer.writeheader()
        writer.writerows(rows)
    (output / 'summary.json').write_text(json.dumps({'cases': len(cases), 'rows': len(rows)}, indent=2) + '\n', encoding='utf-8')
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--v1-sampler", action="store_true")
    args = parser.parse_args()
    print(run_v1_sampler(args.output) if args.v1_sampler else run(args.output))


if __name__ == "__main__":
    main()
