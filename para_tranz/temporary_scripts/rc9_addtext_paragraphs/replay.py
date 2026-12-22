"""Isolated replay for the 51 approved B2 AddText paragraph script entries."""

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
    DEFAULT_STOCK,
    HELD_SPECS,
    Key,
    approvals,
    require,
    verify_inventory,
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
    """Replay the 51 approved AddText paragraph writes onto base in a new TEMP dir."""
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

    batch = approvals()
    batch_keys = {('csv', RULES, a.key) for a in batch}
    require(
        not (receipt_set & batch_keys),
        '基底已包含本批 AddText 正文段落回执',
    )
    for held in HELD_SPECS:
        require(
            held.key not in receipt_set,
            f'基底已意外包含留审回执：{held.key_str}',
        )

    stock_raw = read_rules_file(stock_path)
    base_raw = read_rules_file(base_rules_path)
    orig_raw = read_rules_file(REPO / 'original' / RULES)
    loc_raw = read_rules_file(REPO / 'localization' / RULES)

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    orig_table = rule_rows(orig_raw)
    loc_table = rule_rows(loc_raw)

    verify_legacy_sources(orig_table, loc_table, stock_table, batch=batch)
    verify_rule_receipts(stock_table, base_table, receipt_set)
    verify_overlay(stock_table, base_table, receipt_set, batch=batch)

    if inventory_path is not None:
        inventory = read_inventory(inventory_path)
        verify_inventory(inventory)
        closures = known_closures()
        base_res = reconcile(inventory, receipt_set, RELOCATED, closures, EXTENDED)
    else:
        inventory = None
        closures = None
        base_res = None

    patched_raw, edits, already = apply_batch(
        base_raw, stock_raw, batch, column='script'
    )
    require(
        len(edits) == len(batch) and not already,
        f'基底 $script 并非全部 {len(batch)} 项为待写英文原值',
    )

    again_raw, edits2, already2 = apply_batch(
        patched_raw, stock_raw, batch, column='script'
    )
    require(
        again_raw == patched_raw
        and not edits2
        and already2 == [item.key for item in batch],
        'AddText 正文段落批重放不幂等',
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
        patched_raw, patched_raw, reverse, column='script'
    )
    require(
        len(rev_edits) == len(reverse) and not rev_already and restored_raw == base_raw,
        '逆向切片无法逐字节还原基底',
    )

    added_entries = [['csv', RULES, item.key, 'verified_write'] for item in batch]
    new_receipts = receipt_set | batch_keys
    patched_table = rule_rows(patched_raw)
    verify_rule_receipts(stock_table, patched_table, new_receipts)
    verify_overlay(stock_table, patched_table, new_receipts, batch=batch)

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
        after_res = reconcile(inventory, new_receipts, RELOCATED, closures, EXTENDED)
        before_counts = Counter(r.status for r in base_res.values())
        after_counts = Counter(r.status for r in after_res.values())
        expected_verified = before_counts['verified_write'] + len(batch)
        expected_pending = before_counts['pending'] - len(batch)
        require(
            after_counts['verified_write'] == expected_verified
            and after_counts['pending'] == expected_pending
            and all(
                after_counts[k] == before_counts[k]
                for k in ('not_loaded', 'covered_alias', 'retain_rc9')
            ),
            f'对账汇总增量异常：{before_counts} -> {after_counts}',
        )
        changed_keys = {k for k in inventory if base_res[k] != after_res[k]}
        require(
            changed_keys == batch_keys,
            f'对账仅允许更新 {len(batch)} 个批准键，实际：{len(changed_keys)}',
        )
        for key in batch_keys:
            res = after_res[key]
            require(
                res.status == 'verified_write'
                and res.target == key
                and not res.additional_targets,
                f'{key[2]} 对账结果异常：{res}',
            )
        for held in HELD_SPECS:
            require(
                after_res[held.key].status == 'pending',
                f'{held.key_str} 必须继续保留 pending',
            )
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', type=Path, default=DEFAULT_STOCK)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--inventory', type=Path, default=None)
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
