"""Single-purpose audit guards for the 40-item same-source rules.csv $text batch."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from para_tranz.temporary_scripts.migrate_data_batch import Candidate, normalize
from para_tranz.temporary_scripts.rc9_rules_display_batch.guards import CONTROL_FIELDS
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
    repair_person_token_case,
)

from .manifest import (
    EXACT_APPROVED,
    ApprovedTextItem,
    Text40Manifest,
    load_text40_manifest,
    require,
)

Key = tuple[str, str, str]


def verify_approved_text_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    approved: Sequence[ApprovedTextItem],
    batch_label: str,
) -> bool:
    """Shared audit hook for approved same-source $text subsets; True if active."""
    by_key = {item.canonical_key: item for item in approved}
    present = by_key.keys() & receipts
    if not present:
        return False
    missing = by_key.keys() - present
    require(
        not missing,
        f'{batch_label}回执不完整（缺失 {len(missing)} 条）：{sorted(missing)[:3]}',
    )
    for key, item in by_key.items():
        entry = inventory.get(key)
        require(entry is not None, f'{key}: 盘点缺失')
        assert entry is not None
        require(
            entry.status == 'same_key_same_source_candidate'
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
            require(
                stock_row.get(ctrl) == overlay_row.get(ctrl),
                f'{key}: overlay 控制字段 {ctrl} 偏离 stock',
            )
        require(
            stock_row.get('text') == item.rc9_target,
            f'{key}: stock text 偏离固定目标',
        )
        actual_text = overlay_row.get('text')
        require(
            actual_text == item.approved_value,
            f'{key}: overlay text 偏离已批准写入值',
        )
        assert actual_text is not None
        error = check_rule_text(stock_row['text'], actual_text)
        require(error is None, f'{key}: 正文守卫拦截: {error}')
        require(
            VARIABLE.findall(stock_row['text']) == VARIABLE.findall(actual_text),
            f'{key}: 变量序列与 RC9 不一致',
        )
        if item.disposition == EXACT_APPROVED:
            require(
                actual_text == normalize(entry.translation),
                f'{key}: exact 项偏离 canonical 旧译',
            )
        else:
            repaired = repair_person_token_case(
                stock_row['text'], normalize(entry.translation), ''
            )
            require(
                repaired is not None and actual_text == normalize(repaired),
                f'{key}: 称谓大小写修复值与唯一规则不符',
            )
    return True


def verify_text40_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: Text40Manifest | None = None,
) -> None:
    """Audit hook: verify all 9 safe $text writes if any key appears in receipts."""
    loaded = manifest if manifest is not None else load_text40_manifest()
    verify_approved_text_overlay(
        inventory,
        stock,
        overlay,
        receipts,
        approved=loaded.approved,
        batch_label='40 项同源正文批次',
    )
