"""Isolated CsvFile & splice replay for the 104 approved RC9 navigation reuses."""

from __future__ import annotations

import argparse
import csv
import io
import json
import shutil
from collections.abc import Sequence
from pathlib import Path

from para_tranz.config import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    ReviewRequired,
    Site,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_rules_display_batch.patcher import (
    format_rule_cell,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import diff_sites
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    Change,
    read_rules_file,
)
from para_tranz.utils.mapping import CsvMapItem
from para_tranz.utils.util import String

from .export import (
    RULES_JSON_REL,
    _load_existing_term_keys,
    build_review_checklist,
    build_review_strings,
    build_stage1_strings,
    ensure_safe_temp_output,
)
from .guards import (
    CONTROL_FIELDS,
    approvals,
    load_manifest,
    require,
    verify_overlay,
)

OPTIONS_ITEM = CsvMapItem('csv', RULES, 'id', ['options'])


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def _apply_options_batch(
    baseline_raw: str,
    stock_raw: str,
    batch: list[Approval],
    *,
    allow_already_applied: bool = False,
) -> tuple[str, list[Change], list[str]]:
    """Splice the approved $options cells while keeping all other cells byte-intact."""
    base_rows = rule_rows(baseline_raw)
    stock_rows = rule_rows(stock_raw)
    base_sites = csv_sites(baseline_raw, RULES, OPTIONS_ITEM)

    edits: list[tuple[Site, str]] = []
    changes: list[Change] = []
    already_applied: list[str] = []
    expected_options: dict[str, str] = {}

    for item in batch:
        site = base_sites.get(item.key)
        base_row = base_rows.get(item.rule_id)
        stock_row = stock_rows.get(item.rule_id)
        require(
            site is not None and base_row is not None and stock_row is not None,
            f'{item.key}: 基底或原版缺少规则或定位',
        )
        assert site is not None and base_row is not None and stock_row is not None
        for ctrl in CONTROL_FIELDS:
            require(
                base_row[ctrl] == stock_row[ctrl],
                f'{item.key}: 控制字段 {ctrl} 偏离 RC9 原版',
            )
        current = normalize(site.value)
        require(current == base_row['options'], f'{item.key}: CSV 字段定位结果不一致')
        if current == item.translation:
            require(allow_already_applied, f'{item.key}: 基底目标格已被占用')
            already_applied.append(item.key)
            expected_options[item.rule_id] = item.translation
            continue
        require(
            current == stock_row['options'] == item.source,
            f'{item.key}: 基底目标单元格并非待写 RC9 原文',
        )
        token = baseline_raw[site.start : site.end]
        replacement = format_rule_cell(
            token, site.value, item.translation, allow_line_count_change=False
        )
        edits.append((site, replacement))
        changes.append(Change(item.key, token, replacement))
        expected_options[item.rule_id] = item.translation

    patched = splice(baseline_raw, edits)
    patched_rows = rule_rows(patched)
    require(list(base_rows) == list(patched_rows), '写入后规则 ID 或顺序发生变化')
    for rid, before_row in base_rows.items():
        expected_row = dict(before_row)
        if rid in expected_options:
            expected_row['options'] = expected_options[rid]
        require(patched_rows[rid] == expected_row, f'{rid}: 写入偏离预期字段')

    if changes:
        patched_sites = csv_sites(patched, RULES, OPTIONS_ITEM)
        require(patched_sites.keys() == base_sites.keys(), '写入后 CSV 字段键集合变化')
        reverse_edits = [(patched_sites[c.key], c.before) for c in changes]
        require(
            splice(patched, reverse_edits) == baseline_raw,
            '逆向切片无法逐字节还原基底',
        )

    before_records = list(csv.reader(io.StringIO(baseline_raw, newline='')))
    after_records = list(csv.reader(io.StringIO(patched, newline='')))
    require(
        [len(r) for r in before_records] == [len(r) for r in after_records],
        '写入改变了 CSV 行列结构',
    )
    diff_cells = sum(
        a != b
        for u, v in zip(before_records, after_records, strict=True)
        for a, b in zip(u, v, strict=True)
    )
    require(
        diff_cells == len(changes),
        f'期望恰好 {len(changes)} 个 CSV 单元格变更，实际 {diff_cells}',
    )
    return patched, changes, already_applied


def _extract_subset_csv(source: Path, dest: Path, rule_ids: set[str]) -> None:
    """Extract header + specified rule rows from a rules.csv file."""
    with source.open('r', encoding='utf-8', errors='surrogateescape', newline='') as f:
        rows = list(csv.reader(f))
    require(bool(rows), f'CSV 为空: {source}')
    header = rows[0]
    id_idx = header.index('id')
    selected = [header] + [
        r for r in rows[1:] if len(r) > id_idx and r[id_idx] in rule_ids
    ]
    with dest.open('w', encoding='utf-8', newline='') as out:
        csv.writer(out, lineterminator='\r\n').writerows(selected)


def _run_csvfile_roundtrip(
    *,
    stock_csv: Path,
    base_csv: Path,
    cand_csv: Path,
    stage1_strings: list[String],
    work_dir: Path,
) -> dict[str, object]:
    """Run isolated CsvFile update_strings/save_file roundtrip and negative checks."""
    mf = load_manifest()
    subset_ids = (
        {e.rule_id for e in mf.approved}
        | {e.donor_rule_id for e in mf.approved}
        | {e.rule_id for e in mf.non_approved}
    )

    work_dir.mkdir(parents=True, exist_ok=True)
    sub_stock = work_dir / 'sub_stock.csv'
    sub_rt = work_dir / 'sub_rt.csv'
    _extract_subset_csv(stock_csv, sub_stock, subset_ids)
    _extract_subset_csv(base_csv, sub_rt, subset_ids)

    applicable = [
        String(
            key=s.key,
            original=s.original,
            translation=s.translation,
            stage=s.stage,
            context=f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：rules.csv',
        )
        for s in [*stage1_strings, *build_review_strings(stock_csv, mf)]
    ]

    loader = CsvFile(
        Path(RULES),
        'id',
        {'options', 'text', 'script'},
        original_path=sub_stock,
        translation_path=sub_rt,
    )
    before = {k: dict(row) for k, row in loader.translation_id_data.items()}
    loader.update_strings(applicable)
    loader.save_file()
    first_bytes = sub_rt.read_bytes()

    loader_again = CsvFile(
        Path(RULES),
        'id',
        {'options', 'text', 'script'},
        original_path=sub_stock,
        translation_path=sub_rt,
    )
    loader_again.update_strings(applicable)
    loader_again.save_file()
    second_bytes = sub_rt.read_bytes()
    require(first_bytes == second_bytes, 'CsvFile 隔离写入不满足幂等性')

    reloaded = CsvFile(
        Path(RULES),
        'id',
        {'options', 'text', 'script'},
        original_path=sub_stock,
        translation_path=sub_rt,
    )
    for entry in mf.approved:
        before[(entry.rule_id,)]['options'] = entry.expected_translation
    require(reloaded.translation_id_data == before, '复审空译或非目标字段发生漂移')
    for entry in mf.approved:
        actual = reloaded.translation_id_data[(entry.rule_id,)]['options']
        require(
            actual == entry.expected_translation,
            f'{entry.key}: CsvFile 子集往返回读不一致',
        )
    for hold_entry in mf.non_approved:
        actual = reloaded.translation_id_data[(hold_entry.rule_id,)]['options']
        require(
            actual == hold_entry.expected_source,
            f'{hold_entry.key}: CsvFile 子集留审/锁定项发生改动',
        )

    # Full candidate CsvFile readback
    full_readback = CsvFile(
        Path(RULES),
        'id',
        {'options'},
        original_path=stock_csv,
        translation_path=cand_csv,
    )
    require(
        len(full_readback.original_id_data) == len(full_readback.translation_id_data),
        '全量候选 CsvFile 有效规则数量不一致',
    )
    for entry in mf.approved:
        actual = full_readback.translation_id_data[(entry.rule_id,)]['options']
        require(
            actual == entry.expected_translation,
            f'{entry.key}: 全量候选 CsvFile 回读不一致',
        )
    for hold_entry in mf.non_approved:
        actual = full_readback.translation_id_data[(hold_entry.rule_id,)]['options']
        require(
            actual == hold_entry.expected_source,
            f'{hold_entry.key}: 全量候选 CsvFile 留审/锁定项偏离原版',
        )

    # Negative controls on CsvFile.validate_before_save
    sample = mf.approved[0]
    neg_id_csv = work_dir / 'neg_bad_option_id.csv'
    shutil.copyfile(sub_rt, neg_id_csv)
    neg_id_loader = CsvFile(
        Path(RULES),
        'id',
        {'options', 'text', 'script'},
        original_path=sub_stock,
        translation_path=neg_id_csv,
    )
    neg_id_loader.update_strings(
        [
            String(
                key=sample.key,
                original=sample.expected_source,
                translation=sample.expected_translation.replace(
                    sample.line_mappings[0].option_id,
                    sample.line_mappings[0].option_id + '_tampered',
                    1,
                ),
                stage=1,
                context=f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：rules.csv',
            )
        ]
    )
    rejected_id = False
    try:
        neg_id_loader.save_file()
    except ValueError:
        rejected_id = True
    require(rejected_id, '负控失败：CsvFile 未拦截选项 ID 篡改')

    neg_quote_csv = work_dir / 'neg_curly_quote.csv'
    shutil.copyfile(sub_rt, neg_quote_csv)
    neg_quote_loader = CsvFile(
        Path(RULES),
        'id',
        {'options', 'text', 'script'},
        original_path=sub_stock,
        translation_path=neg_quote_csv,
    )
    neg_quote_loader.update_strings(
        [
            String(
                key=sample.key,
                original=sample.expected_source,
                translation=(
                    f'{sample.line_mappings[0].priority}'
                    f'{sample.line_mappings[0].option_id}:“非法中文弯引号”'
                ),
                stage=1,
                context=f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：rules.csv',
            )
        ]
    )
    rejected_quote = False
    try:
        neg_quote_loader.save_file()
    except ValueError:
        rejected_quote = True
    require(rejected_quote, '负控失败：CsvFile 未拦截中文弯引号')

    return {
        'subset_rule_count': len(subset_ids),
        'csvfile_idempotent': first_bytes == second_bytes,
        'full_readback_rules': len(full_readback.translation_id_data),
        'negative_option_id_rejected': rejected_id,
        'negative_curly_quote_rejected': rejected_quote,
    }


def replay(
    base: Path,
    stock_path: Path,
    output: Path,
    *,
    inventory_path: Path,
    terms_dir: Path | None = None,
) -> Path:
    """Replay the 104 approved navigation options onto an isolated TEMP copy."""
    base = base.resolve(strict=True)
    stock_path = stock_path.resolve(strict=True)
    inventory_path = inventory_path.resolve(strict=True)
    protected = [base, stock_path, inventory_path]
    if terms_dir is not None:
        terms_dir = terms_dir.resolve(strict=True)
        protected.append(terms_dir)
    output = ensure_safe_temp_output(output, *protected)

    base_rules_path = base / 'overlay' / RULES
    require(base_rules_path.is_file(), f'基底缺少 {RULES}')
    require((base / 'verified-mapped.json').is_file(), '基底缺少 verified-mapped.json')
    require((base / 'changes.json').is_file(), '基底缺少 changes.json')

    old_ledger, _ = read_base(base, expected_counts=None)
    receipt_set = {(kind, path, key) for kind, path, key, _ in old_ledger}

    stock_raw = read_rules_file(stock_path)
    base_raw = read_rules_file(base_rules_path)
    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)

    verify_rule_receipts(stock_table, base_table, receipt_set)
    inventory = read_inventory(inventory_path)
    closures = known_closures()
    base_res = reconcile(inventory, receipt_set, RELOCATED, closures, EXTENDED)
    existing_keys = _load_existing_term_keys(terms_dir)

    mf = load_manifest()
    base_active = verify_overlay(
        inventory,
        stock_table,
        base_table,
        receipt_set,
        existing_term_keys=existing_keys,
        manifest=mf,
    )
    require(not base_active, '基底不应已应用本批 104 项新导航复用')

    batch = approvals(
        stock_table,
        base_table,
        receipt_set,
        inventory=inventory,
        existing_term_keys=existing_keys,
        manifest=mf,
    )
    stage1_strings = build_stage1_strings(
        stock_path,
        overlay_path=base_rules_path,
        receipts=receipt_set,
        inventory_path=inventory_path,
        existing_term_keys=existing_keys,
        manifest=mf,
    )
    review_records = build_review_checklist(
        stock_path, include_locked_unreachable=True, manifest=mf
    )

    patched_raw, edits, already = _apply_options_batch(base_raw, stock_raw, batch)
    require(
        len(edits) == len(batch) and not already,
        f'基底目标单元格并非 {len(batch)} 项待写英文原值',
    )
    again_raw, edits2, already2 = _apply_options_batch(
        patched_raw, stock_raw, batch, allow_already_applied=True
    )
    require(
        again_raw == patched_raw
        and not edits2
        and already2 == [item.key for item in batch],
        '104 格重放不幂等',
    )

    patched_table = rule_rows(patched_raw)
    base_cand_sites = diff_sites(base_table, patched_table)
    expected_sites = sorted((e.rule_id, 'options') for e in mf.approved)
    require(
        sorted(base_cand_sites) == expected_sites,
        f'基底到候选差量应为 {len(expected_sites)} 处 $options，'
        f'实际 {len(base_cand_sites)} 处',
    )

    base_overlay = base / 'overlay'
    base_files = _files_in(base_overlay)

    output.mkdir(parents=True, exist_ok=False)
    candidate = output / 'candidate'
    cand_overlay = candidate / 'overlay'
    shutil.copytree(base_overlay, cand_overlay)
    cand_rules_path = cand_overlay / RULES
    cand_rules_path.write_bytes(patched_raw.encode('utf-8', 'surrogateescape'))

    after_files = _files_in(cand_overlay)
    changed_files = {
        rel
        for rel in base_files
        if base_files[rel].read_bytes() != after_files[rel].read_bytes()
    }
    require(
        base_files.keys() == after_files.keys() and changed_files == {RULES},
        f'隔离覆盖层仅允许修改 {RULES}，实际改动: {sorted(changed_files)}',
    )

    # Keep main-table receipts and changes completely untouched.
    shutil.copyfile(base / 'verified-mapped.json', candidate / 'verified-mapped.json')
    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')

    cand_active = verify_overlay(
        inventory,
        stock_table,
        patched_table,
        receipt_set,
        base_overlay=base_table,
        existing_term_keys=existing_keys,
        manifest=mf,
    )
    require(cand_active, '候选层校验后未激活本批 104 项新导航复用')

    persisted, _ = read_base(candidate, expected_counts=None)
    require(persisted == old_ledger, '主表回执被改变')
    after_res = reconcile(
        inventory,
        {(k, p, key) for k, p, key, _ in persisted},
        RELOCATED,
        closures,
        EXTENDED,
    )
    require(after_res == base_res, '主表审计对账处置结果不得发生变化')

    csvfile_report = _run_csvfile_roundtrip(
        stock_csv=stock_path,
        base_csv=base_rules_path,
        cand_csv=cand_rules_path,
        stage1_strings=stage1_strings,
        work_dir=output / 'csvfile_roundtrip',
    )

    stage1_json = output / 'paratranz_candidates' / RULES_JSON_REL
    CsvFile.write_json_strings(stage1_json, stage1_strings)
    require(
        CsvFile.read_json_strings(stage1_json) == stage1_strings,
        'stage:1 词条 JSON 回读不一致',
    )

    (output / 'review_items.json').write_text(
        json.dumps(review_records, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (output / 'navigation_reuse_result.json').write_text(
        json.dumps(
            {
                'approved_count': len(mf.approved),
                'locked_count': len(mf.locked),
                'hold_count': len(mf.held),
                'stage1_json': str(stage1_json),
                'candidate_dir': str(candidate),
                'receipts_preserved': len(receipt_set),
                'csvfile_roundtrip': csvfile_report,
            },
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )
    return candidate


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--terms', type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        candidate = replay(
            args.base,
            args.stock,
            args.output,
            inventory_path=args.inventory,
            terms_dir=args.terms,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(candidate)


if __name__ == '__main__':
    main()
