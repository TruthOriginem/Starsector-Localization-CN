"""Exact source, receipt and script guards for the isolated 9-key batch3."""

import json
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

INDICES = {
    4174,
    4272,
    4295,
    4413,
    5107,
    5379,
    5483,
    5496,
    5639,
}
HELD_RULE_ID = 'zig_encounterDesc1'
HELD_KEY = ('csv', RULES, f'rules.csv#{HELD_RULE_ID}$script')


def approvals() -> list[Approval]:
    """Load and validate the 9 approved AddTextSmall batch3 entries."""
    rows = json.loads(
        Path(__file__).with_name('manifest.json').read_text(encoding='utf-8')
    )
    if len(rows) != 9 or {r['index'] for r in rows} != INDICES:
        raise ReviewRequired('AddTextSmall 第三批清单索引不符')
    result = [Approval(r['key'], r['id'], r['source'], r['translation']) for r in rows]
    if len({a.key for a in result}) != 9 or any(
        a.key != f'rules.csv#{a.rule_id}$script'
        or not a.source
        or not a.translation
        or a.source == a.translation
        for a in result
    ):
        raise ReviewRequired('AddTextSmall 第三批清单键或内容不符')
    return result


def verify_legacy_sources(
    original: dict[str, dict[str, str]],
    translated: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
) -> None:
    """Verify RC8 source, RC8 translation, and RC9 non-display control fields."""
    for a in approvals():
        old_row = original.get(a.rule_id, {})
        zh_row = translated.get(a.rule_id, {})
        rc9_row = stock.get(a.rule_id, {})
        if (
            old_row.get('script') != a.source
            or rc9_row.get('script') != a.source
            or zh_row.get('script') != a.translation
            or any(
                old_row.get(field) != rc9_row.get(field)
                for field in ('id', 'trigger', 'conditions', 'notes')
            )
        ):
            raise ReviewRequired(f'{a.key}：RC8 原文、旧译或 RC9 控制字段不符')


def verify_overlay(stock, overlay, receipts) -> None:
    """Verify exact stock/overlay script state and keep #4899 held pending."""
    for a in approvals():
        key = ('csv', RULES, a.key)
        if stock[a.rule_id]['script'] != a.source:
            raise ReviewRequired(f'{a.key}：原文不符')
        expected = a.translation if key in receipts else a.source
        if overlay[a.rule_id]['script'] != expected:
            raise ReviewRequired(f'{a.key}：译文或回执不符')
    if HELD_KEY in receipts or (
        HELD_RULE_ID in stock
        and HELD_RULE_ID in overlay
        and overlay[HELD_RULE_ID]['script'] != stock[HELD_RULE_ID]['script']
    ):
        raise ReviewRequired(
            f'{HELD_KEY[2]}：受 display_batch 守卫冻结，不得写入或写回执'
        )
