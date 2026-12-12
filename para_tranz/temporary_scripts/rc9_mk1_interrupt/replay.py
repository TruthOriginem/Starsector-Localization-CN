"""Idempotent isolated two-key replay for mk1_wreckDetails$text and D$options."""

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
    INTERRUPT_C_OPT_KEY,
    INTERRUPT_D_OPT_KEY,
    MK1_WRECK_KEY,
    WRITE_TARGET_KEYS,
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
    """Replay mk1_wreckDetails$text and D$options onto base."""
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
    require(
        INTERRUPT_C_OPT_KEY in receipt_set,
        f'基底缺少同源前置回执：{INTERRUPT_C_OPT_KEY[2]}',
    )
    for key in WRITE_TARGET_KEYS:
        require(key not in receipt_set, f'基底已包含目标回执：{key[2]}')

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
        verify_overlay(inventory, stock_table, base_table, receipt_set)
    else:
        inventory = None
        closures = None
        base_res = None

    wreck_item, opt_item = approvals()

    step1_raw, edits1, already1 = apply_batch(
        base_raw, stock_raw, [wreck_item], column='text'
    )
    require(
        len(edits1) == 1 and not already1,
        f'{wreck_item.key} 在基底并非待写英文原值',
    )
    patched_raw, edits2, already2 = apply_batch(
        step1_raw, stock_raw, [opt_item], column='options'
    )
    require(
        len(edits2) == 1 and not already2,
        f'{opt_item.key} 在基底并非待写英文原值',
    )

    again1, re_edits1, re_already1 = apply_batch(
        patched_raw, stock_raw, [wreck_item], column='text'
    )
    again2, re_edits2, re_already2 = apply_batch(
        again1, stock_raw, [opt_item], column='options'
    )
    require(
        again2 == patched_raw
        and not re_edits1
        and not re_edits2
        and re_already1 == [wreck_item.key]
        and re_already2 == [opt_item.key],
        '两键重放不幂等',
    )

    rev_opt = Approval(
        key=opt_item.key,
        rule_id=opt_item.rule_id,
        source=opt_item.translation,
        translation=opt_item.source,
    )
    rev_wreck = Approval(
        key=wreck_item.key,
        rule_id=wreck_item.rule_id,
        source=wreck_item.translation,
        translation=wreck_item.source,
    )
    rev1_raw, rev_e1, rev_a1 = apply_batch(
        patched_raw, patched_raw, [rev_opt], column='options'
    )
    restored_raw, rev_e2, rev_a2 = apply_batch(
        rev1_raw, rev1_raw, [rev_wreck], column='text'
    )
    require(
        restored_raw == base_raw
        and len(rev_e1) == 1
        and len(rev_e2) == 1
        and not rev_a1
        and not rev_a2,
        '逆向切片无法逐字节还原基底',
    )

    added_entries = [
        ['csv', RULES, item.key, 'verified_write'] for item in (wreck_item, opt_item)
    ]
    new_receipts = receipt_set | set(WRITE_TARGET_KEYS)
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
        verify_overlay(inventory, stock_table, patched_table, new_receipts)
        after_res = reconcile(inventory, new_receipts, RELOCATED, closures, EXTENDED)
        before_counts = Counter(r.status for r in base_res.values())
        after_counts = Counter(r.status for r in after_res.values())
        require(
            after_counts['verified_write'] == before_counts['verified_write'] + 1
            and after_counts['pending'] == before_counts['pending'] - 1
            and after_counts.keys() == before_counts.keys()
            and all(
                after_counts[k] == before_counts[k]
                for k in before_counts
                if k not in ('verified_write', 'pending')
            ),
            f'对账处置总数变化不符合 +1 verified_write / -1 pending：'
            f'{before_counts} -> {after_counts}',
        )
        changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
        require(
            changed_keys == [MK1_WRECK_KEY, INTERRUPT_C_OPT_KEY],
            f'对账结果仅允许更新 #12762 与 #12921，实际变化：{changed_keys}',
        )
        require(
            after_res[MK1_WRECK_KEY].status == 'verified_write'
            and after_res[MK1_WRECK_KEY].target == MK1_WRECK_KEY
            and after_res[MK1_WRECK_KEY].additional_targets == ()
            and after_res[INTERRUPT_C_OPT_KEY].status == 'verified_write'
            and after_res[INTERRUPT_C_OPT_KEY].target == INTERRUPT_C_OPT_KEY
            and after_res[INTERRUPT_C_OPT_KEY].additional_targets
            == (INTERRUPT_D_OPT_KEY,),
            '写入与扩展目标对账结果异常',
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
