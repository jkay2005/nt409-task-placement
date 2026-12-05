# N33b RL hard build

Built padded 10×4 placement environment, N30 Linear Q/Double DQN/PPO agents with locked configs, deterministic N31 train case cache, resumable single-process runner, validation curve, and full evaluation CSV. Test rows use 100 masked-random samples per case; each sample is a separate CSV row. MILP labels enter only validation and test scoring.

Smoke (artifacts not committed): 2,000 steps, seed 70 each, five test cases. Measured training wall time per 1,000 steps: DQN 2.70 s, PPO 2.01 s, Linear Q 2.73 s. Linear extrapolation for nine 300,000-step runs: about 1.86 hours, excluding initial 30-case MILP cache generation and full validation/test evaluation. Larger DQN replay and periodic checkpoint serialization may increase this estimate.

Official commands (repo root, `C:/Users/dotha/anaconda3/envs/quantumlab/python.exe`):

```
python -m experiments.rl_hard.official freeze
python -m experiments.rl_hard.official run --max-minutes 600
python -m experiments.rl_hard.official status
python -m experiments.rl_hard.official evaluate
```

`run` resumes at the last 25,000-step checkpoint; `--only dqn:70` selects one run. Do not use the smoke folder for official results.

Claude review: train set raised from 30 to 600 cases (TRAIN_COUNT, recorded in protocol as train_count), duplicate seeds blocked. N30 used up to 600 train cases.
