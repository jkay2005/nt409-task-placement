# N31 hard task placement benchmark

Frozen output: `data/benchmarks/nt409_hard_v1/`. Figures: `figures/n31/`. Detailed counts and limits: [N31_VALIDATION.md](N31_VALIDATION.md).

Generator `n31_v2`: 120 test and 200 validation cases across five levels, three rho targets, and positive or negative task demand correlation. Task CPU and RAM are integers in 1..8; host capacities are 8..12. Only MILP optimal draws enter the datasets. `labels.json` is separate from solver input.

Rebuild into absent directories:

```powershell
C:/Users/dotha/anaconda3/envs/quantumlab/python.exe -m experiments.hard.instances --output data/benchmarks/nt409_hard_rebuild --figures figures/n31_rebuild
C:/Users/dotha/anaconda3/envs/quantumlab/python.exe -m unittest tests.test_hard_instances tests.test_replot_legacy
```

The CLI refuses to overwrite existing directories. The frozen `nt409_hard_v1` output was rebuilt after the generator and figure changes.
