# Task N37b-extend (repo E:/nt409-task-placement, branch rl_followup)

Build a small extension campaign that adds seeds to the N36/N37 large cases. Plan: tasks/overnight_n37b_plan.md (section B1).
Read: CLAUDE.md, experiments/hard2/campaign.py (freeze, checked, Lock, recorded, domain, guard, run_one, run, status, summarize, path_for),
data/reference_results/phase7_hard/n36_qaoa/protocol.json.

## Hard rules
- Create ONLY `experiments/n37b_extend.py` and `tests/test_hard2_extend.py`. Do NOT add any file under experiments/hard2/ (campaign.source_hashes hashes every experiments/hard2/*.py; a new file there breaks the frozen N36 campaign). Do not edit src/, experiments/hard/, experiments/hard2/, data/benchmarks, existing run folders.
- A long QAOA process (N36 tier 8, L4 34 qubits) is running right now and holds data/reference_results/phase7_hard/n36_qaoa/run.lock. Do not touch that folder. Do not run any QAOA larger than a tiny test (no L3/L4 runs). Do not run `freeze` on the real output folder; Claude freezes after review.
- No new deps. No commit/push.

## Module `experiments/n37b_extend.py`, CLI `python -m experiments.n37b_extend freeze|run --tier T --max-minutes M|status|summarize`
- Import and reuse from experiments.hard2.campaign: run_one, domain, recorded, Lock, read, write, sha, hashes, source_hashes, BENCH_V1, BENCH. No copied logic.
- OUTPUT = data/reference_results/phase7_hard/n37b_seeds.
- Matrix (120 rows, order matters), cases from BENCH_V1 dataset.json:
  tier 1: level L3, cobyla, p=1, seeds 1,2 (48 rows; loop seed outer, case inner);
  tier 2: level L3, cobyla, p=2, seeds 1,2 (48);
  tier 3: level L4, cobyla, p=1, seed 1 (24).
  Row dict keys exactly like campaign.matrix rows: tier, benchmark='v1', case, p, angle_mode='cobyla', seed.
- freeze: copy penalties, shots, maxiter, rhobeg, tol, initial_point_rule, precision, simulator, memory_cap_gib, package_versions from n36_qaoa/protocol.json; store n36_protocol_sha256; source_sha256 = campaign.source_hashes() plus sha of experiments/n37b_extend.py; dataset_sha256 like campaign; status FROZEN; refuse if output exists.
- checked(): status FROZEN, source and dataset hashes equal, n36 protocol sha equal.
- run(tier, max_minutes): same semantics as campaign.run (skip done or attempt>=2, retry once, record attempt and previous_failure, deadline checked before each run, Lock on OUTPUT, domain cache at OUTPUT/domain_cache, reuse campaign.run_one with protocol shots). Make sure the runs use the same seed semantics as campaign (seed passed to optimize and decision via row['seed']).
- status: per tier done/failed/BLOCKED_MEMORY/pending, like campaign.status.
- summarize: results.csv with the same columns as n36_qaoa/results.csv (reuse campaign.summarize logic by calling helpers if possible; otherwise reproduce the columns exactly), summary.json with counts, manifest.json with sha of every run file.
- Allow an `output` argument on every function so tests can use a temp folder.

## Tests `tests/test_hard2_extend.py` (< 60 s, use tempfile output)
- matrix has 120 rows, tier counts 48/48/24, keys match campaign rows.
- frozen parameters equal n36 protocol values.
- checked() raises if source hash changed (monkeypatch source_hashes).
- run skips a row whose report is done (mock run_one) and retries a failed one once.
- Do not run real L3/L4 QAOA in tests.

Final report: files, test output last line, sample `status` output on a temp freeze.
