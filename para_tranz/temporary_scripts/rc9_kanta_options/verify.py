import json
import os
import re
from pathlib import Path

T = Path(os.environ['TEMP'])
d = Path(__file__).resolve().parent
out = {}
for mode in ('stock', 'physical', 'candidate'):
    lines = (d / f'{mode}.log').read_text(encoding='utf-8-sig').splitlines()
    idx = next(i for i, x in enumerate(lines) if x.startswith('BUCKET '))
    load = lines[:idx]
    run = lines[idx:]
    assert not any(re.search(r'(?i)\bWARN\b|exception|\bERROR\b', x) for x in load), (
        mode + ' load'
    )
    assert not any(re.search(r'(?i)\bWARN\b|exception|\bERROR\b', x) for x in run), (
        mode + ' runtime'
    )
    assert run[-1] == 'PASS 26 first/return traces with full native buckets'
    trace = [x for x in run if x.startswith(('BUCKET ', 'TRACE ', 'PASS '))]
    assert sum(x.startswith('TRACE ') for x in trace) == 26
    (d / f'trace-{mode}.log').write_text('\n'.join(trace) + '\n', encoding='utf-8')
    out[mode] = trace
print(
    'PASS stock, physical, candidate: load WARN/errors 0; '
    'execution WARN/errors 0; JVM deprecation warning is pre-load'
)
assert out['stock'] == out['physical'], 'stock/physical control mismatch'
expect = {'gaATG_kantaMeeting2': 0, 'kp_audienceBluffs2': 0}
norm = []
for line in out['candidate']:
    for key in expect:
        token = 'label:' + key + '=继续'
        expect[key] += line.count(token)
        line = line.replace(token, 'label:' + key + '=Continue')
    norm.append(line)
assert expect == {'gaATG_kantaMeeting2': 4, 'kp_audienceBluffs2': 2}, expect
assert norm == out['physical'], 'candidate unexpected control difference'
print(
    'PASS full native traces equal after 4 token and 2 bluff target labels normalized'
)
refs = json.loads((d / 'anchors-start.json').read_text(encoding='utf-8'))
ptr = T / 'starsector-rc9-remaining-data-f531f795'
end = {
    'layer': (ptr / 'checked-data-layer-pointer.txt')
    .read_text(encoding='utf-8-sig')
    .strip(),
    'audit': (ptr / 'checked-data-audit-pointer.txt')
    .read_text(encoding='utf-8-sig')
    .strip(),
}
(d / 'anchors-end.json').write_text(
    json.dumps(end, ensure_ascii=False, indent=2), encoding='utf-8'
)
assert all(Path(end[k]).resolve() == Path(refs[k]).resolve() for k in end), (
    f'pointer drift: {end}'
)
base = Path(refs['layer']) / 'overlay'
candidate = d / 'candidate/overlay'
x = {p.relative_to(base).as_posix(): p for p in base.rglob('*') if p.is_file()}
y = {
    p.relative_to(candidate).as_posix(): p for p in candidate.rglob('*') if p.is_file()
}
assert x.keys() == y.keys() and len(x) == 674
assert [k for k in x if x[k].read_bytes() != y[k].read_bytes()] == [
    'data/campaign/rules.csv'
]
print('PASS end pointers and 674 file inventory; non-rules bytes unchanged')
