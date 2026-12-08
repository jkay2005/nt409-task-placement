# Task: thin driver notebooks N31-N34 (repo E:/nt409-task-placement, branch rl_followup)

Repo rule: every step ships a notebook in notebooks/. N31-N34 are done as modules + frozen results + docs, but have no notebook.
Build READ-ONLY driver notebooks. They must NOT rerun QAOA, RL training, MILP over the dataset, the tractability sweep, or rebuild datasets.

Read: CLAUDE.md, notebooks/29_classical_baselines_validation.ipynb (style: Vietnamese markdown, short cells, kernelspec nt409-khiem),
N31_*.md, N32_*.md, N33_*.md, N33b_*.md, N34_*.md, tasks/scripts/n33_summarize_audited.py,
experiments/hard/{instances,encoding,encoding_study,qaoa_circuits,qaoa_campaign,tractability,figures,figures_n32}.py, experiments/hard_report.py,
experiments/rl_hard/official.py, experiments/hard_figures.py, data/reference_results/phase7_hard/*, data/benchmarks/nt409_hard_v1/*.

## Hard rules
- Do not edit any existing .py, src/, experiments/**, data/**, figures/**, docs, *_ACTIVE.json. Only create the 5 notebooks below. No new deps. No commit/push.
- Notebooks only verify and display: check SHA256 of inputs against the frozen manifests/protocols (fail loudly on mismatch), load CSV/JSON, show the tables from the *_VALIDATION.md docs recomputed from data, and display existing figures (IPython.display.Image of figures/.../*.png). No writes anywhere (no new files, no figure re-save).
- Allowed cheap live checks (< 30 s each): N31 regenerate ONE instance by seed in memory and compare to dataset.json; N32 build Q-DW-UP for one L0 test case and confirm energy of the MILP placement equals hosts + 0 penalty, and qubit counts table; N33 build the valid_dw circuit for one L0 case at fixed angles and confirm P_domain == 1; N33b load one checkpoint (.pt) and run greedy on 3 test cases, matching results.csv rows; N34 the guard refuses 28 qubits without allocating.
- N33 source-hash check: use the same audited logic as tasks/scripts/n33_summarize_audited.py (all frozen hashes unchanged; only listed extra files allowed) and print the extra file note.

## Notebooks (kernelspec display_name nt409-khiem, name python3; first cell sets cwd to repo root and sys.path)
- notebooks/31_hard_benchmark.ipynb: dataset, levels, rho/correlation cells, trap labels, figures/n31/*, N31a restyled legacy figures listed.
- notebooks/32_compact_encoding.ipynb: qubit table, frozen penalties A=4 lam1=4 lam2=8, test ground-state outcome table with false minima, figures/n32/*.
- notebooks/33_qaoa_hard_benchmark.ipynb: protocol, 1260 done / 1440 BLOCKED, audited source check, optimal rate table (all/trap/non-trap), win/tie/loss vs FF/BFD, amplification incl. the 930/1260 note, depth study, figures/n33/*; a "QAOA thua ở đâu" section.
- notebooks/33b_rl_hard.ipynb: protocol, train time/RSS, test table L0-L4, L0 sanity vs N30, checkpoint greedy check.
- notebooks/34_tractability.ipynb: qubit/memory table, measured vs theory, laptop limit answer, figures/n34/tractability.png.

Execute each with `C:/Users/dotha/anaconda3/envs/quantumlab/python.exe -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=300 <nb>` (kernel name python3 in quantumlab). All must run clean. Confirm `git status` shows only the 5 new notebooks after execution.

Final report: notebooks, run time each, any number that differs from the *_VALIDATION.md docs.
