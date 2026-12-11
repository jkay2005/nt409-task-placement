"""Direction B: knapsack QUBO, exact simulator against Qiskit, loop rules and campaign statistics."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit.library import PauliEvolutionGate
from qiskit.quantum_info import Statevector

from experiments.knapsack_b import campaign
from experiments.knapsack_b.core import (QAOASim, ground_state_match, host_order, solve, states,
                                         step_program, step_tables)
from src.ising import build_ising
from src.placement import evaluate_placement


def case(tasks, hosts):
    return {'schema_version': 1, 'objective': 'min_active_hosts', 'instance_id': 'toy',
            'tasks': [{'id': f't{i}', 'cpu': c, 'ram': r} for i, (c, r) in enumerate(tasks)],
            'hosts': [{'id': f'h{i}', 'cpu': c, 'ram': r} for i, (c, r) in enumerate(hosts)]}


class QUBOTest(unittest.TestCase):
    def test_energy_table_matches_quadratic_program(self):
        rng = np.random.default_rng(409)
        for n in (1, 4, 7):
            demand = rng.integers(1, 6, (n, 2)).astype(float)
            capacity = rng.integers(8, 13, 2).astype(float)
            energy, feasible, fill = step_tables(demand, capacity, 4)
            qp = step_program(demand, capacity, 4)
            for index, bits in enumerate(states(n)):
                self.assertAlmostEqual(energy[index], qp.objective.evaluate(bits), places=10)
                self.assertEqual(feasible[index], bits.any() and (bits @ demand <= capacity).all())

    def test_simulator_matches_qiskit_statevector(self):
        rng = np.random.default_rng(7)
        demand = rng.integers(1, 6, (5, 2)).astype(float)
        capacity = np.array([10., 9.])
        for p in (1, 2, 3):
            sim = QAOASim(demand, capacity, 4, p)
            angles = rng.uniform(-np.pi, np.pi, 2 * p)
            raw, _ = build_ising({'qubo': step_program(demand, capacity, 4)})
            circuit = QuantumCircuit(5)
            circuit.h(range(5))
            for beta, gamma in zip(angles[:p], angles[p:]):
                circuit.append(PauliEvolutionGate(raw / sim.scaling['scale'], time=gamma), range(5))
                circuit.rx(2 * beta, range(5))
            expected = Statevector(circuit).probabilities()
            self.assertLess(np.abs(sim.probabilities(angles) - expected).max(), 1e-10)

    def test_large_alpha_overfills_ground_state(self):
        rows = ground_state_match(case([(6, 6), (6, 6)], [(10, 10), (10, 10)]), 20)
        self.assertFalse(rows[0]['ground_feasible'])
        # alpha=4 still prefers 20% overfill to 40% underfill here; alpha=2 does not.
        self.assertFalse(ground_state_match(case([(6, 6), (6, 6)], [(10, 10), (10, 10)]), 4)[0]['match'])
        self.assertTrue(ground_state_match(case([(6, 6), (6, 6)], [(10, 10), (10, 10)]), 2)[0]['match'])


class LoopTest(unittest.TestCase):
    def test_host_order_by_normalized_capacity(self):
        self.assertEqual(host_order(case([(1, 1)], [(8, 9), (12, 8), (12, 12), (12, 12)])), [2, 3, 1, 0])

    def test_methods_return_feasible_placements(self):
        toy = case([(4, 3), (5, 6), (3, 2), (6, 5), (2, 2)], [(10, 10), (10, 10), (10, 10)])
        exact = solve(toy, 'exact', 4)
        self.assertEqual(exact['hosts'], 2)
        for method, p in (('exact', None), ('p0', None), ('qaoa', 1), ('qaoa', 2)):
            result = solve(toy, method, 4, p, seed=0)
            self.assertEqual(result['status'], 'PLACED')
            check = evaluate_placement(toy, np.array(result['placement']))
            self.assertTrue(check['feasible'])
            self.assertEqual(check['objective'], result['hosts'])
        self.assertGreater(solve(toy, 'qaoa', 4, 1)['nfev'], 0)

    def test_fallback_places_largest_fitting_task(self):
        toy = case([(9, 9), (10, 10), (8, 8)], [(10, 10)] * 3)
        for seed in range(50):
            result = solve(toy, 'p0', 4, seed=seed, shots=1)
            if result['steps'][0]['source'] == 'fallback':
                self.assertEqual(result['steps'][0]['chosen'], [1])
                self.assertGreaterEqual(result['fallbacks'], 1)
                return
        self.fail('no fallback in 50 seeds')

    def test_unplaceable_task_is_recorded(self):
        result = solve(case([(11, 1), (2, 2)], [(10, 10), (10, 10)]), 'exact', 4)
        self.assertEqual(result['status'], 'NOT_PLACED')
        self.assertIsNone(result['hosts'])
        self.assertEqual(result['unplaced'], [0])
        self.assertEqual([s['source'] for s in result['steps']], ['exact', 'skip'])


class CampaignTest(unittest.TestCase):
    def test_stage_sizes(self):
        self.assertEqual(len(campaign.cases('dev')), 88)
        self.assertEqual(len(campaign.cases('test')), 96)
        dev = {c['case']['instance_id'] for c in campaign.cases('dev')}
        self.assertFalse(dev & {c['case']['instance_id'] for c in campaign.cases('test')})
        self.assertLessEqual(max(len(c['case']['tasks']) for c in campaign.cases('test')), 10)

    def test_statistics(self):
        test = campaign.sign_test(np.array([1, 1, 1, .5, 0]), np.array([0, 0, .5, .5, 0]))
        self.assertEqual((test['wins'], test['losses'], test['ties']), (3, 0, 2))
        self.assertAlmostEqual(test['p'], .125)
        self.assertEqual(campaign.holm({'a': .01, 'b': .04, 'c': .03}), {'a': .03, 'b': .06, 'c': .06})

    def test_test_stage_freeze_and_summary_with_pending_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            campaign.write(root / 'alpha_selection.json', {'alpha': 3})
            campaign.write(root / 'config_selection.json', {'p': 2, 'shots': 64})
            protocol = campaign.freeze('test', root / 'test')
            labels = {campaign.label(r) for r in protocol['matrix']}
            self.assertEqual(labels, {'exact', 'p0_cap', 'p0_k16', 'p0_k64', 'p0_k1024',
                                      'qaoa_p2_k16', 'qaoa_p2_k64', 'qaoa_p2_k1024'})
            with self.assertRaises(FileExistsError):
                campaign.freeze('test', root / 'test')
            summary = campaign.summarize('test', root / 'test')
            self.assertEqual(summary['counts']['qaoa_p2_k64']['pending'], 96 * 3)
            self.assertEqual(summary['hypotheses']['H1']['ties'], 96)  # pending counts as not optimal
            self.assertGreater(summary['mean_rate']['best_ffbfd'], 0)

    def test_run_one_on_dev_case(self):
        item = campaign.cases('dev')[0]
        row = dict(benchmark=item['benchmark'], case=item['case']['instance_id'], method='qaoa', p=1, seed=0, shots=1024)
        report = campaign.run_one(row, item['case'], {'alpha': 4, 'maxiter': 200})
        self.assertEqual(report['status'], 'done', report.get('error'))


if __name__ == '__main__':
    unittest.main()
