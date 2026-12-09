# Task diagnose: why QAOA misses the optimum on 4-host cases (repo E:/nt409-task-placement, branch rl_followup)

Plan: tasks/overnight_n37b_plan.md section B3. Read: CLAUDE.md, experiments/hard2/{campaign,domain,qaoa_transfer}.py (decision(), enumerate_domain, case_hash), experiments/hard2_report.py, experiments/hard_figures.py,
data/reference_results/phase7_hard/n36_qaoa/{protocol.json,results.csv}, n36_baselines/run_*/results.csv and v1_sampler_*/results.csv.

## Hard rules
- Create ONLY experiments/hard2_diagnose.py, tests/test_hard2_diagnose.py, the output folder below, figures/n36/diagnose_4host.{png,svg} (+ add one entry to figures/n36/figure_manifest.json keeping others). Append a section to N36_VALIDATION.md (keep existing text). Do NOT add files under experiments/hard2/ (its *.py are hashed by the frozen campaign). Do not edit src/, experiments/hard*/, data/benchmarks, existing run folders.
- A QAOA process is running now (L4, ~1.7 GB). Never run QAOA. Never regenerate domain caches: load existing npz from data/reference_results/phase7_hard/n36_qaoa/domain_cache and n36_baselines/run_*/domain_cache by campaign/domain case_hash; if a cache is missing, mark the run NOT_AVAILABLE. Load one npz at a time and free it; before loading check psutil available RAM >= 3 GiB, otherwise wait 30 s and retry (max 20 tries) then mark NOT_AVAILABLE.
- MILP labels are oracle only for scoring. No commit/push. No new deps.

## Module `python -m experiments.hard2_diagnose [--runs DIR ...]`
- Default run folders: data/reference_results/phase7_hard/n36_qaoa/runs; optional extra folders (e.g. n37b_seeds/runs) via --runs. Include every run report with status done (all p, angle modes, seeds); record others as-is with their status.
- Per run (domain arrays: energy, feasible, optimal, hosts, index):
  e_opt = min energy over optimal states; e_bad = min energy over non-optimal states (feasible or not).
  class:
  * OK if report optimal True.
  * E (encoding) if e_bad < e_opt - 1e-9: the energy minimum is not an optimal placement, so even a perfect sampler with the min-energy rule fails. E_tie if |e_bad - e_opt| <= 1e-9.
  * S (sampling) otherwise: ground state is optimal but the chosen shot is not. Also store hit = 1-(1-p_opt)^1024 and the energy rank of the chosen shot (`energy` in report) among distinct energies.
  O flag (angles do not amplify): p_opt(QAOA) <= p_opt of p=0 one shot (sample_valid_dw K=1 p_opt_decision for v2, v1_sampler K=1 for v1). Stored as a separate boolean, reported for S and E runs.
  amplification = p_opt / p0_one_shot.
- Groups: size (S21, S23, S25, L3 v2, L3 v1, L4 v1) x M (3/4) x p x angle_mode; and the headline group = valid_dw COBYLA p2 (v2) plus v1 COBYLA p1/p2. Columns: runs, OK/E/E_tie/S counts and %, O share among misses, median and mean amplification, mean hit.
- Output data/reference_results/phase7_hard/n36_report/diagnose_<UTC>/ (refuse overwrite): per_run.csv, groups.json, manifest.json (input sha256 incl. every npz used, by hash).
- Figure figures/n36/diagnose_4host.{png,svg} (Vietnamese labels, hard_figures style, footer with source):
  A stacked bars OK/E/E_tie/S per size for COBYLA p2 (v2) and COBYLA p1 (v1 L3/L4), 3-host sizes left, 4-host right with a separator;
  B scatter p_opt QAOA vs p_opt p=0 one shot (log-log, y=x line), colour by M=3/M=4, marker by optimal or not.
- tests/test_hard2_diagnose.py (< 30 s): classification on a tiny synthetic domain (OK, E, E_tie, S cases), amplification and O flag, refuses overwrite. No real caches in tests.

## Docs
Append "## Vì sao QAOA thua ở 4 host (chẩn đoán)" to N36_VALIDATION.md: method in 4-6 lines, table by size from groups.json, then plain conclusions (which share is encoding E vs sampling S, whether angles amplify vs p=0 on 3 vs 4 hosts). Every number from groups.json. No claims beyond the data.

Final report: files, test last line, the group table.
