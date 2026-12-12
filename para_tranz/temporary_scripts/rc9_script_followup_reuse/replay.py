"""Idempotent, byte-exact reversible isolated replay for 15 approved script clues."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import shutil
import tempfile
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Closure,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    ReviewRequired,
    Site,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.patcher import (
    format_rule_cell,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import diff_sites
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    Change,
    read_rules_file,
)
from para_tranz.utils.mapping import CsvMapItem

from .guards import (
    ALL_KEYS,
    APPROVED_SPECS,
    CONTROL_FIELDS,
    EXPECTED_SITES,
    HELD_KEYS,
    NON_UTF8_ESCAPE_RE,
    TARGET_KEYS,
    Key,
    approvals,
    require,
    verify_overlay,
)

REPO = Path(__file__).resolve().parents[3]
SCRIPT_ITEM = CsvMapItem('csv', RULES, 'id', ['script'])
DEFAULT_STOCK = Path('F:/Game/Starsector/0985-RC9/starsector-core') / RULES


def default_inventory_path() -> Path:
    temp = Path(os.environ.get('TEMP', tempfile.gettempdir()))
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    require(use_ptr.is_file(), f'找不到 live USE 指针：{use_ptr}')
    use_dir = Path(use_ptr.read_text(encoding='utf-8').strip())
    return use_dir / 'data-inventory-checked' / 'data-audit.json'


def _files_in(tree: Path) -> dict[str, Path]:
    return {p.relative_to(tree).as_posix(): p for p in tree.rglob('*') if p.is_file()}


def _apply_script_batch(
    baseline_raw: str,
    stock_raw: str,
    batch: list[Approval],
    *,
    allow_already_applied: bool = False,
) -> tuple[str, list[Change], list[str]]:
    """Splice approved $script cells while keeping exact line counts and controls."""
    base_rows = rule_rows(baseline_raw)
    stock_rows = rule_rows(stock_raw)
    base_sites = csv_sites(baseline_raw, RULES, SCRIPT_ITEM)

    edits: list[tuple[Site, str]] = []
    changes: list[Change] = []
    already_applied: list[str] = []
    expected_scripts: dict[str, str] = {}

    for item in batch:
        require(
            not NON_UTF8_ESCAPE_RE.search(item.translation),
            f'{item.key}: 译文含非 UTF-8 代理字节',
        )
        site = base_sites.get(item.key)
        base_row = base_rows.get(item.rule_id)
        stock_row = stock_rows.get(item.rule_id)
        require(
            site is not None and base_row is not None and stock_row is not None,
            f'{item.key}: 基底或原版缺少规则或定位',
        )
        assert site is not None and base_row is not None and stock_row is not None
        for ctrl in CONTROL_FIELDS:
            require(
                base_row[ctrl] == stock_row[ctrl],
                f'{item.key}: 控制字段 {ctrl} 偏离 RC9 原版',
            )
        current = normalize(site.value)
        require(current == base_row['script'], f'{item.key}: CSV 字段定位结果不一致')
        if current == item.translation:
            require(allow_already_applied, f'{item.key}: 基底目标格已被占用')
            already_applied.append(item.key)
            expected_scripts[item.rule_id] = item.translation
            continue
        require(
            current == stock_row['script'] == item.source,
            f'{item.key}: 基底目标单元格并非待写 RC9 原文',
        )
        token = baseline_raw[site.start : site.end]
        replacement = format_rule_cell(
            token, site.value, item.translation, allow_line_count_change=False
        )
        edits.append((site, replacement))
        changes.append(Change(item.key, token, replacement))
        expected_scripts[item.rule_id] = item.translation

    patched = splice(baseline_raw, edits)
    patched_rows = rule_rows(patched)
    require(list(base_rows) == list(patched_rows), '写入后规则 ID 或顺序发生变化')
    for rid, before_row in base_rows.items():
        expected_row = dict(before_row)
        if rid in expected_scripts:
            expected_row['script'] = expected_scripts[rid]
        require(patched_rows[rid] == expected_row, f'{rid}: 写入偏离预期字段')

    if changes:
        patched_sites = csv_sites(patched, RULES, SCRIPT_ITEM)
        require(patched_sites.keys() == base_sites.keys(), '写入后 CSV 字段键集合变化')
        reverse_edits = [(patched_sites[c.key], c.before) for c in changes]
        require(
            splice(patched, reverse_edits) == baseline_raw,
            '逆向切片无法逐字节还原基底',
        )

    before_records = list(csv.reader(io.StringIO(baseline_raw, newline='')))
    after_records = list(csv.reader(io.StringIO(patched, newline='')))
    require(
        [len(r) for r in before_records] == [len(r) for r in after_records],
        '写入改变了 CSV 行列结构',
    )
    diff_cells = sum(
        a != b
        for u, v in zip(before_records, after_records, strict=True)
        for a, b in zip(u, v, strict=True)
    )
    require(
        diff_cells == len(changes),
        f'期望恰好 {len(changes)} 个 CSV 单元格变更，实际 {diff_cells}',
    )
    return patched, changes, already_applied


def _resolve_terms_dirs(
    base: Path,
    terms_dirs: Path | Sequence[Path] | None,
) -> tuple[Path, ...]:
    if terms_dirs is None:
        candidate = base.parent / 'terms'
        return (candidate.resolve(),) if candidate.is_dir() else ()
    if isinstance(terms_dirs, Path):
        return (terms_dirs.resolve(),)
    return tuple(p.resolve() for p in terms_dirs)


def replay(
    base: Path,
    stock_path: Path,
    output: Path,
    *,
    inventory_path: Path,
    terms_dirs: Path | Sequence[Path] | None = None,
    original_path: Path | None = None,
    localization_path: Path | None = None,
    relocated: Mapping[Key, tuple[Key, ...]] | None = None,
    closures: dict[Key, Closure] | None = None,
    extended: Mapping[Key, tuple[Key, ...]] | None = None,
) -> Path:
    """Replay approved RC9 script reuses onto any successor base in TEMP."""
    base, stock_path, output, inventory_path = (
        base.resolve(),
        stock_path.resolve(),
        output.resolve(),
        inventory_path.resolve(),
    )
    resolved_terms = _resolve_terms_dirs(base, terms_dirs)
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须为尚不存在的 TEMP 目录',
    )
    require(
        not output.is_relative_to(base)
        and not base.is_relative_to(output)
        and not output.is_relative_to(REPO)
        and not stock_path.is_relative_to(output)
        and not inventory_path.is_relative_to(output)
        and all(not td.is_relative_to(output) for td in resolved_terms),
        '输出不能与仓库、基底、盘点、terms 或原版目录重叠',
    )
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
    for key in ALL_KEYS:
        require(key not in receipt_set, f'基底已包含目标或留审键回执：{key[2]}')

    orig_path = (original_path or (REPO / 'original' / RULES)).resolve()
    loc_path = (localization_path or (REPO / 'localization' / RULES)).resolve()
    stock_raw = read_rules_file(stock_path)
    base_raw = read_rules_file(base_rules_path)
    orig_raw = read_rules_file(orig_path)
    loc_raw = read_rules_file(loc_path)

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    orig_table = rule_rows(orig_raw)
    loc_table = rule_rows(loc_raw)

    batch = approvals(
        orig_table,
        loc_table,
        stock_table,
        terms_dirs=resolved_terms or None,
    )
    require(
        len(batch) == len(APPROVED_SPECS),
        f'核准条目数量偏离 {len(APPROVED_SPECS)}',
    )

    verify_rule_receipts(stock_table, base_table, receipt_set)
    inventory = read_inventory(inventory_path)
    eff_relocated = RELOCATED if relocated is None else relocated
    eff_closures = known_closures() if closures is None else closures
    eff_extended = EXTENDED if extended is None else extended
    base_res = reconcile(
        inventory, receipt_set, eff_relocated, eff_closures, eff_extended
    )
    base_active = verify_overlay(inventory, stock_table, base_table, receipt_set)
    require(not base_active, f'基底不应已激活本批 {len(batch)} 项写入')

    patched_raw, edits, already = _apply_script_batch(base_raw, stock_raw, batch)
    require(
        len(edits) == len(batch) and not already,
        f'基底目标单元格并非 {len(batch)} 项待写英文原值',
    )

    again_raw, edits2, already2 = _apply_script_batch(
        patched_raw, stock_raw, batch, allow_already_applied=True
    )
    require(
        again_raw == patched_raw
        and not edits2
        and already2 == [item.key for item in batch],
        '脚本复用重放不幂等',
    )

    patched_table = rule_rows(patched_raw)
    base_cand_sites = diff_sites(base_table, patched_table)
    require(
        base_cand_sites == list(EXPECTED_SITES),
        '基底到候选仅允许修改精确目标差量 '
        f'{len(EXPECTED_SITES)} 处，实际：{len(base_cand_sites)} 处',
    )

    added_entries = [['csv', RULES, item.key, 'verified_write'] for item in batch]
    new_receipts = receipt_set | set(TARGET_KEYS)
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

    cand_active = verify_overlay(
        inventory,
        stock_table,
        patched_table,
        new_receipts,
        base_overlay=base_table,
    )
    require(cand_active, '候选层校验后未激活本批脚本复用写入')

    after_res = reconcile(
        inventory, new_receipts, eff_relocated, eff_closures, eff_extended
    )
    n_approved = len(APPROVED_SPECS)
    before_counts = Counter(r.status for r in base_res.values())
    after_counts = Counter(r.status for r in after_res.values())
    require(
        after_counts['verified_write'] == before_counts['verified_write'] + n_approved
        and after_counts['pending'] == before_counts['pending'] - n_approved
        and after_counts.keys() == before_counts.keys()
        and all(
            after_counts[k] == before_counts[k]
            for k in before_counts
            if k not in ('verified_write', 'pending')
        ),
        f'对账处置总数变化不符合 +{n_approved} verified_write / -{n_approved} pending：'
        f'{dict(before_counts)} -> {dict(after_counts)}',
    )
    changed_keys = [k for k in inventory if base_res[k] != after_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果仅允许更新批准目标键，实际变化：{changed_keys}',
    )
    for key in HELD_KEYS:
        require(
            after_res[key].status == 'pending',
            f'留审键 {key[2]} 不得离开 pending 状态',
        )
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--stock', type=Path, default=DEFAULT_STOCK)
    parser.add_argument('--inventory', type=Path, default=None)
    parser.add_argument('--terms', type=Path, action='append', default=None)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        candidate = replay(
            args.base,
            args.stock,
            args.output,
            inventory_path=args.inventory or default_inventory_path(),
            terms_dirs=args.terms,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(candidate)


if __name__ == '__main__':
    main()
