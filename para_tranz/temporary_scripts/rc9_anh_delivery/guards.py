"""Exact source, control, inventory, and jar-consumer guards for RC9 ANH delivery."""

from __future__ import annotations

import zipfile
from collections.abc import Mapping
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    ADD_TEXT_SMALL,
    check_display_markup,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

QUEST_END_RULE = 'anhDiktatPatrolQuestEnd'
ONLY_KID_END_RULE = 'anhCheckCompletionOnlyKid2'
COMPLETE_DELIVERY_RULE = 'anhCompleteDelivery'
SDR_UPDATE_RULE = 'ANHcheckSDRupdate'

TARGET_KEY_STR = f'rules.csv#{QUEST_END_RULE}$script'
TARGET_KEY: Key = ('csv', RULES, TARGET_KEY_STR)
INVENTORY_INDEX = 11223

PURE_CONTROL_RULES: tuple[str, str] = (ONLY_KID_END_RULE, COMPLETE_DELIVERY_RULE)

ADD_TEXT_SMALL_EN = (
    'AddTextSmall '
    '"Delivered possible Volturnian Resistance members to the Sindrian Diktat" '
    'highlight'
)
ADD_TEXT_SMALL_ZH = (
    'AddTextSmall "把可能是 Volturn 反抗军的人员交给了 辛达强权" highlight'
)
QUEST_END_CONTROL_TAIL = (
    '$global.anh_completed = true\n'
    'Call $global.anh_ref updateStage\n'
    'FireAll ANHcheckSDRupdate'
)
RC8_QUEST_END_SCRIPT_EN = (
    f'{ADD_TEXT_SMALL_EN}\n'
    '$global.anh_completed = true\n'
    'Call $global.anh_ref updateStage'
)
RC8_QUEST_END_SCRIPT_ZH = (
    f'{ADD_TEXT_SMALL_ZH}\n'
    '$global.anh_completed = true\n'
    'Call $global.anh_ref updateStage'
)
RC9_STOCK_QUEST_END_SCRIPT = f'{ADD_TEXT_SMALL_EN}\n{QUEST_END_CONTROL_TAIL}'
RC9_ZH_QUEST_END_SCRIPT = f'{ADD_TEXT_SMALL_ZH}\n{QUEST_END_CONTROL_TAIL}'

RC8_DELIVERY_CONTROL_SCRIPT = (
    'FireAll ANHRewardTrigger\n'
    '$global.anh_completed = true\n'
    'Call $global.anh_ref updateStage\n'
    '$option = marketArrivalEventContinue 0\n'
    'FireBest DialogOptionSelected'
)
RC9_DELIVERY_CONTROL_SCRIPT = (
    f'{RC8_DELIVERY_CONTROL_SCRIPT}\nFireAll ANHcheckSDRupdate'
)

SDR_UPDATE_SPEC: dict[str, str] = {
    'id': SDR_UPDATE_RULE,
    'trigger': SDR_UPDATE_RULE,
    'conditions': '$global.askoniaStandoff\n!$global.askoniaStandoffCompleted',
    'script': (
        'SDR_CMD updateARCeffects\nSDR_CMD updateACAeffects\nSDR_CMD updateVSDCeffects'
    ),
    'text': '',
    'options': '',
    'notes': '# highly unlikely, but...',
}

WITNESS_RULES: dict[str, dict[str, str]] = {
    'anhDiktatPatrolBothEnd': {
        'id': 'anhDiktatPatrolBothEnd',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == anh_patrolGiveUpBoth',
        'script': (
            'Call $entity.anh_ref makeUnimportant\n'
            'AddCredits 15000\n'
            'AdjustRepActivePerson FRIENDLY 10\n'
            'AdjustRep $personFaction.id COOPERATIVE 3\n'
            '$global.anh_handedOverEveryone = true\n'
            'MakeOtherFleetGoAway true\n'
            '$entity.ignorePlayerCommRequests = true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true'
        ),
        'notes': '',
    },
    QUEST_END_RULE: {
        'id': QUEST_END_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == anh_diktatPatrolQuestEnd',
        'notes': '',
    },
    'anhCheckCompletion': {
        'id': 'anhCheckCompletion',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == anh_completeDelivery0\n$tradeMode != NONE',
        'script': '$global.anh_deliveredBoth = true',
        'notes': '',
    },
    'anhCheckCompletion2': {
        'id': 'anhCheckCompletion2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == anh_completeDeliveryMoon',
        'script': '$option = anh_completeDelivery\nFireBest DialogOptionSelected',
        'options': '',
        'notes': '',
    },
    'anhCheckCompletionOnlyKid': {
        'id': 'anhCheckCompletionOnlyKid',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$global.anh_handedOverRobedMan\n'
            '$option == anh_completeDelivery0\n'
            '$tradeMode != NONE'
        ),
        'script': '$global.anh_deliveredKid = true',
        'notes': '',
    },
    'anhCheckCompletionOnlyKidReroute': {
        'id': 'anhCheckCompletionOnlyKidReroute',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == anh_completeDeliveryOnlyKid0',
        'script': (
            '$option = anh_completeDeliveryOnlyKidDone 0\nFireBest DialogOptionSelected'
        ),
        'options': '',
        'notes': '',
    },
    ONLY_KID_END_RULE: {
        'id': ONLY_KID_END_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == anh_completeDeliveryOnlyKidDone',
        'script': RC9_DELIVERY_CONTROL_SCRIPT,
        'options': '',
        'notes': '',
    },
    COMPLETE_DELIVERY_RULE: {
        'id': COMPLETE_DELIVERY_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == anh_completeDelivery',
        'script': RC9_DELIVERY_CONTROL_SCRIPT,
        'options': '',
        'notes': '',
    },
    'anhRewardHigh': {
        'id': 'anhRewardHigh',
        'trigger': 'ANHRewardTrigger',
        'conditions': '$global.anh_chargeMore',
        'text': '',
        'options': '',
        'notes': '',
    },
    'anhRewardLow': {
        'id': 'anhRewardLow',
        'trigger': 'ANHRewardTrigger',
        'conditions': '!$global.anh_chargeMore',
        'text': '',
        'options': '',
        'notes': '',
    },
}

# Three rules whose scripts changed between RC8 and RC9, plus ANHcheckSDRupdate.
JAR_CONSUMERS: tuple[tuple[str, tuple[bytes, ...]], ...] = (
    (
        'com/fs/starfarer/api/impl/campaign/missions/ANewHope.class',
        (b'$anh_completed', b'$anh_missionCompleted'),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/rulecmd/SDR_CMD.class',
        (
            b'updateARCeffects',
            b'updateACAeffects',
            b'updateVSDCeffects',
            b'SDDInsurgentARCFactor',
            b'SDDInsurgentACAFactor',
            b'SDRInsurgentACAFactor',
            b'SDDInsurgentVSDCFactor',
            b'SDRVolturnVSDCFactor',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDDInsurgentARCFactor.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDDInsurgentARCFactor$1.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDRInsurgentACAFactor.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDRInsurgentACAFactor$1.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDDInsurgentVSDCFactor.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDDInsurgentVSDCFactor$1.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDRVolturnVSDCFactor.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
    (
        'com/fs/starfarer/api/impl/campaign/intel/events/sd/SDRVolturnVSDCFactor$1.class',
        (
            b'$anh_missionCompleted',
            b'$anh_handedOverEveryone',
            b'$anh_handedOverRobedMan',
        ),
    ),
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def check_quest_end_script(before: str, after: str) -> None:
    """Ensure only the AddTextSmall string argument changes and control lines stay."""
    old_lines = before.split('\n')
    new_lines = after.split('\n')
    require(
        len(old_lines) == 4 and len(new_lines) == 4,
        f'{QUEST_END_RULE}$script 行数必须保持 4 行',
    )
    require(
        old_lines[1:] == new_lines[1:] == QUEST_END_CONTROL_TAIL.split('\n'),
        f'{QUEST_END_RULE}$script 控制行不得改变',
    )
    orig_match = ADD_TEXT_SMALL.fullmatch(old_lines[0])
    zh_match = ADD_TEXT_SMALL.fullmatch(new_lines[0])
    require(
        orig_match is not None
        and zh_match is not None
        and orig_match['prefix'] == zh_match['prefix']
        and orig_match['suffix'] == zh_match['suffix'],
        f'{QUEST_END_RULE}$script 首行仅允许替换 AddTextSmall 字符串参数',
    )
    assert orig_match is not None and zh_match is not None
    err = check_display_markup(orig_match['label'], zh_match['label'])
    require(err is None, f'{QUEST_END_RULE}$script 标记守卫失败：{err}')


def approval() -> Approval:
    """Return the single approved RC9 ANH delivery script migration."""
    check_quest_end_script(RC9_STOCK_QUEST_END_SCRIPT, RC9_ZH_QUEST_END_SCRIPT)
    return Approval(
        key=TARGET_KEY_STR,
        rule_id=QUEST_END_RULE,
        source=RC9_STOCK_QUEST_END_SCRIPT,
        translation=RC9_ZH_QUEST_END_SCRIPT,
    )


def verify_jar_consumers(core_dir: Path | None) -> None:
    """Verify RC9 starfarer.api.jar contains ANewHope, SDR_CMD, and SD consumers."""
    if core_dir is None:
        return
    api_jar = core_dir / 'starfarer.api.jar'
    if not api_jar.is_file():
        return
    with zipfile.ZipFile(api_jar, 'r') as zf:
        names = set(zf.namelist())
        for class_path, symbols in JAR_CONSUMERS:
            require(class_path in names, f'RC9 starfarer.api.jar 缺少类 {class_path}')
            blob = zf.read(class_path)
            for symbol in symbols:
                require(
                    symbol in blob,
                    f'RC9 {class_path} 缺少预期符号 {symbol.decode("ascii")}',
                )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> None:
    """Confirm exact RC8 source/translation rows and RC9 FireAll ANHcheckSDRupdate."""
    require(
        SDR_UPDATE_RULE not in original and SDR_UPDATE_RULE not in localization,
        f'{SDR_UPDATE_RULE} 不得存在于 RC8 原版或旧译中',
    )
    for rid in (QUEST_END_RULE, *PURE_CONTROL_RULES):
        require(
            rid in original and rid in localization and rid in stock,
            f'缺少规则 {rid}',
        )

    require(
        original[QUEST_END_RULE].get('script') == RC8_QUEST_END_SCRIPT_EN
        and localization[QUEST_END_RULE].get('script') == RC8_QUEST_END_SCRIPT_ZH
        and stock[QUEST_END_RULE].get('script') == RC9_STOCK_QUEST_END_SCRIPT,
        f'{QUEST_END_RULE}$script 的 RC8 原文、旧译或 RC9 原版见证不符',
    )

    for rid in PURE_CONTROL_RULES:
        require(
            original[rid].get('script')
            == localization[rid].get('script')
            == RC8_DELIVERY_CONTROL_SCRIPT
            and stock[rid].get('script') == RC9_DELIVERY_CONTROL_SCRIPT,
            f'{rid}$script 的 RC8 纯控制见证或 RC9 原版见证不符',
        )

    for rid in (QUEST_END_RULE, *PURE_CONTROL_RULES, 'anhDiktatPatrolBothEnd'):
        for field in ('id', 'trigger', 'conditions', 'notes'):
            require(
                original[rid].get(field)
                == localization[rid].get(field)
                == stock[rid].get(field),
                f'{rid}.{field} 在 RC8 与 RC9 之间发生漂移',
            )

    for rid, expected in WITNESS_RULES.items():
        row = stock.get(rid)
        require(row is not None, f'RC9 原版缺少见证规则：{rid}')
        assert row is not None
        for field, value in expected.items():
            require(row.get(field) == value, f'RC9 原版 {rid}.{field} 与见证不符')

    sdr_row = stock.get(SDR_UPDATE_RULE)
    require(sdr_row is not None, f'RC9 原版缺少 {SDR_UPDATE_RULE}')
    assert sdr_row is not None
    for field, value in SDR_UPDATE_SPEC.items():
        require(
            sdr_row.get(field) == value,
            f'RC9 原版 {SDR_UPDATE_RULE}.{field} 与见证不符',
        )

    verify_jar_consumers(core_dir)


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    core_dir: Path | None = None,
) -> None:
    """Audit hook for anhDiktatPatrolQuestEnd$script, pure-control rules, and SDR."""
    ordered_keys = list(inventory)
    require(
        0 <= INVENTORY_INDEX < len(ordered_keys)
        and ordered_keys[INVENTORY_INDEX] == TARGET_KEY,
        f'盘点索引 #{INVENTORY_INDEX} 与预期键 {TARGET_KEY_STR} 不符',
    )
    entry = inventory.get(TARGET_KEY)
    require(
        entry is not None
        and entry.status == 'changed_source'
        and normalize(entry.source) == RC8_QUEST_END_SCRIPT_EN
        and normalize(entry.translation) == RC8_QUEST_END_SCRIPT_ZH
        and normalize(entry.target or '') == RC9_STOCK_QUEST_END_SCRIPT,
        f'#{INVENTORY_INDEX} {TARGET_KEY_STR}: 盘点记录与预期不符',
    )

    for rid in (*PURE_CONTROL_RULES, SDR_UPDATE_RULE):
        for field in ('script', 'text', 'options'):
            key: Key = ('csv', RULES, f'rules.csv#{rid}${field}')
            if field == 'script' or rid == SDR_UPDATE_RULE:
                require(key not in inventory, f'纯控制字段 {key[2]} 不得存在于盘点中')
                require(key not in receipts, f'纯控制字段 {key[2]} 不得拥有写入回执')

    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        for rid, expected in WITNESS_RULES.items():
            row = rows.get(rid)
            require(row is not None, f'{label}: 缺少见证规则 {rid}')
            assert row is not None
            for field, value in expected.items():
                require(
                    row.get(field) == value,
                    f'{label}: {rid}.{field} 控制或结构发生漂移',
                )
        sdr_row = rows.get(SDR_UPDATE_RULE)
        require(sdr_row is not None, f'{label}: 缺少 {SDR_UPDATE_RULE}')
        assert sdr_row is not None
        for field, value in SDR_UPDATE_SPEC.items():
            require(
                sdr_row.get(field) == value,
                f'{label}: {SDR_UPDATE_RULE}.{field} 发生漂移',
            )

    require(
        stock[QUEST_END_RULE].get('script') == RC9_STOCK_QUEST_END_SCRIPT,
        f'{QUEST_END_RULE}$script 原版值偏离预期',
    )
    expected_script = (
        RC9_ZH_QUEST_END_SCRIPT
        if TARGET_KEY in receipts
        else RC9_STOCK_QUEST_END_SCRIPT
    )
    actual_script = overlay[QUEST_END_RULE].get('script')
    require(
        actual_script == expected_script,
        f'{QUEST_END_RULE}$script 隔离层内容与回执状态不符',
    )
    if TARGET_KEY in receipts:
        check_quest_end_script(stock[QUEST_END_RULE]['script'], expected_script)

    verify_jar_consumers(core_dir)
