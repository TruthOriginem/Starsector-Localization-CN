"""Replay the two exact ANH body translations into an isolated TEMP layer."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import diff_sites
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import IDS, ITEMS, KEYS, approvals, require, verify_audit_overlay

REPO = Path(__file__).resolve().parents[3]


def replay(
    base: Path,
    audit: Path,
    inventory_path: Path,
    stock: Path,
    output: Path,
    *,
    reverse: bool = False,
) -> Path:
    base, audit, inventory_path, stock, output = (
        x.resolve() for x in (base, audit, inventory_path, stock, output)
    )
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须是 TEMP 内新目录',
    )
    require(
        not any(
            output.is_relative_to(p) or p.is_relative_to(output)
            for p in (base, audit, REPO, stock.parents[2], inventory_path.parent)
        ),
        '输入与输出目录重叠',
    )
    ledger, _ = read_base(base, expected_counts=None)
    receipts = {(a, b, c) for a, b, c, _ in ledger}
    inventory = read_inventory(inventory_path)
    stock_raw = read_rules_file(stock)
    raw = read_rules_file(base / 'overlay' / RULES)
    stock_table, table = rule_rows(stock_raw), rule_rows(raw)
    verify_rule_receipts(stock_table, table, receipts)
    verify_audit_overlay(inventory, stock_table, table, receipts)
    dispositions = json.loads(
        (audit / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    resolutions = reconcile(inventory, receipts, RELOCATED, known_closures(), EXTENDED)
    require(
        isinstance(dispositions, list) and len(dispositions) == len(resolutions),
        '基底审计不完整',
    )
    for row, (key, decision) in zip(dispositions, resolutions.items(), strict=True):
        expected = asdict(inventory[key]) | {
            'resolution': {
                'status': decision.status,
                'target': list(decision.target) if decision.target else None,
                'additional_targets': [list(k) for k in decision.additional_targets],
            }
        }
        require(row == expected, f'{key}: 审计与基底不一致')
    forward = approvals()
    backward = [Approval(a.key, a.rule_id, a.translation, a.source) for a in forward]
    wanted = backward if reverse else forward
    translated_stock, _, _ = apply_batch(stock_raw, stock_raw, forward, column='text')
    reference = translated_stock if reverse else stock_raw
    patched, edits, already = apply_batch(raw, reference, wanted, column='text')
    require((len(edits), len(already)) in ((2, 0), (0, 2)), '重放状态非成对')
    # Verify byte reversibility independently of the selected direction.
    applied = raw if reverse and edits else patched
    if reverse and already:
        applied, _, _ = apply_batch(patched, stock_raw, forward, column='text')
    restored, rev, _ = apply_batch(applied, applied, backward, column='text')
    require(len(rev) == 2, '反向写回失败')
    roundtrip, redo, _ = apply_batch(restored, stock_raw, forward, column='text')
    require(roundtrip == applied and len(redo) == 2, '逐字节往返失败')
    if edits and not reverse:
        require(restored == raw, '恢复后与基底不一致')
    if edits and reverse:
        require(restored == patched, '逆向结果与恢复结果不一致')
    again, no_edits, done = apply_batch(patched, reference, wanted, column='text')
    require(again == patched and not no_edits and len(done) == 2, '幂等检查失败')
    patched_table = rule_rows(patched)
    expected_sites = [(rid, 'text') for rid in IDS] if edits else []
    require(diff_sites(table, patched_table) == expected_sites, '超出目标字段差量')
    new_receipts = receipts - set(KEYS) if reverse else receipts | set(KEYS)
    verify_rule_receipts(stock_table, patched_table, new_receipts)
    verify_audit_overlay(inventory, stock_table, patched_table, new_receipts)
    output.mkdir(parents=True)
    dest = output / 'candidate'
    shutil.copytree(base, dest)
    (dest / 'overlay' / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    added = (
        []
        if reverse
        else [
            ['csv', RULES, item['key'], 'verified_write']
            for item in ITEMS
            if ('csv', RULES, item['key']) not in receipts
        ]
    )
    final_ledger = [
        row for row in ledger if not reverse or tuple(row[:3]) not in KEYS
    ] + added
    (dest / 'verified-mapped.json').write_text(
        json.dumps(final_ledger, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    (dest / 'result.json').write_text(
        json.dumps(added, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    before_files = {
        p.relative_to(base / 'overlay')
        for p in (base / 'overlay').rglob('*')
        if p.is_file()
    }
    after_files = {
        p.relative_to(dest / 'overlay')
        for p in (dest / 'overlay').rglob('*')
        if p.is_file()
    }
    require(before_files == after_files, '覆盖层文件集变化')
    changed = {
        p.as_posix()
        for p in before_files
        if (base / 'overlay' / p).read_bytes() != (dest / 'overlay' / p).read_bytes()
    }
    require(changed == ({RULES} if edits else set()), f'覆盖层出现额外变更: {changed}')
    (output / 'replay.json').write_text(
        json.dumps(
            {
                'direction': 'reverse' if reverse else 'forward',
                'changed': len(edits),
                'already': len(already),
                'reversible': True,
                'idempotent': True,
            },
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )
    return dest


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'audit', 'inventory', 'stock', 'output'):
        p.add_argument('--' + name, required=True, type=Path)
    p.add_argument('--reverse', action='store_true')
    args = p.parse_args()
    print(
        replay(
            args.base,
            args.audit,
            args.inventory,
            args.stock,
            args.output,
            reverse=args.reverse,
        )
    )


if __name__ == '__main__':
    main()
