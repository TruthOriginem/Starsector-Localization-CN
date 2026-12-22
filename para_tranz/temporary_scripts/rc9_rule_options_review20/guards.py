"""Single-purpose guards for the 20-key RC9 $options review batch."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize

from .manifest import (
    ApprovedOptionItem,
    Review20Manifest,
    load_manifest,
    require,
    verify_cleaned_option_skeleton,
)

Key = tuple[str, str, str]
CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')
PENDING_RESOLUTION = {'status': 'pending', 'target': None, 'additional_targets': []}
ELEK_100K_RULE_ID = 'gaDHOvisitElekAltIntroBusiness100k'
ELEK_100K_RECEIVER_ID = 'gaDHOvisitElekAltIntroPiracy'


def verify_canonical_binding(
    manifest: Review20Manifest,
    canonical: Sequence[Sequence[Any]],
    mapped: Sequence[Mapping[str, Any]],
    *,
    require_pending: bool = True,
) -> None:
    """Bind all 20 items against canonical 7-column inventory and audit rows."""
    fields = ('kind', 'path', 'key', 'status', 'source', 'translation', 'target')
    all_items = (*manifest.approved, *manifest.retired, *manifest.held)
    for item in all_items:
        expected_seven = [
            'csv',
            RULES,
            item.key,
            'review_rule_action_or_markup',
            item.old_source
            if isinstance(item, ApprovedOptionItem)
            else item.expected_options,
            item.old_translation,
            item.expected_options,
        ]
        canon_row = [
            normalize(v) if isinstance(v, str) else v for v in canonical[item.index]
        ]
        require(
            canon_row == expected_seven,
            f'#{item.index} {item.key}: canonical 七字段与 20 键证据不一致',
        )
        mapped_row = mapped[item.index]
        mapped_seven = [
            normalize(val) if isinstance(val := mapped_row.get(f), str) else val
            for f in fields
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
    manifest: Review20Manifest,
    stock_rows: Mapping[str, Mapping[str, str]],
    live_rows: Mapping[str, Mapping[str, str]],
    old_rows: Mapping[str, Mapping[str, str]],
    loc_rows: Mapping[str, Mapping[str, str]],
) -> None:
    """Verify baseline live rows for 8 approved, 3 retired, and 9 held items."""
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
            old_row.get('options') == item.old_source
            and loc_row.get('options') == item.old_translation
            and stock_row.get('options') == item.expected_options
            and live_row.get('options') == item.expected_options
            and live_row.get('options') != item.candidate_options,
            f'#{item.index} {item.key}: 原文、旧译、RC9 目标或 live 未占用前提不符',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                stock_row.get(ctrl) == live_row.get(ctrl),
                f'#{item.index} {item.key}: 控制字段 {ctrl} 在 live 与 stock 间不一致',
            )
        verify_cleaned_option_skeleton(
            stock_row['options'],
            item.candidate_options,
            context=f'#{item.index} {item.key}',
        )

    for retired in manifest.retired:
        stock_row = stock_rows.get(retired.rule_id)
        live_row = live_rows.get(retired.rule_id)
        require(
            stock_row is not None and live_row is not None,
            f'#{retired.index} {retired.key}: 核销规则本身必须仍存在且活跃',
        )
        assert stock_row is not None and live_row is not None
        require(
            bool(stock_row.get('trigger', '').strip()),
            f'#{retired.index} {retired.key}: 核销规则触发器为空',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                stock_row.get(ctrl) == live_row.get(ctrl),
                f'#{retired.index} {retired.key}: 核销规则控制字段 {ctrl} 漂移',
            )
        require(
            stock_row.get('options') == retired.expected_options
            and live_row.get('options') == retired.expected_options,
            f'#{retired.index} {retired.key}: 核销规则 options 不得改写或新增活跃选项',
        )

    for hold in manifest.held:
        stock_row = stock_rows.get(hold.rule_id)
        live_row = live_rows.get(hold.rule_id)
        require(
            stock_row is not None
            and live_row is not None
            and stock_row.get('options') == hold.expected_options
            and live_row.get('options') == hold.expected_options,
            f'#{hold.index} {hold.key}: 暂挂规则 options 状态异常',
        )


def verify_review20_options_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: Review20Manifest | None = None,
) -> None:
    """Audit hook: if any of the 8 keys appear in receipts, enforce full exactness."""
    loaded = manifest if manifest is not None else load_manifest()
    by_key = loaded.approved_by_key
    present = by_key.keys() & receipts
    if not present:
        return
    missing = by_key.keys() - present
    require(
        not missing,
        f'20 键专项 8 条孤立写入回执不完整（缺失 {len(missing)} 条）：'
        f'{sorted(missing)[:3]}',
    )
    for key, item in by_key.items():
        entry = inventory.get(key)
        require(entry is not None, f'{key}: 盘点缺失')
        assert entry is not None
        require(
            entry.status == 'review_rule_action_or_markup'
            and normalize(entry.source) == item.old_source
            and normalize(entry.translation) == item.old_translation
            and normalize(entry.target or '') == item.expected_options,
            f'{key}: 盘点记录漂移',
        )
        stock_row = stock.get(item.rule_id)
        overlay_row = overlay.get(item.rule_id)
        require(
            stock_row is not None and overlay_row is not None,
            f'{key}: stock 或 overlay 缺少规则 {item.rule_id}',
        )
        assert stock_row is not None and overlay_row is not None
        for ctrl in CONTROL_FIELDS:
            require(
                stock_row.get(ctrl) == overlay_row.get(ctrl),
                f'{key}: overlay 控制字段 {ctrl} 偏离 stock',
            )
        require(
            stock_row.get('options') == item.expected_options,
            f'{key}: stock options 偏离固定目标',
        )
        require(
            overlay_row.get('options') == item.candidate_options,
            f'{key}: overlay options 偏离已验证候选值',
        )
        verify_cleaned_option_skeleton(
            stock_row['options'],
            overlay_row['options'],
            context=item.key,
        )

    # Preserve #13112 Highlight "100k" script and deduction/hostile receiver logic.
    row_100k = overlay.get(ELEK_100K_RULE_ID)
    stock_100k = stock.get(ELEK_100K_RULE_ID)
    receiver = overlay.get(ELEK_100K_RECEIVER_ID)
    stock_receiver = stock.get(ELEK_100K_RECEIVER_ID)
    require(
        row_100k is not None
        and stock_100k is not None
        and row_100k.get('script') == stock_100k.get('script') == 'Highlight "100k"',
        f'{ELEK_100K_RULE_ID}: Highlight "100k" 脚本被意外修改',
    )
    require(
        receiver is not None
        and stock_receiver is not None
        and all(
            receiver.get(ctrl) == stock_receiver.get(ctrl) for ctrl in CONTROL_FIELDS
        ),
        f'{ELEK_100K_RECEIVER_ID}: #13112 接收规则控制逻辑被意外修改',
    )
