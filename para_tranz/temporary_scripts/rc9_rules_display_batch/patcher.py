"""Exact CSV cell splicing and reverse-diff checks for the 74-row display batch."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from para_tranz.temporary_scripts.migrate_data_batch import (
    NEWLINE,
    RULES,
    ReviewRequired,
    Site,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    rule_rows,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Change,
    rule_csv_token,
)
from para_tranz.utils.mapping import CsvMapItem

from .guards import CONTROL_FIELDS
from .manifest import BatchManifest, require

RULE_ITEM = CsvMapItem('csv', RULES, 'id', ['text', 'options'])


@dataclass(frozen=True)
class PatchResult:
    patched_csv: str
    changes: tuple[Change, ...]
    added_receipts: tuple[list[str], ...]
    sites_tsv_rows: tuple[tuple[str, str], ...]


def format_rule_cell(
    token: str, current: str, approved_lf: str, *, allow_line_count_change: bool
) -> str:
    """Encode a replacement CSV cell while preserving physical newline conventions."""
    separators = NEWLINE.findall(current)
    lines = approved_lf.split('\n')
    if len(lines) == len(separators) + 1:
        return rule_csv_token(token, current, approved_lf)
    if not allow_line_count_change:
        raise ReviewRequired('写入将改变规则单元格的实际行数')
    # Pure narrative paragraph splits in $text keep identical OR branch boundaries.
    require(
        len(rule_text_alternatives(normalize(current)))
        == len(rule_text_alternatives(approved_lf)),
        '换行变化的正文不得改变 OR 分支数量',
    )
    sep = separators[0] if separators and len(set(separators)) == 1 else '\r\n'
    value = sep.join(lines)
    if token.startswith('"') or any(c in value for c in ',"\r\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def apply_display_batch(
    baseline_raw: str, stock_raw: str, manifest: BatchManifest
) -> PatchResult:
    """Splice all 74 approved cells into baseline rules.csv and verify reversibility."""
    base_rows = rule_rows(baseline_raw)
    stock_rows = rule_rows(stock_raw)
    base_sites = csv_sites(baseline_raw, RULES, RULE_ITEM)

    edits: list[tuple[Site, str]] = []
    changes: list[Change] = []
    expected_values: dict[tuple[str, str], str] = {}

    for item in manifest.approved_items:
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
        require(
            current_lf
            == base_row[item.field]
            == stock_row[item.field]
            == item.rc9_target
            and current_lf != item.approved_value,
            f'#{item.index} {item.key}: live 目标字段已被占用或与原版不符',
        )
        token = baseline_raw[site.start : site.end]
        replacement = format_rule_cell(
            token,
            site.value,
            item.approved_value,
            allow_line_count_change=(item.field == 'text'),
        )
        edits.append((site, replacement))
        changes.append(Change(item.key, token, replacement))
        expected_values[(item.rule_id, item.field)] = item.approved_value

    patched = splice(baseline_raw, edits)
    patched_rows = rule_rows(patched)
    require(list(base_rows) == list(patched_rows), '写入后规则 ID 或顺序发生变化')
    for rid, before_row in base_rows.items():
        expected_row = dict(before_row)
        for field in ('options', 'text'):
            if (rid, field) in expected_values:
                expected_row[field] = expected_values[(rid, field)]
        require(patched_rows[rid] == expected_row, f'{rid}: 写入偏离预期字段')

    patched_sites = csv_sites(patched, RULES, RULE_ITEM)
    require(patched_sites.keys() == base_sites.keys(), '写入后 CSV 字段键集合变化')
    reverse_edits = [(patched_sites[c.key], c.before) for c in changes]
    require(
        splice(patched, reverse_edits) == baseline_raw,
        '反向还原 74 个切片后与基底字节不相等',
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
    require(diff_cells == 74, f'期望恰好 74 个 CSV 单元格变更，实际 {diff_cells}')

    added_receipts = tuple(
        ['csv', RULES, item.key, 'verified_write'] for item in manifest.approved_items
    )
    sites_tsv_rows = tuple(
        (item.rule_id, item.field) for item in manifest.approved_items
    )
    return PatchResult(patched, tuple(changes), added_receipts, sites_tsv_rows)
