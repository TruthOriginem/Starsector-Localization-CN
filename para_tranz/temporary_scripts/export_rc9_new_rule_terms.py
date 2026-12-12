"""Export the confirmed RC9-only rule text, without writing translations."""

import argparse
import json
import re
import tempfile
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rc9_andrada_office_book import guards as book
from para_tranz.temporary_scripts.rc9_dho_array import guards as dho
from para_tranz.temporary_scripts.rc9_dho_followup import guards as followup
from para_tranz.temporary_scripts.rc9_reynard_join_no_options import guards as reynard
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.utils.util import String

REPO = Path(__file__).resolve().parents[2]
LEVELS = (
    'Cooperative',
    'Friendly',
    'Welcoming',
    'Favorable',
    'Neutral',
    'Suspicious',
    'Inhospitable',
    'Hostile',
    'Vengeful',
)
RELATIONSHIP = tuple(f'relLevel{level}DiktatAchilles' for level in LEVELS)
SUPPORT = ('relLevelSDAchillesMoreInfo', 'relLevelSDAchillesMoreInfoCol')
TURN_IN = {
    'aiCores_turnInOptionSelPath': 'DialogOptionSelected',
    'aiCores_turnInResponsePath': 'AICoresTurnedIn',
}
SURVEY = 'surveyNoColonization'
OPENINGS = {
    'ngcRandomStartExtLoneShip': 'ngcRandomExt1',
    'ngcRandomStartExtSmallFleet': 'ngcRandomExt2',
    'ngcRandomStartExtHyperion': 'ngcRandomExt3',
    'ngcSpacerStartExt': 'ngcSpacer',
}
FLEET_ENTRIES = {
    'CSFdefaultGreeting': ('PickGreeting', 'text'),
    'CSFdefaultGreetingAgain': ('PickGreeting', 'text'),
    'cob_requestFleetSupport': ('COB_AddOptions', 'options'),
    'cob_disableSupport': ('COB_DisableOptionsIfNeeded', 'script'),
    'cob_disableSupport2': ('COB_DisableOptionsIfNeeded', 'script'),
    'CallSupportFleetBeginFromBaseCom': ('PopulateOptions', 'options'),
    'CSFcallInFromBaseSel': ('DialogOptionSelected', 'text options'),
    'CallSupportFleetBeginFromRelay': ('CallSupportFleetBegin', 'text options'),
    'SupportFleetCheckAvailableResupply': ('SupportFleetCheckAvailable', 'script'),
    'SupportFleetCheckAvailableTF': ('SupportFleetCheckAvailable', 'script'),
    'CallSupportFleetReturnCommRelay': ('DialogOptionSelected', 'text'),
    'CallSupportFleetReturnPerson': ('DialogOptionSelected', 'text'),
    'CallSupportFleetPickSize1': ('CallSupportFleetPickSize', 'text options'),
    'CallSupportFleetPickSize2': ('CallSupportFleetPickSize', 'text options'),
}
FLEET_CHOICE = ('csf_supplyFleet', 'csf_taskForce', 'csf_neverMind')
FLEET_SIZE_CHOICE = ('csf_small', 'csf_medium', 'csf_large', 'csf_neverMind')
SUPPORT_FLEET_OPTIONS = {
    'cob_requestFleetSupport': ('12:COB_support',),
    'CallSupportFleetBeginFromBaseCom': ('csf_callInFromBase',),
    'CSFcallInFromBaseSel': FLEET_CHOICE,
    'CallSupportFleetBeginFromRelay': FLEET_CHOICE,
    'CallSupportFleetPickSize1': FLEET_SIZE_CHOICE,
    'CallSupportFleetPickSize2': FLEET_SIZE_CHOICE,
}
SUPPORT_FLEET_TOOLTIPS = {
    'cob_disableSupport': 'COB_support',
    'cob_disableSupport2': 'COB_support',
    'SupportFleetCheckAvailableResupply': 'csf_supplyFleet',
    'SupportFleetCheckAvailableTF': 'csf_taskForce',
}
FLEET_DISPATCH = {
    'cob_openDialog': ('FireAll COB_AddOptions', 'FireBest COB_DisableOptionsIfNeeded'),
    'cob_supportSel': ('FireBest CallSupportFleetBegin',),
    'CSFdefaultGreeting': ('FireAll PopulateOptions',),
    'CSFdefaultGreetingAgain': ('FireAll PopulateOptions',),
    'CSFcallInFromBaseSel': ('FireAll SupportFleetCheckAvailable',),
    'CallSupportFleetBeginFromRelay': ('FireAll SupportFleetCheckAvailable',),
    'csf_supplyFleetSel': (
        '$fleetType = RESUPPLY 0',
        'FireBest CallSupportFleetPickSize',
    ),
    'csf_taskForceSel': (
        '$fleetType = TASK_FORCE 0',
        'FireBest CallSupportFleetPickSize',
    ),
}

RETIRE_DESTINATIONS = {
    'Own': 'Colony',
    'OwnPlural': 'Colony',
    'LuddicA': 'Gilead',
    'LuddicB': 'Tartessus',
    'Qaras': 'Qaras',
    'Chalcedon': 'Chalcedon',
    'TT': 'EochuBres',
    'Galatia': 'Galatia',
    'HegemonyCom': 'Coatl',
    'LeagueFikenhild': 'Fikenhild',
    'LeagueKazeronHannan': 'KazeronHannan',
    'LeagueKazeronKato': 'KazeronKato',
    'LeagueKazeronYaribay': 'KazeronYaribay',
    'LeagueOwn': 'Demarchon',
    'LeagueOwnPlural': 'Demarchon',
    'IndieAsharu': 'Asharu',
    'IndieNovaMaxios': 'NovaMaxios',
    'Neutral': 'Neutral',
}
RETIRE_FIELDS: dict[str, tuple[str, ...]] = {
    f'retire_option{suffix}': ('options', 'script') for suffix in RETIRE_DESTINATIONS
}
RETIRE_FIELDS.update(
    {
        f'Retire{destination}Sel': ('text',)
        for destination in RETIRE_DESTINATIONS.values()
    }
)
RETIRE_FIELDS.update(
    {
        'BeginRetirement': ('text', 'options', 'script'),
        'BeginRetirementOptional': ('text',),
        'retire_gracefullySel': ('text',),
        'retire_NOSel': ('text', 'options', 'script'),
        'retire_optionNoCydonia': ('options',),
        'retire_optionNo': ('options',),
        'retire_optionNoHistorian': ('options',),
    }
)
ARROYO_INESIS_DISPATCH = {
    'RayanArroyoDefaultGreeting': (
        'PickGreeting',
        '$id == arroyo score:1000',
        'FireAll PopulateOptions',
    ),
    'RayanArroyoDefaultBack': (
        'DialogOptionSelected',
        '$option == defaultBackConv\n$id == arroyo score:1000',
        'FireAll PopulateOptions',
    ),
    'InesisGreetingDefault': (
        'PickGreeting',
        '$id == faro_inesis score:1000',
        '$player.metFaroInesis = true',
    ),
}
# Trigger, conditions, script, display columns, ordered option IDs with priorities.
DialogEntry = tuple[str, str, str, str, tuple[str, ...]]
ARROYO_INESIS_ENTRIES: dict[str, DialogEntry] = {
    'ArroyoAskAboutInesis': (
        'PopulateOptions',
        '$id == arroyo\n$player.metFaroInesis\n!$askedAboutFaroInesis',
        '',
        'options',
        ('arroyo_askAboutInesis1',),
    ),
    'ArroyoAskAboutInesis1': (
        'DialogOptionSelected',
        '$option == arroyo_askAboutInesis1',
        '$askedAboutFaroInesis = true',
        'text options',
        (
            'arroyo_askAboutInesis2a',
            'arroyo_askAboutInesis2b',
            'arroyo_askAboutInesis2c',
        ),
    ),
    'ArroyoAskAboutInesis2a': (
        'DialogOptionSelected',
        '$option == arroyo_askAboutInesis2a',
        '',
        'text options',
        ('arroyo_askAboutInesis2b2',),
    ),
    'ArroyoAskAboutInesis2b': (
        'DialogOptionSelected',
        '$option == arroyo_askAboutInesis2b',
        '',
        'text options',
        ('arroyo_askAboutInesis2b2',),
    ),
    'ArroyoAskAboutInesis2b2': (
        'DialogOptionSelected',
        '$option == arroyo_askAboutInesis2b2',
        'FireAll PopulateOptions',
        'text',
        (),
    ),
    'ArroyoAskAboutInesis2c': (
        'DialogOptionSelected',
        '$option == arroyo_askAboutInesis2c',
        '',
        'text options',
        ('arroyo_askAboutInesis3',),
    ),
    'ArroyoAskAboutInesis3': (
        'DialogOptionSelected',
        '$option == arroyo_askAboutInesis3',
        'AdjustRepActivePerson 1\nFireAll PopulateOptions',
        'text',
        (),
    ),
}

INESIS_ENTRIES: dict[str, DialogEntry] = {
    'InesisGreetingDefault': (
        'PickGreeting',
        '$id == faro_inesis score:1000',
        'ShowPersonVisual\n$player.metFaroInesis = true\n'
        '$contact_printedFirstReturnGreeting = true 0\nFireAll PopulateOptions',
        'text',
        (),
    ),
    'InesisGreetingDefaultAgain': (
        'PickGreeting',
        '$id == faro_inesis score:1000\n$contact_printedFirstReturnGreeting',
        'ShowPersonVisual\nFireAll PopulateOptions',
        'text',
        (),
    ),
    'InesisZGRstartOpt': (
        'PopulateOptions',
        '$id == faro_inesis\n!$ZGRtoldMe\n$player.gotInesisContactFromZGR',
        '',
        'options',
        ('1:inesis_zgrTold',),
    ),
    'SD7SInesisFromTTcontactOpt': (
        'PopulateOptions',
        '$id == faro_inesis\n!$didInesisIntro\n$global.sd7s_gotInesisContactFromTT\n'
        '!$player.gotInesisContactFromZGR\n!$global.sd7s_decryptedAndradaFiles',
        '',
        'options',
        ('1:inesis_contactToldDecrypt',),
    ),
    'SD7SInesisFromTTcontactSel': (
        'DialogOptionSelected',
        '$option == inesis_contactToldDecrypt',
        '$didInesisIntro = true\nFireAll PopulateOptions',
        'text',
        (),
    ),
    'InesisZGRstartOptSel': (
        'DialogOptionSelected',
        '$option == inesis_zgrTold',
        '$ZGRtoldMe = true\n$didInesisIntro = true\nFireAll InesisZGRhubOpts',
        'text',
        (),
    ),
    'InesisZGRdiscussOpt': (
        'PopulateOptions',
        '$id == faro_inesis\n$ZGRtoldMe',
        '',
        'options',
        ('10:inesis_zgrHubStart',),
    ),
    'InesisZGRhubStart': (
        'DialogOptionSelected',
        '$option == inesis_zgrHubStart',
        'FireAll InesisZGRhubOpts',
        'text',
        (),
    ),
    'InesisZGRhubBack': ('InesisZGRhubOpts', '', '', 'options', ('defaultBackConv',)),
    'InesisZGRhubAutoExit': (
        'InesisZGRhubOpts',
        '!ZGRTurnIn playerHasSellableItems',
        'FireAll PopulateOptions',
        'text',
        (),
    ),
    'InesisAskWhatDoOpt': (
        'PopulateOptions',
        '$id == faro_inesis\n!$whatDoYouDo\n$didInesisIntro',
        '',
        'options',
        ('50:inesis_askWhatDo',),
    ),
    'InesisAskWhatDoSel': (
        'DialogOptionSelected',
        '$option == inesis_askWhatDo',
        '$whatDoYouDo = true',
        'text options',
        ('inesis_askWhatDo2a', 'inesis_askWhatDo2b'),
    ),
    **{
        f'InesisAskWhatDo2{choice}{suffix}': (
            'DialogOptionSelected',
            f'$option == inesis_askWhatDo2{choice}{condition}',
            'FireAll PopulateOptions',
            'text',
            (),
        )
        for choice in ('a', 'b')
        for suffix, condition in (('', ''), ('NoZGR', '\n!$ZGRtoldMe'))
    },
    'InesisOfferContactStart': (
        'DialogOptionSelected',
        '$option == inesis_offerContactStart',
        '$offeredContactStatus = true',
        'text',
        (
            'inesis_offerContactStartA',
            'inesis_offerContactStartB',
            'inesis_offerContactStartC',
        ),
    ),
    **{
        f'InesisOfferContactStart{choice}': (
            'DialogOptionSelected',
            f'$option == inesis_offerContactStart{choice}',
            '$option = inesis_offerContactStart2 0\nFireBest DialogOptionSelected',
            'text',
            (),
        )
        for choice in 'ABC'
    },
    'InesisOfferContactStart2': (
        'DialogOptionSelected',
        '$option == inesis_offerContactStart2',
        'AddPotentialContact faro_inesis\nFireAll PopulateOptions',
        'text',
        (),
    ),
    'InesisTechTurnInResponseFirst': (
        'ZGRItemsTurnedIn',
        '$id == faro_inesis\n!$didFirstSale',
        '$didFirstSale = true\nFireAll PopulateOptions',
        'text',
        (),
    ),
    'InesisTechTurnInResponseDefault': (
        'ZGRItemsTurnedIn',
        '$id == faro_inesis\n$didFirstSale',
        'FireAll PopulateOptions',
        'text',
        (),
    ),
    **{
        f'InesisTechTurnInResponse{kind}': (
            'ZGRItemsTurnedIn',
            '$id == faro_inesis\n'
            f'$player.itemValueSoldToZGRJustNow{kind} > '
            f'$player.itemValueSoldToZGRJustNow{other}\n!$didFirstSale',
            f'$didFirstSale{kind} = true\n'
            '$didFirstSale = true\nFireAll PopulateOptions',
            'text',
            (),
        )
        for kind, other in (('Threat', 'Monster'), ('Monster', 'Threat'))
    },
}
ZGR_ENTRIES: dict[str, DialogEntry] = {
    'ZGRtechReturnDisableOMKIcheck': (
        'ZGRdisableTurnInTech',
        '!ZGRTurnIn playerHasSellableItems\n$global.foundOneslaught\n'
        '!$offeredToSellOneslaught\n!$global.gaveZGRoneslaughtAccess\n'
        'PlayerFleetHasShipWithBaseHull onslaught_mk1',
        '',
        'text',
        ('1:zgr_makePitch9OMKIbuy',),
    ),
    'ZGRstartPitch9aNoThreat': (
        'DialogOptionSelected',
        '$option == zgr_makePitch9a\n!$global.foundOneslaught',
        '$option = zgr_makePitch10 0\nFireBest DialogOptionSelected',
        'text',
        (),
    ),
}
ZGR_ROUTES = {
    'ZGRtechReturn': (
        'PopulateOptions',
        '$id == glamor_rotanev\n$player.returnedToZGRpostWeird\n!$saidTechReturn',
        'FireBest ZGRdisableTurnInTech',
    ),
    'ZGRtechReturnAgain': (
        'PopulateOptions',
        '$id == glamor_rotanev score\n$player.returnedToZGRpostWeird\n$saidTechReturn',
        'FireBest ZGRdisableTurnInTech',
    ),
    'ZGRstartPitch8': (
        'DialogOptionSelected',
        '$option == zgr_makePitch8',
        'FireAll ZGRstartPitch8opts',
    ),
    'ZGRstartPitch8respA': (
        'ZGRstartPitch8opts',
        '!$player.encounteredWeird\n!$global.foundOneslaught',
        '',
    ),
    'ZGRstartPitch10': ('DialogOptionSelected', '$option == zgr_makePitch10', ''),
    'ZGRmakePitch9OMKIbuy': (
        'DialogOptionSelected',
        '$option == zgr_makePitch9OMKIbuy',
        '$offeredToSellOneslaught = true',
    ),
}
SD_COMMISSION = '$player.fcm_faction == sindrian_diktat'
# Two commission-only tooltip pairs. Each targets options from the same FireAll.
SDTU_TOOLTIPS = {
    'sdtuHyderTalkRound2CheckA': (
        'SDTUHyderTalkRound2Options',
        '!$global.sdtu_fulfilledPromiseToPatrolTraitor',
        (
            ('sdtuHyderTalkRound2OptionsB', 'sdtu_hyderTalk2Transfer'),
            ('sdtuHyderTalkRound2OptionsC', 'sdtu_hyderTalk2ToMacario'),
        ),
    ),
    'sdtuCadenDemandOptSDcom': (
        'SDTUCadenDemandOptions',
        '!$global.sdtu_umbraAgentCoop',
        (
            ('sdtuCadenDemandOptA', 'sdtu_cadenAgentTransfer'),
            ('sdtuCadenDemandOptB', 'sdtu_cadenAgentMacario'),
        ),
    ),
}
SDTU_ENTRIES: dict[str, DialogEntry] = {
    'sdtuNewsEndGlory': (
        'DialogOptionSelected',
        '$option == sdtu_returnNewsEndGlory',
        '$player.ethosOrder++\n$player.sd_trueBeliever++\n#$hate++',
        'text',
        ('sdtu_returnNewsEnd',),
    ),
    'sdtuCadenMacFreelancer1sd': (
        'DialogOptionSelected',
        f'$option == sdtu_cadenMacFreelancer1\n{SD_COMMISSION}',
        'FireAll SDTUCadenExecReplies',
        'text',
        (),
    ),
    'sdtuPostCadenNoTrustOptsF': (
        'SDTUPostCadenNoTrustOpts',
        SD_COMMISSION,
        '',
        'options',
        ('sdtu_postCadenSDcom',),
    ),
    'sdtuPostCadenSDcom': (
        'DialogOptionSelected',
        '$option == sdtu_postCadenSDcom',
        'AdjustRepActivePerson VENGEFUL -1\n$hate++',
        'text',
        ('sdtu_postCaden2',),
    ),
    'sdtuPostCadenInt2sd': (
        'DialogOptionSelected',
        '$option == sdtu_postCadenInt2sd',
        '$option = sdtu_postCadenInt2\nFireBest DialogOptionSelected',
        'text',
        (),
    ),
}
SDTU_ROUTES = {
    'sdtuHyderTalkRound2start': (
        'DialogOptionSelected',
        '$option == sdtu_hyderTalkRound2start',
        'FireAll SDTUHyderTalkRound2Options',
    ),
    'sdtuCadenAgentMacario2': (
        'DialogOptionSelected',
        '$option == sdtu_cadenAgentMacario2',
        'FireAll SDTUCadenDemandOptions',
    ),
    'sdtuNewsEndWhat': (
        'DialogOptionSelected',
        '$option == sdtu_newsEndWhat',
        'FireBest SDTUNewsEndOptions',
    ),
    'sdtuNewsEndOptionsSD': (
        'SDTUNewsEndOptions',
        SD_COMMISSION,
        'Call $global.sdtu_ref playMusicMacario',
    ),
    'sdtuCadenAgentAsks': (
        'DialogOptionSelected',
        '$option == sdtu_cadenAgentAsks',
        '',
    ),
    'sdtuCadenMacFreelancer1': (
        'DialogOptionSelected',
        '$option == sdtu_cadenMacFreelancer1',
        'FireAll SDTUCadenExecReplies',
    ),
    'sdtuPostCadenNoTrust': (
        'DialogOptionSelected',
        '$option == sdtu_postCadenNoTrust',
        'FireAll SDTUPostCadenNoTrustOpts',
    ),
    'sdtuPostCadenInterruption': (
        'DialogOptionSelected',
        '$option == sdtu_postCaden2',
        '$option = sdtu_postCaden2opts 0\nFireBest DialogOptionSelected',
    ),
    'sdtuPostCadenInterruptionOptsA': (
        'DialogOptionSelected',
        '$option == sdtu_postCaden2opts',
        '',
    ),
    'sdtuPostCadenInterruptionOptsB': (
        'DialogOptionSelected',
        f'$option == sdtu_postCaden2opts\n{SD_COMMISSION}',
        '',
    ),
}
DIALOG_ENTRIES = ARROYO_INESIS_ENTRIES | INESIS_ENTRIES | ZGR_ENTRIES | SDTU_ENTRIES

FIELDS: dict[str, tuple[str, ...]] = {
    rid: ('text',) for rid in (*RELATIONSHIP, *SUPPORT, *TURN_IN, SURVEY)
}
FIELDS.update(dict.fromkeys(OPENINGS, ('script', 'options')))
FIELDS.update(
    {rid: tuple(columns.split()) for rid, (_, columns) in FLEET_ENTRIES.items()}
)
DHO_FIELDS = {dho.ALT: ('text',), dho.ALT2: ('text', 'options')}
FIELDS.update(DHO_FIELDS)
FIELDS.update(RETIRE_FIELDS)
FIELDS.update(dict.fromkeys(SDTU_TOOLTIPS, ('script',)))
FIELDS.update(
    {
        rid: tuple(columns.split())
        for rid, (_, _, _, columns, _) in DIALOG_ENTRIES.items()
    }
)
OPTION_LINE = re.compile(r'^((?:[0-9]+:)?[A-Za-z0-9_]+):([^\r\n]+)$', re.M)
DISPLAY_LINE = re.compile(
    r'^[ \t]*(?:SetTooltip [A-Za-z0-9_]+|AddTextSmall)[ \t]+"'
    r'((?:\\.|[^"\\\r\n])+)"(?:[ \t]+\w+)?[ \t]*$',
    re.M,
)
BOOK = 'andradaOfficeBook'
BOOK_CONTROL = '$askedServeAndrada = true 1'


class ExportRejected(ValueError):
    """The selected batch no longer matches the audited RC9-only scope."""


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise ExportRejected(message)


def _check_opening(rid: str, row: dict[str, str]) -> None:
    option = re.escape(OPENINGS[rid])
    _require(
        row['trigger'] == 'AddNewGameChoices'
        and row['conditions'] == '$extendedMode'
        and re.fullmatch(rf'SetTooltip {option} "[^"\r\n]+"', row['script']) is not None
        and re.fullmatch(rf'\d+:{option}:[^:\r\n]+', row['options']) is not None,
        f'{rid}: 新开局选项门槛、ID 或显示脚本不匹配',
    )


def _check_rule(rid: str, row: dict[str, str]) -> None:
    conditions = row['conditions'].splitlines()
    if rid in RELATIONSHIP:
        _require(
            row['trigger'] == 'RelationshipLevelDesc'
            and '$faction.id == diktat_achilles' in conditions,
            f'{rid}: 势力关系显示入口不匹配',
        )
    elif rid in SUPPORT:
        _require(
            row['trigger'] == 'RelLevelMoreDescription'
            and '$global.sdse_achillesWon' in conditions,
            f'{rid}: 支持阿喀琉斯的关系显示入口不匹配',
        )
    elif rid in TURN_IN:
        _require(
            row['trigger'] == TURN_IN[rid]
            and '$faction.id == luddic_path' in conditions,
            f'{rid}: AI 核心交付显示入口不匹配',
        )
    elif rid == SURVEY:
        _require(
            row['trigger'] == 'CheckNoColonization'
            and '$tag:noColonization' in conditions
            and row['script'] == 'RemoveOption surveyPerform',
            f'{rid}: 勘探禁建殖民地提示入口不匹配',
        )
    elif rid in OPENINGS:
        _check_opening(rid, row)


def _display_parts(column: str, value: str) -> list[str]:
    if column == 'text':
        return [value] if value.strip() else []
    if column == 'options':
        return [label for _, label in OPTION_LINE.findall(value)]
    return DISPLAY_LINE.findall(value)


def _display_identity(value: str) -> str:
    return ' '.join(value.strip().strip('"').casefold().split())


def _check_fleet_routes(
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
) -> None:
    for rid, commands in FLEET_DISPATCH.items():
        _require(rid in stock and rid in current, f'{rid}: 舰队支援路由缺失')
        row = stock[rid]
        _require(
            all(command in row['script'].splitlines() for command in commands)
            and all(
                row[c] == current[rid][c] for c in ('trigger', 'conditions', 'script')
            ),
            f'{rid}: 舰队支援派发路由与核对范围不符',
        )
    for rid, (trigger, _) in FLEET_ENTRIES.items():
        row = stock[rid]
        _require(
            row['trigger'] == trigger
            and all(row[c] == current[rid][c] for c in ('script', 'options')),
            f'{rid}: 舰队支援显示入口与核对范围不符',
        )
        if rid in SUPPORT_FLEET_OPTIONS:
            options = OPTION_LINE.findall(row['options'])
            _require(
                len(options) == len(row['options'].splitlines())
                and tuple(opt for opt, _ in options) == SUPPORT_FLEET_OPTIONS[rid],
                f'{rid}: 舰队支援选项 ID 不匹配',
            )
        if rid in SUPPORT_FLEET_TOOLTIPS:
            option = re.escape(SUPPORT_FLEET_TOOLTIPS[rid])
            _require(
                re.fullmatch(
                    rf'SetEnabled {option} false\nSetTooltip {option} "[^"\r\n]+"',
                    row['script'],
                )
                is not None,
                f'{rid}: 仅接受同一选项的禁用与显示提示',
            )


def _check_retirement_routes(
    stock: dict[str, dict[str, str]], current: dict[str, dict[str, str]]
) -> None:
    def check(
        rid: str,
        trigger: str,
        script_pattern: str,
        options: tuple[str, ...] = (),
        conditions: str | None = None,
    ) -> None:
        row = stock[rid]
        labels = OPTION_LINE.findall(row['options'])
        _require(
            row['trigger'] == trigger
            and (conditions is None or row['conditions'] == conditions)
            and all(row[c] == current[rid][c] for c in ('script', 'options'))
            and re.fullmatch(script_pattern, row['script']) is not None
            and len(labels) == len(row['options'].splitlines())
            and tuple(opt for opt, _ in labels) == options,
            f'{rid}: 退役对话显示入口或选项路由不匹配',
        )

    quoted = r'"[^"\r\n]+"'
    check(
        'BeginRetirement',
        'BeginRetirement',
        rf'FireAll MostLuddicEthosRefresh\nSetTooltip retire_gracefully {quoted}\n'
        rf'SetTooltip retire_NO:{quoted}',
        ('retire_gracefully', 'retire_NO'),
        'FireAll BeginRetirementCheck',
    )
    check(
        'BeginRetirementOptional',
        'BeginRetirementOptional',
        r'\$fromHistorian = true\nHideVisual\nFireAll RetireOptions',
        conditions='',
    )
    check(
        'retire_gracefullySel',
        'DialogOptionSelected',
        r'FireAll RetireOptions',
        conditions='$option == retire_gracefully',
    )
    check(
        'retire_NOSel',
        'DialogOptionSelected',
        rf'SetTooltip retire_NOConfirm {quoted}',
        ('retire_NOConfirm', 'retire_gracefully'),
        '$option == retire_NO',
    )
    for suffix, destination in RETIRE_DESTINATIONS.items():
        option = f'retire_opt{destination}'
        check(
            f'retire_option{suffix}',
            'RetireOptions',
            rf'SetTooltip {option} {quoted}',
            (option,),
        )
        check(
            f'Retire{destination}Sel',
            'DialogOptionSelected',
            '',
            () if destination == 'Coatl' else ('retire_gracefullyConfirm',),
            f'$option == {option}',
        )
    for suffix, menu_conditions in (
        ('NoCydonia', '!$fromHistorian\n$player.metCydonia'),
        ('No', '!$fromHistorian\n!$player.metCydonia'),
    ):
        check(
            f'retire_option{suffix}',
            'RetireOptions',
            rf'SetTooltip retire_NO:{quoted}',
            ('retire_NO',),
            menu_conditions,
        )
    check(
        'retire_optionNoHistorian',
        'RetireOptions',
        '',
        ('retire_neverMind',),
        '$fromHistorian',
    )


def _check_sdtu_routes(
    stock: dict[str, dict[str, str]], current: dict[str, dict[str, str]]
) -> None:
    for rows in (stock, current):
        for rid, (trigger, gate, targets) in SDTU_TOOLTIPS.items():
            hint = rows[rid]
            lines = hint['script'].splitlines()
            _require(
                hint['trigger'] == trigger
                and hint['conditions'] == SD_COMMISSION
                and not hint['text']
                and not hint['options']
                and len(lines) == len(targets),
                f'{rid}: SDTU 悬停提示入口不匹配',
            )
            for line, (publisher, option) in zip(lines, targets, strict=True):
                row = rows.get(publisher, {})
                _require(
                    row.get('trigger') == trigger
                    and row.get('conditions') == gate
                    and re.fullmatch(rf'{option}:[^\r\n]+', row.get('options', ''))
                    is not None
                    and re.fullmatch(rf'SetTooltip {option} "[^"\r\n]+"', line)
                    is not None,
                    f'{rid}: SDTU 悬停目标或脚本不匹配',
                )
        for rid, controls in SDTU_ROUTES.items():
            row = rows.get(rid, {})
            _require(
                tuple(row.get(c) for c in ('trigger', 'conditions', 'script'))
                == controls,
                f'{rid}: SDTU 委任分支派发不匹配',
            )
        _require(
            tuple(
                opt
                for opt, _ in OPTION_LINE.findall(
                    rows['sdtuNewsEndOptionsSD']['options']
                )
            )
            == (
                'sdtu_returnNewsEndGlory',
                'sdtu_returnNewsEndLoyal',
                'sdtu_returnNewsEndHull',
            )
            and rows['sdtuNewsEndGlory']['options'] == 'sdtu_returnNewsEnd:Continue',
            'SDTU 结尾选项派发不匹配',
        )
        # The B menu adds one new choice to three RC8 choices. Do not export it whole.
        common = (
            'sdtu_postCadenInt2',
            'sdtu_postCadenIntNotCheap',
            'sdtu_postCadenIntBegPlease',
        )
        for suffix, expected in (
            ('A', common),
            ('B', ('sdtu_postCadenInt2sd', *common)),
        ):
            menu = rows[f'sdtuPostCadenInterruptionOpts{suffix}']['options']
            _require(
                len(menu.splitlines()) == len(expected)
                and tuple(opt for opt, _ in OPTION_LINE.findall(menu)) == expected,
                'SDTU 中断选项派发不匹配',
            )
        _require(
            sum(
                opt == 'sdtu_cadenMacFreelancer1'
                for opt, _ in OPTION_LINE.findall(rows['sdtuCadenAgentAsks']['options'])
            )
            == 1
            and rows['sdtuPostCadenSDcom']['options'] == 'sdtu_postCaden2:Continue'
            and rows.get('sdtuPostCadenInt2', {}).get('conditions')
            == '$option == sdtu_postCadenInt2'
            and rows['sdtuPostCadenInt2'].get('trigger') == 'DialogOptionSelected',
            'SDTU 委任选项入口或后续派发不匹配',
        )


def _check_array_routes(
    stock: dict[str, dict[str, str]], current: dict[str, dict[str, str]]
) -> None:
    # Either the unmodified layer or the entire approved three-script slice is valid.
    try:
        dho.verify_routes(stock, dho.SOURCE)
        script = current.get(dho.SOURCE_ID, {}).get('script')
        dho.verify_routes(
            current, dho.TRANSLATION if script == dho.TRANSLATION else dho.SOURCE
        )
    except ReviewRequired as exc:
        raise ExportRejected(str(exc)) from exc
    for rows in (stock, current):
        publisher = rows.get('gaDHOjustFoundArray4', {})
        _require(
            publisher.get('trigger') == 'DialogOptionSelected'
            and publisher.get('conditions') == '$option == gaDHO_justFoundArray4'
            and re.fullmatch(dho.CHOICE + r':[^\r\n]+', publisher.get('options', ''))
            is not None,
            'gaDHO 坐标选项入口变化',
        )
        for rid, ids in (
            (dho.ALT, ('gaDHO_justFoundArrayEndAbyss', 'gaDHO_justFoundArrayEndElek')),
            (dho.ALT2, ('gaDHO_justFoundArrayEndAbyss',)),
        ):
            options = rows[rid]['options']
            _require(
                len(options.splitlines()) == len(ids)
                and tuple(k for k, _ in OPTION_LINE.findall(options)) == ids
                and options == stock[rid]['options'],
                f'{rid}: gaDHO 坐标选项派发变化',
            )


def _check_dialog_routes(
    stock: dict[str, dict[str, str]], current: dict[str, dict[str, str]]
) -> None:
    _check_array_routes(stock, current)
    _check_sdtu_routes(stock, current)
    for rid, controls in ZGR_ROUTES.items():
        for rows in (stock, current):
            row = rows.get(rid, {})
            _require(
                tuple(row.get(c) for c in ('trigger', 'conditions', 'script'))
                == controls,
                f'{rid}: ZGR 派发路由不匹配',
            )
            if rid == 'ZGRstartPitch8respA':
                _require(
                    re.fullmatch(r'zgr_makePitch9a:[^\r\n]+', row.get('options', ''))
                    is not None,
                    f'{rid}: ZGR 提问选项不匹配',
                )
    offer = stock.get('InesisOfferContact', {})
    _require(
        offer.get('trigger') == 'PopulateOptions'
        and offer.get('conditions')
        == '$id == faro_inesis\n$didFirstSale\n!$offeredContactStatus'
        and offer.get('script')
        == '$option = inesis_offerContactStart 0\nFireBest DialogOptionSelected'
        and offer == current.get('InesisOfferContact'),
        'Inesis 对话：联络人派发路由不匹配',
    )
    for rid, (trigger, cond_line, script_line) in ARROYO_INESIS_DISPATCH.items():
        _require(
            rid in stock and rid in current,
            f'{rid}: Arroyo 询问 Inesis 上游派发缺失',
        )
        row = stock[rid]
        _require(
            row['trigger'] == trigger
            and cond_line.splitlines() == row['conditions'].splitlines()
            and script_line in row['script'].splitlines()
            and all(
                row[c] == current[rid][c] for c in ('trigger', 'conditions', 'script')
            ),
            f'{rid}: Arroyo 询问 Inesis 上游派发路由不匹配',
        )
    for rid, (
        trigger,
        conditions,
        script,
        columns,
        option_ids,
    ) in DIALOG_ENTRIES.items():
        branch = 'Arroyo 询问 Inesis' if rid in ARROYO_INESIS_ENTRIES else 'Inesis 对话'
        if rid in ZGR_ENTRIES:
            branch = 'ZGR 对话'
        elif rid in SDTU_ENTRIES:
            branch = 'SDTU 对话'
        row = stock[rid]
        _require(
            row['trigger'] == trigger
            and row['conditions'] == conditions
            and row['script'] == script
            and all(
                row[c] == current[rid][c]
                for c in ('trigger', 'conditions', 'script', 'text', 'options')
            ),
            f'{rid}: {branch} 显示入口或控制脚本不匹配',
        )
        col_set = set(columns.split())
        _require(
            bool(row['text'].strip()) == ('text' in col_set),
            f'{rid}: {branch} 正文范围不匹配',
        )
        # Some option labels have RC8 sources. Check their IDs without exporting them.
        if option_ids:
            labels = OPTION_LINE.findall(row['options'])
            _require(
                len(labels) == len(row['options'].splitlines())
                and tuple(opt for opt, _ in labels) == option_ids,
                f'{rid}: {branch} 选项路由不匹配',
            )
        else:
            _require(
                not row['options'].strip(),
                f'{rid}: {branch} 存在未纳入的选项',
            )


def _legacy_display(old: dict[str, dict[str, str]]) -> set[str]:
    return {
        _display_identity(part)
        for row in old.values()
        for column in ('text', 'options', 'script')
        for value in _display_parts(column, row[column])
        for part in (value, *value.split('\nOR\n'))
    }


def _check_new_display_source(
    old: dict[str, dict[str, str]], stock: dict[str, dict[str, str]]
) -> None:
    old_display = _legacy_display(old)
    for rid in (
        *FLEET_ENTRIES,
        SURVEY,
        *RETIRE_FIELDS,
        *SDTU_TOOLTIPS,
        *DHO_FIELDS,
        *DIALOG_ENTRIES,
    ):
        for column in FIELDS[rid]:
            value = stock[rid][column]
            parts = _display_parts(column, value)
            if rid == 'InesisTechTurnInResponseDefault':
                alternatives = value.split('\nOR\n')
                _require(
                    len(alternatives) == 7 and all(v.strip() for v in alternatives),
                    f'{rid}: Inesis 对话随机正文分支不匹配',
                )
                parts.extend(alternatives)
            _require(
                bool(parts)
                and all(_display_identity(v) not in old_display for v in parts),
                f'{rid}${column}: 缺少显示原文或存在 RC8 同源文本',
            )


def verify_keys(
    old: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    existing: set[str],
) -> set[str]:
    """Admit only new, reachable display fields still identical to RC9 stock."""
    keys = set()
    for rid, fields in FIELDS.items():
        _require(rid not in old, f'{rid}: RC8 已存在，应按旧译台账处置')
        _require(rid in stock and rid in current, f'{rid}: RC9 规则缺失')
        row = stock[rid]
        _check_rule(rid, row)
        _require(
            all(row[c] == current[rid][c] for c in ('trigger', 'conditions', *fields)),
            f'{rid}: 现行隔离层与 RC9 原版的入口或目标格不同',
        )
        for field in fields:
            key = f'rules.csv#{rid}${field}'
            _require(bool(row[field].strip()), f'{key}: 空显示字段')
            _require(key not in existing, f'{key}: 已在项目词条中')
            keys.add(key)
    _check_fleet_routes(stock, current)
    _check_retirement_routes(stock, current)
    _check_dialog_routes(stock, current)
    _check_new_display_source(old, stock)
    entry = stock.get('surveyAddOptionPerformedAlready', {})
    live_entry = current.get('surveyAddOptionPerformedAlready', {})
    _require(
        entry.get('trigger') == live_entry.get('trigger') == 'PopulateOptions'
        and entry.get('conditions') == live_entry.get('conditions')
        and entry.get('script') == live_entry.get('script')
        and 'FireBest CheckNoColonization' in entry.get('script', '').splitlines(),
        f'{SURVEY}: 已勘探行星菜单未派发禁建提示',
    )
    return keys


BACK_REPLIES = {
    'defaultBackConv': 3,
    'defaultBackConvAristo': 6,
    'defaultBackConvSpacer': 2,
    'defaultBackConvSoldier': 3,
    'defaultBackConvScientist': 3,
    'defaultBackConvBusiness': 4,
    'defaultBackConvOfficial': 3,
    'defaultBackConvVillain': 4,
    'defaultBackConvFaithful': 2,
    'defaultBackConvPather': 2,
    'RayanArroyoDefaultBack': 5,
}
BACK_NOD = '$HeOrShe nods.'
BACK_MIXED = {
    'defaultBackConv': 1,
    'defaultBackConvSoldier': 2,
    'defaultBackConvOfficial': 1,
}


def verify_back_replies(
    old: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    existing: set[str],
) -> set[str]:
    """Admit whole reply cells, never partial translations of random alternatives."""
    option = '$option == defaultBackConv'
    for table in (stock, current):
        routes = {
            rid
            for rid, row in table.items()
            if row['trigger'] == 'DialogOptionSelected'
            and option in row['conditions'].splitlines()
        }
        _require(routes == BACK_REPLIES.keys(), '返回对话的应答分支集合变化')
        hub = table.get('InesisZGRhubBack', {})
        _require(
            hub.get('trigger') == 'InesisZGRhubOpts'
            and hub.get('options') == 'defaultBackConv:"Maybe later."',
            '返回对话的 Inesis 选项入口变化',
        )
    legacy = _legacy_display(old)
    _require(
        old.get('PLArmadaThisIsPiracy2a', {}).get('text') == BACK_NOD,
        '返回对话点头旧句来源变化',
    )
    keys = set()
    for rid, count in BACK_REPLIES.items():
        key = f'rules.csv#{rid}$text'
        _require(rid not in old and key not in existing, f'{key}: 已有旧键或项目词条')
        expected = option
        if rid == 'RayanArroyoDefaultBack':
            expected = ARROYO_INESIS_DISPATCH[rid][1]
        elif rid != 'defaultBackConv':
            expected += '\n$voice == ' + rid.removeprefix('defaultBackConv').lower()
        row = stock[rid]
        _require(
            row['conditions'] == expected
            and row['script'] == 'FireAll PopulateOptions'
            and not row['options']
            and all(
                row[k] == current[rid][k]
                for k in ('conditions', 'script', 'text', 'options')
            ),
            f'{rid}: 应答条件、派发或正文变化',
        )
        parts = row['text'].split('\nOR\n')
        _require(
            len(parts) == count
            and all(t.strip() for t in parts)
            and len(set(parts)) == count
            and _display_identity(row['text']) not in legacy,
            f'{rid}: 随机应答分段或整格旧译冲突',
        )
        matched = {i: t for i, t in enumerate(parts) if _display_identity(t) in legacy}
        allowed = {BACK_MIXED[rid]: BACK_NOD} if rid in BACK_MIXED else {}
        _require(matched == allowed, f'{rid}: 随机应答与旧句重合范围变化')
        keys.add(key)
    return keys


def verify_array_followup(
    old: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    existing: set[str],
) -> set[str]:
    """Verify the rejected-offer body and one mixed options cell, never its Continue."""
    target = followup.CONTINUE_TARGET_ID
    keys = {f'rules.csv#{target}$text', f'rules.csv#{dho.ALT}$options'}
    _require(
        target not in old and dho.ALT not in old and not keys & existing,
        '拒邀后阵列调查词条已存在',
    )
    spec = next(s for s in followup.SPECS if s.target_rule_id == target)
    for rows, choice in ((stock, spec.source), (current, spec.translation)):
        for rid in (target, spec.source_rule_id, 'gaDHOjustFoundArray3e2', dho.ALT):
            _require(
                followup.WITNESS_CONTROLS[rid].items() <= rows.get(rid, {}).items(),
                f'{rid}: 拒邀后调查派发或选项变化',
            )
        publisher = rows.get('gaDHOjustFoundArray2', {})
        _require(
            publisher.get('trigger') == 'DialogOptionSelected'
            and publisher.get('conditions') == '$option == gaDHO_justFoundArray2'
            and re.fullmatch(
                r'gaDHO_justFoundArray3:[^\r\n]+', publisher.get('options', '')
            )
            is not None
            and rows[target]['options']
            == rows[spec.source_rule_id]['options']
            == choice,
            '阵列调查入口或继续选项变化',
        )
    body = stock[target]['text']
    legacy = _legacy_display(old)
    # The first label is unchanged; the other now says “again” rather than “first”.
    shared, revised = stock[dho.ALT]['options'].splitlines()
    _require(
        body == current[target]['text']
        and 'and rejected his offer.' in body
        and _display_identity(body) not in legacy
        and shared in old.get(dho.SOURCE_ID, {}).get('options', '').splitlines()
        and _display_identity(revised.partition(':')[2]) not in legacy,
        '拒邀后阵列调查正文或混合选项与旧文关系不符',
    )
    return keys


def verify_book_scripts(
    old: dict[str, dict[str, str]],
    localized: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    previous: list[dict[str, object]],
) -> set[str]:
    """The original Book script was a control-only entry, not an old translation."""
    target = book.TARGET_RULE_ID
    control_key = f'rules.csv#{BOOK}$script'
    new_key = f'rules.csv#{target}$script'
    matches = [row for row in previous if row['key'] == control_key]
    _require(
        len(matches) == 1
        and matches[0].get('stage') == 5
        and matches[0].get('original') == matches[0].get('translation') == BOOK_CONTROL
        and not any(row['key'] == new_key for row in previous),
        '赠书旧控制词条缺失、重复、已有译文或新增小字键已存在',
    )
    for rows in (old, localized):
        row = rows.get(BOOK, {})
        _require(
            target not in rows
            and row.get('script') == BOOK_CONTROL
            and all(
                row.get(k) == book.WITNESS_CONTROLS[BOOK][k]
                for k in ('trigger', 'conditions')
            ),
            'RC8 赠书入口或纯控制脚本变化',
        )
    for rows, label in ((stock, 'Continue'), (current, '继续')):
        publisher = rows.get('andradaOfficeServe2', {})
        _require(
            publisher.get('trigger') == 'DialogOptionSelected'
            and publisher.get('conditions')
            == '$option == andradaOffice_serve2\n!$player.gotAndradaBook'
            and publisher.get('options') == f'andradaOffice_book:{label}',
            '赠书入口选项派发变化',
        )
        for rid in (BOOK, book.SOURCE_RULE_ID, target):
            _require(
                book.WITNESS_CONTROLS[rid].items() <= rows.get(rid, {}).items(),
                f'{rid}: 赠书选项、提示或控制命令变化',
            )
    legacy = _legacy_display(old)
    for rid, count in ((BOOK, 2), (target, 1)):
        parts = _display_parts('script', stock[rid]['script'])
        _require(
            len(parts) == count
            and all(_display_identity(v) not in legacy for v in parts),
            f'{rid}: 提示缺失或存在 RC8 同源文本',
        )
    return {control_key, new_key}


def verify_reynard_revisions(
    old: dict[str, dict[str, str]],
    localized: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    previous: list[dict[str, object]],
) -> set[str]:
    """Admit only the six held display cells of this specific RC9 split."""
    try:
        reynard.verify_legacy_sources(old, localized, stock)
    except ReviewRequired as exc:
        raise ExportRejected(str(exc)) from exc
    for rid, expected in reynard.WITNESS_CONTROLS.items():
        _require(
            expected.items() <= current.get(rid, {}).items(),
            f'{rid}: 拒绝入盟派发或待译格变化',
        )
    _require(reynard.OLD_DEV_RULE not in current, 'RC9 不应存在已撤下的旧 DEV 分支')
    for rows in (stock, current):
        _require(
            rows['plReynardHannanJoinLeague'].get('options', '').partition(':')[0]
            == 'rh_joinLeague',
            'Hannan 入盟选项入口变化',
        )
    # Two RC9 keys still use old IDs. Check their full RC8 history before
    # admitting the revised originals, never the former translations.
    first = reynard.OLD_NO_RULE
    keys = {f'rules.csv#{first}${field}' for field in ('text', 'options')}
    for choice in reynard.approvals():
        rid = choice.rule_id
        _require(
            current[rid].get('options') == choice.translation,
            f'{rid}: 需先核实退出选项已迁位',
        )
        keys.update(f'rules.csv#{rid}${field}' for field in ('text', 'script'))
    prior = [row for row in previous if row['key'] in keys]
    _require(
        len(prior) == 2
        and {row['key'] for row in prior}
        == {f'rules.csv#{first}$text', reynard.OLD_NO_OPT_KEY_STR},
        'Hannan 改源旧键缺失、重复或拆分目标已在项目中',
    )
    for row in prior:
        field = str(row['key']).rsplit('$', 1)[1]
        _require(
            row.get('original') == old[first][field] != stock[first][field]
            and row.get('translation') == localized[first][field],
            f'{first}${field}: 旧项目原文或译文漂移',
        )
    return keys


COMMISSION_ROUTES = {
    'CMSNTextSuitedPart1': (
        'cmsn_meetsCriteria',
        '$option == cmsn_askCommission\nCommission playerMeetsCriteria',
        'FireBest CMSNTextSuitedPart1',
        ('0:cmsn_continueMeetsReq',),
        '新增 $hisOrHer 动作描写，交战对象、辞职与责任条款均有改写；原文含重复 be。',
    ),
    'CMSNTextSuitedPart2': (
        'cmsn_meetsCriteria2',
        '$option == cmsn_continueMeetsReq',
        'Commission printInfo\nFireBest CMSNTextSuitedPart2',
        ('0:cmsn_accept', '1:cmsn_cancel'),
        '签约方式改为触碰通知，另增提示音及安全隐患描写。',
    ),
    'CMSNTextWelcomePart1': (
        'cmsn_accept',
        '$option == cmsn_accept',
        'FireBest CMSNTextWelcomePart1\nCommission accept\n'
        'FireBest CMSNTextWelcomePart2\nFireAll PopulateOptions',
        (),
        '欢迎辞改为合同服务，留意 TriLink 邀请的语气。',
    ),
}
COMMISSION_BODIES = {
    'CMSNTextSuitedPart1': '"Hmm, yes," $hisOrHer eyes flick rapidly, accessing '
    'cybernetic implants. "Your resume is impressive. Our '
    'human capital department has been watching you for some '
    'time now."\n'
    '\n'
    '"Now understand that signing this commission contract '
    'with the Tri-Tachyon Corporation (and associated '
    'subsidiary incorporations) is a serious commitment. You '
    'will undertake that risk involved in fighting '
    'Company-designated belligerents be they pirates, '
    'anti-market terrorists, or polity-level entities which '
    'engage in illegitimate search and seizure of Company '
    'property."\n'
    '\n'
    '"You will, of course, be able to resign your commission '
    'at any time without immediate financial penalty; '
    'generous terms indeed in my opinion. Were you to do so, '
    "that would mean you would be... how to put it, 'thrown "
    "to the sharks'? Competition in the Company is fierce, "
    'my friend, and if you withdraw from its legal '
    'protection, only you will be be responsible for what '
    'happens."',
    'CMSNTextSuitedPart2': '"So, still want to sign? A touch on the notification '
    'that has just appeared on your TriPad would be '
    'sufficient."\n'
    '\n'
    'With a friendly ping, the notification appears. The '
    'security implications of this are mildly worrying.',
    'CMSNTextWelcomePart1': '"Excellent! Let me be the first to welcome you into '
    'contractual service to the Company."\n'
    '\n'
    '"And, ah, would you mind if I added you on TriLink? '
    'I\'m always looking to network with rising stars..."',
}


def verify_commission_revisions(
    old: dict[str, dict[str, str]],
    localized: dict[str, dict[str, str]],
    stock: dict[str, dict[str, str]],
    current: dict[str, dict[str, str]],
    previous: list[dict[str, object]],
    receipts: set[str],
) -> dict[str, str]:
    """Allow exactly the three rewritten Tri-Tachyon commission speeches."""
    notes = {}
    for trigger, (
        caller,
        condition,
        script,
        options,
        note,
    ) in COMMISSION_ROUTES.items():
        rid = f'{trigger}_tritachyon'
        key = f'rules.csv#{rid}$text'
        body = COMMISSION_BODIES[trigger]
        prior = [entry for entry in previous if entry['key'] == key]
        _require(
            len(prior) == 1
            and prior[0].get('stage') == 1
            and bool(prior[0].get('original'))
            and prior[0].get('original') == old.get(rid, {}).get('text') != body
            and bool(prior[0].get('translation'))
            and prior[0]['translation'] == localized.get(rid, {}).get('text')
            and not any(entry.get('original') == body for entry in previous)
            and not any(row.get('text') == body for row in old.values())
            and key not in receipts,
            f'{rid}: 委任旧译来源变化、发现同源或已有回执',
        )
        for table in (stock, current):
            entry = table.get(caller, {})
            _require(
                entry.get('trigger') == 'DialogOptionSelected'
                and entry.get('conditions') == condition
                and entry.get('script') == script
                and tuple(
                    line.rpartition(':')[0]
                    for line in entry.get('options', '').splitlines()
                )
                == options,
                f'{caller}: 委任入口变化',
            )
            bucket = [
                (name, row.get('conditions'))
                for name, row in table.items()
                if row.get('trigger') == trigger
            ]
            expected = [(f'{trigger}_default', '')] + [
                (
                    f'{trigger}_{suffix}',
                    '$faction.id == '
                    + ('luddic_church' if suffix == 'luddic' else suffix),
                )
                for suffix in (
                    'luddic',
                    'hegemony',
                    'tritachyon',
                    'persean',
                    'sindrian_diktat',
                )
            ]
            _require(bucket == expected, f'{trigger}: 委任派发顺序或条件变化')
            row = table[rid]
            _require(
                row.get('text') == body
                and row.get('script') == row.get('options') == '',
                f'{rid}: 委任正文或控制变化',
            )
        notes[key] = note
    return notes


def export(stock: Path, layer: Path, output: Path) -> tuple[Path, int]:
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    output = output.resolve()
    _require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '输出必须指向 TEMP 下尚不存在的目录',
    )
    old = rule_rows(read_rules_file(REPO / 'original' / RULES))
    current = rule_rows(read_rules_file(layer / 'overlay' / RULES))
    stock_rows = rule_rows(read_rules_file(stock))
    _require(len(stock_rows) == len(current) == 10627, 'RC9 规则总数不匹配')
    previous = REPO / 'para_tranz/output' / Path(RULES).with_suffix('.json')
    prior = json.loads(previous.read_text(encoding='utf-8'))
    existing = {row['key'] for row in prior}
    keys = verify_keys(old, stock_rows, current, existing)
    back_keys = verify_back_replies(old, stock_rows, current, existing)
    keys.update(back_keys)
    localized = rule_rows(read_rules_file(REPO / 'localization' / RULES))
    book_keys = verify_book_scripts(old, localized, stock_rows, current, prior)
    keys.update(book_keys)
    keys.update(verify_array_followup(old, stock_rows, current, existing))
    keys.update(verify_reynard_revisions(old, localized, stock_rows, current, prior))
    from para_tranz.temporary_scripts.rc9_elek_comms.guards import (
        verify_elek_comms_new_terms,
    )

    receipts = json.loads((layer / 'verified-mapped.json').read_text(encoding='utf-8'))
    try:
        elek = verify_elek_comms_new_terms(
            old,
            localized,
            stock_rows,
            current,
            prior,
            connection_translated=[
                'csv',
                RULES,
                'rules.csv#convDefault$script',
                'verified_write',
            ]
            in receipts,
        )
    except ReviewRequired as exc:
        raise ExportRejected(str(exc)) from exc
    _require(not keys.intersection(elek), 'Elek 新词条重复')
    keys.update(elek)

    commission = verify_commission_revisions(
        old,
        localized,
        stock_rows,
        current,
        prior,
        {
            key
            for loader_name, path, key, _ in receipts
            if loader_name == 'csv' and path == RULES
        },
    )
    keys.update(commission)
    selected_ids = {key.split('#', 1)[1].split('$', 1)[0] for key in keys}
    loader = CsvFile(
        Path(RULES),
        'id',
        {'text', 'script', 'options'},
        original_path=stock.resolve(strict=True),
        translation_path=output / 'no-translation.csv',
    )
    loader.original_id_data = {
        key: row
        for key, row in loader.original_id_data.items()
        if key[0] in selected_ids
    }
    entries: list[String] = [
        entry for entry in loader.get_strings() if entry.key in keys
    ]
    _require(
        len(entries) == len(keys) and {entry.key for entry in entries} == keys,
        '项目导出器生成的键集与核对范围不符',
    )
    for entry in entries:
        _require(
            bool(entry.original) and not entry.translation and entry.stage == 0,
            f'{entry.key}: 只接受有原文的未译词条',
        )
        if entry.key in commission:
            rid = entry.key.split('#', 1)[1].split('$', 1)[0]
            _require(
                entry.original == stock_rows[rid]['text'],
                f'{rid}: 委任改源正文导出漂移',
            )
            entry.context += (
                '\n三一速子委任，RC9 改源，整格复核。' + commission[entry.key]
            )
        if entry.key in back_keys:
            rid = entry.key.split('#', 1)[1].split('$', 1)[0]
            _require(
                entry.original == stock_rows[rid]['text'], f'{rid}: 随机应答原文变化'
            )
            entry.context += (
                f'\n返回对话，保留 {BACK_REPLIES[rid]} 个随机分支及独立 OR 行。'
            )
            if rid in BACK_MIXED:
                entry.context += (
                    f'第 {BACK_MIXED[rid] + 1} 段同 '
                    'PLArmadaThisIsPiracy2a 正文，整格复核。'
                )
        if entry.key in book_keys:
            rid = entry.key.split('#', 1)[1].split('$', 1)[0]
            _require(
                entry.original.replace('^n', '\\n') == stock_rows[rid]['script'],
                f'{rid}: 赠书脚本导出后无法还原原文',
            )
        entry.context, substitutions = re.subn(
            r'^版本：\S+', '版本：0.98.5a-RC9', entry.context, count=1
        )
        _require(substitutions == 1, f'{entry.key}: 导出版本上下文缺失')
    output.mkdir(parents=True, exist_ok=False)
    draft = output / Path(RULES).with_suffix('.json')
    loader.write_json_strings(draft, entries)
    _require(
        loader.read_json_strings(draft) == sorted(entries, key=lambda e: e.key),
        '词条导出回读不一致',
    )
    return draft, len(entries)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock', type=Path, required=True, help='RC9 原版 rules.csv')
    parser.add_argument(
        '--layer', type=Path, required=True, help='已核验的 RC9 DATA 层'
    )
    parser.add_argument('--output', type=Path, required=True, help='新的 TEMP 目录')
    args = parser.parse_args()
    draft, count = export(args.stock, args.layer, args.output)
    print(f'已导出 {count} 条 RC9 新增待译词条：{draft}')


if __name__ == '__main__':
    main()
