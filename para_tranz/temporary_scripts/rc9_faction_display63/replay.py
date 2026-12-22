"""Build and verify an isolated RC9 faction rank/post translation overlay."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import json_sites, splice
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.guards import (
    _walk_leaves,
    resolve_live_anchors,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.patcher import (
    parse_alexson_strict,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.replay import (
    _build_java_classpath,
    _files_in,
    _validate_output_dir,
)
from para_tranz.utils.mapping import PARA_TRANZ_MAP, JsonMapItem

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RECONCILIATION = ROOT / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
REFORMER = 'data/world/factions/diktat_achilles.faction'
DIKTAT = 'data/world/factions/sindrian_diktat.faction'
STAGE0 = HERE.parent / 'rc9_faction_new_fields/entries.json'
FLEET = HERE.parent / 'rc9_unmapped_fleet_names'
REFORMER_TITLES = (
    ('ranks.ranks.factionLeader.name', 'Supreme Executor', '最高元首'),
    ('ranks.posts.factionLeader.name', 'Supreme Executor', '最高元首'),
    ('ranks.posts.guardLeader.name', 'Leader of Executive Guard', '执行护卫队队长'),
    ('ranks.posts.militaryAdministrator.name', 'Controller-General', '总审计长'),
)
HELPER = (
    ROOT
    / 'para_tranz/temporary_scripts/rc9_unmapped_skill_skin19'
    / 'VerifySkillSkin19Native.java'
)


def sites(text: str, rel: str, paths: list[str]):
    return json_sites(text, rel, JsonMapItem('json', rel, paths))


def patch(
    base: str,
    source: str,
    old: str,
    stock: str,
    rel: str,
    rows: list[dict],
    *,
    source_rel: str | None = None,
):
    source_rel = source_rel or rel
    paths = ['$' + row['key'].split('$', 1)[1] for row in rows]
    base_sites, stock_sites = (sites(text, rel, paths) for text in (base, stock))
    source_sites, old_sites = (sites(text, source_rel, paths) for text in (source, old))
    edits = []
    for row in rows:
        key = row['key']
        old_key = source_rel + '$' + key.split('$', 1)[1]
        if old_key not in old_sites:
            raise ValueError(f'{key}: 旧译为空或发生变化')
        b, s, o, t = (
            base_sites[key],
            source_sites[old_key],
            old_sites[old_key],
            stock_sites[key],
        )
        if (b.value, s.value, t.value) != (row['source'],) * 3:
            raise ValueError(f'{key}: 原文或基线发生变化')
        if not row['rc8_translation'] or o.value != row['rc8_translation']:
            raise ValueError(f'{key}: 旧译为空或发生变化')
        edits.append((b, old[o.start : o.end]))
    result = splice(base, edits)
    before = _walk_leaves(parse_alexson_strict(base, rel))
    after = _walk_leaves(parse_alexson_strict(result, rel))
    changed = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
    expected = {tuple(r['key'].split('$.', 1)[1].split('.')) for r in rows}
    if changed != expected:
        raise ValueError(f'{rel}: 语义差异异常 {changed ^ expected}')
    reverse = sites(result, rel, paths)
    restored = splice(
        result,
        [
            (
                reverse[r['key']],
                base[base_sites[r['key']].start : base_sites[r['key']].end],
            )
            for r in rows
        ],
    )
    if restored != base:
        raise ValueError(f'{rel}: 逆向恢复失败')
    return result


def make_helper(path: Path) -> None:
    text = HELPER.read_text(encoding='utf-8')
    changes = {
        'public final class VerifySkillSkin19Native': (
            'public final class VerifyFactionResources'
        ),
        '"isDevMode".equals(name)': (
            '"isDevMode".equals(name) || "isInGame".equals(name)'
        ),
        'if (m.getName().equals("getPlayerFaction")) return faction;': (
            'if (m.getName().equals("getPlayerFaction")) return faction; '
            'if (m.getName().equals("isExtMode")) return false;'
        ),
        'if ("getCodeFor".equals(name)) {': (
            'if ("getCurrentState".equals(name)) return null;\n'
            '            if ("getVariant".equals(name)) '
            'return Class.forName("com.fs.starfarer.loading.new")'
            '.getMethod("o00000", String.class).invoke(null, a[0]);\n'
            '            if ("getCodeFor".equals(name)) {'
        ),
    }
    for old, new in changes.items():
        if text.count(old) != 1:
            raise ValueError(f'原生探针依赖已变化: {old}')
        text = text.replace(old, new)
    path.write_text(text, encoding='utf-8')


def verify_reconciliation(rows: list[dict], ledger: Path) -> None:
    def in_scope(key: str) -> bool:
        path, _, leaf = key.partition('$.')
        return (
            path.startswith('data/world/factions/')
            and path.endswith('.faction')
            and (
                leaf.startswith(('ranks.posts.', 'ranks.ranks.'))
                or leaf in {'entityNamePrefix', 'personNamePrefix'}
                or (
                    leaf.startswith('fleetCompositions.')
                    and leaf.endswith('.displayName')
                )
            )
        )

    with ledger.open(encoding='utf-8-sig', newline='') as stream:
        expected = [
            (row['stable_key_or_path'], row['rc8_original'], row['rc8_localization'])
            for row in csv.DictReader(stream, delimiter='\t')
            if row['cohort'] == 'scope_omission_mapped_file'
            and in_scope(row['stable_key_or_path'])
        ]
    actual = [(row['key'], row['source'], row['rc8_translation']) for row in rows]
    # The reconciliation ledger spells literal empty strings as two quotes.
    expected = [(k, s, '' if t == '""' else t) for k, s, t in expected]
    if sorted(actual) != sorted(expected):
        raise ValueError('盘点键集或 RC8 文本与映射外台账不一致')


def reformer_rows(base: Path, stock_core: Path) -> tuple[list[dict], list[dict]]:
    if any(
        (root / REFORMER).exists()
        for root in (base, ROOT / 'original', ROOT / 'localization')
    ):
        raise ValueError('改革派不再是仅 RC9 原版提供的文件，需重新核对')
    registry = stock_core / 'data/world/factions/factions.csv'
    with registry.open(encoding='utf-8-sig', newline='') as stream:
        if sum(row['faction'] == REFORMER for row in csv.DictReader(stream)) != 1:
            raise ValueError('改革派应在 RC9 势力清单注册一次')
    rows = [
        dict(key=f'{REFORMER}$.{leaf}', source=source, rc8_translation=translation)
        for leaf, source, translation in REFORMER_TITLES
    ]
    stock = (stock_core / REFORMER).read_text(encoding='utf-8')
    keys = {row['key'] for row in rows}
    for item in PARA_TRANZ_MAP:
        if isinstance(item, JsonMapItem) and item.path == REFORMER:
            if keys.intersection(json_sites(stock, REFORMER, item)):
                raise ValueError('称谓目标与既有翻译映射重叠')
    with RECONCILIATION.open(encoding='utf-8-sig', newline='') as stream:
        if keys.intersection(
            row['stable_key_or_path'] for row in csv.DictReader(stream, delimiter='\t')
        ):
            raise ValueError('称谓目标与 354 项映射外旧键台账重叠')
    controls = []
    for entry in json.loads(STAGE0.read_text(encoding='utf-8')):
        key = entry['key']
        rel, leaf = key.split('$.', 1)
        if (
            rel != REFORMER
            or key in keys
            or entry['stage'] != 0
            or entry['translation'] != ''
        ):
            raise ValueError('改革派待译词条边界变化')
        controls.append(
            dict(
                key=key,
                faction='diktat_achilles',
                group='display',
                id=leaf,
                baseline=entry['original'],
                candidate=entry['original'],
            )
        )
    if {r['id'] for r in controls} != {
        'entityNamePrefix',
        'personNamePrefix',
        'displayName',
        'displayNameWithArticle',
    } or len(controls) != 4:
        raise ValueError('改革派待译对照数量或键集变化')
    return rows, controls


def fleet_cohort() -> tuple[list[dict], list[dict]]:
    def read_table(path: Path) -> list[dict[str, str]]:
        with path.open(encoding='utf-8-sig', newline='') as stream:
            return list(csv.DictReader(stream, delimiter='\t'))

    decisions = read_table(FLEET / 'decisions.tsv')
    semantic = read_table(FLEET / 'semantic-dispositions.tsv')
    accepted = {row['key']: row for row in semantic if row['decision'] == 'retain'}
    ledger = {
        row['stable_key_or_path']: row
        for row in read_table(RECONCILIATION)
        if row['cohort'] == 'scope_omission_mapped_file'
        and '$.fleetTypeNames.' in row['stable_key_or_path']
    }
    if (
        len(decisions) != 87
        or len({row['key'] for row in decisions}) != 87
        or len(accepted) != 46
        or {row['key'] for row in decisions} != ledger.keys()
        or accepted.keys()
        != {
            key
            for key, row in ledger.items()
            if row['current_disposition'] == '隔离已验证'
        }
    ):
        raise ValueError('舰队名合载键集与已验证台账不一致')
    writes = []
    checks = []
    for row in decisions:
        key = row['key']
        original, old = row['rc8_source'], row['rc8_translation']
        entry = ledger[key]
        if (original, old) != (entry['rc8_original'], entry['rc8_localization']):
            raise ValueError(f'{key}: 舰队名台账漂移')
        verdict = accepted.get(key)
        if verdict and (original, old) != (verdict['source'], verdict['translation']):
            raise ValueError(f'{key}: 舰队名审校证据漂移')
        if verdict:
            writes.append(dict(key=key, source=original, rc8_translation=old))
        checks.append(
            dict(
                key=key,
                group='fleet',
                id=key.split('$.fleetTypeNames.', 1)[1],
                baseline=original,
                candidate=old if verdict else original,
                **({'candidate_display': verdict['displayed']} if verdict else {}),
            )
        )
    reusable = json.loads(
        (FLEET / 'reusable-evidence.json').read_text(encoding='utf-8')
    )
    if len(reusable) != 9 or len({row['key'] for row in reusable}) != 9:
        raise ValueError('改革派舰队名留审对照漂移')
    for row in reusable:
        key = row['key']
        if not key.startswith(REFORMER + '$.fleetTypeNames.') or key in ledger:
            raise ValueError(f'{key}: 非预期改革派舰队名对照')
        checks.append(
            dict(
                key=key,
                group='fleet',
                id=key.split('$.fleetTypeNames.', 1)[1],
                baseline=row['original'],
                candidate=row['original'],
            )
        )
    return writes, checks


def run(output: Path, pilot: bool, reformer: bool = False, combined: bool = False):
    out = _validate_output_dir(output)
    live = resolve_live_anchors()
    base = live.data_dir / 'overlay'
    all_rows = json.loads((HERE / 'cohort.json').read_text(encoding='utf-8-sig'))
    rows = [r for r in all_rows if '$.ranks.' in r['key']]
    if (
        len(all_rows) != 63
        or len(rows) != 51
        or len({r['key'] for r in all_rows}) != 63
    ):
        raise ValueError('盘点清单数量异常')
    verify_reconciliation(all_rows, RECONCILIATION)
    all_keys = {r['key'] for r in all_rows}
    display_controls = []
    fleet_checks = []
    if reformer or combined:
        new_ranks, display_controls = reformer_rows(base, live.stock_core)
        if reformer:
            rows = new_ranks
            all_keys = {r['key'] for r in rows}
        else:
            fleet_writes, fleet_checks = fleet_cohort()
            rows = [*rows, *new_ranks, *fleet_writes]
            all_keys |= {r['key'] for r in rows}
            if len(rows) != 101 or len({r['key'] for r in rows}) != 101:
                raise ValueError('势力合载目标数量或键集异常')
    elif pilot:
        rows = [r for r in rows if '/luddic_path.faction$' in r['key']]
        if len(rows) != 8:
            raise ValueError('先行组数量异常')
    keys = {r['key'] for r in rows}
    verified = json.loads(
        (live.data_dir / 'verified-mapped.json').read_text(encoding='utf-8')
    )
    audit = json.loads(
        (live.audit_dir / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    jar_file = live.formal_dir / 'jar-all-dispositions.tsv'
    with jar_file.open(encoding='utf-8-sig', newline='') as f:
        jar_keys = {r[0] for r in list(csv.reader(f, delimiter='\t'))[1:] if r}
    if len(audit) != 17847 or len(jar_keys) != 12518:
        raise ValueError('主台账数量异常')
    if all_keys & ({r[2] for r in verified} | {r['key'] for r in audit} | jar_keys):
        raise ValueError('目标键与主台账重叠')
    grouped = defaultdict(list)
    for row in rows:
        grouped[row['key'].split('$', 1)[0]].append(row)
    out.mkdir(parents=True)
    candidate = out / 'overlay'
    shutil.copytree(base, candidate)
    baseline_text = {}
    for rel, group in grouped.items():
        source_rel = DIKTAT if rel == REFORMER else rel
        stock = (live.stock_core / rel).read_bytes().decode('utf-8')
        baseline = (
            stock if rel == REFORMER else (base / rel).read_bytes().decode('utf-8')
        )
        baseline_text[rel] = baseline
        result = patch(
            baseline,
            (ROOT / 'original' / source_rel).read_bytes().decode('utf-8'),
            (ROOT / 'localization' / source_rel).read_bytes().decode('utf-8'),
            stock,
            rel,
            group,
            source_rel=source_rel,
        )
        (candidate / rel).write_bytes(result.encode('utf-8'))
    before, after = _files_in(base), _files_in(candidate)
    added = {REFORMER} if reformer or combined else set()
    if after.keys() != before.keys() | added:
        raise ValueError('覆盖层文件集合异常')
    altered = {p for p in before if before[p].read_bytes() != after[p].read_bytes()}
    if altered != set(grouped) - added:
        raise ValueError(f'非目标文件变化: {altered ^ (set(grouped) - added)}')
    manifest = list(display_controls)
    for row in fleet_checks:
        rel = row['key'].split('$', 1)[0]
        row['faction'] = parse_alexson_strict(
            (live.stock_core / rel).read_text(encoding='utf-8'), rel
        )['id']
        if row['key'] in keys:
            row['source_key'] = row['key']
        manifest.append(row)
    for row in rows:
        if '$.fleetTypeNames.' in row['key']:
            continue
        rel, jsonpath = row['key'].split('$.', 1)
        _, group, key, _ = jsonpath.split('.')
        faction_id = parse_alexson_strict(baseline_text[rel], rel)['id']
        manifest.append(
            dict(
                key=row['key'],
                source_key=(DIKTAT if rel == REFORMER else rel) + '$.' + jsonpath,
                faction=faction_id,
                group=group,
                id=key,
                baseline=row['source'],
                candidate=row['rc8_translation'],
            )
        )
    # Check every other explicit rank/post and one absent key per group as controls.
    default_rel = 'data/world/factions/default_ranks.json'
    default_path = base / default_rel
    if not default_path.exists():
        default_path = live.stock_core / default_rel
    defaults = parse_alexson_strict(
        default_path.read_text(encoding='utf-8'), default_rel
    )
    for rel in grouped:
        if not any('$.ranks.' in row['key'] for row in grouped[rel]):
            continue
        obj = parse_alexson_strict(baseline_text[rel], rel)
        for group in ('posts', 'ranks'):
            own = obj.get('ranks', {}).get(group, {})
            for ident, val in own.items():
                key = f'{rel}$.ranks.{group}.{ident}.name'
                if (
                    key not in keys
                    and isinstance(val, dict)
                    and isinstance(val.get('name'), str)
                ):
                    manifest.append(
                        dict(
                            key=key,
                            faction=obj['id'],
                            group=group,
                            id=ident,
                            baseline=val['name'],
                            candidate=val['name'],
                        )
                    )
            ident, val = next(
                (k, v['name'])
                for k, v in defaults[group].items()
                if k not in own
                and isinstance(v, dict)
                and isinstance(v.get('name'), str)
            )
            manifest.append(
                dict(
                    key=f'{rel} fallback {group}.{ident}',
                    faction=obj['id'],
                    group=group,
                    id=ident,
                    baseline=val,
                    candidate=val,
                )
            )
    manifest_file = out / 'manifest.json'
    manifest_file.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    helper = out / 'VerifyFactionResources.java'
    make_helper(helper)
    cp = _build_java_classpath(live.formal_reviewed, live.stock_core)
    classes = out / 'classes'
    classes.mkdir()
    paths = {name: out / name for name in ('mods', 'saves', 'screenshots', 'logs')}
    for path in paths.values():
        path.mkdir()
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            cp,
            '-d',
            str(classes),
            str(helper),
            str(HERE / 'VerifyFactionRanks.java'),
            str(FLEET / 'VerifyFleetTypeNamesRc9.java'),
        ],
        cwd=out,
        check=True,
    )
    for mode, overlay in [('baseline', base), ('candidate', candidate)]:
        proc = subprocess.run(
            [
                str(live.stock_java),
                '-Dfile.encoding=UTF-8',
                '-Dlog4j.defaultInitOverride=true',
                f'-Djava.library.path={live.stock_core / "native/windows"}',
                *(
                    f'-Dcom.fs.starfarer.settings.paths.{name}={path}'
                    for name, path in paths.items()
                ),
                '--enable-preview',
                '-noverify',
                '-cp',
                f'{classes};{cp}',
                'VerifyFactionRanks',
                str(live.stock_core),
                str(overlay),
                str(manifest_file),
                mode,
            ],
            cwd=out,
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        (out / f'native-{mode}.log').write_text(
            proc.stdout + proc.stderr, encoding='utf-8'
        )
        if proc.returncode:
            raise RuntimeError(f'{mode} 原生验证失败，见 {out / f"native-{mode}.log"}')
    if resolve_live_anchors() != live:
        raise ValueError('验证期间 live 指针发生变化，结果未确认')
    (out / 'VERIFIED.txt').write_text('原生回读及差异检查通过\n', encoding='utf-8')
    print(
        f'通过: {len(rows)} 键, {len(grouped)} 势力, '
        f'{len(manifest) - len(rows)} 对照; {out}'
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--pilot', action='store_true')
    mode.add_argument('--reformer', action='store_true')
    mode.add_argument('--combined', action='store_true')
    args = parser.parse_args()
    run(args.output, args.pilot, args.reformer, args.combined)
