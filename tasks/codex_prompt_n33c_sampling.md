# Task N33c: classical sampling baselines with QAOA's own decision rule (repo E:/nt409-task-placement, branch rl_followup)

Question: QAOA's single answer is "lowest QUBO-energy sample among 1024 shots" (experiments/hard/qaoa_campaign.py lines ~205-210).
Does a classical sampler with the SAME rule and SAME 1024 samples do as well? Compute EXACTLY from the cached N33 classification, no QAOA rerun.

Read: CLAUDE.md, N33_VALIDATION.md, experiments/hard/qaoa_campaign.py (classification(), the shot decision, metrics()),
experiments/hard/encoding.py (decode, wall_code), experiments/hard_report.py, experiments/hard_figures.py,
data/reference_results/phase7_hard/n33_qaoa/{protocol.json,classification/*.npz,results.csv},
data/reference_results/phase7_hard/comparison/run_*/{combined.csv,summary.json}.

## Hard rules
- Do not edit or add files in experiments/hard/, src/, experiments/rl_hard/, existing data/reference_results/*, data/benchmarks/*, figures other than the new folder, hard_figures.py. No new deps. No commit/push.
- Map each of the 72 L0-L2 test cases to its npz by the same key as qaoa_campaign.classification (recompute the key; fail if any npz missing or its SHA256 is not the one listed in n33_qaoa/manifest.json if listed).
- MILP optimum is only used through the cached `optimal` flag for scoring, as in N33.

## Baselines (freeze first: `python -m experiments.sampling_baseline freeze` writes data/reference_results/phase7_hard/n33c_sampling_baseline/protocol.json, refuse overwrite; record K list, rule, npz hashes, source SHA256)
- `sample_uniform`: K iid samples uniform over all 2^n Q-DW-UP bitstrings.
- `sample_valid_dw`: K iid samples from the valid_dw initial state distribution (uniform over the M valid wall codes per task, independent uniform y bits) = QAOA valid_dw with all angles 0. Uniform over `domain` states.
- Decision for both: lowest-energy sampled state (ties among equal energies, |dE|<=1e-9, broken in proportion to probability mass, which equals np.argmin over random sample order). Score with the npz flags: feasible, optimal, hosts.
- Exact formula: sort states by energy, group ties; with S_g = mass strictly below group g and q_g its mass, P(decision in g) = (1-S_g)^K - (1-S_g-q_g)^K; within g split by mass of optimal/feasible states. Report P_opt_decision, P_feasible_decision, expected gap given feasible.
- K list: 1, 8, 64, 256, 1024 (1024 is the headline, same as QAOA shots).

## Run: `python -m experiments.sampling_baseline run` -> .../n33c_sampling_baseline/run_<UTC>/
- results.csv: instance_id, level, rho_target, correlation, trap, policy (sample_uniform / sample_valid_dw), K, p_opt_decision, p_feasible_decision, expected_gap_feasible, n_states, qubits.
- comparison table in summary.json for K=1024, levels L0-L2, all / trap / non-trap, per-case mean then mean over cases:
  sample_uniform, sample_valid_dw, qaoa_valid_dw p2, qaoa_standard_x p2, qaoa_valid_dw p1, FirstFit, BFD, dqn, ppo, linear_q, random (from combined.csv; QAOA per-case mean over 5 seeds).
  Also paired per-case difference qaoa_valid_dw p2 minus sample_valid_dw (mean, and count of cases where QAOA higher / equal (|d|<1e-9) / lower).
- manifest.json with SHA256 of all outputs.
- Figure figures/n33c/sampling_baseline.{png,svg} + figure_manifest.json, Vietnamese, hard_figures style and POLICIES colors (sample_uniform uses key "uniform_encoded"; sample_valid_dw a local grey-violet #B9A9D0 labelled "Lấy mẫu valid_dw (p=0)"):
  panel A optimal rate at K=1024 by level, grouped bars, trap / non-trap split (2 rows or hatching), policies above; panel B P_opt_decision vs K (log x) per level for the two samplers, with QAOA valid_dw p2 and standard_x p2 as horizontal reference lines at K=1024.
- tests/test_sampling_baseline.py (< 60 s): exact formula equals Monte Carlo (20k trials) on a tiny synthetic energy table with ties within 0.01; K=1 equals mass-weighted optimal fraction; refuses overwrite; npz key mapping finds all 72 cases.

## Docs: N33c_README_FIRST.md + N33c_VALIDATION.md (Vietnamese, N32 style, every number from summary.json). State plainly whether QAOA beats the samplers, ties, or loses, per level and trap split. Cite [n] from NEN_CONG_THUC.md if relevant.

Final report: files, test last line, the K=1024 comparison table, paired difference counts.
