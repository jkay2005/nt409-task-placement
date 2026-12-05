# Task N34-build: tractability sweep module (repo E:/nt409-task-placement, branch rl_followup)

An overnight campaign (N33 QAOA, then N33b RL) is RUNNING on this machine right now. Do not run heavy jobs:
your tests and any measurement must stay tiny (<= 16 qubits, < 60 s total). Do NOT run the sweep itself. Do not touch
experiments/hard/qaoa_*.py, experiments/rl_hard/, data/reference_results/phase7_hard/n33_qaoa or n33b_rl, tasks/overnight_*.

Read: CLAUDE.md, tasks/overnight_handoff.md, tasks/n33_notes.md, experiments/hard/{encoding,qaoa_circuits,instances,hard_figures? -> experiments/hard_figures.py}.py,
src/benchmark_a_runner.py (ResourceGuard, memory_snapshot).

Rules: no edits to src/, frozen data, old results; no new deps; interpreter C:/Users/dotha/anaconda3/envs/quantumlab/python.exe; no commit/push.

Build `experiments/hard/tractability.py`, CLI `python -m experiments.hard.tractability run`:
- Writes data/reference_results/phase7_hard/n34_tractability/run_<UTC>/ (refuse overwrite) and figures/n34/.
- For each N31 test level L0..L4, take the first test case (by instance_id) and its Q-std, Q-DW, Q-DW-UP qubit counts (experiments.hard.encoding.qubit_counts).
- Measured part (Q-DW-UP only, the runnable encoding): for n in the sorted set of Q-DW-UP qubit counts that are <= 26, build the N32 Q-DW-UP circuit (valid_dw, p=1 and p=2, fixed angles 0.1),
  time 5 energy evaluations with the same Aer statevector backend as N33 (4 threads), record median seconds/eval, peak RSS (psutil), and theoretical statevector bytes 16*2^n.
  Before each size, refuse (status BLOCKED_MEMORY) if 16*2^n * 2 > available RAM or > 4 GiB cap; refuse sizes > 27 (BLOCKED_QUBITS). Stop the sweep cleanly at the first blocked size; keep the row.
  Additionally measure synthetic random-angle circuits on n = 20, 22, 24, 26 qubits (if memory allows) with the same gate pattern to fill the curve; label them synthetic.
- Outputs: results.csv (level, encoding, n_qubits, kind=measured|synthetic|count_only, p, sec_per_eval, peak_rss_mb, theory_bytes, status), summary.json with the answer
  "laptop limit: largest N x M runnable with encoding X under 4 GiB / 27 qubits", manifest.json with SHA256.
- Figure figures/n34/tractability.{png,svg} via experiments/hard_figures.py style: semilog y, x = qubits; theory line 16*2^n bytes, measured RSS points, 4 GiB line, 27-qubit line;
  second panel seconds/eval vs qubits; markers per encoding using ENCODING_COLORS; Vietnamese labels; footer with source. figure_manifest.json.
- tests/test_tractability.py: guard refuses > 27 qubits and > cap without allocating; tiny sweep (n <= 15) writes all files; theory bytes formula.
- Append a short section "N34 build" to tasks/n34_notes.md (new file): files, commands, expected runtime.

Final report: files, test last line, open issues.
