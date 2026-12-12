"""Rebuild the reviewed 9-key AddTextSmall batch3 slice only in a fresh TEMP dir."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_addtextsmall5.guards import (
    approvals as batch2_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall5.guards import (
    verify_overlay as verify_batch2_overlay,
)
from para_tranz.temporary_scripts.rc9_addtextsmall18.guards import (
    approvals as batch1_approvals,
)
from para_tranz.temporary_scripts.rc9_addtextsmall18.guards import (
    verify_overlay as verify_batch1_overlay,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import approvals, verify_legacy_sources, verify_overlay

REPO = Path(__file__).resolve().parents[3]


def replay(base: Path, stock_path: Path, output: Path) -> Path:
    """Replay the 9 approved batch3 script writes onto base in a new TEMP dir."""
    base, stock_path, output = base.resolve(), stock_path.resolve(), output.resolve()
    if (
        not output.is_relative_to(Path(tempfile.gettempdir()).resolve())
        or output.exists()
    ):
        raise ReviewRequired('输出必须为尚不存在的 TEMP 目录')
    if output.is_relative_to(base) or base.is_relative_to(output):
        raise ReviewRequired('输出与基底不能重叠')
    old = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    keys = [(r[0], r[1], r[2]) for r in old]
    if len(keys) != len(set(keys)):
        raise ReviewRequired('基底存在重复回执')
    receipt_set = set(keys)
    prior_required = {
        ('csv', RULES, a.key) for a in [*batch1_approvals(), *batch2_approvals()]
    }
    if not prior_required <= receipt_set:
        raise ReviewRequired('基底尚未包含前两批 23 条 AddTextSmall 回执')
    batch = approvals()
    if receipt_set & {('csv', RULES, a.key) for a in batch}:
        raise ReviewRequired('批次与基底回执重叠')
    stock = read_rules_file(stock_path)
    baseline = read_rules_file(base / 'overlay' / RULES)
    stock_table = rule_rows(stock)
    base_table = rule_rows(baseline)
    verify_legacy_sources(
        rule_rows(read_rules_file(REPO / 'original' / RULES)),
        rule_rows(read_rules_file(REPO / 'localization' / RULES)),
        stock_table,
    )
    verify_batch1_overlay(stock_table, base_table, receipt_set)
    verify_batch2_overlay(stock_table, base_table, receipt_set)
    verify_overlay(stock_table, base_table, receipt_set)
    patched, edits, already = apply_batch(baseline, stock, batch, column='script')
    if len(edits) != 9 or already:
        raise ReviewRequired('基底并非 9 项全部待写')
    again, edits2, already2 = apply_batch(patched, stock, batch, column='script')
    if again != patched or edits2 or len(already2) != 9:
        raise ReviewRequired('重放不幂等')
    reverse = [Approval(a.key, a.rule_id, a.translation, a.source) for a in batch]
    restored, rev_edits, rev_already = apply_batch(
        patched, patched, reverse, column='script'
    )
    if restored != baseline or len(rev_edits) != 9 or rev_already:
        raise ReviewRequired('逆向切片无法逐字节还原基底')
    new = [['csv', RULES, a.key, 'verified_write'] for a in batch]
    new_receipts = receipt_set | {tuple(r[:3]) for r in new}
    patched_table = rule_rows(patched)
    verify_batch1_overlay(stock_table, patched_table, new_receipts)
    verify_batch2_overlay(stock_table, patched_table, new_receipts)
    verify_overlay(stock_table, patched_table, new_receipts)
    output.mkdir(parents=True)
    candidate = output / 'candidate'
    shutil.copytree(base / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patched.encode('utf-8', 'surrogateescape')
    )
    (candidate / 'verified-mapped.json').write_text(
        json.dumps(old + new, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    (candidate / 'result.json').write_text(
        json.dumps(new, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(replay(args.base, args.stock, args.output))


if __name__ == '__main__':
    main()
