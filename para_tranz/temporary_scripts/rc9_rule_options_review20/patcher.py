"""Exact CSV cell splicing, idempotency, and reverse-diff checks for the 8 options."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Site,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Change,
    rule_csv_token,
)
from para_tranz.utils.mapping import CsvMapItem

from .guards import CONTROL_FIELDS
from .manifest import Review20Manifest, require

OPTION_ITEM = CsvMapItem('csv', RULES, 'id', ['options'])


@dataclass(frozen=True)
class PatchResult:
    patched_csv: str
    changes: tuple[Change, ...]
    already_applied: tuple[str, ...]
    added_receipts: tuple[list[str], ...]
    sites_tsv_rows: tuple[tuple[str, str], ...]


def apply_options_batch(
    baseline_raw: str,
    stock_raw: str,
    manifest: Review20Manifest,
    *,
    allow_already_applied: bool = False,
) -> PatchResult:
    """Splice the 8 cleaned $options cells into baseline rules.csv."""
    base_rows = rule_rows(baseline_raw)
    stock_rows = rule_rows(stock_raw)
    base_sites = csv_sites(baseline_raw, RULES, OPTION_ITEM)

    edits: list[tuple[Site, str]] = []
    changes: list[Change] = []
    already_applied: list[str] = []
    expected_options: dict[str, str] = {}

    for item in manifest.approved:
        site = base_sites.get(item.key)
        base_row = base_rows.get(item.rule_id)
        stock_row = stock_rows.get(item.rule_id)
        require(
            site is not None and base_row is not None and stock_row is not None,
            f'#{item.index} {item.key}: 基底或原版缺少规则或定位',
        )
        assert site is not None and base_row is not None and stock_row is not None
        for ctrl in CONTROL_FIELDS:
            require(
                base_row[ctrl] == stock_row[ctrl],
                f'#{item.index} {item.key}: 控制字段 {ctrl} 偏离 RC9 原版',
            )
        require(
            stock_row['options'] == item.expected_options,
            f'#{item.index} {item.key}: RC9 原版选项与候选清单不一致',
        )
        current_lf = normalize(site.value)
        require(
            current_lf == base_row['options'],
            f'#{item.index} {item.key}: CSV 定位与解析值不一致',
        )
        if current_lf == item.candidate_options:
            require(
                allow_already_applied,
                f'#{item.index} {item.key}: 基底已包含目标译文（禁止重复写入）',
            )
            already_applied.append(item.key)
            expected_options[item.rule_id] = item.candidate_options
            continue
        require(
            current_lf == item.expected_options,
            f'#{item.index} {item.key}: 基底目标字段已被其他内容占用',
        )
        token = baseline_raw[site.start : site.end]
        replacement = rule_csv_token(token, site.value, item.candidate_options)
        edits.append((site, replacement))
        changes.append(Change(item.key, token, replacement))
        expected_options[item.rule_id] = item.candidate_options

    patched = splice(baseline_raw, edits)
    patched_rows = rule_rows(patched)
    require(list(base_rows) == list(patched_rows), '写入后规则 ID 或顺序发生变化')
    for rid, before_row in base_rows.items():
        expected_row = dict(before_row)
        if rid in expected_options:
            expected_row['options'] = expected_options[rid]
        require(patched_rows[rid] == expected_row, f'{rid}: 写入偏离预期字段')

    if changes:
        patched_sites = csv_sites(patched, RULES, OPTION_ITEM)
        require(patched_sites.keys() == base_sites.keys(), '写入后 CSV 字段键集合变化')
        reverse_edits = [(patched_sites[c.key], c.before) for c in changes]
        require(
            splice(patched, reverse_edits) == baseline_raw,
            '反向还原 8 个切片后与基底字节不相等',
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
        f'期望 {len(changes)} 个 CSV 单元格变更，实际 {diff_cells}',
    )

    added_receipts = tuple(
        ['csv', RULES, item.key, 'verified_write'] for item in manifest.approved
    )
    sites_tsv_rows = tuple((item.rule_id, 'options') for item in manifest.approved)
    return PatchResult(
        patched,
        tuple(changes),
        tuple(already_applied),
        added_receipts,
        sites_tsv_rows,
    )
