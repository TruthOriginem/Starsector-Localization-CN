"""在全新 TEMP 子目录复跑 fleetTypeNames 独立候选。"""

import argparse
import csv
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import gettempdir
from typing import TypedDict

from para_tranz.temporary_scripts.migrate_data_batch import json_sites, splice
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.replay import (
    _build_java_classpath,
)
from para_tranz.temporary_scripts.rule_firstpass_rc9 import anchors
from para_tranz.utils.mapping import PARA_TRANZ_MAP, JsonMapItem


class NewRow(TypedDict):
    key: str
    original: str
    translation: str
    stage: int


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t', strict=True))


def sites(root, rel):
    path = root / rel
    if not path.is_file():
        return {}
    return json_sites(
        path.read_bytes().decode('utf-8'),
        rel,
        JsonMapItem('json', rel, ['$.fleetTypeNames.*']),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--core', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument(
        '--static-only', action='store_true', help='只运行静态检查，跳过原生探针'
    )
    p.add_argument('--java')
    p.add_argument('--javac', default='javac')
    p.add_argument(
        '--pointers',
        type=Path,
        default=Path(gettempdir()) / 'starsector-rc9-remaining-data-f531f795',
    )
    p.add_argument(
        '--use-pointer',
        type=Path,
        default=Path(gettempdir()) / 'starsector-rc9-current-use-audit.txt',
    )
    a = p.parse_args()
    a.core = a.core.resolve(strict=True)
    out = a.output.resolve()
    require(
        out.is_relative_to(Path(gettempdir()).resolve())
        and out != Path(gettempdir()).resolve()
        and not out.exists(),
        '输出必须是尚不存在的 TEMP 子目录',
    )
    data, audit, use, reviewed = anchors(a.pointers, a.use_pointer)
    formal = reviewed.parent
    for forbidden in (ROOT, a.core, data, audit, use, formal, a.pointers):
        f = forbidden.resolve()
        require(
            not out.is_relative_to(f) and not f.is_relative_to(out),
            f'输出与输入重叠: {f}',
        )
    pointers = [
        a.pointers / 'checked-data-layer-pointer.txt',
        a.pointers / 'checked-data-audit-pointer.txt',
        a.use_pointer,
        use / 'latest-formal-v3-replay.txt',
    ]
    before = {str(x): x.read_bytes() for x in pointers}
    decisions = table(HERE / 'decisions.tsv')
    rows = table(LEDGER)
    ledger = {
        r['stable_key_or_path']: r
        for r in rows
        if r['cohort'] == 'scope_omission_mapped_file'
        and '$.fleetTypeNames.' in r['stable_key_or_path']
    }
    require(
        len(rows) == 354
        and len(ledger) == 87
        and len(decisions) == 87
        and {r['key'] for r in decisions} == set(ledger),
        '354 行台账或 87 项决策不符',
    )
    audit_rows = json.loads(
        (audit / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    summary = json.loads((audit / 'summary.json').read_text(encoding='utf-8'))
    receipts = json.loads((data / 'verified-mapped.json').read_text(encoding='utf-8'))
    formal_rows = table(formal / 'jar-all-dispositions.tsv')
    require(
        len(audit_rows) == summary['total'] == 17847
        and len(receipts) == summary['write_receipts']
        and len(formal_rows) == 12518,
        '主台账计数不符',
    )
    allkeys = set(ledger)
    require(
        not allkeys.intersection(r.get('key', '') for r in audit_rows), 'AUDIT 重叠'
    )
    require(
        not allkeys.intersection(r[2] for r in receipts if len(r) > 2), 'DATA 回执重叠'
    )
    require(not allkeys.intersection(r['old_key'] for r in formal_rows), 'FORMAL 重叠')
    for item in PARA_TRANZ_MAP:
        if isinstance(item, JsonMapItem) and item.path in {
            k.split('$')[0] for k in allkeys
        }:
            text = (ROOT / 'original' / item.path).read_bytes().decode('utf-8')
            require(
                not allkeys.intersection(json_sites(text, item.path, item)),
                '现行映射与候选重叠',
            )
    byfile = {}
    for row in decisions:
        key = row['key']
        rel, leaf = key.split('$.fleetTypeNames.')
        original = sites(ROOT / 'original', rel)
        local = sites(ROOT / 'localization', rel)
        stock = sites(a.core, rel)
        baseline = sites(data / 'overlay', rel)
        require(
            key in original and key in local and key in stock and key in baseline,
            f'缺失叶项: {key}',
        )
        source = original[key].value
        translation = local[key].value
        require(
            source
            == row['rc8_source']
            == ledger[key]['rc8_original']
            == stock[key].value
            == baseline[key].value,
            f'原文漂移: {key}',
        )
        require(
            translation == row['rc8_translation'] == ledger[key]['rc8_localization']
            and any('\u4e00' <= c <= '\u9fff' for c in translation),
            f'旧译漂移: {key}',
        )
        require(
            row['decision'] in ('candidate', 'hold') and row['reason'],
            f'决策无效: {key}',
        )
        byfile.setdefault(rel, []).append((row, baseline[key]))
    # Materialize one resource root per process; no repeated faction registration.
    out.mkdir(parents=True)
    base = out / 'base'
    candidate = out / 'candidate'
    overlay = out / 'static-probe-overlay'
    shutil.copytree(a.core / 'data', base / 'data')
    shutil.copytree(data / 'overlay' / 'data', base / 'data', dirs_exist_ok=True)
    shutil.copytree(base / 'data', candidate / 'data')
    if not a.static_only:
        shutil.copytree(a.core / 'graphics', base / 'graphics')
        shutil.copytree(a.core / 'graphics', candidate / 'graphics')
    written = 0
    for rel, group in byfile.items():
        target = base / rel
        text = target.read_bytes().decode('utf-8')
        edits = [
            (s, json.dumps(r['rc8_translation'], ensure_ascii=False))
            for r, s in group
            if r['decision'] == 'candidate'
        ]
        patched = splice(text, edits)
        # Reverse the exact string tokens, proving all non-target bytes remain intact.
        updated = json_sites(
            patched, rel, JsonMapItem('json', rel, ['$.fleetTypeNames.*'])
        )
        reverse = [
            (updated[r['key']], text[s.start : s.end])
            for r, s in group
            if r['decision'] == 'candidate'
        ]
        require(splice(patched, reverse) == text, f'非目标字段变化: {rel}')
        if edits:
            for dest in (candidate / rel, overlay / rel):
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(patched.encode('utf-8'))
        written += len(edits)
    # Check registration and missing old translations for new leaves.
    faction_dir = a.core / 'data/world/factions'
    with (faction_dir / 'factions.csv').open(encoding='utf-8-sig', newline='') as f:
        registered = [r['faction'] for r in csv.DictReader(f) if r.get('faction')]
    require(len(registered) == len(set(registered)), '势力登记重复')
    new: list[NewRow] = []
    reusable = []
    for file in sorted(faction_dir.glob('*.faction')):
        rel = 'data/world/factions/' + file.name
        for key, site in sorted(sites(a.core, rel).items()):
            if key not in sites(ROOT / 'original', rel) and key not in sites(
                ROOT / 'localization', rel
            ):
                require(rel in registered, f'新增势力未注册: {rel}')
                if rel.endswith('/diktat_achilles.faction'):
                    old_rel = 'data/world/factions/sindrian_diktat.faction'
                    old_key = old_rel + '$.fleetTypeNames.' + key.rsplit('.', 1)[1]
                    old_source = sites(ROOT / 'original', old_rel).get(old_key)
                    old_local = sites(ROOT / 'localization', old_rel).get(old_key)
                    require(
                        old_source
                        and old_local
                        and old_source.value == site.value
                        and old_local.value,
                        f'跨势力旧译证据不符: {key}',
                    )
                    reusable.append(
                        {
                            'key': key,
                            'source_key': old_key,
                            'original': site.value,
                            'translation': old_local.value,
                        }
                    )
                else:
                    new.append(
                        {
                            'key': key,
                            'original': site.value,
                            'translation': '',
                            'stage': 0,
                        }
                    )
    require(
        len(reusable) == 9 and not new, '新增舰队叶项或跨势力证据数量变化，须重新审校'
    )
    (out / 'reusable-evidence.json').write_text(
        json.dumps(reusable, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    probe_rows = [
        (r['key'], r['key'].split('/')[-1].split('.')[0], r['key'].rsplit('.', 1)[1])
        for r in decisions
    ]
    probe_rows += [
        (r['key'], r['key'].split('/')[-1].split('.')[0], r['key'].rsplit('.', 1)[1])
        for r in new + reusable
    ]
    with (out / 'keys.tsv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['stable_key', 'faction_id', 'fleet_type_key'])
        w.writerows(probe_rows)
    if a.static_only:
        require(
            all(p.read_bytes() == before[str(p)] for p in pointers), '重放期间指针变化'
        )
        report = {
            'total': len(decisions),
            'decisions': dict(Counter(r['decision'] for r in decisions)),
            'written': written,
            'new_stage0': len(new),
            'audit': len(audit_rows),
            'receipts': len(receipts),
            'formal': len(formal_rows),
            'overlap': 0,
            'native': 'not run',
        }
        (out / 'report.json').write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
        print(json.dumps(report, ensure_ascii=False))
        return
    jars = sorted(a.core.glob('*.jar'))
    require(jars, '缺少 RC9 Jar')
    stock_cp = os.pathsep.join(str(j) for j in jars)
    cp = _build_java_classpath(reviewed, a.core)
    java = a.java or str((a.core.parent / 'jre/bin/java.exe').resolve(strict=True))
    classes = out / 'classes'
    classes.mkdir()
    java_flags = [
        '-noverify',
        '-Dfile.encoding=UTF-8',
        '-Dlog4j.defaultInitOverride=true',
        f'-Djava.library.path={a.core / "native/windows"}',
    ]
    for name in ('mods', 'saves', 'screenshots', 'logs'):
        path = out / name
        path.mkdir()
        java_flags.append(f'-Dcom.fs.starfarer.settings.paths.{name}={path}')

    def run(cmd, log):
        result = subprocess.run(
            cmd,
            cwd=out,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace',
        )
        (out / log).write_text(result.stdout, encoding='utf-8')
        require(result.returncode == 0, f'{log} 失败: {result.stdout[-1500:]}')

    run(
        [
            a.javac,
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            cp,
            '-d',
            str(classes),
            str(HERE / 'VerifyFleetTypeNamesRc9.java'),
        ],
        'javac.log',
    )
    for label, root in [('stock', a.core), ('base', base), ('candidate', candidate)]:
        run(
            [
                java,
                *java_flags,
                '-cp',
                str(classes) + os.pathsep + (stock_cp if label == 'stock' else cp),
                'VerifyFleetTypeNamesRc9',
                str(root),
                str(out / 'keys.tsv'),
                str(out / (label + '.tsv')),
            ],
            label + '.log',
        )
    native = {}
    for label in ('stock', 'base', 'candidate'):
        rows_native = table(out / (label + '.tsv'))
        native[label] = {r['stable_key']: r for r in rows_native}
        require(
            len(rows_native) == len(native[label]) == len(probe_rows),
            f'{label} 原生回读重复',
        )
    require(len(probe_rows) == len({x[0] for x in probe_rows}), '探针键重复')
    before_native = native['base']
    after_native = native['candidate']
    require(set(native['stock']) == set(before_native), '原版键集合不符')
    require(
        set(before_native) == set(after_native) == {x[0] for x in probe_rows},
        '原生回读键集合不符',
    )
    for r in decisions:
        key = r['key']
        b = before_native[key]
        c = after_native[key]
        stock_row = native['stock'][key]
        require(
            stock_row['spec_fleet_name_raw']
            == stock_row['faction_get_fleet_type_name']
            == r['rc8_source'],
            f'原版原生回读失败: {key}',
        )
        expected = (
            r['rc8_translation'] if r['decision'] == 'candidate' else r['rc8_source']
        )
        require(
            b['spec_fleet_name_raw'] == r['rc8_source']
            and b['faction_get_fleet_type_name'] == r['rc8_source'],
            f'基底原生回读失败: {key}',
        )
        require(
            c['spec_fleet_name_raw'] == c['faction_get_fleet_type_name'] == expected,
            f'候选原生回读失败: {key}',
        )
        for col in (
            'default_fleet_name_raw',
            'faction_display_name',
            'entity_name_prefix',
            'person_name_prefix',
            'person_name_prefix_a_or_an',
        ):
            require(b[col] == c[col], f'非目标原生字段变更: {key} {col}')
    for key in before_native:
        for col in (
            'faction_id',
            'fleet_type_key',
            'default_fleet_name_raw',
            'faction_display_name',
            'entity_name_prefix',
            'person_name_prefix',
            'person_name_prefix_a_or_an',
            'unknown_key_fallback',
        ):
            require(
                before_native[key][col] == after_native[key][col],
                f'非目标原生字段变更: {key} {col}',
            )
    for r in new + reusable:
        require(
            native['stock'][r['key']]['faction_get_fleet_type_name']
            == before_native[r['key']]['faction_get_fleet_type_name']
            == r['original']
            == after_native[r['key']]['faction_get_fleet_type_name'],
            f'新增原生回读失败: {r["key"]}',
        )
    # Mixed Latin output remains under review.
    import re

    review = []
    for r in decisions:
        if r['decision'] != 'candidate':
            continue
        row = after_native[r['key']]
        displayed = row['campaign_fleet_with_faction']
        approved = not re.search(r'[A-Za-z]', displayed)
        review.append(
            {
                'key': r['key'],
                'translation': r['rc8_translation'],
                'displayed': displayed,
                'native_disposition': 'candidate' if approved else 'hold',
                'reason': '原生拼接结果含拉丁字母，需人工审校'
                if not approved
                else '原生回读及名称拼接通过，仍需实机审校',
            }
        )
    semantic = table(HERE / 'semantic-dispositions.tsv')
    candidates = {r['key']: r for r in review if r['native_disposition'] == 'candidate'}
    require(
        len(semantic) == len(candidates) == 49
        and {r['key'] for r in semantic} == set(candidates),
        '语义审校集合变化',
    )
    for r in semantic:
        d = next(x for x in decisions if x['key'] == r['key'])
        require(
            r['source'] == d['rc8_source']
            and r['translation'] == d['rc8_translation']
            and r['displayed'] == candidates[r['key']]['displayed']
            and r['decision'] in ('retain', 'hold')
            and r['reason'],
            f'语义审校漂移: {r["key"]}',
        )
    accepted = {r['key'] for r in semantic if r['decision'] == 'retain'}
    selected_overlay = out / 'native-candidate-overlay'
    for rel, group in byfile.items():
        text = (base / rel).read_bytes().decode('utf-8')
        edits = [
            (site, json.dumps(row['rc8_translation'], ensure_ascii=False))
            for row, site in group
            if row['key'] in accepted
        ]
        if edits:
            patched = splice(text, edits)
            updated = json_sites(
                patched, rel, JsonMapItem('json', rel, ['$.fleetTypeNames.*'])
            )
            reverse = [
                (updated[row['key']], text[site.start : site.end])
                for row, site in group
                if row['key'] in accepted
            ]
            require(
                splice(patched, reverse) == text, f'筛选覆盖层非目标字段变化: {rel}'
            )
            # Compare all leaf values against the intended keys.
            before_sites = sites(base, rel)
            after_sites = json_sites(
                patched, rel, JsonMapItem('json', rel, ['$.fleetTypeNames.*'])
            )
            require(set(before_sites) == set(after_sites), f'叶键集合变化: {rel}')
            changed = {
                k for k in before_sites if before_sites[k].value != after_sites[k].value
            }
            expected_changed = {
                row['key'] for row, _ in group if row['key'] in accepted
            }
            require(changed == expected_changed, f'独立叶值差分不符: {rel}')
            target = selected_overlay / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(patched.encode('utf-8'))
    selected_root = out / 'selected'
    shutil.copytree(base, selected_root)
    if selected_overlay.exists():
        shutil.copytree(selected_overlay, selected_root, dirs_exist_ok=True)
    run(
        [
            java,
            *java_flags,
            '-cp',
            str(classes) + os.pathsep + cp,
            'VerifyFleetTypeNamesRc9',
            str(selected_root),
            str(out / 'keys.tsv'),
            str(out / 'selected.tsv'),
        ],
        'selected.log',
    )
    selected_rows = table(out / 'selected.tsv')
    selected = {r['stable_key']: r for r in selected_rows}
    require(len(selected_rows) == len(selected) == len(probe_rows), '筛选回读重复')
    require(set(selected) == set(before_native), '筛选回读键集合不符')
    for key, row in selected.items():
        expected = after_native[key] if key in accepted else before_native[key]
        require(row == expected, f'筛选回读差异: {key}')
    # Probe the nine cross-faction translations only in a separate disposable root.
    cross_root = out / 'cross-probe'
    shutil.copytree(base, cross_root)
    rel = 'data/world/factions/diktat_achilles.faction'
    text = (base / rel).read_bytes().decode('utf-8')
    before_cross = sites(base, rel)
    patched = splice(
        text,
        [
            (before_cross[r['key']], json.dumps(r['translation'], ensure_ascii=False))
            for r in reusable
        ],
    )
    after_cross = json_sites(
        patched, rel, JsonMapItem('json', rel, ['$.fleetTypeNames.*'])
    )
    require(set(before_cross) == set(after_cross), '跨势力探针叶键变化')
    require(
        {k for k in before_cross if before_cross[k].value != after_cross[k].value}
        == {r['key'] for r in reusable},
        '跨势力探针差分不符',
    )
    require(
        splice(
            patched,
            [
                (
                    after_cross[r['key']],
                    text[before_cross[r['key']].start : before_cross[r['key']].end],
                )
                for r in reusable
            ],
        )
        == text,
        '跨势力探针反向还原失败',
    )
    (cross_root / rel).write_bytes(patched.encode('utf-8'))
    run(
        [
            java,
            *java_flags,
            '-cp',
            str(classes) + os.pathsep + cp,
            'VerifyFleetTypeNamesRc9',
            str(cross_root),
            str(out / 'keys.tsv'),
            str(out / 'cross.tsv'),
        ],
        'cross.log',
    )
    cross_rows = table(out / 'cross.tsv')
    cross = {r['stable_key']: r for r in cross_rows}
    require(
        len(cross_rows) == len(cross) == len(before_native)
        and set(cross) == set(before_native),
        '跨势力原生键集合不符',
    )
    cross_keys = {r['key'] for r in reusable}
    for key in set(cross) - cross_keys:
        require(cross[key] == before_native[key], f'跨势力探针影响其他项: {key}')
    for r in reusable:
        row = cross[r['key']]
        require(
            row['spec_fleet_name_raw']
            == row['faction_get_fleet_type_name']
            == r['translation'],
            f'跨势力原生回读失败: {r["key"]}',
        )
        require(
            re.search(r'[A-Za-z]', row['campaign_fleet_with_faction']),
            f'跨势力混语判断变化，需复审: {r["key"]}',
        )
        r['displayed'] = row['campaign_fleet_with_faction']
        r['decision'] = 'hold: 新前缀导致混语，仅留旧译证据'
    (out / 'reusable-evidence.json').write_text(
        json.dumps(reusable, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    with (out / 'native-dispositions.tsv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(
            f, fieldnames=list(review[0]), delimiter='\t', lineterminator='\n'
        )
        w.writeheader()
        w.writerows(review)
    require(all(p.read_bytes() == before[str(p)] for p in pointers), '重放期间指针变化')
    report = {
        'native_display_candidates': sum(
            r['native_disposition'] == 'candidate' for r in review
        ),
        'native_display_hold': sum(r['native_disposition'] == 'hold' for r in review),
        'total': len(decisions),
        'decisions': dict(Counter(r['decision'] for r in decisions)),
        'semantic_retain': len(accepted),
        'semantic_hold': len(semantic) - len(accepted),
        'cross_faction_reusable_hold': len(reusable),
        'written': written,
        'new_stage0': len(new),
        'audit': len(audit_rows),
        'receipts': len(receipts),
        'formal': len(formal_rows),
        'overlap': 0,
        'native_rows': len(probe_rows),
    }
    (out / 'report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
