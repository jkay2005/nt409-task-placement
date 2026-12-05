import copy
import hashlib
import json
from itertools import permutations, product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import torch

from experiments.rl_5x3.env import PlacementEnv
from experiments.rl_5x3.data import augment, build_splits, load_splits, to_instance
from experiments.rl_5x3 import agents
from experiments.rl_5x3 import tune
from experiments.rl_5x3 import official
from experiments.rl_5x3 import evaluate
from src.placement import evaluate_placement
from src.three_host_benchmark import signature
from src.validation5x3 import assignment_audit, load_dataset


ROOT = Path(__file__).resolve().parents[1]


class FinalEvaluationTests(unittest.TestCase):
    def test_frozen_random_exact(self):
        dataset = load_dataset(ROOT)
        cases = [dataset['development_instance'], *dataset['validation_instances']]
        expected = [(1.0, .0682), (1.0, .0341), (.0651, .0651), (.57, .57)]
        for case, (valid, optimal) in zip(cases, expected):
            result = evaluate.random_exact(case, assignment_audit(case)['optimum'])
            self.assertEqual(round(result['p_valid'], 4), valid)
            self.assertEqual(round(result['p_opt'], 4), optimal)

    def test_tampered_checkpoint_refused(self):
        with TemporaryDirectory() as temp, patch.object(evaluate.official, 'read_protocol'):
            runs = Path(temp) / 'data/reference_results/phase6_rl5x3/official/runs'
            runs.mkdir(parents=True)
            checkpoint = runs / 'linear_q_s70.pt'
            agents.save(agents.make_model('linear_q', 70), checkpoint)
            (runs / 'linear_q_s70.json').write_text(json.dumps(dict(
                agent='linear_q', seed=70, checkpoint=checkpoint.name,
                checkpoint_sha256=evaluate.digest(checkpoint))), encoding='utf-8')
            checkpoint.write_bytes(checkpoint.read_bytes() + b'tampered')
            with self.assertRaisesRegex(ValueError, 'Checkpoint or run mismatch'):
                evaluate.load_checked_model('linear_q', 70, temp)

    def test_bootstrap_deterministic(self):
        data = np.array([[0, 1], [1, 1], [0, 0], [1, 0]])
        self.assertEqual(evaluate.bootstrap(data, seed=17, samples=100),
                         evaluate.bootstrap(data, seed=17, samples=100))
ASSIGNMENTS = np.array(list(product(range(3), repeat=5)))
RELABELINGS = np.array([
    np.ravel_multi_index(np.take(host_order, ASSIGNMENTS[:, task_order]).T, (3,) * 5)
    for task_order in permutations(range(5)) for host_order in permutations(range(3))
])


def independent_structure(instance):
    tasks = np.array([(r['cpu'], r['ram']) for r in instance['tasks']])
    hosts = np.array([(r['cpu'], r['ram']) for r in instance['hosts']])
    usage = np.array([sum((ASSIGNMENTS[:, t, None] == h) * tasks[t]
                          for t in range(5)) for h in range(3)]).transpose(1, 0, 2)
    mask = (usage <= hosts).all(axis=(1, 2))
    variants = np.packbits(mask[RELABELINGS], axis=1).view('S31').ravel()
    variants.sort()
    return hashlib.sha256(variants[0].tobytes()).hexdigest()


class FrozenSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_splits(ROOT)

    def test_rebuild_and_sizes(self):
        self.assertEqual(build_splits(ROOT), self.data)
        self.assertEqual({k: len(self.data[k]) for k in ('train', 'tune', 'heldout', 'negative')},
                         dict(train=1600, tune=80, heldout=80, negative=2))
        for name, size in (('train', 400), ('tune', 20), ('heldout', 20)):
            self.assertEqual({s: sum(r['stratum'] == s for r in self.data[name])
                              for s in ('2_tight', '2_loose', '3_tight', '3_loose')},
                             dict.fromkeys(('2_tight', '2_loose', '3_tight', '3_loose'), size))
        self.assertEqual(len(self.data['exclusion_signatures']), 7)
        self.assertEqual(self.data['pool_counts']['structures_per_stratum'],
                         self.data['stratum_sizes'])

    def test_oracles_signatures_and_augmentation(self):
        seen = set(self.data['exclusion_signatures'])
        structures = {}
        for part in ('train', 'tune', 'heldout', 'negative'):
            structures[part] = set()
            for record in self.data[part]:
                self.assertEqual(signature(record['tasks'], record['hosts']), record['signature'])
                self.assertNotIn(record['signature'], seen)
                seen.add(record['signature'])
                instance = to_instance(record)
                structure = independent_structure(instance)
                self.assertEqual(structure, record['structure'])
                structures[part].add(structure)
                self.assertTrue(set(instance).isdisjoint(('optimum', 'feasible', 'stratum')))
                audit = assignment_audit(instance)
                self.assertEqual((audit['optimum'], audit['feasible_assignments']),
                                 (record['optimum'], record['feasible']))
        self.assertEqual(len(structures['heldout']), 80)
        self.assertEqual(len(structures['tune']), 80)
        forbidden = [load_dataset(ROOT)['development_instance'],
                     *load_dataset(ROOT)['validation_instances']]
        forbidden += [json.loads((ROOT / 'data/benchmarks/nt409_three_host_v2/instances' /
                                  f'a3_test_n5_{n}.json').read_text(encoding='utf-8'))
                      for n in (1, 2, 3)]
        forbidden_structures = {independent_structure(case) for case in forbidden}
        for part in ('train', 'tune', 'heldout'):
            self.assertFalse(structures[part] & forbidden_structures)
            for other in ('train', 'tune', 'heldout'):
                if part != other:
                    self.assertFalse(structures[part] & structures[other])
        original = to_instance(self.data['train'][0])
        before = copy.deepcopy(original)
        changed = augment(original, Random(17))
        self.assertEqual(original, before)
        self.assertIsNot(changed, original)
        self.assertEqual(signature([(t['cpu'], t['ram']) for t in original['tasks']],
                                   [(h['cpu'], h['ram']) for h in original['hosts']]),
                         signature([(t['cpu'], t['ram']) for t in changed['tasks']],
                                   [(h['cpu'], h['ram']) for h in changed['hosts']]))
        self.assertEqual(assignment_audit(original)['optimum'], assignment_audit(changed)['optimum'])
        self.assertEqual(assignment_audit(original)['feasible_assignments'],
                         assignment_audit(changed)['feasible_assignments'])
        self.assertEqual(independent_structure(original), independent_structure(changed))

    def test_tampering_rejected(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'data/benchmarks/nt409_rl5x3_v1/splits.json'
            path.parent.mkdir(parents=True)
            tampered = copy.deepcopy(self.data)
            tampered['seed'] += 1
            path.write_text(json.dumps(tampered), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_splits(temp)


class PlacementEnvTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = load_dataset(ROOT)
        cls.cases = [data['development_instance'], *data['validation_instances']]

    def test_task_order_assignments_and_returns(self):
        for instance in self.cases:
            completed = 0
            for assignment in product(range(3), repeat=5):
                env = PlacementEnv(instance)
                env.reset()
                total = 0
                for task, host in enumerate(assignment):
                    action = 3 * task + host
                    if not env.action_mask()[action]:
                        break
                    _, reward, _ = env.step(action)
                    total += reward
                oracle = evaluate_placement(instance, assignment)
                self.assertEqual(env.status == 'feasible', oracle['feasible'])
                if env.status == 'feasible':
                    completed += 1
                    self.assertEqual(total, -oracle['objective'])
                    self.assertEqual(env.result()['objective'], oracle['objective'])
            self.assertEqual(completed, assignment_audit(instance)['feasible_assignments'])

    def test_all_legal_sequences_and_masks(self):
        for instance in self.cases:
            feasible = {p for p in product(range(3), repeat=5)
                        if evaluate_placement(instance, p)['feasible']}
            reached = set()
            seen = set()
            demand = np.array([[t['cpu'], t['ram']] for t in instance['tasks']])
            capacity = np.array([[h['cpu'], h['ram']] for h in instance['hosts']])

            def visit(env, total):
                key = tuple(env.placement)
                if key in seen:
                    return
                seen.add(key)
                used = np.zeros((3, 2), dtype=int)
                for task, host in enumerate(key):
                    if host >= 0:
                        used[host] += demand[task]
                brute = np.array([key[t] < 0 and np.all(used[h] + demand[t] <= capacity[h])
                                  for t in range(5) for h in range(3)], dtype=bool)
                np.testing.assert_array_equal(env.action_mask(), brute)
                self.assertEqual(env.action_mask().dtype, np.dtype(bool))
                if env.done:
                    if env.status == 'feasible':
                        reached.add(key)
                        self.assertEqual(total, -env.result()['objective'])
                    else:
                        self.assertEqual(env.status, 'no_placement_found')
                        self.assertIsNone(env.result()['objective'])
                        self.assertLessEqual(total, -5)
                    return
                for action in np.flatnonzero(brute):
                    child = copy.deepcopy(env)
                    _, reward, _ = child.step(int(action))
                    visit(child, total + reward)

            env = PlacementEnv(instance)
            env.reset()
            visit(env, 0)
            self.assertEqual(reached, feasible)
            if instance['instance_id'] == 'v5x3_2':
                self.assertEqual(reached, {(2, 1, 1, 0, 0)})

    def test_observation_and_cpu_scale(self):
        for instance in self.cases:
            scaled = copy.deepcopy(instance)
            for row in scaled['tasks'] + scaled['hosts']:
                row['cpu'] *= 10
            original = PlacementEnv(instance)
            enlarged = PlacementEnv(scaled)
            observations = (original.reset(), enlarged.reset())
            for _ in range(3):
                self.assertGreaterEqual(original.remaining[:, 0].sum(), 1)
                for observation in observations:
                    self.assertEqual(observation.shape, (45,))
                    self.assertEqual(observation.dtype, np.float32)
                    self.assertTrue(np.isfinite(observation).all())
                np.testing.assert_allclose(*observations)
                if original.done:
                    break
                action = int(np.flatnonzero(original.action_mask())[0])
                observations = (original.step(action)[0], enlarged.step(action)[0])

    def test_illegal_and_terminal_actions_are_atomic(self):
        instance = self.cases[0]
        env = PlacementEnv(instance)
        env.reset()
        action = int(np.flatnonzero(env.action_mask())[0])
        env.step(action)
        bad = action
        before = env.placement.copy()
        with self.assertRaises(ValueError):
            env.step(bad)
        self.assertEqual(env.placement, before)
        with self.assertRaises(ValueError):
            env.step(15)
        self.assertEqual(env.placement, before)
        while not env.done:
            env.step(int(np.flatnonzero(env.action_mask())[0]))
        before = env.placement.copy()
        with self.assertRaises(ValueError):
            env.step(0)
        self.assertEqual(env.placement, before)

    def test_infeasible_and_wrong_shape(self):
        instance = copy.deepcopy(self.cases[0])
        instance['tasks'][0]['cpu'] = max(h['cpu'] for h in instance['hosts']) + 1
        env = PlacementEnv(instance)
        env.reset()
        while not env.done:
            env.step(int(np.flatnonzero(env.action_mask())[0]))
        self.assertEqual(env.result(), dict(status='no_placement_found', found_valid=False,
                                            objective=None, placement=None))
        impossible = copy.deepcopy(instance)
        for task in impossible['tasks']:
            task['cpu'] = max(h['cpu'] for h in impossible['hosts']) + 1
        empty = PlacementEnv(impossible)
        self.assertTrue(empty.done)
        self.assertEqual(empty.status, 'no_placement_found')
        self.assertFalse(empty.action_mask().any())
        wrong = copy.deepcopy(instance)
        wrong['tasks'].pop()
        with self.assertRaises(ValueError):
            PlacementEnv(wrong)


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = load_splits(ROOT)['train'][2]
        cls.instance = to_instance(cls.record)

    def test_masks_targets_and_infeasible(self):
        env = PlacementEnv(self.instance)
        for name in ('linear_q', 'dqn', 'ppo'):
            model = agents.make_model(name, 7)
            result = agents.greedy(model, self.instance)
            self.assertIn(result['status'], ('feasible', 'no_placement_found'))
        model = agents.make_model('ppo', 7)
        mask = env.action_mask()
        mask[0] = False
        self.assertEqual(float(agents.ppo_probs(model, env._observation(), mask)[0]), 0.0)
        online = torch.tensor([[0., 1., 1e6]])
        target = torch.tensor([[2., 3., 1e6]])
        values = agents.double_dqn_targets(torch.tensor([1.]), torch.tensor([False]),
                                            online, target, torch.tensor([[True, True, False]]))
        self.assertEqual(float(values[0]), 4.0)
        terminal = agents.double_dqn_targets(torch.tensor([1.]), torch.tensor([True]),
                                              online, target, torch.tensor([[False, False, False]]))
        self.assertEqual(float(terminal[0]), 1.0)
        impossible = copy.deepcopy(self.instance)
        for task in impossible['tasks']:
            task['cpu'] = max(host['cpu'] for host in impossible['hosts']) + 1
        for name in ('linear_q', 'dqn', 'ppo'):
            self.assertEqual(agents.greedy(agents.make_model(name, 7), impossible)['status'],
                             'no_placement_found')

    def test_linear_equivariance(self):
        model = agents.make_model('linear_q', 3)
        env = PlacementEnv(self.instance)
        other = copy.deepcopy(self.instance)
        other['tasks'] = [other['tasks'][i] for i in (3, 1, 4, 0, 2)]
        other['hosts'] = [other['hosts'][i] for i in (2, 0, 1)]
        left = sorted(map(tuple, agents.features(env)[env.action_mask()]))
        right_env = PlacementEnv(other)
        right = sorted(map(tuple, agents.features(right_env)[right_env.action_mask()]))
        np.testing.assert_allclose(left, right)
        np.testing.assert_allclose(sorted(agents.scores(model, env)[env.action_mask()]),
                                   sorted(agents.scores(model, right_env)[right_env.action_mask()]))

    def test_reproducible_and_roundtrip(self):
        for name in ('linear_q', 'dqn', 'ppo'):
            config = dict(eval_every=12)
            config.update({'dqn': dict(dqn_warmup=4, dqn_batch=4),
                           'ppo': dict(ppo_rollout=16)}.get(name, {}))
            a = agents.train(name, [self.instance], 9, 20, config, lambda *_: None)
            b = agents.train(name, [self.instance], 9, 20, config, lambda *_: None)
            if name == 'linear_q':
                np.testing.assert_array_equal(a['weights'], b['weights'])
            else:
                for key in (('actor', 'critic') if name == 'ppo' else ('net',)):
                    for parameter, repeat in zip(a[key].parameters(), b[key].parameters()):
                        np.testing.assert_array_equal(parameter.detach().numpy(),
                                                      repeat.detach().numpy())
            np.testing.assert_allclose(agents.scores(a, PlacementEnv(self.instance)),
                                       agents.scores(b, PlacementEnv(self.instance)))
            with TemporaryDirectory() as temp:
                path = Path(temp) / 'model.pt'
                agents.save(a, path)
                c = agents.load(path)
                np.testing.assert_allclose(agents.scores(a, PlacementEnv(self.instance)),
                                           agents.scores(c, PlacementEnv(self.instance)))

    def test_config_changes_training_and_rejects_unknown_keys(self):
        changes = {'linear_q': ('linear_lr', .06),
                   'dqn': ('dqn_lr', .005), 'ppo': ('ppo_lr', .001)}
        for name, (key, value) in changes.items():
            config = dict(eval_every=20)
            config.update({'dqn': dict(dqn_warmup=4, dqn_batch=4),
                           'ppo': dict(ppo_rollout=16)}.get(name, {}))
            baseline = agents.train(name, [self.instance], 9, 20, config, lambda *_: None)
            changed = agents.train(name, [self.instance], 9, 20,
                                   {**config, key: value}, lambda *_: None)
            if name == 'linear_q':
                self.assertFalse(torch.equal(baseline['weights'], changed['weights']))
            else:
                network = 'net' if name == 'dqn' else 'actor'
                self.assertTrue(any(not torch.equal(a, b) for a, b in zip(
                    baseline[network].parameters(), changed[network].parameters())))
            with self.assertRaises(ValueError):
                agents.train(name, [self.instance], 9, 20,
                             {**config, 'unknown': 1}, lambda *_: None)

    def test_fixed_case_learning(self):
        from src.classical_baselines import solve_heuristic
        self.assertNotEqual(solve_heuristic(self.instance, 'FirstFit')['objective'],
                            self.record['optimum'])
        for name in ('linear_q', 'dqn', 'ppo'):
            budget = 15000 if name == 'ppo' else 3000
            model = agents.train(name, [self.instance], 70, budget,
                                 dict(eval_every=budget), lambda *_: None)
            self.assertEqual(agents.greedy(model, self.instance)['objective'],
                             self.record['optimum'], name)


class TuningTests(unittest.TestCase):
    def test_grid(self):
        for name, configs in tune.GRID.items():
            self.assertEqual(len(configs), 8)
            self.assertEqual(len({tuple(row.items()) for row in configs}), 8)
            self.assertEqual({key: agents.DEFAULTS[name][key]
                              for key in configs[0]}, configs[0])
            for row in configs:
                self.assertEqual(set(row), set(configs[0]))
                self.assertEqual(set(row) - set(agents.DEFAULTS[name]), set())

    def test_text_hash_ignores_line_endings(self):
        with TemporaryDirectory() as temp:
            lf = Path(temp) / 'lf.txt'
            crlf = Path(temp) / 'crlf.txt'
            lf.write_bytes(b'first\nsecond\n')
            crlf.write_bytes(b'first\r\nsecond\r\n')
            self.assertEqual(tune.text_sha256(lf), tune.text_sha256(crlf))

    def test_selection(self):
        def row(index, seed, optimal, valid=0, ret=0):
            return dict(config_index=index, seed=seed,
                        curve=[dict(optimal_count=optimal, valid_count=valid,
                                    mean_return=ret)])
        first = [row(i, 70, 10-i) for i in range(8)]
        first[3] = row(3, 70, 20)
        self.assertEqual(tune.finalists(first), [0, 3, 1])
        ties = [row(0, 70, 5, 5, 1), row(1, 70, 5, 6, 0),
                row(2, 70, 5, 6, 2), row(3, 70, 5, 6, 2)]
        self.assertEqual([r['config_index'] for r in tune.stage1_ranking(ties)],
                         [2, 3, 1, 0])
        second = [row(i, seed, 4 if i == 0 else 5,
                      8 if i == 3 else 7, i)
                  for i in (0, 3, 1) for seed in (60, 61)]
        self.assertEqual(tune.stage2_ranking(second)[0], 3)
        second += [row(1, 70, 80)]
        self.assertEqual(tune.stage2_ranking(second)[0], 3)
        tied = [row(i, seed, 5, 6, 1) for i in (0, 1, 2)
                for seed in (60, 61)]
        self.assertEqual(tune.stage2_ranking(tied), [0, 1, 2])
        tied[2]['curve'][0]['valid_count'] = 7
        self.assertEqual(tune.stage2_ranking(tied)[0], 1)
        tied[2]['curve'][0]['valid_count'] = 6
        tied[2]['curve'][0]['mean_return'] = 2
        self.assertEqual(tune.stage2_ranking(tied)[0], 1)

    def test_run_cache_and_hash_mismatch(self):
        with TemporaryDirectory() as temp:
            first = tune.run_one('linear_q', 0, 70, steps=2, root=ROOT,
                                 output=temp, config_override={'eval_every': 2})
            path = Path(temp) / 'runs/linear_q_c0_s70.json'
            self.assertEqual(first['curve'][-1]['step'], 2)
            self.assertEqual(tune.run_one('linear_q', 0, 70, steps=2, root=ROOT,
                                          output=temp, config_override={'eval_every': 2}), first)
            changed = json.loads(path.read_text(encoding='utf-8'))
            changed['source_hashes']['agents.py'] = 'wrong'
            path.write_text(json.dumps(changed), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'linear_q_c0_s70.json'):
                tune.run_one('linear_q', 0, 70, steps=2, root=ROOT, output=temp,
                             config_override={'eval_every': 2})


class OfficialTests(unittest.TestCase):
    def test_checkpoint_roundtrip_cache_and_tampering(self):
        with TemporaryDirectory() as temp:
            run = official.run_one('linear_q', 70, steps=2, root=ROOT, output=temp)
            checkpoint = Path(temp) / 'runs' / run['checkpoint']
            instance = to_instance(load_splits(ROOT)['tune'][0])
            model = agents.load(checkpoint)
            self.assertEqual(model['name'], 'linear_q')
            self.assertEqual(len(run['curve']), 1)
            self.assertEqual(run['curve'][0]['step'], 2)
            self.assertEqual(official.run_one('linear_q', 70, steps=2, root=ROOT,
                                              output=temp), run)
            trained = agents.train('linear_q', [to_instance(r) for r in
                                    load_splits(ROOT)['train']], 70, 2,
                                   run['config'], lambda *_: None)
            np.testing.assert_array_equal(agents.scores(model, PlacementEnv(instance)),
                                          agents.scores(trained, PlacementEnv(instance)))
            original = checkpoint.read_bytes()
            checkpoint.write_bytes(original + b'x')
            with self.assertRaisesRegex(ValueError, 'linear_q_s70.pt'):
                official.run_one('linear_q', 70, steps=2, root=ROOT, output=temp)
            checkpoint.unlink()
            with self.assertRaisesRegex(ValueError, 'linear_q_s70.pt'):
                official.run_one('linear_q', 70, steps=2, root=ROOT, output=temp)
            checkpoint.write_bytes(b'orphan')
            (Path(temp) / 'runs/linear_q_s70.json').unlink()
            retrained = official.run_one('linear_q', 70, steps=2, root=ROOT, output=temp)
            self.assertNotEqual(checkpoint.read_bytes(), b'orphan')
            self.assertEqual(retrained['checkpoint_sha256'], hashlib.sha256(checkpoint.read_bytes()).hexdigest())

    def test_finish_protocol_hash_ignores_line_endings(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            protocol_path = root / 'data/benchmarks/nt409_rl5x3_v1/protocol.json'
            protocol_path.parent.mkdir(parents=True)
            tuning_path = root / 'data/reference_results/phase6_rl5x3/tuning/tuning.json'
            tuning_path.parent.mkdir(parents=True)
            curve = [dict(valid_count=1, optimal_count=1)]
            tuning_path.write_text(json.dumps(dict(winners={'linear_q': 0},
                                                   runs=[dict(agent='linear_q', seed=70,
                                                              config_index=0, curve=curve)],
                                                   first_fit={'optimal_rate': 0})), encoding='utf-8')
            runs = [dict(agent='linear_q', seed=70, curve=curve, final_strata={},
                         train_seconds=0, checkpoint_sha256='checkpoint')]
            hashes = []
            with patch.object(official, 'read_protocol', return_value={'configs': {'linear_q': {}}}), \
                    patch.object(official, 'plot_learning'):
                for content in (b'{\n"x": 1\n}\n', b'{\r\n"x": 1\r\n}\r\n'):
                    protocol_path.write_bytes(content)
                    official.finish(runs, 1, root=root, output=root / 'output')
                    hashes.append(json.loads((root / 'output/training.json').read_text(encoding='utf-8'))['protocol_sha256'])
            self.assertEqual(hashes[0], hashes[1])

    def test_wrong_protocol_hash_refused(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'data/benchmarks/nt409_rl5x3_v1/protocol.json'
            path.parent.mkdir(parents=True)
            protocol = json.loads((ROOT / 'data/benchmarks/nt409_rl5x3_v1/protocol.json').read_text(encoding='utf-8'))
            protocol['source_hashes']['agents.py'] = 'wrong'
            path.write_text(json.dumps(protocol), encoding='utf-8')
            with patch.object(official, 'source_hashes', return_value=tune.source_hashes(ROOT)):
                with self.assertRaisesRegex(ValueError, 'source_hashes'):
                    official.read_protocol(temp)

    def test_windows_process_pool_smoke(self):
        with TemporaryDirectory() as temp:
            runs = official.run_batch([('linear_q', 71)], workers=1, steps=2,
                                      root=ROOT, output=temp)
            self.assertEqual(len(runs), 1)
            self.assertTrue((Path(temp) / 'runs/linear_q_s71.pt').exists())


if __name__ == '__main__':
    unittest.main()
