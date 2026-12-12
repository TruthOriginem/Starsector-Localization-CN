"""Exact two-cell ANH amount reuse guard for the full audit."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

DATA = json.loads(Path(__file__).with_name('manifest.json').read_text(encoding='utf-8'))
ITEMS = DATA['items']
KEYS = tuple(('csv', RULES, x['key']) for x in ITEMS)
IDS = tuple(x['key'].split('#', 1)[1].split('$', 1)[0] for x in ITEMS)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def approvals() -> list[Approval]:
    return [
        Approval(x['key'], rid, x['source'], x['translation'])
        for x, rid in zip(ITEMS, IDS, strict=True)
    ]


def verify_audit_overlay(
    inventory: Mapping, stock: Mapping, overlay: Mapping, receipts: set
) -> None:
    """Require exact witnesses and a matching pair of source or receipted text."""
    require(
        len(ITEMS) == 2 and [x['index'] for x in ITEMS] == [11155, 11160],
        '清单编号错误',
    )
    require(IDS == ('anhCantinaTransport', 'anhCantinaChargeMore'), '清单规则错误')
    present = set(KEYS) & receipts
    require(len(present) in (0, 2), '两正文回执不成对')
    order = list(inventory)
    for item, rid, key in zip(ITEMS, IDS, KEYS, strict=True):
        require(
            len(order) > item['index']
            and order[item['index']] == key
            and key in inventory,
            f'{key}: 盘点索引漂移',
        )
        c = inventory[key]
        require(
            c.status == 'same_key_same_source_candidate'
            and c.source == item['source']
            and c.target == item['source']
            and c.translation == item['translation'],
            f'{key}: 盘点原文、旧译或状态漂移',
        )
        require(rid in stock and rid in overlay, f'{rid}: 缺少规则')
        s, o = stock[rid], overlay[rid]
        require(s.get('text') == item['source'], f'{rid}: 原版正文漂移')
        for field, value in item['stock'].items():
            require(s.get(field) == value, f'{rid}.{field}: 原版漂移')
            if field != 'options':
                require(o.get(field) == value, f'{rid}.{field}: 控制漂移')
        options_key = ('csv', RULES, f'rules.csv#{rid}$options')
        expected_options = (
            item['translated_options']
            if options_key in receipts
            else item['stock']['options']
        )
        require(o.get('options') == expected_options, f'{rid}: 配对选项或回执漂移')
        expected_text = item['translation'] if key in present else item['source']
        require(o.get('text') == expected_text, f'{rid}: 正文与回执不一致')
        require(
            item['translation'].count(' 10,000 ' if rid == IDS[0] else ' 17,000 ') == 1,
            f'{rid}: 金额边界漂移',
        )
    for rid, witness in DATA['witness'].items():
        require(rid in stock and rid in overlay, f'{rid}: 缺少路径见证')
        s, o = stock[rid], overlay[rid]
        for field in ('trigger', 'conditions'):
            require(
                s.get(field) == witness[field] and o.get(field) == witness[field],
                f'{rid}.{field}: 路径漂移',
            )
        require(s.get('script') == witness['script'], f'{rid}.script: 原版漂移')
        if 'action' in witness:
            for row in (s, o):
                options = row.get('options', '').splitlines()
                require(
                    len(options) == 1
                    and options[0].startswith(witness['action'] + ':'),
                    f'{rid}: 金额选项入口漂移',
                )
        expected = witness['script']
        if (
            rid.startswith('anhReward')
            and ('csv', RULES, f'rules.csv#{rid}$script') in receipts
        ):
            expected = (
                'AddTextSmall "给 Volturn 反抗军提供支援？" highlight\n'
                + expected.split('\n', 1)[1]
            )
        require(o.get('script') == expected, f'{rid}: 路径或报酬控制漂移')
