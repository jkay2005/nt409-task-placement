"""Three small CPU agents for the five-task placement environment."""

from collections import deque
from copy import deepcopy
from pathlib import Path
from random import Random

import numpy as np
import torch
from torch import nn
from torch.distributions import Categorical

from experiments.rl_5x3.data import augment
from experiments.rl_hard.env import N_MAX, M_MAX
from experiments.rl_hard.env import PlacementEnv

torch.set_num_threads(1)

DEFAULTS = {
    'linear_q': dict(eval_every=5000, gamma=1.0, epsilon_start=1.0,
                     epsilon_end=.05, epsilon_half_fraction=.5, linear_lr=.03,
                     linear_lr_decay=.9),
    'dqn': dict(eval_every=5000, gamma=1.0, epsilon_start=1.0,
                epsilon_end=.05, epsilon_half_fraction=.5, dqn_lr=1e-3,
                dqn_replay=50000, dqn_batch=128, dqn_warmup=1000,
                dqn_update_every=2, dqn_target_sync=500),
    'ppo': dict(eval_every=5000, gamma=1.0, ppo_lr=3e-4,
                ppo_rollout=2048, ppo_epochs=4, ppo_batch=256,
                ppo_entropy=.01, ppo_clip=.2, ppo_lambda=.95,
                ppo_value_coef=.5, ppo_grad_clip=.5, ppo_adv_epsilon=1e-8),
}


def merged_config(name, config):
    if name not in DEFAULTS:
        raise ValueError(name)
    unknown = config.keys() - DEFAULTS[name].keys()
    if unknown:
        raise ValueError(f'Unknown {name} config keys: {sorted(unknown)}')
    return {**DEFAULTS[name], **config}


def features(env):
    """Permutation-invariant pair and post-action state features."""
    out = np.zeros((N_MAX*M_MAX, 14), dtype=np.float32)
    mask = env.action_mask().reshape(N_MAX, M_MAX)
    pending = np.array(env.placement) < 0
    active = len(set(env.placement) - {-1})
    for t, h in zip(*np.where(mask)):
        rem = env.remaining.copy()
        rem[h] -= env.demand[t]
        other = pending.copy()
        other[t] = False
        counts = ((env.demand[other, None, :] <= rem[None, :, :]).all(axis=2)).sum(axis=1)
        cpu, ram = env.demand[t] / env.capacity[h]
        left = rem[h] / env.capacity[h]
        total = rem.sum(axis=0) / env.capacity.sum(axis=0)
        needed = env.demand[other].sum(axis=0) / env.capacity.sum(axis=0)
        out[M_MAX*t+h] = (1, float(h not in env.placement), left[0], left[1],
                      abs(left[0]-left[1]), max(cpu, ram), abs(cpu-ram),
                      float(mask[t].sum() == 1), pending.sum()/env.n, active/env.m,
                      np.count_nonzero(rem[h] == 0)/2, np.count_nonzero(counts == 0)/env.n,
                      (counts.min()/env.m if counts.size else 1), (total-needed).min())
    return out


def _net(out):
    return nn.Sequential(nn.Linear(72, 128), nn.ReLU(), nn.Linear(128, 128),
                         nn.ReLU(), nn.Linear(128, out))


def make_model(name, seed):
    if name == 'linear_q':
        return dict(name=name, weights=torch.from_numpy(np.zeros(14, dtype=np.float32)))
    torch.manual_seed(seed)
    if name == 'dqn':
        return dict(name=name, net=_net(40))
    if name == 'ppo':
        return dict(name=name, actor=_net(40), critic=_net(1))
    raise ValueError(name)


def scores(model, env):
    if model['name'] == 'linear_q':
        return features(env) @ model['weights'].numpy()
    net = model['actor'] if model['name'] == 'ppo' else model['net']
    with torch.no_grad():
        return net(torch.from_numpy(env._observation())).numpy()


def greedy(model, instance):
    env = PlacementEnv(instance)
    while not env.done:
        values = scores(model, env).copy()
        values[~env.action_mask()] = -np.inf
        env.step(int(np.argmax(values)))
    return env.result()


def ppo_probs(model, observation, mask):
    with torch.no_grad():
        logits = model['actor'](torch.as_tensor(observation, dtype=torch.float32))
        return torch.softmax(logits.masked_fill(~torch.as_tensor(mask), -1e9), -1)


def sample(model, instance, rng_seed):
    rng = np.random.default_rng(rng_seed)
    env = PlacementEnv(instance)
    while not env.done:
        env.step(int(rng.choice(40, p=ppo_probs(model, env._observation(), env.action_mask()).numpy())))
    return env.result()


def double_dqn_targets(rewards, done, online, target, mask, gamma=1.0):
    best = online.masked_fill(~mask, -1e9).argmax(dim=1, keepdim=True)
    return rewards + (~done).float() * gamma * target.gather(1, best).squeeze(1)


def _epsilon(step, steps, config):
    return config['epsilon_start'] - (config['epsilon_start'] - config['epsilon_end']) * min(
        1, step / max(1, steps*config['epsilon_half_fraction']))


def train(name, instances, seed, steps, config, on_eval, resume=None, on_checkpoint=None, checkpoint_every=25000):
    config = merged_config(name, config)
    if not instances:
        raise ValueError('Training needs at least one instance.')
    rng = Random(seed)
    np.random.seed(seed)
    model = make_model(name, seed)
    if name == 'dqn':
        target = _net(40)
        target.load_state_dict(model['net'].state_dict())
        optimizer = torch.optim.Adam(model['net'].parameters(), lr=config['dqn_lr'])
        replay = deque(maxlen=config['dqn_replay'])
        updates = 0
    elif name == 'ppo':
        optimizer = torch.optim.Adam([*model['actor'].parameters(),
                                      *model['critic'].parameters()], lr=config['ppo_lr'])
        rollout = []
    if resume is None:
        env = PlacementEnv(augment(rng.choice(instances), rng))
        first = 1
    else:
        model = resume['model']
        rng.setstate(resume['rng'])
        np.random.set_state(resume['numpy_rng'])
        torch.set_rng_state(resume['torch_rng'])
        env = PlacementEnv(resume['env_instance'])
        env.placement = resume['placement']
        env.remaining = resume['remaining']
        env.done = resume['done']
        env.status = resume['status']
        first = resume['step'] + 1
        if name == 'dqn':
            target.load_state_dict(resume['target'])
            optimizer.load_state_dict(resume['optimizer'])
            replay = deque(resume['replay'], maxlen=config['dqn_replay'])
            updates = resume['updates']
        elif name == 'ppo':
            optimizer.load_state_dict(resume['optimizer'])
            rollout = resume['rollout']
    for step in range(first, steps+1):
        if env.done:
            env = PlacementEnv(augment(rng.choice(instances), rng))
        state = env._observation()
        mask = env.action_mask()
        if name == 'ppo':
            with torch.no_grad():
                logits = model['actor'](torch.from_numpy(state)).masked_fill(
                    ~torch.from_numpy(mask), -1e9)
                probabilities = torch.softmax(logits, -1).numpy()
                value = float(model['critic'](torch.from_numpy(state)))
            action = int(np.random.choice(40, p=probabilities))
            log_prob = float(np.log(probabilities[action]))
        elif rng.random() < _epsilon(step, steps, config):
            action = rng.choice(np.flatnonzero(mask).tolist())
        else:
            values = scores(model, env).copy()
            values[~mask] = -np.inf
            action = int(np.argmax(values))
        phi = features(env)[action] if name == 'linear_q' else None
        next_state, reward, done = env.step(action)
        next_mask = env.action_mask()
        if name == 'linear_q':
            future = 0 if done else max(scores(model, env)[next_mask])
            rate = config['linear_lr'] * (1 - config['linear_lr_decay'] * step/steps)
            weights = model['weights'].numpy()
            weights += rate * (reward + config['gamma']*future - weights @ phi) * phi
        elif name == 'dqn':
            replay.append((state, action, reward, next_state, done, next_mask))
            if step > config['dqn_warmup'] and step % config['dqn_update_every'] == 0 and len(replay) >= config['dqn_batch']:
                batch = [replay[i] for i in rng.sample(range(len(replay)), config['dqn_batch'])]
                s, a, r, ns, d, nm = (torch.as_tensor(np.array(x), dtype=(torch.bool if j in (4, 5) else torch.long if j == 1 else torch.float32))
                                       for j, x in enumerate(zip(*batch)))
                with torch.no_grad():
                    targets = double_dqn_targets(r, d, model['net'](ns), target(ns), nm, config['gamma'])
                loss = nn.functional.smooth_l1_loss(model['net'](s).gather(1, a[:, None]).squeeze(1), targets)
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                updates += 1
                if updates % config['dqn_target_sync'] == 0:
                    target.load_state_dict(model['net'].state_dict())
        else:
            rollout.append((state, mask, action, log_prob, value, reward, done))
            if len(rollout) == config['ppo_rollout'] or step == steps:
                bootstrap = 0 if done else float(model['critic'](torch.from_numpy(next_state)).detach())
                advantages = np.zeros(len(rollout), dtype=np.float32)
                gae = 0
                for i in range(len(rollout)-1, -1, -1):
                    nxt = bootstrap if i == len(rollout)-1 else rollout[i+1][4]
                    delta = rollout[i][5] + config['gamma']*(1-rollout[i][6])*nxt - rollout[i][4]
                    gae = delta + config['gamma']*config['ppo_lambda']*(1-rollout[i][6])*gae
                    advantages[i] = gae
                returns = advantages + np.array([x[4] for x in rollout])
                adv = torch.from_numpy((advantages-advantages.mean())/(advantages.std()+config['ppo_adv_epsilon']))
                states = torch.from_numpy(np.stack([x[0] for x in rollout]))
                masks = torch.from_numpy(np.stack([x[1] for x in rollout]))
                actions = torch.tensor([x[2] for x in rollout])
                old_logs = torch.tensor([x[3] for x in rollout])
                returns = torch.as_tensor(returns, dtype=torch.float32)
                for _ in range(config['ppo_epochs']):
                    for indices in torch.randperm(len(rollout)).split(config['ppo_batch']):
                        distribution = Categorical(logits=model['actor'](states[indices]).masked_fill(~masks[indices], -1e9))
                        ratio = (distribution.log_prob(actions[indices])-old_logs[indices]).exp()
                        policy = -torch.minimum(ratio*adv[indices], ratio.clamp(1-config['ppo_clip'], 1+config['ppo_clip'])*adv[indices]).mean()
                        value_loss = config['ppo_value_coef']*(model['critic'](states[indices]).squeeze(-1)-returns[indices]).square().mean()
                        loss = policy + value_loss - config['ppo_entropy']*distribution.entropy().mean()
                        optimizer.zero_grad()
                        loss.backward()
                        nn.utils.clip_grad_norm_([*model['actor'].parameters(), *model['critic'].parameters()], config['ppo_grad_clip'])
                        optimizer.step()
                rollout.clear()
        if step % config['eval_every'] == 0 or step == steps:
            on_eval(step, model)
        if on_checkpoint and (step % checkpoint_every == 0 or step == steps):
            snapshot = dict(step=step, model=model, rng=rng.getstate(),
                            numpy_rng=np.random.get_state(), torch_rng=torch.get_rng_state(),
                            env_instance=env.instance, placement=env.placement,
                            remaining=env.remaining, done=env.done, status=env.status)
            if name == 'dqn':
                snapshot.update(target=target.state_dict(), optimizer=optimizer.state_dict(),
                                replay=list(replay), updates=updates)
            elif name == 'ppo':
                snapshot.update(optimizer=optimizer.state_dict(), rollout=rollout)
            on_checkpoint(deepcopy(snapshot))
    return model


def save(model, path):
    state = (model['weights'] if model['name'] == 'linear_q' else
             {key: model[key].state_dict() for key in ('actor', 'critic') if key in model}
             if model['name'] == 'ppo' else model['net'].state_dict())
    torch.save(dict(name=model['name'], state=state), path)


def load(path):
    stored = torch.load(Path(path), map_location='cpu', weights_only=True)
    model = make_model(stored['name'], 0)
    if model['name'] == 'linear_q':
        model['weights'] = stored['state']
    elif model['name'] == 'ppo':
        for key in ('actor', 'critic'):
            model[key].load_state_dict(stored['state'][key])
    else:
        model['net'].load_state_dict(stored['state'])
    return model
