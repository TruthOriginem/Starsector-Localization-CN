"""Single-purpose guards for the 74-row RC9 rules.csv display batch."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text

from .manifest import (
    ApprovedItem,
    BatchManifest,
    load_manifest,
    require,
    verify_option_skeleton,
)

Key = tuple[str, str, str]
CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')
PENDING_RESOLUTION = {'status': 'pending', 'target': None, 'additional_targets': []}


def verify_canonical_binding(
    item: ApprovedItem,
    canonical_row: Sequence[Any],
    mapped_row: Mapping[str, Any],
    *,
    require_pending: bool = True,
) -> None:
    """Bind one approved entry against canonical 7-column inventory and audit row."""
    expected_seven = [
        'csv',
        RULES,
        item.key,
        'changed_source',
        item.old_source,
        item.old_translation,
        item.rc9_target,
    ]
    normalized_canon = [
        normalize(v) if isinstance(v, str) else v for v in canonical_row
    ]
    require(
        normalized_canon == expected_seven,
        f'#{item.index} {item.key}: canonical 七字段与固定输入不一致',
    )
    fields = ('kind', 'path', 'key', 'status', 'source', 'translation', 'target')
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
            f'#{item.index} {item.key}: live 审计目标已被占用',
        )


def verify_live_candidate_row(
    item: ApprovedItem,
    stock_row: Mapping[str, str],
    live_row: Mapping[str, str],
    old_row: Mapping[str, str],
    loc_row: Mapping[str, str],
) -> None:
    """Verify stock target, live unoccupied cell, RC8 donor/original, and controls."""
    field = item.field
    require(
        old_row.get(field) == item.old_source
        and loc_row.get(field) == item.old_translation
        and stock_row.get(field) == item.rc9_target
        and live_row.get(field) == item.rc9_target
        and live_row.get(field) != item.approved_value,
        f'#{item.index} {item.key}: 原文、旧译、RC9 目标或 live 未占用前提不符',
    )
    for ctrl in CONTROL_FIELDS:
        require(
            stock_row.get(ctrl) == live_row.get(ctrl),
            f'#{item.index} {item.key}: 控制字段 {ctrl} 在 live 与 stock 间不一致',
        )
    if field == 'options':
        verify_option_skeleton(
            stock_row['options'],
            loc_row['options'],
            item.approved_value,
            context=f'#{item.index} {item.key}',
        )
    else:
        require(
            item.approved_value == item.old_translation,
            f'#{item.index} {item.key}: 正文写入值偏离 canonical 旧译',
        )
        error = check_rule_text(stock_row['text'], item.approved_value)
        require(error is None, f'#{item.index} {item.key}: 正文守卫拦截: {error}')


def verify_batch_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: BatchManifest | None = None,
) -> None:
    """Audit hook: if any of the 74 keys appear in receipts, require full exactness."""
    loaded = manifest if manifest is not None else load_manifest()
    by_key = loaded.approved_by_key
    present = by_key.keys() & receipts
    if not present:
        return
    missing = by_key.keys() - present
    require(
        not missing,
        f'74 条纯显示批次回执不完整（缺失 {len(missing)} 条）：{sorted(missing)[:3]}',
    )
    for key, item in by_key.items():
        entry = inventory.get(key)
        require(entry is not None, f'{key}: 盘点缺失')
        assert entry is not None
        require(
            entry.status == 'changed_source'
            and normalize(entry.source) == item.old_source
            and normalize(entry.translation) == item.old_translation
            and normalize(entry.target or '') == item.rc9_target,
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
            expected = stock_row.get(ctrl)
            script_key = ('csv', RULES, f'rules.csv#{item.rule_id}$script')
            if (
                ctrl == 'script'
                and item.rule_id in ('GS_ADVENTURERS_cont2Sel', 'GS_ACADEMY_cont7Sel')
                and script_key in receipts
            ):
                require(
                    expected == '$salvageLeaveText = Leave 0'
                    and script_key in inventory
                    and inventory[script_key].translation
                    == '$salvageLeaveText = 离开 0',
                    f'{key}: 打捞退出脚本来源变化',
                )
                expected = inventory[script_key].translation
            require(
                expected == overlay_row.get(ctrl),
                f'{key}: overlay 控制字段 {ctrl} 偏离 stock',
            )
        field = item.field
        require(
            stock_row.get(field) == item.rc9_target,
            f'{key}: stock {field} 偏离固定目标',
        )
        require(
            overlay_row.get(field) == item.approved_value,
            f'{key}: overlay {field} 偏离已批准写入值',
        )
        if field == 'options':
            verify_option_skeleton(
                stock_row['options'],
                normalize(entry.translation),
                overlay_row['options'],
                context=item.key,
            )
        else:
            require(
                overlay_row['text'] == normalize(entry.translation),
                f'{key}: overlay 正文未严格使用 canonical 旧译',
            )
            error = check_rule_text(stock_row['text'], overlay_row['text'])
            require(error is None, f'{key}: 正文守卫拦截: {error}')
