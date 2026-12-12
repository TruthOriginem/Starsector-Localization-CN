"""Strict guards for the single extended-target option InesisZGRhubTurnIn$options."""

from __future__ import annotations

from collections.abc import Mapping

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import check_options
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

SOURCE_RULE_ID = 'ZGRtechPlayerHasOption'
TARGET_RULE_ID = 'InesisZGRhubTurnIn'
SOURCE_KEY_STR = f'rules.csv#{SOURCE_RULE_ID}$options'
TARGET_KEY_STR = f'rules.csv#{TARGET_RULE_ID}$options'
SOURCE_KEY: Key = ('csv', RULES, SOURCE_KEY_STR)
TARGET_KEY: Key = ('csv', RULES, TARGET_KEY_STR)
INVENTORY_INDEX = 10005

ENGLISH_OPTION = '0:zgr_techSelectCargo:Select specimens to turn in'
CHINESE_OPTION = '0:zgr_techSelectCargo:选择上交的样本'

DOWNSTREAM_RULE_ID = 'ZGRtechNeverMindOptionSelected'
INESIS_HUB_BUCKET = (
    'InesisZGRhubTurnIn',
    'InesisZGRhubBack',
    'InesisZGRhubAutoExit',
)
CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')

WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'InesisZGRhubStart': {
        'id': 'InesisZGRhubStart',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == inesis_zgrHubStart',
        'script': 'FireAll InesisZGRhubOpts',
    },
    'InesisZGRhubTurnIn': {
        'id': 'InesisZGRhubTurnIn',
        'trigger': 'InesisZGRhubOpts',
        'conditions': 'ZGRTurnIn playerHasSellableItems',
        'script': '',
        'text': '',
        'notes': '',
    },
    'InesisZGRhubBack': {
        'id': 'InesisZGRhubBack',
        'trigger': 'InesisZGRhubOpts',
        'conditions': '',
        'script': '',
        'text': '',
        'notes': '',
    },
    'InesisZGRhubAutoExit': {
        'id': 'InesisZGRhubAutoExit',
        'trigger': 'InesisZGRhubOpts',
        'conditions': '!ZGRTurnIn playerHasSellableItems',
        'script': 'FireAll PopulateOptions',
    },
    'InesisZGRstartOptSel': {
        'id': 'InesisZGRstartOptSel',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == inesis_zgrTold',
        'script': '$ZGRtoldMe = true\n$didInesisIntro = true\nFireAll InesisZGRhubOpts',
    },
    'ZGRtechPlayerHasOption': {
        'id': 'ZGRtechPlayerHasOption',
        'trigger': 'PopulateZGRturnInOpts',
        'conditions': '',
        'script': '',
        'text': '',
        'notes': '',
    },
    'ZGRtechPlayerHasOptionCheck': {
        'id': 'ZGRtechPlayerHasOptionCheck',
        'trigger': 'PopulateZGRturnInOpts',
        'conditions': '!ZGRTurnIn playerHasSellableItems',
    },
    'ZGRtechNeverMindOptionSelected': {
        'id': 'ZGRtechNeverMindOptionSelected',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == zgr_techSelectCargo',
        'script': 'ZGRTurnIn selectSellableItems',
        'text': '',
        'options': '',
        'notes': '',
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def approval() -> Approval:
    return Approval(
        key=TARGET_KEY_STR,
        rule_id=TARGET_RULE_ID,
        source=ENGLISH_OPTION,
        translation=CHINESE_OPTION,
    )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Confirm the exact RC8 source/translation, shared downstream, and RC9 controls."""
    require(
        TARGET_RULE_ID not in original and TARGET_RULE_ID not in localization,
        f'{TARGET_RULE_ID} 不得在 RC8 原版或旧译中存在',
    )
    for label, rows in (
        ('RC8 原文', original),
        ('RC8 旧译', localization),
        ('RC9 原版', stock),
    ):
        require(SOURCE_RULE_ID in rows, f'{label}缺少源规则 {SOURCE_RULE_ID}')
        require(DOWNSTREAM_RULE_ID in rows, f'{label}缺少下游规则 {DOWNSTREAM_RULE_ID}')
    require(
        original[SOURCE_RULE_ID].get('options') == ENGLISH_OPTION
        and localization[SOURCE_RULE_ID].get('options') == CHINESE_OPTION
        and stock[SOURCE_RULE_ID].get('options') == ENGLISH_OPTION,
        'ZGRtechPlayerHasOption$options 原文或旧译与预期见证不符',
    )
    require(
        not check_options(ENGLISH_OPTION, CHINESE_OPTION),
        '选项前缀、动作 ID 或格式守卫未通过',
    )
    require(
        original[DOWNSTREAM_RULE_ID]
        == localization[DOWNSTREAM_RULE_ID]
        == stock[DOWNSTREAM_RULE_ID],
        f'下游规则 {DOWNSTREAM_RULE_ID} 在 RC8 与 RC9 之间发生漂移',
    )
    require(
        tuple(
            rid
            for rid, row in stock.items()
            if row.get('trigger') == 'InesisZGRhubOpts'
        )
        == INESIS_HUB_BUCKET,
        'RC9 InesisZGRhubOpts 触发桶成员或顺序漂移',
    )
    for rid, expected in WITNESS_CONTROLS.items():
        row = stock.get(rid)
        require(row is not None, f'RC9 缺少控制见证规则：{rid}')
        assert row is not None
        for field, value in expected.items():
            require(
                row.get(field) == value,
                f'RC9 控制见证 {rid}.{field} 与预期不符',
            )
    publishers = tuple(
        rid
        for rid, row in stock.items()
        if ENGLISH_OPTION in row.get('options', '').splitlines()
    )
    require(
        publishers == (TARGET_RULE_ID, SOURCE_RULE_ID),
        f'RC9 原版同文选项发布者集合偏离预期：{publishers}',
    )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Audit hook for ZGRtechPlayerHasOption$options -> InesisZGRhubTurnIn$options."""
    entry = inventory.get(SOURCE_KEY)
    require(entry is not None, f'盘点缺少旧键：{SOURCE_KEY}')
    assert entry is not None
    require(
        entry.status == 'review_rule_action_or_markup'
        and normalize(entry.source) == ENGLISH_OPTION
        and normalize(entry.translation) == CHINESE_OPTION
        and normalize(entry.target or '') == ENGLISH_OPTION,
        f'{SOURCE_KEY}: 盘点记录与原值/旧译不符',
    )
    require(TARGET_KEY not in inventory, f'{TARGET_KEY} 不得直接出现在旧版盘点中')
    require(SOURCE_KEY in receipts, f'旧键 {SOURCE_KEY} 缺少既有写入回执')

    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        require(
            tuple(
                rid
                for rid, row in rows.items()
                if row.get('trigger') == 'InesisZGRhubOpts'
            )
            == INESIS_HUB_BUCKET,
            f'{label}: InesisZGRhubOpts 触发桶成员或顺序偏离预期',
        )
        for rid, expected in WITNESS_CONTROLS.items():
            row = rows.get(rid)
            require(row is not None, f'{label}: 缺少规则 {rid}')
            assert row is not None
            for field in CONTROL_FIELDS:
                if field in expected:
                    require(
                        row.get(field) == expected[field],
                        f'{label}: {rid}.{field} 控制字段发生漂移',
                    )
            for field, value in expected.items():
                if field not in CONTROL_FIELDS:
                    require(
                        row.get(field) == value,
                        f'{label}: {rid}.{field} 见证字段发生漂移',
                    )

    require(
        stock[SOURCE_RULE_ID].get('options') == ENGLISH_OPTION
        and overlay[SOURCE_RULE_ID].get('options') == CHINESE_OPTION,
        f'{SOURCE_RULE_ID}$options 原文或隔离层译文漂移',
    )
    require(
        stock[TARGET_RULE_ID].get('options') == ENGLISH_OPTION,
        f'{TARGET_RULE_ID}$options 原版选项偏离见证',
    )
    target_row_stock = stock[TARGET_RULE_ID]
    target_row_overlay = overlay[TARGET_RULE_ID]
    for field in ('id', 'trigger', 'conditions', 'script', 'text', 'notes'):
        require(
            target_row_stock.get(field) == target_row_overlay.get(field),
            f'{TARGET_RULE_ID}.{field} 非选项字段发生变化',
        )

    expected_overlay = CHINESE_OPTION if TARGET_KEY in receipts else ENGLISH_OPTION
    require(
        target_row_overlay.get('options') == expected_overlay,
        f'{TARGET_RULE_ID}$options 隔离层内容与回执状态不符',
    )
    if TARGET_KEY in receipts:
        require(
            not check_options(stock[TARGET_RULE_ID]['options'], expected_overlay),
            f'{TARGET_RULE_ID}$options 未通过选项守卫',
        )
