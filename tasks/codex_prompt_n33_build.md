# Task N33-build: QAOA benchmark runner on nt409_hard_v1 (repo E:/nt409-task-placement, branch rl_followup)

Build code + tests + PILOT only. Do NOT start the full campaign (Claude launches it overnight).
Another Codex task is concurrently writing experiments/rl_hard/ and tests/test_rl_hard.py: do not touch those.

Read first: CLAUDE.md, NEN_CONG_THUC.md, N32_README_FIRST.md, N32_VALIDATION.md, tasks/overnight_handoff.md,
experiments/hard/{encoding,encoding_study,instances}.py, data/reference_results/phase7_hard/n32_encoding/ (protocol.json, run_*/results.csv),
src/{ising,qaoa_optimizer,qaoa_experiment,benchmark_a_runner,benchmark_a_campaign,domain_wall_mixer,domain_wall_training}.py.

## Hard rules
- Do not edit src/, old notebooks, existing data/reference_results/* folders, data/benchmarks/*, *_ACTIVE.json. No new deps. Do not commit/push.
- Interpreter C:/Users/dotha/anaconda3/envs/quantumlab/python.exe; unittest from repo root.
- QAOA receives only the encoded instance. MILP optimum / exhaustive tables are used only to SCORE after the run (P_opt etc.), never for warm start or parameter choice.
- Use N32 frozen penalties (A=4, lam1=4, lam2=8) via the N32 protocol file (verify its SHA256 / FROZEN status). Do not retune.
- Protocol frozen in a file before the campaign; never changed during it. Keep every failed/timeout run as a row.

## Build
1. experiments/hard/qaoa_circuits.py
   - Q-DW-UP cost Hamiltonian via src/ising.build_ising on the N32 bundle; execution scaling with src/ising.scale_ising(method="max_abs") (raw coefficients up to ~191).
   - Variants: `standard_x` (|+>^n, X mixer) and `valid_dw` (initial state = uniform superposition over the M valid wall codes for each task, |+> on y bits;
     mixer = domain-wall-preserving: for each wall bit k an RX(2beta) on bit k controlled on (b_{k-1}=1 or k=0) and (b_{k+1}=0 or k=M-2), applied sequentially (ordered, as in src/domain_wall_mixer.py), plain RX on y bits).
     At M=3 the valid_dw circuit must act identically to src/domain_wall_mixer.py on the assignment register (test it on the 2-bit-per-task block).
   - Exact statevector simulation with Aer (method statevector, 4 threads) or qiskit.quantum_info.Statevector, whichever is faster in the pilot; record choice.
2. experiments/hard/qaoa_campaign.py, CLI `python -m experiments.hard.qaoa_campaign {freeze,pilot,run,status,summarize}`:
   - freeze: write data/reference_results/phase7_hard/n33_qaoa/protocol.json (refuse overwrite): cases, variants, p list, seeds, COBYLA maxiter 200 (src/qaoa_optimizer.RecordingCOBYLA),
     initial point rule (fixed by seed, same rule as old campaigns), shots 1024 with fixed sampler seed, time limit per run, memory cap 4 GiB, threads 4, source SHA256 (experiments/hard/*.py and src/*.py), package versions, N32 protocol hash.
   - Run matrix in PRIORITY ORDER (runner executes tiers in order; whatever is unfinished stays `pending`):
       tier 1: the 12 N31 qaoa_candidates (protocol.json qaoa_candidates) x {standard_x, valid_dw} x p {1,2} x seeds {0..4}
       tier 2: all 72 test cases L0-L2 x valid_dw x p 2 x seeds {0..4}
       tier 3: all 72 x standard_x x p 2 x seeds {0..4}
       tier 4: the 12 candidates x {standard_x, valid_dw} x p 3 x seeds {0..4}
       tier 5: all 72 x valid_dw x p 1 x seeds {0..4}
     L3/L4 rows written as BLOCKED (28/34 qubits > 27), not run.
   - Per run, from the final statevector probabilities (exact, all 2^n states) scored against the N32 exhaustive classification (recompute classification per case once, cache to npz with hash):
     P_domain, P_feasible, P_opt, P_ground, P_opt_given_feasible, amplification_vs_uniform = P_opt / p_uniform_opt, amplification_vs_uniform_feasible = P_opt_given_feasible / p_opt_given_feasible(uniform);
     shots decision: best-energy sample of 1024 shots -> decoded placement -> hosts, feasible, optimal (this is QAOA's single answer, comparable with FF/BFD/RL);
     best feasible host count among the 1024 shots; energy history; nfev; wall time; peak RSS; qubits; depth/gate counts.
   - Storage: one JSON per run written atomically (tmp + os.replace) under run folder runs/<case>/<variant>_p<p>_s<seed>.json; ledger; rerun of `run` skips completed, retries failed at most once (keep failed record), stale-lock recovery; resource guard (psutil/RSS, available RAM >= 4 GiB, stop cleanly).
     Options: --max-minutes N (stop cleanly between runs), --tier K (run only up to tier K).
   - status: counts done/failed/pending per tier with ETA from measured mean time per run.
   - summarize: results.csv long table, columns:
     instance_id, level, rho_target, correlation, trap, policy (qaoa_standard_x / qaoa_valid_dw), p, seed, hosts, feasible, milp_hosts, gap, optimal, best_shot_hosts,
     p_feasible, p_opt, p_opt_given_feasible, amplification_vs_uniform, amplification_vs_uniform_feasible, nfev, time_s, peak_rss_mb, qubits, status;
     plus summary.json and manifest.json (SHA256 of every file).
   - pilot: on 3 cases (one each L0, L1, L2 from tier 1), p=1 and p=2, both variants, seed 0, full COBYLA budget. Write pilot.json into a TEMP folder (not the official run folder)
     with seconds per energy evaluation, seconds per run, peak RSS per qubit count, and an ETA for each tier (sum) on this machine.
3. tests/test_hard_qaoa.py (< 120 s): valid_dw keeps P_domain == 1 (within 1e-9) for random angles on a 4x3 and a 3x4 instance; M=3 equivalence with src/domain_wall_mixer on the assignment block; Ising energy of each basis state equals N32 QUBO energy;
   P_* metrics on a tiny instance equal brute-force sums; resume skips finished runs and recovers a stale lock; MILP value never passed into circuit builders (inspect signatures).
4. Write tasks/n33_notes.md: built files, pilot timings, per-tier ETA, exact commands for freeze/run/status/summarize, open issues.

Final report: files, test last line, pilot table, tier ETAs, open issues.
