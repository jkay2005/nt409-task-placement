# N34 build

- Files: `experiments/hard/tractability.py`, `tests/test_tractability.py`, this note.
- Test: `C:/Users/dotha/anaconda3/envs/quantumlab/python.exe -m unittest tests.test_tractability` (tiny, under 16 qubits; expected under 60 s).
- Run later, when overnight campaigns finish: `C:/Users/dotha/anaconda3/envs/quantumlab/python.exe -m experiments.hard.tractability run`.
- Sweep runtime depends on 20–26 qubit Aer calls and available RAM; allow hours. No N34 sweep executed during build.
