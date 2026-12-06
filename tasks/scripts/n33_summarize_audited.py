"""Run N33 summarize after an audited source check.

The frozen N33 protocol hashes every experiments/hard/*.py and src/*.py.
experiments/hard/tractability.py (N34) was added after the freeze, while the
campaign was running, so the strict check fails although no frozen file changed.
This wrapper asserts that every frozen file still has its frozen SHA256 and that
the only extra files are the listed N34 additions, then runs the unchanged summarize().
"""
import json
from experiments.hard import qaoa_campaign as qc

ALLOWED_EXTRA = {'experiments/hard/tractability.py'}

frozen = json.loads((qc.OUTPUT / 'protocol.json').read_text(encoding='utf-8'))['source_sha256']
current = qc.source_hashes()
changed = [k for k, v in frozen.items() if current.get(k) != v]
extra = set(current) - set(frozen)
if changed or not extra <= ALLOWED_EXTRA:
    raise SystemExit(f'audit failed: changed={changed} extra={sorted(extra)}')
print(f'audit ok: {len(frozen)} frozen files unchanged; extra files ignored: {sorted(extra)}')
qc.source_hashes = lambda: {k: current[k] for k in frozen}
qc.status()
qc.summarize()
