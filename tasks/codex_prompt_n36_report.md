# Task N36-report: N36/N37 report, figures, docs (repo E:/nt409-task-placement, branch rl_followup)

The overnight N36 QAOA campaign is finished (727 done, 0 failed, 17 pending L4 COBYLA p1 runs). Build the report layer only.
Claude's draft of the hypothesis tests is tasks/scripts/n36_hyp_draft.py: read it and reproduce its numbers exactly.

Read: CLAUDE.md, tasks/overnight_n36_plan.md, experiments/hard2/campaign.py (summarize, matrix), experiments/hard_report.py and
experiments/qaoa_where.py (style to follow), experiments/hard_figures.py,
data/reference_results/phase7_hard/n36_qaoa/{protocol.json,results.csv,manifest.json,angles.json},
data/reference_results/phase7_hard/n36_baselines/run_*/results.csv and v1_sampler_*/results.csv,
data/reference_results/phase7_hard/comparison/run_*/combined.csv (N33 FF/BFD/MILP/RL rows for v1 L3/L4).

## Rules
- Do not edit src/, experiments/hard/, experiments/hard2/, experiments/rl_hard/, existing run folders, data/benchmarks, *_ACTIVE.json, other figure folders. No new deps. No commit/push.
- Read existing results only. No QAOA/RL/MILP runs. Keep pending runs visible as pending (never drop or fill them).
- Hypotheses are frozen in n36_qaoa/protocol.json: report the pre-registered test exactly (valid_dw p2 COBYLA, paired per case, one-sided sign test, alpha 0.05), outcome reported whether it passes or fails.

## Build `experiments/hard2_report.py`, CLI `python -m experiments.hard2_report`
- Hash (SHA256) every input; check the n36_qaoa results against its manifest.json where the manifest lists them.
- v2 benchmark (96 cases: S21 9x3, S23 10x3, S25 7x4, L3 8x4; rho 0.9/0.95; anti/pos; 6 per cell = 16 scenarios):
  per case: qaoa_p2 = mean optimal over seeds 0,1,2 (cobyla p2); qaoa_p2_s0; qaoa_p1 (cobyla p1 seed 0); transfer_p1, transfer_p2;
  best_ffbfd = max(FirstFit,BFD) optimal; FirstFit, BFD separately; MILP hosts; p0 = sample_valid_dw K=1024 p_opt_decision (also K=1,64);
  linear_q, dqn, ppo = mean optimal over seeds; best_rl = max(dqn,ppo); masked_random = mean optimal.
- Hypotheses H1-H4: primary = 3-seed mean, secondary = seed 0 only. Report n, win/tie/loss, means, p-value, pass/fail. Also, descriptively (not a pre-registered test), the paired mean difference with a bootstrap 95% CI (10000 resamples, seed 0) for each of H1-H4.
- Scenario table: 16 rows (size x rho x correlation) with n, trap count, and mean optimal rate of every policy above, plus gap stats (mean hosts - MILP) for QAOA p2 and best_ffbfd.
- Transfer vs COBYLA: per size and p, mean optimal and mean expected_energy difference; feasibility and time.
- Resources: per size and p: qubits, mean/max time_s, max peak_rss_mb, max leakage.
- v1 L3/L4 (N37): v1 L3 8x4 (28 qubits) COBYLA p1/p2 and transfer p1/p2; v1 L4 10x4 (34 qubits) transfer p1/p2 and COBYLA p1 (7 done, 17 pending). Compare per case with N33 FirstFit/BFD/MILP/dqn/ppo/linear_q/random rows from combined.csv and the v1_sampler p0 K=1024. Same table format; pending counted and shown.
- Output folder data/reference_results/phase7_hard/n36_report/run_<UTC>/ (refuse overwrite): per_case.csv, scenarios.csv, hypotheses.json, summary.json, manifest.json.
- Figures in figures/n36/ (+ figure_manifest.json), Vietnamese labels, hard_figures style and policy colors, PNG 300 dpi + SVG, footer with source:
  1 scenario_optimal_rate: grouped bars per scenario (16) for QAOA p2, best FF/BFD, p0, best RL, masked random.
  2 hypotheses: per H1-H4 stacked win/tie/loss bars + p-value annotation, pass/fail.
  3 heatmap_vs_classic: size (rows) x (rho,corr) cols of qaoa_p2 - best_ffbfd, diverging centered 0, cell text value and n; second panel vs p0.
  4 transfer_vs_cobyla: optimal rate by size x p for cobyla vs transfer.
  5 resources: time and peak RSS vs qubits (semilog), 4 GiB line.
  6 n37_large: v1 L3 and L4 optimal rate per policy with pending marked.
- tests/test_hard2_report.py (< 30 s): sign test on a tiny frame, seed mean aggregation, pending kept, refuses overwrite.

## Docs (Vietnamese, numbers from the output JSON only)
- N36_README_FIRST.md and N36_VALIDATION.md; N37_README_FIRST.md and N37_VALIDATION.md. Follow the N33c files' structure.
- State plainly: the N33c pattern (gain at rho 0.9 anti) was a hypothesis; N36 is the confirmatory test on new seeds; say which of H1-H4 pass and which fail. H1, H2, H4 fail and H3 passes by Claude's draft: if your numbers differ, stop and report the difference.
- Caveats: exact classical domain-subspace simulation (matches Aer to 1e-10; qubit count stays N(M-1)+M); transfer source cases used rho 0.6/0.75; S25 case acceptance 24/2727; false-minimum rates of unbalanced penalties (S25 12.5%, L3 8.3%); trap known only after MILP; 6 cases per scenario so per-scenario rows are trends, not significance; 17 L4 COBYLA runs pending; no quantum advantage claimed.

Final report: files, test last line, H1-H4 table, 16-scenario table.
