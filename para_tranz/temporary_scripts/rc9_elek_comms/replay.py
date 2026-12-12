"""Idempotent zero-write isolated replay for the 8 RC9 Elek comms/intro rules."""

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
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import (
    EXPORT_KEYS,
    REACHABLE_RULE_IDS,
    TARGET_RULE_IDS,
    UNREACHABLE_RULE_IDS,
    Key,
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
    """Verify the 8 Elek rules stay stock (0 writes) and emit an isolated candidate."""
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
    for rid in TARGET_RULE_IDS:
        for field in ('script', 'text', 'options'):
            key: Key = ('csv', RULES, f'rules.csv#{rid}${field}')
            require(
                key not in receipt_set,
                f'基底已包含不应写入的目标回执：{key[2]}',
            )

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

    base_overlay = base / 'overlay'
    base_files = _files_in(base_overlay)

    output.mkdir(parents=True)
    candidate = output / 'candidate'
    cand_overlay = candidate / 'overlay'
    shutil.copytree(base_overlay, cand_overlay)
    after_files = _files_in(cand_overlay)
    changed_files = {
        rel
        for rel in base_files
        if base_files[rel].read_bytes() != after_files[rel].read_bytes()
    }
    require(
        base_files.keys() == after_files.keys() and not changed_files,
        f'零写入隔离层不允许修改任何文件，实际改动：{sorted(changed_files)}',
    )

    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    (candidate / 'result.json').write_text('[]\n', encoding='utf-8')
    (candidate / 'verified-mapped.json').write_text(
        json.dumps(old_ledger, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (candidate / 'elek-comms-summary.json').write_text(
        json.dumps(
            {
                'target_rules': list(TARGET_RULE_IDS),
                'reachable_rules': list(REACHABLE_RULE_IDS),
                'unreachable_rules': list(UNREACHABLE_RULE_IDS),
                'safe_verbatim_writes': 0,
                'export_keys': sorted(EXPORT_KEYS),
            },
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )

    if inventory is not None and closures is not None and base_res is not None:
        after_res = reconcile(inventory, receipt_set, RELOCATED, closures, EXTENDED)
        before_counts = Counter(r.status for r in base_res.values())
        after_counts = Counter(r.status for r in after_res.values())
        require(
            before_counts == after_counts and base_res == after_res,
            f'零写入隔离层不应改变对账计数：{before_counts} -> {after_counts}',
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
