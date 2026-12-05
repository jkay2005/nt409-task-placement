"""Exact QAOA circuits for the frozen Q-DW-UP encoding."""
import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import Parameter
from qiskit.circuit.library import QAOAAnsatz
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_aer import AerSimulator

from src.ising import build_ising, scale_ising


def valid_initial(n, m):
    width = m - 1
    circuit = QuantumCircuit(n * width + m)
    amplitudes = np.zeros(1 << width)
    for host in range(m):
        amplitudes[(1 << host) - 1] = 1 / np.sqrt(m)
    for task in range(n):
        circuit.initialize(amplitudes, list(range(task * width, (task + 1) * width)))
    circuit.h(range(n * width, n * width + m))
    return circuit


def valid_mixer(n, m):
    width = m - 1
    beta = Parameter('beta_domain')
    circuit = QuantumCircuit(n * width + m)
    for task in range(n):
        base = task * width
        for k in range(width):
            controls = []
            if k:
                controls.append(base + k - 1)
            if k < width - 1:
                circuit.x(base + k + 1)
                controls.append(base + k + 1)
            if controls:
                circuit.mcrx(2 * beta, controls, base + k)
            else:
                circuit.rx(2 * beta, base + k)
            if k < width - 1:
                circuit.x(base + k + 1)
    circuit.rx(2 * beta, range(n * width, n * width + m))
    return circuit


class Evaluator:
    def __init__(self, bundle, p, variant, threads=4):
        if variant not in ('standard_x', 'valid_dw') or p < 1:
            raise ValueError('Unknown variant or depth')
        self.nbits = bundle['qubo'].get_num_vars()
        raw, self.offset = build_ising(bundle)
        operator, self.scaling = scale_ising(raw, method='max_abs')
        n, m = bundle['n'], bundle['m']
        initial = valid_initial(n, m) if variant == 'valid_dw' else None
        mixer = valid_mixer(n, m) if variant == 'valid_dw' else None
        ansatz = QAOAAnsatz(operator, reps=p, initial_state=initial, mixer_operator=mixer)
        self.names = [str(x) for x in ansatz.parameters]
        if len(self.names) != 2 * p:
            raise ValueError('Unexpected parameter count')
        self.backend = AerSimulator(method='statevector', device='CPU', precision='double',
                                    max_parallel_threads=threads, max_parallel_experiments=1,
                                    max_memory_mb=4096)
        manager = generate_preset_pass_manager(optimization_level=1, backend=self.backend,
                                               seed_transpiler=2200)
        compiled = manager.run(ansatz)
        if (compiled.layout is not None and
                compiled.layout.final_index_layout() != list(range(self.nbits))):
            raise ValueError('Nonidentity qubit layout')
        if [str(x) for x in compiled.parameters] != self.names:
            raise ValueError('Parameter order changed')
        self.depth = compiled.depth()
        self.gates = dict(compiled.count_ops())
        self.circuit = compiled.copy()
        self.circuit.save_probabilities(label='probabilities')

    def probabilities(self, point):
        if len(point) != len(self.names) or not np.isfinite(point).all():
            raise ValueError('Invalid point')
        result = self.backend.run(self.circuit.assign_parameters(point), shots=1).result()
        if not result.success:
            raise RuntimeError(str(result.status))
        values = np.asarray(result.data(0)['probabilities'], dtype=np.float64)
        if values.size != 1 << self.nbits or not np.isclose(values.sum(), 1, atol=1e-9):
            raise ValueError('Invalid probabilities')
        return values
