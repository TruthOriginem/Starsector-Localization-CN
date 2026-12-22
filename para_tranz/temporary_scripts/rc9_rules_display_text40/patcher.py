"""Exact CSV cell splicing and reverse-diff checks for the 9-row safe subset."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from typing import Protocol

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Site,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.guards import CONTROL_FIELDS
from para_tranz.temporary_scripts.rc9_rules_display_batch.patcher import (
    RULE_ITEM,
    format_rule_cell,
)
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text, rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import Change

from .manifest import ApprovedTextItem, require


class ApprovedTextManifest(Protocol):
    @property
    def approved(self) -> tuple[ApprovedTextItem, ...]: ...


@dataclass(frozen=True)
class PatchResult:
    patched_csv: str
    changes: tuple[Change, ...]
    added_receipts: tuple[list[str], ...]
    sites_tsv_rows: tuple[tuple[str, str], ...]


def apply_text40_subset(
    baseline_raw: str,
    stock_raw: str,
    manifest: ApprovedTextManifest,
    *,
    allow_already_applied: bool = False,
) -> PatchResult:
    """Splice approved $text cells into baseline rules.csv and check reversibility."""
    base_rows = rule_rows(baseline_raw)
    stock_rows = rule_rows(stock_raw)
    base_sites = csv_sites(baseline_raw, RULES, RULE_ITEM)

    edits: list[tuple[Site, str]] = []
    changes: list[Change] = []
    expected_texts: dict[str, str] = {}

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
        current_lf = normalize(site.value)
        if current_lf == item.approved_value:
            require(
                allow_already_applied,
                f'#{item.index} {item.key}: live 目标字段已被占用或与原版不符',
            )
            require(
                base_row['text'] == item.approved_value
                and stock_row['text'] == item.rc9_target,
                f'#{item.index} {item.key}: 幂等重放前提不符',
            )
            expected_texts[item.rule_id] = item.approved_value
            continue
        require(
            current_lf == base_row['text'] == stock_row['text'] == item.rc9_target,
            f'#{item.index} {item.key}: live 目标字段已被占用或与原版不符',
        )
        require(
            check_rule_text(stock_row['text'], item.approved_value) is None,
            f'#{item.index} {item.key}: 正文守卫失败',
        )
        token = baseline_raw[site.start : site.end]
        replacement = format_rule_cell(
            token, site.value, item.approved_value, allow_line_count_change=True
        )
        edits.append((site, replacement))
        changes.append(Change(item.key, token, replacement))
        expected_texts[item.rule_id] = item.approved_value

    patched = splice(baseline_raw, edits)
    patched_rows = rule_rows(patched)
    require(list(base_rows) == list(patched_rows), '写入后规则 ID 或顺序发生变化')
    for rid, before_row in base_rows.items():
        expected_row = dict(before_row)
        if rid in expected_texts:
            expected_row['text'] = expected_texts[rid]
        require(patched_rows[rid] == expected_row, f'{rid}: 写入偏离预期字段')

    if changes:
        patched_sites = csv_sites(patched, RULES, RULE_ITEM)
        require(patched_sites.keys() == base_sites.keys(), '写入后 CSV 字段键集合变化')
        reverse_edits = [(patched_sites[c.key], c.before) for c in changes]
        require(
            splice(patched, reverse_edits) == baseline_raw,
            f'反向还原 {len(changes)} 个切片后与基底字节不相等',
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
    expected_count = len(changes)
    require(
        diff_cells == expected_count,
        f'期望恰好 {expected_count} 个 CSV 单元格变更，实际 {diff_cells}',
    )

    added_receipts = tuple(
        ['csv', RULES, item.key, 'verified_write'] for item in manifest.approved
    )
    sites_tsv_rows = tuple((item.rule_id, 'text') for item in manifest.approved)
    return PatchResult(patched, tuple(changes), added_receipts, sites_tsv_rows)
