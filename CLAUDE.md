# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

NT409 research project: task placement (bin packing with CPU/RAM) solved with QAOA (Qiskit) and compared against classical baselines. Objective: place every task on exactly one host and minimize active hosts. Formal spec: `docs/problem_spec.md`; QUBO derivation: `docs/qubo_formulation.md`. Most docs and READMEs are in Vietnamese, often with an English section.

Work proceeds notebook by notebook (`notebooks/00_…` to `29_…`). Each step ships with root-level `N<k>_README_FIRST.md` / `N<k>_VALIDATION.md` (older: `README_NOTEBOOK<k>.md`, `README_BRANCH_A_NOTEBOOK<k>.md`) plus SHA256 manifests. The current plan and checklist live in `tasks/plan.md` and `tasks/todo.md`; the newest section at the top takes priority over the historical sections below it.

## Environment and commands

Target machine is Windows with a conda env named `nt409-khiem`, also used as the Jupyter kernel.

```
conda activate nt409-khiem
python -m pip install -r requirements.txt            # qiskit 2.x, qiskit-aer 0.17, qiskit-optimization 0.7.0, scipy>=1.16
python -m pip install --no-deps -r requirements-n29.txt  # OR-Tools for classical baselines; do not upgrade the QAOA stack
python -m unittest discover -s tests                 # full suite (unittest, not pytest; run from repo root)
python -m unittest tests.test_qubo_penalties          # one module
python -m unittest tests.test_qubo_penalties.ClassName.test_name
```

Tests import `src.*` as a package, so run them from the repo root. DeprecationWarning/SparseEfficiencyWarning output is expected noise; read the final OK/FAILED line.

## Architecture

Core pipeline in `src/` (an instance is a JSON dict: `schema_version: 1`, `objective: "min_active_hosts"`, `tasks`/`hosts` with integer `cpu`/`ram`):

- `placement.py`: input validation and ground-truth evaluation of a placement (feasibility, host count).
- `qubo.py`: `build_qubo` turns an instance into a QUBO bundle (assignment + capacity penalties with binary slack); `decode_qubo`, `energy_parts`, `exact_qubo_reference` (brute force for small sizes).
- `ising.py`: QUBO to Ising operator, scaling, sample decoding.
- `qaoa_optimizer.py`, `qaoa_experiment.py`: COBYLA-recorded QAOA runs on Aer.
- `two_host_encoding.py`, `three_host_encoding.py`: alternative compact encodings; `domain_wall_mixer.py`: domain-wall encoding with a constraint-preserving mixer for the fixed 5 task x 3 host case (25 qubits).
- `classical_baselines.py`: First Fit, BFD, MILP (OR-Tools).

Experiment layer: each `*_campaign.py` / `*_runner.py` / `domain_wall_training.py` module implements one notebook's frozen experiment. Shared pattern: create a campaign folder with an identity (input hash, QUBO fingerprint, runtime versions, and the SHA256 of every `src/*.py`), run stages with resource/time guards, record each stage's JSON + hash, support resume/lock/recovery, then summarize and export a ZIP. Notebooks are thin drivers over these modules. `experiments/*.py` are standalone validation scripts.

Data:
- `data/instances/`: small hand-built inputs (p0/p1/p3); `data/benchmarks/<name>/`: frozen datasets and protocols (e.g. `nt409_validation5x3_v1/dataset.json` with dev case `a3_dev_n5` and validation cases `v5x3_1..3`).
- `data/reference_results/phase*/`: committed raw run outputs. `N27_ACTIVE.json`, `N28_ACTIVE.json` and `N29_ACTIVE.json` point to the active run folder, and later notebooks re-verify those runs by hash.
- `validation/`, `verification/`: logs and evidence for each delivery; `handoff/`: the branch A handoff package (snapshot copies; edit the originals, not these).

## Rules that are easy to break

- Campaign resume and later notebooks check the SHA256 of `src/*.py`, input files, and runtime package versions. Editing any `src/` file, or upgrading packages, invalidates existing campaigns. New notebook steps add new modules and do not modify existing `src/` files or earlier notebooks' results.
- Never regenerate, re-select, or move frozen datasets or `reference_results` folders, and never repoint `*_ACTIVE.json`. Protocols are fixed before running (penalties, depth p, seeds, shots, budgets); do not change them inside a step.
- Solvers receive only the task/host input. Brute-force optima are oracles for checking results after solving, never inputs or warm starts.
- Keep failed, interrupted, and zero-solution runs in the record; do not filter them out.
