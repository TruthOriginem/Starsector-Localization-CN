"""Idempotent, reversible replay for the 10 reusable Imoinu cluster extensions."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED as BASE_EXTENDED,
)
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import (
    EXTENDED as IMOIINU_EXTENDED,
)
from .guards import (
    HELD_KEYS,
    SOURCE_KEYS,
    SPECS,
    TARGET_KEYS,
    Key,
    RuleField,
    approvals_by_column,
    require,
    verify_legacy_sources,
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
    inventory_path: Path | None = None,
) -> Path:
    """Replay the 10 approved Imoinu cluster targets onto base in a new TEMP dir."""
    base, stock_path, output = base.resolve(), stock_path.resolve(), output.resolve()
    if inventory_path is not None:
        inventory_path = inventory_path.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    require(
        not output.is_relative_to(base)
        and not base.is_relative_to(output)
        and not output.is_relative_to(REPO)
        and not stock_path.is_relative_to(output),
        '输出不能与仓库、基底或原版目录重叠',
    )
    require(stock_path.is_file(), f'找不到 RC9 原版 rules.csv：{stock_path}')
    base_rules_path = base / 'overlay' / RULES
    require(base_rules_path.is_file(), f'基底缺少 {RULES}')

    old_ledger = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    require(
        len(old_keys) == len(set(old_keys)),
        '基底 verified-mapped.json 存在重复回执',
    )
    receipt_set = set(old_keys)
    for spec in SPECS:
        require(
            spec.source_key in receipt_set,
            f'基底缺少旧键回执：{spec.source_key_str}',
        )
        require(
            spec.target_key not in receipt_set,
            f'基底已包含目标回执：{spec.target_key_str}',
        )
    require(
        not (receipt_set & set(HELD_KEYS)),
        '基底不得包含未批准暂挂项的写入回执',
    )

    stock_raw = read_rules_file(stock_path)
    base_raw = read_rules_file(base_rules_path)
    orig_raw = read_rules_file(REPO / 'original' / RULES)
    loc_raw = read_rules_file(REPO / 'localization' / RULES)

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    orig_table = rule_rows(orig_raw)
    loc_table = rule_rows(loc_raw)

    verify_legacy_sources(orig_table, loc_table, stock_table)
    verify_rule_receipts(stock_table, base_table, receipt_set)

    require(
        IMOIINU_EXTENDED.items() <= BASE_EXTENDED.items(), '共享审计缺少 Imoinu 扩展'
    )
    if inventory_path is not None:
        inventory = read_inventory(inventory_path)
        closures = known_closures()
        base_res = reconcile(inventory, receipt_set, RELOCATED, closures, BASE_EXTENDED)
        verify_overlay(inventory, stock_table, base_table, receipt_set)
    else:
        inventory = None
        closures = None
        base_res = None

    grouped = approvals_by_column()
    patched_raw = base_raw
    columns: tuple[RuleField, ...] = ('text', 'options')
    total_edits = 0
    for col in columns:
        batch = grouped[col]
        patched_raw, edits, already = apply_batch(
            patched_raw, stock_raw, batch, column=col
        )
        require(
            len(edits) == len(batch) and not already,
            f'基底 ${col} 目标单元格并非全部为待写英文原值',
        )
        total_edits += len(edits)
    require(total_edits == len(SPECS), '实际写入次数与 10 条扩展目标不符')

    # Idempotency check: second application produces zero edits.
    again_raw = patched_raw
    for col in columns:
        batch = grouped[col]
        again_raw, edits2, already2 = apply_batch(
            again_raw, stock_raw, batch, column=col
        )
        require(
            again_raw == patched_raw
            and not edits2
            and already2 == [item.key for item in batch],
            f'${col} 扩展目标重放不幂等',
        )

    # Reversibility check: inverse slice restores base_raw byte-for-byte.
    restored_raw = patched_raw
    for col in reversed(columns):
        reverse = [
            Approval(
                key=item.key,
                rule_id=item.rule_id,
                source=item.translation,
                translation=item.source,
            )
            for item in grouped[col]
        ]
        restored_raw, rev_edits, rev_already = apply_batch(
            restored_raw, restored_raw, reverse, column=col
        )
        require(
            len(rev_edits) == len(reverse) and not rev_already,
            f'${col} 逆向切片未命中预期编辑数',
        )
    require(restored_raw == base_raw, '逆向切片无法逐字节还原基底')

    added_entries = [
        ['csv', RULES, spec.target_key_str, 'verified_write'] for spec in SPECS
    ]
    new_receipts = receipt_set | set(TARGET_KEYS)
    patched_table = rule_rows(patched_raw)
    verify_rule_receipts(stock_table, patched_table, new_receipts)
    if inventory is not None and closures is not None and base_res is not None:
        verify_overlay(inventory, stock_table, patched_table, new_receipts)
        after_res = reconcile(
            inventory, new_receipts, RELOCATED, closures, BASE_EXTENDED
        )
        require(
            Counter(r.status for r in base_res.values())
            == Counter(r.status for r in after_res.values()),
            '增补扩展目标回执不得改变旧键处置总数（禁止双计旧键）',
        )
        changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
        require(
            set(changed_keys) == set(SOURCE_KEYS),
            f'对账结果仅允许更新 5 个源键，实际变化：{changed_keys}',
        )
        for src_key, expected_targets in IMOIINU_EXTENDED.items():
            res = after_res[src_key]
            require(
                res.status == 'verified_write'
                and res.target == src_key
                and res.additional_targets == expected_targets,
                f'源键 {src_key[2]} 对账结构异常：{res}',
            )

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
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--inventory', required=True, type=Path)
    args = parser.parse_args()
    try:
        candidate = replay(
            args.base, args.stock, args.output, inventory_path=args.inventory
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(candidate)


if __name__ == '__main__':
    main()
