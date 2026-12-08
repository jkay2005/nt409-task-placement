# Task N36-C: exact domain-subspace QAOA simulator replacing the crashing Aer path (repo E:/nt409-task-placement, branch rl_followup)

Read tasks/overnight_n36_plan.md, especially "Đổi thiết kế lúc 23:15" (follow it exactly), CLAUDE.md,
experiments/hard/{encoding,qaoa_circuits,qaoa_campaign}.py, experiments/hard2/*.py, tests/test_hard2_*.py, src/{ising,qaoa_optimizer}.py,
data/benchmarks/nt409_hard_v1/dataset.json (L3/L4 cases), data/benchmarks/nt409_hard_v2/*.

## Rules
- Do not edit experiments/hard/, src/, experiments/rl_hard/, existing data/reference_results/*, data/benchmarks/*. Edit experiments/hard2/{qaoa_transfer,campaign,baselines,domain}.py and tests as needed. No new deps. No commit/push.
- No Aer anywhere in the campaign path (Aer may be used ONLY in tests as the reference on small cases, double precision, existing N33 Evaluator.probabilities which works).
- QAOA receives only the instance; MILP/optimal flags only for scoring. Never feed oracle into angle choice.

## Build
1. experiments/hard2/subspace.py:
   - state tensor over domain: axes = N task axes of size M (host index) then M y axes of size 2. Ordering must map to domain.py indices so probabilities line up with domain energies/flags.
   - cost layer: multiply by exp(-1j*gamma*h(x)) where h is the SCALED Ising energy exactly as the N33 Evaluator applies it (raw Ising from src.ising.build_ising, scale_ising max_abs; derive h on domain states = (QUBO energy - offset)/scale or whatever reproduces the Evaluator; prove by test). Global phase irrelevant.
   - mixer: per task, M x M unitary = ordered product over wall bit k=0..M-2 of RX(2beta) acting on the pair (host k, host k+1) (this is what the controlled RX on bit k does on valid codes); same order and angle convention as qaoa_circuits.valid_mixer. y bits: RX(2beta). Apply with tensordot / einsum per axis.
   - initial state uniform over domain (matches valid_initial).
   - expectation(angles) of the scaled Ising energy (the COBYLA objective, same as N33 objective), probabilities(angles) -> float64 array aligned with domain.py index order.
   - memory guard: domain size * (16 bytes state + energies) * 4 must fit available RAM minus 1 GiB and a 6 GiB cap; L4 v1 (16.7M) must fit.
   - L4 enumeration: make domain.py handle 16.7M states (chunked/vectorized, < 2 GiB peak); cache npz.
2. campaign.py: replace the simulation backend with subspace.py; keep ledger/lock/resume/guard/--max-minutes/--tier, isolation not needed anymore (keep a try/except per run, record failed).
   New tiers per plan (1: v2 COBYLA p1,p2 seeds 0-2; 2: v2 transfer p1,p2; 3: v1 L3 COBYLA p1,p2 seeds 0-2; 4: v1 L4 COBYLA p1 seed 0 then p2 seed 0). COBYLA: src RecordingCOBYLA maxiter 200, N33 initial-point rule. Shots 1024, sampler seed rule of N33 (seed+100000), decision = best-energy shot.
   Hypotheses H1-H4 from the plan in protocol (H4 vs best RL per case = max of dqn and ppo means over seeds). Primary QAOA = valid_dw p2 COBYLA.
   pilot (TEMP folder): seconds/eval and seconds/run (p1, p2) for one case per size S21, S23, S25, L3(v2), L4(v1); peak RSS; tier ETAs.
3. baselines.py: add a run mode for v1 L3/L4 cases computing the exact p=0 sampler (K 1, 64, 1024) into a new run folder (FF/BFD/MILP/RL for them already exist in n33b_rl/results.csv; do not recompute).
4. tests (< 120 s): subspace probabilities == N33 Evaluator.probabilities restricted to domain, for random angles p=1,2 on 3x3, 4x3, 3x4, 5x3, 4x4 cases (max abs diff <= 1e-10) and leakage of Evaluator outside domain < 1e-10; expectation == Evaluator objective (<= 1e-9);
   COBYLA objective identical; resume; hypotheses H1-H4 present at freeze; no Aer import in campaign/subspace modules.
5. Run full test files tests.test_hard2_data and tests.test_hard2_qaoa; run the pilot for real; report. Do NOT freeze or run the official campaign.

Final report: files, test last lines, pilot table, tier ETAs (sum), risks.
