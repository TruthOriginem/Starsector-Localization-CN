"""Exact source, receipt and script guards for the isolated 18-key batch."""

import json
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

INDICES = {
    671,
    863,
    891,
    893,
    895,
    916,
    918,
    933,
    935,
    937,
    943,
    945,
    1734,
    2284,
    2301,
    2307,
    2327,
    2525,
}


def approvals():
    rows = json.loads(
        Path(__file__).with_name('manifest.json').read_text(encoding='utf-8')
    )
    if len(rows) != 18 or {r['index'] for r in rows} != INDICES:
        raise ReviewRequired('AddTextSmall 清单索引不符')
    result = [Approval(r['key'], r['id'], r['source'], r['translation']) for r in rows]
    if len({a.key for a in result}) != 18 or any(
        a.key != f'rules.csv#{a.rule_id}$script'
        or not a.source
        or not a.translation
        or a.source == a.translation
        for a in result
    ):
        raise ReviewRequired('AddTextSmall 清单键或内容不符')
    return result


def verify_overlay(stock, overlay, receipts):
    for a in approvals():
        key = ('csv', RULES, a.key)
        if stock[a.rule_id]['script'] != a.source:
            raise ReviewRequired(f'{a.key}：原文不符')
        expected = a.translation if key in receipts else a.source
        if overlay[a.rule_id]['script'] != expected:
            raise ReviewRequired(f'{a.key}：译文或回执不符')
