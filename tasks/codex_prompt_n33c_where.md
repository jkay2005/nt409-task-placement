# Task N33c-where: "where does QAOA help" breakdown (repo E:/nt409-task-placement, branch rl_followup)

Add a breakdown section to N33c. Claude's draft analysis is tasks/scripts/where_draft.py (read it; reproduce its numbers exactly).

Read: CLAUDE.md, N33c_README_FIRST.md, N33c_VALIDATION.md, experiments/sampling_baseline.py, experiments/hard_figures.py,
data/reference_results/phase7_hard/comparison/run_*/combined.csv, data/reference_results/phase7_hard/n33c_sampling_baseline/run_*/results.csv.

## Rules
- Do not edit experiments/hard/, src/, experiments/rl_hard/, experiments/sampling_baseline.py, existing run folders, data/benchmarks, other figures. No new deps. No commit/push.
- Only read existing results. No QAOA/RL/MILP runs.

## Build `experiments/qaoa_where.py`, CLI `python -m experiments.qaoa_where`
- Inputs hashed (SHA256) and checked against the manifests of the comparison run and the n33c run.
- Per case (72 L0-L2): qaoa = mean optimal over 5 seeds of qaoa_valid_dw p2; best_ffbfd = max(FirstFit, BFD) optimal per case; rl = max(dqn mean over seeds, ppo mean over seeds) per case; p0 = sample_valid_dw K=1024 p_opt_decision.
  Differences vs_classic = qaoa - best_ffbfd, vs_p0 = qaoa - p0. Also qaoa vs FirstFit alone.
- Group by: level; level x trap; rho_target; correlation; level x rho_target; rho_target x correlation. Columns: n cases, means (%), mean differences (points), and count of cases qaoa higher/equal/lower vs best_ffbfd and vs p0.
- Note in output that trap is known only after MILP (not a usable selector), while rho and correlation are known from input.
- Output folder data/reference_results/phase7_hard/n33c_sampling_baseline/where_<UTC>/ (refuse overwrite): where.csv (per case), groups.json, manifest.json.
- Figure figures/n33c/where_qaoa_helps.{png,svg} (+ update figures/n33c/figure_manifest.json by adding an entry, keep existing entries):
  panel A heatmap rho_target (rows) x correlation (cols) of mean vs_classic (diverging, centered 0, cell text value and n), panel B same for vs_p0, panel C grouped bars by level x rho of vs_p0. Vietnamese labels, hard_figures style, footer with source.
- tests/test_qaoa_where.py (< 30 s): per-case aggregation and difference signs on a tiny frame; refuses overwrite.

## Docs
Append section "## QAOA giúp ở đâu" to N33c_VALIDATION.md (keep existing text unchanged) and one bullet to N33c_README_FIRST.md. Vietnamese, every number from groups.json, tables for rho, correlation, level x trap, rho x correlation.
State plainly: gain concentrates at rho=0.9 and anti-correlated CPU/RAM, grows with level vs p=0; at rho=0.75 p=0 sampler beats QAOA; non-trap cases QAOA loses to FF/BFD; 8 cases per (level, rho) cell, trend not significance.

Final report: files, test last line, rho x correlation table.
