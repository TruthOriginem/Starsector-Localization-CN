"""Audit guard for the fourth 40-row rules text slice."""

from para_tranz.temporary_scripts.rc9_rules_display_text40.guards import (
    verify_approved_text_overlay,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import require

from .manifest import load_fourth40_manifest


def verify_fourth40_overlay(inventory, stock, overlay, receipts):
    manifest = load_fourth40_manifest()
    require(not (manifest.held_keys & receipts), '第四组留审项不得写入回执')
    if not (manifest.approved_keys & receipts):
        return
    special = next(item for item in manifest.approved if item.index == 4935)
    raw = stock[special.rule_id]['text']
    require(
        raw.count('\udc92') == 2 and raw.replace('\udc92', "'") == special.rc9_target,
        '#4935 原版字段的两个 0x92 见证不符',
    )
    normalized_stock = dict(stock)
    normalized_stock[special.rule_id] = dict(
        stock[special.rule_id], text=special.rc9_target
    )
    active = verify_approved_text_overlay(
        inventory,
        normalized_stock,
        overlay,
        receipts,
        approved=manifest.approved,
        batch_label='第四组 40 项正文',
    )
    if active:
        for item in manifest.held:
            require(
                stock[item.rule_id]['text']
                == overlay[item.rule_id]['text']
                == item.rc9_target,
                f'{item.key}: 留审正文发生变化',
            )
        for item in manifest.approved:
            require(
                stock[item.rule_id]['notes'] == overlay[item.rule_id]['notes'],
                f'{item.key}: notes 发生变化',
            )
