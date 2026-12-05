# Task N32: compact encodings + exhaustive verification (repo E:/nt409-task-placement, branch rl_followup)

Read first: CLAUDE.md, NEN_CONG_THUC.md, src/qubo.py, src/ising.py, src/three_host_encoding.py, src/domain_wall_mixer.py,
experiments/hard/instances.py, experiments/hard_figures.py, data/benchmarks/nt409_hard_v1/protocol.json, N31_VALIDATION.md.

## Hard rules
- Do NOT edit anything in src/, old notebooks, data/reference_results/* existing folders, *_ACTIVE.json, or data/benchmarks/nt409_hard_v1/*.
  Do not add files to src/ (src/domain_wall_training.py hashes every src/*.py).
- No new dependencies. Interpreter: C:/Users/dotha/anaconda3/envs/quantumlab/python.exe. Tests are unittest, run from repo root.
- Do not commit or push.
- MILP optimum is an oracle for checking AFTER building/solving, never an input to the encoding.
- Penalty parameters are chosen on validation.json only, written to a frozen protocol file BEFORE any test-set evaluation; test is evaluated once with frozen values. Keep every failing/false-minimum case in outputs; do not filter.

## Build
1. `experiments/hard/encoding.py` (reuse, don't copy, src/qubo.slack_weights; return qiskit_optimization QuadraticProgram so src/ising.build_ising works on a bundle {"qubo": qp, ...}):
   - Q-std: thin wrapper over src/qubo.build_qubo (one-hot + slack). Count only for large sizes.
   - Q-DW: domain-wall assignment for general M hosts (M-1 bits per task, Chancellor 2019 [3]) + y_h + slack capacity penalty.
     Host index from the wall position; x_{i,h} must be a LINEAR function of the DW bits (so capacity penalty stays quadratic).
     DW validity penalty A * sum_k b_{k+1}(1-b_k) (or the equivalent for your chosen bit orientation).
     At M=3 the bit convention must match src/three_host_encoding.py / src/domain_wall_mixer.py (2 bits per task, same valid codes -> same host). Add a regression test: on a3_dev_n5 (data/benchmarks/nt409_validation5x3_v1/dataset.json) Q-DW energies equal the old three-host bundle energies for every assignment (fix slack by best completion if needed).
   - Q-DW-UP: domain-wall + y_h, capacity via unbalanced penalization (Montañez-Barrera et al. 2024 [9]): for each host h, resource r,
     g = (C_{h,r} y_h - sum_i d_{i,r} x_{i,h}) / C_{h,r}  (normalised), penalty  -lam1*g + lam2*g^2. No slack. Qubits = N(M-1)+M.
   - Objective sum_h y_h. Decoder: bits -> placement -> src/placement.evaluate_placement ground truth (feasible, hosts).
   - Qubit-count function for all three encodings (must reproduce N31 stats.json numbers 42/37/13 ... 76/66/34 medians).
2. `experiments/hard/encoding_study.py` with CLI `python -m experiments.hard.encoding_study {tune,evaluate}`:
   - Exhaustive enumeration (vectorised numpy over all 2^n bitstrings, chunked, n <= 22) of Q-DW-UP energy for L0, L1, L2 (13/15/19 qubits).
   - tune: on validation.json L0-L2 only, fixed grid (write the grid in the protocol before running): A (DW weight) and lam1, lam2.
     Suggested grid: lam1 in {0.5,1,2,4}, lam2 in {0.5,1,2,4,8}, A in {M+1, 2(M+1)}. Selection criterion (fixed in protocol):
     maximise share of cases whose exhaustive ground state decodes to a feasible placement with MILP-optimal host count;
     tie-break: higher mean P_opt-gap (energy gap between best optimal state and best non-optimal state), then smaller max |coefficient|.
     Write frozen choice to `data/reference_results/phase7_hard/n32_encoding/protocol.json` (new folder) with SHA256 of encoding.py, dataset files, package versions.
   - evaluate: test set (dataset.json) L0-L2 with the frozen params. Per case record: qubits, ground-state energy, decoded placement, feasible, hosts, MILP hosts,
     ground_optimal (bool), false_minimum (ground state infeasible or suboptimal), degeneracy of ground state, energy gap,
     number/fraction of feasible bitstrings, fraction of optimal bitstrings (this is P_uniform(opt) for N33 amplification), uniform-feasible P(opt).
     L3/L4: qubit counts only, status BLOCKED (>27 qubits), no false claims.
     Also Q-std and Q-DW: qubit counts per case; mark BLOCKED where >27.
     Outputs: results.csv (long table, one row per case x encoding), summary.json, manifest.json (SHA256 of all outputs + sources), refuse to overwrite existing run folder.
3. `experiments/hard/figures_n32.py` using experiments/hard_figures.py palette/style (ENCODING_COLORS, apply_style, save, footer):
   figures/n32/: (a) qubits per encoding per level (can reuse style of N31 qubits figure, add log2 statevector memory annotation 16*2^n bytes);
   (b) Q-DW-UP ground-state outcome per level: optimal / feasible-suboptimal / infeasible, split trap vs non-trap (stacked bars, counts, n shown);
   (c) P_uniform(opt) and uniform-feasible P(opt) per level (log scale, labelled). Vietnamese labels, consistent with figures/n31. figure_manifest.json with SHA256.
4. `tests/test_hard_encoding.py` (fast, < 60 s total):
   - DW decode/encode round trip for M=2,3,4; valid codes count = M per task; invalid codes get penalty >= A.
   - On a tiny instance (3 tasks x 2-3 hosts) exhaustive: Q-std and Q-DW (with best slack) energy == hosts used for every feasible assignment and > m for infeasible ones; ground state = brute-force optimum.
   - Q-DW-UP: decoder agrees with evaluate_placement on every bitstring of a tiny instance; qubit formula N(M-1)+M.
   - M=3 regression vs src/three_host_encoding.py on a3_dev_n5.
   - Qubit counts reproduce N31 stats.json medians.
5. Run: tune, then evaluate, then figures. Then run `python -m unittest tests.test_hard_encoding tests.test_hard_instances tests.test_replot_legacy`.
6. Write N32_README_FIRST.md and N32_VALIDATION.md (Vietnamese, short, like N31 ones): what was built, frozen params and why, results table per level
   (ground_optimal rate, false-minimum rate, trap vs non-trap), runtime, limitations (unbalanced penalization does NOT guarantee ground state = optimum; report the measured false-minimum rate honestly), references [3], [9], [13].

Final report to me: files created, frozen params, per-level numbers, test output last line, anything you could not do.
