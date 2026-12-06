# Task N33-report: merge N33 + N33b results, standard figure set, docs (repo E:/nt409-task-placement, branch rl_followup)

All runs are finished and committed. This task only READS results and writes a report layer. No new training/QAOA runs.

Read: CLAUDE.md, NEN_CONG_THUC.md, N32_README_FIRST.md, N32_VALIDATION.md (doc style to copy), tasks/overnight_handoff.md,
tasks/n33_notes.md, tasks/n33b_notes.md, tasks/n34_notes.md, experiments/hard_figures.py (POLICIES, apply_style, wilson, footer, save),
experiments/hard/figures.py and figures_n32.py (style examples),
data/reference_results/phase7_hard/{n33_qaoa/{protocol,summary}.json,n33_qaoa/results.csv, n33b_rl/{protocol.json,results.csv,*_s*.json}, n34_tractability/run_*/},
data/benchmarks/nt409_hard_v1/labels.json, N30_VALIDATION.md (L0 sanity vs old 5x3 RL), tasks/scripts/n33_summarize_audited.py.

## Hard rules
- Do NOT add/edit any file in experiments/hard/ or src/ (N33 hashes every experiments/hard/*.py and src/*.py). Do not edit experiments/rl_hard/, existing data/reference_results/* folders, data/benchmarks/*, *_ACTIVE.json, existing figures.
- No new deps (pandas, matplotlib available). Interpreter C:/Users/dotha/anaconda3/envs/quantumlab/python.exe. unittest from repo root. No commit/push.
- Keep every row: BLOCKED (L3/L4 QAOA), infeasible, non-optimal. Never filter failures. Count infeasible as loss and as gap = "infeasible" (not 0).
- Report honestly where QAOA loses. No "quantum advantage" wording.

## Build `experiments/hard_report.py`, CLI `python -m experiments.hard_report`
1. Verify inputs: SHA256 of n33_qaoa/results.csv vs n33_qaoa/manifest.json, n33b_rl/results.csv vs its protocol/manifest if present; record all input hashes.
2. Combined long table `data/reference_results/phase7_hard/comparison/run_<UTC>/combined.csv` (refuse overwrite):
   union of N33 rows (policy qaoa_standard_x / qaoa_valid_dw, with p) and N33b rows (FirstFit, BFD, MILP, linear_q, dqn, ppo, masked_random -> policy key "random"; p empty).
   Common columns: instance_id, level, rho_target, correlation, trap, policy, p, seed, hosts, feasible, milp_hosts, gap, optimal, time_s, peak_rss_mb, qubits, status, source.
3. Per-case rate first (mean over seeds/samples of a policy config on one case), then aggregate over cases; Wilson 95% CI over cases*seeds runs. QAOA main configs: valid_dw p2 and standard_x p2 (all 72 L0-L2 cases); p1 valid_dw (72 cases); p1/p2/p3 both variants on the 12 candidates (depth study only).
4. summary.json with tables used by the docs: optimal rate by level x policy (+trap split), feasibility, win/tie/loss of each QAOA config vs FF and vs BFD per level (compare hosts per (case, seed); infeasible QAOA = loss; FF/BFD are deterministic),
   same comparisons restricted to L0-L2 for every policy (fair set where QAOA ran), median amplification_vs_uniform and amplification_vs_uniform_feasible, P_feasible/P_opt means,
   RL train time + peak RSS per (agent, seed) from n33b run jsons, L0 RL sanity vs N30 numbers, N34 answer. manifest.json with SHA256 of every output.
5. Figures in figures/n33/ (PNG 300 dpi + SVG via hard_figures.save, Vietnamese labels, fixed POLICIES colors/order, bars start at 0, footer with source run folder; figure_manifest.json with script, input hashes, n cases, n seeds, n failed/blocked):
   1 optimal_rate: grouped bars level L0-L4 x policy, panels trap / non-trap, Wilson error bars; QAOA at L3/L4 drawn as hatched empty "BLOCKED" marker, not zero.
   2 win_tie_loss: stacked bars, QAOA valid_dw p2 and standard_x p2 vs FF and vs BFD, by level L0-L2, trap split.
   3 gap_ecdf: ECDF of gap on L0-L2 per policy; infeasible shown as its own column/mass at the right labelled "không khả thi".
   4 feasibility: feasible rate by level x policy.
   5 amplification: log y, amplification_vs_uniform by level x variant x p (box+points); second panel amplification_vs_uniform_feasible with text noting it equals 1.0 because every feasible placement of these cases is optimal (check this claim from data; if not exactly true, report what is).
   6 depth: 12 candidates, p=1,2,3: optimal rate and mean P_opt per variant.
   7 pareto: L0-L2, x = median solve time per case (log), y = optimal rate; all policies; RL training time as separate hollow markers.
   8 difficulty_heatmap: rho x correlation cells (L0-L2), cell value = mean gap of BFD and of QAOA valid_dw p2 (two panels, same color scale; infeasible counted separately in cell text).
6. tests/test_hard_report.py (< 60 s): BLOCKED rows kept; infeasible counted as loss; win/tie/loss counts on a tiny synthetic frame; per-case-then-aggregate rate; refuses overwrite.

## Docs (Vietnamese, style and length like N32_README_FIRST.md / N32_VALIDATION.md, every number from summary.json)
- N33_README_FIRST.md + N33_VALIDATION.md (QAOA: protocol, 1260/1260 done, 1440 BLOCKED, audited summarize note: tractability.py added after freeze, all 44 frozen hashes unchanged; tables; honest losses: amp vs uniform-feasible = 1, standard_x p3 worse, L3/L4 not runnable, valid_dw p2 L0 infeasible decisions).
- N33b_README_FIRST.md + N33b_VALIDATION.md (RL: 600 train cases from seed range, 3 seeds, 300k steps, train time/RSS, test results all levels, L0 sanity vs N30).
- N34_README_FIRST.md + N34_VALIDATION.md (tractability answer, measured vs theory, note that Codex test runs overlapped early N33 runs so timings there may be slightly inflated).
- Cite references as [n] from NEN_CONG_THUC.md. List figures with paths.

Final report: files, test last line, key table (optimal rate L0-L2 per policy, trap split), anything surprising or contradicting the notes.
