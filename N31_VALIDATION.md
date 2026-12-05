# N31 validation — generator n31_v2

## Protocol

Levels: L0=5×3, L1=6×3, L2=8×3, L3=8×4, L4=10×4 (tasks × hosts). Each level has rho targets 0.60, 0.75, 0.90 and `pos`/`anti` demand correlation. Test has four cases per cell (120 total); validation has 200 total. Seed ranges are disjoint. Rho remains the larger of total CPU demand / CPU capacity and total RAM demand / RAM capacity. Bounded weighted apportionment assigns task demand in 1..8, with matching weights for `pos` and reversed weights for `anti`. A draw enters a dataset only if Pearson r has the requested sign and magnitude ≥0.60, its duplicate (CPU,RAM) pair rate is <0.40, and MILP status is `optimal`. Instance and cell means are recorded in `stats.json`.

## Test outcomes

| Level | Trap count / 24 | Trap rate | Q-std min/median/max | Q-DW min/median/max | Q-DW-UP min/median/max |
|---|---:|---:|---:|---:|---:|
| L0 | 13 | 54.2% | 42/42/42 | 37/37/37 | 13/13/13 |
| L1 | 9 | 37.5% | 45/45/45 | 39/39/39 | 15/15/15 |
| L2 | 9 | 37.5% | 51/51/51 | 43/43/43 | 19/19/19 |
| L3 | 15 | 62.5% | 68/68/68 | 60/60/60 | 28/28/28 |
| L4 | 10 | 41.7% | 76/76/76 | 66/66/66 | 34/34/34 |

The 27-qubit line marks the statevector budget. Q-std and Q-DW exceed it at all levels; Q-DW-UP exceeds it at L3 and L4. The qubit figure labels each median and marks exceeded bars `BLOCKED`. The heuristic figure counts every instance in four mutually exclusive outcomes: optimal, +1 host, +2 or more, or no placement. FirstFit and BFD each have n=24 per level.

| Level | Traps: 0.60 pos/anti | 0.75 pos/anti | 0.90 pos/anti |
|---|---:|---:|---:|
| L0 | 3/2 | 0/4 | 1/3 |
| L1 | 2/3 | 0/1 | 1/2 |
| L2 | 0/3 | 0/1 | 1/4 |
| L3 | 0/3 | 3/2 | 3/4 |
| L4 | 0/0 | 2/2 | 3/3 |

## Demand diversity, test cell means

Each entry is Pearson r / duplicate-pair rate. Four instances per cell. Full precision and validation means are in `stats.json`.

| Level | 0.60 pos | 0.60 anti | 0.75 pos | 0.75 anti | 0.90 pos | 0.90 anti |
|---|---:|---:|---:|---:|---:|---:|
| L0 | +0.97 / .10 | −0.96 / .15 | +0.98 / .10 | −0.97 / .20 | +0.93 / .05 | −0.85 / .05 |
| L1 | +0.94 / .29 | −0.87 / .25 | +0.99 / .25 | −0.98 / .12 | +0.97 / .17 | −0.97 / .12 |
| L2 | +0.94 / .31 | −0.92 / .34 | +0.96 / .31 | −0.91 / .31 | +0.93 / .31 | −0.96 / .25 |
| L3 | +0.91 / .28 | −0.95 / .31 | +0.97 / .28 | −0.93 / .25 | +0.99 / .22 | −0.91 / .22 |
| L4 | +0.91 / .30 | −0.84 / .28 | +0.96 / .28 | −0.92 / .25 | +0.94 / .28 | −0.97 / .28 |

## Rejections and checks

Test rejected 192 diversity draws and 54 MILP-infeasible draws. Validation rejected 321 diversity draws and 61 MILP-infeasible draws. Total rejected: 628. `stats.json` retains seed and reason for each rejection. All 12 QAOA candidate slots were filled; no missing cells. Build took 5.282 seconds (rebuilt after figure fixes; dataset, validation, labels and protocol byte-identical to the first build). `python -m unittest tests.test_hard_instances tests.test_replot_legacy` passed 10/10 tests under `quantumlab`.

Synthetic cases remain seed-separated rather than structurally deduplicated across splits. No QAOA or RL run is included. Figure files and data hashes are in the manifests.
