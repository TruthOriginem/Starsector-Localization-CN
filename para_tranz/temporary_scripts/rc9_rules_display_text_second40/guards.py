"""Single-purpose audit and live guards for the second 40-item rules.csv $text slice."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize
from para_tranz.temporary_scripts.rc9_rule_options_review20.guards import (
    PENDING_RESOLUTION,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.guards import CONTROL_FIELDS
from para_tranz.temporary_scripts.rc9_rules_display_text40.guards import (
    verify_approved_text_overlay,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import require
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text

from .manifest import Second40Manifest, load_second40_manifest

Key = tuple[str, str, str]
FIELDS = ('kind', 'path', 'key', 'status', 'source', 'translation', 'target')


def verify_canonical_binding(
    manifest: Second40Manifest,
    canonical: Sequence[Sequence[Any]],
    mapped: Sequence[Mapping[str, Any]],
    *,
    require_pending: bool = True,
) -> None:
    """Bind all 40 items against canonical 7-column inventory and audit rows."""
    for item in (*manifest.approved, *manifest.held):
        expected_seven = [
            'csv',
            RULES,
            item.key,
            'same_key_same_source_candidate',
            item.rc9_target,
            item.old_translation,
            item.rc9_target,
        ]
        canon_row = [
            normalize(v) if isinstance(v, str) else v for v in canonical[item.index]
        ]
        require(
            canon_row == expected_seven,
            f'#{item.index} {item.key}: canonical 七字段与第二组 40 证据不一致',
        )
        mapped_row = mapped[item.index]
        mapped_seven = [
            normalize(val) if isinstance(val := mapped_row.get(f), str) else val
            for f in FIELDS
        ]
        require(
            mapped_seven == expected_seven,
            f'#{item.index} {item.key}: mapped-dispositions 七字段漂移',
        )
        if require_pending:
            require(
                mapped_row.get('resolution') == PENDING_RESOLUTION,
                f'#{item.index} {item.key}: 基线审计状态非 pending',
            )


def verify_live_candidate_rows(
    manifest: Second40Manifest,
    stock_rows: Mapping[str, Mapping[str, str]],
    live_rows: Mapping[str, Mapping[str, str]],
    old_rows: Mapping[str, Mapping[str, str]],
    loc_rows: Mapping[str, Mapping[str, str]],
) -> None:
    """Verify baseline live rows for the 4 approved and 36 held $text entries."""
    for item in manifest.approved:
        stock_row = stock_rows.get(item.rule_id)
        live_row = live_rows.get(item.rule_id)
        old_row = old_rows.get(item.rule_id)
        loc_row = loc_rows.get(item.rule_id)
        require(
            stock_row is not None
            and live_row is not None
            and old_row is not None
            and loc_row is not None,
            f'#{item.index} {item.key}: 缺少 RC8/RC9/live 规则行',
        )
        assert (
            stock_row is not None
            and live_row is not None
            and old_row is not None
            and loc_row is not None
        )
        require(
            old_row.get('text') == item.old_source
            and loc_row.get('text') == item.old_translation
            and stock_row.get('text') == item.rc9_target
            and live_row.get('text') == item.rc9_target
            and live_row.get('text') != item.approved_value,
            f'#{item.index} {item.key}: 原文、旧译、RC9 目标或 live 未占用前提不符',
        )
        for ctrl in (*CONTROL_FIELDS, 'options', 'notes'):
            require(
                old_row.get(ctrl) == stock_row.get(ctrl),
                f'#{item.index} {item.key}: RC8 与 RC9 字段 {ctrl} 发生非预期变更',
            )
        for ctrl in (*CONTROL_FIELDS, 'notes'):
            require(
                stock_row.get(ctrl) == live_row.get(ctrl),
                f'#{item.index} {item.key}: '
                f'控制或备注字段 {ctrl} 在 live 与 stock 间不一致',
            )

    for hold in manifest.held:
        stock_row = stock_rows.get(hold.rule_id)
        live_row = live_rows.get(hold.rule_id)
        require(
            stock_row is not None
            and live_row is not None
            and stock_row.get('text') == hold.rc9_target
            and live_row.get('text') == hold.rc9_target,
            f'#{hold.index} {hold.key}: 留审规则 text 不得被修改或偏离 RC9 原文',
        )


def _verify_narrow_rule_witnesses(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
) -> None:
    """Enforce script/highlight/dispatch invariants on the 4 approved rules."""
    for rid in ('customsInspectionResultToll', 'customsInspectionResultTollFine'):
        s_row, o_row = stock[rid], overlay[rid]
        require(
            'SetTextHighlights $entity.tollAmount' in o_row['script']
            and 'FireAll CustomsInspectionPayOptions' in o_row['script']
            and o_row['script'] == s_row['script'],
            f'{rid}: 关税高亮或选项派发脚本异常',
        )
        require(
            ' $tollAmount ' in o_row['text'],
            f'{rid}: 中文译文缺少 $tollAmount 两侧空格边界（将导致 oO0o 高亮失效）',
        )

    r1677 = overlay['lppEnding4d']
    require(
        r1677['script']
        == '$option = lpp_ending4makeTea 0\nFireBest DialogOptionSelected',
        'lppEnding4d: 多跳派发脚本与审定见证不符',
    )
    for hop in ('lppEnding4makeTea', 'lppEnding5blind'):
        require(
            hop in stock
            and hop in overlay
            and all(
                stock[hop].get(ctrl) == overlay[hop].get(ctrl)
                for ctrl in CONTROL_FIELDS
            ),
            f'lppEnding4d: 下游多跳规则 {hop} 缺失或控制字段漂移',
        )

    r2132 = overlay['lppHesperusBarEventSel']
    require(
        'DoCanAffordCheck 2000 lpp_hesperusShrineSneakBribe false' in r2132['script']
        and 'SetTextHighlights 2,000' in r2132['script'],
        'lppHesperusBarEventSel: Hesperus 余额判定或高亮脚本与审定见证不符',
    )


def verify_second40_text_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: Second40Manifest | None = None,
) -> None:
    """Audit hook: enforce exact 4 writes, untouched 36 holds, and narrow guards."""
    loaded = manifest if manifest is not None else load_second40_manifest()
    held_receipts = loaded.held_keys & receipts
    require(
        not held_receipts,
        f'第二组 40 项留审条目不得写入回执：{sorted(held_receipts)[:3]}',
    )
    active = verify_approved_text_overlay(
        inventory,
        stock,
        overlay,
        receipts,
        approved=loaded.approved,
        batch_label='第二组 40 项同源正文 4 写入批次',
    )
    if not active:
        return

    for item in loaded.approved:
        require(
            stock[item.rule_id].get('notes') == overlay[item.rule_id].get('notes'),
            f'{item.key}: overlay notes 偏离 stock',
        )
    for hold in loaded.held:
        stock_row = stock.get(hold.rule_id)
        overlay_row = overlay.get(hold.rule_id)
        require(
            stock_row is not None and overlay_row is not None,
            f'{hold.key}: stock 或 overlay 缺少留审规则 {hold.rule_id}',
        )
        assert stock_row is not None and overlay_row is not None
        require(
            overlay_row.get('text') == stock_row.get('text') == hold.rc9_target,
            f'{hold.key}: 留审规则正文被修改',
        )
    for cn_hold in loaded.cn_omission_held:
        require(
            check_rule_text(cn_hold.rc9_target, cn_hold.old_translation) is not None,
            f'{cn_hold.key}: check_rule_text 不得对省译留审条目全局放宽',
        )
    _verify_narrow_rule_witnesses(stock, overlay)
