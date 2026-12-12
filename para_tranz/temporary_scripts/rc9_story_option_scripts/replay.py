"""Reversible and idempotent replay for the 39 approved B4 SetStoryOption scripts."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import read_inventory
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import (
    Key,
    load_manifest,
    verify_inventory_and_overlay,
    verify_legacy_sources,
    verify_overlay,
)

REPO = Path(__file__).resolve().parents[3]


def _resolve_stock_rules(stock_path: Path) -> Path:
    resolved = stock_path.resolve()
    if resolved.is_dir():
        resolved = resolved / RULES
    if not resolved.is_file():
        raise ReviewRequired(f'找不到 RC9 原版规则文件：{resolved}')
    return resolved


def replay(
    base: Path,
    stock_path: Path,
    output: Path,
    *,
    inventory_path: Path | None = None,
    orig_root: Path | None = None,
    loc_root: Path | None = None,
) -> Path:
    """Replay the 39 approved B4 SetStoryOption scripts in a fresh TEMP dir."""
    base = base.resolve()
    stock_rules_path = _resolve_stock_rules(stock_path)
    output = output.resolve()
    temp_root = Path(tempfile.gettempdir()).resolve()
    if output == temp_root or not output.is_relative_to(temp_root) or output.exists():
        raise ReviewRequired('输出必须为尚不存在的 TEMP 目录')
    if output.is_relative_to(base) or base.is_relative_to(output):
        raise ReviewRequired('输出与基底不能重叠')

    manifest = load_manifest()
    batch = [item.to_approval() for item in manifest.approved]
    expected_count = len(batch)

    old_ledger = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    if len(old_keys) != len(set(old_keys)):
        raise ReviewRequired('基底存在重复回执')
    receipt_set: set[Key] = set(old_keys)
    if receipt_set & manifest.approved_keys:
        raise ReviewRequired('基底与本批 39 键回执存在重叠')
    if receipt_set & manifest.held_keys:
        raise ReviewRequired('基底包含已冻结留审的 B4 键回执')

    orig_dir = (orig_root or REPO / 'original').resolve()
    loc_dir = (loc_root or REPO / 'localization').resolve()
    stock = read_rules_file(stock_rules_path)
    baseline = read_rules_file(base / 'overlay' / RULES)
    stock_table = rule_rows(stock)
    base_table = rule_rows(baseline)

    verify_legacy_sources(
        rule_rows(read_rules_file(orig_dir / RULES)),
        rule_rows(read_rules_file(loc_dir / RULES)),
        stock_table,
        manifest=manifest,
    )
    inventory = (
        read_inventory(inventory_path.resolve()) if inventory_path is not None else None
    )
    if inventory is not None:
        verify_inventory_and_overlay(
            inventory, stock_table, base_table, receipt_set, manifest=manifest
        )
    else:
        verify_overlay(stock_table, base_table, receipt_set, manifest=manifest)

    patched, edits, already = apply_batch(baseline, stock, batch, column='script')
    if len(edits) != expected_count or already:
        raise ReviewRequired(f'基底并非 {expected_count} 项全部待写')

    again, edits2, already2 = apply_batch(patched, stock, batch, column='script')
    if again != patched or edits2 or len(already2) != expected_count:
        raise ReviewRequired('重放不幂等')

    reverse = [Approval(a.key, a.rule_id, a.translation, a.source) for a in batch]
    restored, rev_edits, rev_already = apply_batch(
        patched, patched, reverse, column='script'
    )
    if restored != baseline or len(rev_edits) != expected_count or rev_already:
        raise ReviewRequired('逆向切片无法逐字节还原基底')

    patched_table = rule_rows(patched)
    if list(base_table) != list(patched_table):
        raise ReviewRequired('补丁前后规则顺序或集合发生变化')
    approved_rids = {a.rule_id for a in batch}
    for rid, b_row in base_table.items():
        p_row = patched_table[rid]
        for field, b_val in b_row.items():
            if rid in approved_rids and field == 'script':
                continue
            if p_row[field] != b_val:
                raise ReviewRequired(f'{rid}.{field}：非目标字段发生意外改动')

    new_ledger = [['csv', RULES, a.key, 'verified_write'] for a in batch]
    new_receipts = receipt_set | manifest.approved_keys
    if inventory is not None:
        verify_inventory_and_overlay(
            inventory, stock_table, patched_table, new_receipts, manifest=manifest
        )
    else:
        verify_overlay(stock_table, patched_table, new_receipts, manifest=manifest)

    output.mkdir(parents=True)
    candidate = output / 'candidate'
    shutil.copytree(base / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patched.encode('utf-8', 'surrogateescape')
    )
    (candidate / 'verified-mapped.json').write_text(
        json.dumps(old_ledger + new_ledger, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    if (base / 'changes.json').is_file():
        shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    (candidate / 'result.json').write_text(
        json.dumps(new_ledger, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--base', required=True, type=Path, help='隔离基线 candidate 目录'
    )
    parser.add_argument(
        '--stock',
        required=True,
        type=Path,
        help='RC9 原版 starsector-core 或 data/campaign/rules.csv',
    )
    parser.add_argument(
        '--inventory',
        type=Path,
        default=None,
        help='可选：RC8 盘点 data-audit.json',
    )
    parser.add_argument('--output', required=True, type=Path, help='新的 TEMP 输出目录')
    args = parser.parse_args()
    print(
        replay(
            args.base,
            args.stock,
            args.output,
            inventory_path=args.inventory,
        )
    )


if __name__ == '__main__':
    main()
