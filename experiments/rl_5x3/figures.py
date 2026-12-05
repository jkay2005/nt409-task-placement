"""Draw one placement episode from environment states and actions."""

from pathlib import Path
import csv
import json

import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
import numpy as np

from experiments.rl_5x3.data import load_splits
from experiments.rl_5x3.env import PlacementEnv
from src.validation5x3 import assignment_audit, load_dataset


SURFACE = '#fcfcfb'
TEXT = '#0b0b0b'
SECONDARY = '#52514e'
LEGAL = '#cde2fb'
CHOSEN = '#2a78d6'
USED = '#86b6ef'
BLOCKED = '#f0efec'
HAIRLINE = '#e1e0d9'


def plot_learning(runs, first_fit, path):
    """Show the five-seed tune learning curves for official training."""
    from matplotlib.lines import Line2D

    colors = {'linear_q': '#2a78d6', 'dqn': '#eb6834', 'ppo': '#1baf7a'}
    names = {'linear_q': 'Linear Q', 'dqn': 'Double DQN', 'ppo': 'PPO'}
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2), sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, agent in zip(axes, colors):
        rows = sorted((r for r in runs if r['agent'] == agent), key=lambda r: r['seed'])
        steps = np.array([point['step'] for point in rows[0]['curve']]) / 1000
        values = np.array([[point['optimal_rate'] * 100 for point in r['curve']]
                           for r in rows])
        median = np.median(values, axis=0)
        color = colors[agent]
        ax.set_facecolor(SURFACE)
        ax.set_title(names[agent], fontsize=12, color=TEXT)
        ax.fill_between(steps, values.min(axis=0), values.max(axis=0),
                        color=color, alpha=.18, linewidth=0)
        ax.plot(steps, median, color=color, linewidth=2, zorder=3)
        ax.axhline(first_fit * 100, color=SECONDARY, linestyle=(0, (5, 3)), linewidth=1)
        ax.text(steps[-1] + 5, median[-1], f'{median[-1]:.1f}%', color=color,
                fontsize=10, va='center', fontweight='bold')
        ax.set_xlim(0, steps[-1] + 30)
        ax.set_ylim(0, 100)
        ax.set_xlabel('Bước huấn luyện (nghìn)', fontsize=10, color=TEXT)
        ax.grid(axis='y', color=HAIRLINE, linewidth=.7)
        ax.set_axisbelow(True)
        ax.spines[['top', 'right']].set_visible(False)
        ax.spines[['left', 'bottom']].set_color(HAIRLINE)
        ax.tick_params(labelsize=9, colors=SECONDARY)
    axes[0].set_ylabel('Tỷ lệ tối ưu trên tập tinh chỉnh (%)', fontsize=10, color=TEXT)
    fig.legend(handles=[Line2D([], [], color=colors['linear_q'], linewidth=2,
                               label='Trung vị 5 seed (vùng: nhỏ nhất–lớn nhất)'),
                        Line2D([], [], color=SECONDARY, linestyle=(0, (5, 3)),
                               label='FirstFit')],
               loc='upper center', ncol=2, frameon=False, fontsize=9,
               bbox_to_anchor=(.5, .95))
    fig.suptitle('Đường học của ba tác tử trên 80 bài tinh chỉnh',
                 fontsize=14, color=TEXT, y=1.02)
    fig.subplots_adjust(left=.075, right=.98, bottom=.17, top=.79, wspace=.2)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor=SURFACE, bbox_inches='tight')
    plt.close(fig)


def plot_tuning(tuning, path):
    """Compare final tune scores from both tuning stages."""
    from matplotlib.lines import Line2D

    colors = {'linear_q': '#2a78d6', 'dqn': '#eb6834', 'ppo': '#1baf7a'}
    names = {'linear_q': 'Linear Q', 'dqn': 'Double DQN', 'ppo': 'PPO'}
    short = {'linear_lr': 'lr', 'epsilon_end': 'ε',
             'dqn_lr': 'lr', 'dqn_target_sync': 'sync',
             'dqn_update_every': 'update', 'ppo_lr': 'lr',
             'ppo_entropy': 'entropy', 'ppo_epochs': 'epochs'}
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.8), sharey=True)
    fig.patch.set_facecolor(SURFACE)
    baseline = tuning['first_fit']['optimal_rate'] * 100
    for ax, agent in zip(axes, colors):
        color = colors[agent]
        ax.set_facecolor(SURFACE)
        ax.set_title(names[agent], fontsize=12, color=TEXT)
        ax.set_ylim(0, 100)
        ax.set_xlim(-.65, 7.65)
        ax.set_xticks(range(8))
        labels = []
        defaults = tuning['grid'][agent][0]
        for index, config in enumerate(tuning['grid'][agent]):
            changes = [('ε giảm chậm' if key == 'epsilon_half_fraction'
                        else f'{short[key]}={value:g}') for key, value in config.items()
                       if value != defaults[key]]
            labels.append('Mặc định' if index == 0 else '\n'.join(changes))
        ax.set_xticklabels(labels, rotation=40, ha='right', rotation_mode='anchor',
                           fontsize=9, color=SECONDARY)
        ax.tick_params(axis='y', labelsize=9, colors=SECONDARY)
        ax.grid(axis='y', color=HAIRLINE, linewidth=.7)
        ax.set_axisbelow(True)
        ax.spines[['top', 'right']].set_visible(False)
        ax.spines[['left', 'bottom']].set_color(HAIRLINE)
        ax.axhline(baseline, color=SECONDARY, linestyle=(0, (5, 3)), linewidth=1)
        rows = [run for run in tuning['runs'] if run['agent'] == agent]
        for seed, offset, alpha, size in ((70, -.18, .36, 44),
                                          (60, 0, 1, 55), (61, .18, 1, 55)):
            chosen = [r for r in rows if r['seed'] == seed]
            ax.scatter([r['config_index'] + offset for r in chosen],
                       [r['curve'][-1]['optimal_rate'] * 100 for r in chosen],
                       c=color, alpha=alpha, s=size, edgecolors='none', zorder=3)
        winner = tuning['winners'][agent]
        ax.axvspan(winner-.43, winner+.43, color=color, alpha=.08, zorder=0)
        ax.text(winner, 99, 'Chọn', color=color, ha='center', va='top',
                fontsize=10, fontweight='bold')
    axes[0].set_ylabel('Tỷ lệ tối ưu trên tập tinh chỉnh (%)', fontsize=10, color=TEXT)
    handles = [Line2D([], [], marker='o', linestyle='none', color=SECONDARY,
                      alpha=.36, markersize=7, label='Seed 70: sàng lọc'),
               Line2D([], [], marker='o', linestyle='none', color=SECONDARY,
                      markersize=7, label='Seed 60, 61: chọn cuối'),
               Line2D([], [], linestyle=(0, (5, 3)), color=SECONDARY,
                      label='FirstFit')]
    fig.legend(handles=handles, loc='upper center', ncol=3, frameon=False,
               fontsize=9, bbox_to_anchor=(.5, .96))
    fig.suptitle('Tinh chỉnh siêu tham số trên 80 bài', fontsize=14, color=TEXT, y=1.01)
    fig.subplots_adjust(left=.07, right=.99, bottom=.36, top=.84, wspace=.2)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor=SURFACE, bbox_inches='tight')
    plt.close(fig)


def plot_curves(pilot, path):
    """Plot tune optimality and validity for the one-seed pilot."""
    colors = {'linear_q': '#2a78d6', 'dqn': '#eb6834', 'ppo': '#1baf7a'}
    names = {'linear_q': 'Linear Q', 'dqn': 'Double DQN', 'ppo': 'PPO'}
    baselines = {'FirstFit': ('#52514e', (0, (5, 3))),
                 'BFD': ('#898781', (0, (2, 2))),
                 'random': ('#898781', (0, (7, 3)))}
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.3), sharex=True, sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, (key, title) in zip(axes, [('optimal_rate', 'Tỷ lệ tối ưu'),
                                       ('valid_rate', 'Tỷ lệ hợp lệ')]):
        ax.set_facecolor(SURFACE)
        ax.set_title(title, fontsize=11, color=TEXT)
        ax.set_xlim(0, pilot['steps'] * 1.18)
        ax.set_ylim(0, 100)
        ax.set_xlabel('Bước tương tác với môi trường', fontsize=10, color=TEXT)
        ax.set_ylabel('Tỷ lệ (%)', fontsize=10, color=TEXT)
        ax.grid(color=HAIRLINE, linewidth=.7)
        ax.spines[['top', 'right']].set_visible(False)
        ax.spines[['left', 'bottom']].set_color(HAIRLINE)
        ax.tick_params(labelsize=9, colors=SECONDARY)
        for name, color in colors.items():
            rows = pilot['agents'][name]['evaluations']
            ax.plot([r['step'] for r in rows], [r[key]*100 for r in rows],
                    color=color, linewidth=2, label=names[name], zorder=3)
        labels = sorted([(pilot['baselines'][name][key]*100, name) for name in baselines])
        positions = []
        for value, name in labels:
            y = min(97, max(3, value))
            if positions and y - positions[-1] < 6:
                y = positions[-1] + 6
            positions.append(y)
            color, dash = baselines[name]
            ax.hlines(value, 0, pilot['steps'], color=color, linewidth=1, linestyle=dash, zorder=2)
        if positions and positions[-1] > 97:
            positions = [x - positions[-1] + 97 for x in positions]
        for (_, name), y in zip(labels, positions):
            ax.text(pilot['steps']*1.025, y, 'Ngẫu nhiên' if name == 'random' else name, fontsize=9,
                    color=baselines[name][0], va='center')
    axes[0].legend(loc='lower right', frameon=False, fontsize=9)
    fig.suptitle('Chạy thử 1 seed, tập tinh chỉnh 80 bài', fontsize=14,
                 color=TEXT, y=.98)
    fig.subplots_adjust(left=.07, right=.97, bottom=.14, top=.84, wspace=.24)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def plot_episode(instance, actions, path):
    env = PlacementEnv(instance)
    env.reset()
    actions = list(actions)
    if len(actions) != 5:
        raise ValueError('The figure requires five actions.')
    fig, axes = plt.subplots(2, 5, figsize=(17.5, 8.4),
                             gridspec_kw={'height_ratios': [1, 1.12]})
    fig.patch.set_facecolor(SURFACE)
    fig.suptitle(f"Một lượt gán 5 tác vụ vào 3 máy chủ ({instance['instance_id']})", fontsize=16,
                 color=TEXT, y=0.98)
    for step, action in enumerate(actions):
        task, host = divmod(action, 3)
        mask = env.action_mask().reshape(5, 3)
        if not mask[task, host]:
            raise ValueError(f'Action {action} is illegal at step {step + 1}.')
        top, bottom = axes[:, step]
        for ax in (top, bottom):
            ax.set_facecolor(SURFACE)
            for spine in ax.spines.values():
                spine.set_visible(False)
        for t in range(5):
            for h in range(3):
                chosen = (t, h) == (task, host)
                legal = mask[t, h]
                top.add_patch(Rectangle((h, t), 1, 1,
                              facecolor=CHOSEN if chosen else LEGAL if legal else BLOCKED,
                              edgecolor=HAIRLINE, linewidth=1))
                if not legal:
                    top.text(h + .5, t + .5, '×', ha='center', va='center',
                             fontsize=13, color=SECONDARY)
        top.set_xlim(0, 3)
        top.set_ylim(5, 0)
        top.set_aspect('equal')
        top.set_xticks([.5, 1.5, 2.5], ['H0', 'H1', 'H2'], fontsize=10)
        top.xaxis.tick_top()
        top.set_yticks([t + .5 for t in range(5)],
                       [f"T{t} ({row['cpu']}, {row['ram']})"
                        for t, row in enumerate(instance['tasks'])], fontsize=9)
        top.tick_params(length=0, colors=TEXT, pad=5)
        before = env.capacity - env.remaining
        _, reward, done = env.step(action)
        top.set_title(f'Bước {step + 1}: T{task} → H{host}\nThưởng {reward:+d}',
                      fontsize=11, color=TEXT, pad=30)

        max_capacity = int(env.capacity.max())
        for h in range(3):
            for resource, offset in enumerate((0, 1)):
                y = h * 2 + offset
                capacity = int(env.capacity[h, resource])
                previous = int(before[h, resource])
                added = int(env.demand[task, resource]) if h == host else 0
                left = 1.08
                bottom.text(left - .18, y + .34, f'H{h} {"CPU" if resource == 0 else "RAM"}',
                            fontsize=9, color=TEXT, va='center', ha='right')
                bottom.add_patch(Rectangle((left, y + .12), capacity, .44,
                                 facecolor=SURFACE, edgecolor=HAIRLINE, linewidth=1))
                if previous:
                    bottom.add_patch(Rectangle((left, y + .12), previous, .44,
                                     facecolor=USED, edgecolor='none'))
                if added:
                    bottom.add_patch(Rectangle((left + previous, y + .12), added, .44,
                                     facecolor=CHOSEN, edgecolor='none'))
                bottom.text(left + max_capacity + .12, y + .34,
                            f'{previous + added}/{capacity}', va='center',
                            fontsize=9, color=SECONDARY)
        bottom.set_xlim(0, 1.08 + max_capacity + 1.15)
        bottom.set_ylim(6.2, -.25)
        bottom.set_xticks([])
        bottom.set_yticks([])
        bottom.set_title('Máy chủ sau bước gán', fontsize=10, color=SECONDARY, pad=8)
        if done and step < 4:
            raise ValueError('Episode finished before the fifth action.')
    fig.legend(handles=[Patch(facecolor=LEGAL, label='Hợp lệ'),
                        Patch(facecolor=CHOSEN, label='Đã chọn / vừa thêm'),
                        Patch(facecolor=USED, label='Đã dùng'),
                        Patch(facecolor=BLOCKED, label='Bị chặn (×)')],
               loc='lower center', ncol=4, frameon=False, fontsize=10,
               bbox_to_anchor=(.5, .015))
    fig.subplots_adjust(left=.08, right=.99, top=.82, bottom=.1,
                        wspace=.52, hspace=.36)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def plot_data(root, path):
    splits = load_splits(root)
    frozen = load_dataset(root)
    cases = [frozen['development_instance'], *frozen['validation_instances']]
    markers = {2: [], 3: []}
    for case in cases:
        audit = assignment_audit(case)
        markers[audit['optimum']].append((audit['feasible_assignments'], case['instance_id']))
    parts = [('train', 'Huấn luyện'), ('tune', 'Tinh chỉnh'), ('heldout', 'Giữ lại')]
    bins = {2: np.arange(0, 249, 8), 3: np.arange(0, 101, 4)}
    heights = {}
    for row, (part, _) in enumerate(parts):
        for col, optimum in enumerate((2, 3)):
            values = [r['feasible'] for r in splits[part] if r['optimum'] == optimum]
            heights[row, col] = 100 * np.histogram(values, bins[optimum])[0] / len(values)
    maxima = {col: max(heights[row, col].max() for row in range(3)) for col in range(2)}
    fig, axes = plt.subplots(3, 2, figsize=(12.4, 9.1), sharex='col')
    fig.patch.set_facecolor(SURFACE)
    fig.suptitle('Độ khó của ba tập dữ liệu 5×3', fontsize=15, color=TEXT, y=.985)
    for row, (part, label) in enumerate(parts):
        for col, optimum in enumerate((2, 3)):
            ax = axes[row, col]
            edges = bins[optimum]
            ax.set_facecolor(SURFACE)
            ax.bar(edges[:-1] + .35, heights[row, col], width=np.diff(edges) - .7,
                   align='edge', color=CHOSEN, zorder=3)
            ax.set_xlim(0, edges[-1])
            ax.set_ylim(0, maxima[col] * 1.35)
            ax.grid(axis='y', color=HAIRLINE, linewidth=.7, zorder=0)
            ax.spines[['top', 'right']].set_visible(False)
            ax.spines[['left', 'bottom']].set_color(HAIRLINE)
            ax.tick_params(labelsize=9, colors=SECONDARY, length=3)
            ax.set_ylabel(f'{label} (n={len(splits[part])})\nTỷ lệ (%)' if col == 0 else 'Tỷ lệ (%)',
                          fontsize=9, color=SECONDARY)
            if row == 0:
                ax.set_title(f'Tối ưu: {optimum} máy chủ', fontsize=11, color=TEXT, pad=7)
            if row == 2:
                ax.set_xlabel('Số cách gán khả thi / 243', fontsize=10, color=TEXT)
            for index, (value, case_id) in enumerate(sorted(markers[optimum])):
                ax.axvline(value, color='#eb6834', linestyle=(0, (4, 3)), linewidth=1.2,
                           ymax=.79, zorder=4)
                if row == 0:
                    ax.text(value, maxima[col] * (1.12 if index % 2 else 1.23), case_id,
                            fontsize=9, color=TEXT, ha='center', va='center',
                            bbox=dict(facecolor=SURFACE, edgecolor='none', pad=1.5))
    fig.subplots_adjust(left=.115, right=.985, bottom=.075, top=.91, hspace=.32, wspace=.2)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def _b6_style(ax):
    ax.set_facecolor(SURFACE)
    ax.tick_params(colors=SECONDARY, labelsize=9)
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['left', 'bottom']].set_color(HAIRLINE)
    ax.grid(axis='x', color=HAIRLINE, linewidth=.7)
    ax.set_axisbelow(True)


def plot_b6(root):
    """Draw the five read-only B6 comparisons from the locked evaluation."""
    from experiments.rl_5x3 import agents
    from src.classical_baselines import solve_heuristic
    root = Path(root)
    base = root / 'data/reference_results/phase6_rl5x3'
    n29 = root / 'data/reference_results/phase5_classical_validation/t5_20261027T070824197389Z'
    result = json.loads((base / 'evaluation/results.json').read_text(encoding='utf-8'))
    training = json.loads((base / 'official/training.json').read_text(encoding='utf-8'))
    with (n29 / 'classical_comparison.csv').open(encoding='utf-8-sig', newline='') as f:
        classical = list(csv.DictReader(f))
    with (n29 / 'quantum_comparison.csv').open(encoding='utf-8-sig', newline='') as f:
        quantum = list(csv.DictReader(f))
    out = base / 'figures'
    out.mkdir(parents=True, exist_ok=True)
    names = {'FirstFit': 'FirstFit', 'BFD': 'BFD', 'random': 'Ngẫu nhiên',
             'linear_q': 'Linear Q', 'dqn': 'Double DQN', 'ppo': 'PPO'}
    colors = {'FirstFit': '#777773', 'BFD': '#adaba3', 'random': '#c8c6c0',
              'linear_q': '#2a78d6', 'dqn': '#eb6834', 'ppo': '#1baf7a',
              'valid_dw': '#786ca8', 'standard_x': '#9a8b74',
              'uniform_encoded': '#555c62'}

    # Held-out: intervals supplied by evaluation (Wilson for heuristics,
    # instance bootstrap for RL); exact random expectation has no interval.
    methods = list(names)
    fig, (a, b) = plt.subplots(1, 2, figsize=(15.8, 6.1), gridspec_kw={'width_ratios': [1, 1.1]})
    fig.patch.set_facecolor(SURFACE)
    for ax in (a, b): _b6_style(ax)
    for i, method in enumerate(methods):
        row = result['heldout'][method]
        mean = row['optimal_count'] / 80 * 100
        a.barh(i, mean, color=colors[method], height=.52)
        if row['ci95']:
            lo, hi = np.array(row['ci95']) * 100
            a.errorbar(mean, i, xerr=[[mean-lo], [hi-mean]], fmt='none', color=TEXT, capsize=3, lw=1)
        if method in ('linear_q', 'dqn', 'ppo'):
            counts = list(row['per_seed_optimal_counts'].values())
            a.scatter(np.array(counts)/80*100, [i]*5, s=13, color=SURFACE,
                      edgecolors=TEXT, linewidths=.6, zorder=5)
        a.text(104, i, f'{mean:.1f}%', va='center', fontsize=9, color=TEXT)
    a.axvline(100, color=SECONDARY, linestyle='--', lw=1)
    a.text(99, -.75, 'MILP 100%', ha='right', fontsize=9, color=SECONDARY)
    a.set_yticks(range(6), [names[m] for m in methods]); a.invert_yaxis()
    a.set_xlim(0, 112); a.set_xlabel('Tỷ lệ tối ưu (%)'); a.set_title('80 ca giữ lại', color=TEXT)
    strata = [('2_tight', '2 chặt'), ('2_loose', '2 lỏng'),
              ('3_tight', '3 chặt'), ('3_loose', '3 lỏng')]
    smethods = ['FirstFit', 'BFD', 'linear_q', 'dqn', 'ppo']
    x = np.arange(4)
    for j, method in enumerate(smethods):
        vals = [result['heldout'][method]['strata'][s] for s, _ in strata]
        vals = [v['mean'] if isinstance(v, dict) else v for v in vals]
        b.bar(x + (j-2)*.17, vals, .16, color=colors[method], label=names[method])
    b.set_xticks(x, [label for _, label in strata]); b.set_ylim(0, 22)
    b.set_ylabel('Số ca tối ưu / 20'); b.set_title('Theo tầng', color=TEXT)
    b.legend(ncol=5, loc='upper center', bbox_to_anchor=(.5, 1.02), frameon=False, fontsize=9)
    fig.suptitle('B6 · Hiệu quả trên tập giữ lại', color=TEXT, fontsize=15, y=.99)
    fig.text(.5, .92, 'Cột RL là trung bình của 5 seed; chấm trắng là từng seed. Râu: khoảng tin cậy 95%.',
             ha='center', color=SECONDARY, fontsize=9)
    fig.subplots_adjust(top=.82, bottom=.12, left=.09, right=.98, wspace=.28)
    fig.savefig(out/'b6_heldout.png', dpi=160, facecolor=SURFACE); plt.close(fig)

    cases = list(result['frozen'])
    optimum = {c: result['frozen'][c]['MILP']['objective'] for c in cases}
    cols = ['FirstFit', 'BFD', 'MILP', 'valid_dw', 'linear_q', 'dqn', 'ppo']
    xs = [0, 1, 2, 3, 4.2, 5.2, 6.2]
    qrows = {r['instance_id']: r for r in result['quantum_p2'] if r['variant'] == 'valid_dw'}
    fig, ax = plt.subplots(figsize=(15.5, 4.5)); fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    status_color = {'optimal': '#d7eee2', 'suboptimal': '#f6e6c9', 'none': '#f4d5d0'}
    for i, case in enumerate(cases):
        rows = result['frozen'][case]
        for j, method in enumerate(cols):
            if method == 'valid_dw':
                q = qrows[case]
                label = f"tối ưu: {float(q['p_opt'])*100:.2f}%\nhợp lệ: {float(q['p_valid'])*100:.2f}%"
                color = '#e6e3f1'
            elif method in ('linear_q', 'dqn', 'ppo'):
                seeds = [rows[f'{method}_s{s}'] for s in range(70, 75)]
                k = sum(r['optimal'] for r in seeds)
                state = 'optimal' if k == 5 else 'suboptimal' if any(r['valid'] for r in seeds) else 'none'
                label = f'{k}/5 seed tối ưu'
                color = status_color[state]
            else:
                r = rows[method]
                state = 'optimal' if r['optimal'] else 'suboptimal' if r['valid'] else 'none'
                label = str(r['objective']) if r['valid'] else 'kẹt'
                color = status_color[state]
            ax.add_patch(Rectangle((xs[j]-.48, i-.45), .96, .9, facecolor=color, edgecolor=SURFACE, lw=2))
            ax.text(xs[j], i, label, ha='center', va='center', fontsize=9, color=TEXT)
    ax.set_xlim(-.5, 6.7); ax.set_ylim(3.5, -.5)
    ax.set_xticks(xs, ['FirstFit', 'BFD', 'MILP', 'QAOA valid_dw\np=2', 'Linear Q', 'Double DQN', 'PPO greedy'])
    ax.set_yticks(range(4), [f'{c}  ·  tối ưu {optimum[c]} host' for c in cases])
    ax.tick_params(length=0, labelsize=9, colors=TEXT)
    ax.spines[:].set_visible(False)
    fig.suptitle('B6 · Bốn ca cố định', fontsize=15, color=TEXT)
    fig.legend(handles=[Patch(color=status_color[k], label=v) for k,v in
                        [('optimal','Tối ưu'), ('suboptimal','Có lời giải, chưa tối ưu'), ('none','Không có lời giải')]] +
               [Patch(color='#e6e3f1', label='QAOA: xác suất mỗi shot (từ N27/N28)')],
               loc='lower center', ncol=4, frameon=False, fontsize=9)
    fig.subplots_adjust(left=.19, right=.99, top=.84, bottom=.23)
    fig.savefig(out/'b6_frozen.png', dpi=160, facecolor=SURFACE); plt.close(fig)

    qmap = {(r['instance_id'], r['variant']): float(r['p_opt']) for r in result['quantum_p2']}
    cmap = {(r['instance_id'], r['method']): float(r['p_opt']) for r in result['controls']}
    pmethods = ['valid_dw', 'standard_x', 'ppo', 'random', 'uniform_encoded']
    pnames = ['QAOA valid_dw p=2', 'QAOA standard_x p=2', 'PPO lấy mẫu',
              'Ngẫu nhiên hợp lệ', 'N29 uniform_encoded']
    fig, axes = plt.subplots(1, 4, figsize=(17, 5.6), sharey=True); fig.patch.set_facecolor(SURFACE)
    for ax, case in zip(axes, cases):
        _b6_style(ax)
        ppo = result['frozen'][case]['ppo_stochastic']
        vals = [qmap[case, 'valid_dw'], qmap[case, 'standard_x'], ppo['mean_p_opt'],
                result['frozen'][case]['random']['p_opt'], cmap[case, 'uniform_encoded']]
        ax.bar(range(5), vals, color=[colors[m] for m in pmethods], width=.65)
        seed_vals = [r['p_opt'] for r in ppo['per_seed'].values()]
        ax.errorbar(2, vals[2], yerr=[[vals[2]-min(seed_vals)], [max(seed_vals)-vals[2]]],
                    fmt='none', color=TEXT, capsize=3, lw=1)
        for j, v in enumerate(vals):
            ax.text(j+.22, v/2 if v >= .5 else v*1.27, f'{v*100:.3g}%', rotation=90,
                    ha='center', va='center' if v >= .5 else 'bottom', fontsize=9,
                    color=SURFACE if v >= .5 else TEXT)
        ax.set_yscale('log'); ax.set_ylim(1e-4, 1)
        ax.set_xticks(range(5), ['valid_dw', 'standard_x', 'PPO', 'Random', 'Encoded'], rotation=50, ha='right')
        ax.set_title(case, color=TEXT, fontsize=10)
    axes[0].set_ylabel('Xác suất tối ưu / 1 mẫu')
    fig.suptitle('B6 · Xác suất đạt tối ưu trong một mẫu', fontsize=15, color=TEXT)
    fig.text(.5, .88, '1 mẫu = 1 shot QAOA = 1 lượt PPO lấy mẫu', ha='center', fontsize=9, color=SECONDARY)
    fig.legend(handles=[Patch(color=colors[m], label=n) for m,n in zip(pmethods,pnames)],
               loc='lower center', ncol=5, frameon=False, fontsize=9)
    fig.subplots_adjust(left=.065, right=.99, top=.78, bottom=.31, wspace=.12)
    fig.savefig(out/'b6_probability.png', dpi=160, facecolor=SURFACE); plt.close(fig)

    # Trace: retain the solver's own task order and placements; use the exact
    # greedy action rule from agents for the third row.
    data = load_dataset(root)
    case = next(c for c in [data['development_instance'], *data['validation_instances']]
                if c['instance_id'] == 'v5x3_2')
    traces = [(m, solve_heuristic(case, m)['trace']) for m in ('FirstFit', 'BFD')]
    model = agents.load(base/'official/runs/linear_q_s70.pt')
    env = PlacementEnv(case)
    trace = []
    while not env.done:
        values = agents.scores(model, env).copy()
        values[~env.action_mask()] = -np.inf
        action = int(np.argmax(values)); task, host = divmod(action, 3)
        trace.append(dict(task_index=task, host_index=host)); env.step(action)
    assert env.result()['objective'] == result['frozen']['v5x3_2']['linear_q_s70']['objective']
    assert all(t[-1]['host_index'] is None for _, t in traces)
    traces.append(('Linear Q · seed 70', trace))
    demand, capacity = PlacementEnv(case).demand, PlacementEnv(case).capacity
    fig, axes = plt.subplots(3, 1, figsize=(13, 7.8)); fig.patch.set_facecolor(SURFACE)
    for ax, (method, trace) in zip(axes, traces):
        ax.set_facecolor(SURFACE); ax.axis('off')
        remaining = capacity.copy()
        ax.text(.01, .91, method, fontsize=12, weight='bold', color=colors.get(method, colors['linear_q']), transform=ax.transAxes)
        for step, item in enumerate(trace):
            t, h = item['task_index'], item['host_index']
            x = .23 + step*.15
            ax.text(x, .91, f'{step+1}. T{t} → ' + (f'H{h}' if h is not None else
                    f'KẸT\ncần {demand[t, 0]}/{demand[t, 1]}'),
                    ha='center', fontsize=9, color=TEXT, transform=ax.transAxes)
            if h is not None: remaining[h] -= demand[t]
            for host in range(3):
                for resource in range(2):
                    y = .71 - host*.22 - resource*.07
                    fill = 1-remaining[host, resource]/capacity[host, resource]
                    ax.add_patch(Rectangle((x-.06, y), .12, .045, facecolor=HAIRLINE, transform=ax.transAxes))
                    ax.add_patch(Rectangle((x-.06, y), .12*fill, .045,
                                           facecolor='#2a78d6' if resource == 0 else '#eb6834', transform=ax.transAxes))
            ax.text(x, .03, 'CPU / RAM', ha='center', fontsize=9, color=SECONDARY, transform=ax.transAxes)
        for host, (cpu, ram) in enumerate(capacity):
            ax.text(.015, .68-host*.22, f'H{host} ({cpu}/{ram})', fontsize=9,
                    va='center', color=SECONDARY, transform=ax.transAxes)
        ax.text(.98, .91, 'đủ 5 tác vụ' if len(trace)==5 and trace[-1]['host_index'] is not None else 'thất bại',
                ha='right', fontsize=9, color=SECONDARY, transform=ax.transAxes)
    fig.suptitle('B6 · v5x3_2: thứ tự đặt tác vụ và mức dùng host', fontsize=15, color=TEXT)
    fig.text(.5, .045, 'Mỗi cột: sau một bước. Thanh xanh: CPU; cam: RAM. KẸT: không host nào đủ tài nguyên.',
             ha='center', color=SECONDARY, fontsize=9)
    fig.subplots_adjust(top=.89, bottom=.09, left=.03, right=.98, hspace=.17)
    fig.savefig(out/'b6_v5x3_2_trace.png', dpi=160, facecolor=SURFACE); plt.close(fig)

    train = training['runs']
    timing = result['timing']['inference_seconds']
    groups = [
        ('FirstFit / ca', [float(r['solve_seconds']) for r in classical if r['algorithm']=='FirstFit'], colors['FirstFit']),
        ('BFD / ca', [float(r['solve_seconds']) for r in classical if r['algorithm']=='BFD'], colors['BFD']),
        ('MILP / ca', [float(r['solve_seconds']) for r in classical if r['algorithm']=='MILP'], '#555c62'),
    ]
    for agent in ('linear_q', 'dqn', 'ppo'):
        groups.append((names[agent]+' suy luận / ca', [v for c in timing.values() for k,v in c.items() if k.startswith(agent+'_')], colors[agent]))
    groups.append(('QAOA valid_dw huấn luyện / ca',
                   [float(r['elapsed_stage_seconds']) for r in quantum if r['variant']=='valid_dw' and r['p']=='2'], colors['valid_dw']))
    for agent in ('linear_q', 'dqn', 'ppo'):
        groups.append((names[agent]+' huấn luyện / lần', [float(r['train_seconds']) for r in train if r['agent']==agent], colors[agent]))
    fig, ax = plt.subplots(figsize=(12.8, 6.3)); fig.patch.set_facecolor(SURFACE); _b6_style(ax)
    for i, (label, values, color) in enumerate(groups):
        mid = float(np.median(values))
        ax.plot([min(values), max(values)], [i, i], color=color, lw=4, alpha=.45)
        ax.scatter(values, [i]*len(values), color=color, s=17, alpha=.6, zorder=3)
        ax.scatter([mid], [i], color=color, s=65, edgecolors=TEXT, linewidths=.5, zorder=4)
        scaled, unit = ((mid*1e6, 'µs') if mid < 1e-3 else
                        (mid*1e3, 'ms') if mid < 1 else
                        (mid, 's') if mid < 60 else (mid/60, 'phút'))
        value = f'{scaled:.1f}'.rstrip('0').rstrip('.') if scaled < 10 else f'{scaled:.0f}'
        ax.text(mid*1.2, i-.13, f'{value} {unit}', fontsize=9, color=TEXT)
    ax.set_xscale('log'); ax.set_xlim(1e-6, 1e5)
    ax.set_yticks(range(len(groups)), [g[0] for g in groups]); ax.invert_yaxis()
    ax.set_xlabel('Giây (thang log); chấm lớn = trung vị, đoạn = min–max')
    fig.suptitle('B6 · Chi phí thời gian', fontsize=15, color=TEXT)
    fig.text(.5, .91, 'RL huấn luyện một lần (4 lượt chạy song song), sau đó suy luận mỗi ca trong mili giây; QAOA huấn luyện từng ca.',
             ha='center', fontsize=9, color=SECONDARY)
    fig.subplots_adjust(left=.26, right=.97, top=.83, bottom=.12)
    fig.savefig(out/'b6_time.png', dpi=160, facecolor=SURFACE); plt.close(fig)


if __name__ == '__main__':
    import sys
    root = Path(__file__).resolve().parents[2]
    if len(sys.argv) > 1 and sys.argv[1] == 'b6':
        plot_b6(root)
        raise SystemExit
    data = load_dataset(root)
    case = next(i for i in data['validation_instances'] if i['instance_id'] == 'v5x3_2')
    plot_episode(case, [2, 4, 7, 9, 12],
                 root / 'data/reference_results/phase6_rl5x3/figures/b1_episode.png')
    plot_data(root, root / 'data/reference_results/phase6_rl5x3/figures/b2_data.png')
