# Task report-n37b: merge N37b seeds into the N36/N37 report (repo E:/nt409-task-placement, branch rl_followup)

Read: experiments/hard2_report.py, experiments/n37b_extend.py, data/reference_results/phase7_hard/n37b_seeds/protocol.json, N37_VALIDATION.md, tests/test_hard2_report.py.

## Rules
- Edit only experiments/hard2_report.py and tests/test_hard2_report.py. Do not add files under experiments/hard2/. Do not edit src/, experiments/hard*/, data/benchmarks, existing run folders. No commit/push.
- Two QAOA processes are running now (n36_qaoa tier 8 and n37b_seeds tier 1). Do NOT run `python -m experiments.hard2_report` on the real outputs and do not touch those folders' files. Tests must use temp folders / tiny frames only.

## Change
- Optional input: data/reference_results/phase7_hard/n37b_seeds/runs/v1/<case>/cobyla_p{p}_s{seed}.json (same report schema as n36_qaoa runs). Read every report present; a matrix row without a report counts as pending; keep failed rows.
- N37 (v1 L3/L4) tables and summary: per case seed mean over all available seeds for cobyla p1 and p2 (L3: seeds 0,1,2 when present; L4 p1: seeds 0,1). Add columns n_seeds and pending counts per size/p. Keep the existing seed-0 numbers too (columns *_s0) so the old table stays traceable.
- Add to summary.json `n37`: per size and p: cases, seeds_available, runs_done, runs_pending, optimal rate (seed mean), feasible rate; sign test L3 p1 vs p2 (per case seed means, one-sided p1 > p2 and two-sided, report win/tie/loss); QAOA best cobyla config vs max(FF,BFD) and vs best RL per case (win/tie/loss, two-sided sign test, descriptive only, not pre-registered).
- Hash n37b protocol.json and every n37b run file read into manifest.json.
- Figure n37_large: bars use seed means, error bars = min/max over seeds per config (or omit when 1 seed), text "n seeds" under each QAOA bar, pending marked.
- Do NOT write figures/n36/figure_manifest.json anymore; put figure sha256 into the run folder manifest.json (`figures_sha256`) instead. N36 parts unchanged otherwise.
- Tests: seed-mean aggregation with a missing seed, pending counted, sign-test direction on a tiny frame.

Final report: diff summary, test last line.
