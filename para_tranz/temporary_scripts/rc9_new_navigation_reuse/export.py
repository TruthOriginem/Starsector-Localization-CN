"""Export stage:1 ParaTranz String entries and remaining review checklist."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from para_tranz.config import MAX_STRING_KEY_LENGTH
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    read_inventory,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.utils.util import String

from .guards import (
    Key,
    NavigationReuseManifest,
    load_manifest,
    require,
    verify_reuse_sources,
)

REPO = Path(__file__).resolve().parents[3]
RULES_JSON_REL = Path(RULES).with_suffix('.json')
RC9_VERSION_PREFIX = '版本：0.98.5a-RC9'


def _load_receipts(receipts: set[Key] | Path) -> set[Key]:
    if isinstance(receipts, set):
        return receipts
    path = receipts.resolve(strict=True)
    if path.is_dir():
        path = (path / 'verified-mapped.json').resolve(strict=True)
    from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base

    require(path.name == 'verified-mapped.json', '须提供主表已验证回执')
    rows, _ = read_base(path.parent, expected_counts=None)
    return {(kind, rel, key) for kind, rel, key, _ in rows}


def _resolve_rules_csv(path: Path) -> Path:
    resolved = path.resolve(strict=True)
    if resolved.is_dir():
        for rel in (Path(RULES), Path('overlay') / RULES):
            candidate = resolved / rel
            if candidate.is_file():
                return candidate
    return resolved


def _load_existing_term_keys(terms_dir: Path | None) -> set[str] | None:
    if terms_dir is None:
        return None
    keys: set[str] = set()
    for sub in ('draft', 'recheck'):
        term_file = terms_dir / sub / RULES_JSON_REL
        require(term_file.is_file(), f'缺少主表词条：{term_file}')
        for entry in CsvFile.read_json_strings(term_file):
            require(entry.key not in keys, f'主表词条重复：{entry.key}')
            keys.add(entry.key)
    return keys


def ensure_safe_temp_output(output: Path, *protected: Path) -> Path:
    """Require output to be a non-existent directory inside system TEMP."""
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    resolved = output.resolve()
    require(
        resolved != temp and resolved.is_relative_to(temp) and not resolved.exists(),
        f'输出必须为 TEMP 下尚不存在的目录: {output}',
    )
    for item in (REPO, *protected):
        p = item.resolve()
        require(
            not resolved.is_relative_to(p) and not p.is_relative_to(resolved),
            f'输出目录不得与受保护路径重叠: {resolved} vs {p}',
        )
    return resolved


def _source_options(stock_csv: Path, selected: set[str]) -> dict[str, String]:
    with tempfile.TemporaryDirectory() as tmp_dir:
        loader = CsvFile(
            Path(RULES),
            'id',
            {'options'},
            original_path=stock_csv,
            translation_path=Path(tmp_dir) / 'no-translation.csv',
        )
        loader.original_id_data = {
            k: row for k, row in loader.original_id_data.items() if k[0] in selected
        }
        raw_strings = loader.get_strings()

    by_key = {s.key: s for s in raw_strings}
    require(
        len(by_key) == len(selected),
        f'CsvFile 导出词条数量异常: {len(by_key)} vs {len(selected)}',
    )

    return by_key


def build_review_strings(
    stock_csv: Path, manifest: NavigationReuseManifest
) -> list[String]:
    """Only export unresolved player choices, never the five locked options."""
    selected = {entry.rule_id for entry in manifest.held}
    originals = _source_options(stock_csv, selected)
    result = []
    for item in manifest.held:
        entry = originals[item.key]
        require(
            entry.original == item.expected_source
            and entry.stage == 0
            and not entry.translation
            and len(entry.key) <= MAX_STRING_KEY_LENGTH,
            f'{item.key}: 复审选项原文或阶段漂移',
        )
        entry.context, count = re.subn(
            r'^版本：\S+', RC9_VERSION_PREFIX, entry.context, count=1
        )
        require(count == 1, f'{item.key}: 复审上下文版本前缀异常')
        entry.context += '\n保留各行动作 ID、优先级和顺序。' + item.hint
        result.append(entry)
    return sorted(result, key=lambda entry: entry.key)


def build_stage1_strings(
    stock_path: Path,
    *,
    overlay_path: Path,
    receipts: set[Key] | Path,
    inventory_path: Path | None = None,
    existing_term_keys: Iterable[str] | None = None,
    manifest: NavigationReuseManifest | None = None,
    version_prefix: str = RC9_VERSION_PREFIX,
) -> list[String]:
    """Build verified stage:1 String list for integration into new-key export.

    All translations come strictly from verified main-table receipts matching
    context, preserving priority prefixes, option IDs, variables, and line order.
    """
    stock_csv = _resolve_rules_csv(stock_path)
    overlay_csv = _resolve_rules_csv(overlay_path)
    receipt_set = _load_receipts(receipts)
    inventory = (
        read_inventory(inventory_path.resolve(strict=True))
        if inventory_path is not None
        else None
    )

    stock_table = rule_rows(read_rules_file(stock_csv))
    overlay_table = rule_rows(read_rules_file(overlay_csv))
    verify_rule_receipts(stock_table, overlay_table, receipt_set)
    mf = verify_reuse_sources(
        stock_table,
        overlay_table,
        receipt_set,
        inventory=inventory,
        existing_term_keys=existing_term_keys,
        manifest=manifest,
    )

    by_key = _source_options(stock_csv, set(mf.approved_by_rule))
    result: list[String] = []
    for entry in mf.approved:
        require(
            len(entry.key) <= MAX_STRING_KEY_LENGTH,
            f'{entry.key}: key 超过最大长度 {MAX_STRING_KEY_LENGTH}',
        )
        raw_entry = by_key.get(entry.key)
        require(raw_entry is not None, f'{entry.key}: CsvFile 未导出目标键')
        assert raw_entry is not None
        require(
            raw_entry.original == entry.expected_source,
            f'{entry.key}: CsvFile 原文与清单不一致',
        )
        rc9_context, subs = re.subn(
            r'^版本：\S+', version_prefix, raw_entry.context, count=1
        )
        require(subs == 1, f'{entry.key}: 上下文版本前缀替换失败')
        rc9_context += (
            f'\n复用来源：{entry.donor_key}（主表回执；批次：{entry.source_batch}）'
        )
        if entry.hint:
            rc9_context += f'\n{entry.hint}'
        result.append(
            String(
                key=entry.key,
                original=entry.expected_source,
                translation=entry.expected_translation,
                stage=1,
                context=rc9_context,
            )
        )

    result.sort(key=lambda s: s.key)
    return result


def build_review_checklist(
    stock_path: Path,
    *,
    include_locked_unreachable: bool = False,
    manifest: NavigationReuseManifest | None = None,
) -> list[dict[str, object]]:
    """Build structured checklist of remaining keys requiring review or lock handoff."""
    stock_csv = _resolve_rules_csv(stock_path)
    stock_table = rule_rows(read_rules_file(stock_csv))
    mf = manifest or load_manifest()

    items = (
        [*mf.locked, *mf.held]
        if include_locked_unreachable
        else [
            *[
                entry
                for entry in mf.locked
                if entry.disposition != 'hold_control_unreachable'
            ],
            *mf.held,
        ]
    )

    records: list[dict[str, object]] = []
    for entry in items:
        s_row = stock_table.get(entry.rule_id)
        require(s_row is not None, f'{entry.key}: RC9 原版缺少规则')
        assert s_row is not None
        require(
            s_row.get('options') == entry.expected_source,
            f'{entry.key}: RC9 原版选项偏离清单',
        )
        records.append(
            {
                'key': entry.key,
                'rule_id': entry.rule_id,
                'source_batch': entry.source_batch,
                'original_decision': entry.original_decision,
                'disposition': entry.disposition,
                'lock_guard': entry.lock_guard,
                'donor_key': entry.donor_key,
                'original': entry.expected_source,
                'trigger': s_row.get('trigger', ''),
                'conditions': s_row.get('conditions', ''),
                'script': s_row.get('script', ''),
                'reason': entry.reason,
                'hint': entry.hint,
                'original_reason': entry.original_reason,
            }
        )
    records.sort(key=lambda r: str(r['key']))
    return records


def _write_tsv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    if not rows:
        path.write_text('', encoding='utf-8')
        return
    fieldnames = list(rows[0].keys())
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(
            stream, fieldnames=fieldnames, delimiter='\t', lineterminator='\n'
        )
        writer.writeheader()
        for row in rows:
            serialized = {
                k: (
                    json.dumps(v, ensure_ascii=False)
                    if isinstance(v, (str, list, tuple, dict))
                    else v
                )
                for k, v in row.items()
            }
            writer.writerow(serialized)


def export_navigation_reuse(
    *,
    stock_path: Path,
    base_dir: Path,
    output: Path,
    inventory_path: Path | None = None,
    terms_dir: Path | None = None,
    include_locked_unreachable: bool = True,
) -> tuple[Path, list[String], list[dict[str, object]], dict[str, object]]:
    """Export stage:1 ParaTranz JSON and checklists into a new TEMP directory."""
    stock_csv = _resolve_rules_csv(stock_path)
    base_resolved = base_dir.resolve(strict=True)
    protected = [stock_csv, base_resolved]
    if inventory_path is not None:
        protected.append(inventory_path.resolve(strict=True))
    if terms_dir is not None:
        protected.append(terms_dir.resolve(strict=True))
    out_dir = ensure_safe_temp_output(output, *protected)

    mf = load_manifest()
    existing_keys = _load_existing_term_keys(terms_dir)
    entries = build_stage1_strings(
        stock_csv,
        overlay_path=base_resolved / 'overlay' / RULES,
        receipts=base_resolved / 'verified-mapped.json',
        inventory_path=inventory_path,
        existing_term_keys=existing_keys,
        manifest=mf,
    )
    review_records = build_review_checklist(
        stock_csv,
        include_locked_unreachable=include_locked_unreachable,
        manifest=mf,
    )

    out_dir.mkdir(parents=True, exist_ok=False)
    candidate_json = out_dir / 'paratranz_candidates' / RULES_JSON_REL
    CsvFile.write_json_strings(candidate_json, entries)
    readback = CsvFile.read_json_strings(candidate_json)
    require(readback == entries, 'ParaTranz stage:1 JSON 导出回读不一致')

    reviews = build_review_strings(stock_csv, mf)
    review_json = out_dir / 'review' / RULES_JSON_REL
    CsvFile.write_json_strings(review_json, reviews)
    require(CsvFile.read_json_strings(review_json) == reviews, '复审空译回读不一致')

    checklists_dir = out_dir / 'checklists'
    checklists_dir.mkdir(parents=True, exist_ok=True)
    approved_records = [
        {
            'key': e.key,
            'rule_id': e.rule_id,
            'source_batch': e.source_batch,
            'donor_key': e.donor_key,
            'original': e.expected_source,
            'translation': e.expected_translation,
            'line_mappings': [asdict(m) for m in e.line_mappings],
            'reason': e.reason,
            'hint': e.hint,
        }
        for e in sorted(mf.approved, key=lambda x: x.key)
    ]
    (checklists_dir / 'approved_items.json').write_text(
        json.dumps(approved_records, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    _write_tsv(checklists_dir / 'approved_items.tsv', approved_records)

    (checklists_dir / 'review_items.json').write_text(
        json.dumps(review_records, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    _write_tsv(checklists_dir / 'review_items.tsv', review_records)

    summary: dict[str, object] = {
        'version': mf.version,
        'total_audited': len(mf.all_keys),
        'stage1_exported_count': len(entries),
        'stage0_review_count': len(reviews),
        'locked_count': len(mf.locked),
        'hold_count': len(mf.held),
        'review_checklist_count': len(review_records),
        'include_locked_unreachable': include_locked_unreachable,
        'candidate_json': str(candidate_json),
    }
    (checklists_dir / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    return candidate_json, entries, review_records, summary


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--terms', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        candidate_json, entries, review_records, summary = export_navigation_reuse(
            stock_path=args.stock,
            base_dir=args.base,
            output=args.output,
            inventory_path=args.inventory,
            terms_dir=args.terms,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(
        f'已导出 stage:1 新键 {len(entries)} 条至 {candidate_json}，'
        f'stage:0 复审空译 {summary["stage0_review_count"]} 条，'
        f'含锁定项的清单 {len(review_records)} 条'
    )


if __name__ == '__main__':
    main()
