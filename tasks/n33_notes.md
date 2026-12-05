# N33 build and pilot

## Files

- `experiments/hard/qaoa_circuits.py`: scaled Q-DW-UP QAOA, standard X and valid domain wall variants, Aer statevector.
- `experiments/hard/qaoa_campaign.py`: frozen protocol, exact scoring cache, resumable five-tier runner, status, summary, pilot.
- `tests/test_hard_qaoa.py`: circuit, Ising, scoring, resume, oracle boundary checks.
- `data/reference_results/phase7_hard/n33_qaoa/protocol.json`: frozen. N32 SHA256 and source hashes recorded.
- `tasks/n33_pilot.json`: 12 pilot records. No official campaign run started.

## Pilot, this machine

| Level | Qubits | Variant | p=1 s/run | p=1 evals | p=2 s/run | p=2 evals | peak RSS MB |
|---|---:|---|---:|---:|---:|---:|---:|
| L0 | 13 | standard_x | 2.75 | 109 | 3.71 | 200 | 183 |
| L0 | 13 | valid_dw | 0.73 | 37 | 4.18 | 173 | 184 |
| L1 | 15 | standard_x | 0.80 | 39 | 4.37 | 200 | 192 |
| L1 | 15 | valid_dw | 1.00 | 48 | 6.01 | 200 | 192 |
| L2 | 19 | standard_x | 6.39 | 77 | 22.13 | 200 | 265 |
| L2 | 19 | valid_dw | 11.11 | 82 | 38.39 | 200 | 265 |

Seconds per energy evaluation: exact values in `tasks/n33_pilot.json` (`seconds_per_energy_evaluation`). The 200-evaluation cap is full; COBYLA may converge earlier. Pilot uses the same fixed beta/gamma starting rule and seed-zero final shots as the campaign.

| Tier | Unique runs | ETA hours |
|---:|---:|---:|
| 1 | 240 | 0.56 |
| 2 | 300 | 1.35 |
| 3 | 300 | 0.84 |
| 4 | 120 | 0.28 |
| 5 | 300 | 0.36 |
| Total | 1260 | 3.39 |

Tier 4 p=3 has no direct pilot run: ETA uses same-level p=2 measurements. It is likely low. These estimates omit disk and machine contention during the campaign. L3/L4 are emitted as `BLOCKED` by summarize.

## Commands, repo root

```powershell
$python = 'C:/Users/dotha/anaconda3/envs/quantumlab/python.exe'
& $python -m unittest tests.test_hard_qaoa
& $python -m experiments.hard.qaoa_campaign freeze       # already done; refuses overwrite
& $python -m experiments.hard.qaoa_campaign pilot        # already done; no official run rows
& $python -m experiments.hard.qaoa_campaign status
& $python -m experiments.hard.qaoa_campaign run --max-minutes 480 --tier 5
& $python -m experiments.hard.qaoa_campaign summarize
```

## Open issues

- Tier 4 ETA needs actual p=3 measurements; monitor `status` after it starts.
- RSS cap and time guard are checked between native Aer calls. One native call cannot be interrupted at its boundary.
- Pilot raw JSON is stored at `tasks/n33_pilot.json`; the working temporary folder is removed after the pilot.
