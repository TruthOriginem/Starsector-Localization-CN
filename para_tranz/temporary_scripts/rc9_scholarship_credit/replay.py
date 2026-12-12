"""Isolated read-only verification replay for RC9 #7370/#7373 (held pending)."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import tempfile
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Closure,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    snapshot_anchors,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import (
    HELD_TEXT_SPECS,
    HOLD_REASON,
    Key,
    mechanical_substitute_text,
    require,
    verify_legacy_sources,
    verify_overlay,
)

REPO = Path(__file__).resolve().parents[3]


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def _write_json(path: Path, data: object) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )


def _snapshot_if_present(temp: Path) -> dict[str, str] | None:
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    if ptr.exists() and use_ptr.exists():
        return snapshot_anchors(ptr, use_ptr)
    return None


def replay(
    base: Path,
    stock_path: Path,
    inventory_path: Path,
    output: Path,
    *,
    base_audit: Path | None = None,
    orig_path: Path | None = None,
    loc_path: Path | None = None,
    check_live_pointers: bool = True,
    relocated_map: Mapping[Key, tuple[Key, ...]] | None = None,
    closures_map: dict[Key, Closure] | None = None,
    extended_map: Mapping[Key, tuple[Key, ...]] | None = None,
) -> Path:
    """Verify #7370/#7373 hold state on base and emit an isolated replay + audit."""
    base = base.resolve()
    stock_path = stock_path.resolve()
    inventory_path = inventory_path.resolve()
    output = output.resolve()
    orig_resolved = (orig_path or (REPO / 'original' / RULES)).resolve()
    loc_resolved = (loc_path or (REPO / 'localization' / RULES)).resolve()

    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    for protected in (REPO, base, stock_path.parent, inventory_path.parent):
        require(
            not output.is_relative_to(protected)
            and not protected.is_relative_to(output),
            f'输出目录不得与受保护路径重叠：{protected}',
        )
    if base_audit is not None:
        base_audit = base_audit.resolve()
        require(
            not output.is_relative_to(base_audit)
            and not base_audit.is_relative_to(output),
            '输出目录不得与基线审计目录重叠',
        )

    start_anchors = _snapshot_if_present(temp) if check_live_pointers else None

    require(stock_path.is_file(), f'找不到 RC9 原版 rules.csv：{stock_path}')
    require(inventory_path.is_file(), f'找不到盘点文件：{inventory_path}')
    base_rules_path = base / 'overlay' / RULES
    require(base_rules_path.is_file(), f'基底缺少 {RULES}')
    require((base / 'verified-mapped.json').is_file(), '基底缺少 verified-mapped.json')
    require((base / 'changes.json').is_file(), '基底缺少 changes.json')

    old_ledger = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    old_keys: list[Key] = [(row[0], row[1], row[2]) for row in old_ledger]
    require(
        len(old_keys) == len(set(old_keys)),
        '基底 verified-mapped.json 存在重复回执',
    )
    receipt_set = set(old_keys)

    stock_raw = read_rules_file(stock_path)
    base_raw = read_rules_file(base_rules_path)
    orig_raw = read_rules_file(orig_resolved)
    loc_raw = read_rules_file(loc_resolved)

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    orig_table = rule_rows(orig_raw)
    loc_table = rule_rows(loc_raw)

    verify_legacy_sources(orig_table, loc_table, stock_table)
    verify_rule_receipts(stock_table, base_table, receipt_set)

    inventory = read_inventory(inventory_path)
    closures = closures_map if closures_map is not None else known_closures()
    relocated = relocated_map if relocated_map is not None else RELOCATED
    extended = extended_map if extended_map is not None else EXTENDED
    resolutions = reconcile(inventory, receipt_set, relocated, closures, extended)
    verify_overlay(inventory, stock_table, base_table, receipt_set)

    if base_audit is not None:
        base_summary = json.loads(
            (base_audit / 'summary.json').read_text(encoding='utf-8')
        )
        base_mapped: list[dict[str, Any]] = json.loads(
            (base_audit / 'mapped-dispositions.json').read_text(encoding='utf-8')
        )
        require(len(base_mapped) == len(inventory), '基线审计条数与盘点不一致')
        for spec in HELD_TEXT_SPECS:
            for idx, key_str in (
                (spec.index, spec.text_key_str),
                (spec.script_index, spec.script_key_str),
                (spec.options_index, spec.options_key_str),
            ):
                row = base_mapped[idx]
                require(
                    row.get('key') == key_str
                    and row.get('resolution')
                    == {'status': 'pending', 'target': None, 'additional_targets': []},
                    f'基线审计 #{idx} {key_str} 状态并非预期 pending',
                )
    else:
        base_summary = None

    previews = {
        spec.rule_id: mechanical_substitute_text(spec) for spec in HELD_TEXT_SPECS
    }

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
        f'留审隔离重放禁止修改任何覆盖文件，实际变化：{sorted(changed_files)}',
    )

    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    _write_json(candidate / 'result.json', [])
    _write_json(candidate / 'verified-mapped.json', old_ledger)
    _write_json(
        candidate / 'adjudication.json',
        {
            'decision': 'hold_pending',
            'reason': HOLD_REASON,
            'targets': [
                {
                    'index': spec.index,
                    'key': spec.text_key_str,
                    'script_index': spec.script_index,
                    'script_key': spec.script_key_str,
                    'options_index': spec.options_index,
                    'options_key': spec.options_key_str,
                    'decision': 'hold_pending',
                    'mechanical_preview': previews[spec.rule_id],
                    'rc9_target': spec.rc9_target,
                }
                for spec in HELD_TEXT_SPECS
            ],
        },
    )

    cand_table = rule_rows(read_rules_file(cand_overlay / RULES))
    verify_rule_receipts(stock_table, cand_table, receipt_set)
    verify_overlay(inventory, stock_table, cand_table, receipt_set)

    pending_counts = Counter()
    totals = Counter(r.status for r in resolutions.values())
    for key, result in resolutions.items():
        if result.status == 'pending':
            pending_counts[inventory[key].status] += 1

    audit_dir = output / 'audit'
    audit_dir.mkdir()
    summary = {
        'total': len(inventory),
        'write_receipts': len(receipt_set),
        'dispositions': dict(totals),
        'pending_inventory_status': dict(pending_counts),
    }
    if base_summary is not None:
        require(
            summary == base_summary,
            f'留审重放不得改变审计汇总：{summary!r} != {base_summary!r}',
        )
    _write_json(audit_dir / 'summary.json', summary)
    _write_json(
        audit_dir / 'mapped-dispositions.json',
        [
            asdict(inventory[key]) | {'resolution': asdict(result)}
            for key, result in resolutions.items()
        ],
    )

    if check_live_pointers and start_anchors is not None:
        end_anchors = _snapshot_if_present(temp)
        require(
            start_anchors == end_anchors,
            '重放期间 HEAD 或共享 DATA/AUDIT/USE/FORMAL 指针发生意外变化',
        )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--base-audit', type=Path, default=None)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    base_audit = args.base_audit
    if base_audit is None and (args.base.parent / 'audit' / 'summary.json').is_file():
        base_audit = args.base.parent / 'audit'
    try:
        out = replay(
            args.base,
            args.stock,
            args.inventory,
            args.output,
            base_audit=base_audit,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()
