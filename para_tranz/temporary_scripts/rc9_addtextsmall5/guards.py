"""Exact source, receipt and script guards for the isolated 5-key batch2."""

import json
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

INDICES = {
    3733,
    3920,
    4100,
    4146,
    4157,
}


def approvals():
    rows = json.loads(
        Path(__file__).with_name('manifest.json').read_text(encoding='utf-8')
    )
    if len(rows) != 5 or {r['index'] for r in rows} != INDICES:
        raise ReviewRequired('AddTextSmall 第二批清单索引不符')
    result = [Approval(r['key'], r['id'], r['source'], r['translation']) for r in rows]
    if len({a.key for a in result}) != 5 or any(
        a.key != f'rules.csv#{a.rule_id}$script'
        or not a.source
        or not a.translation
        or a.source == a.translation
        for a in result
    ):
        raise ReviewRequired('AddTextSmall 第二批清单键或内容不符')
    return result


def verify_legacy_sources(
    original: dict[str, dict[str, str]],
    translated: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
) -> None:
    for a in approvals():
        old_row = original.get(a.rule_id, {})
        zh_row = translated.get(a.rule_id, {})
        rc9_row = stock.get(a.rule_id, {})
        if (
            old_row.get('script') != a.source
            or rc9_row.get('script') != a.source
            or zh_row.get('script') != a.translation
            or any(
                old_row[field] != rc9_row[field]
                for field in ('id', 'trigger', 'conditions', 'notes')
            )
        ):
            raise ReviewRequired(f'{a.key}：RC8 原文、旧译或 RC9 控制字段不符')


def verify_overlay(stock, overlay, receipts):
    for a in approvals():
        key = ('csv', RULES, a.key)
        if stock[a.rule_id]['script'] != a.source:
            raise ReviewRequired(f'{a.key}：原文不符')
        expected = a.translation if key in receipts else a.source
        if overlay[a.rule_id]['script'] != expected:
            raise ReviewRequired(f'{a.key}：译文或回执不符')
