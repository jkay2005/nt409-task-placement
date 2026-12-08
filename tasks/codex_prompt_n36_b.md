# Task N36-B: QAOA parameter-transfer campaign incl. 28-qubit single precision (repo E:/nt409-task-placement, branch rl_followup)

Read tasks/overnight_n36_plan.md (design; follow it exactly), CLAUDE.md, experiments/hard/{encoding,qaoa_circuits,qaoa_campaign,tractability}.py,
src/{ising,qaoa_optimizer,benchmark_a_runner}.py, data/reference_results/phase7_hard/n33_qaoa/protocol.json, N33_VALIDATION.md, N34_VALIDATION.md.

Another Codex task concurrently writes experiments/hard2/{__init__,instances,domain,baselines}.py and tests/test_hard2_data.py, and creates data/benchmarks/nt409_hard_v2/. Do not touch those.
You may import experiments.hard2.domain once it exists; until then code against its documented interface: domain_states(case) -> dict(index uint64 array, energy, feasible, optimal, hosts), and use the N31 generator for test fixtures.

## Rules
- Do not edit experiments/hard/ (import only), src/, experiments/rl_hard/, existing data/reference_results/*, data/benchmarks/*. No new deps. No commit/push. QAOA receives only the instance; MILP only for scoring.
- Interpreter C:/Users/dotha/anaconda3/envs/quantumlab/python.exe. The machine will run this overnight unattended: robust resume is mandatory.

## Build
1. experiments/hard2/qaoa_transfer.py:
   - valid_dw circuit for any (n, m) from experiments/hard/qaoa_circuits (import valid_initial / valid_mixer / cost layer; Ising via src/ising + scale_ising max_abs, same as N33).
   - simulate(case, angles, p, precision in {double, single}): AerSimulator method statevector, 4 threads, precision option; save ONLY squared amplitudes at the domain indices (qiskit-aer save_amplitudes_squared or equivalent); never materialize a 2^n probability array in Python;
     check memory before run: 2^n * (16 double | 8 single) * 1.5 + domain arrays must fit under the 4 GiB cap and under psutil available RAM minus 1 GiB, else BLOCKED_MEMORY. Record leakage = 1 - sum(domain probs) (must be ~0 for valid_dw).
   - decision: 1024 shots from domain probabilities (renormalized), 5 sampler seeds; best-energy shot -> hosts/feasible/optimal; plus P_feasible, P_opt, expected energy.
   - angle source: COBYLA (src/qaoa_optimizer.RecordingCOBYLA, maxiter 200, initial point rule of N33) for valid_dw p1/p2 on the source cases (6x3 for M=3, 5x4 for M=4) x seeds 0..2;
     candidate angle sets = all optimized points; select per (M, p) the set with the lowest mean scaled expected energy over that M's source cases. Write angles.json (frozen) with all candidates and the choice.
2. experiments/hard2/campaign.py, CLI `python -m experiments.hard2.campaign {freeze,angles,pilot,run,status,summarize}`, output data/reference_results/phase7_hard/n36_qaoa/:
   - freeze: protocol.json (refuse overwrite) with tiers, angles rule, shots, seeds, precision per tier, memory cap, source SHA256 (experiments/hard2/*.py, experiments/hard/*.py, src/*.py), package versions, dataset hash,
     and the PRE-REGISTERED hypotheses H1-H3 from the plan with the exact test (paired per case, one-sided sign test, alpha 0.05) — written before any test-case run.
   - angles: runs the angle-source stage (resumable), writes angles.json, then locks it (hash into ledger).
   - run --tier K --max-minutes N: tiers from the plan in order (1: transfer 21/23/25q double p1,p2 + single-vs-double check on the 24 S21 cases; 2: L3 28q single p1,p2; 3: full COBYLA 9x3 p1,p2 seeds 0,1; 4: full COBYLA 10x3 p1 seed 0).
     One JSON per run, atomic write, ledger, lock + stale-lock recovery, retry failed once, keep failed/BLOCKED rows, ResourceGuard, stop cleanly between runs when max-minutes reached.
   - pilot (TEMP folder, not the official one): time + peak RSS for one case each at 21, 23, 25, 28 (single) qubits, p1 and p2, transfer mode; one COBYLA iteration timing at 21/23q; print per-tier ETA.
   - status, summarize (results.csv long format compatible with N33 columns + size, precision, angle_mode {transfer, cobyla}, leakage; summary.json; manifest.json).
3. tests/test_hard2_qaoa.py (< 120 s): domain-only probabilities equal full statevector probabilities on a 3x3 and a 3x4 case (double and single, tol 1e-5); leakage ~0; memory guard refuses 30 qubits without allocating;
   angle selection never reads MILP/optimal flags (inspect); resume skips finished runs; hypotheses written at freeze.
4. Run the pilot for real and report the table + ETA. Do NOT run freeze/angles/run on the official folder (Claude launches it).

Final report: files, test last line, pilot table (qubits, precision, p, seconds, peak RSS), tier ETAs, risks.
