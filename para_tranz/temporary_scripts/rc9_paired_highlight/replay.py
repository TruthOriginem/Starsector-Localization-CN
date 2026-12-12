"""Replay the 15 approved B7 rules.csv cells cleanly in an isolated TEMP directory."""

from __future__ import annotations

import argparse
import base64
import filecmp
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

from .guards import (
    EXPECTED_APPROVED,
    MANIFEST_PATH,
    build_approvals,
    load_manifest,
    verify_exclusions,
    verify_overlay,
)

DEFAULT_STOCK_CORE = Path(r'F:/Game/Starsector/0985-RC9/starsector-core')
DEFAULT_BASE_DIR = (
    Path(os.environ.get('TEMP', tempfile.gettempdir()))
    / 'rc9-text64-bc301a0b/b10/candidate'
)
USE_AUDIT_PTR = (
    Path(os.environ.get('TEMP', tempfile.gettempdir()))
    / 'starsector-rc9-current-use-audit.txt'
)


def _resolve_stock_rules(stock_path: Path) -> Path:
    return stock_path if stock_path.name == 'rules.csv' else stock_path / RULES


def _b64(text: str) -> str:
    return base64.b64encode(text.encode('utf-8', errors='surrogateescape')).decode(
        'ascii'
    )


def default_base_dir() -> Path:
    """Return pinned 8ced7799 post-commit baseline candidate dir."""
    return DEFAULT_BASE_DIR


def default_inventory_path() -> Path:
    """Resolve current RC8 data-audit.json read-only via pointer."""
    use_dir = Path(USE_AUDIT_PTR.read_text(encoding='utf-8').strip())
    return use_dir / 'data-inventory-checked/data-audit.json'


def _assert_safe_output(output: Path, protected: list[Path]) -> None:
    temp_root = Path(tempfile.gettempdir()).resolve()
    resolved = output.resolve()
    if not resolved.is_relative_to(temp_root):
        raise ReviewRequired(f'输出目录必须位于 TEMP 下：{resolved}')
    if resolved.exists():
        raise ReviewRequired(f'输出目录已存在，拒绝覆盖：{resolved}')
    for target in protected:
        t_res = target.resolve()
        if (
            resolved == t_res
            or resolved.is_relative_to(t_res)
            or t_res.is_relative_to(resolved)
        ):
            raise ReviewRequired(f'输出目录与受保护路径重叠：{resolved} vs {t_res}')


def _verify_single_file_delta(base_overlay: Path, new_overlay: Path) -> None:
    """Ensure only data/campaign/rules.csv changed across the entire overlay tree."""
    cmp = filecmp.dircmp(base_overlay, new_overlay, shallow=False)
    stack = [cmp]
    diffs: list[str] = []
    while stack:
        cur = stack.pop()
        if cur.left_only or cur.right_only or cur.funny_files:
            raise ReviewRequired(
                f'overlay 文件结构变化：{cur.left_only=} {cur.right_only=}'
            )
        rel_root = Path(cur.left).relative_to(base_overlay)
        for name in cur.diff_files:
            rel = (rel_root / name).as_posix().lstrip('./')
            diffs.append(rel)
        stack.extend(cur.subdirs.values())
    if diffs != [RULES]:
        raise ReviewRequired(f'overlay 变更文件集合异常：{diffs}')


def write_probe_fixture(
    out_path: Path,
    manifest: dict[str, Any],
    stock_table: dict[str, dict[str, str]],
    candidate_table: dict[str, dict[str, str]],
) -> None:
    """Export B7 approved + held-control TSV for native Java highlight probe."""
    rows: list[str] = []
    approved_rids = sorted(
        {e['rule_id'] for e in manifest['entries'] if e['disposition'] == 'approved'}
    )
    negative_held = [
        'BFFItalkToEngineer12',
        'PLLeaveThreatsC2',
        'lppBeholderShrineOfferingEnough',
        'lppBeholderShrineOfferingNotEnough',
    ]
    for status, rids in [('APPROVED', approved_rids), ('HELD_CONTROL', negative_held)]:
        for rid in rids:
            s_row = stock_table[rid]
            c_row = candidate_table[rid]
            fields = '\t'.join(
                [
                    _b64(status),
                    _b64(rid),
                    _b64(s_row['text']),
                    _b64(s_row['script']),
                    _b64(c_row['text']),
                    _b64(c_row['script']),
                ]
            )
            rows.append(fields)
    out_path.write_text('\n'.join(rows) + '\n', encoding='utf-8')


def replay(
    base: Path,
    stock_path: Path,
    output: Path,
    *,
    manifest_path: Path = MANIFEST_PATH,
    inventory_path: Path | None = None,
    batch_candidates_path: Path | None = None,
    run_audit: bool = True,
) -> dict[str, Any]:
    """Apply the 15 approved B7 cells onto base inside a brand-new TEMP directory."""
    stock_rules = _resolve_stock_rules(stock_path)
    base, stock_rules, output = base.resolve(), stock_rules.resolve(), output.resolve()
    protected = [base, stock_rules.parent, manifest_path.parent]
    if inventory_path is not None:
        protected.append(inventory_path)
    _assert_safe_output(output, protected)

    manifest = load_manifest(manifest_path)
    verify_exclusions(manifest, batch_candidates_path=batch_candidates_path)

    old_receipts = json.loads((base / 'verified-mapped.json').read_text('utf-8'))
    receipt_keys = [(r[0], r[1], r[2]) for r in old_receipts]
    if len(receipt_keys) != len(set(receipt_keys)):
        raise ReviewRequired('基底 verified-mapped.json 存在重复回执')
    receipt_set = set(receipt_keys)

    stock_raw = read_rules_file(stock_rules)
    base_raw = read_rules_file(base / 'overlay' / RULES)
    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)

    by_col = build_approvals(manifest, stock_table)
    all_approvals = [*by_col['text'], *by_col['script']]
    if len(all_approvals) != EXPECTED_APPROVED:
        raise ReviewRequired(f'核准列表数量异常：{len(all_approvals)}')
    batch_keys = {('csv', RULES, a.key) for a in all_approvals}
    if overlap := (receipt_set & batch_keys):
        raise ReviewRequired(f'与基底回执重叠：{sorted(overlap)}')

    after_text, changes_text, already_text = apply_batch(
        base_raw, stock_raw, by_col['text'], column='text'
    )
    if len(changes_text) != len(by_col['text']) or already_text:
        raise ReviewRequired(
            f'$text 应用异常：changes={len(changes_text)} already={already_text}'
        )

    after_both, changes_script, already_script = apply_batch(
        after_text, stock_raw, by_col['script'], column='script'
    )
    if len(changes_script) != len(by_col['script']) or already_script:
        raise ReviewRequired(
            f'$script 应用异常：changes={len(changes_script)} already={already_script}'
        )

    # Idempotency check across both columns
    idem_text, idem_ct, idem_at = apply_batch(
        after_both, stock_raw, by_col['text'], column='text'
    )
    idem_both, idem_cs, idem_as = apply_batch(
        idem_text, stock_raw, by_col['script'], column='script'
    )
    if (
        idem_both != after_both
        or idem_ct
        or idem_cs
        or len(idem_at) != len(by_col['text'])
        or len(idem_as) != len(by_col['script'])
    ):
        raise ReviewRequired('二次重放不幂等')

    # Reversibility check (script then text must byte-identically restore base_raw)
    rev_script = [
        Approval(a.key, a.rule_id, a.translation, a.source) for a in by_col['script']
    ]
    un_script, rev_cs, rev_as = apply_batch(
        after_both, after_both, rev_script, column='script'
    )
    if un_script != after_text or len(rev_cs) != len(by_col['script']) or rev_as:
        raise ReviewRequired('$script 逆向回退未还原')

    rev_text = [
        Approval(a.key, a.rule_id, a.translation, a.source) for a in by_col['text']
    ]
    un_text, rev_ct, rev_at = apply_batch(un_script, un_script, rev_text, column='text')
    if un_text != base_raw or len(rev_ct) != len(by_col['text']) or rev_at:
        raise ReviewRequired('$text 逆向回退未逐字节还原基底')

    patched_table = rule_rows(after_both)
    verify_overlay(base_table, patched_table, manifest)

    candidate_dir = output / 'candidate'
    output.mkdir(parents=True)
    shutil.copytree(base / 'overlay', candidate_dir / 'overlay')
    target_csv = candidate_dir / 'overlay' / RULES
    target_csv.chmod(stat.S_IWRITE | stat.S_IREAD)
    target_csv.write_bytes(after_both.encode('utf-8', 'surrogateescape'))
    _verify_single_file_delta(base / 'overlay', candidate_dir / 'overlay')

    new_receipts = [['csv', RULES, a.key, 'verified_write'] for a in all_approvals]
    (candidate_dir / 'verified-mapped.json').write_text(
        json.dumps(old_receipts + new_receipts, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    if (base / 'changes.json').is_file():
        shutil.copyfile(base / 'changes.json', candidate_dir / 'changes.json')
    (candidate_dir / 'result.json').write_text(
        json.dumps(new_receipts, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    write_probe_fixture(
        candidate_dir / 'paired-highlight.b64.tsv',
        manifest,
        stock_table,
        patched_table,
    )

    result: dict[str, Any] = {
        'output': str(output),
        'candidate': str(candidate_dir),
        'applied_total': len(all_approvals),
        'applied_text': len(changes_text),
        'applied_script': len(changes_script),
        'held_total': manifest['counts']['held'],
    }

    if run_audit:
        inv_file = (inventory_path or default_inventory_path()).resolve()
        audit_dir = output / 'audit'
        subprocess.run(
            [
                sys.executable,
                '-X',
                'utf8',
                '-m',
                'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
                '--inventory',
                str(inv_file),
                '--layer',
                str(candidate_dir),
                '--stock',
                str(stock_rules),
                '--output',
                str(audit_dir),
            ],
            check=True,
        )
        summary = json.loads((audit_dir / 'summary.json').read_text(encoding='utf-8'))
        result['audit'] = str(audit_dir)
        result['summary'] = summary

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Replay approved B7 paired highlight cells into a new TEMP dir.'
    )
    parser.add_argument('--base', type=Path, default=None)
    parser.add_argument('--stock', type=Path, default=DEFAULT_STOCK_CORE)
    parser.add_argument('--inventory', type=Path, default=None)
    parser.add_argument('--batch-candidates', type=Path, default=None)
    parser.add_argument('--no-audit', action='store_true')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()

    base_dir = args.base if args.base is not None else default_base_dir()
    info = replay(
        base_dir,
        args.stock,
        args.output,
        inventory_path=args.inventory,
        batch_candidates_path=args.batch_candidates,
        run_audit=not args.no_audit,
    )
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
