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
from para_tranz.utils.mapping import JsonMapItem

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RECONCILIATION = ROOT / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
HELPER = (
    ROOT
    / 'para_tranz/temporary_scripts/rc9_unmapped_skill_skin19'
    / 'VerifySkillSkin19Native.java'
)


def sites(text: str, rel: str, paths: list[str]):
    return json_sites(text, rel, JsonMapItem('json', rel, paths))


def patch(base: str, source: str, old: str, stock: str, rel: str, rows: list[dict]):
    paths = [r['key'].split('$', 1)[1] for r in rows]
    paths = ['$' + p for p in paths]
    maps = [sites(text, rel, paths) for text in (base, source, old, stock)]
    edits = []
    for row in rows:
        key = row['key']
        b, s, o, t = (m[key] for m in maps)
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
            (reverse[r['key']], base[maps[0][r['key']].start : maps[0][r['key']].end])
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


def run(output: Path, pilot: bool):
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
    if pilot:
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
    for rel, group in grouped.items():
        texts = [
            (root / rel).read_bytes().decode('utf-8')
            for root in (
                base,
                ROOT / 'original',
                ROOT / 'localization',
                live.stock_core,
            )
        ]
        result = patch(texts[0], texts[1], texts[2], texts[3], rel, group)
        (candidate / rel).write_bytes(result.encode('utf-8'))
    before, after = _files_in(base), _files_in(candidate)
    if before.keys() != after.keys():
        raise ValueError('覆盖层文件集合变化')
    altered = {p for p in before if before[p].read_bytes() != after[p].read_bytes()}
    if altered != set(grouped):
        raise ValueError(f'非目标文件变化: {altered ^ set(grouped)}')
    manifest = []
    for row in rows:
        rel, jsonpath = row['key'].split('$.', 1)
        _, group, key, _ = jsonpath.split('.')
        faction_id = parse_alexson_strict(
            (base / rel).read_text(encoding='utf-8'), rel
        )['id']
        manifest.append(
            dict(
                key=row['key'],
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
        obj = parse_alexson_strict((base / rel).read_text(encoding='utf-8'), rel)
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
    parser.add_argument('--pilot', action='store_true')
    args = parser.parse_args()
    run(args.output, args.pilot)
