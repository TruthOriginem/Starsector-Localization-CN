"""Exact reachability, legacy-source, overlay, and export guards for Elek comms."""

from __future__ import annotations

import re
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import check_options, check_rule_text

Key = tuple[str, str, str]
Rows = Mapping[str, Mapping[str, str]]

TARGET_RULE_IDS: tuple[str, ...] = (
    'gaDHOvisitElekIntroRejected',
    'gaDHOvisitElekIntroMetComms',
    'gaDHOabyssEndElekStartComms',
    'gaDHOvisitElekCommsStart2',
    'gaDHOabyssEndElekStartCommsB',
    'gaDHOvisitElekCommsStart2B',
    'gaDHOelekGreeting',
    'gaDHOelekGreetingAgain',
)

REACHABLE_RULE_IDS: tuple[str, ...] = (
    'gaDHOvisitElekIntroRejected',
    'gaDHOelekGreeting',
    'gaDHOelekGreetingAgain',
)

UNREACHABLE_RULE_IDS: tuple[str, ...] = (
    'gaDHOvisitElekIntroMetComms',
    'gaDHOabyssEndElekStartComms',
    'gaDHOvisitElekCommsStart2',
    'gaDHOabyssEndElekStartCommsB',
    'gaDHOvisitElekCommsStart2B',
)

# Exact RC9-new/revised reachable visible fields ready for export_rc9_new_rule_terms.
EXPORT_FIELDS: dict[str, tuple[str, ...]] = {
    'gaDHOvisitElekIntroRejected': ('options',),
    'gaDHOelekGreeting': ('text',),
    'gaDHOelekGreetingAgain': ('text',),
}

EXPORT_KEYS: frozenset[str] = frozenset(
    f'rules.csv#{rid}${field}'
    for rid, fields in EXPORT_FIELDS.items()
    for field in fields
)

# Zero safe verbatim old-repo writes: all 8 rules stay stock in the data overlay.
TARGET_KEYS: tuple[Key, ...] = ()

OPTION_LINE_RE = re.compile(r'^((?:[0-9]+:)?[A-Za-z0-9_]+):([^\r\n]+)$', re.M)
DISPLAY_LINE_RE = re.compile(
    r'^[ \t]*(?:SetTooltip [A-Za-z0-9_]+|AddTextSmall)[ \t]+"'
    r'((?:\\.|[^"\\\r\n])+)"(?:[ \t]+\w+)?[ \t]*$',
    re.M,
)

STOCK_RULES: dict[str, dict[str, str]] = {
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
            'gaDHO_visitElekIntro2y:"I\'m $playerName, remember? '
            'I\'ve found your sensor array on the Fringe."'
        ),
        'notes': '',
    },
    'gaDHOvisitElekIntroMetComms': {
        'id': 'gaDHOvisitElekIntroMetComms',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_visitElekIntro\n'
            '$player.metElek\n'
            '$gaDHO_didFirstCommsAttempt'
        ),
        'script': '$gaDHO_askedForPay = false',
        'text': '',
        'options': (
            'gaDHO_visitElekIntro2:"I\'m $playerName. '
            'I tried to contact you via comms..."'
        ),
        'notes': '',
    },
    'gaDHOabyssEndElekStartComms': {
        'id': 'gaDHOabyssEndElekStartComms',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$id == elek\n'
            '$global.gaDHO_inProgress\n'
            '!$gaDHO_didFirstCommsAttempt\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ARRAY_THEN_ELEK\n'
            '!$global.gaDHO_rejectedOffer\n'
            '$gaDHO_arrayThenElekThenAbyss\n'
            '!$global.gaDHO_declinedTwice2'
        ),
        'script': '',
        'text': '',
        'options': (
            'gaDHO_visitElekCommsStart:"I found your modified sensor array '
            'on the Fringe..."'
        ),
        'notes': '',
    },
    'gaDHOvisitElekCommsStart2': {
        'id': 'gaDHOvisitElekCommsStart2',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElekCommsStart',
        'script': '$gaDHO_didFirstCommsAttempt = true',
        'text': (
            '"I\'m not available for questions right now," '
            'he says, cutting you off.\n\n'
            '"Office hours are in the syllabus provided by my teaching assistant. '
            'Please visit my office at an appropriate time, thank-you and goodbye."\n\n'
            'He hits the comms cut-off.'
        ),
        'options': 'cutCommLink:Cut the comms',
        'notes': '',
    },
    'gaDHOabyssEndElekStartCommsB': {
        'id': 'gaDHOabyssEndElekStartCommsB',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$id == elek\n'
            '$global.gaDHO_inProgress\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ARRAY_THEN_ELEK\n'
            '!$global.gaDHO_rejectedOffer\n'
            '$gaDHO_arrayThenElekThenAbyss\n'
            '$gaDHO_didFirstCommsAttempt\n'
            '!$global.gaDHO_declinedTwice2'
        ),
        'script': '',
        'text': '',
        'options': (
            'gaDHO_visitElekCommsStartB:"Elek. I found your sensor array. '
            'There were strange readings."'
        ),
        'notes': '',
    },
    'gaDHOvisitElekCommsStart2B': {
        'id': 'gaDHOvisitElekCommsStart2B',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElekCommsStartB',
        'script': '',
        'text': (
            '"I\'m not available right now," he says without looking up. '
            '"Office hours are in the syllabus, good-bye."\n\n'
            'He hits the comms cut-off.\n\n'
            'Perhaps an in-person visit will force him to listen to you.'
        ),
        'options': 'cutCommLink:Cut the comms',
        'notes': '',
    },
    'gaDHOelekGreeting': {
        'id': 'gaDHOelekGreeting',
        'trigger': 'PickGreeting',
        'conditions': (
            '$id == elek\n!$contact_printedFirstReturnGreeting\n$gaDHO_answerInvite'
        ),
        'script': (
            'ShowPersonVisual true elek\n'
            '$contact_printedFirstReturnGreeting = true 0\n'
            'FireAll PopulateOptions'
        ),
        'text': (
            'The comms take a moment to connect.\n\n'
            '"I\'m very busy," says Elek. You can see the back of his head as he '
            'configures something on a secondary interface. "TriOS, end comms." '
            'A pause. "End. Comms. Stupid-"\n\n'
            'The comms cut.\n'
            'OR\n'
            'After a moment, the comms flicker into a stable connection. '
            "Elek's attention appears to be focused on his datapad; he doesn't "
            'even look into the feed.\n\n'
            '"Is the comms buffer insufficient for your purposes? My mind is fully '
            'occupied and I shall bear no interruption. Good day!"\n\n'
            'The comms cut.'
        ),
        'options': '',
        'notes': '',
    },
    'gaDHOelekGreetingAgain': {
        'id': 'gaDHOelekGreetingAgain',
        'trigger': 'PickGreeting',
        'conditions': (
            '$id == elek\n$contact_printedFirstReturnGreeting\n$gaDHO_answerInvite'
        ),
        'script': 'ShowPersonVisual true elek\nFireAll PopulateOptions',
        'text': (
            'After a moment the comms connect.\n\n'
            '"What?" A holographic planetoid whizzes past Elek\'s head. '
            '"Did we not just speak? I\'m in the middle of calibrating my model, '
            'good-bye. TriOS, end-"\n\n'
            'The comms cut.\n\n'
            "You may need to visit Elek's office directly in order to initiate "
            'a proper conversation.'
        ),
        'options': '',
        'notes': '',
    },
}

RC8_OLD_INTROZ_EN = (
    'gaDHO_visitElekIntro2y:"I\'m $playerName. '
    'I found your modified sensor array on the Fringe."'
)
RC8_OLD_INTROZ_ZH = (
    'gaDHO_visitElekIntro2y:"我是 $playerName，'
    '我在边缘星区找到了你那个改装过的传感器阵列。"'
)
RC8_CUT_COMMS_SOURCE_RULE = 'GAPZArroyoKelise3'

# Non-display control fields verified across stock & overlay for neighbor dispatch.
WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'gaDHOvisitElekStartB': {
        'id': 'gaDHOvisitElekStartB',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$id == station_galatia_academy\n'
            '$global.gaDHO_inProgress\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ARRAY_THEN_ELEK\n'
            '!$global.gaDHO_rejectedOffer'
        ),
        'script': '',
    },
    'gaDHOvisitElek': {
        'id': 'gaDHOvisitElek',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElek',
        'script': (
            'BeginConversation elek\n'
            '$option = gaDHO_visitElekIntro 0\n'
            'FireBest DialogOptionSelected'
        ),
    },
    'gaDHOvisitElekIntro': {
        'id': 'gaDHOvisitElekIntro',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElekIntro',
        'script': '$player.metElek = true\n$gaDHO_askedForPay = false',
    },
    'gaDHOvisitElekIntroMet': {
        'id': 'gaDHOvisitElekIntroMet',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_visitElekIntro\n'
            '$player.metElek\n'
            '$global.gaIntro2_missionCompleted score:2'
        ),
        'script': '$gaDHO_askedForPay = false',
    },
    'gaDHOvisitElekIntroMetz': {
        'id': 'gaDHOvisitElekIntroMetz',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_visitElekIntro\n'
            '$player.metElek\n'
            '!$global.gaDHO_rejectedOffer\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ARRAY_THEN_ELEK'
        ),
        'script': '$gaDHO_arrayThenElekThenAbyss = true\n$gaDHO_askedForPay = false',
    },
    'gaDHOvisitElekIntroArrayFirst': {
        'id': 'gaDHOvisitElekIntroArrayFirst',
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaDHO_visitElekIntro\n'
            '!$player.metElek\n'
            '!$global.gaDHO_rejectedOffer\n'
            'Call $global.gaDHO_ref updateData\n'
            '$gaDHO_stage == ARRAY_THEN_ELEK'
        ),
        'script': (
            '$gaDHO_arrayThenElekThenAbyss = true\n'
            '$gaDHO_askedForPay = false\n'
            '$player.metElek = true'
        ),
    },
    'gaDHOvisitElekAltEnd': {
        'id': 'gaDHOvisitElekAltEnd',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_visitElekAltEnd',
        'script': (
            '$global.gaDHO_gotCoordinates = true\nCall $global.gaDHO_ref updateStage'
        ),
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
    },
    'defaultElekGreeting': {
        'id': 'defaultElekGreeting',
        'trigger': 'PickGreeting',
        'conditions': '$id == elek\n!$contact_printedFirstReturnGreeting',
        'script': (
            'ShowPersonVisual true elek\n'
            '$contact_printedFirstReturnGreeting = true 0\n'
            'FireAll PopulateOptions'
        ),
    },
    'defaultElekGreetingAgain': {
        'id': 'defaultElekGreetingAgain',
        'trigger': 'PickGreeting',
        'conditions': '$id == elek\n$contact_printedFirstReturnGreeting',
        'script': 'ShowPersonVisual true elek\nFireAll PopulateOptions',
    },
    'gaDHOhook4': {
        'id': 'gaDHOhook4',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_hook4',
        'script': (
            'SetPersonPortrait elek "elek"\n'
            'SetPersonHidden elek false\n'
            'EndConversation DO_NOT_FIRE\n'
            'ShowDefaultVisual\n'
            'BeginMission gaDHO\n'
            'FireBest MarketPostDock'
        ),
    },
    'gaDHOhook3met': {
        'id': 'gaDHOhook3met',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDHO_hook4\n$player.metElek',
        'script': (
            'SetPersonPortrait elek "elek"\n'
            'SetPersonHidden elek false\n'
            'EndConversation DO_NOT_FIRE\n'
            'ShowDefaultVisual\n'
            'BeginMission gaDHO\n'
            'FireBest MarketPostDock'
        ),
    },
    'convDefault': {
        'id': 'convDefault',
        'trigger': 'OpenCDE',
        'conditions': '',
        'script': (
            'AddText "Establishing connection..." buttonText\nFireBest PickGreeting'
        ),
    },
    'convOptionLeave': {
        'id': 'convOptionLeave',
        'trigger': 'PopulateOptions',
        'conditions': '$isPerson\n!$cutCommLinkPolite',
        'script': 'SetShortcut cutCommLink "ESCAPE"',
    },
    'convEnd': {
        'id': 'convEnd',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == cutCommLink',
        'script': 'ShowDefaultVisual\nEndConversation',
    },
}

OFFICE_ALT_CHAIN_IDS: tuple[str, ...] = (
    'gaDHOvisitElekIntroMetz',
    'gaDHOvisitElekIntroArrayFirst',
    'gaDHOvisitElekIntro2z',
    'gaDHOvisitElekIntro2y',
    'gaDHOvisitElekIntro2x',
    'gaDHOvisitElekAltIntroA2a',
    'gaDHOvisitElekAltIntroA2b',
    'gaDHOvisitElekAltIntroA2c',
    'gaDHOvisitElekAltIntro3',
    'gaDHOvisitElekAltIntroPayment',
    'gaDHOvisitElekAltIntroPayment2a',
    'gaDHOvisitElekAltIntroPayment2b',
    'gaDHOvisitElekAltIntroBusiness',
    'gaDHOvisitElekAltIntroBusiness100k',
    'gaDHOvisitElekAltIntroPiracy',
    'gaDHOvisitElekAltTransferData',
    'gaDHOvisitElekAltTransferDataB',
    'gaDHOvisitElekAltTransferDataB2',
    'gaDHOvisitElekAltIntro4',
    'gaDHOvisitElekAltWhatIsItReroute',
    'gaDHOvisitElekAltWhatIsIt',
    'gaDHOvisitElekAltWhatIsIt2',
    'gaDHOvisitElekAltWhatIsIt3a',
    'gaDHOvisitElekAltWhatIsIt3b',
    'gaDHOvisitElekAltAskHubOptA',
    'gaDHOvisitElekAltAskHubOptB',
    'gaDHOvisitElekAltAskHubOptC',
    'gaDHOvisitElekAltAboutThatPayment',
    'gaDHOvisitElekAltAboutPayCheck',
    'gaDHOvisitElekAltPayment50k',
    'gaDHOvisitElekAltPayment100k',
    'gaDHOvisitElekAltPayment75k',
    'gaDHOvisitElekAltNoPayment',
    'gaDHOvisitElekAltNoPaymentLie',
    'gaDHOvisitElekAltPaymentOutA',
    'gaDHOvisitElekAltPaymentOutB',
    'gaDHOvisitElekAltWrapup0',
    'gaDHOvisitElekAltWrapup1',
    'gaDHOvisitElekAltWrapup2',
    'gaDHOvisitElekAltWrapup3z',
    'gaDHOvisitElekAltWrapup3a',
    'gaDHOvisitElekAltWrapup4a',
    'gaDHOvisitElekAltWrapup3b',
    'gaDHOvisitElekAltWrapupTT1',
    'gaDHOvisitElekAltWrapupTT2a',
    'gaDHOvisitElekAltWrapupTT2b',
    'gaDHOvisitElekAltWrapupTT2c',
    'gaDHOvisitElekAltWrapUp0',
    'gaDHOvisitElekAltWrapUp1',
)

ALL_RULE_FIELDS: tuple[str, ...] = (
    'id',
    'trigger',
    'conditions',
    'script',
    'text',
    'options',
    'notes',
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def _active_lines(value: str) -> list[str]:
    return [
        line.strip()
        for line in value.splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    ]


def _display_parts(column: str, value: str) -> list[str]:
    if column == 'text':
        return [value] if value.strip() else []
    if column == 'options':
        return [label for _, label in OPTION_LINE_RE.findall(value)]
    return DISPLAY_LINE_RE.findall(value)


def _display_identity(value: str) -> str:
    return ' '.join(value.strip().strip('"').casefold().split())


def _legacy_display(original: Rows) -> set[str]:
    return {
        _display_identity(part)
        for row in original.values()
        for column in ('text', 'options', 'script')
        for value in _display_parts(column, row.get(column, ''))
        for part in (value, *value.split('\nOR\n'))
    }


def _verify_unreachability_and_controls(
    label: str, rows: Rows, *, connection_translated: bool = False
) -> None:
    for rid, expected in STOCK_RULES.items():
        row = rows.get(rid)
        require(row is not None, f'{label}: 缺少目标规则 {rid}')
        assert row is not None
        for field in ALL_RULE_FIELDS:
            require(
                row.get(field, '') == expected[field],
                f'{label}: {rid}.{field} 与 RC9 原版见证不符',
            )

    for rid, expected in WITNESS_CONTROLS.items():
        row = rows.get(rid)
        require(row is not None, f'{label}: 缺少控制见证规则 {rid}')
        assert row is not None
        for field, value in expected.items():
            if connection_translated and (rid, field) == ('convDefault', 'script'):
                value = 'AddText "正在建立连接..." buttonText\nFireBest PickGreeting'
            require(
                row.get(field, '') == value,
                f'{label}: {rid}.{field} 控制路由发生漂移',
            )

    # Structural proof that gaDHOabyssEndElekStartComms* and CommsStart2* are dead.
    abyss_flag_writers = [
        rid
        for rid, row in rows.items()
        if any(
            'gaDHO_arrayThenElekThenAbyss' in line and '=' in line
            for line in _active_lines(row.get('script', ''))
        )
    ]
    require(
        abyss_flag_writers
        == ['gaDHOvisitElekIntroMetz', 'gaDHOvisitElekIntroArrayFirst'],
        f'{label}: $gaDHO_arrayThenElekThenAbyss 写入点异常：{abyss_flag_writers}',
    )

    comms_attempt_writers = [
        rid
        for rid, row in rows.items()
        if any(
            'gaDHO_didFirstCommsAttempt' in line and '=' in line
            for line in _active_lines(row.get('script', ''))
        )
    ]
    require(
        comms_attempt_writers == ['gaDHOvisitElekCommsStart2'],
        f'{label}: $gaDHO_didFirstCommsAttempt 写入点异常：{comms_attempt_writers}',
    )

    comms_start_producers = [
        rid
        for rid, row in rows.items()
        if any(
            line.split(':', 1)[0] == 'gaDHO_visitElekCommsStart'
            or re.match(r'^\d+:gaDHO_visitElekCommsStart:', line)
            for line in _active_lines(row.get('options', ''))
        )
    ]
    require(
        comms_start_producers == ['gaDHOabyssEndElekStartComms'],
        f'{label}: gaDHO_visitElekCommsStart 发布者异常：{comms_start_producers}',
    )

    comms_start_b_producers = [
        rid
        for rid, row in rows.items()
        if any(
            line.split(':', 1)[0] == 'gaDHO_visitElekCommsStartB'
            or re.match(r'^\d+:gaDHO_visitElekCommsStartB:', line)
            for line in _active_lines(row.get('options', ''))
        )
    ]
    require(
        comms_start_b_producers == ['gaDHOabyssEndElekStartCommsB'],
        f'{label}: gaDHO_visitElekCommsStartB 发布者异常：{comms_start_b_producers}',
    )

    # Confirm the office conversation chain offers no intermediate PopulateOptions/exit.
    for rid in OFFICE_ALT_CHAIN_IDS:
        row = rows.get(rid)
        require(row is not None, f'{label}: 缺少办公室对话链节点 {rid}')
        assert row is not None
        script_text = '\n'.join(_active_lines(row.get('script', '')))
        opts_text = '\n'.join(_active_lines(row.get('options', '')))
        for forbidden in (
            'PopulateOptions',
            'EndConversation',
            'DismissDialog',
            'ESCAPE',
        ):
            require(
                forbidden not in script_text,
                f'{label}: {rid}.script 不应存在中途退出/菜单命令 {forbidden}',
            )
        require(
            'cutCommLink' not in opts_text and 'defaultLeave' not in opts_text,
            f'{label}: {rid}.options 不应存在中途退出选项',
        )


def verify_legacy_sources(
    original: Rows,
    localization: Rows,
    stock: Rows,
    *,
    core_dir: Path | None = None,
) -> None:
    """Confirm all 8 rules are RC9-only, 0 safe verbatim old-repo matches exist."""
    for label, rows in (('RC8 原文', original), ('RC8 旧译', localization)):
        for rid in TARGET_RULE_IDS:
            require(rid not in rows, f'{label}不应存在 RC9 新增规则 {rid}')
        require(
            'gaDHOvisitElekIntroz' in rows,
            f'{label}缺少拆分源规则 gaDHOvisitElekIntroz',
        )
    require(
        original['gaDHOvisitElekIntroz'].get('options') == RC8_OLD_INTROZ_EN
        and localization['gaDHOvisitElekIntroz'].get('options') == RC8_OLD_INTROZ_ZH,
        'gaDHOvisitElekIntroz RC8 原文或旧译见证漂移',
    )
    require(
        'gaDHOvisitElekIntroz' not in stock,
        'RC9 原版不应保留已拆分的 gaDHOvisitElekIntroz',
    )
    require(
        RC8_CUT_COMMS_SOURCE_RULE in original
        and original[RC8_CUT_COMMS_SOURCE_RULE]
        .get('options', '')
        .endswith('\ncutCommLink:Cut the comms')
        and localization[RC8_CUT_COMMS_SOURCE_RULE]
        .get('options', '')
        .endswith('\ncutCommLink:切断通讯'),
        f'RC8 {RC8_CUT_COMMS_SOURCE_RULE} Cut the comms 对照见证漂移',
    )

    _verify_unreachability_and_controls('RC9 原版', stock)

    if core_dir is not None and (core_dir / 'starfarer.api.jar').is_file():
        with zipfile.ZipFile(core_dir / 'starfarer.api.jar', 'r') as zf:
            oddity = zf.read(
                'com/fs/starfarer/api/impl/campaign/missions/academy/'
                'GADetectHyperspaceOddity.class'
            )
            for symbol in (
                b'gaDHO_answerInvite',
                b'gaDHO_elekReturn',
                b'VISIT_ELEK',
                b'ARRAY_THEN_ELEK',
                b'GO_TO_LOCATION',
                b'ABYSS_NO_ELEK',
            ):
                require(
                    symbol in oddity,
                    f'RC9 GADetectHyperspaceOddity.class 缺少符号 '
                    f'{symbol.decode("ascii")}',
                )
            for absent in (
                b'gaDHO_didFirstCommsAttempt',
                b'gaDHO_arrayThenElekThenAbyss',
            ):
                require(
                    absent not in oddity,
                    f'RC9 GADetectHyperspaceOddity.class 意外出现符号 '
                    f'{absent.decode("ascii")}',
                )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Rows,
    overlay: Rows,
    receipts: set[Key],
    *,
    core_dir: Path | None = None,
) -> None:
    """Audit guard freezing all 8 Elek comms/intro rules as stock without receipts."""
    for rid in TARGET_RULE_IDS:
        for field in ('script', 'text', 'options'):
            key: Key = ('csv', RULES, f'rules.csv#{rid}${field}')
            require(
                key not in inventory,
                f'RC9 新增规则键 {key[2]} 不得出现在 RC8 盘点中',
            )
            require(
                key not in receipts,
                f'{key[2]} 无安全原样旧译（新增/改词或不可达），不得写入回执',
            )

    array_first_key: Key = (
        'csv',
        RULES,
        'rules.csv#gaDHOvisitElekIntroArrayFirst$options',
    )
    require(
        array_first_key in receipts,
        '既有迁位回执 gaDHOvisitElekIntroArrayFirst$options 不应丢失',
    )
    require(
        overlay['gaDHOvisitElekIntroArrayFirst'].get('options') == RC8_OLD_INTROZ_ZH,
        'gaDHOvisitElekIntroArrayFirst$options 译文漂移',
    )

    _verify_unreachability_and_controls('RC9 原版', stock)
    _verify_unreachability_and_controls(
        '隔离层',
        overlay,
        connection_translated=('csv', RULES, 'rules.csv#convDefault$script')
        in receipts,
    )

    if core_dir is not None and (core_dir / 'starfarer.api.jar').is_file():
        with zipfile.ZipFile(core_dir / 'starfarer.api.jar', 'r') as zf:
            oddity = zf.read(
                'com/fs/starfarer/api/impl/campaign/missions/academy/'
                'GADetectHyperspaceOddity.class'
            )
            require(
                b'gaDHO_answerInvite' in oddity and b'ARRAY_THEN_ELEK' in oddity,
                'RC9 GADetectHyperspaceOddity.class 缺少关键阶段或标志符号',
            )


def verify_elek_comms_new_terms(
    old: Rows,
    localized: Rows,
    stock: Rows,
    current: Rows,
    previous: Sequence[Mapping[str, object]],
    *,
    connection_translated: bool = False,
) -> set[str]:
    """Return the 3 reachable RC9-new/revised Elek export keys."""
    verify_legacy_sources(old, localized, stock)
    _verify_unreachability_and_controls(
        '现行隔离层', current, connection_translated=connection_translated
    )

    require(
        current['gaDHOvisitElekIntroArrayFirst'].get('options') == RC8_OLD_INTROZ_ZH,
        'gaDHOvisitElekIntroArrayFirst$options 须已按既有迁位写入',
    )

    existing = {str(row['key']) for row in previous}
    old_display = _legacy_display(old)

    # Confirm RC8 gaDHOvisitElekIntroz$options matches legacy before admitting Rejected.
    introz_rows = [
        row
        for row in previous
        if row.get('key') == 'rules.csv#gaDHOvisitElekIntroz$options'
    ]
    require(
        len(introz_rows) == 1
        and introz_rows[0].get('original') == RC8_OLD_INTROZ_EN
        and introz_rows[0].get('translation') == RC8_OLD_INTROZ_ZH,
        'gaDHOvisitElekIntroz$options 旧项目词条缺失或发生漂移',
    )

    # Unreachable rules must never be exported.
    for rid in UNREACHABLE_RULE_IDS:
        require(rid not in EXPORT_FIELDS, f'不可达规则 {rid} 不得列入导出清单')
        for field in ('script', 'text', 'options'):
            key = f'rules.csv#{rid}${field}'
            require(key not in existing, f'不可达规则键 {key} 不得出现在旧导出中')

    keys: set[str] = set()
    for rid, fields in EXPORT_FIELDS.items():
        require(rid in REACHABLE_RULE_IDS, f'{rid} 不在可达规则清单中')
        row = stock[rid]
        for field in fields:
            key = f'rules.csv#{rid}${field}'
            value = row[field]
            require(bool(value.strip()), f'{key}: 空显示字段')
            require(key not in existing, f'{key}: 已在项目词条中')
            require(
                value == current[rid][field],
                f'{key}: 现行隔离层已偏离 RC9 原版，不得按未译待审词条导出',
            )
            if field == 'text':
                err = check_rule_text(value, value)
                require(err is None, f'{key}: 规则文本自检失败：{err}')
            elif field == 'options':
                err = check_options(value, value)
                require(err is None, f'{key}: 选项自检失败：{err}')
            parts = _display_parts(field, value)
            require(bool(parts), f'{key}: 未解析出可翻译显示内容')
            for part in parts:
                for alt in (part, *part.split('\nOR\n')):
                    require(
                        _display_identity(alt) not in old_display,
                        f'{key}: 显示文本存在 RC8 同源项：{alt!r}',
                    )
            keys.add(key)

    require(keys == EXPORT_KEYS, f'导出键集漂移：{sorted(keys)}')
    return keys
