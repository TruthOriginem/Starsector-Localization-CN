import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

T = Path(os.environ['TEMP'])
d = Path(__file__).resolve().parent
refs = json.loads((d / 'anchors-start.json').read_text(encoding='utf-8'))
ptr = T / 'starsector-rc9-remaining-data-f531f795'
files = [
    Path(refs['canonical']),
    Path(refs['audit']) / 'mapped-dispositions.json',
    Path(refs['stock']) / 'data/campaign/rules.csv',
    ptr / 'checked-data-layer-pointer.txt',
    ptr / 'checked-data-audit-pointer.txt',
    T / 'starsector-rc9-current-use-audit.txt',
]
files += [
    Path(
        (T / 'starsector-rc9-current-use-audit.txt')
        .read_text(encoding='utf-8-sig')
        .strip()
    )
    / 'latest-formal-v3-replay.txt',
    Path(refs['layer']) / 'verified-mapped.json',
    Path(refs['layer']) / 'changes.json',
]
files += sorted(p for p in (Path(refs['layer']) / 'overlay').rglob('*') if p.is_file())
files += [
    Path(refs['reviewed']) / n
    for n in (
        'starfarer_obf.jar',
        'starfarer.api.jar',
        'fs.common_obf.jar',
        'fs.sound_obf.jar',
    )
]
files += [
    Path(refs['stock']) / n
    for n in (
        'starfarer_obf.jar',
        'starfarer.api.jar',
        'fs.common_obf.jar',
        'fs.sound_obf.jar',
    )
]
state = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
state['repository HEAD'] = subprocess.check_output(
    ['git', 'rev-parse', 'HEAD'], text=True
).strip()
out = d / 'input-fingerprints.json'
if sys.argv[1] == 'start':
    out.write_text(json.dumps(state, indent=2), encoding='utf-8')
    print('PASS recorded input fingerprints', len(files))
else:
    before = json.loads(out.read_text(encoding='utf-8'))
    diff = [k for k in set(before) | set(state) if before.get(k) != state.get(k)]
    print('INPUT DRIFT', diff)
    assert not diff
    print('PASS inputs unchanged throughout replay')
