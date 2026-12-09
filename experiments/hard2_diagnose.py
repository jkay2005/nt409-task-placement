"""Read-only diagnosis of frozen hard2 QAOA decisions."""
import argparse
import csv
import hashlib
import json
import math
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import psutil

from experiments.hard2.domain import case_hash
from experiments.hard_figures import apply_style, footer, save


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'data/reference_results/phase7_hard'
QAOA = BASE / 'n36_qaoa'
BASELINES = BASE / 'n36_baselines'
REPORT = BASE / 'n36_report'
FIGURE = ROOT / 'figures/n36/diagnose_4host'
SIZES = (('v2', 'S21'), ('v2', 'S23'), ('v2', 'S25'), ('v2', 'L3'),
         ('v1', 'L3'), ('v1', 'L4'))
FIELDS = ('source benchmark case size m p angle_mode seed status class optimal '
          'p_opt p0_one_shot amplification O hit energy_rank e_opt e_bad').split()


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def classify(report, domain, p0):
    """Classify the recorded choice against the complete cached domain."""
    energy = domain['energy']
    optimal = domain['optimal']
    e_opt = float(np.min(energy[optimal]))
    e_bad = float(np.min(energy[~optimal]))
    if report['optimal']:
        label = 'OK'
    elif e_bad < e_opt - 1e-9:
        label = 'E'
    elif abs(e_bad - e_opt) <= 1e-9:
        label = 'E_tie'
    else:
        label = 'S'
    p_opt = float(report['p_opt'])
    return dict(class_=label, e_opt=e_opt, e_bad=e_bad,
                hit=-math.expm1(1024 * math.log1p(-p_opt)) if p_opt < 1 else 1.0,
                energy_rank=1 + int(np.searchsorted(domain.get('distinct_energy', np.unique(energy)),
                                                   float(report['energy']), side='left')),
                O=p_opt <= p0 if p0 is not None else None,
                amplification=p_opt / p0 if p0 else None)


def baseline_probabilities(files, inputs):
    result = {}
    for path in files:
        inputs[str(path.relative_to(ROOT)).replace('\\', '/')] = sha(path)
        with path.open(newline='', encoding='utf-8') as stream:
            for row in csv.DictReader(stream):
                if row['policy'] == 'sample_valid_dw' and row['K'] == '1':
                    benchmark = 'v1' if 'v1_sampler_' in str(path) else 'v2'
                    key = benchmark, row['instance_id']
                    value = float(row['p_opt_decision'])
                    if key in result and not math.isclose(result[key], value, abs_tol=1e-12):
                        raise ValueError(f'Conflicting p=0 baseline: {key}')
                    result[key] = value
    return result


def wait_for_memory():
    for attempt in range(20):
        if psutil.virtual_memory().available >= 3 * 2**30:
            return True
        if attempt < 19:
            time.sleep(30)
    return False


def summarize(rows):
    groups = defaultdict(list)
    headline = defaultdict(list)
    for row in rows:
        if row['status'] != 'done' or row['class'] == 'NOT_AVAILABLE':
            continue
        groups[(row['benchmark'], row['size'], row['m'], row['p'], row['angle_mode'])].append(row)
        if row['angle_mode'] == 'cobyla' and ((row['benchmark'] == 'v2' and row['p'] == 2)
                                              or (row['benchmark'] == 'v1' and row['p'] in (1, 2))):
            headline[(row['benchmark'], row['size'], row['m'])].append(row)

    def stats(key, members):
        count = Counter(row['class'] for row in members)
        misses = [r for r in members if r['class'] != 'OK']
        amps = [r['amplification'] for r in members if r['amplification'] is not None]
        hits = [r['hit'] for r in members]
        return {**key, 'runs': len(members),
                **{name: count[name] for name in ('OK', 'E', 'E_tie', 'S')},
                **{name + '_pct': 100 * count[name] / len(members)
                   for name in ('OK', 'E', 'E_tie', 'S')},
                'O_share_misses': (sum(r['O'] for r in misses if r['O'] is not None) /
                                   sum(r['O'] is not None for r in misses))
                                   if any(r['O'] is not None for r in misses) else None,
                'median_amplification': float(np.median(amps)) if amps else None,
                'mean_amplification': float(np.mean(amps)) if amps else None,
                'mean_hit': float(np.mean(hits)) if hits else None}

    return {'groups': [stats(dict(benchmark=b, size=s, m=m, p=p, angle_mode=a), members)
                       for (b, s, m, p, a), members in sorted(groups.items())],
            'headline': [stats(dict(benchmark=b, size=s, m=m), members)
                         for (b, s, m), members in sorted(headline.items())]}


def plot(rows, groups, source):
    apply_style()
    fig, (ax, scatter) = plt.subplots(2, 1, figsize=(11, 9), gridspec_kw={'height_ratios': [1, 1.15]})
    bars = defaultdict(Counter)
    for row in rows:
        if row['status'] == 'done' and row['angle_mode'] == 'cobyla' and (
                (row['benchmark'] == 'v2' and row['p'] == 2) or
                (row['benchmark'] == 'v1' and row['p'] == 1)):
            bars[(row['benchmark'], row['size'])][row['class']] += 1
    colors = {'OK': '#2E7D32', 'E': '#C65537', 'E_tie': '#E8A54B', 'S': '#456FAD'}
    labels = ['S21', 'S23', 'S25', 'L3 v2', 'L3 v1', 'L4 v1']
    for pos, key in enumerate(SIZES):
        group = bars.get(key)
        bottom = 0
        for label in colors:
            value = group[label] if group else 0
            ax.bar(pos, value, bottom=bottom, color=colors[label],
                   label=label if pos == 0 else None)
            bottom += value
    ax.axvline(1.5, color='#777', linestyle='--', linewidth=1)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_ylabel('Số run')
    ax.set_title('A. Nguyên nhân theo cỡ bài (COBYLA p2 v2; p1 v1)')
    ax.legend(ncol=4, loc='upper right')
    marker = {True: 'o', False: 'x'}
    for m, color in ((3, '#2F6DB5'), (4, '#C65537')):
        for optimal in (True, False):
            selected = [r for r in rows if r['status'] == 'done' and r['m'] == m
                        and r['optimal'] is optimal and r['p0_one_shot'] is not None
                        and r['p0_one_shot'] > 0 and r['p_opt'] > 0]
            if selected:
                scatter.scatter([r['p0_one_shot'] for r in selected],
                                [r['p_opt'] for r in selected], c=color,
                                marker=marker[optimal], alpha=.55, s=22,
                                label=f'{m} host, {"đúng" if optimal else "trượt"}')
    scatter.set_xscale('log')
    scatter.set_yscale('log')
    lo, hi = scatter.get_xlim()
    scatter.plot([lo, hi], [lo, hi], color='#777', linestyle='--', linewidth=1)
    scatter.set_xlim(lo, hi)
    scatter.set_xlabel('p tối ưu, p=0 một shot')
    scatter.set_ylabel('p tối ưu, QAOA')
    scatter.set_title('B. Khuếch đại xác suất nghiệm tối ưu')
    scatter.legend(ncol=2, fontsize=8)
    footer(fig, f'Nguồn: {source}; N36 QAOA và baseline p=0 K=1')
    fig.tight_layout()
    save(fig, FIGURE)


def run(run_dirs, output=None):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = Path(output) if output else REPORT / f'diagnose_{stamp}'
    if output.exists():
        raise FileExistsError(output)
    inputs = {}
    cases = {}
    for benchmark, folder in (('v2', 'nt409_hard_v2'), ('v1', 'nt409_hard_v1')):
        path = ROOT / 'data/benchmarks' / folder / 'dataset.json'
        inputs[str(path.relative_to(ROOT)).replace('\\', '/')] = sha(path)
        cases.update({(benchmark, c['instance_id']): c for c in json.loads(path.read_text(encoding='utf-8'))})
    baseline_files = sorted(BASELINES.glob('run_*/results.csv')) + sorted(BASELINES.glob('v1_sampler_*/results.csv'))
    p0 = baseline_probabilities(baseline_files, inputs)
    rows = []
    for folder in run_dirs:
        folder = Path(folder)
        for path in sorted(folder.rglob('*.json')):
            report = json.loads(path.read_text(encoding='utf-8'))
            rel = str(path.relative_to(ROOT)).replace('\\', '/')
            inputs[rel] = sha(path)
            benchmark = report.get('benchmark', path.parent.parent.name)
            case_id = report.get('case', path.parent.name)
            case = cases.get((benchmark, case_id))
            rows.append(dict(source=rel, benchmark=benchmark, case=case_id,
                             size=case.get('size', case.get('level')) if case else None,
                             m=len(case['hosts']) if case else None, p=report.get('p'),
                             angle_mode=report.get('angle_mode'), seed=report.get('seed'),
                             status=report.get('status'), class_='', optimal=report.get('optimal'),
                             p_opt=report.get('p_opt'), p0_one_shot=p0.get((benchmark, case_id)),
                             amplification=None, O=None, hit=None, energy_rank=None,
                             e_opt=None, e_bad=None, _report=report, _cache=folder.parent / 'domain_cache'))
    by_case = defaultdict(list)
    for row in rows:
        if row['status'] == 'done':
            by_case[(row['benchmark'], row['case'])].append(row)
    fallback = [QAOA / 'domain_cache'] + sorted(BASELINES.glob('run_*/domain_cache'))
    for key, members in sorted(by_case.items()):
        case = cases.get(key)
        if case is None:
            for row in members:
                row['class_'] = 'NOT_AVAILABLE'
            continue
        filename = case_hash(case) + '.npz'
        candidates = [row['_cache'] / filename for row in members] + [d / filename for d in fallback]
        cache = next((p for p in candidates if p.exists()), None)
        if cache is None or not wait_for_memory():
            for row in members:
                row['class_'] = 'NOT_AVAILABLE'
                row['status'] = 'NOT_AVAILABLE'
            continue
        inputs[str(cache.relative_to(ROOT)).replace('\\', '/')] = sha(cache)
        with np.load(cache, allow_pickle=False) as saved:
            domain = {name: saved[name] for name in ('energy', 'feasible', 'optimal', 'hosts', 'index')}
        domain['distinct_energy'] = np.unique(domain['energy'])
        for row in members:
            values = classify(row['_report'], domain, row['p0_one_shot'])
            row.update(values)
            row['class'] = row.pop('class_')
        del domain
    for row in rows:
        row.pop('_report')
        row.pop('_cache')
        if 'class_' in row:
            row['class'] = row.pop('class_')
    groups = summarize(rows)
    output.mkdir(parents=True, exist_ok=False)
    with (output / 'per_run.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    (output / 'groups.json').write_text(json.dumps(groups, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    plot(rows, groups, output.relative_to(ROOT).as_posix())
    # Figure hashes live in this run's manifest; figures/n36/figure_manifest.json is hashed by the N36 report run.
    outputs = {name: sha(output / name) for name in ('per_run.csv', 'groups.json')}
    outputs.update({FIGURE.with_suffix(suffix).relative_to(ROOT).as_posix(): sha(FIGURE.with_suffix(suffix))
                    for suffix in ('.png', '.svg')})
    (output / 'manifest.json').write_text(json.dumps({'created_utc': stamp, 'inputs_sha256': inputs,
                                                     'outputs_sha256': outputs}, indent=2) + '\n', encoding='utf-8')
    return output, groups


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runs', type=Path, action='append', default=[])
    args = parser.parse_args()
    output, groups = run([QAOA / 'runs', *args.runs])
    print(output, len(groups['groups']), 'groups')


if __name__ == '__main__':
    main()
