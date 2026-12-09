"""Frozen seed extension for the N36 large v1 cases."""
import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
import traceback

from experiments.hard2 import campaign
from experiments.hard2.campaign import (BENCH, BENCH_V1, Lock, domain, hashes,
                                        read, recorded, run_one, sha, source_hashes, write)


OUTPUT = campaign.ROOT / 'data/reference_results/phase7_hard/n37b_seeds'
N36_PROTOCOL = campaign.ROOT / 'data/reference_results/phase7_hard/n36_qaoa/protocol.json'
# Reuse the N36 domain cache (same cases, same energies; read-only for existing entries).
DOMAIN_CACHE = campaign.OUTPUT / 'domain_cache'


def matrix():
    cases = read(BENCH_V1 / 'dataset.json')
    return [dict(tier=tier, benchmark='v1', case=case['instance_id'], p=p,
                 angle_mode='cobyla', seed=seed)
            for tier, level, p, seeds in ((1, 'L3', 1, (1, 2)),
                                          (2, 'L3', 2, (1, 2)),
                                          (3, 'L4', 1, (1,)))
            for seed in seeds for case in cases if case['level'] == level]


def dataset_hashes():
    return hashes(sorted(BENCH.glob('*.json')) + sorted(BENCH_V1.glob('*.json')))


def source_hashes_extended():
    return {**source_hashes(), **hashes([Path(__file__)])}


def freeze(output=OUTPUT):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    parent = read(N36_PROTOCOL)
    parameters = ('penalties', 'shots', 'maxiter', 'rhobeg', 'tol',
                  'initial_point_rule', 'precision', 'simulator',
                  'memory_cap_gib', 'package_versions')
    protocol = dict(status='FROZEN', created_utc=datetime.now(timezone.utc).isoformat(),
                    matrix=matrix(), n36_protocol_sha256=sha(N36_PROTOCOL),
                    dataset_sha256=dataset_hashes(), source_sha256=source_hashes_extended(),
                    **{key: parent[key] for key in parameters})
    output.mkdir(parents=True, exist_ok=False)
    write(output / 'protocol.json', protocol)
    write(output / 'ledger.json', {})
    return protocol


def checked(output=OUTPUT):
    protocol = read(Path(output) / 'protocol.json')
    if protocol['status'] != 'FROZEN' or protocol['source_sha256'] != source_hashes_extended():
        raise ValueError('Frozen source changed')
    if protocol['dataset_sha256'] != dataset_hashes():
        raise ValueError('Frozen dataset changed')
    if protocol['n36_protocol_sha256'] != sha(N36_PROTOCOL):
        raise ValueError('Frozen N36 protocol changed')
    return protocol


def path_for(row, output=OUTPUT):
    return campaign.path_for(row, output)


def run(tier, max_minutes=None, output=OUTPUT):
    output = Path(output)
    protocol = checked(output)
    cases = {case['instance_id']: case for case in read(BENCH_V1 / 'dataset.json')}
    deadline = perf_counter() + 60 * max_minutes if max_minutes is not None else float('inf')
    ledger = read(output / 'ledger.json')
    with Lock(output):
        for row in protocol['matrix']:
            if row['tier'] > tier or perf_counter() >= deadline:
                break
            path = path_for(row, output)
            previous = read(path) if path.exists() else None
            if previous and (previous['status'] == 'done' or previous.get('attempt', 1) >= 2):
                continue
            try:
                report = run_one(row, cases[row['case']], None, protocol['shots'], DOMAIN_CACHE)
            except Exception as error:
                report = dict(row, status='failed', error=f'{type(error).__name__}: {error}',
                              traceback=traceback.format_exc(limit=8), time_s=0, peak_rss_mb=None)
            report['attempt'] = previous.get('attempt', 1) + 1 if previous else 1
            if previous:
                report['previous_failure'] = {key: previous.get(key) for key in ('status', 'error', 'time_s')}
            recorded(output, ledger, path, report)
            print(f"tier {row['tier']} {row['case']} p{row['p']} {row['angle_mode']}: "
                  f"{report['status']} {report['time_s']:.1f}s", flush=True)


def status(output=OUTPUT):
    protocol = checked(output)
    for tier in sorted({row['tier'] for row in protocol['matrix']}):
        rows = [row for row in protocol['matrix'] if row['tier'] == tier]
        reports = [read(path_for(row, output)) if path_for(row, output).exists() else None for row in rows]
        counts = {state: sum(report is not None and report['status'] == state for report in reports)
                  for state in ('done', 'failed', 'BLOCKED_MEMORY')}
        counts['pending'] = len(rows) - sum(counts.values())
        print(f'tier {tier}: {counts}')


def summarize(output=OUTPUT):
    output = Path(output)
    protocol = checked(output)
    cases = {case['instance_id']: case for case in read(BENCH_V1 / 'dataset.json')}
    labels = read(BENCH_V1 / 'labels.json')['test']
    fields = ('instance_id size n m rho_target correlation trap policy p seed hosts feasible milp_hosts '
              'gap optimal best_shot_hosts p_feasible p_opt expected_energy nfev time_s peak_rss_mb '
              'qubits precision angle_mode leakage status').split()
    rows = []
    for item in protocol['matrix']:
        case = cases[item['case']]
        report_path = path_for(item, output)
        report = read(report_path) if report_path.exists() else {'status': 'pending'}
        hosts = report.get('hosts')
        label = labels[item['case']]
        rows.append(dict(instance_id=item['case'], size=case.get('size', case.get('level')),
                         n=len(case['tasks']), m=len(case['hosts']), rho_target=case['rho_target'],
                         correlation=case['correlation'], trap=label.get('trap'), policy='qaoa_valid_dw',
                         p=item['p'], seed=item['seed'], hosts=hosts, feasible=report.get('feasible'),
                         milp_hosts=label['milp_hosts'],
                         gap=hosts - label['milp_hosts'] if hosts is not None else None,
                         optimal=report.get('optimal'),
                         **{key: report.get(key) for key in fields[15:]
                            if key not in ('status', 'precision', 'angle_mode')},
                         precision='double', angle_mode=item['angle_mode'], status=report['status']))
    with (output / 'results.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows([{key: row.get(key) for key in fields} for row in rows])
    counts = {state: sum(row['status'] == state for row in rows)
              for state in ('done', 'failed', 'BLOCKED_MEMORY', 'pending')}
    write(output / 'summary.json', {'counts': counts, 'total': len(rows)})
    files = sorted(path for path in output.rglob('*') if path.is_file() and path.name not in ('manifest.json', 'run.lock')
                   and 'domain_cache' not in path.parts)
    write(output / 'manifest.json', {'files_sha256': {
        path.relative_to(output).as_posix(): sha(path) for path in files}})
    print(counts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('freeze', 'run', 'status', 'summarize'))
    parser.add_argument('--tier', type=int, choices=(1, 2, 3), default=3)
    parser.add_argument('--max-minutes', type=float)
    args = parser.parse_args()
    {'freeze': freeze, 'run': lambda: run(args.tier, args.max_minutes),
     'status': status, 'summarize': summarize}[args.command]()


if __name__ == '__main__':
    main()
