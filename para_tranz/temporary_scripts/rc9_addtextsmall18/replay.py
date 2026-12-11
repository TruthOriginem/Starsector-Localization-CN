"""Rebuild the reviewed slice only in a fresh temporary directory."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    apply_batch,
    read_rules_file,
)

from .guards import approvals, verify_overlay


def replay(base, stock_path, output):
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
    batch = approvals()
    if set(keys) & {('csv', RULES, a.key) for a in batch}:
        raise ReviewRequired('批次与基底回执重叠')
    stock = read_rules_file(stock_path)
    baseline = read_rules_file(base / 'overlay' / RULES)
    verify_overlay(rule_rows(stock), rule_rows(baseline), set(keys))
    patched, edits, already = apply_batch(baseline, stock, batch, column='script')
    if len(edits) != 18 or already:
        raise ReviewRequired('基底并非 18 项全部待写')
    again, edits2, already2 = apply_batch(patched, stock, batch, column='script')
    if again != patched or edits2 or len(already2) != 18:
        raise ReviewRequired('重放不幂等')
    new = [['csv', RULES, a.key, 'verified_write'] for a in batch]
    verify_overlay(
        rule_rows(stock), rule_rows(patched), set(keys) | {tuple(r[:3]) for r in new}
    )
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(replay(args.base, args.stock, args.output))


if __name__ == '__main__':
    main()
