"""Build Kanta receipts and require a complete canonical reconciliation."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = Path.cwd()
RULES = 'data/campaign/rules.csv'
PAIRS = ((9794, 'kdKantaAudienceInGAATG'), (11380, 'kdKantaAudience1Bluffs'))


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )


refs = read(D / 'anchors-start.json')
base = Path(refs['layer'])
candidate = D / 'candidate'
prior = read(base / 'verified-mapped.json')
added = [
    ['csv', RULES, f'rules.csv#{rid}$options', 'verified_write'] for _, rid in PAIRS
]
assert len({tuple(r[:3]) for r in prior}) == len(prior)
assert not ({tuple(r[:3]) for r in prior} & {tuple(r[:3]) for r in added})
write(candidate / 'verified-mapped.json', prior + added)
write(candidate / 'result.json', added)
with (D / 'audit.log').open('w', encoding='utf-8') as log:
    subprocess.run(
        [
            sys.executable,
            '-X',
            'utf8',
            '-m',
            'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
            '--inventory',
            refs['canonical'],
            '--layer',
            str(candidate),
            '--stock',
            str(Path(refs['stock']) / RULES),
            '--output',
            str(D / 'audit-verified'),
        ],
        cwd=ROOT,
        stdout=log,
        stderr=subprocess.STDOUT,
        check=True,
    )
old = read(Path(refs['audit']) / 'mapped-dispositions.json')
new = read(D / 'audit-verified/mapped-dispositions.json')
canonical = read(Path(refs['canonical']))
fields = ('kind', 'path', 'key', 'status', 'source', 'translation', 'target')
assert len(old) == len(new) == len(canonical) == 17847
for i, (before, after, original) in enumerate(zip(old, new, canonical, strict=True)):
    assert [before[k] for k in fields] == [after[k] for k in fields] == original, i
    expected = next((rid for row, rid in PAIRS if row == i), None)
    if expected:
        assert before['resolution']['status'] == 'pending', i
        expected_resolution = {
            'status': 'verified_write',
            'target': ['csv', RULES, f'rules.csv#{expected}$options'],
            'additional_targets': [],
        }
        assert after == before | {'resolution': expected_resolution}, i
    else:
        assert after == before, i
assert read(candidate / 'verified-mapped.json') == prior + added
# Preserve the first-pass field witness as historical evidence for successor layers.
shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
subprocess.run([sys.executable, '-X', 'utf8', str(D / 'anchors.py'), 'end'], check=True)
(candidate / 'SUCCESS').write_text(
    'Kanta options replay and audit passed\n', encoding='utf-8'
)
print('PASS canonical 17847 exact diff: two dispositions, all other rows preserved')
print(f'PASS receipts {len(prior)} + 2; formal audit and final CAS snapshot')
