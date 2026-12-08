"""Exact subspace and campaign regression checks."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from experiments.hard.encoding import build_dw_up
from experiments.hard.qaoa_circuits import Evaluator
from experiments.hard2 import campaign
from experiments.hard2 import baselines
from experiments.hard2.domain import enumerate_domain
from experiments.hard2.qaoa_transfer import decision, optimize
from experiments.hard2.subspace import BlockedMemory, DomainEvaluator, memory_guard
from src.ising import build_ising, ising_energy


def case(n, m):
    return {'schema_version': 1, 'objective': 'min_active_hosts', 'instance_id': f'test_{n}x{m}', 'size': 'S21', 'rho_target': .9,
            'correlation': 'anti', 'tasks': [{'id': f't{i}', 'cpu': 1, 'ram': 1} for i in range(n)],
            'hosts': [{'id': f'h{i}', 'cpu': n, 'ram': n} for i in range(m)]}


class QAOATest(unittest.TestCase):
    def test_exact_against_n33(self):
        rng = np.random.default_rng(409)
        for n, m in ((3, 3), (4, 3), (3, 4), (5, 3), (4, 4)):
            c = case(n, m)
            d = enumerate_domain(c, 1)
            bundle = build_dw_up(c, A=4, lam1=4, lam2=8)
            raw, _ = build_ising(bundle)
            scaled = DomainEvaluator(c, d['energy'], 1)
            for position in rng.choice(len(d['index']), 3, replace=False):
                bits = (int(d['index'][position]) >> np.arange(scaled.qubits)) & 1
                self.assertAlmostEqual(scaled.energy[position],
                                       ising_energy(raw, 0, bits) / scaled.scaling['scale'], places=9)
                self.assertAlmostEqual(d['energy'][position],
                                       bundle['qubo'].objective.evaluate(bits), places=9)
            for p in (1, 2):
                a = DomainEvaluator(c, d['energy'], p)
                b = Evaluator(bundle, p, 'valid_dw')
                point = rng.uniform(-1, 1, 2 * p)
                full = b.probabilities(point)
                selected = a.probabilities(point)
                with self.subTest(n=n, m=m, p=p):
                    self.assertLessEqual(float(np.max(np.abs(selected - full[d['index']]))), 1e-10)
                    self.assertLessEqual(abs(1 - float(full[d['index']].sum())), 1e-10)
                    self.assertLessEqual(abs(a.expectation(point) -
                                             (full[d['index']] @ d['energy'] - b.offset) /
                                             b.scaling['scale']), 1e-9)

    def test_cobyla_objective(self):
        c = case(3, 3)
        d = enumerate_domain(c, 1)
        result = optimize(c, d['energy'], 1, 0, maxiter=3)
        self.assertAlmostEqual(result['scaled_energy'],
                               DomainEvaluator(c, d['energy'], 1).expectation(result['point']), places=9)

    def test_memory_and_no_aer_import(self):
        with self.assertRaises(BlockedMemory):
            memory_guard(20_000_000, available=2**30)
        for module in ('campaign.py', 'subspace.py', 'qaoa_transfer.py'):
            source = (campaign.ROOT / 'experiments/hard2' / module).read_text(encoding='utf-8')
            self.assertNotIn('qiskit_aer', source)

    def test_run_one_samples_with_row_seed(self):
        c = case(3, 3)
        d = enumerate_domain(c, 1)
        row = dict(benchmark='v2', case=c['instance_id'], p=1, angle_mode='transfer', seed=2)
        with patch.object(campaign, 'domain', return_value=d):
            report = campaign.run_one(row, c, [.3, .7])
        self.assertEqual(report['status'], 'done')
        self.assertEqual(report['shot_index'], decision(
            DomainEvaluator(c, d['energy'], 1).probabilities([.3, .7]), d, 2, case=c)['shot_index'])

    def test_v1_sampler_mode(self):
        c = case(3, 3)
        c['level'] = 'L3'
        with tempfile.TemporaryDirectory(dir=campaign.ROOT) as directory:
            root = Path(directory)
            bench = root / 'bench'
            bench.mkdir()
            (bench / 'dataset.json').write_text(json.dumps([c]), encoding='utf-8')
            (bench / 'labels.json').write_text(json.dumps({'test': {c['instance_id']: {'milp_hosts': 1}}}), encoding='utf-8')
            result = baselines.run_v1_sampler(root / 'out', bench)
            rows = (result / 'results.csv').read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(rows), 4)
            self.assertIn('1024', rows[-1])

    def test_freeze_hypotheses_and_resume(self):
        c = case(3, 3)
        with tempfile.TemporaryDirectory(dir=campaign.ROOT) as directory:
            root = Path(directory)
            bench = root / 'bench'
            bench.mkdir()
            for name, value in (('dataset.json', [c]), ('labels.json', {'test': {c['instance_id']: {'milp_hosts': 1}}})):
                (bench / name).write_text(json.dumps(value), encoding='utf-8')
            (bench / 'source.json').write_text('[]', encoding='utf-8')
            with patch.object(campaign, 'BENCH', bench):
                output = root / 'campaign'
                protocol = campaign.freeze(output)
                self.assertEqual(set(protocol['hypotheses']), {'H1', 'H2', 'H3', 'H4'})
                self.assertIn('one-sided sign test', protocol['hypothesis_test'])
                row = protocol['matrix'][0]
                path = campaign.path_for(row, output)
                campaign.write(path, {'status': 'done', 'attempt': 1})
                protocol['matrix'] = [row]
                campaign.write(output / 'protocol.json', protocol)
                with patch.object(campaign, 'run_one', side_effect=RuntimeError('must skip')):
                    campaign.run(1, output=output)


if __name__ == '__main__':
    unittest.main()
