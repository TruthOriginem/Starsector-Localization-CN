"""Guards for mk1_wreckDetails$text and gaDHO_mk1explore8interruptD/Calt."""

from __future__ import annotations

import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    check_options,
    check_rule_text,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

MK1_WRECK_RULE = 'mk1_wreckDetails'
MK1_WRECK_INDEX = 12762
MK1_WRECK_KEY_STR = f'rules.csv#{MK1_WRECK_RULE}$text'
MK1_WRECK_KEY: Key = ('csv', RULES, MK1_WRECK_KEY_STR)

MK1_WRECK_RC8_EN = (
    "The ancient war machine drifts, it's hull battered and scarred by aeons-old "
    'war. Power signs are minimal '
)
MK1_WRECK_RC9_EN = (
    "The ancient war machine drifts, it's hull battered and scarred by aeons-old "
    'war. Power signs are minimal.'
)
MK1_WRECK_ZH = '这台战争机器漂流着，船体饱经沧桑，战痕累累。能源信号微乎其微。'

INTERRUPT_C_RULE = 'gaDHO_mk1explore8interruptC'
INTERRUPT_D_RULE = 'gaDHO_mk1explore8interruptD'
INTERRUPT_CALT_RULE = 'gaDHO_mk1explore8interruptCalt'

INTERRUPT_C_TEXT_INDEX = 12920
INTERRUPT_C_OPT_INDEX = 12921

INTERRUPT_C_TEXT_KEY_STR = f'rules.csv#{INTERRUPT_C_RULE}$text'
INTERRUPT_C_OPT_KEY_STR = f'rules.csv#{INTERRUPT_C_RULE}$options'
INTERRUPT_D_OPT_KEY_STR = f'rules.csv#{INTERRUPT_D_RULE}$options'
INTERRUPT_D_TEXT_KEY_STR = f'rules.csv#{INTERRUPT_D_RULE}$text'
INTERRUPT_CALT_OPT_KEY_STR = f'rules.csv#{INTERRUPT_CALT_RULE}$options'
INTERRUPT_CALT_TEXT_KEY_STR = f'rules.csv#{INTERRUPT_CALT_RULE}$text'

INTERRUPT_C_TEXT_KEY: Key = ('csv', RULES, INTERRUPT_C_TEXT_KEY_STR)
INTERRUPT_C_OPT_KEY: Key = ('csv', RULES, INTERRUPT_C_OPT_KEY_STR)
INTERRUPT_D_OPT_KEY: Key = ('csv', RULES, INTERRUPT_D_OPT_KEY_STR)
INTERRUPT_D_TEXT_KEY: Key = ('csv', RULES, INTERRUPT_D_TEXT_KEY_STR)
INTERRUPT_CALT_OPT_KEY: Key = ('csv', RULES, INTERRUPT_CALT_OPT_KEY_STR)
INTERRUPT_CALT_TEXT_KEY: Key = ('csv', RULES, INTERRUPT_CALT_TEXT_KEY_STR)

INTERRUPT_RC8_TEXT_EN = (
    'Academician Elek could not have possibly known his sensor data would lead '
    'to... this. Could he?\n\n'
    "It's too big, too dangerous for a pretentious, if bombastic, academic "
    'like Elek to have stumbled upon himself. And based on what you know from '
    "the sensor array data, it was someone elses' project entirely around 200 "
    'cycles ago.\n\n'
    'Someone long dead. Probably.'
)
INTERRUPT_RC9_TEXT_EN = (
    'Academician Elek could not have possibly known his sensor data would lead '
    'to... this. Could he?\n\n'
    "It's too big, too dangerous for a pretentious, if bombastic, academic "
    'like Elek to have stumbled upon himself. And based on what you know from '
    "the sensor array data, it was someone else's project entirely around 200 "
    'cycles ago.\n\n'
    'Someone long dead. Probably.'
)
INTERRUPT_RC8_TEXT_ZH = (
    'Elek 院士不可能预料到他的传感器数据会导致...这种情况，对吧？\n\n'
    '这玩意太大了，也太危险了，像 Elek 这样自命不凡、甚至有些夸夸其谈的学者，'
    '不可能是自己偶然发现。而且，根据你从传感器阵列数据中了解到的情况来看，'
    '它在大约 200 个星历年前属于别人的项目。\n\n'
    '或许，那个人早就死了。'
)

INTERRUPT_STOCK_OPT = 'gaDHO_mk1continue8interruptOutB:Continue'
INTERRUPT_ZH_OPT = 'gaDHO_mk1continue8interruptOutB:继续'

# Fields approved for verbatim reuse in this batch.
WRITE_TARGET_KEYS: tuple[Key, Key] = (MK1_WRECK_KEY, INTERRUPT_D_OPT_KEY)

TEXT_PAIR = (INTERRUPT_C_TEXT_KEY, INTERRUPT_D_TEXT_KEY)
# Only Calt is unreachable. The C/D text pair is checked independently.
HELD_TARGET_FIELDS: tuple[tuple[str, str, str], ...] = (
    (
        INTERRUPT_CALT_RULE,
        'text',
        'RC9 中 $global.gaDHO_declinedTwice2 与 $gaDHO_stage == ABYSS_NO_ELEK '
        '不可兼得，目标不可达',
    ),
    (
        INTERRUPT_CALT_RULE,
        'options',
        'RC9 中 $global.gaDHO_declinedTwice2 与 $gaDHO_stage == ABYSS_NO_ELEK '
        '不可兼得，目标不可达（强行同置亦与 D 同为 6 分随机平局）',
    ),
)

HELD_RECEIPT_KEYS: tuple[Key, ...] = (
    INTERRUPT_CALT_OPT_KEY,
    INTERRUPT_CALT_TEXT_KEY,
)

# No field in this scope genuinely needs a brand-new translation:
# mk1_wreckDetails$text & D$options reuse RC8 translations verbatim;
# D$text is homologous to #12920 C$text; Calt is unreachable in RC9.
EXPORT_FIELDS: dict[str, tuple[str, ...]] = {}

CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script', 'notes')

WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'sal_default': {
        'id': 'sal_default',
        'trigger': 'OpenInteractionDialog',
        'conditions': '$tag:salvageable',
        'script': (
            'SalvageGenFromSeed\n'
            'FireBest ShowSalvageEntityDetails\n'
            'FireBest SalvageCheckHostile'
        ),
        'options': '',
        'notes': '',
    },
    'mk1_wreckDetailsFirstTime': {
        'id': 'mk1_wreckDetailsFirstTime',
        'trigger': 'ShowSalvageEntityDetails',
        'conditions': '$customType == wreck\n$onslaughtMkI score:1000\n!$encountered',
        'script': 'ShowDefaultVisual\n$encountered = true',
        'options': '',
        'notes': '',
    },
    MK1_WRECK_RULE: {
        'id': MK1_WRECK_RULE,
        'trigger': 'ShowSalvageEntityDetails',
        'conditions': '$customType == wreck\n$onslaughtMkI score:1000',
        'script': 'ShowDefaultVisual',
        'options': '',
        'notes': '',
    },
    'mk1_explore7': {
        'id': 'mk1_explore7',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == mk1_continue7',
        'script': (
            '$player.hasThreatDetectionSensorMods = true\n'
            'AddTextSmall "T H R E A T  D E T E C T E D" bad\n'
            'AddTextSmall "T H R E A T  D E T E C T E D" bad\n'
            'AddTextSmall "T H R E A T  D E T E C T E D" bad\n'
            'AddText "\\"I think it\'s working.\\" Their words are almost a whisper."\n'
            'MiscCMD mk1_spawnThreatFleet'
        ),
        'notes': '',
    },
    'mk1_explore8': {
        'id': 'mk1_explore8',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == mk1_continue8',
        'options': '',
        'notes': '',
    },
    'gaDHO_mk1explore8interruptA': {
        'id': 'gaDHO_mk1explore8interruptA',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == mk1_continue8\n'
            '$global.gaDHO_inProgress\n'
            '!$didGADHOinterrupt\n'
            'Call $global.gaDHO_ref updateData'
        ),
        'notes': '',
    },
    INTERRUPT_C_RULE: {
        'id': INTERRUPT_C_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == mk1_continue8\n'
            '$global.gaDHO_inProgress\n'
            '$global.gaDHO_playerMadeElekMad\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ABYSS_NO_ELEK'
        ),
        'script': '',
        'notes': (
            "# made Elek mad, so can't return to him\n"
            '# in this case, we tie the mission off here.'
        ),
    },
    INTERRUPT_D_RULE: {
        'id': INTERRUPT_D_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == mk1_continue8\n'
            '$global.gaDHO_inProgress\n'
            '$global.gaDHO_declinedTwice2 score:4'
        ),
        'script': '',
        'notes': (
            "# made Elek mad, so can't return to him\n"
            '# in this case, we tie the mission off here.'
        ),
    },
    INTERRUPT_CALT_RULE: {
        'id': INTERRUPT_CALT_RULE,
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == mk1_continue8\n'
            '$global.gaDHO_inProgress\n'
            '$global.gaDHO_declinedTwice2 score:2\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ABYSS_NO_ELEK'
        ),
        'script': '',
        'notes': '# declined Elek twice (same as above maybe?',
    },
    'gaDHO_mk1explore8interruptOutB': {
        'id': 'gaDHO_mk1explore8interruptOutB',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_mk1continue8interruptOutB',
        'script': (
            '$global.gaDHO_completed = true\n'
            'Call $global.gaDHO_ref updateStage\n'
            '$didGADHOinterrupt = true 0\n'
            'SalvageSpecialInteraction'
        ),
        'options': '',
        'notes': '# return to the interaction flow',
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
        'notes': (
            '# $global.gaDHO_declinedTwice2 used because the mission automatically '
            'removes $global.gaDHO_declinedTwice because it is used in the mission '
            'failure case!'
        ),
    },
    'gaDHOjustFoundArray5alt2': {
        'id': 'gaDHOjustFoundArray5alt2',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_justFoundArray5\n$global.gaDHO_declinedTwice2 score:100'
        ),
        'notes': '',
    },
    'gaDHOjustFoundArrayEndAbyss': {
        'id': 'gaDHOjustFoundArrayEndAbyss',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_justFoundArrayEndAbyss',
        'script': (
            '$global.gaDHO_arrayFirstThenAbyss = true\n'
            'Call $global.gaDHO_ref updateStage'
        ),
        'notes': '',
    },
    'gaDHOvisitElekAltIntroPiracyOutA': {
        'id': 'gaDHOvisitElekAltIntroPiracyOutA',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElekAltIntroPiracyOut',
        'script': (
            '$global.gaDHO_playerMadeElekMad = true\n'
            'Call $global.gaDHO_ref updateStage\n'
            'EndConversation\n'
            'ShowDefaultVisual'
        ),
        'options': '',
        'notes': '',
    },
    'gaDHOabyssEndElekStart': {
        'id': 'gaDHOabyssEndElekStart',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$id == station_galatia_academy\n'
            '$global.gaDHO_inProgress\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == RETURN_TO_ELEK\n'
            '!$global.gaDHO_rejectedOffer\n'
            '$global.gaDHO_arrayFirstThenAbyss\n'
            '!$global.gaDHO_declinedTwice2'
        ),
        'script': '',
        'notes': '# do normal intro sequence, then take over...',
    },
    'gaDHOnamelessRockC': {
        'id': 'gaDHOnamelessRockC',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$market.isPlanetConditionMarketOnly\n'
            '$namelessRock score:100\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ABYSS_NO_ELEK'
        ),
        'script': '$option = gaDHO_namelessRock2 0\nFireBest DialogOptionSelected',
        'options': '',
        'notes': '',
    },
}


class ExportRejected(ValueError):
    """Raised when the export check rejects scope drift."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def approvals() -> tuple[Approval, Approval]:
    """Return the two approved reuse items: mk1_wreckDetails$text and D$options."""
    wreck = Approval(
        key=MK1_WRECK_KEY_STR,
        rule_id=MK1_WRECK_RULE,
        source=MK1_WRECK_RC9_EN,
        translation=MK1_WRECK_ZH,
    )
    text_err = check_rule_text(wreck.source, wreck.translation)
    require(text_err is None, f'{wreck.key}：正文守卫失败：{text_err}')
    require(wreck.source != wreck.translation, f'{wreck.key}：译文不能与原文相同')

    opt = Approval(
        key=INTERRUPT_D_OPT_KEY_STR,
        rule_id=INTERRUPT_D_RULE,
        source=INTERRUPT_STOCK_OPT,
        translation=INTERRUPT_ZH_OPT,
    )
    opt_err = check_options(opt.source, opt.translation)
    require(opt_err is None, f'{opt.key}：选项守卫失败：{opt_err}')
    require(opt.source != opt.translation, f'{opt.key}：译文不能与原文相同')
    return wreck, opt


def text_approvals() -> tuple[Approval, Approval]:
    require(
        INTERRUPT_RC8_TEXT_EN.replace("elses'", "else's") == INTERRUPT_RC9_TEXT_EN
        and len(INTERRUPT_RC9_TEXT_EN.split('\n\n'))
        == len(INTERRUPT_RC8_TEXT_ZH.split('\n\n'))
        == 3
        and check_rule_text(INTERRUPT_RC9_TEXT_EN, INTERRUPT_RC8_TEXT_ZH) is None,
        '#12920 原文勘误、三段结构或旧译正文校验失败',
    )
    return (
        Approval(
            INTERRUPT_C_TEXT_KEY_STR,
            INTERRUPT_C_RULE,
            INTERRUPT_RC9_TEXT_EN,
            INTERRUPT_RC8_TEXT_ZH,
        ),
        Approval(
            INTERRUPT_D_TEXT_KEY_STR,
            INTERRUPT_D_RULE,
            INTERRUPT_RC9_TEXT_EN,
            INTERRUPT_RC8_TEXT_ZH,
        ),
    )


def verify_text_pair(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    active = INTERRUPT_C_TEXT_KEY in receipts
    require(
        active == (INTERRUPT_D_TEXT_KEY in receipts), 'C/D 正文须成对写入或同时留空'
    )
    if active:
        require(
            {INTERRUPT_C_OPT_KEY, INTERRUPT_D_OPT_KEY} <= receipts,
            'C/D 正文缺少前置选项回执',
        )
    for item in text_approvals():
        require(
            stock[item.rule_id].get('text') == item.source
            and overlay[item.rule_id].get('text')
            == (item.translation if active else item.source),
            f'{item.key}: C/D 正文与回执不符',
        )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> None:
    """Confirm RC8 source/translation rows, RC9 D/Calt rules, and JAR symbols."""
    for label, rows in (('RC8 原文', original), ('RC8 旧译', localization)):
        require(
            MK1_WRECK_RULE in rows and INTERRUPT_C_RULE in rows,
            f'{label} 缺少 {MK1_WRECK_RULE} 或 {INTERRUPT_C_RULE}',
        )
        require(
            INTERRUPT_D_RULE not in rows and INTERRUPT_CALT_RULE not in rows,
            f'{label} 不应存在 RC9 新增规则 {INTERRUPT_D_RULE} / {INTERRUPT_CALT_RULE}',
        )

    for rid in (MK1_WRECK_RULE, INTERRUPT_C_RULE):
        for field in CONTROL_FIELDS:
            require(
                original[rid].get(field)
                == localization[rid].get(field)
                == stock[rid].get(field),
                f'{rid}.{field} 在 RC8 与 RC9 之间发生漂移',
            )

    require(
        original[MK1_WRECK_RULE].get('text') == MK1_WRECK_RC8_EN
        and localization[MK1_WRECK_RULE].get('text') == MK1_WRECK_ZH
        and stock[MK1_WRECK_RULE].get('text') == MK1_WRECK_RC9_EN,
        f'{MK1_WRECK_RULE}$text 原文或旧译与预期见证不符',
    )
    require(
        original[INTERRUPT_C_RULE].get('text') == INTERRUPT_RC8_TEXT_EN
        and localization[INTERRUPT_C_RULE].get('text') == INTERRUPT_RC8_TEXT_ZH
        and stock[INTERRUPT_C_RULE].get('text') == INTERRUPT_RC9_TEXT_EN
        and original[INTERRUPT_C_RULE].get('options') == INTERRUPT_STOCK_OPT
        and localization[INTERRUPT_C_RULE].get('options') == INTERRUPT_ZH_OPT
        and stock[INTERRUPT_C_RULE].get('options') == INTERRUPT_STOCK_OPT,
        f'{INTERRUPT_C_RULE} 的 RC8/RC9 原文或旧译与预期见证不符',
    )

    for rid, expected in WITNESS_CONTROLS.items():
        row = stock.get(rid)
        require(row is not None, f'RC9 原版缺少控制见证规则：{rid}')
        assert row is not None
        for field, value in expected.items():
            require(
                row.get(field) == value,
                f'RC9 原版 {rid}.{field} 与预期见证不符',
            )

    for rid in (INTERRUPT_D_RULE, INTERRUPT_CALT_RULE):
        row = stock.get(rid)
        require(row is not None, f'RC9 原版缺少规则 {rid}')
        assert row is not None
        require(
            row.get('text') == INTERRUPT_RC9_TEXT_EN
            and row.get('options') == INTERRUPT_STOCK_OPT,
            f'RC9 原版 {rid} 的正文或选项与同源 C 规则见证不符',
        )

    if core_dir is not None and (core_dir / 'starfarer.api.jar').is_file():
        with zipfile.ZipFile(core_dir / 'starfarer.api.jar', 'r') as zf:
            gadho = zf.read(
                'com/fs/starfarer/api/impl/campaign/missions/academy/GADetectHyperspaceOddity.class'
            )
            for symbol in (
                b'ABYSS_NO_ELEK',
                b'$gaDHO_playerMadeElekMad',
                b'$gaDHO_declinedTwice2',
                b'ARRAY_THEN_ABYSS',
                b'INVESTIGATE_SHIP',
            ):
                sym = symbol.decode('ascii')
                require(
                    symbol in gadho,
                    f'RC9 GADetectHyperspaceOddity.class 缺少符号 {sym}',
                )
            rock = zf.read(
                'com/fs/starfarer/api/impl/campaign/world/NamelessRock.class'
            )
            for symbol in (b'$onslaughtMkI', b'wreck', b'notNowOptionExits'):
                require(
                    symbol in rock,
                    f'RC9 NamelessRock.class 缺少符号 {symbol.decode("ascii")}',
                )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Audit guard for mk1_wreckDetails$text and gaDHO_mk1explore8interruptD/Calt."""
    ordered = list(inventory)
    for idx, expected_key, expected_status in (
        (MK1_WRECK_INDEX, MK1_WRECK_KEY, 'changed_source'),
        (INTERRUPT_C_TEXT_INDEX, INTERRUPT_C_TEXT_KEY, 'changed_source'),
        (INTERRUPT_C_OPT_INDEX, INTERRUPT_C_OPT_KEY, 'review_rule_action_or_markup'),
    ):
        require(
            0 <= idx < len(ordered) and ordered[idx] == expected_key,
            f'#{idx} 与预期键 {expected_key[2]} 不符',
        )
        entry = inventory.get(expected_key)
        require(
            entry is not None and entry.status == expected_status,
            f'#{idx} {expected_key[2]}: 盘点状态偏离 {expected_status}',
        )

    wreck_entry = inventory[MK1_WRECK_KEY]
    require(
        normalize(wreck_entry.source) == MK1_WRECK_RC8_EN
        and normalize(wreck_entry.translation) == MK1_WRECK_ZH
        and normalize(wreck_entry.target or '') == MK1_WRECK_RC9_EN,
        f'{MK1_WRECK_KEY_STR}: 盘点原文或译文见证不符',
    )
    c_text_entry = inventory[INTERRUPT_C_TEXT_KEY]
    require(
        normalize(c_text_entry.source) == INTERRUPT_RC8_TEXT_EN
        and normalize(c_text_entry.translation) == INTERRUPT_RC8_TEXT_ZH
        and normalize(c_text_entry.target or '') == INTERRUPT_RC9_TEXT_EN,
        f'{INTERRUPT_C_TEXT_KEY_STR}: 盘点原文或译文见证不符',
    )
    c_opt_entry = inventory[INTERRUPT_C_OPT_KEY]
    require(
        normalize(c_opt_entry.source) == INTERRUPT_STOCK_OPT
        and normalize(c_opt_entry.translation) == INTERRUPT_ZH_OPT
        and normalize(c_opt_entry.target or '') == INTERRUPT_STOCK_OPT,
        f'{INTERRUPT_C_OPT_KEY_STR}: 盘点原文或译文见证不符',
    )

    for key in (
        INTERRUPT_D_OPT_KEY,
        INTERRUPT_D_TEXT_KEY,
        INTERRUPT_CALT_OPT_KEY,
        INTERRUPT_CALT_TEXT_KEY,
    ):
        require(key not in inventory, f'RC9 新增规则键 {key[2]} 不得出现在 RC8 盘点中')

    require(
        INTERRUPT_C_OPT_KEY in receipts
        and overlay[INTERRUPT_C_RULE].get('options') == INTERRUPT_ZH_OPT,
        f'基底或隔离层缺少前置回执/译文：{INTERRUPT_C_OPT_KEY_STR}',
    )

    require(
        stock[INTERRUPT_CALT_RULE].get('text') == INTERRUPT_RC9_TEXT_EN
        and stock[INTERRUPT_CALT_RULE].get('options') == INTERRUPT_STOCK_OPT
        and stock[INTERRUPT_C_RULE].get('options') == INTERRUPT_STOCK_OPT,
        'Calt 原版正文或 C/Calt 原版选项偏离见证',
    )
    verify_text_pair(stock, overlay, receipts)
    for key in HELD_RECEIPT_KEYS:
        require(key not in receipts, f'留审或不可达键 {key[2]} 不得写入回执')

    for label, rows in (('RC9 原版', stock), ('隔离层', overlay)):
        for rid, expected in WITNESS_CONTROLS.items():
            row = rows.get(rid)
            require(row is not None, f'{label}: 缺少见证规则 {rid}')
            assert row is not None
            for field, value in expected.items():
                require(
                    row.get(field) == value,
                    f'{label}: {rid}.{field} 控制或留审字段发生漂移',
                )

    for rid, field, reason in HELD_TARGET_FIELDS:
        require(
            overlay[rid].get(field) == stock[rid].get(field),
            f'留审/不可达字段 {rid}.{field} 必须保持 RC9 原版不变：{reason}',
        )

    wreck_written = MK1_WRECK_KEY in receipts
    d_opt_written = INTERRUPT_D_OPT_KEY in receipts
    require(
        wreck_written == d_opt_written,
        f'{MK1_WRECK_RULE}$text 与 {INTERRUPT_D_RULE}$options 必须成对写入或同时留空',
    )

    require(
        stock[MK1_WRECK_RULE].get('text') == MK1_WRECK_RC9_EN,
        f'{MK1_WRECK_RULE}$text 原版值偏离预期',
    )
    expected_wreck = MK1_WRECK_ZH if wreck_written else MK1_WRECK_RC9_EN
    require(
        overlay[MK1_WRECK_RULE].get('text') == expected_wreck,
        f'{MK1_WRECK_RULE}$text 隔离层内容与回执状态不符',
    )
    if wreck_written:
        err = check_rule_text(MK1_WRECK_RC9_EN, expected_wreck)
        require(err is None, f'{MK1_WRECK_RULE}$text 未通过正文守卫：{err}')

    require(
        stock[INTERRUPT_D_RULE].get('options') == INTERRUPT_STOCK_OPT,
        f'{INTERRUPT_D_RULE}$options 原版值偏离预期',
    )
    expected_d_opt = INTERRUPT_ZH_OPT if d_opt_written else INTERRUPT_STOCK_OPT
    require(
        overlay[INTERRUPT_D_RULE].get('options') == expected_d_opt,
        f'{INTERRUPT_D_RULE}$options 隔离层内容与回执状态不符',
    )
    if d_opt_written:
        err = check_options(INTERRUPT_STOCK_OPT, expected_d_opt)
        require(err is None, f'{INTERRUPT_D_RULE}$options 未通过选项守卫：{err}')


def verify_export_terms(
    old: Mapping[str, Mapping[str, str]],
    localized: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    current: Mapping[str, Mapping[str, str]],
    previous: Sequence[Mapping[str, object]],
) -> set[str]:
    """Confirm no RC9-new export terms are required for mk1_wreckDetails or D/Calt.

    Returns the empty set of keys to export as ``stage: 0`` terms so the shared
    exporter can call this check without admitting unreachable Calt fields or
    splitting D$text away from RC8 key #12920 (C$text).
    """
    try:
        verify_legacy_sources(old, localized, stock)
    except ReviewRequired as exc:
        raise ExportRejected(str(exc)) from exc

    if EXPORT_FIELDS:
        raise ExportRejected('EXPORT_FIELDS 必须为空，本批无须新译词条')

    for rid, expected in WITNESS_CONTROLS.items():
        if not expected.items() <= current.get(rid, {}).items():
            raise ExportRejected(f'{rid}: 隔离层控制或派发见证发生漂移')

    if current[MK1_WRECK_RULE].get('text') != MK1_WRECK_ZH:
        raise ExportRejected(f'{MK1_WRECK_KEY_STR}: 须先核实已写入复用译文')
    if current[INTERRUPT_D_RULE].get('options') != INTERRUPT_ZH_OPT:
        raise ExportRejected(f'{INTERRUPT_D_OPT_KEY_STR}: 须先核实已写入复用选项')
    if current[INTERRUPT_C_RULE].get('options') != INTERRUPT_ZH_OPT:
        raise ExportRejected(f'{INTERRUPT_C_OPT_KEY_STR}: 同源选项缺失译文')

    pair = (
        current[INTERRUPT_C_RULE].get('text'),
        current[INTERRUPT_D_RULE].get('text'),
    )
    if pair not in ((INTERRUPT_RC9_TEXT_EN,) * 2, (INTERRUPT_RC8_TEXT_ZH,) * 2):
        raise ExportRejected('C/D 正文须同时为原版或同时复用 #12920')
    for rid, field, reason in HELD_TARGET_FIELDS:
        if current[rid].get(field) != stock[rid].get(field):
            raise ExportRejected(f'{rid}.{field}: 不得偏离 RC9 原版（{reason}）')

    forbidden_keys = {
        INTERRUPT_D_OPT_KEY_STR,
        INTERRUPT_D_TEXT_KEY_STR,
        INTERRUPT_CALT_OPT_KEY_STR,
        INTERRUPT_CALT_TEXT_KEY_STR,
    }
    previous_keys = {str(row.get('key', '')) for row in previous}
    overlap = forbidden_keys & previous_keys
    if overlap:
        raise ExportRejected(f'项目词条不应包含复用或留审键：{sorted(overlap)}')

    for key, source, translation in (
        (MK1_WRECK_KEY_STR, MK1_WRECK_RC8_EN, MK1_WRECK_ZH),
        (INTERRUPT_C_TEXT_KEY_STR, INTERRUPT_RC8_TEXT_EN, INTERRUPT_RC8_TEXT_ZH),
    ):
        rows = [row for row in previous if row.get('key') == key]
        if len(rows) != 1:
            raise ExportRejected(f'{key}: 旧项目词条缺失或重复')
        if (
            rows[0].get('original') != source
            or rows[0].get('translation') != translation
        ):
            raise ExportRejected(f'{key}: 旧项目原文或译文漂移')
    return set()
