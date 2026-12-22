"""Idempotent isolated two-key replay for Reynard Hannan join-rejection options."""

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
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import (
    INDEX_DEV_OPTIONS,
    INDEX_NO_OPTIONS,
    OLD_DEV_OPT_KEY,
    OLD_NO_OPT_KEY,
    TARGET_KEYS,
    Key,
    approvals,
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
    """Replay only the two qualified Reynard Hannan join-no option cells onto base."""
    base, stock_path, output = base.resolve(), stock_path.resolve(), output.resolve()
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
    for key in (*TARGET_KEYS, OLD_NO_OPT_KEY, OLD_DEV_OPT_KEY):
        require(key not in receipt_set, f'基底已包含目标或旧键回执：{key[2]}')

    stock_raw = read_rules_file(stock_path)
    base_raw = read_rules_file(base_rules_path)
    orig_raw = read_rules_file(REPO / 'original' / RULES)
    loc_raw = read_rules_file(REPO / 'localization' / RULES)

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    orig_table = rule_rows(orig_raw)
    loc_table = rule_rows(loc_raw)

    core_dir = stock_path.parents[2] if len(stock_path.parents) >= 3 else None
    verify_legacy_sources(orig_table, loc_table, stock_table, core_dir=core_dir)
    verify_rule_receipts(stock_table, base_table, receipt_set)

    if inventory_path is not None:
        inventory = read_inventory(inventory_path)
        closures = known_closures()
        base_res = reconcile(inventory, receipt_set, RELOCATED, closures, EXTENDED)
        verify_overlay(
            inventory, stock_table, base_table, receipt_set, core_dir=core_dir
        )
    else:
        inventory = None
        closures = None
        base_res = None

    batch = approvals()
    patched_raw, edits, already = apply_batch(
        base_raw, stock_raw, batch, column='options'
    )
    require(
        len(edits) == len(batch) and not already,
        f'基底目标单元格并非 {len(batch)} 项待写英文原值',
    )

    again_raw, edits2, already2 = apply_batch(
        patched_raw, stock_raw, batch, column='options'
    )
    require(
        again_raw == patched_raw
        and not edits2
        and already2 == [item.key for item in batch],
        '两键重放不幂等',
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
        patched_raw, patched_raw, reverse, column='options'
    )
    require(
        restored_raw == base_raw and len(rev_edits) == len(batch) and not rev_already,
        '逆向切片无法逐字节还原基底',
    )

    added_entries = [['csv', RULES, item.key, 'verified_write'] for item in batch]
    new_receipts = receipt_set | set(TARGET_KEYS)
    patched_table = rule_rows(patched_raw)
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

    if inventory is not None and closures is not None and base_res is not None:
        verify_overlay(
            inventory, stock_table, patched_table, new_receipts, core_dir=core_dir
        )
        after_res = reconcile(inventory, new_receipts, RELOCATED, closures, EXTENDED)
        before_counts = Counter(r.status for r in base_res.values())
        after_counts = Counter(r.status for r in after_res.values())
        require(
            after_counts['verified_write'] == before_counts['verified_write'] + 2
            and after_counts['pending'] == before_counts['pending'] - 2
            and after_counts.keys() == before_counts.keys()
            and all(
                after_counts[k] == before_counts[k]
                for k in before_counts
                if k not in ('verified_write', 'pending')
            ),
            f'对账处置总数变化不符合 +2 verified_write / -2 pending：'
            f'{before_counts} -> {after_counts}',
        )
        changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
        require(
            changed_keys == [OLD_NO_OPT_KEY, OLD_DEV_OPT_KEY],
            f'对账结果仅允许更新两项旧键，实际变化：{changed_keys}',
        )
        require(
            after_res[OLD_NO_OPT_KEY].status == 'verified_write'
            and after_res[OLD_NO_OPT_KEY].target == TARGET_KEYS[0]
            and after_res[OLD_NO_OPT_KEY].additional_targets == ()
            and after_res[OLD_DEV_OPT_KEY].status == 'verified_write'
            and after_res[OLD_DEV_OPT_KEY].target == TARGET_KEYS[1]
            and after_res[OLD_DEV_OPT_KEY].additional_targets == (),
            '迁位目标对账结果异常',
        )
        keys_ordered = list(inventory)
        require(
            keys_ordered[INDEX_NO_OPTIONS] == OLD_NO_OPT_KEY
            and keys_ordered[INDEX_DEV_OPTIONS] == OLD_DEV_OPT_KEY,
            '盘点索引与 Reynard 选项旧键不匹配',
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
