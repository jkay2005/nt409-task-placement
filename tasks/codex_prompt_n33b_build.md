# Task N33b-build: classical RL for general N x M placement (repo E:/nt409-task-placement, branch rl_followup)

Build code + tests + a smoke run ONLY. Do NOT start the long official training (Claude launches it later).
Another Codex task is concurrently writing experiments/hard/encoding*.py and tests/test_hard_encoding.py: do not touch those files.

Read first: CLAUDE.md, experiments/rl_5x3/{env,agents,data,official,tune,evaluate}.py, N30_VALIDATION.md, data/reference_results/phase6_rl5x3/ protocol files,
experiments/hard/instances.py (generate_instance, SEED_RANGES, load_solver_input), data/benchmarks/nt409_hard_v1/{protocol,dataset,validation,labels}.json.

## Hard rules
- Do not edit src/, experiments/rl_5x3/, old notebooks, data/reference_results/* existing folders, data/benchmarks/*, *_ACTIVE.json. No new deps.
- Interpreter C:/Users/dotha/anaconda3/envs/quantumlab/python.exe. unittest from repo root. Do not commit or push.
- Never train or tune on dataset.json (test). Train cases come from the N31 train seed range [3000000,4000000) via generate_instance (accept only MILP-optimal-solvable, same acceptance rule as N31); validation.json for monitoring only.
- MILP optimum is used only for scoring after the policy acts, never as policy input or reward shaping.

## Build `experiments/rl_hard/`
- env.py: general N x M env padded to N_max=10, M_max=4 with action masks (padded hosts and capacity-violating hosts masked). Same reward/gamma/episode semantics as rl_5x3 (reward = -active hosts, gamma 1). Task order like rl_5x3.
- agents.py: SAME three algorithms and SAME locked hyperparameters as N30 (Linear Q, Double DQN, PPO; read configs from the phase6 protocol file, record its SHA256). Linear Q uses size-independent per (task, host) features; DQN/PPO input/output sized for the padded shape with masking. Import from rl_5x3 where possible instead of copying.
- data.py: train-case stream (seeded, all levels L0-L4 mixed uniformly by level/rho/correlation cell), deterministic per seed; cache generated train cases to a file under the run folder with SHA256.
- official.py: CLI `python -m experiments.rl_hard.official {freeze,run,status,evaluate}`:
  - freeze: writes data/reference_results/phase7_hard/n33b_rl/protocol.json (refuse overwrite): algorithms, configs (from N30), train_steps (default 300000, same as N30), seeds [70,71,72] (3 seeds), N_max/M_max, train seed range, source SHA256 of experiments/rl_hard/*.py and rl_5x3/*.py, package versions, dataset hashes.
  - run: sequential, ONE process, one (agent, seed) at a time, order dqn,ppo,linear_q x seeds. Resumable: per-run ledger JSON + periodic checkpoint (every 25000 steps, model + optimizer + RNG state + step) written atomically (tmp file then os.replace); rerunning the same command resumes from the last checkpoint and skips finished runs. Record train wall time, peak RSS, curve on validation (every 25000 steps, greedy, no weight updates).
    Options --only agent:seed, --max-minutes N (stop cleanly at a checkpoint after N minutes). Lock file to prevent two concurrent runners; stale-lock recovery.
  - evaluate: greedy policy on all 120 test cases (dataset.json), no weight updates. Write results.csv in the same long format N33 will use:
    instance_id, level, rho_target, correlation, trap, policy (linear_q/dqn/ppo), seed, hosts, feasible, milp_hosts, gap, optimal, time_s, peak_rss_mb, qubits (empty).
    Also FirstFit, BFD, MILP rows (via src/classical_baselines) and masked random (exact expectation or 100 samples, document which) so the table is complete.
  - status: prints progress of every run.
- tests/test_rl_hard.py (< 90 s): env masks (padded and capacity), env on a 5x3 case reproduces rl_5x3 env rewards for the same action sequence, checkpoint save/resume gives identical continuation (tiny steps), evaluate never updates weights, train/test seed ranges disjoint.
- Smoke run: freeze into a TEMP folder (not the real one), run each agent 2000 steps, evaluate on 5 test cases; report time per 1000 steps per agent so Claude can size the overnight run. Measure and report estimated full time for 3 agents x 3 seeds x 300000 steps.
- Write tasks/n33b_notes.md (short): what was built, smoke timings, estimated official runtime, commands to run.

Final report: files, test last line, smoke timings, estimate, open issues.
