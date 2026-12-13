"""Join the RC8 mapped-data inventory to RC9 shadow-write receipts by old key."""

import argparse
import csv
import io
import json
import re
import zipfile
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import gettempdir

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import (
    ALIASES,
    read_base,
    read_followup,
    require,
)
from para_tranz.temporary_scripts.rc9_description_extensions import (
    guards as description_extensions,
)
from para_tranz.temporary_scripts.rc9_imoinu_extensions import (
    guards as imoinu_extensions,
)
from para_tranz.temporary_scripts.rc9_rank_variant_extensions import (
    guards as rank_extensions,
)
from para_tranz.temporary_scripts.rule_arroyo_zgr_options_rc9 import (
    OLD as ARROYO_ZGR_OPTIONS_SOURCE,
)
from para_tranz.temporary_scripts.rule_arroyo_zgr_options_rc9 import (
    TARGETS as ARROYO_ZGR_OPTIONS_TARGETS,
)
from para_tranz.temporary_scripts.rule_body_arroyo_zgr_rc9 import (
    RELOCATED as ARROYO_ZGR_BODIES,
)
from para_tranz.temporary_scripts.rule_body_kanta_audience_rc9 import (
    RELOCATED as KANTA_BODIES,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_kantas_den_dev_rc9 import (
    MOVED as KANTA_DEV_DISPLAY,
)
from para_tranz.temporary_scripts.rule_options_cavin_jangala import (
    CAVIN_FIRST,
    OLD_CAVIN,
)
from para_tranz.temporary_scripts.rule_options_changed_source import MOVED
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.temporary_scripts.rule_options_pitch_gargoyle import (
    MOVED as PITCH_MOVED,
)
from para_tranz.temporary_scripts.rule_options_relocated_rc9 import (
    ALIAS_CURRENT,
    ALIAS_OLD,
)
from para_tranz.temporary_scripts.rule_options_relocated_rc9 import (
    MOVED as RELOCATED_OPTIONS,
)
from para_tranz.temporary_scripts.rule_options_relocated_rc9 import (
    NOT_LOADED as UNLOADED_RULES,
)
from para_tranz.temporary_scripts.rule_rao_dolos_rc9 import (
    MOVED as RAO_DOLOS_OPTIONS,
)
from para_tranz.temporary_scripts.rule_sdtu_umbra_rc9 import (
    ALIASES as SDTU_ALIASES,
)
from para_tranz.temporary_scripts.rule_sdtu_umbra_rc9 import (
    PRIMARY as SDTU_PRIMARY,
)
from para_tranz.temporary_scripts.rule_sdtu_umbra_rc9 import (
    TARGETS as SDTU_TARGETS,
)
from para_tranz.temporary_scripts.rule_yaribay_options_rc9 import (
    MOVED as YARIBAY_OPTIONS,
)

Key = tuple[str, str, str]  # loader, relative path, key
RULE_FIELDS = frozenset({'options', 'script', 'text'})
STONEWALL_OLD_PUBLISHER = 'GAFCSiyavongStonewallGreetOption2'
STONEWALL_OLD_BUCKET = 'GAFCSiyavongStonewallGreetOptions'
STONEWALL_STUB = 'GAFCsiyStonewallGreetOption2'
STONEWALL_LATER_EXIT = 'GAFCSiyavongStonewallOption6'
OFFICER_RETIRED_PUBLISHERS = ('ome_cantHire', 'ome_wontHireMerc')
OFFICER_LEGACY_DENY_TEXTS = (
    "I can't hire on any more officers at the moment.",
    '目前我无法雇用更多的军官了。',
)
OFFICER_ACTIVE_HIRE_BUCKET = (
    'ome_askSkills',
    'ome_askHire',
    'ome_askHireMerc',
    'ome_cantHireAdmin',
    'ome_wontHire',
)
STANDFAST_RETIRED_RULES = (
    'standfastResponseOfferArms',
    'standfastOfferingOptionCheck',
    'standfastOfferingAlreadyMade',
    'standfastOfferingEnough',
    'standfastGiveOffering',
    'standfastCancelOffering',
)
STANDFAST_RETIRED_SIGNATURES = (
    'standfastMakeOffering',
    'StandfastOfferingOptionCheck',
    'standfastGiveOffering',
    'standfastCancelOffering',
    'assistVolturnInsurgents',
)
STANDFAST_RETIRED_FIELDS = (
    ('standfastResponseOfferArms', 'script'),
    ('standfastResponseOfferArms', 'options'),
    ('standfastOfferingOptionCheck', 'script'),
    ('standfastOfferingAlreadyMade', 'text'),
    ('standfastOfferingEnough', 'script'),
    ('standfastOfferingEnough', 'text'),
    ('standfastOfferingEnough', 'options'),
    ('standfastGiveOffering', 'script'),
)
STANDFAST_VSDC_RULES = (
    'DEVstandfastVSDCoffersReset',
    'DEVstandfastVSDCoffersReset2',
    'DEVstandfastVSDCoffers',
    'DEVstandfastVSDCCoffers2',
    'standfastOfferSupport',
    'standfastShrineLeave',
    'standfastShrineLeave2',
    'standfastOfferDoneCheck',
    'standfastOfferRecentCheck',
    'standfastOfferRecentCheckDuring',
    'standfastOfferCheckSDcom',
    'standfastVSDCofferTooSoonA',
    'standfastVSDCofferTooSoonB',
    'standfastVSDCofferHelpFirst',
    'standfastVSDCofferHelpFirstShrine',
    'standfastVSDCofferHelp',
    'standfastVSDCacknowledgeWeapons',
    'standfastVSDCacknowledgeCredits',
    'standfastVSDCacknowledgeSupplies',
    'standfastVSDCackSuppliesDuring',
    'standfastVSDCofferWeapons',
    'standfastVSDCofferFuel',
    'standfastVSDCofferSupplies',
    'standfastVSDCofferWeaponsDone',
    'standfastVSDCofferCreditsDone',
    'standfastVSDCofferSuppliesDone',
    'standfastVSDCofferBack',
    'standfastVSDCofferWeaponsCheck',
    'standfastVSDCofferCreditsCheck',
    'standfastVSDCofferSuppliesCheck',
    'VSDCduringStandoffUnrest',
    'standfastVSDCofferHelpCredits',
    'standfastVSDCofferHelpCredits2',
    'standfastVSDCofferHelpCredits2b',
    'standfastVSDCOfferHelpSupplies',
    'standfastVSDCOfferHelpSupplies2',
    'standfastVSDCOfferHelpSupplies2b',
    'standfastVSDCOfferHelpWeapons',
    'standfastVSDCOfferHelpWeapons2',
    'standfastVSDCOfferHelpWeapons2b',
    'standfastVSDCOfferDoneA',
    'standfastVSDCOfferDoneB',
    'standfastVSDCOfferDoneDuring',
    'standfastVSDCOfferDone2',
    'standfastVSDCOfferDone2during',
)
STANDFAST_RELOCATED = {
    'greetingStandfastDiktat': 'greetingStandfastSDcom',
}
VOLTURN_SHRINE_STOCK_OPTION = (
    '21:lpp_volturnVisitStart:Take a shuttle to visit the Luddic shrine'
)
VOLTURN_SHRINE_ZH_OPTION = '21:lpp_volturnVisitStart:乘坐穿梭机前去拜访卢德圣地'
VOLTURN_SHRINE_POST_LPP_RULE = 'lppVolturnShrineOptionPostLPP'
VOLTURN_SHRINE_CONTROLS = {
    'lppVolturnShrineOption': {
        'id': 'lppVolturnShrineOption',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$market.id == volturn\n'
            '$market.tag:luddic_shrine\n'
            '$menuState == main\n'
            '$global.lpp_inProgress\n'
            '!$justVisitedShrine'
        ),
        'script': '',
        'text': '',
        'notes': '# first visit',
    },
    'lppVolturnShrineOptionAgain': {
        'id': 'lppVolturnShrineOptionAgain',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$market.id == volturn\n'
            '$market.tag:luddic_shrine\n'
            '$menuState == main\n'
            '$global.lpp_missionCompleted\n'
            '!$justVisitedShrine'
        ),
        'script': '',
        'text': '',
        'notes': '# visit again',
    },
}


def rule_key(rule: str, field: str) -> Key:
    return 'csv', RULES, f'rules.csv#{rule}${field}'


RELOCATED = {
    rule_key('gaDHOvisitElekIntroz', 'options'): (
        rule_key('gaDHOvisitElekIntroArrayFirst', 'options'),
    ),
    rule_key('kdKantaFirstIntroRouteToGAATG', 'options'): (
        rule_key('kdKantaAudienceInGAATG', 'options'),
    ),
    rule_key('kpAudience1Bluffs', 'options'): (
        rule_key('kdKantaAudience1Bluffs', 'options'),
    ),
    rule_key('ImoinuUmbraGreeting2', 'text'): (
        rule_key('ImoinuGreetDefaultAgain', 'text'),
    ),
    rule_key('ImoinuUmbraGreetingSupplied2', 'text'): (
        rule_key('ImoinuGreetDefaultAgainNice', 'text'),
    ),
    rule_key(ARROYO_ZGR_OPTIONS_SOURCE, 'options'): tuple(
        rule_key(r, 'options') for r in ARROYO_ZGR_OPTIONS_TARGETS
    ),
    **{
        rule_key(SDTU_PRIMARY, field): tuple(rule_key(*site) for site in targets)
        for field, targets in SDTU_TARGETS.items()
    },
    **{
        rule_key(old, 'options'): (rule_key(new, 'options'),)
        for old, new in RAO_DOLOS_OPTIONS.items()
    },
    **{rule_key(*old): (rule_key(*new),) for old, new in KANTA_DEV_DISPLAY.items()},
    **{
        rule_key(old, 'options'): (rule_key(new, 'options'),)
        for old, new in YARIBAY_OPTIONS.items()
    },
    **{
        rule_key(old, 'options'): (rule_key(new, 'options'),)
        for old, (new, _, _) in MOVED.items()
    },
    # RC9 splits first identification from a separate line for the known agent.
    rule_key(OLD_CAVIN, 'options'): (rule_key(CAVIN_FIRST, 'options'),),
    **{
        rule_key(old, 'options'): tuple(rule_key(new, 'options') for new in targets)
        for old, targets in PITCH_MOVED.items()
    },
    **{
        rule_key(old, 'options'): (rule_key(new, 'options'),)
        for old, new in RELOCATED_OPTIONS.items()
    },
    **{
        rule_key(old, 'text'): (rule_key(new, 'text'),)
        for old, (new, _) in KANTA_BODIES.items()
    },
    **{
        rule_key(old, 'text'): tuple(rule_key(new, 'text') for new in targets)
        for old, targets in ARROYO_ZGR_BODIES.items()
    },
    **{
        rule_key(old, field): (rule_key(new, field),)
        for old, new in STANDFAST_RELOCATED.items()
        for field in ('text', 'options')
    },
    rule_key('plReynardHannanJoinSelNo', 'options'): (
        rule_key('plReynardHannanJoinSelNoMore', 'options'),
    ),
    rule_key('plReynardHannanJoinSelNoDev', 'options'): (
        rule_key('plReynardHannanJoinSelNoMoreDEV', 'options'),
    ),
}

EXTENDED: dict[Key, tuple[Key, ...]] = {
    **imoinu_extensions.EXTENDED,
    **description_extensions.DESCRIPTION_EXTENDED,
    **rank_extensions.EXTENDED,
    rule_key('gaDHO_mk1explore8interruptC', 'text'): (
        rule_key('gaDHO_mk1explore8interruptD', 'text'),
    ),
    rule_key('gaDHO_mk1explore8interruptC', 'options'): (
        rule_key('gaDHO_mk1explore8interruptD', 'options'),
    ),
    rule_key('gaDHOjustFoundArray5', 'script'): (
        rule_key('gaDHOjustFoundArray5alt', 'script'),
        rule_key('gaDHOjustFoundArray5alt2', 'script'),
    ),
    rule_key('ZGRtechPlayerHasOption', 'options'): (
        rule_key('InesisZGRhubTurnIn', 'options'),
    ),
    rule_key('andradaOfficeBook1', 'text'): (rule_key('andradaOfficeBook1sd', 'text'),),
    rule_key('gaDHOjustFoundArrayStart', 'script'): (
        rule_key('gaDHOjustFoundArrayStartDeniedE', 'script'),
    ),
    rule_key('gaDHOjustFoundArrayStart', 'options'): (
        rule_key('gaDHOjustFoundArrayStartDeniedE', 'options'),
    ),
    rule_key('gaDHOjustFoundArray3e1', 'options'): (
        rule_key('gaDHOjustFoundArray3alt1', 'options'),
    ),
    rule_key('gaDHOjustFoundArrayEndElek', 'text'): (
        rule_key('gaDHOjustFoundArrayEndElekB', 'text'),
    ),
    rule_key('gaDHOjustFoundArrayEndElek', 'options'): (
        rule_key('gaDHOjustFoundArrayEndElekB', 'options'),
    ),
}


@dataclass(frozen=True)
class Closure:
    status: str
    expected_inventory_status: str
    # Only a coalesced alias reuses another old entry's verified receipt.
    alias: Key | None = None


@dataclass(frozen=True)
class Resolution:
    status: str
    target: Key | None = None
    additional_targets: tuple[Key, ...] = ()


CADEN_WEAK_RULES = (
    'defaultCadenGreetPreSDTUWeakPlayer',
    'defaultCadenGreetPostSDTUWeakPlayer',
)
CADEN_RETIRED_OPTIONS = (
    'defaultCadenGreetingPreSDTU',
    'defaultCadenGreetPostSDTUcommission',
)
LIAR_POINT_IDS = ('sdPunExCommsSDcomLiarPoint', 'sdPunExCommsSDcomLiarPointB')
LIAR_POINT_TRIGGER = 'SDpunExCommsSDcomLiarPoint'
LIAR_POINT_CALLER = 'sdPunExCommsSDcomSubmitLie'

COMMENT_ONLY_UNLOADED_OPTIONS: dict[str, str] = {
    'gaIntro2returnSeb7': '# > "Want me to kill him for you?"',
    'sdtuCadenAgentMacarioLieB': (
        '#sdtu_cadenAgentMacarioSecondLie:"But... Macario said only his '
        'authority was second to the Supreme Executor..." (lie)\n'
        '#sdtu_cadenTooFar:"Treason it is, I guess. Death to Andrada! '
        'Death to all oppressors!"'
    ),
    'kpZigguratSel': '#kpLeaveProt:Continue',
}
# Only the translated lines are retired. The first two scripts still run commands.
COMMENTED_SCRIPT_TRANSLATIONS = {
    'gaATGreturnLokeZalShows2': (
        'Call $global.gaATG_ref zalCommHack\n'
        '#AddText "COMM FEED 0 INTERRUPTED" $faction.baseColor\n'
        '#AddText "COMM FEED 1 INTERRUPTED" $faction.baseColor',
        'Call $global.gaATG_ref zalCommHack\n'
        '#AddText "通讯反馈 0 已中断" $faction.baseColor\n'
        '#AddText "通讯反馈 1 已中断" $faction.baseColor',
    ),
    'gaATGkillLokeKantaCheck': (
        'KantaCMD loseProtection\n#AddTextSmall "Kanta\'s Protection lost" bad',
        'KantaCMD loseProtection\n#AddTextSmall "失去了 Kanta 的保护" bad',
    ),
    'contactOpenMHOptionText': (
        '#SetOptionText mh_open "Inquire about available jobs"',
        '#SetOptionText mh_open "询问可提供的任务"',
    ),
    'lptPostAccept': (
        '#AddTextSmall "Luddic pilgrims boarded $shipOrFleet" highlight',
        '#AddTextSmall "卢德朝圣者们登上了你的$shipOrFleet" highlight',
    ),
}
YARIBAY_FOLLOWUP_RETIRED_RULE = 'YaribayFollowupNotDone'
YARIBAY_FOLLOWUP_SUCCESSOR_RULE = 'HorusPostGAATGnoDealNag'
YARIBAY_FOLLOWUP_NAG_CONTROLS: dict[str, str] = {
    'id': YARIBAY_FOLLOWUP_SUCCESSOR_RULE,
    'trigger': 'PopulateOptions',
    'conditions': (
        '$id == horus_yaribay score:1000\n'
        '$global.gaATG_returnWithDeal score:1000\n'
        '$player.metDaud\n'
        '!$global.askoniaStandoff\n'
        '!$buggedAboutNoDeal'
    ),
    'script': '$buggedAboutNoDeal = true 3',
    'notes': '',
}
YARIBAY_FOLLOWUP_SHARED_EXITS: dict[str, dict[str, str]] = {
    'convOptionLeave': {
        'id': 'convOptionLeave',
        'trigger': 'PopulateOptions',
        'conditions': '$isPerson\n!$cutCommLinkPolite',
        'script': 'SetShortcut cutCommLink "ESCAPE"',
        'text': '',
        'stock_options': '100:cutCommLink:Cut the comm link',
        'overlay_options': '100:cutCommLink:切断通讯链接',
        'notes': '',
    },
    'convOptionLeavePolite': {
        'id': 'convOptionLeavePolite',
        'trigger': 'PopulateOptions',
        'conditions': '$isPerson\n$cutCommLinkPolite',
        'script': 'SetShortcut cutCommLinkPolit "ESCAPE"',
        'text': '',
        'stock_options': '100:cutCommLinkPolite:Cut the comm link',
        'overlay_options': '100:cutCommLinkPolite:切断通讯链接',
        'notes': '',
    },
}


def known_closures() -> dict[Key, Closure]:
    entries = read_followup()

    def key(number: int) -> Key:
        entry = entries[number]
        return entry.kind, entry.path, entry.key

    closures = {key(n): Closure('not_loaded', 'missing_key') for n in (50, 51)}
    [parameter] = [n for n, entry in entries.items() if entry.status == '保留原版参数']
    closures[key(parameter)] = Closure('retain_rc9', 'changed_source')
    for n, (variant, _) in ALIASES.items():
        path = f'data/variants/{variant}.variant'
        closures[key(n)] = Closure(
            'covered_alias', 'missing_file', ('json', path, f'{path}$.displayName')
        )
    closures[rule_key(STONEWALL_OLD_PUBLISHER, 'options')] = Closure(
        'not_loaded', 'missing_key'
    )
    closures[rule_key('ome_cantHire', 'options')] = Closure('not_loaded', 'missing_key')
    for rid, field in UNLOADED_RULES.items():
        closures[rule_key(rid, field)] = Closure('not_loaded', 'missing_key')
    for rid, field in STANDFAST_RETIRED_FIELDS:
        closures[rule_key(rid, field)] = Closure('not_loaded', 'missing_key')
    for rid in CADEN_WEAK_RULES:
        for field in ('text', 'options'):
            closures[rule_key(rid, field)] = Closure('not_loaded', 'missing_key')
    for rid in CADEN_RETIRED_OPTIONS:
        closures[rule_key(rid, 'options')] = Closure('not_loaded', 'missing_key')
    for rid in LIAR_POINT_IDS:
        closures[rule_key(rid, 'text')] = Closure('not_loaded', 'missing_key')
    for rid in COMMENTED_SCRIPT_TRANSLATIONS:
        closures[rule_key(rid, 'script')] = Closure(
            'not_loaded', 'review_rule_action_or_markup'
        )
    for rid in COMMENT_ONLY_UNLOADED_OPTIONS:
        closures[rule_key(rid, 'options')] = Closure(
            'not_loaded', 'review_rule_action_or_markup'
        )
    closures[rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'options')] = Closure(
        'not_loaded', 'missing_key'
    )
    closures[rule_key(ALIAS_OLD, 'options')] = Closure(
        'covered_alias', 'missing_key', rule_key(ALIAS_CURRENT, 'options')
    )
    for rule in SDTU_ALIASES:
        for field in SDTU_TARGETS:
            closures[rule_key(rule, field)] = Closure(
                'covered_alias', 'missing_key', rule_key(SDTU_PRIMARY, field)
            )
    return closures


def read_inventory(path: Path) -> dict[Key, Candidate]:
    entries = json.loads(path.read_text(encoding='utf-8'))
    require(isinstance(entries, list), '旧版盘点须为列表')
    inventory = {}
    for row in entries:
        require(
            isinstance(row, list)
            and len(row) == 7
            and all(isinstance(v, str) for v in row[:6])
            and (row[6] is None or isinstance(row[6], str))
            and all(row[:6])
            and row[4] != row[5],
            f'无效盘点行：{row!r}',
        )
        key = (row[0], row[1], row[2])
        require(key not in inventory, f'旧版盘点重复：{key}')
        inventory[key] = Candidate(*row)
    require(bool(inventory), '旧版盘点为空')
    return inventory


def reconcile(
    inventory: dict[Key, Candidate],
    receipts: set[Key],
    relocated: Mapping[Key, tuple[Key, ...]],
    closures: dict[Key, Closure],
    extended: Mapping[Key, tuple[Key, ...]] | None = None,
) -> dict[Key, Resolution]:
    extended_map = extended or {}
    inverse = {
        target: source for source, targets in relocated.items() for target in targets
    }
    inverse_extended = {
        target: source for source, targets in extended_map.items() for target in targets
    }
    require(
        len(inverse) == sum(map(len, relocated.values()))
        and all(relocated.values())
        and not (inverse.keys() & inventory.keys())
        and relocated.keys() <= inventory.keys()
        and closures.keys() <= inventory.keys()
        and not (closures.keys() & relocated.keys()),
        '迁位或核销登记必须指向有效旧键，新目标不得撞到另一旧键',
    )
    require(
        len(inverse_extended) == sum(map(len, extended_map.values()))
        and all(extended_map.values())
        and not (inverse_extended.keys() & inventory.keys())
        and not (inverse_extended.keys() & inverse.keys())
        and extended_map.keys() <= inventory.keys()
        and not (closures.keys() & extended_map.keys())
        and not (relocated.keys() & extended_map.keys()),
        '扩展目标登记必须指向有效旧键，新目标不得撞到旧键或迁位目标',
    )
    resolved: dict[Key, Resolution] = {}
    for target in sorted(receipts):
        if target in inverse_extended:
            continue
        source = inverse.get(target, target)
        require(source in inventory, f'回执无法对应旧译文：{target}')
        require(
            source not in closures and target not in relocated,
            f'旧译文被重复写入或已核销：{source}',
        )
        if source not in relocated:
            resolved[source] = Resolution('verified_write', target)
    for source, targets in relocated.items():
        present = receipts.intersection(targets)
        if present:
            require(len(present) == len(targets), f'迁位拆分目标回执不完整：{source}')
            resolved[source] = Resolution('verified_write', targets[0], targets[1:])
    for source, extra_targets in extended_map.items():
        present = receipts.intersection(extra_targets)
        if present:
            require(source in receipts, f'扩展目标缺少原键回执：{source}')
            require(
                len(present) == len(extra_targets),
                f'扩展目标回执不完整：{source}',
            )
            resolved[source] = Resolution('verified_write', source, extra_targets)
    for source, closure in closures.items():
        require(
            inventory[source].status == closure.expected_inventory_status,
            f'核销的盘点依据已变化：{source}',
        )
        if closure.alias is None:
            resolved[source] = Resolution(closure.status)
            continue
        anchor = closure.alias
        require(
            closure.status == 'covered_alias'
            and anchor in inventory
            and anchor not in closures
            and anchor not in extended_map,
            f'合流别名须直接指向有效旧译：{source} -> {anchor}',
        )
        alias_write = resolved.get(anchor)
        same_translation = (
            inventory[anchor].translation == inventory[source].translation
        )
        if anchor in relocated:
            require(
                same_translation
                and inventory[anchor].source == inventory[source].source,
                f'迁位合流别名的旧原文或译文不一致：{source} -> {anchor}',
            )
            # Older layers without any write to the canonical relocation leave
            # all its aliases pending. Partial families are rejected above.
            if alias_write is None:
                continue
            targets = relocated[anchor]
            require(
                alias_write == Resolution('verified_write', targets[0], targets[1:]),
                f'迁位合流别名未覆盖完整目标：{source} -> {anchor}',
            )
            resolved[source] = Resolution('covered_alias', targets[0], targets[1:])
        else:
            require(
                alias_write == Resolution('verified_write', anchor)
                and same_translation,
                f'合流别名缺少同译文回执：{source} -> {anchor}',
            )
            resolved[source] = Resolution('covered_alias', anchor)
    return {key: resolved.get(key, Resolution('pending')) for key in inventory}


def verify_elek_first_relocation(
    inventory: dict[Key, Candidate],
    stock: dict[str, dict[str, str]],
    overlay: dict[str, dict[str, str]],
    receipts: set[Key],
) -> None:
    """Validate the reviewed Elek option and its competing entry routes."""
    from para_tranz.temporary_scripts.elek_first_option_rc9 import (
        EN,
        OLD_ID,
        RID,
        ZH,
        route_witness,
    )

    if rule_key(RID, 'options') not in receipts:
        return
    old = inventory[rule_key(OLD_ID, 'options')]
    require(
        old.status == 'missing_key' and old.source == EN and old.translation == ZH,
        'Elek 旧词条原文或译文漂移',
    )
    for rid, (expected, display) in route_witness().items():
        require(rid in stock and rid in overlay, f'{rid}: 分流规则缺失')
        require(
            all(stock[rid].get(field) == value for field, value in expected.items()),
            f'{rid}: 原版分流见证漂移',
        )
        wanted = expected | display
        if rid == RID:
            wanted = wanted | {'options': ZH}
        require(
            all(overlay[rid].get(field) == value for field, value in wanted.items()),
            f'{rid}: 分流控制或显示文本漂移',
        )


def verify_rule_receipts(
    stock: dict[str, dict[str, str]],
    overlay: dict[str, dict[str, str]],
    receipts: set[Key],
) -> None:
    require(list(stock) == list(overlay), '规则 ID、数量或顺序有变化')
    changed = set()
    for rule, before in stock.items():
        after = overlay[rule]
        require(before.keys() == after.keys(), f'{rule} 列集合变化')
        for field, text in before.items():
            if text == after[field]:
                continue
            require(field in RULE_FIELDS, f'{rule} 改到非显示字段：{field}')
            changed.add(rule_key(rule, field))
    expected = {key for key in receipts if key[1] == RULES}
    require(
        changed == expected,
        f'规则字段与回执不符，缺回执 {sorted(changed - expected)[:3]}，'
        f'缺写入 {sorted(expected - changed)[:3]}',
    )


def verify_stonewall_retirement(rows: Mapping[str, Mapping[str, str]]) -> None:
    """Reject reactivation of the old dedicated opening-menu publisher."""
    require(
        STONEWALL_OLD_PUBLISHER not in rows and STONEWALL_STUB not in rows,
        'Siyavong 的旧开场退出发布器仍加载',
    )
    legacy = re.compile(rf'\b{re.escape(STONEWALL_OLD_BUCKET)}\b', re.IGNORECASE)
    for rid, row in rows.items():
        for field in ('trigger', 'conditions', 'script'):
            require(
                not any(
                    legacy.search(line)
                    for line in row[field].splitlines()
                    if not line.lstrip().startswith('#')
                ),
                f'{rid}：仍有活跃规则引用旧开场选项桶',
            )
    later = rows.get(STONEWALL_LATER_EXIT)
    require(
        later is not None
        and later['trigger'] == 'GAFCSiyavongStonewall'
        and later['options'].startswith('cutCommLink:'),
        'Siyavong 的后续退出选项与原版见证不符',
    )


def _active_rule_lines(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith('#')
    ]


def verify_officer_retired_publishers(
    rows: Mapping[str, Mapping[str, str]],
) -> None:
    """Reject reactivation of retired officer-hire publishers and guard active flow."""
    for rid in OFFICER_RETIRED_PUBLISHERS:
        require(rid not in rows, f'旧军官招募发布器仍加载：{rid}')
    retired_pattern = re.compile(
        r'(?<![A-Za-z0-9_])(?:'
        + '|'.join(re.escape(rid) for rid in OFFICER_RETIRED_PUBLISHERS)
        + r')(?![A-Za-z0-9_])',
        re.IGNORECASE,
    )
    for rid, row in rows.items():
        for field in ('trigger', 'conditions', 'script', 'text', 'options'):
            active_lines = _active_rule_lines(row[field])
            require(
                not any(retired_pattern.search(line) for line in active_lines),
                f'{rid}.{field}：仍有活跃规则引用已停用军官招募发布器',
            )
            active_blob = '\n'.join(active_lines).casefold()
            for legacy in OFFICER_LEGACY_DENY_TEXTS:
                require(
                    legacy.casefold() not in active_blob,
                    f'{rid}.{field}：仍有活跃规则保留旧满编拒聘文案',
                )
    bucket = [
        rid for rid, row in rows.items() if row['trigger'] == 'PopulateOptionsHire'
    ]
    require(
        tuple(bucket) == OFFICER_ACTIVE_HIRE_BUCKET,
        f'仍在役军官招募选项桶偏离预期：{bucket}',
    )
    ask_skills_opts = _active_rule_lines(rows['ome_askSkills']['options'])
    require(
        len(ask_skills_opts) == 1 and ask_skills_opts[0].startswith('0:ome_askSkills:'),
        'ome_askSkills 选项配置与原版见证不符',
    )
    ask_hire = rows['ome_askHire']
    ask_hire_conds = _active_rule_lines(ask_hire['conditions'])
    ask_hire_opts = _active_rule_lines(ask_hire['options'])
    require(
        '$ome_hireable score:100' in ask_hire_conds
        and '!$isMercenary' in ask_hire_conds
        and not any('atLimit' in line for line in ask_hire_conds)
        and '#!CallEvent $ome_eventRef atLimit $id'
        in ask_hire['conditions'].splitlines()
        and len(ask_hire_opts) == 1
        and ask_hire_opts[0].startswith('1:ome_askHire:'),
        'ome_askHire 不再处于去掉上限拦截的在役状态',
    )
    ask_merc = rows['ome_askHireMerc']
    ask_merc_conds = _active_rule_lines(ask_merc['conditions'])
    ask_merc_opts = _active_rule_lines(ask_merc['options'])
    require(
        '$ome_hireable score:100' in ask_merc_conds
        and '$isMercenary' in ask_merc_conds
        and len(ask_merc_opts) == 1
        and ask_merc_opts[0].startswith('1:ome_askHire:'),
        'ome_askHireMerc 雇佣兵招募分支配置与原版见证不符',
    )
    cant_admin = rows['ome_cantHireAdmin']
    cant_admin_conds = _active_rule_lines(cant_admin['conditions'])
    cant_admin_opts = _active_rule_lines(cant_admin['options'])
    require(
        '$ome_hireable score:100' in cant_admin_conds
        and 'CallEvent $ome_eventRef atLimit $id' in cant_admin_conds
        and '$ome_isAdmin' in cant_admin_conds
        and len(cant_admin_opts) == 1
        and cant_admin_opts[0].startswith('0:ome_convEnd:'),
        'ome_cantHireAdmin 仍在役上限检查偏离预期',
    )
    wont_hire = rows['ome_wontHire']
    wont_hire_conds = _active_rule_lines(wont_hire['conditions'])
    wont_hire_opts = _active_rule_lines(wont_hire['options'])
    require(
        '$ome_hireable score:100' in wont_hire_conds
        and not any('atLimit' in line for line in wont_hire_conds)
        and '#!CallEvent $ome_eventRef atLimit $id'
        in wont_hire['conditions'].splitlines()
        and _active_rule_lines(wont_hire['script'])
        == ['SetShortcut ome_convEnd "ESCAPE"']
        and len(wont_hire_opts) == 1
        and wont_hire_opts[0].startswith('2:ome_convEnd:'),
        'ome_wontHire 承接离开选项的配置与原版见证不符',
    )


def verify_standfast_retirement(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
    receipts: set[Key] | None = None,
) -> None:
    """Reject retired Standfast offering rules/signatures and guard 45 VSDC rules."""
    retired_pattern = re.compile(
        r'(?<![A-Za-z0-9_])(?:'
        + '|'.join(
            re.escape(sig)
            for sig in (*STANDFAST_RETIRED_RULES, *STANDFAST_RETIRED_SIGNATURES)
        )
        + r')(?![A-Za-z0-9_])',
        re.IGNORECASE,
    )
    for label, rows in (('RC9 原版', stock), ('试写层', overlay)):
        for rid in STANDFAST_RETIRED_RULES:
            require(rid not in rows, f'{label}: 旧 Standfast 捐赠规则仍加载：{rid}')
        for rid, row in rows.items():
            for field in ('id', 'trigger', 'conditions', 'script', 'text', 'options'):
                for line in _active_rule_lines(row[field]):
                    require(
                        not retired_pattern.search(line),
                        f'{label} {rid}.{field}: '
                        f'仍有活跃规则引用旧 Standfast 捐赠标识符：{line}',
                    )
    if core_dir is not None and (core_dir / 'starfarer.api.jar').is_file():
        with zipfile.ZipFile(core_dir / 'starfarer.api.jar', 'r') as zf:
            market_cmd = zf.read(
                'com/fs/starfarer/api/impl/campaign/rulecmd/salvage/MarketCMD.class'
            )
            require(
                b'assistVolturnInsurgents' not in market_cmd,
                'RC9 MarketCMD.class 仍包含 assistVolturnInsurgents',
            )
    for rid in STANDFAST_VSDC_RULES:
        require(rid in stock and rid in overlay, f'缺少 RC9 VSDC 规则：{rid}')
        require(
            stock[rid] == overlay[rid],
            f'RC9 VSDC 规则被意外修改（须保留 RC9 玩法与变更）：{rid}',
        )
    for rid, expected_prefix in (
        ('convOptionLeave', '100:cutCommLink:'),
        ('convOptionLeavePolite', '100:cutCommLinkPolite:'),
    ):
        require(
            rid in overlay and overlay[rid]['options'].startswith(expected_prefix),
            f'共用离开菜单 {rid} 选项前缀异常',
        )
    require(
        'convEndPolite' in stock
        and 'convEndPolite' in overlay
        and stock['convEndPolite'].keys() == overlay['convEndPolite'].keys()
        and all(
            value == overlay['convEndPolite'][field]
            or (
                field == 'text'
                and receipts is not None
                and rule_key('convEndPolite', 'text') in receipts
            )
            for field, value in stock['convEndPolite'].items()
        ),
        '共用规则 convEndPolite 状态异常',
    )


def verify_caden_retirement(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    stock_raw: str,
) -> None:
    """Freeze retired Caden slots and their shared-menu replacements."""
    for rid in (
        *CADEN_WEAK_RULES,
        *CADEN_RETIRED_OPTIONS,
        'defaultCadenGreetPreSDTUWeak',
    ):
        require(rid not in stock and rid not in overlay, f'Caden 旧规则重新加载：{rid}')
    comments = [
        line for line in stock_raw.splitlines() if line.startswith('#defaultCadenGreet')
    ]
    require(
        len(comments) == 2
        and comments[0].startswith('#defaultCadenGreetPostSDTUWeakPlayer,')
        and comments[1].startswith('#defaultCadenGreetPreSDTUWeak,'),
        'Caden 弱舰队注释行发生变化',
    )
    for rid in ('defaultCadenGreeting', 'defaultCadenGreetPostSDTUcom'):
        require(rid in stock and rid in overlay, f'缺少 Caden 现役规则：{rid}')
        require(
            stock[rid]['script'] == overlay[rid]['script'] == 'FireAll PopulateOptions'
            and stock[rid]['options'] == overlay[rid]['options'] == ''
            and stock[rid]['text'] == overlay[rid]['text'],
            f'Caden 现役出口变化，需重新审核：{rid}',
        )
    require(
        stock['convOptionLeave']['options'] == '100:cutCommLink:Cut the comm link'
        and overlay['convOptionLeave']['options'] == '100:cutCommLink:切断通讯链接',
        'Caden 共用退出菜单变化',
    )


def verify_volturn_shrine_options(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    closures: Mapping[Key, Closure] | None = None,
) -> None:
    """Guard Volturn #1736/#1737 options against missing receipts, drift, or #1738."""
    post_key = rule_key(VOLTURN_SHRINE_POST_LPP_RULE, 'options')
    require(
        VOLTURN_SHRINE_POST_LPP_RULE not in stock
        and VOLTURN_SHRINE_POST_LPP_RULE not in overlay
        and post_key not in receipts
        and post_key not in RELOCATED
        and (closures is None or post_key not in closures),
        f'Volturn PostLPP 旧键必须保持未登记、未写入：{VOLTURN_SHRINE_POST_LPP_RULE}',
    )
    target_keys = {rule_key(rid, 'options') for rid in VOLTURN_SHRINE_CONTROLS}
    present = target_keys & receipts
    require(
        len(present) in (0, len(target_keys)),
        'Volturn 圣地两键回执须成对存在或同时留空',
    )
    for rid, expected_controls in VOLTURN_SHRINE_CONTROLS.items():
        require(rid in stock and rid in overlay, f'缺少 Volturn 圣地入口规则：{rid}')
        s_row, o_row = stock[rid], overlay[rid]
        require(s_row.keys() == o_row.keys(), f'{rid} 列集合与原版不一致')
        for field, expected_value in expected_controls.items():
            require(
                s_row.get(field) == expected_value
                and o_row.get(field) == expected_value,
                f'{rid}.{field} 控制字段与 RC9 原版见证不符',
            )
        require(
            s_row.get('options') == VOLTURN_SHRINE_STOCK_OPTION,
            f'{rid}.options RC9 原版选项与见证不符',
        )
        key = rule_key(rid, 'options')
        expected_overlay = (
            VOLTURN_SHRINE_ZH_OPTION if key in receipts else VOLTURN_SHRINE_STOCK_OPTION
        )
        require(
            o_row.get('options') == expected_overlay,
            f'{rid}.options 试写结果与回执状态不符',
        )


def verify_retired_liar_points(
    inventory: Mapping[Key, Candidate],
    raw: str,
    active: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Verify both commented records and their disabled dispatch."""
    caller = active.get(LIAR_POINT_CALLER, {})
    require(
        caller.get('trigger') == 'DialogOptionSelected'
        and caller.get('conditions') == '$option == sdPunEx_sdComOptSubmitLie'
        and caller.get('script') == f'#FireBest {LIAR_POINT_TRIGGER}',
        '辛达惩戒远征说谎分支派发变化',
    )
    commented = [
        r
        for r in csv.DictReader(io.StringIO(raw, newline=None))
        if r['id'] in {f'#{rid}' for rid in LIAR_POINT_IDS}
    ]
    require(
        [r['id'] for r in commented] == [f'#{rid}' for rid in LIAR_POINT_IDS],
        '两条说谎独白的注释记录缺失或重复',
    )
    for rid, row in zip(LIAR_POINT_IDS, commented, strict=True):
        key = rule_key(rid, 'text')
        old = inventory.get(key)
        require(
            old is not None
            and old.status == 'missing_key'
            and old.target is None
            and key not in receipts
            and rid not in active,
            f'{rid}: 独白仍加载或已写入',
        )
        assert old is not None
        source = old.source
        if rid == LIAR_POINT_IDS[1]:
            require(source.count('Macario? Hyder?') == 1, '说谎独白 B 旧人名变化')
            source = source.replace('Macario? Hyder?', 'Macario? Caden?')
        require(
            row['trigger'] == LIAR_POINT_TRIGGER and row['text'] == source,
            f'{rid}: 注释正文或触发器变化',
        )
    retired = re.compile(
        r'sdPunEx(?:CommsSDcom|_sdCom)LiarPoint|liedToSDpunEx|venal farce', re.I
    )
    for rid, rule in active.items():
        for field in ('id', 'trigger', 'conditions', 'script', 'text', 'options'):
            value = rule.get(field, '')
            if retired.search(value):
                require(
                    not any(retired.search(line) for line in _active_rule_lines(value)),
                    f'{rid}.{field}: 仍有活跃的说谎独白或派发',
                )


def verify_commented_script_translations(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Reject active translations, re-enabled commands, and writes to retired lines."""
    for rid, (source, translation) in COMMENTED_SCRIPT_TRANSLATIONS.items():
        key = rule_key(rid, 'script')
        row = inventory.get(key)
        require(
            row is not None
            and row.source == row.target == source
            and row.translation == translation
            and _active_rule_lines(source) == _active_rule_lines(translation)
            and key not in receipts,
            f'{rid}: 旧译并非仅改注释或已被写入',
        )
        before = stock.get(rid, {})
        after = overlay.get(rid, {})
        require(
            before.get('id') == rid
            and bool(before.get('trigger', '').strip())
            and before.get('script') == source
            and all(
                before.get(col) == after.get(col)
                for col in ('id', 'trigger', 'conditions', 'script')
            ),
            f'{rid}: 注释或在役控制字段变化',
        )


def verify_comment_only_options_retirement(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Keep 3 active rules' comment-only $options retired without receipts or writes."""
    for rid, expected_comments in COMMENT_ONLY_UNLOADED_OPTIONS.items():
        key = rule_key(rid, 'options')
        require(key not in receipts, f'{rid}.options 已核销，不得写入回执')
        s_row = stock.get(rid)
        o_row = overlay.get(rid)
        require(
            s_row is not None and o_row is not None,
            f'纯注释选项核销规则本身必须仍存在且活跃：{rid}',
        )
        assert s_row is not None and o_row is not None
        require(
            bool(s_row.get('trigger', '').strip())
            and all(
                s_row.get(ctrl) == o_row.get(ctrl)
                for ctrl in ('id', 'trigger', 'conditions', 'script')
            ),
            f'{rid}: 核销规则仍活跃但控制字段与 RC9 原版不一致',
        )
        for label, row in (('RC9 原版', s_row), ('试写层', o_row)):
            opt = row.get('options', '')
            require(
                bool(opt.strip())
                and not _active_rule_lines(opt)
                and opt == expected_comments,
                f'{label} {rid}.options 不得写空新文或填入活跃选项',
            )


def verify_yaribay_followup_not_done_retirement(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    closures: Mapping[Key, Closure] | None = None,
) -> None:
    """Keep #9806 YaribayFollowupNotDone$options retired without receipts or writes."""
    retired_key = rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'options')
    require(
        retired_key not in receipts and retired_key not in RELOCATED,
        f'{YARIBAY_FOLLOWUP_RETIRED_RULE}.options 已核销，不得写入回执或登记迁位',
    )
    if closures is not None:
        require(
            closures.get(retired_key) == Closure('not_loaded', 'missing_key'),
            f'{YARIBAY_FOLLOWUP_RETIRED_RULE}.options 核销登记缺失或状态异常',
        )

    nag_opt_key = rule_key(YARIBAY_FOLLOWUP_SUCCESSOR_RULE, 'options')
    require(
        nag_opt_key not in receipts
        and nag_opt_key not in RELOCATED
        and (closures is None or nag_opt_key not in closures),
        f'{YARIBAY_FOLLOWUP_SUCCESSOR_RULE}.options 必须保持空新格且无回执',
    )

    retired_pattern = re.compile(
        rf'(?<![A-Za-z0-9_]){re.escape(YARIBAY_FOLLOWUP_RETIRED_RULE)}(?![A-Za-z0-9_])',
        re.IGNORECASE,
    )
    for label, rows in (('RC9 原版', stock), ('试写层', overlay)):
        require(
            YARIBAY_FOLLOWUP_RETIRED_RULE not in rows,
            f'{label}: 旧 Yaribay 规则仍加载：{YARIBAY_FOLLOWUP_RETIRED_RULE}',
        )
        for rid, row in rows.items():
            for field in ('id', 'trigger', 'conditions', 'script', 'text', 'options'):
                for line in _active_rule_lines(row.get(field, '')):
                    require(
                        not retired_pattern.search(line),
                        f'{label} {rid}.{field}: 仍有活跃规则引用已停用旧规则：{line}',
                    )

    s_nag = stock.get(YARIBAY_FOLLOWUP_SUCCESSOR_RULE)
    o_nag = overlay.get(YARIBAY_FOLLOWUP_SUCCESSOR_RULE)
    require(
        s_nag is not None and o_nag is not None,
        f'缺少承接规则：{YARIBAY_FOLLOWUP_SUCCESSOR_RULE}',
    )
    assert s_nag is not None and o_nag is not None
    require(
        s_nag.get('options') == '' and o_nag.get('options') == '',
        f'{YARIBAY_FOLLOWUP_SUCCESSOR_RULE}.options 必须为空字符串，不得生出局部退出',
    )
    for field, expected_value in YARIBAY_FOLLOWUP_NAG_CONTROLS.items():
        require(
            s_nag.get(field, '') == expected_value
            and o_nag.get(field, '') == expected_value,
            f'{YARIBAY_FOLLOWUP_SUCCESSOR_RULE}.{field} 控制字段偏离 RC9 原版见证',
        )
    nag_text_key = rule_key(YARIBAY_FOLLOWUP_SUCCESSOR_RULE, 'text')
    require(
        o_nag.get('text') == s_nag.get('text') or nag_text_key in receipts,
        f'{YARIBAY_FOLLOWUP_SUCCESSOR_RULE}.text 出现未持回执的改动',
    )

    for rid, spec in YARIBAY_FOLLOWUP_SHARED_EXITS.items():
        exit_key = rule_key(rid, 'options')
        require(exit_key in receipts, f'共用退出规则缺少回执：{rid}.options')
        s_exit = stock.get(rid)
        o_exit = overlay.get(rid)
        require(
            s_exit is not None and o_exit is not None,
            f'缺少共用退出规则：{rid}',
        )
        assert s_exit is not None and o_exit is not None
        for field in ('id', 'trigger', 'conditions', 'script', 'text', 'notes'):
            require(
                s_exit.get(field, '') == spec[field]
                and o_exit.get(field, '') == spec[field],
                f'共用退出规则 {rid}.{field} 发生漂移',
            )
        require(
            s_exit.get('options') == spec['stock_options']
            and o_exit.get('options') == spec['overlay_options'],
            f'共用退出规则 {rid}.options 译文或选项结构偏离预期',
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--inventory', required=True, type=Path, help='RC8 盘点 data-audit.json'
    )
    parser.add_argument(
        '--layer', required=True, type=Path, help='已验证的完整隔离写入层'
    )
    parser.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    parser.add_argument(
        '--output', required=True, type=Path, help='新的 TEMP 对账报告目录'
    )
    args = parser.parse_args()
    output = args.output.resolve()
    try:
        require(
            output.is_relative_to(Path(gettempdir()).resolve()) and not output.exists(),
            '请选择尚不存在的 TEMP 对账报告目录',
        )
        inventory = read_inventory(args.inventory)
        ledger, _ = read_base(args.layer, expected_counts=None)
        receipts = {(kind, path, key) for kind, path, key, _ in ledger}
        closures = known_closures()
        resolutions = reconcile(inventory, receipts, RELOCATED, closures, EXTENDED)
        raw_stock = read_rules_file(args.stock)
        raw_overlay = read_rules_file(args.layer / 'overlay' / RULES)
        stock, overlay = rule_rows(raw_stock), rule_rows(raw_overlay)
        verify_retired_liar_points(inventory, raw_stock, stock, receipts)
        verify_retired_liar_points(inventory, raw_overlay, overlay, receipts)
        for rules in (stock, overlay):
            verify_stonewall_retirement(rules)
            verify_officer_retired_publishers(rules)
        core_dir = (
            args.stock.resolve().parents[2]
            if len(args.stock.resolve().parents) >= 3
            else None
        )
        if core_dir is None or args.stock.resolve() != core_dir / RULES:
            raise ValueError('须传入 RC9 核心目录下的 data/campaign/rules.csv')
        rank_extensions.verify_overlay(
            inventory, core_dir, args.layer / 'overlay', receipts
        )
        description_extensions.verify_audit_layer(
            inventory, layer_dir=args.layer, stock_core_dir=core_dir, receipts=receipts
        )
        verify_rule_receipts(stock, overlay, receipts)
        from para_tranz.temporary_scripts.rc9_simple_text8.guards import (
            verify_overlay as verify_simple_text8,
        )

        verify_simple_text8(inventory, stock, overlay, receipts)
        from para_tranz.temporary_scripts.rc9_addtext_paragraphs.guards import (
            verify_overlay as verify_paragraphs,
        )
        from para_tranz.temporary_scripts.rc9_anh_amounts.guards import (
            verify_audit_overlay as verify_anh_amounts,
        )
        from para_tranz.temporary_scripts.rc9_anh_delivery.guards import (
            verify_overlay as verify_anh_delivery,
        )
        from para_tranz.temporary_scripts.rc9_copyedit_spacing.guards import (
            verify_overlay as verify_spacing,
        )
        from para_tranz.temporary_scripts.rc9_copyedit_typo.elek import (
            verify_array_end,
        )
        from para_tranz.temporary_scripts.rc9_copyedit_typo.elek import (
            verify_overlay as verify_elek_spelling,
        )
        from para_tranz.temporary_scripts.rc9_copyedit_typo.guards import (
            verify_audit_overlay as verify_typo,
        )
        from para_tranz.temporary_scripts.rc9_display_assignments.guards import (
            verify_audit_overlay as verify_assignments,
        )
        from para_tranz.temporary_scripts.rc9_elek_comms.guards import (
            verify_overlay as verify_elek_comms,
        )
        from para_tranz.temporary_scripts.rc9_fire_text.guards import (
            verify_audit_overlay as verify_fire_text,
        )
        from para_tranz.temporary_scripts.rc9_highlight_withdraw.guards import (
            verify_audit_overlay as verify_withdrawal,
        )
        from para_tranz.temporary_scripts.rc9_mk1_interrupt.guards import (
            verify_overlay as verify_mk1_interrupt,
        )
        from para_tranz.temporary_scripts.rc9_paired_highlight.guards import (
            verify_audit_overlay as verify_paired,
        )
        from para_tranz.temporary_scripts.rc9_raid_objective_scripts.guards import (
            verify_audit_overlay as verify_raid,
        )
        from para_tranz.temporary_scripts.rc9_revised_reuse.guards import (
            verify_audit_overlay as verify_revised_reuse,
        )
        from para_tranz.temporary_scripts.rc9_revised_script_reuse.guards import (
            verify_audit_overlay as verify_revised_scripts,
        )
        from para_tranz.temporary_scripts.rc9_scholarship_credit.guards import (
            verify_overlay as verify_scholarship,
        )
        from para_tranz.temporary_scripts.rc9_script_followup_reuse.guards import (
            verify_audit_overlay as verify_followup_scripts,
        )
        from para_tranz.temporary_scripts.rc9_showmap_titles.guards import (
            verify_overlay as verify_map_titles,
        )
        from para_tranz.temporary_scripts.rc9_story_option_scripts.guards import (
            verify_inventory_and_overlay as verify_story_options,
        )
        from para_tranz.temporary_scripts.rc9_text_reorder.guards import (
            verify_overlay as verify_reorder,
        )
        from para_tranz.temporary_scripts.rc9_tooltip_scripts.guards import (
            verify_audit_overlay as verify_tooltips,
        )

        verify_tooltips(inventory, stock, overlay, receipts)
        verify_reorder(inventory, stock, overlay, receipts)
        verify_spacing(inventory, stock, overlay, receipts)
        verify_fire_text(inventory, stock, overlay, receipts)
        verify_raid(inventory, stock, overlay, receipts)
        verify_assignments(inventory, stock, overlay, receipts)
        verify_revised_reuse(inventory, stock, overlay, receipts)
        verify_revised_scripts(inventory, stock, overlay, receipts)
        verify_anh_amounts(inventory, stock, overlay, receipts)
        verify_followup_scripts(inventory, stock, overlay, receipts)
        verify_withdrawal(inventory, stock, overlay, receipts)
        verify_paired(inventory, stock, overlay, receipts)
        verify_typo(inventory, stock, overlay, receipts)
        verify_elek_spelling(inventory, stock, overlay, receipts)
        verify_array_end(inventory, stock, overlay, receipts)
        verify_paragraphs(stock, overlay, receipts)
        verify_map_titles(inventory, stock, overlay, receipts)
        verify_story_options(inventory, stock, overlay, receipts)
        verify_anh_delivery(inventory, stock, overlay, receipts, core_dir=core_dir)
        verify_mk1_interrupt(inventory, stock, overlay, receipts)
        verify_elek_comms(inventory, stock, overlay, receipts, core_dir=core_dir)
        verify_scholarship(inventory, stock, overlay, receipts)
        imoinu_extensions.verify_overlay(inventory, stock, overlay, receipts)
        from para_tranz.temporary_scripts.rc9_addtextsmall5.guards import (
            verify_overlay as verify_addtextsmall5,
        )
        from para_tranz.temporary_scripts.rc9_addtextsmall9.guards import (
            verify_overlay as verify_addtextsmall9,
        )
        from para_tranz.temporary_scripts.rc9_addtextsmall18.guards import (
            verify_overlay as verify_addtextsmall18,
        )
        from para_tranz.temporary_scripts.rc9_addtextsmall_batch4.guards import (
            verify_overlay as verify_addtextsmall_batch4,
        )
        from para_tranz.temporary_scripts.rc9_addtextsmall_batch5.guards import (
            verify_overlay as verify_addtextsmall_batch5,
        )
        from para_tranz.temporary_scripts.rc9_addtextsmall_batch6.guards import (
            verify_overlay as verify_addtextsmall_batch6,
        )
        from para_tranz.temporary_scripts.rc9_addtextsmall_batch7.guards import (
            verify_overlay as verify_addtextsmall_batch7,
        )
        from para_tranz.temporary_scripts.rc9_addtextsmall_batch8.guards import (
            verify_overlay as verify_addtextsmall_batch8,
        )

        verify_addtextsmall18(stock, overlay, receipts)
        verify_addtextsmall5(stock, overlay, receipts)
        verify_addtextsmall9(stock, overlay, receipts)
        verify_addtextsmall_batch4(stock, overlay, receipts)
        verify_addtextsmall_batch5(stock, overlay, receipts)
        verify_addtextsmall_batch6(stock, overlay, receipts)
        verify_addtextsmall_batch7(stock, overlay, receipts)
        verify_addtextsmall_batch8(stock, overlay, receipts)
        from para_tranz.temporary_scripts.rc9_dho_array import guards as dho_array

        dho_array.verify_inventory(inventory)
        dho_array.verify_overlay(stock, overlay, receipts)
        from para_tranz.temporary_scripts.rc9_ga_decline.replay import (
            verify_overlay as verify_ga_decline,
        )

        verify_ga_decline(inventory, stock, overlay, receipts)
        verify_elek_first_relocation(inventory, stock, overlay, receipts)
        from para_tranz.temporary_scripts.rc9_rule_options_review20.guards import (
            verify_review20_options_overlay,
        )
        from para_tranz.temporary_scripts.rc9_rules_display_batch.guards import (
            verify_batch_overlay,
        )
        from para_tranz.temporary_scripts.rc9_rules_display_text40.guards import (
            verify_text40_overlay,
        )
        from para_tranz.temporary_scripts.rc9_rules_display_text_fourth40 import (
            guards as fourth40_guards,
        )
        from para_tranz.temporary_scripts.rc9_rules_display_text_second40 import (
            guards as second40_guards,
        )
        from para_tranz.temporary_scripts.rc9_rules_display_text_third40 import (
            guards as third40_guards,
        )

        fourth40_guards.verify_fourth40_overlay(inventory, stock, overlay, receipts)
        verify_batch_overlay(inventory, stock, overlay, receipts)
        verify_text40_overlay(inventory, stock, overlay, receipts)
        second40_guards.verify_second40_text_overlay(
            inventory, stock, overlay, receipts
        )
        third40_guards.verify_third40_text_overlay(inventory, stock, overlay, receipts)
        verify_review20_options_overlay(inventory, stock, overlay, receipts)
        verify_comment_only_options_retirement(stock, overlay, receipts)
        verify_commented_script_translations(inventory, stock, overlay, receipts)
        verify_standfast_retirement(
            stock, overlay, core_dir=core_dir, receipts=receipts
        )
        verify_caden_retirement(stock, overlay, read_rules_file(args.stock))
        verify_volturn_shrine_options(stock, overlay, receipts, closures=closures)
        verify_yaribay_followup_not_done_retirement(
            stock, overlay, receipts, closures=closures
        )
        from para_tranz.temporary_scripts.rc9_andrada_office_book.guards import (
            verify_overlay as verify_andrada_office_book1sd,
        )
        from para_tranz.temporary_scripts.rc9_dho_followup.guards import (
            verify_overlay as verify_dho_followup,
        )
        from para_tranz.temporary_scripts.rc9_inesis_zgr_option.guards import (
            verify_overlay as verify_inesis_zgr_hub_turn_in,
        )
        from para_tranz.temporary_scripts.rc9_reynard_join_no_options.guards import (
            verify_overlay as verify_reynard_join_no_options,
        )

        verify_inesis_zgr_hub_turn_in(inventory, stock, overlay, receipts)
        verify_andrada_office_book1sd(inventory, stock, overlay, receipts)
        verify_reynard_join_no_options(
            inventory, stock, overlay, receipts, core_dir=core_dir
        )
        verify_dho_followup(inventory, stock, overlay, receipts)
    except (OSError, ValueError, csv.Error, KeyError) as exc:
        parser.error(str(exc))
    pending = Counter()
    totals = Counter(r.status for r in resolutions.values())
    for key, result in resolutions.items():
        if result.status == 'pending':
            pending[inventory[key].status] += 1
    output.mkdir()
    for name, data in (
        (
            'summary.json',
            dict(
                total=len(inventory),
                write_receipts=len(receipts),
                dispositions=totals,
                pending_inventory_status=pending,
            ),
        ),
        (
            'mapped-dispositions.json',
            [
                asdict(inventory[key]) | {'resolution': asdict(result)}
                for key, result in resolutions.items()
            ],
        ),
    ):
        (output / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
    print(output)
    print(dict(totals))
    print(dict(pending))


if __name__ == '__main__':
    main()
