"""Export confirmed RC9 non-rule mapped new display terms as stage:0 drafts."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path

from para_tranz.config import MAX_STRING_KEY_LENGTH
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.java_loader.java_file import JavaSourceFile
from para_tranz.json_loader.json_file import JsonFile
from para_tranz.temporary_scripts.rc9_nonrule_new_terms.manifest import (
    ALREADY_HANDLED,
    GRAMMAR_REVIEW,
    NEW_VISIBLE_EXPORTS,
    NON_TRANSLATABLE,
    REUSABLE_SAME_SOURCE,
    expected_discovered_pairs,
)
from para_tranz.txt_loader.txt_file import TxtFile
from para_tranz.utils.mapping import (
    PARA_TRANZ_MAP,
    CsvMapItem,
    JavaMapItem,
    JsonMapItem,
    ParaTranzMapItem,
    TxtMapItem,
)
from para_tranz.utils.util import DataFile, String, contains_english

REPO = Path(__file__).resolve().parents[3]
RULES_PATH = 'data/campaign/rules.csv'
FACTION_NEW_FIELDS_ENTRIES = (
    'para_tranz/temporary_scripts/rc9_faction_new_fields/entries.json'
)
VERSION_CONTEXT = '版本：0.98.5a-RC9'


class ExportRejected(ValueError):
    """Raised when source alignment, deduplication, or safety checks fail."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ExportRejected(message)


def _output_rel_for_item(item: ParaTranzMapItem, rel_path: str) -> str:
    if isinstance(item, (JsonMapItem, TxtMapItem)) and item.combined_output:
        return item.combined_output
    return Path(rel_path).with_suffix('.json').as_posix()


def _load_loader_strings(
    original_file: Path,
    rel_path: str,
    item: ParaTranzMapItem,
) -> list[String]:
    if isinstance(item, CsvMapItem):
        loader: DataFile = CsvFile(
            Path(rel_path),
            item.id_column_name,
            set(item.text_column_names),
            original_path=original_file,
            translation_path=original_file,
        )
    elif isinstance(item, JsonMapItem):
        loader = JsonFile(
            Path(rel_path),
            item.text_paths,
            original_path=original_file,
            translation_path=original_file,
        )
        _require(loader._original_root is not None, f'JSON 解析失败：{original_file}')
    elif isinstance(item, TxtMapItem):
        loader = TxtFile(
            Path(rel_path),
            original_path=original_file,
            translation_path=original_file,
        )
    else:
        raise ExportRejected(f'不支持的非规则 loader 类型：{type(item).__name__}')
    return loader.get_strings()


def _iter_nonrule_items(
    core: Path,
    map_items: Sequence[ParaTranzMapItem],
) -> tuple[list[tuple[ParaTranzMapItem, str]], list[JavaMapItem]]:
    file_items: list[tuple[ParaTranzMapItem, str]] = []
    java_items: list[JavaMapItem] = []
    for item in map_items:
        if isinstance(item, CsvMapItem) and item.path == RULES_PATH:
            continue
        if isinstance(item, JavaMapItem):
            _require(
                (core / item.path).is_file(),
                f'RC9 缺少已映射 Java 文件：{item.path}',
            )
            java_items.append(item)
        elif isinstance(item, CsvMapItem):
            _require(
                (core / item.path).is_file(),
                f'RC9 缺少已映射 CSV 文件：{item.path}',
            )
            file_items.append((item, item.path))
        elif isinstance(item, (JsonMapItem, TxtMapItem)):
            matched = sorted(
                p.relative_to(core).as_posix()
                for p in core.glob(item.path)
                if p.is_file()
            )
            _require(
                bool(matched),
                f'RC9 缺少已映射通配文件：{item.path}',
            )
            for rel_path in matched:
                file_items.append((item, rel_path))
    return file_items, java_items


def _discover_nonrule_new_keys(
    repo_root: Path,
    core: Path,
    audit_nonrule_keys: set[tuple[str, str]],
    map_items: Sequence[ParaTranzMapItem],
) -> tuple[
    dict[tuple[str, str], String],
    dict[str, ParaTranzMapItem],
    dict[tuple[str, str], str],
]:
    file_items, java_items = _iter_nonrule_items(core, map_items)
    for java_item in java_items:
        rc8_java = repo_root / 'original' / java_item.path
        rc9_java = core / java_item.path
        dummy = JavaSourceFile.__new__(JavaSourceFile)
        rc8_lits = (
            {
                lit.value
                for lit in dummy._parse_string_literals(
                    rc8_java.read_text(encoding='utf-8')
                )
            }
            if rc8_java.is_file()
            else set()
        )
        rc9_lits = {
            lit.value
            for lit in dummy._parse_string_literals(
                rc9_java.read_text(encoding='utf-8')
            )
        }
        inc = java_item.get_include_values()
        new_included = sorted(
            v for v in (rc9_lits - rc8_lits) if v.strip() and v in inc
        )
        _require(
            not new_included,
            f'发现未纳入清单的 Java 新增白名单字面量：{java_item.path} {new_included}',
        )

    discovered: dict[tuple[str, str], String] = {}
    path_to_item: dict[str, ParaTranzMapItem] = {}
    rc8_originals: dict[tuple[str, str], str] = {}

    for item, rel_path in file_items:
        _require(rel_path not in path_to_item, f'路径重复映射：{rel_path}')
        path_to_item[rel_path] = item
        rc9_strings = _load_loader_strings(core / rel_path, rel_path, item)
        rc9_by_key = {
            s.key: s for s in rc9_strings if s.original and s.original.strip()
        }
        _require(
            len(rc9_by_key)
            == len([s for s in rc9_strings if s.original and s.original.strip()]),
            f'RC9 文件存在重复词条 key：{rel_path}',
        )

        rc8_file = repo_root / 'original' / rel_path
        if rc8_file.is_file():
            rc8_strings = _load_loader_strings(rc8_file, rel_path, item)
            for s in rc8_strings:
                if s.original and s.original.strip():
                    rc8_originals[(rel_path, s.key)] = s.original

        for key, s_obj in rc9_by_key.items():
            pair = (rel_path, key)
            if pair not in rc8_originals and pair not in audit_nonrule_keys:
                discovered[pair] = s_obj

    return discovered, path_to_item, rc8_originals


def _load_paratranz_output_index(
    repo_root: Path,
) -> tuple[dict[tuple[str, str], dict], set[str], dict[str, dict[str, list[dict]]]]:
    output_dir = repo_root / 'para_tranz/output'
    by_file_key: dict[tuple[str, str], dict] = {}
    all_keys: set[str] = set()
    translated_by_file_orig: dict[str, dict[str, list[dict]]] = defaultdict(
        lambda: defaultdict(list)
    )
    if not output_dir.is_dir():
        return by_file_key, all_keys, translated_by_file_orig
    for json_path in sorted(output_dir.rglob('*.json')):
        rel_json = json_path.relative_to(output_dir).as_posix()
        data = json.loads(json_path.read_text(encoding='utf-8-sig'))
        if not isinstance(data, list):
            continue
        for row in data:
            if not isinstance(row, dict) or 'key' not in row:
                continue
            key = str(row['key'])
            all_keys.add(key)
            _require(
                (rel_json, key) not in by_file_key, f'旧词条重复：{rel_json} {key}'
            )
            by_file_key[(rel_json, key)] = row
            orig = row.get('original', '')
            tr = row.get('translation', '')
            stage = row.get('stage', 0)
            if orig and tr and isinstance(stage, int) and stage > 0:
                translated_by_file_orig[rel_json][orig].append(row)
    return by_file_key, all_keys, translated_by_file_orig


def _load_ledger_keys(repo_root: Path) -> set[str]:
    keys: set[str] = set()
    docs_dir = repo_root / 'docs/paratranz'
    if not docs_dir.is_dir():
        return keys
    for tsv_path in sorted(docs_dir.glob('*.tsv')):
        with tsv_path.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.reader(handle, delimiter='\t'):
                for cell in row:
                    if cell:
                        keys.add(cell)
    return keys


def _load_faction_new_fields(repo_root: Path) -> dict[str, str]:
    entries_path = repo_root / FACTION_NEW_FIELDS_ENTRIES
    _require(entries_path.is_file(), f'缺少去重基准文件：{entries_path}')
    rows = json.loads(entries_path.read_text(encoding='utf-8-sig'))
    _require(isinstance(rows, list), 'rc9_faction_new_fields/entries.json 格式错误')
    return {
        str(r['key']): str(r.get('original', ''))
        for r in rows
        if isinstance(r, dict) and 'key' in r
    }


def _check_all_gates(
    *,
    repo_root: Path,
    candidate: Path,
    discovered: dict[tuple[str, str], String],
    path_to_item: dict[str, ParaTranzMapItem],
    rc8_originals: dict[tuple[str, str], str],
    audit_nonrule_keys: set[tuple[str, str]],
    verified_nonrule_keys: set[tuple[str, str]],
) -> None:
    expected_pairs = expected_discovered_pairs()
    actual_pairs = set(discovered.keys())
    _require(
        actual_pairs == expected_pairs,
        (
            f'RC9 新增非规则映射键集合与清单不符：'
            f'多出 {sorted(actual_pairs - expected_pairs)[:5]}，'
            f'缺少 {sorted(expected_pairs - actual_pairs)[:5]}'
        ),
    )

    faction_entries = _load_faction_new_fields(repo_root)
    pt_by_file_key, pt_all_keys, pt_translated_by_file_orig = (
        _load_paratranz_output_index(repo_root)
    )
    ledger_keys = _load_ledger_keys(repo_root)

    for handled in ALREADY_HANDLED:
        s_obj = discovered[(handled.path, handled.key)]
        _require(
            s_obj.original == handled.expected_original,
            f'已处理词条原文漂移：{handled.key}',
        )
        _require(
            faction_entries.get(handled.key) == handled.expected_original,
            f'去重脚本缺失或原文不一致：{handled.key} ({handled.handled_by})',
        )

    for non_tr in NON_TRANSLATABLE:
        s_obj = discovered[(non_tr.path, non_tr.key)]
        _require(
            s_obj.original == non_tr.expected_original,
            f'不可译/占位词条原文漂移：{non_tr.key}',
        )
        if non_tr.kind == 'control_flag':
            _require(
                s_obj.original.lower() == 'unlocked',
                f'图鉴控制标记值异常：{non_tr.key} = {s_obj.original!r}',
            )
        elif non_tr.kind == 'numeric_placeholder':
            _require(
                not contains_english(s_obj.original) and s_obj.stage == 1,
                f'数值占位符判定异常：{non_tr.key}',
            )

    for reusable in REUSABLE_SAME_SOURCE:
        s_obj = discovered[(reusable.path, reusable.key)]
        if reusable.expected_original:
            _require(
                s_obj.original == reusable.expected_original,
                f'可复用词条原文漂移：{reusable.key}',
            )
        src_row = pt_by_file_key.get((reusable.source_output_file, reusable.source_key))
        src_tr = src_row.get('translation') if src_row is not None else None
        _require(
            src_row is not None
            and src_row.get('original') == s_obj.original
            and isinstance(src_tr, str)
            and bool(src_tr.strip())
            and src_tr != s_obj.original
            and type(src_row.get('stage')) is int
            and src_row['stage'] in (1, 3, 5, 9),
            (
                f'可复用同源旧译缺失或原文不匹配：{reusable.key} <- '
                f'{reusable.source_output_file}#{reusable.source_key}'
            ),
        )

    overlay_dir = candidate / 'overlay'
    overlay_cache: dict[str, dict[str, str]] = {}
    for spec in NEW_VISIBLE_EXPORTS:
        pair = (spec.path, spec.key)
        s_obj = discovered[pair]
        item = path_to_item[spec.path]
        expected_out = _output_rel_for_item(item, spec.path)
        _require(
            expected_out == spec.output_file,
            f'输出映射不一致：{spec.path} -> {expected_out} != {spec.output_file}',
        )
        _require(
            spec.key not in faction_entries,
            f'与 rc9_faction_new_fields 重复：{spec.key}',
        )
        _require(
            spec.key not in pt_all_keys,
            f'已存在于 para_tranz/output：{spec.key}',
        )
        _require(
            spec.key not in ledger_keys,
            f'已存在于 docs/paratranz 台账：{spec.key}',
        )
        _require(
            pair not in audit_nonrule_keys and pair not in verified_nonrule_keys,
            f'已存在于 AUDIT/DATA 回执：{pair}',
        )
        _require(
            pair not in rc8_originals,
            f'RC8 original 已存在该键：{pair}',
        )
        _require(
            contains_english(s_obj.original),
            f'待译可见字段不含英文：{spec.key}',
        )
        check_files = [spec.output_file]
        if spec.group == 'default_ranks_new':
            check_files.extend(
                (
                    'data/world/factions/factions_combined.json',
                    'data/campaign/commodities.json',
                )
            )
        same_file_matches = [
            m
            for check_file in check_files
            for m in pt_translated_by_file_orig.get(check_file, {}).get(
                s_obj.original, []
            )
        ]
        grammar = GRAMMAR_REVIEW.get(spec.key)
        if grammar is not None:
            _require(s_obj.original == grammar[0], f'语法留审原文漂移：{spec.key}')
        _require(
            grammar is not None or not same_file_matches,
            (
                f'同源域文件中已存在相同原文的旧译，需复核是否可复用：'
                f'{spec.key} ({[m["key"] for m in same_file_matches[:3]]})'
            ),
        )
        overlay_file = overlay_dir / spec.path
        if overlay_file.is_file():
            if spec.path not in overlay_cache:
                overlay_cache[spec.path] = {
                    s.key: s.original
                    for s in _load_loader_strings(
                        overlay_file,
                        spec.path,
                        item,
                    )
                }
            _require(
                overlay_cache[spec.path].get(spec.key) == s_obj.original,
                f'candidate/overlay 中该键已非 RC9 原文：{spec.key}',
            )
        else:
            _require(
                not (repo_root / 'original' / spec.path).is_file()
                and not (repo_root / 'localization' / spec.path).is_file(),
                f'RC8 已存在文件但 candidate/overlay 缺失：{spec.path}',
            )


def _generate_stage0_entries(
    discovered: dict[tuple[str, str], String],
) -> dict[str, list[String]]:
    # Reuse the exact stock records checked above. Never read a second copy of
    # the source or carry over the loader's translation/stage into the draft.
    grouped: dict[str, list[String]] = defaultdict(list)
    for spec in NEW_VISIBLE_EXPORTS:
        source = discovered[(spec.path, spec.key)]
        _require(len(spec.key) <= MAX_STRING_KEY_LENGTH, f'词条 key 超长：{spec.key}')
        context, subs = re.subn(r'^版本：\S+', VERSION_CONTEXT, source.context, count=1)
        _require(subs == 1, f'词条上下文版本前缀异常：{spec.key}')
        if spec.key in GRAMMAR_REVIEW:
            context += '\n语法留审：' + GRAMMAR_REVIEW[spec.key][1]
        grouped[spec.output_file].append(
            String(spec.key, source.original, '', 0, context)
        )
    return grouped


def export(
    *,
    repo_root: Path,
    core: Path,
    candidate: Path,
    audit: Path,
    output: Path,
    map_items: Sequence[ParaTranzMapItem] = PARA_TRANZ_MAP,
) -> tuple[Path, dict[str, int]]:
    """Validate RC9 non-rule sources and write standalone stage:0 JSON drafts."""
    repo_root = repo_root.resolve(strict=True)
    core = core.resolve(strict=True)
    candidate = candidate.resolve(strict=True)
    audit = audit.resolve(strict=True)
    output = output.resolve()

    temp_root = Path(tempfile.gettempdir()).resolve(strict=True)
    _require(
        output != temp_root
        and output.is_relative_to(temp_root)
        and not any(
            output.is_relative_to(p) for p in (repo_root, core, candidate, audit)
        )
        and not output.exists(),
        '输出路径必须指向系统 TEMP 下尚不存在的新目录',
    )
    _require((candidate / 'overlay').is_dir(), f'缺少 candidate/overlay：{candidate}')
    verified_path = candidate / 'verified-mapped.json'
    audit_path = audit / 'mapped-dispositions.json'
    _require(verified_path.is_file(), f'缺少 verified-mapped.json：{verified_path}')
    _require(audit_path.is_file(), f'缺少 mapped-dispositions.json：{audit_path}')

    audit_rows = json.loads(audit_path.read_text(encoding='utf-8-sig'))
    audit_nonrule_keys = {
        (str(r['path']), str(r['key']))
        for r in audit_rows
        if r.get('path') != RULES_PATH
    }
    verified_rows = json.loads(verified_path.read_text(encoding='utf-8-sig'))
    verified_nonrule_keys = {
        (str(r[1]), str(r[2]))
        for r in verified_rows
        if len(r) >= 3 and r[1] != RULES_PATH
    }

    discovered, path_to_item, rc8_originals = _discover_nonrule_new_keys(
        repo_root, core, audit_nonrule_keys, map_items
    )
    _check_all_gates(
        repo_root=repo_root,
        candidate=candidate,
        discovered=discovered,
        path_to_item=path_to_item,
        rc8_originals=rc8_originals,
        audit_nonrule_keys=audit_nonrule_keys,
        verified_nonrule_keys=verified_nonrule_keys,
    )

    # A matching RC8 label alone never proves that the RC9 field was written.
    expanded = {
        (path, key): row['key']
        for row in audit_rows
        if row.get('resolution', {}).get('status') == 'verified_write'
        for _, path, key in row['resolution'].get('additional_targets', [])
    }
    reuse_status = {}
    for spec in REUSABLE_SAME_SOURCE:
        pair = (spec.path, spec.key)
        written = pair in verified_nonrule_keys
        _require(
            (not written and pair not in expanded)
            or (written and expanded.get(pair) == spec.source_key),
            f'新增同源字段的回执与审计去向不符：{spec.key}',
        )
        if spec.control_sensitive:
            _require(not written, f'不得替换参与判等的英文原值：{spec.key}')
            reuse_status[spec.key] = 'control_review'
        else:
            reuse_status[spec.key] = 'verified_write' if written else 'candidate'

    grouped_entries = _generate_stage0_entries(discovered)
    output.mkdir(parents=True, exist_ok=False)

    counts_by_file: dict[str, int] = {}
    for output_rel, entries in sorted(grouped_entries.items()):
        out_path = output / output_rel
        DataFile.write_json_strings(out_path, entries)
        roundtrip = DataFile.read_json_strings(out_path)
        _require(
            roundtrip == sorted(entries, key=lambda e: e.key),
            f'写出后回读不一致：{out_path}',
        )
        counts_by_file[output_rel] = len(entries)

    summary = {
        'total_discovered': len(discovered),
        'already_handled': len(ALREADY_HANDLED),
        'non_translatable': len(NON_TRANSLATABLE),
        'same_source_status': dict(Counter(reuse_status.values())),
        'exported': sum(counts_by_file.values()),
        'exported_by_file': counts_by_file,
        'grammar_review_keys': sorted(GRAMMAR_REVIEW),
        'already_handled_keys': [
            {'path': x.path, 'key': x.key, 'handled_by': x.handled_by}
            for x in ALREADY_HANDLED
        ],
        'non_translatable_keys': [
            {'path': x.path, 'key': x.key, 'kind': x.kind, 'rationale': x.rationale}
            for x in NON_TRANSLATABLE
        ],
        'reusable_keys': [
            {
                'path': x.path,
                'key': x.key,
                'source_output_file': x.source_output_file,
                'source_key': x.source_key,
                'status': reuse_status[x.key],
                'rationale': x.rationale,
            }
            for x in REUSABLE_SAME_SOURCE
        ],
    }
    summary_path = output / 'summary.json'
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    return output, counts_by_file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--core',
        type=Path,
        required=True,
        help='RC9 原版 starsector-core 目录',
    )
    parser.add_argument(
        '--candidate',
        type=Path,
        required=True,
        help='当前基线 candidate 目录（含 overlay 与 verified-mapped.json）',
    )
    parser.add_argument(
        '--audit',
        type=Path,
        required=True,
        help='当前基线 audit 目录（含 mapped-dispositions.json）',
    )
    parser.add_argument(
        '--output',
        type=Path,
        required=True,
        help='系统 TEMP 下尚不存在的新输出目录',
    )
    args = parser.parse_args()
    out_dir, counts = export(
        repo_root=REPO,
        core=args.core,
        candidate=args.candidate,
        audit=args.audit,
        output=args.output,
    )
    total = sum(counts.values())
    print(f'已导出 {total} 条 RC9 非规则新增待译词条到 {out_dir}：')
    for rel, cnt in counts.items():
        print(f'  {rel}: {cnt}')


if __name__ == '__main__':
    main()
