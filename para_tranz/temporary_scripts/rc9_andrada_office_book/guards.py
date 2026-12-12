"""Strict guards for the single extended-target text andradaOfficeBook1sd$text."""

from __future__ import annotations

from collections.abc import Mapping

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

SOURCE_RULE_ID = 'andradaOfficeBook1'
TARGET_RULE_ID = 'andradaOfficeBook1sd'
SOURCE_KEY_STR = f'rules.csv#{SOURCE_RULE_ID}$text'
TARGET_KEY_STR = f'rules.csv#{TARGET_RULE_ID}$text'
SOURCE_KEY: Key = ('csv', RULES, SOURCE_KEY_STR)
TARGET_KEY: Key = ('csv', RULES, TARGET_KEY_STR)
INVENTORY_INDEX = 10337

ENGLISH_TEXT = '"Excellent," $heOrShe says with a decisive nod.'
CHINESE_TEXT = '"很好。" $heOrShe坚定地点了点头。'

ANDRADA_REPLIES_TRIGGER = 'AndradaOfficeReplies'
ANDRADA_REPLIES_BUCKET = (
    'defaultAndradaOfficeReplies1',
    'defaultAndradaOfficeReplies2',
    'defaultAndradaOfficeReplies3',
    'defaultAndradaOfficeReplies4',
    'defaultAndradaOfficeReplies5',
)
CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')

WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'defaultAndradaOfficeReplies1': {
        'id': 'defaultAndradaOfficeReplies1',
        'trigger': ANDRADA_REPLIES_TRIGGER,
        'conditions': '!$askedTalkAndrada',
        'script': '',
    },
    'defaultAndradaOfficeReplies2': {
        'id': 'defaultAndradaOfficeReplies2',
        'trigger': ANDRADA_REPLIES_TRIGGER,
        'conditions': '!$askedPetitionAndrada',
        'script': '',
    },
    'defaultAndradaOfficeReplies3': {
        'id': 'defaultAndradaOfficeReplies3',
        'trigger': ANDRADA_REPLIES_TRIGGER,
        'conditions': '!$askedServeMe',
        'script': '',
    },
    'defaultAndradaOfficeReplies4': {
        'id': 'defaultAndradaOfficeReplies4',
        'trigger': ANDRADA_REPLIES_TRIGGER,
        'conditions': '!$askedServeAndrada',
        'script': '',
    },
    'defaultAndradaOfficeReplies5': {
        'id': 'defaultAndradaOfficeReplies5',
        'trigger': ANDRADA_REPLIES_TRIGGER,
        'conditions': '',
        'script': 'SetShortcut cutCommLinkPolite "ESCAPE"',
    },
    'andradaOfficeBook': {
        'id': 'andradaOfficeBook',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == andradaOffice_book',
        'script': (
            '$askedServeAndrada = true 1\n'
            'SetTooltip andradaOffice_book1 "Let the man hear what he so obviously '
            "wants to hear from you. It's not like you're going to read the "
            'long-winded ramblings of Philip Andrada - unless an INTSEC officer '
            'was holding a gun to your head.\\n\\nEven then."\n'
            'SetTooltip andradaOffice_book1sd "And you mean to; perhaps there is '
            'wisdom and power to be gained from Andrada\'s philosophy..."'
        ),
        'options': (
            'andradaOffice_book2:"Uh, thanks."\n'
            'andradaOffice_book1:"I\'ll be sure to study it. Constantly." (lie)\n'
            'andradaOffice_book1sd:"I\'ll be sure to study it. Constantly."'
        ),
        'notes': '',
    },
    'andradaOfficeBook1': {
        'id': 'andradaOfficeBook1',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == andradaOffice_book1',
        'script': 'FireAll AndradaOfficeReplies',
        'options': '',
        'notes': '',
    },
    'andradaOfficeBook1sd': {
        'id': 'andradaOfficeBook1sd',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == andradaOffice_book1sd',
        'script': (
            '$player.sd_trueBeliever++\n'
            'AddTextSmall "Pledged to study the wisdom of Philip Andrada" highlight\n'
            'FireAll AndradaOfficeReplies'
        ),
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
        source=ENGLISH_TEXT,
        translation=CHINESE_TEXT,
    )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Confirm the exact RC8 source/translation, shared replies, and RC9 controls."""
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
        require(
            tuple(
                rid
                for rid, row in rows.items()
                if row.get('trigger') == ANDRADA_REPLIES_TRIGGER
            )
            == ANDRADA_REPLIES_BUCKET,
            f'{label}: {ANDRADA_REPLIES_TRIGGER} 触发桶成员或顺序漂移',
        )
    require(
        original[SOURCE_RULE_ID].get('text') == ENGLISH_TEXT
        and localization[SOURCE_RULE_ID].get('text') == CHINESE_TEXT
        and stock[SOURCE_RULE_ID].get('text') == ENGLISH_TEXT,
        f'{SOURCE_RULE_ID}$text 原文或旧译与预期见证不符',
    )
    require(
        not check_rule_text(ENGLISH_TEXT, CHINESE_TEXT)
        and VARIABLE.findall(ENGLISH_TEXT)
        == VARIABLE.findall(CHINESE_TEXT)
        == ['$heOrShe'],
        '正文变量或标记守卫未通过',
    )
    for rid in ANDRADA_REPLIES_BUCKET:
        for field in CONTROL_FIELDS:
            require(
                original[rid].get(field)
                == localization[rid].get(field)
                == stock[rid].get(field),
                f'下游规则 {rid}.{field} 在 RC8 与 RC9 之间发生漂移',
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
        rid for rid, row in stock.items() if row.get('text') == ENGLISH_TEXT
    )
    require(
        publishers == (SOURCE_RULE_ID, TARGET_RULE_ID),
        f'RC9 原版同文正文规则集合偏离预期：{publishers}',
    )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Audit hook for andradaOfficeBook1$text -> andradaOfficeBook1sd$text."""
    entry = inventory.get(SOURCE_KEY)
    require(entry is not None, f'盘点缺少旧键：{SOURCE_KEY}')
    assert entry is not None
    require(
        entry.status == 'same_key_same_source_candidate'
        and normalize(entry.source) == ENGLISH_TEXT
        and normalize(entry.translation) == CHINESE_TEXT
        and normalize(entry.target or '') == ENGLISH_TEXT,
        f'{SOURCE_KEY}: 盘点记录与原值/旧译不符',
    )
    require(TARGET_KEY not in inventory, f'{TARGET_KEY} 不得直接出现在旧版盘点中')
    require(SOURCE_KEY in receipts, f'旧键 {SOURCE_KEY} 缺少既有写入回执')

    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        require(
            tuple(
                rid
                for rid, row in rows.items()
                if row.get('trigger') == ANDRADA_REPLIES_TRIGGER
            )
            == ANDRADA_REPLIES_BUCKET,
            f'{label}: {ANDRADA_REPLIES_TRIGGER} 触发桶成员或顺序偏离预期',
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
        stock[SOURCE_RULE_ID].get('text') == ENGLISH_TEXT
        and overlay[SOURCE_RULE_ID].get('text') == CHINESE_TEXT,
        f'{SOURCE_RULE_ID}$text 原文或隔离层译文漂移',
    )
    require(
        stock[TARGET_RULE_ID].get('text') == ENGLISH_TEXT,
        f'{TARGET_RULE_ID}$text 原版正文偏离见证',
    )
    target_row_stock = stock[TARGET_RULE_ID]
    target_row_overlay = overlay[TARGET_RULE_ID]
    for field in ('id', 'trigger', 'conditions', 'script', 'options', 'notes'):
        require(
            target_row_stock.get(field) == target_row_overlay.get(field),
            f'{TARGET_RULE_ID}.{field} 非正文字段发生变化',
        )

    expected_overlay = CHINESE_TEXT if TARGET_KEY in receipts else ENGLISH_TEXT
    require(
        target_row_overlay.get('text') == expected_overlay,
        f'{TARGET_RULE_ID}$text 隔离层内容与回执状态不符',
    )
    if TARGET_KEY in receipts:
        require(
            not check_rule_text(stock[TARGET_RULE_ID]['text'], expected_overlay)
            and VARIABLE.findall(stock[TARGET_RULE_ID]['text'])
            == VARIABLE.findall(expected_overlay)
            == ['$heOrShe'],
            f'{TARGET_RULE_ID}$text 未通过正文或变量守卫',
        )
