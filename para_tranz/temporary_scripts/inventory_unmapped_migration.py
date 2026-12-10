"""Inventory RC8 file deltas and actual empty fields outside the RC9 data ledger."""

import argparse
import csv
import difflib
import io
import json
import logging
import re
import warnings
from collections import Counter, defaultdict
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.java_loader.java_file import JavaSourceFile
from para_tranz.json_loader.alexson.lexer import AlexsonLexicalError
from para_tranz.json_loader.alexson.parser import AlexsonParser, AlexsonParserException
from para_tranz.json_loader.alexson.syntax_tree import Boolean, Object
from para_tranz.json_loader.alexson.syntax_tree import String as AlexsonString
from para_tranz.json_loader.json_file import (
    _ALEXSON_CONFIG,
    JsonFile,
    _navigate_exact,
    _parse_exact_path,
)
from para_tranz.temporary_scripts.design_type_aliases import (
    PALETTE,
    SETTINGS,
    read_palette,
)
from para_tranz.temporary_scripts.inventory_data_migration import read_tables
from para_tranz.temporary_scripts.migrate_data_batch import (
    MANTICORE,
    Candidate,
    DataMap,
    ReviewRequired,
    Site,
    check_manticore_history,
    index,
    java_layout_equivalent,
    normalize,
    splice,
)
from para_tranz.txt_loader.txt_file import TxtFile
from para_tranz.utils.mapping import (
    PARA_TRANZ_MAP,
    CsvMapItem,
    JavaMapItem,
    JsonMapItem,
    TxtMapItem,
)
from para_tranz.utils.util import DataFile

NAMES = 'data/campaign/procgen/name_gen_data.csv'
SWITCHES = ('cjkMode', 'showCNTranslationCredits')
KINDS: dict[type[DataFile], str] = {
    CsvFile: 'csv',
    JsonFile: 'json',
    JavaSourceFile: 'java',
    TxtFile: 'txt',
}
PARSE_ERRORS = (AlexsonLexicalError, AlexsonParserException, Warning, ValueError)
FONT_PAGE = re.compile(r'^page\s+[^\r\n]*?\bfile="([^"\r\n]+)"', re.MULTILINE)


def tree(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file()}


def file_group(old: bytes | None, local: bytes | None) -> str:
    if old is None:
        return 'localized_only'
    if local is None:
        return 'original_only'
    return 'byte_identical' if old == local else 'changed'


def target_relation(old: bytes | None, new: bytes | None) -> str:
    if new is None:
        return 'missing_at_path'
    if old is None:
        return 'present_without_old_original'
    return 'same_as_old_original' if old == new else 'changed_from_old_original'


def family(path: str) -> str:
    if path.startswith('graphics/fonts/'):
        return 'font'
    if path.startswith('graphics/ui/'):
        return 'ui_graphic'
    if path in ('localization_license.txt', 'localization_version.json'):
        return 'packaging_metadata'
    return 'other'


def map_items(root: Path) -> dict[str, DataMap]:
    items: dict[str, DataMap] = {}
    for item in PARA_TRANZ_MAP:
        if not isinstance(item, (CsvMapItem, JavaMapItem, JsonMapItem, TxtMapItem)):
            continue
        paths = (
            root.glob(item.path)
            if isinstance(item, (JsonMapItem, TxtMapItem))
            else [root / item.path]
        )
        for path in paths:
            if path.is_file():
                name = path.relative_to(root).as_posix()
                if name in items:
                    raise ValueError(f'重复映射：{name}')
                items[name] = item
    return items


def check_baseline(baseline: Path, mapped: dict[str, DataFile]) -> dict[str, int]:
    """Match actual old loader values, ignoring baseline order and RC9 decisions."""
    rows = json.loads(baseline.read_text(encoding='utf-8'))
    recorded = {}
    for kind, path, key, _status, old, local, _target in rows:
        if (path, key) in recorded:
            raise ValueError(f'基准词条重复：{path} {key}')
        recorded[path, key] = (kind, old, local)
    actual = {
        (path, row.key): (KINDS[type(file)], row.original, row.translation)
        for path, file in mapped.items()
        for row in file.get_strings()
        if row.translation and row.translation != row.original
    }
    if recorded != actual:
        sample = sorted(
            k
            for k in recorded.keys() | actual.keys()
            if recorded.get(k) != actual.get(k)
        )[:3]
        raise ValueError(f'基准台账与 RC8 输入或当前映射不一致，例如：{sample}')
    return dict(Counter(path for path, _ in recorded))


def name_rows(text: str) -> list[tuple[int, tuple[str, ...]]]:
    rows = csv.reader(io.StringIO(text, newline=''), strict=True)
    result = []
    line = 1
    for row in rows:
        result.append((line, tuple(row)))
        line = rows.line_num + 1
    expected = ('name', 'secondary', 'tags', 'parents', 'frequency', 'reusable')
    if not result or result[0][1] != expected:
        raise ReviewRequired('命名表表头不符')
    return result[1:]


def name_changes(old: str, local: str, target: str | None):
    source, translated = name_rows(old), name_rows(local)
    pairs = list(zip(source, translated, strict=True))
    for (line, a), (_, b) in pairs:
        if a != b and (len(a) != 6 or a[1:] != b[1:]):
            raise ReviewRequired(f'命名表 RC8 原文第 {line} 行的列结构或非 name 列不符')
    targets = defaultdict(list)
    if target is not None:
        for line, row in name_rows(target):
            targets[row].append(line)
    for (old_line, a), (local_line, b) in pairs:
        if a == b:
            continue
        matches = targets.get(a, [])
        status = (
            'review_same_record'
            if len(matches) == 1
            else 'review_ambiguous_record'
            if matches
            else 'review_no_exact_record'
        )
        yield (
            Candidate(
                'csv',
                NAMES,
                f'line:{old_line}$name',
                status,
                a[0],
                b[0],
                a[0] if len(matches) == 1 else None,
            ),
            {
                'original_line': old_line,
                'translation_line': local_line,
                'target_lines': matches,
                'other_columns': a[1:],
                'physical_empty': bool(a[0]) and b[0] == '',
            },
        )


def settings_changes(old: str, local: str, target: str | None):
    texts = (old, local, target)
    roots = []
    for text in texts:
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            roots.append(
                AlexsonParser(normalize(text), _ALEXSON_CONFIG)
                .parse()
                .get_primary_obj()
                if text is not None
                else None
            )
    for key in SWITCHES:
        lines = [
            [
                i
                for i, line in enumerate(normalize(text).split('\n'), 1)
                if re.match(rf'^\s*"{key}"\s*:', line)
            ]
            if text is not None
            else []
            for text in texts
        ]
        values = []
        for root, hits in zip(roots, lines, strict=True):
            node = root[key] if isinstance(root, Object) and key in root.dict else None
            values.append(
                node.to_alexson()
                if isinstance(node, Boolean) and len(hits) == 1
                else None
            )
        before, after, new = values
        status = (
            'review_manual_setting'
            if (before, after, new) == ('false', 'true', 'false')
            else 'review_setting_shape_or_value'
        )
        yield (
            Candidate(
                'manual', SETTINGS, f'$.{key}', status, before or '', after or '', new
            ),
            dict(
                zip(
                    ('original_lines', 'translation_lines', 'target_lines'),
                    lines,
                    strict=True,
                )
            ),
        )


def palette_evidence(old: str, local: str, target: str) -> dict:
    source_obj, source = read_palette(normalize(old), allow_identical_duplicates=True)
    local_obj, translated = read_palette(normalize(local))
    _, upstream = read_palette(normalize(target))
    aliases = list(translated)[: len(source)]
    if len(translated) != 2 * len(source) or set(source) & set(aliases):
        raise ReviewRequired('配色表的旧端中英文键集合不符')
    entries = {}
    for key, alias in zip(source, aliases, strict=True):
        original = source[key].to_array()
        if key not in translated or any(
            translated[name].to_array() != original for name in (key, alias)
        ):
            raise ReviewRequired(f'旧端中英文色值无法配对：{key}')
        entries[key] = {
            'alias': alias,
            'rc8_rgba': original,
            'rc9_rgba': upstream[key].to_array() if key in upstream else None,
        }
    a, b = source_obj.to_dict(), local_obj.to_dict()
    return {
        'inventory_status': 'existing_palette_batch',
        'pairs': entries,
        'rc9_only_names': sorted(upstream.keys() - source.keys()),
        'old_semantic_changes_outside_palette': sorted(
            k for k in (a.keys() | b.keys()) - {PALETTE} if a.get(k) != b.get(k)
        ),
    }


def line_at(text: str, offset: int) -> int:
    return normalize(text[:offset]).count('\n') + 1


def parse_json(text: str, *, strict: bool = False):
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        parser = (
            AlexsonParser(normalize(text))
            if strict
            else AlexsonParser(
                normalize(text),
                _ALEXSON_CONFIG,
            )
        )
        return parser.parse()


def json_empty_changes(file: JsonFile, old: str, local: str, target: str | None):
    # Mapping traversal intentionally skips empty strings; only traverse the source.
    # Then inspect the actual node at that exact path in the other tree.
    # Check a file with a potential literal blank for duplicate keys before lookup.
    if '""' not in local:
        return
    original_root = parse_json(old, strict=True)
    local_root = parse_json(local, strict=True)
    by_path = {}
    for json_path, _parent, _accessor, renaming in file._iter_strings(original_root):
        if renaming:
            continue
        segments = _parse_exact_path(json_path)
        localized = _navigate_exact(local_root, segments)
        if isinstance(localized, AlexsonString) and localized.value == '':
            source = _navigate_exact(original_root, segments)
            if isinstance(source, AlexsonString) and source.value:
                by_path[json_path] = (segments, source.value)
    if not by_path:
        return
    target_root, target_note = None, None
    if target is not None:
        try:
            target_root = parse_json(target, strict=True)
        except PARSE_ERRORS as exc:
            target_note = f'RC9 无法读取定位：{exc}'
    for json_path, (segments, source) in sorted(by_path.items()):
        hit = (
            _navigate_exact(target_root, segments) if target_root is not None else None
        )
        yield (
            Candidate(
                'json',
                file.path.as_posix(),
                file._generate_key(json_path),
                'review_actual_empty_positional'
                if any(isinstance(s, int) for s in segments)
                else 'review_actual_empty',
                source,
                '',
                hit.value if isinstance(hit, AlexsonString) else None,
            ),
            {
                'physical_empty': True,
                'json_path': json_path,
                'target_note': target_note,
            },
        )


def variant_fields(text: str) -> dict[str, str]:
    root = parse_json(text, strict=True).get_primary_obj()
    if not isinstance(root, Object):
        raise ReviewRequired('装配文件没有顶层对象')
    return {
        key: node.value
        for key in ('variantId', 'hullId', 'displayName')
        if key in root.dict and isinstance(node := root[key], AlexsonString)
    }


def variant_counterpart(
    old: str, local: str, sources: dict[str, Path], upstream: dict[str, Path]
) -> dict:
    original, translated = variant_fields(old), variant_fields(local)
    variant_id, hull_id = original.get('variantId'), original.get('hullId')
    if (
        not variant_id
        or not hull_id
        or any(translated.get(k) != original[k] for k in ('variantId', 'hullId'))
    ):
        raise ReviewRequired('旧端装配 ID 或 hullId 未能核对')
    # Try the conventional flat path. Missing here does not prove global absence.
    candidate = f'data/variants/{variant_id}.variant'
    observed = (
        variant_fields(upstream[candidate].read_text(encoding='utf-8'))
        if candidate in upstream
        else {}
    )
    return {
        'rc8_original': original,
        'rc8_localized': translated,
        'checked_rc9_path': candidate,
        'rc9_original': observed or None,
        'same_hull_and_variant_id': (
            observed.get('variantId') == variant_id
            and observed.get('hullId') == hull_id
        ),
        'rc8_already_has_candidate_path': candidate in sources,
    }


def font_pages(path: str, data: bytes, tree_files: dict[str, Path]) -> list[dict]:
    return [
        {'name': name, 'exists': (Path(path).parent / name).as_posix() in tree_files}
        for name in FONT_PAGE.findall(data.decode('utf-8'))
    ]


def empty_changes(
    file: DataFile, item: DataMap, old: str, local: str, target: str | None
):
    path = file.path.as_posix()
    new_sites: dict[str, Site] = {}
    target_note = None
    if isinstance(file, JsonFile):
        yield from json_empty_changes(file, old, local, target)
        return
    if isinstance(item, CsvMapItem):
        before = index(old, path, item)
        after = index(local, path, item)
        keys = [
            k
            for k, site in before.items()
            if site.value and k in after and after[k].value == ''
        ]
        if keys and target is not None:
            try:
                new_sites = index(target, path, item)
            except (ValueError, KeyError, Warning, csv.Error, StopIteration) as exc:
                target_note = f'RC9 无法读取定位：{exc}'
    elif isinstance(file, JavaSourceFile):
        old, local = normalize(old), normalize(local)
        target = normalize(target) if target is not None else None
        before, after = {}, {}
        for hit in file._get_included_string_occurrences():
            src, dst = hit.original_literal, hit.translation_literal
            if not src.value or dst.value != '':
                continue
            key = file.generate_string_key(
                src, hit.occurrence_index if hit.include_occurrence_index else None
            )
            before[key] = Site(src.start, src.end, src.value)
            after[key] = Site(dst.start, dst.end, dst.value)
        keys = list(before)
        if keys:
            old_masked = splice(
                old,
                [(Site(s.start, s.end, s.value), '""') for s in file.original_literals],
            )
            local_masked = splice(
                local,
                [
                    (Site(s.start, s.end, s.value), '""')
                    for s in file.translation_literals
                ],
            )
            if not java_layout_equivalent(
                old_masked, local_masked, allow_edge_space=False
            ):
                raise ReviewRequired('Java 空字面量的旧原译源码骨架不一致')
        if target is not None and old == target:
            new_sites = before
        elif keys and target is not None:
            target_note = 'RC9 源码有变化，未沿用旧字面量位置'
    elif isinstance(file, TxtFile):
        keys = [path] if old and local == '' else []
        before = {path: Site(0, len(old), old)}
        after = {path: Site(0, len(local), local)}
        if target is not None:
            new_sites[path] = Site(0, len(target), target)
    else:
        raise ReviewRequired('没有可验证的字段定位器')
    for key in sorted(keys):
        hit = new_sites.get(key)
        yield (
            Candidate(
                KINDS[type(file)],
                path,
                key,
                'review_actual_empty',
                before[key].value,
                '',
                hit.value if hit is not None else None,
            ),
            {
                'physical_empty': True,
                'original_line': line_at(old, before[key].start),
                'translation_line': line_at(local, after[key].start),
                'target_line': line_at(target, hit.start)
                if target is not None and hit
                else None,
                'target_note': target_note,
            },
        )


def run(
    old: Path, translation: Path, target: Path, baseline: Path, output: Path
) -> dict:
    roots = tuple(path.resolve(strict=True) for path in (old, translation, target))
    old, translation, target = roots
    output = output.resolve()
    if any(not root.is_dir() for root in roots) or any(
        root.is_relative_to(other)
        for i, root in enumerate(roots)
        for j, other in enumerate(roots)
        if i != j
    ):
        raise ValueError('RC8 原文、旧译、RC9 原版必须为三个互不嵌套的目录')
    if output.exists() or any(
        output.is_relative_to(root)
        for root in (
            *roots,
            PROJECT_DIRECTORY.resolve(),
        )
    ):
        raise ValueError('输出必须为工作区和源树之外尚不存在的目录')
    mapped, warnings_at = read_tables(old, translation)
    items = map_items(old)
    if items.keys() != mapped.keys():
        raise ValueError('映射路径展开结果与旧台账 loader 不一致')
    covered = check_baseline(baseline, mapped)
    sources, localized, upstream = map(tree, roots)
    files: dict[str, dict[str, object]] = {}
    evidence, diffs, rows = {}, [], []
    layout_counts, review_counts = Counter(), Counter()

    for path in sorted(sources.keys() | localized.keys()):
        a, b, c = (
            t[path].read_bytes() if path in t else None
            for t in (sources, localized, upstream)
        )
        scope = (
            'jar'
            if path.lower().endswith('.jar')
            else ('mapped' if path in mapped else 'unmapped')
        )
        group, relation = file_group(a, b), target_relation(a, c)
        layout_counts[scope, group, relation] += 1
        review = 'unverified'
        if scope == 'jar':
            review = 'out_of_scope_jar'
        elif group in ('byte_identical', 'original_only'):
            review = 'no_old_translation_delta'
        file: dict[str, object] = {
            'scope': scope,
            'group': group,
            'rc9': relation,
            'review': review,
            'retirement': 'not_assessed',
            'family': family(path),
            'bytes': [len(data) if data is not None else None for data in (a, b, c)],
            'baseline_rows': covered.get(path, 0),
            'supplement_rows': 0,
            'empty_scan': 'not_needed_or_out_of_scope',
        }
        files[path] = file
        if group == 'localized_only' and scope != 'jar':
            if path.endswith('.fnt'):
                assert b is not None
                try:
                    file['font_pages'] = {
                        'rc8_localized': font_pages(path, b, localized),
                        'rc9_original': font_pages(path, c, upstream)
                        if c is not None
                        else None,
                    }
                except UnicodeError as exc:
                    file['review_note'] = f'字体描述无法读取：{exc}'
            continue
        if group != 'changed' or scope == 'jar':
            continue
        assert a is not None and b is not None
        file['empty_scan'] = 'unverified'
        try:
            # Keep legacy CSV bytes in place during indexing, like the batch tool.
            codec_errors = (
                'surrogateescape'
                if isinstance(items.get(path), CsvMapItem)
                else 'strict'
            )
            source, local = (
                data.decode('utf-8', errors=codec_errors) for data in (a, b)
            )
            try:
                new = c.decode('utf-8', errors=codec_errors) if c is not None else None
            except UnicodeError as exc:
                new = None
                file['target_note'] = f'RC9 无法解码：{exc}'
            if scope == 'unmapped' or path == SETTINGS:
                diffs.extend(
                    difflib.unified_diff(
                        normalize(source).splitlines(keepends=True),
                        normalize(local).splitlines(keepends=True),
                        f'RC8/original/{path}',
                        f'RC8/localization/{path}',
                    )
                )
            if path == SETTINGS:
                if new is None:
                    file['palette_note'] = 'RC9 无可读同路径文件，设计配色无法核对'
                else:
                    try:
                        file['palette'] = palette_evidence(source, local, new)
                    except PARSE_ERRORS as exc:
                        file['palette_note'] = str(exc)
                changes = settings_changes(source, local, new)
            elif path == NAMES:
                changes = name_changes(source, local, new)
            elif path in mapped:
                if (
                    sources.get(path) in warnings_at
                    or localized.get(path) in warnings_at
                ):
                    if (
                        path != MANTICORE
                        or localized[path] in warnings_at
                        or new is None
                    ):
                        raise ReviewRequired(
                            '旧端 Alexson 解析有告警，空值不计为已核实'
                        )
                    source = check_manticore_history(source, local, new)
                    file['source_note'] = '仅在内存使用既有检查剔除 RC8 末尾多余右括号'
                if path.endswith('.variant') and c is None:
                    try:
                        file['variant_counterpart'] = variant_counterpart(
                            source,
                            local,
                            sources,
                            upstream,
                        )
                    except PARSE_ERRORS as exc:
                        file['variant_note'] = str(exc)
                changes = empty_changes(mapped[path], items[path], source, local, new)
            elif source and local == '':
                changes = [
                    (
                        Candidate(
                            'file', path, path, 'review_actual_empty', source, '', new
                        ),
                        {'physical_empty': True},
                    )
                ]
            else:
                file['review_note'] = '仅提供旧原译行差异，尚无字段定位器'
                continue
            findings = list(changes)
            file['supplement_rows'] = len(findings)
            file['empty_scan'] = (
                'no_mapped_string_values' if path == SETTINGS else 'checked'
            )
            for row, detail in findings:
                rows.append(row)
                evidence.setdefault(path, {})[row.key] = detail
                review_counts[row.status] += 1
        except (*PARSE_ERRORS, KeyError, csv.Error, StopIteration) as exc:
            file['review_note'] = str(exc)

    summary = {
        'source_roots': [str(root) for root in roots],
        'baseline': str(baseline.resolve()),
        'baseline_rows': sum(covered.values()),
        'files': len(files),
        'mapped_rc8_files': len(mapped),
        'file_groups': [[*key, count] for key, count in sorted(layout_counts.items())],
        'supplement_statuses': dict(sorted(review_counts.items())),
        'actual_empty': sum(
            detail.get('physical_empty', False)
            for per_file in evidence.values()
            for detail in per_file.values()
        ),
        'review_note_files': [
            path for path, file in files.items() if 'review_note' in file
        ],
        'empty_scan_by_file': dict(
            sorted(Counter(f['empty_scan'] for f in files.values()).items())
        ),
        'confirmed_retired': 0,
    }
    output.mkdir(exist_ok=False)
    for filename, value in (
        (
            'unmapped-audit.json',
            [
                [r.kind, r.path, r.key, r.status, r.source, r.translation, r.target]
                for r in rows
            ],
        ),
        ('unmapped-by-file.json', files),
        ('unmapped-evidence.json', evidence),
        ('unmapped-summary.json', summary),
    ):
        (output / filename).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            errors='backslashreplace',
        )
    (output / 'unmapped-old-deltas.diff').write_text(''.join(diffs), encoding='utf-8')
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('old', 'translation', 'target', 'baseline', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.ERROR)
    summary = run(args.old, args.translation, args.target, args.baseline, args.output)
    print(
        f'{summary["files"]} 个旧端唯一路径；基准 {summary["baseline_rows"]} 条；'
        f'实存空值 {summary["actual_empty"]}；确认停用 {summary["confirmed_retired"]}'
    )
    print(summary['supplement_statuses'])


if __name__ == '__main__':
    main()
