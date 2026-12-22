"""Idempotent isolated 32-write / 6-hold replay for B6 text cells."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import diff_sites
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import (
    ALL_KEYS,
    APPROVED_SPECS,
    EXPECTED_SITES,
    HELD_KEYS,
    TARGET_KEYS,
    Key,
    approvals,
    held_reasons_payload,
    require,
    verify_b6_batch_scope,
    verify_overlay,
)

REPO = Path(__file__).resolve().parents[3]


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def replay(
    base: Path,
    stock_path: Path,
    output: Path,
    *,
    inventory_path: Path,
    batch_candidates_path: Path | None = None,
    original_path: Path | None = None,
    localization_path: Path | None = None,
) -> Path:
    """Replay the 32 qualified cells onto an arbitrary successor base in TEMP."""
    base, stock_path, output, inventory_path = (
        base.resolve(),
        stock_path.resolve(),
        output.resolve(),
        inventory_path.resolve(),
    )
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    require(
        not output.is_relative_to(base)
        and not base.is_relative_to(output)
        and not output.is_relative_to(REPO)
        and not stock_path.is_relative_to(output)
        and not inventory_path.is_relative_to(output),
        '输出不能与仓库、基底、盘点或原版目录重叠',
    )
    require(stock_path.is_file(), f'找不到 RC9 原版 rules.csv：{stock_path}')
    require(inventory_path.is_file(), f'找不到盘点文件：{inventory_path}')
    base_rules_path = base / 'overlay' / RULES
    require(base_rules_path.is_file(), f'基底缺少 {RULES}')
    require((base / 'verified-mapped.json').is_file(), '基底缺少 verified-mapped.json')
    require((base / 'changes.json').is_file(), '基底缺少 changes.json')

    old_ledger = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    require(
        len(old_keys) == len(set(old_keys)),
        '基底 verified-mapped.json 存在重复回执',
    )
    receipt_set = set(old_keys)
    for key in ALL_KEYS:
        require(key not in receipt_set, f'基底已包含目标或留审键回执：{key[2]}')

    if batch_candidates_path is not None:
        verify_b6_batch_scope(batch_candidates_path.resolve(), receipt_set)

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

    core_dir = stock_path.parents[2] if len(stock_path.parents) >= 3 else None
    batch = approvals(orig_table, loc_table, stock_table, core_dir=core_dir)
    require(
        len(batch) == len(APPROVED_SPECS),
        f'核准条目数量偏离 {len(APPROVED_SPECS)}',
    )

    verify_rule_receipts(stock_table, base_table, receipt_set)
    inventory = read_inventory(inventory_path)
    closures = known_closures()
    base_res = reconcile(inventory, receipt_set, RELOCATED, closures, EXTENDED)
    verify_overlay(
        inventory,
        stock_table,
        base_table,
        receipt_set,
        original=orig_table,
        localization=loc_table,
    )

    patched_raw, edits, already = apply_batch(base_raw, stock_raw, batch, column='text')
    require(
        len(edits) == len(batch) and not already,
        f'基底目标单元格并非 {len(batch)} 项待写英文原值',
    )

    again_raw, edits2, already2 = apply_batch(
        patched_raw, stock_raw, batch, column='text'
    )
    require(
        again_raw == patched_raw
        and not edits2
        and already2 == [item.key for item in batch],
        f'{len(batch)} 格重放不幂等',
    )

    reverse = [
        Approval(
            key=item.key,
            rule_id=item.rule_id,
            source=item.translation,
            translation=item.source,
        )
        for item in batch
    ]
    restored_raw, rev_edits, rev_already = apply_batch(
        patched_raw, patched_raw, reverse, column='text'
    )
    require(
        restored_raw == base_raw and len(rev_edits) == len(batch) and not rev_already,
        '逆向切片无法逐字节还原基底',
    )

    patched_table = rule_rows(patched_raw)
    base_cand_sites = diff_sites(base_table, patched_table)
    require(
        base_cand_sites == list(EXPECTED_SITES),
        '基底到候选仅允许修改精确目标差量 '
        f'{list(EXPECTED_SITES)}，实际：{base_cand_sites}',
    )

    added_entries = [['csv', RULES, item.key, 'verified_write'] for item in batch]
    new_receipts = receipt_set | set(TARGET_KEYS)
    verify_rule_receipts(stock_table, patched_table, new_receipts)

    base_overlay = base / 'overlay'
    base_files = _files_in(base_overlay)

    output.mkdir(parents=True)
    candidate = output / 'candidate'
    cand_overlay = candidate / 'overlay'
    shutil.copytree(base_overlay, cand_overlay)
    (cand_overlay / RULES).write_bytes(patched_raw.encode('utf-8', 'surrogateescape'))
    after_files = _files_in(cand_overlay)
    changed_files = {
        rel
        for rel in base_files
        if base_files[rel].read_bytes() != after_files[rel].read_bytes()
    }
    require(
        base_files.keys() == after_files.keys() and changed_files == {RULES},
        f'隔离覆盖层仅允许修改 {RULES}，实际改动：{sorted(changed_files)}',
    )

    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    (candidate / 'result.json').write_text(
        json.dumps(added_entries, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (candidate / 'verified-mapped.json').write_text(
        json.dumps([*old_ledger, *added_entries], ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (output / 'held-reasons.json').write_text(
        json.dumps(held_reasons_payload(), ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )

    verify_overlay(
        inventory,
        stock_table,
        patched_table,
        new_receipts,
        original=orig_table,
        localization=loc_table,
        base_overlay=base_table,
    )
    after_res = reconcile(inventory, new_receipts, RELOCATED, closures, EXTENDED)
    before_counts = Counter(r.status for r in base_res.values())
    after_counts = Counter(r.status for r in after_res.values())
    delta_n = len(batch)
    require(
        after_counts['verified_write'] == before_counts['verified_write'] + delta_n
        and after_counts['pending'] == before_counts['pending'] - delta_n
        and after_counts.keys() == before_counts.keys()
        and all(
            after_counts[k] == before_counts[k]
            for k in before_counts
            if k not in ('verified_write', 'pending')
        ),
        f'对账处置总数变化不符合 +{delta_n} verified_write / -{delta_n} pending：'
        f'{dict(before_counts)} -> {dict(after_counts)}',
    )
    changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果仅允许更新 {delta_n} 项已核准键，实际变化：{changed_keys}',
    )
    for key in HELD_KEYS:
        require(
            after_res[key].status == 'pending',
            f'留审键 {key[2]} 不得离开 pending 状态',
        )
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--batch-candidates', type=Path, default=None)
    args = parser.parse_args()
    try:
        candidate = replay(
            args.base,
            args.stock,
            args.output,
            inventory_path=args.inventory,
            batch_candidates_path=args.batch_candidates,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(candidate)


if __name__ == '__main__':
    main()
