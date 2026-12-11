"""N38 decision-version QAOA: encoding, exact simulation and search loop."""
import inspect
from pathlib import Path
import tempfile
import unittest

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import Parameter
from qiskit.circuit.library import QAOAAnsatz
from qiskit.quantum_info import Statevector

from experiments.hard3 import campaign
from experiments.hard3.decision import (SubsetEvaluator, bundle, enumerate_subset, lower_bound, optimize,
                                        sample, search, subsets)
from src.ising import build_ising, ising_energy, scale_ising


def make_case(tasks, hosts, name='t'):
    return {'schema_version': 1, 'objective': 'min_active_hosts', 'instance_id': name,
            'tasks': [{'id': f't{i}', 'cpu': c, 'ram': r} for i, (c, r) in enumerate(tasks)],
            'hosts': [{'id': f'h{i}', 'cpu': c, 'ram': r} for i, (c, r) in enumerate(hosts)]}


def reference_probabilities(case, subset, p, point):
    """Independent full-register circuit: domain-wall initial state and mixer, no y qubits."""
    n, k = len(case['tasks']), len(subset)
    width = k - 1
    raw, _ = build_ising(bundle(case, subset))
    operator, _ = scale_ising(raw, method='max_abs')
    initial = QuantumCircuit(n * width)
    amplitudes = np.zeros(1 << width)
    for host in range(k):
        amplitudes[(1 << host) - 1] = 1 / np.sqrt(k)
    for task in range(n):
        initial.prepare_state(amplitudes, list(range(task * width, (task + 1) * width)))
    beta = Parameter('beta_domain')
    mixer = QuantumCircuit(n * width)
    for task in range(n):
        base = task * width
        for b in range(width):
            controls = [base + b - 1] if b else []
            if b < width - 1:
                mixer.x(base + b + 1)
                controls.append(base + b + 1)
            if controls:
                mixer.mcrx(2 * beta, controls, base + b)
            else:
                mixer.rx(2 * beta, base + b)
            if b < width - 1:
                mixer.x(base + b + 1)
    ansatz = QAOAAnsatz(operator, reps=p, initial_state=initial, mixer_operator=mixer)
    return Statevector(ansatz.assign_parameters(point)).probabilities()


class DecisionTest(unittest.TestCase):
    def test_lower_bound_and_subsets(self):
        case = make_case([(5, 1), (5, 1), (5, 1)], [(10, 10), (8, 8), (6, 6), (12, 2)])
        self.assertEqual(lower_bound(case), 2)  # CPU 15: 12+10
        self.assertEqual(subsets(case, 2), [(0, 1), (0, 3), (0, 2), (1, 3), (2, 3)])
        self.assertNotIn((1, 2), subsets(case, 2))  # 8+6 < 15 CPU
        self.assertEqual(subsets(case, 4), [(0, 1, 2, 3)])

    def test_energy_matches_qubo_and_ising(self):
        rng = np.random.default_rng(38)
        case = make_case([(3, 2), (2, 4), (4, 1), (1, 3)], [(6, 6), (5, 7), (7, 5)])
        for subset in ((0, 1, 2), (2, 0), (1, 2)):
            b = bundle(case, subset)
            raw, offset = build_ising(b)
            d = enumerate_subset(case, subset)
            evaluator = SubsetEvaluator(case, subset, d['energy'], 1)
            self.assertEqual(len(d['energy']), len(subset) ** 4)
            for position in rng.choice(len(d['energy']), 10, replace=False):
                bits = (int(d['index'][position]) >> np.arange(evaluator.qubits)) & 1
                self.assertAlmostEqual(d['energy'][position], b['qubo'].objective.evaluate(bits), places=9)
                self.assertAlmostEqual(evaluator.energy[position],
                                       ising_energy(raw, offset, bits).real / evaluator.scaling['scale']
                                       - offset / evaluator.scaling['scale'], places=9)

    def test_feasibility_and_used_hosts(self):
        case = make_case([(4, 4), (4, 4)], [(5, 5), (8, 8)])
        d = enumerate_subset(case, (0, 1))
        # code = host_t0 + 2*host_t1: (0,0) both on h0 overflow; (1,1) both on h1 fits.
        self.assertEqual(d['feasible'].tolist(), [False, True, True, True])
        self.assertEqual(d['used'].tolist(), [1, 2, 2, 1])

    def test_exact_against_statevector(self):
        rng = np.random.default_rng(409)
        case = make_case([(3, 2), (2, 4), (4, 1), (1, 3)], [(6, 6), (5, 7), (7, 5), (6, 5)])
        for subset in ((0, 1), (0, 1, 2), (0, 1, 2, 3)):
            n = 3 if len(subset) == 4 else 4
            small = make_case([(t['cpu'], t['ram']) for t in case['tasks'][:n]],
                              [(h['cpu'], h['ram']) for h in case['hosts']])
            d = enumerate_subset(small, subset)
            for p in (1, 2):
                point = rng.uniform(-1, 1, 2 * p)
                full = reference_probabilities(small, subset, p, point)
                mine = SubsetEvaluator(small, subset, d['energy'], p).probabilities(point)
                with self.subTest(subset=subset, p=p):
                    self.assertLessEqual(float(np.max(np.abs(mine - full[d['index'].astype(np.int64)]))), 1e-10)
                    self.assertLessEqual(abs(1 - float(full[d['index'].astype(np.int64)].sum())), 1e-10)

    def test_optimize_records_expectation(self):
        case = make_case([(3, 2), (2, 4), (4, 1)], [(6, 6), (5, 7), (7, 5)])
        d = enumerate_subset(case, (0, 1, 2))
        evaluator = SubsetEvaluator(case, (0, 1, 2), d['energy'], 1)
        result = optimize(evaluator, maxiter=5)
        self.assertAlmostEqual(result['scaled_energy'], evaluator.expectation(result['point']), places=9)
        self.assertLessEqual(result['nfev'], 5)

    def test_sample_accepts_only_checked_shots(self):
        case = make_case([(4, 4), (4, 4)], [(5, 5), (8, 8)])
        d = enumerate_subset(case, (0, 1))
        only_bad = sample([1, 0, 0, 0], d, 0, (0, 1))
        self.assertFalse(only_bad['found'])
        good = sample([.25] * 4, d, 0, (0, 1))
        self.assertTrue(good['found'])
        self.assertTrue(d['feasible'][good['code']])
        self.assertEqual(good, sample([.25] * 4, d, 0, (0, 1)))

    def test_search_raises_k_and_keeps_attempts(self):
        case = make_case([(6, 6), (6, 6), (6, 6)], [(10, 10), (10, 10), (10, 10), (12, 12)])
        seen = []

        def solve(subset):
            seen.append(subset)
            return {'found': len(subset) == 3, 'code': 0, 'used': 3}
        result = search(case, solve)
        self.assertEqual(lower_bound(case), 2)
        self.assertEqual(result['k'], 3)
        self.assertEqual(len(result['attempts']), len(subsets(case, 2)) + 1)
        self.assertEqual(seen[:len(subsets(case, 2))], subsets(case, 2))
        self.assertEqual(search(case, lambda s: {'found': False})['found'], False)

    def test_solve_case_methods_agree_with_exhaustive(self):
        case = make_case([(5, 2), (4, 3), (3, 5), (2, 6), (4, 4)], [(10, 9), (9, 10), (8, 8), (11, 8)])
        exhaustive = campaign.solve_case(case, 'exhaustive', 0)['seeds']['all']
        self.assertTrue(exhaustive['found'])
        for method, p in (('p0', 0), ('qaoa', 1)):
            result = campaign.solve_case(case, method, p)
            for seed, outcome in result['seeds'].items():
                with self.subTest(method=method, seed=seed):
                    self.assertTrue(outcome['found'])
                    self.assertGreaterEqual(outcome['hosts'], exhaustive['hosts'])
            if method == 'qaoa':
                self.assertGreaterEqual(result['qaoa_runs'], 1)

    def test_solvers_never_read_labels(self):
        for function in (campaign.solve_case, campaign.run_one, campaign.run):
            self.assertNotIn('labels', inspect.getsource(function))

    def test_freeze_and_run_one_case(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'n38'
            protocol = campaign.freeze(output)
            self.assertEqual(len(protocol['cases']), 96)
            self.assertEqual(len(protocol['matrix']), 4 * 96)
            with self.assertRaises(FileExistsError):
                campaign.freeze(output)
            first = protocol['matrix'][0]
            campaign.write(output / 'protocol.json', dict(protocol, matrix=[first]))
            campaign.run(1, output=output)
            report = campaign.read(campaign.path_for(first, output))
            self.assertEqual(report['status'], 'done')
            self.assertIn('diagnostics', report)


if __name__ == '__main__':
    unittest.main()
