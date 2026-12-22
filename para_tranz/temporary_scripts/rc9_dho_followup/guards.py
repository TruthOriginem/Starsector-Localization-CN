"""Guard the array opening, investigation and return after rejecting Elek."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rc9_dho_array import guards as dho_array
from para_tranz.temporary_scripts.rule_data_guards import (
    check_options,
    check_rule_text,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]
RuleField = Literal['script', 'options', 'text']


@dataclass(frozen=True)
class TargetSpec:
    source_rule_id: str
    target_rule_id: str
    field: RuleField
    inventory_index: int
    inventory_status: str
    source: str
    translation: str

    @property
    def source_key_str(self) -> str:
        return f'rules.csv#{self.source_rule_id}${self.field}'

    @property
    def target_key_str(self) -> str:
        return f'rules.csv#{self.target_rule_id}${self.field}'

    @property
    def source_key(self) -> Key:
        return 'csv', RULES, self.source_key_str

    @property
    def target_key(self) -> Key:
        return 'csv', RULES, self.target_key_str

    def approval(self) -> Approval:
        return Approval(
            key=self.target_key_str,
            rule_id=self.target_rule_id,
            source=self.source,
            translation=self.translation,
        )


CONTINUE_SOURCE_ID = 'gaDHOjustFoundArray3e1'
CONTINUE_TARGET_ID = 'gaDHOjustFoundArray3alt1'
START_SOURCE_ID = 'gaDHOjustFoundArrayStart'
START_TARGET_ID = 'gaDHOjustFoundArrayStartDeniedE'
END_ELEK_SOURCE_ID = 'gaDHOjustFoundArrayEndElek'
END_ELEK_TARGET_ID = 'gaDHOjustFoundArrayEndElekB'

START_SCRIPT_EN = (
    'ShowDefaultVisual\n'
    'PrintDescription 1\n'
    'AddText "A routine scan shows that this sensor array has been modified."'
)
START_SCRIPT_ZH = (
    'ShowDefaultVisual\n'
    'PrintDescription 1\n'
    'AddText "常规扫描显示该传感器阵列已被改装。"'
)
START_OPTIONS_EN = (
    'gaDHO_justFoundArray0:Investigate the modifications\n100:defaultLeave:Leave'
)
START_OPTIONS_ZH = 'gaDHO_justFoundArray0:调查改装部件\n100:defaultLeave:离开'

END_ELEK_TEXT_EN = (
    'The Abyss is not a place to be trifled with. Better to get all the information '
    'you possibly can - to say nothing of stocking up on fuel and supplies - before '
    'finding out what lies in darkest hyperspace.'
)
END_ELEK_TEXT_ZH = (
    '深渊不容轻视。在探明超空间的最黑暗处究竟潜藏何物之前，'
    '最好尽可能收集所有情报 —— 更不用说还要储备充足的燃料与补给。'
)
END_ELEK_OPTIONS_EN = 'defaultLeave:Leave'
END_ELEK_OPTIONS_ZH = 'defaultLeave:离开'

SPECS: tuple[TargetSpec, ...] = (
    TargetSpec(
        source_rule_id=START_SOURCE_ID,
        target_rule_id=START_TARGET_ID,
        field='script',
        inventory_index=13017,
        inventory_status='review_rule_action_or_markup',
        source=START_SCRIPT_EN,
        translation=START_SCRIPT_ZH,
    ),
    TargetSpec(
        source_rule_id=START_SOURCE_ID,
        target_rule_id=START_TARGET_ID,
        field='options',
        inventory_index=13018,
        inventory_status='review_rule_action_or_markup',
        source=START_OPTIONS_EN,
        translation=START_OPTIONS_ZH,
    ),
    TargetSpec(
        source_rule_id=CONTINUE_SOURCE_ID,
        target_rule_id=CONTINUE_TARGET_ID,
        field='options',
        inventory_index=13028,
        inventory_status='review_rule_action_or_markup',
        source='gaDHO_justFoundArray3e2:Continue',
        translation='gaDHO_justFoundArray3e2:继续',
    ),
    TargetSpec(
        source_rule_id=END_ELEK_SOURCE_ID,
        target_rule_id=END_ELEK_TARGET_ID,
        field='text',
        inventory_index=13036,
        inventory_status='same_key_same_source_candidate',
        source=END_ELEK_TEXT_EN,
        translation=END_ELEK_TEXT_ZH,
    ),
    TargetSpec(
        source_rule_id=END_ELEK_SOURCE_ID,
        target_rule_id=END_ELEK_TARGET_ID,
        field='options',
        inventory_index=13037,
        inventory_status='review_rule_action_or_markup',
        source=END_ELEK_OPTIONS_EN,
        translation=END_ELEK_OPTIONS_ZH,
    ),
)

SOURCE_KEYS: tuple[Key, ...] = tuple(spec.source_key for spec in SPECS)
TARGET_KEYS: tuple[Key, ...] = tuple(spec.target_key for spec in SPECS)

CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')

SENSOR_ARRAY_OPEN_BUCKET = (
    'gaDHOarrayStart',
    START_TARGET_ID,
    START_SOURCE_ID,
)
END_ELEK_CHOICE_BUCKET = (
    END_ELEK_SOURCE_ID,
    END_ELEK_TARGET_ID,
)

WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'gaDHOarrayStart': {
        'id': 'gaDHOarrayStart',
        'trigger': 'OpenInteractionDialog',
        'conditions': (
            '$gaDHO_object score:1000\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == GO_TO_ARRAY'
        ),
        'script': 'ShowDefaultVisual\nPrintDescription 1',
    },
    START_TARGET_ID: {
        'id': START_TARGET_ID,
        'trigger': 'OpenInteractionDialog',
        'conditions': (
            '!$global.foundOneslaught\n'
            '$oneslaughtSensorArray score:100\n'
            '$global.gaDHO_inProgress\n'
            '$global.gaDHO_rejectedOffer'
        ),
        'text': '\n\n\n\n',
        'notes': '',
    },
    START_SOURCE_ID: {
        'id': START_SOURCE_ID,
        'trigger': 'OpenInteractionDialog',
        'conditions': (
            '!$global.foundOneslaught\n'
            '$oneslaughtSensorArray score:100\n'
            '!$global.gaDHO_inProgress'
        ),
        'text': '\n\n\n\n',
        'notes': '',
    },
    'gaDHOjustFoundArray0': {
        'id': 'gaDHOjustFoundArray0',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_justFoundArray0',
        'script': '',
    },
    CONTINUE_SOURCE_ID: {
        'id': CONTINUE_SOURCE_ID,
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_justFoundArray3\n$global.gaIntro2_missionCompleted'
        ),
        'script': '',
    },
    CONTINUE_TARGET_ID: {
        'id': CONTINUE_TARGET_ID,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_justFoundArray3\n$global.gaDHO_rejectedOffer',
        'script': '',
    },
    'gaDHOjustFoundArray3e2': {
        'id': 'gaDHOjustFoundArray3e2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_justFoundArray3e2',
        'script': '',
    },
    'gaDHOjustFoundArray5': {
        'id': 'gaDHOjustFoundArray5',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_justFoundArray5',
    },
    'gaDHOjustFoundArray5alt': {
        'id': 'gaDHOjustFoundArray5alt',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_justFoundArray5\n$global.gaDHO_rejectedOffer',
        'options': (
            'gaDHO_justFoundArrayEndAbyss:'
            'Why wait? Go straight to the coordinates in the Abyss\n'
            'gaDHO_justFoundArrayEndElek:'
            'Talk to Academician Elek at the Galatia Academy again'
        ),
    },
    'gaDHOjustFoundArray5alt2': {
        'id': 'gaDHOjustFoundArray5alt2',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_justFoundArray5\n$global.gaDHO_declinedTwice2 score:100'
        ),
    },
    END_ELEK_SOURCE_ID: {
        'id': END_ELEK_SOURCE_ID,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_justFoundArrayEndElek',
        'script': (
            '$global.gaDHO_arrayFirstThenElek = true\n'
            'Call $global.gaDHO_ref updateStage'
        ),
        'notes': '',
    },
    END_ELEK_TARGET_ID: {
        'id': END_ELEK_TARGET_ID,
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_justFoundArrayEndElek\n$global.gaDHO_rejectedOffer'
        ),
        'script': (
            '$global.gaDHO_arrayFirstThenElek = true\n'
            'unset $global.gaDHO_rejectedOffer\n'
            '$global.gaDHO_rejectedOfferChangedMind = true\n'
            'Call $global.gaDHO_ref updateStage'
        ),
        'notes': '',
    },
    'gaDHOvisitElekNotInterested': {
        'id': 'gaDHOvisitElekNotInterested',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElekNotInterested',
        'script': '$global.gaDHO_rejectedOffer = true',
    },
    'gaDHOvisitElekAgainDecline': {
        'id': 'gaDHOvisitElekAgainDecline',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElekAgainDecline',
        'script': (
            'AdjustRepActivePerson HOSTILE -2\n'
            '$global.gaDHO_declinedTwice = true\n'
            '$global.gaDHO_declinedTwice2 = true\n'
            'Call $global.gaDHO_ref updateStage\n'
            'Call $global.gaDHO_ref endFailure\n'
            '$ignorePlayerCommRequests = true 7'
        ),
    },
    'gaDHOvisitElekIntroRejected': {
        'id': 'gaDHOvisitElekIntroRejected',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_visitElekIntro\n'
            '$player.metElek\n'
            '$global.gaDHO_rejectedOfferChangedMind score:3\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ARRAY_THEN_ELEK'
        ),
        'script': '$gaDHO_askedForPay = false',
        'text': '',
        'options': (
            'gaDHO_visitElekIntro2y:'
            '"I\'m $playerName, remember? I\'ve found your sensor array on the Fringe."'
        ),
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def approvals_by_column() -> dict[RuleField, list[Approval]]:
    grouped: dict[RuleField, list[Approval]] = {'script': [], 'options': [], 'text': []}
    for spec in SPECS:
        grouped[spec.field].append(spec.approval())
    return grouped


def _check_translated_value(spec: TargetSpec, value: str) -> None:
    if spec.field == 'script':
        require(
            value == START_SCRIPT_ZH,
            f'{spec.target_key_str}: 脚本译文仅允许替换 AddText 引号内文本',
        )
    elif spec.field == 'options':
        require(
            not check_options(spec.source, value),
            f'{spec.target_key_str}: 选项未通过 ID/结构守卫',
        )
    else:
        require(
            not check_rule_text(spec.source, value),
            f'{spec.target_key_str}: 正文未通过标记/变量守卫',
        )


def _verify_witness_and_buckets(
    label: str, rows: Mapping[str, Mapping[str, str]]
) -> None:
    open_bucket = tuple(
        rid
        for rid, row in rows.items()
        if row.get('trigger') == 'OpenInteractionDialog'
        and any(
            token in row.get('conditions', '')
            for token in ('$oneslaughtSensorArray', '$gaDHO_object')
        )
    )
    require(
        open_bucket == SENSOR_ARRAY_OPEN_BUCKET,
        f'{label}: 传感器阵列 OpenInteractionDialog 派发桶偏离预期：{open_bucket}',
    )
    end_elek_bucket = tuple(
        rid
        for rid, row in rows.items()
        if row.get('trigger') == 'DialogOptionSelected'
        and '$option == gaDHO_justFoundArrayEndElek'
        in row.get('conditions', '').splitlines()
    )
    require(
        end_elek_bucket == END_ELEK_CHOICE_BUCKET,
        f'{label}: gaDHO_justFoundArrayEndElek 派发桶偏离预期：{end_elek_bucket}',
    )
    for rid, expected in WITNESS_CONTROLS.items():
        row = rows.get(rid)
        require(row is not None, f'{label}: 缺少见证规则 {rid}')
        assert row is not None
        for field, value in expected.items():
            require(
                row.get(field) == value,
                f'{label}: {rid}.{field} 见证字段发生漂移',
            )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Confirm exact RC8 source/translation, RC9 witnesses, and array guards."""
    dho_array.verify_legacy(original, localization, stock)
    for target_rid in (START_TARGET_ID, CONTINUE_TARGET_ID, END_ELEK_TARGET_ID):
        require(
            target_rid not in original and target_rid not in localization,
            f'{target_rid} 不得在 RC8 原版或旧译中存在',
        )
    for spec in SPECS:
        src_rid = spec.source_rule_id
        tgt_rid = spec.target_rule_id
        require(
            src_rid in original and src_rid in localization and src_rid in stock,
            f'缺少源规则 {src_rid}',
        )
        require(tgt_rid in stock, f'RC9 原版缺少目标规则 {tgt_rid}')
        require(
            original[src_rid].get(spec.field) == spec.source
            and localization[src_rid].get(spec.field) == spec.translation
            and stock[src_rid].get(spec.field) == spec.source
            and stock[tgt_rid].get(spec.field) == spec.source,
            f'{spec.source_key_str} -> {spec.target_key_str} 原文或旧译与见证不符',
        )
        _check_translated_value(spec, spec.translation)

    for label, rows in (('RC8 原文', original), ('RC8 旧译', localization)):
        require(
            rows[START_SOURCE_ID].get('text') == '\n\n\n\n',
            f'{label}: {START_SOURCE_ID}$text 必须保留四空换行',
        )
        for field in ('id', 'trigger', 'conditions', 'notes'):
            require(
                rows[START_SOURCE_ID].get(field) == stock[START_SOURCE_ID].get(field),
                f'{label}: {START_SOURCE_ID}.{field} 控制字段在 RC8 与 RC9 之间漂移',
            )
        for field in ('id', 'trigger', 'conditions', 'script', 'notes'):
            require(
                rows[END_ELEK_SOURCE_ID].get(field)
                == stock[END_ELEK_SOURCE_ID].get(field),
                f'{label}: {END_ELEK_SOURCE_ID}.{field} 控制字段在 RC8 与 RC9 之间漂移',
            )

    _verify_witness_and_buckets('RC9 原版', stock)
    same_start_script = tuple(
        rid for rid, row in stock.items() if row.get('script') == START_SCRIPT_EN
    )
    require(
        same_start_script == (START_TARGET_ID, START_SOURCE_ID),
        f'RC9 原版同文脚本规则集合偏离预期：{same_start_script}',
    )
    same_end_elek_text = tuple(
        rid for rid, row in stock.items() if row.get('text') == END_ELEK_TEXT_EN
    )
    require(
        same_end_elek_text == (END_ELEK_SOURCE_ID, END_ELEK_TARGET_ID),
        f'RC9 原版同文正文规则集合偏离预期：{same_end_elek_text}',
    )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Audit hook for gaDHOjustFoundArrayStartDeniedE, 3alt1 and EndElekB."""
    dho_array.verify_inventory(inventory)
    dho_array.verify_overlay(stock, overlay, receipts)

    present = receipts.intersection(TARGET_KEYS)
    require(
        len(present) in (0, len(TARGET_KEYS)),
        'gaDHO 扩展目标五个回执必须同时存在或同时缺席',
    )

    ordered_keys = list(inventory)
    for spec in SPECS:
        entry = inventory.get(spec.source_key)
        require(entry is not None, f'盘点缺少旧键：{spec.source_key}')
        assert entry is not None
        require(
            ordered_keys[spec.inventory_index] == spec.source_key,
            f'盘点索引 #{spec.inventory_index} 与源键 {spec.source_key_str} 不匹配',
        )
        require(
            entry.status == spec.inventory_status
            and normalize(entry.source) == spec.source
            and normalize(entry.translation) == spec.translation
            and normalize(entry.target or '') == spec.source,
            f'{spec.source_key_str}: 盘点记录与原值/旧译不符',
        )
        require(
            spec.target_key not in inventory,
            f'{spec.target_key_str} 不得直接出现在旧版盘点中',
        )
        require(
            spec.source_key in receipts,
            f'旧键 {spec.source_key_str} 缺少既有写入回执',
        )

    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        _verify_witness_and_buckets(label, rows)

    for spec in SPECS:
        src_rid, tgt_rid, field = (
            spec.source_rule_id,
            spec.target_rule_id,
            spec.field,
        )
        require(
            stock[src_rid].get(field) == spec.source
            and overlay[src_rid].get(field) == spec.translation,
            f'{spec.source_key_str} 原文或隔离层译文漂移',
        )
        require(
            stock[tgt_rid].get(field) == spec.source,
            f'{spec.target_key_str} 原版字段偏离见证',
        )
        expected_overlay = (
            spec.translation if spec.target_key in receipts else spec.source
        )
        require(
            overlay[tgt_rid].get(field) == expected_overlay,
            f'{spec.target_key_str} 隔离层内容与回执状态不符',
        )
        if spec.target_key in receipts:
            _check_translated_value(spec, expected_overlay)

    for rid in (START_TARGET_ID, CONTINUE_TARGET_ID, END_ELEK_TARGET_ID):
        s_row, o_row = stock[rid], overlay[rid]
        require(s_row.keys() == o_row.keys(), f'{rid} 列集合发生漂移')
        allowed_fields = {spec.field for spec in SPECS if spec.target_rule_id == rid}
        for field in s_row:
            if field not in allowed_fields:
                require(
                    s_row.get(field) == o_row.get(field),
                    f'{rid}.{field} 非目标字段发生变化',
                )
