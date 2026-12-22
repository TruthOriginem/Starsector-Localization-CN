import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

T = Path(os.environ['TEMP'])
repo = Path.cwd()
d = Path(__file__).resolve().parent
sys.path[:0] = [str(repo), str(repo / 'para_tranz')]
from para_tranz.temporary_scripts.rule_body_kanta_audience_rc9 import read_table  # noqa: E402
from para_tranz.temporary_scripts.rule_options_first_batch import (  # noqa: E402
    Approval,
    apply_batch,
    read_rules_file,
)

p = T / 'starsector-rc9-remaining-data-f531f795'
layer = Path(
    (p / 'checked-data-layer-pointer.txt').read_text(encoding='utf-8-sig').strip()
)
audit = Path(
    (p / 'checked-data-audit-pointer.txt').read_text(encoding='utf-8-sig').strip()
)
stock = T / 'rc9-cargo-weapon18-a31f1302/stock-rc9/starsector-core'
canonical = (
    Path(
        (T / 'starsector-rc9-current-use-audit.txt')
        .read_text(encoding='utf-8-sig')
        .strip()
    )
    / 'data-inventory-checked/data-audit.json'
)
refs = {
    'layer': str(layer),
    'audit': str(audit),
    'stock': str(stock),
    'canonical': str(canonical),
    'reviewed': str(
        Path(
            (
                Path(
                    (T / 'starsector-rc9-current-use-audit.txt')
                    .read_text(encoding='utf-8-sig')
                    .strip()
                )
                / 'latest-formal-v3-replay.txt'
            )
            .read_text(encoding='utf-8-sig')
            .strip()
        )
        / 'reviewed'
    ),
}
(d / 'anchors-start.json').write_text(
    json.dumps(refs, ensure_ascii=False, indent=2), encoding='utf-8'
)
subprocess.run(
    [sys.executable, '-X', 'utf8', str(d / 'anchors.py'), 'start'], check=True
)
rows = json.loads((audit / 'mapped-dispositions.json').read_text(encoding='utf-8-sig'))
original = json.loads(canonical.read_text(encoding='utf-8-sig'))
fields = ('kind', 'path', 'key', 'status', 'source', 'translation', 'target')
assert len(rows) == len(original) == 17847
for a, b in zip(rows, original, strict=True):
    assert [a[k] for k in fields] == b
pairs = [
    (
        9794,
        'kdKantaFirstIntroRouteToGAATG',
        'kdKantaAudienceInGAATG',
        'gaATG_kantaMeeting2',
    ),
    (11380, 'kpAudience1Bluffs', 'kdKantaAudience1Bluffs', 'kp_audienceBluffs2'),
]
old = read_table(repo / 'game data/data/campaign/rules.csv')
donor = read_table(repo / 'localization/data/campaign/rules.csv')
base = read_table(layer / 'overlay/data/campaign/rules.csv')
new = read_table(stock / 'data/campaign/rules.csv')
a = []
report = []
for i, src, dst, opt in pairs:
    r = rows[i]
    en = opt + ':Continue'
    zh = opt + ':继续'
    assert (
        r['key'] == f'rules.csv#{src}$options'
        and r['source'] == en
        and r['translation'] == zh
        and r['resolution']['status'] == 'pending'
    )
    assert (
        old[src]['options'] == en
        and donor[src]['options'] == zh
        and new[dst]['options'] == base[dst]['options'] == en
    )
    a.append(Approval(f'rules.csv#{dst}$options', dst, en, zh))
    report.append(
        [
            i,
            r['key'],
            f'rules.csv#{dst}$options',
            en,
            zh,
            new[dst]['conditions'],
            r['resolution']['status'],
        ]
    )
with (d / 'audit.tsv').open('w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, delimiter='\t', lineterminator='\n')
    w.writerow(
        [
            'canonical_row',
            'old_key',
            'target_key',
            'source',
            'translation',
            'rc9_conditions',
            'current_resolution',
        ]
    )
    w.writerows(report)
raw = read_rules_file(layer / 'overlay/data/campaign/rules.csv')
result, changes, already = apply_batch(
    raw, read_rules_file(stock / 'data/campaign/rules.csv'), a
)
assert len(changes) == 2 and not already
shutil.copytree(layer / 'overlay', d / 'candidate/overlay')
(d / 'candidate/overlay/data/campaign/rules.csv').write_bytes(
    result.encode('utf-8', errors='surrogateescape')
)


def files(p):
    return {x.relative_to(p).as_posix(): x for x in p.rglob('*') if x.is_file()}


x = files(layer / 'overlay')
y = files(d / 'candidate/overlay')
assert len(x) == len(y) == 674 and x.keys() == y.keys()
delta = [k for k in x if x[k].read_bytes() != y[k].read_bytes()]
assert delta == ['data/campaign/rules.csv'], delta
print(
    'PASS canonical 17847 all seven original fields; 674 files; '
    'precisely two options in rules.csv'
)
