# Task N36-A: harder dataset v2 + classical baselines (repo E:/nt409-task-placement, branch rl_followup)

Read tasks/overnight_n36_plan.md (design; follow it exactly), CLAUDE.md, experiments/hard/instances.py (generator, _label, acceptance, freeze format),
experiments/hard/encoding.py, experiments/rl_hard/{env,agents,official}.py, experiments/sampling_baseline.py (exact lowest-energy-of-K formula),
data/benchmarks/nt409_hard_v1/*, data/reference_results/phase7_hard/n33b_rl/protocol.json.

Another Codex task writes experiments/hard2/qaoa_transfer.py, experiments/hard2/campaign.py and tests/test_hard2_qaoa.py concurrently: do not touch those.
You own experiments/hard2/__init__.py (create it, empty docstring only).

## Rules
- Do not edit experiments/hard/, experiments/rl_hard/, src/, existing data/benchmarks/*, existing data/reference_results/*, *_ACTIVE.json. No new deps. No commit/push.
- Interpreter C:/Users/dotha/anaconda3/envs/quantumlab/python.exe. unittest from repo root.
- MILP only as oracle for labels/scoring. Never tune on test.

## Build
1. experiments/hard2/instances.py, CLI `python -m experiments.hard2.instances` (refuse overwrite):
   generator identical to N31 generate_instance but parameterized by size name -> (n, m): S21 9x3, S23 10x3, S25 7x4, L3 8x4; rho {0.9, 0.95}; correlation {anti, pos}; 6 test cases per (size, rho, corr) = 96;
   source split for angle transfer: 8 cases each for 6x3 and 5x4 (mixed cells), seed range [6e6,7e6); test seeds [5e6,6e6). Same MILP acceptance and trap label rule as N31.
   Writes data/benchmarks/nt409_hard_v2/{dataset.json,source.json,labels.json,protocol.json,manifest.json}, with qubit counts (N(M-1)+M) per case, acceptance counts and time.
2. experiments/hard2/domain.py: enumerate domain states (all valid wall codes x all y bits) as Qiskit bit indices matching experiments/hard/encoding bit order (QuadraticProgram.variables order, little-endian index like qaoa_campaign uses: index = sum bit_k << k);
   per domain state: energy (N32 Q-DW-UP, A=4 lam1=4 lam2=8 read from the N32 frozen protocol), feasible, hosts, optimal (vs MILP). Vectorized numpy, must handle 4^8*16 = 1,048,576 states quickly. Cache to npz keyed by case hash.
   Also report false-minimum flag: is the lowest-energy domain state optimal?
3. experiments/hard2/baselines.py, CLI `python -m experiments.hard2.baselines` -> data/reference_results/phase7_hard/n36_baselines/run_<UTC>/ (refuse overwrite):
   FirstFit, BFD, MILP (src/classical_baselines), masked random 100 samples (same as N33b), exact sampler `sample_valid_dw` K in {1, 64, 1024} over domain states (formula from experiments/sampling_baseline.py, import it),
   RL: the 9 N33b checkpoints (dqn/ppo/linear_q x seeds 70-72) greedy on all 96 cases, no weight updates (reuse experiments/rl_hard loading/eval code by import).
   results.csv long format like N33b (instance_id, size, n, m, rho_target, correlation, trap, policy, seed, K, hosts, feasible, milp_hosts, gap, optimal, p_opt_decision, time_s, qubits), summary.json, manifest.json.
4. tests/test_hard2_data.py (< 60 s): generator deterministic; domain enumeration on a 3x3 case matches brute-force over all 2^n states restricted to domain (energies equal to N32 build_dw_up QUBO evaluation); index order matches encoding.decode; baselines refuse overwrite.
5. Run the dataset build for real (it is cheap; report time) and the baseline run for real if < 15 min; else report time and leave the command.

Final report: files, test last line, dataset counts per size/cell, acceptance rate, false-minimum rate per size, baseline headline table (optimal % per size for FF/BFD/RL/p0 sampler), runtimes.
