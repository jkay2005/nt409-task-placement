import inspect
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Operator, Statevector

from experiments.hard.encoding import build_dw_up
from experiments.hard.qaoa_circuits import Evaluator, valid_initial, valid_mixer
from experiments.hard import qaoa_campaign as campaign
from src.domain_wall_mixer import mix_pair
from src.ising import build_ising, ising_energy


def case(n, m):
    return {'schema_version': 1, 'instance_id': f'test_{n}_{m}', 'objective': 'min_active_hosts',
            'tasks': [{'id': f't{i}', 'cpu': 1, 'ram': 1} for i in range(n)],
            'hosts': [{'id': f'h{i}', 'cpu': n, 'ram': n} for i in range(m)]}


class HardQAOATests(unittest.TestCase):
    def test_domain_preserved(self):
        for n, m in ((4, 3), (3, 4)):
            bundle = build_dw_up(case(n, m), A=4, lam1=4, lam2=8)
            evaluator = Evaluator(bundle, 1, 'valid_dw')
            rng = np.random.default_rng(n + m)
            for _ in range(2):
                probabilities = evaluator.probabilities(rng.uniform(-2, 2, 2))
                width = m - 1
                ids = np.arange(probabilities.size)
                valid = np.ones(ids.size, dtype=bool)
                for task in range(n):
                    for k in range(width - 1):
                        valid &= ((ids >> (task * width + k + 1)) & 1) <= ((ids >> (task * width + k)) & 1)
                self.assertAlmostEqual(float(probabilities[valid].sum()), 1., delta=1e-9)

    def test_m3_assignment_block_matches_old(self):
        angle = .37
        new = valid_mixer(1, 3).assign_parameters([angle])
        old = QuantumCircuit(5)
        mix_pair(old, 0, 1, angle)
        old.rx(2 * angle, range(2, 5))
        self.assertTrue(np.allclose(Operator(new).data, Operator(old).data, atol=1e-10))
        initialized = Statevector.from_instruction(valid_initial(1, 3)).data
        old_init = QuantumCircuit(5)
        old_init.ry(2 * np.arccos(1 / np.sqrt(3)), 0)
        old_init.cry(np.pi / 2, 0, 1)
        old_init.h(range(2, 5))
        self.assertTrue(np.allclose(initialized, Statevector.from_instruction(old_init).data, atol=1e-10))

    def test_ising_and_metrics(self):
        instance = case(1, 2)
        bundle = build_dw_up(instance, A=4, lam1=4, lam2=8)
        operator, offset = build_ising(bundle)
        for integer in range(1 << bundle['qubo'].get_num_vars()):
            bits = (integer >> np.arange(bundle['qubo'].get_num_vars())) & 1
            self.assertAlmostEqual(ising_energy(operator, offset, bits),
                                   bundle['qubo'].objective.evaluate(bits), places=8)
        with tempfile.TemporaryDirectory() as folder:
            data = campaign.classification(instance, 1, {'A': 4, 'lam1': 4, 'lam2': 8}, Path(folder))
            probabilities = np.arange(1, len(data['energy']) + 1, dtype=float)
            probabilities /= probabilities.sum()
            got = campaign.metrics(probabilities, data)
            for field, mask in (('p_domain', 'domain'), ('p_feasible', 'feasible'),
                                ('p_opt', 'optimal'), ('p_ground', 'ground')):
                self.assertAlmostEqual(got[field], sum(probabilities[i] for i, yes in enumerate(data[mask]) if yes))
            self.assertAlmostEqual(got['p_opt_given_feasible'], got['p_opt'] / got['p_feasible'])

    def test_resume_and_stale_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            item = {'tier': 1, 'case': 'x', 'variant': 'valid_dw', 'p': 1, 'seed': 0}
            protocol = {'matrix': [item], 'min_available_gib': 0}
            path = campaign.path_for(item, root)
            campaign.write(path, {'status': 'done', 'attempt': 1})
            campaign.write(root / 'ledger.json', {})
            campaign.write(root / 'run.lock', {'pid': 999999999})
            with (patch.object(campaign, 'OUTPUT', root), patch.object(campaign, 'checked', return_value=protocol),
                  patch.object(campaign, 'run_one', side_effect=AssertionError('must skip'))):
                with patch.object(campaign, 'BENCH', root):
                    campaign.write(root / 'dataset.json', [{'instance_id': 'x'}])
                    campaign.write(root / 'labels.json', {'test': {'x': {}}})
                    campaign.run(tier=1)
            self.assertFalse((root / 'run.lock').exists())
            self.assertEqual(campaign.read(path)['status'], 'done')

    def test_no_oracle_in_builder_signatures(self):
        for function in (valid_initial, valid_mixer, Evaluator.__init__):
            self.assertNotIn('milp', inspect.signature(function).parameters)
            self.assertNotIn('optimum', inspect.signature(function).parameters)


if __name__ == '__main__':
    unittest.main()
