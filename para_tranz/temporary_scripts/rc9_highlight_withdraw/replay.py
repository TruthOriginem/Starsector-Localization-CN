"""Idempotent reversible isolated withdrawal for 3 highlight-regression $text."""

from __future__ import annotations

import argparse
import csv
import io
import json
import shutil
import stat
import tempfile
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Resolution,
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
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    diff_sites,
    files_in,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Change,
    read_rules_file,
)
from para_tranz.utils.mapping import CsvMapItem

from .guards import (
    CONTROL_FIELDS,
    EXPECTED_SITES,
    SPECS,
    TARGET_KEY_SET,
    TARGET_KEYS,
    Key,
    require,
    verify_overlay,
    verify_terms_draft_clean,
)

REPO = Path(__file__).resolve().parents[3]
TEXT_ITEM = CsvMapItem('csv', RULES, 'id', ['text'])


def _assert_safe_output(output: Path, *protected: Path) -> None:
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    for target in (REPO, *protected):
        t_res = target.resolve()
        require(
            output != t_res
            and not output.is_relative_to(t_res)
            and not t_res.is_relative_to(output),
            f'输出目录不能与受保护路径重叠：{output} vs {t_res}',
        )


def _splice_text_cells(
    source_raw: str,
    stock_raw: str,
    replacements: Mapping[str, str],
    *,
    expected_current: Mapping[str, str],
    allow_noop: bool = False,
) -> tuple[str, list[Change], list[str]]:
    """Splice target $text cells with byte-level reversibility and CSV checks."""
    src_rows = rule_rows(source_raw)
    stock_rows = rule_rows(stock_raw)
    src_sites = csv_sites(source_raw, RULES, TEXT_ITEM)

    edits: list[tuple[Site, str]] = []
    changes: list[Change] = []
    already_done: list[str] = []
    expected_texts: dict[str, str] = {}

    for spec in SPECS:
        rid = spec.rule_id
        key = spec.key_str
        site = src_sites.get(key)
        src_row = src_rows.get(rid)
        stock_row = stock_rows.get(rid)
        require(
            site is not None and src_row is not None and stock_row is not None,
            f'{key}: 基底或原版缺少规则或定位',
        )
        assert site is not None and src_row is not None and stock_row is not None
        for ctrl in CONTROL_FIELDS:
            require(
                src_row[ctrl] == stock_row[ctrl],
                f'{key}: 控制字段 {ctrl} 偏离 RC9 原版',
            )
        current = normalize(site.value)
        require(current == src_row['text'], f'{key}: CSV 字段定位结果不一致')
        target_val = replacements[rid]
        if current == target_val:
            require(allow_noop, f'{key}: 目标单元格已处于目标状态')
            already_done.append(key)
            expected_texts[rid] = target_val
            continue
        require(
            current == expected_current[rid],
            f'{key}: 单元格当前值与预期基准不符',
        )
        token = source_raw[site.start : site.end]
        replacement = format_rule_cell(
            token, site.value, target_val, allow_line_count_change=True
        )
        edits.append((site, replacement))
        changes.append(Change(key, token, replacement))
        expected_texts[rid] = target_val

    patched = splice(source_raw, edits)
    patched_rows = rule_rows(patched)
    require(list(src_rows) == list(patched_rows), '切片后规则 ID 或顺序发生变化')
    for rid, before_row in src_rows.items():
        expected_row = dict(before_row)
        if rid in expected_texts:
            expected_row['text'] = expected_texts[rid]
        require(patched_rows[rid] == expected_row, f'{rid}: 切片偏离预期字段')

    if changes:
        patched_sites = csv_sites(patched, RULES, TEXT_ITEM)
        require(patched_sites.keys() == src_sites.keys(), '切片后 CSV 字段键集合变化')
        reverse_edits = [(patched_sites[c.key], c.before) for c in changes]
        require(
            splice(patched, reverse_edits) == source_raw,
            '逆向切片无法逐字节还原输入 CSV',
        )

    before_records = list(csv.reader(io.StringIO(source_raw, newline='')))
    after_records = list(csv.reader(io.StringIO(patched, newline='')))
    require(
        [len(r) for r in before_records] == [len(r) for r in after_records],
        '切片改变了 CSV 行列结构',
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
    return patched, changes, already_done


def withdraw_rules_csv(
    baseline_raw: str,
    stock_raw: str,
    expected_legacy: Mapping[str, str],
    *,
    allow_already_withdrawn: bool = False,
) -> tuple[str, list[Change], list[str]]:
    """Withdraw the 3 target $text cells back to RC9 stock English."""
    stock_rows = rule_rows(stock_raw)
    replacements = {spec.rule_id: stock_rows[spec.rule_id]['text'] for spec in SPECS}
    return _splice_text_cells(
        baseline_raw,
        stock_raw,
        replacements,
        expected_current=expected_legacy,
        allow_noop=allow_already_withdrawn,
    )


def restore_rules_csv(
    withdrawn_raw: str,
    stock_raw: str,
    legacy_translations: Mapping[str, str],
) -> tuple[str, list[Change], list[str]]:
    """Re-apply the 3 legacy $text translations from a withdrawn rules.csv."""
    stock_rows = rule_rows(stock_raw)
    expected_stock = {spec.rule_id: stock_rows[spec.rule_id]['text'] for spec in SPECS}
    return _splice_text_cells(
        withdrawn_raw,
        stock_raw,
        legacy_translations,
        expected_current=expected_stock,
        allow_noop=False,
    )


def _write_overlay_delta(
    base_dir: Path,
    candidate_dir: Path,
    patched_raw: str,
) -> None:
    base_overlay = base_dir / 'overlay'
    base_files = files_in(base_overlay)
    cand_overlay = candidate_dir / 'overlay'
    shutil.copytree(base_overlay, cand_overlay)
    target_csv = cand_overlay / RULES
    target_csv.chmod(stat.S_IWRITE | stat.S_IREAD)
    target_csv.write_bytes(patched_raw.encode('utf-8', 'surrogateescape'))
    after_files = files_in(cand_overlay)
    changed_files = {
        rel
        for rel in base_files
        if base_files[rel].read_bytes() != after_files[rel].read_bytes()
    }
    require(
        base_files.keys() == after_files.keys() and changed_files == {RULES},
        f'隔离覆盖层仅允许修改 {RULES}，实际改动：{sorted(changed_files)}',
    )


def replay(
    base: Path,
    stock_path: Path,
    output: Path,
    *,
    inventory_path: Path,
    terms_dir: Path | None = None,
    original_path: Path | None = None,
    localization_path: Path | None = None,
) -> Path:
    """Withdraw the 3 target $text cells and receipts from any successor base."""
    base, stock_path, output, inventory_path = (
        base.resolve(),
        stock_path.resolve(),
        output.resolve(),
        inventory_path.resolve(),
    )
    protected = [base, stock_path, inventory_path]
    if terms_dir is not None:
        terms_dir = terms_dir.resolve()
        protected.append(terms_dir)
    _assert_safe_output(output, *protected)

    require(stock_path.is_file(), f'找不到 RC9 原版 rules.csv：{stock_path}')
    require(inventory_path.is_file(), f'找不到盘点文件：{inventory_path}')
    if terms_dir is not None:
        verify_terms_draft_clean(terms_dir)

    base_rules_path = base / 'overlay' / RULES
    require(base_rules_path.is_file(), f'基底缺少 {RULES}')
    require((base / 'verified-mapped.json').is_file(), '基底缺少 verified-mapped.json')

    old_ledger, _ = read_base(base, expected_counts=None)
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    receipt_set = set(old_keys)
    for key in TARGET_KEYS:
        require(key in receipt_set, f'基底缺少待撤回目标回执：{key[2]}')

    new_ledger = [
        row for row in old_ledger if (row[0], row[1], row[2]) not in TARGET_KEY_SET
    ]
    require(len(old_ledger) - len(new_ledger) == 3, '撤回回执数量偏离 3')
    new_receipts = {(row[0], row[1], row[2]) for row in new_ledger}

    orig_path = (original_path or (REPO / 'original' / RULES)).resolve()
    loc_path = (localization_path or (REPO / 'localization' / RULES)).resolve()
    stock_raw = read_rules_file(stock_path)
    base_raw = read_rules_file(base_rules_path)
    orig_raw = read_rules_file(orig_path)
    loc_raw = read_rules_file(loc_path)

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    orig_table = rule_rows(orig_raw)
    loc_table = rule_rows(loc_raw)

    verify_rule_receipts(stock_table, base_table, receipt_set)
    inventory = read_inventory(inventory_path)
    closures = known_closures()
    base_res = reconcile(inventory, receipt_set, RELOCATED, closures, EXTENDED)
    base_withdrawn = verify_overlay(
        inventory,
        stock_table,
        base_table,
        receipt_set,
        original=orig_table,
        localization=loc_table,
        base_receipts=receipt_set,
    )
    require(not base_withdrawn, '基底已处于撤回状态')

    expected_legacy = {
        spec.rule_id: normalize(inventory[spec.canonical_key].translation)
        for spec in SPECS
    }
    patched_raw, edits, already = withdraw_rules_csv(
        base_raw, stock_raw, expected_legacy
    )
    require(len(edits) == 3 and not already, '基底目标 3 格并非待撤回旧译')

    # Idempotency check
    again_raw, edits2, already2 = withdraw_rules_csv(
        patched_raw, stock_raw, expected_legacy, allow_already_withdrawn=True
    )
    require(
        again_raw == patched_raw
        and not edits2
        and already2 == [spec.key_str for spec in SPECS],
        '3 格撤回重放不幂等',
    )

    # Full round-trip reversibility check (CSV + ledger)
    restored_raw, rev_edits, rev_already = restore_rules_csv(
        patched_raw, stock_raw, expected_legacy
    )
    require(
        restored_raw == base_raw and len(rev_edits) == 3 and not rev_already,
        '可逆还原未能逐字节复原基底 rules.csv',
    )

    patched_table = rule_rows(patched_raw)
    base_cand_sites = diff_sites(base_table, patched_table)
    require(
        base_cand_sites == list(EXPECTED_SITES),
        f'基底到候选仅允许修改精确目标差量 3 处，实际：{base_cand_sites}',
    )
    verify_rule_receipts(stock_table, patched_table, new_receipts)

    output.mkdir(parents=True)
    candidate = output / 'candidate'
    candidate.mkdir()
    _write_overlay_delta(base, candidate, patched_raw)
    if (base / 'changes.json').is_file():
        shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    withdrawn_entries = [
        ['csv', RULES, spec.key_str, 'withdrawn_to_pending'] for spec in SPECS
    ]
    (candidate / 'result.json').write_text(
        json.dumps(withdrawn_entries, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (candidate / 'verified-mapped.json').write_text(
        json.dumps(new_ledger, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )

    cand_withdrawn = verify_overlay(
        inventory,
        stock_table,
        patched_table,
        new_receipts,
        original=orig_table,
        localization=loc_table,
        base_overlay=base_table,
        base_receipts=receipt_set,
    )
    require(cand_withdrawn, '候选层校验后未处于已撤回状态')

    after_res = reconcile(inventory, new_receipts, RELOCATED, closures, EXTENDED)
    before_counts = Counter(r.status for r in base_res.values())
    after_counts = Counter(r.status for r in after_res.values())
    require(
        after_counts['verified_write'] == before_counts['verified_write'] - 3
        and after_counts['pending'] == before_counts['pending'] + 3
        and after_counts.keys() == before_counts.keys()
        and all(
            after_counts[k] == before_counts[k]
            for k in before_counts
            if k not in ('verified_write', 'pending')
        ),
        f'对账处置总数变化不符合 -3 verified_write / +3 pending：'
        f'{dict(before_counts)} -> {dict(after_counts)}',
    )
    changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果仅允许更新目标 3 键，实际变化：{changed_keys}',
    )
    for key in TARGET_KEYS:
        require(
            base_res[key] == Resolution('verified_write', key)
            and after_res[key] == Resolution('pending'),
            f'{key[2]}: 撤回后须回到 pending',
        )
    return candidate


def restore_candidate(
    candidate: Path,
    stock_path: Path,
    output: Path,
    *,
    inventory_path: Path,
    removed_ledger_entries: list[list[str]] | None = None,
) -> Path:
    """Restore a withdrawn candidate back to pre-withdrawal $text and receipts."""
    candidate, stock_path, output, inventory_path = (
        candidate.resolve(),
        stock_path.resolve(),
        output.resolve(),
        inventory_path.resolve(),
    )
    _assert_safe_output(output, candidate, stock_path, inventory_path)
    inventory = read_inventory(inventory_path)
    stock_raw = read_rules_file(stock_path)
    cand_raw = read_rules_file(candidate / 'overlay' / RULES)
    cand_ledger, _ = read_base(candidate, expected_counts=None)
    cand_receipts = {(row[0], row[1], row[2]) for row in cand_ledger}

    stock_table = rule_rows(stock_raw)
    cand_table = rule_rows(cand_raw)
    require(
        verify_overlay(inventory, stock_table, cand_table, cand_receipts),
        '待复原候选层并未处于 3 格已撤回状态',
    )

    legacy_translations = {
        spec.rule_id: normalize(inventory[spec.canonical_key].translation)
        for spec in SPECS
    }
    restored_raw, edits, _ = restore_rules_csv(cand_raw, stock_raw, legacy_translations)
    require(len(edits) == 3, '复原编辑数偏离 3')

    expected = [['csv', RULES, spec.key_str, 'verified_write'] for spec in SPECS]
    added = expected if removed_ledger_entries is None else removed_ledger_entries
    require(sorted(added) == sorted(expected), '复原回执必须恰好为撤回的三个正文键')
    restored_ledger = [*cand_ledger, *added]
    restored_receipts = {(row[0], row[1], row[2]) for row in restored_ledger}
    restored_table = rule_rows(restored_raw)
    verify_rule_receipts(stock_table, restored_table, restored_receipts)
    require(
        not verify_overlay(inventory, stock_table, restored_table, restored_receipts),
        '复原后未回到历史全旧状态',
    )

    output.mkdir(parents=True)
    restored_dir = output / 'restored'
    restored_dir.mkdir()
    _write_overlay_delta(candidate, restored_dir, restored_raw)
    if (candidate / 'changes.json').is_file():
        shutil.copyfile(candidate / 'changes.json', restored_dir / 'changes.json')
    (restored_dir / 'result.json').write_text(
        json.dumps(added, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (restored_dir / 'verified-mapped.json').write_text(
        json.dumps(restored_ledger, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    return restored_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--terms', type=Path, default=None)
    args = parser.parse_args()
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
