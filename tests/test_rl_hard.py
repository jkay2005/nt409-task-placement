import tempfile
import unittest
from pathlib import Path

import numpy as np

from experiments.hard.instances import generate_instance, SEED_RANGES
from experiments.rl_5x3.env import PlacementEnv as OldEnv
from experiments.rl_hard.env import PlacementEnv
from experiments.rl_hard import agents


class HardRLTests(unittest.TestCase):
    def test_masks_and_reward(self):
        case = generate_instance('L0', .6, 'pos', 3000000)
        env = PlacementEnv(case)
        old = OldEnv(case)
        mask = env.action_mask().reshape(10, 4)
        self.assertFalse(mask[5:].any())
        self.assertFalse(mask[:, 3].any())
        while not old.done:
            action = int(np.flatnonzero(old.action_mask())[0])
            t, h = divmod(action, 3)
            _, reward, done = env.step(4*t+h)
            _, prior_reward, prior_done = old.step(action)
            self.assertEqual((reward, done), (prior_reward, prior_done))
            self.assertTrue(np.array_equal(env.action_mask().reshape(10, 4)[:5, :3], old.action_mask().reshape(5, 3)))

    def test_train_seed_range(self):
        self.assertLessEqual(SEED_RANGES['test'][1], SEED_RANGES['train'][0])
        self.assertLessEqual(SEED_RANGES['validation'][1], SEED_RANGES['train'][0])

    def test_checkpoint_continuation(self):
        case = generate_instance('L0', .6, 'pos', 3000000)
        config = dict(agents.DEFAULTS['linear_q'], eval_every=100)
        snapshots = []
        uninterrupted = agents.train('linear_q', [case], 70, 12, config, lambda *_: None,
                                     on_checkpoint=snapshots.append, checkpoint_every=6)
        resumed = agents.train('linear_q', [case], 70, 12, config, lambda *_: None,
                               resume=snapshots[0])
        self.assertTrue(np.array_equal(uninterrupted['weights'].numpy(), resumed['weights'].numpy()))

    def test_evaluate_does_not_update(self):
        case = generate_instance('L0', .6, 'pos', 3000000)
        model = agents.make_model('dqn', 70)
        before = [p.detach().clone() for p in model['net'].parameters()]
        agents.greedy(model, case)
        self.assertTrue(all(np.array_equal(a.numpy(), b.detach().numpy()) for a, b in zip(before, model['net'].parameters())))


if __name__ == '__main__':
    unittest.main()
