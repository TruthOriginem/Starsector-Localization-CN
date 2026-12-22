"""Conservative display-only rules.csv migration guards for the RC9 shadow tree."""

import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from functools import cached_property

OPTION_ID = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
PRIORITY = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)\Z')
VARIABLE = re.compile(r'\$[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*')
MARKUP = re.compile(r'[\[\]{}%\^\\$“”]')


# 逐类核对 RC9 API 的 execute：显示面板、选项按 ID 操作、声望/资金、
# 已有正文之外的小字。递归派发、反射、未知插件以及正文高亮仍需审查。
TEXT_INDEPENDENT = frozenset(
    {
        'AddCredits',
        'AddTextSmall',
        'AdjustRep',
        'AdjustRepActivePerson',
        'AdjustRepPerson',
        'HideSecondPerson',
        'HideVisual',
        'RemoveOption',
        'SetEnabled',
        'SetShortcut',
        'ShowDefaultVisual',
        'ShowImageVisual',
        'ShowLargePlanet',
        'ShowPersonVisual',
        'ShowSecondPerson',
    }
)
MEMORY = r'\$[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*'
MEMORY_COMMAND = re.compile(
    rf'(?:{MEMORY}(?:(?:\+\+|--)|\s+=\s+[^\s"#]+(?:\s+-?\d+(?:\.\d+)?)?)'
    rf'|unset\s+{MEMORY})\Z'
)
# Only direct memory conditions, no commands/callbacks. ASCII identifier operands
# cannot introduce a second expression or alter the per-rule matching score.
CONDITION = re.compile(
    rf'(?:!?{MEMORY}|{MEMORY}[ \t]+(?:==|!=|<=|>=|<|>)[ \t]+'
    rf'(?:{MEMORY}|[A-Za-z_][A-Za-z_0-9]*|[+-]?\d+(?:\.\d+)?))'
    r'(?:[ \t]+score:[0-9]{1,8})?\Z',
    re.ASCII,
)
STATIC_FIRE_BEST = re.compile(
    r'FireBest[ \t]+([A-Za-z_][A-Za-z_0-9]*)(?:[ \t]+(?:true|false))?\Z'
)
# RC9 的字面量 DO_NOT_FIRE 跳过 reinit、FireBest 和 FireAll；其余参数不推断。
END_CONVERSATION_NO_DISPATCH = re.compile(r'EndConversation[ \t]+DO_NOT_FIRE\Z')
# RC9 的字面量人物 ID 路径只查找人物、切换人物内存并展示肖像。
# notifyActivePersonChanged 仅更新内存（舰队对话委托给同一实现）。
# 不推断变量、POST: 查找和其他参数形式。
BEGIN_CONVERSATION_LITERAL = re.compile(
    r'BeginConversation[ \t]+[A-Za-z_][A-Za-z_0-9]*'
    r'(?:[ \t]+(?i:true|false)){0,2}\Z',
    re.ASCII,
)
ADD_TEXT_SMALL = re.compile(
    r'(?P<prefix>\s*AddTextSmall[ \t]+")(?P<label>[^"\\\r\n]+)'
    r'(?P<suffix>"(?:[ \t]+(?:highlight|positive|negative|good|bad))?[ \t]*)\Z'
)


# New RC9 proofs apply to unchanged scripts when migrating the rule body only.
# Keep literal arguments and the verified arities; these are not command prefixes.
_LITERAL_ID = r'[A-Za-z_][A-Za-z_0-9]*'
_LITERAL_BOOL = r'(?:true|false)'
BODY_COMMAND_FAMILIES = {
    'fleet': re.compile(
        rf'MakeOtherFleet(?:(?:GoAway|AvoidContact)[ \t]+{_LITERAL_BOOL}'
        r'|(?:Important|PreventDisengage|NoRepImpact)[ \t]+'
        rf'{_LITERAL_ID}[ \t]+{_LITERAL_BOOL}'
        r'|(?:Aggressive|Hostile|NonHostile)[ \t]+'
        rf'(?:{_LITERAL_ID}[ \t]+)?{_LITERAL_BOOL})\Z'
    ),
    'person': re.compile(
        rf'(?:HideThirdPerson|ShowThirdPerson[ \t]+{_LITERAL_ID}'
        rf'|SetPersonHidden[ \t]+{_LITERAL_ID}[ \t]+{_LITERAL_BOOL}'
        rf'|SetPersonPortrait[ \t]+{_LITERAL_ID}[ \t]+"{_LITERAL_ID}")\Z'
    ),
    'historian': re.compile(
        r'SetHistorianBlurbShownAfterDelay[ \t]+historyBlurb[0-9]{2}\Z'
    ),
    'memory_increment': re.compile(rf'{MEMORY}\+\+[ \t]+0\Z'),
    'music': re.compile(r'ResumeNormalMusic\Z'),
}


# 只批准这 18 个原版根规则的正文。FireAll 不进入通用脚本或递归白名单。
FIRE_ALL_BODY_ROUTES = dict.fromkeys(
    (
        'LKEjethroAngelsTalkA1-1',
        'LKEjethroAngelsTalkA2-1',
        'LKEjethroAngelsTalkA3-1',
        'LKEjethroDeadHopelessA',
        'LKEjethroDeadHopelessB',
        'LKEjethroIntroA',
        'LKEjethroIntroB',
        'LKEjethroJeffA',
        'LKEjethroJeffB',
        'LKEjethroWhatSedgeKilled2A',
        'LKEjethroWhatSedgeKilled2B',
        'LKEjethroWhatSedgeKilled3B',
        'LKEjethroWhyOptBRespNo',
        'LKEjethroWhyOptBRespNotImp',
        'LKEjethroWhyOptBRespYes',
        'LKEjethroWhyOptDResp',
    ),
    'LKEjethroOptions',
) | {
    'aiCores_turnInOptionSelPerseanKazeron': 'PopulateCoresTurnInOptions',
    'gaATGscavScanDialog': 'GAATGscavScanHub',
}
FIRE_ALL_LEAVES = {
    'LKEjethroOptions': 10,
    'PopulateCoresTurnInOptions': 2,
    'GAATGscavScanHub': 10,
}
FIRE_ALL_INTERCEPT = 'FireAllIntercept'
_FIRE_ALL_INTERCEPT_ID = 'gaATGkantasDenHostileOverride1'
_FIRE_ALL_INTERCEPT_CONDITIONS = (
    '$fireAllTrigger == PopulateOptions\n'
    '$menuState == main\n'
    '$market.id == kantas_den\n'
    'Call $global.gaATG_ref updateData\n'
    '$gaATG_stage == GO_TO_MAGEC_GATE score:1000'
)
_SCAVENGER_MENU_WRITE = '$menuState = fleetConvMain 0\n'
# 这是原版 RC9 派发图的安全门槛，而非迁移文件的完整性校验。锁定原版
# 行序及所有条件、脚本、选项，连同未迁移的选项生产者一起校验；仅核对
# 获准调用行会漏掉新入口或拦截器。正文和备注不参与，无关派发变动也
# 有意要求复核；不要仅换摘要来批准其他版本或模组规则。
_RC9_STOCK_RULE_LAYOUT = (
    '931630a6223b70c31c0747d7969b0d82acf9494f2dfe0584542da54371e88565'
)
_RULE_LAYOUT_FIELDS = ('id', 'trigger', 'conditions', 'script', 'options')


def _rule_layout_digest(rows: dict[str, dict[str, str]]) -> str:
    values = [[row[field] for field in _RULE_LAYOUT_FIELDS] for row in rows.values()]
    return hashlib.sha256(
        json.dumps(values, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    ).hexdigest()


# This approval is for nine actual choices in one Bornanew conversation, not a
# rule for following arbitrary FireBest commands. The pinned stock layout also
# covers the option publishers, competing predicates and conditions before a gate.
BORNANEW_TRIGGER = 'DialogOptionSelected'
_BORNANEW_OPPOSITION = 'bffi_arrestOpposition'
_BORNANEW_ARREST = 'bffi_arrestOppo2'
BORNANEW_BODY_ROUTES = {
    **{
        f'BFFIidolTalk{topic}{injury}': (f'bffi_idolTalk{topic}', _BORNANEW_OPPOSITION)
        for topic in ('Boring', 'Trouble')
        for injury in ('', 'Inj')
    },
    **{
        f'BFFIarrestOppo{letter}{badboy}': (
            f'bffi_arrestOppo{letter}',
            _BORNANEW_ARREST,
        )
        for letter in 'ABCDE'
        for badboy in ('', 'bb')
    },
}
_BORNANEW_LEAVES = {
    'BFFIidolTalkOpposition': (_BORNANEW_OPPOSITION, '', ('A', 'B', 'C', 'D')),
    'BFFIidolTalkOppositionInjured': (
        _BORNANEW_OPPOSITION,
        '\n$global.bornanewWasShotBySedge',
        ('E', 'A', 'C', 'D'),
    ),
    'BFFIarrestOppo2': (_BORNANEW_ARREST, '', ('3a', '3d', '3b', '3c')),
    'BFFIarrestOppo2bb': (_BORNANEW_ARREST, '', ('3a', '3b', '3c')),
}
_BORNANEW_STONEWALL = {
    'GAFCSiyavongStonewall1': '$siyavongStonewall',
    'GAFCSiyavongStonewall1mem': '$siyavongStonewall\n$player.isLeagueMember',
}
_BORNANEW_LOAN = 'ttli_noRepaymentMessageMajor'
_BORNANEW_LOAN_CONDITIONS = (
    'CallEvent $global.ttli_unpaidEventRef isMajorLoan\n$option == ttli_continue2'
)
_BORNANEW_INJURY = 'BFFIidolTalkInjuredMomentA'
_BORNANEW_INJURY_CONDITIONS = (
    '$option == bffi_idolTalkTrouble\n$global.bornanewWasShotBySedge\n!$didInjuredTalk'
)
# Used to build the probe's full condition census, not to grant other routes.
# The JVM checks the parsed values and evaluates every gate for all nine choices.
BORNANEW_OPTION_GATE = re.compile(
    r'\$option[ \t]+==[ \t]+([^\s$"=]+)(?:[ \t]+(?:score:[0-9]+|0))*\Z'
)
_BORNANEW_BODY_MARKUP = re.compile(r'[$%\\|<>]')


def bornanew_literal_text(text: str) -> bool:
    return (
        len(rule_text_alternatives(text)) == 1
        and not _BORNANEW_BODY_MARKUP.search(text)
        and check_rule_text(text, text) is None
    )


def fire_all_option_layout(text: str) -> list[tuple[str, str]] | None:
    result = []
    for raw in text.split('\n'):
        line = raw.strip(' \t')
        if not line or line.startswith('#'):
            continue
        parts = line.split(':')
        if len(parts) not in (2, 3):
            return None
        ident, label = parts[-2:]
        order = parts[0] if len(parts) == 3 else ''
        if (
            not OPTION_ID.fullmatch(ident)
            or not label.strip()
            or '$' in label
            or (len(parts) == 3 and not PRIORITY.fullmatch(order))
        ):
            return None
        result.append((ident, order))
    return result


# RC9 只批准这些完整的入口与脚本。交易命令不进入通用或递归白名单。
# 定位元组依次为 trigger、conditions、script。字面参数和变量作用域都必须原样匹配。
CARGO_BODY_RULES = {
    'LCP_complySel': (
        'DialogOptionSelected',
        '$option == LCP_comply',
        'MakeOtherFleetPreventDisengage hassle false\n'
        'RemoveCommodity supplies $SP_supplies',
    ),
    'extr_barStoryOption1': (
        'DialogOptionSelected',
        '$option == extr_storyOption',
        'RemoveCommodity credits $extr_storyCost',
    ),
    'gaATGpostSebestyenGetPaid2': (
        'DialogOptionSelected',
        '$option == gaATG_postSebestyenGetPaid2',
        '$gotGAATGpay = true\nAddCommodity credits 200000',
    ),
    'gaFCKapteynBossAppeal': (
        'DialogOptionSelected',
        '$option == gaFC_kapteynBossBribe',
        'AdjustRepActivePerson COOPERATIVE 10\n'
        'RemoveCommodity credits $gaFC_kapteynBribeCost',
    ),
    'gaPZ_hamatsuWreckOpen1': (
        'ShipRecoveryCustomText',
        '$customType == wreck\n'
        '$hamatsu score:1000\n'
        '$global.metCallisto score:100\n'
        '!$foundStuff',
        'AddCredits 50000\n'
        'AddCommodity fuel 73\n'
        'AddCommodity supplies 126\n'
        '$foundStuff = true',
    ),
    'gaPZ_hamatsuWreckOpen1NIP': (
        'ShipRecoveryCustomText',
        '$customType == wreck\n$hamatsu score:1000\n!$foundStuff',
        'AddCredits 50000\n'
        'AddCommodity fuel 73\n'
        'AddCommodity supplies 126\n'
        '$foundStuff = true',
    ),
    'gaRRMissionReturnPlayerOwes': (
        'PickGreeting',
        '$global.gaRR_playerOwes score:1000\n'
        '$player.credits >= $global.gaRR_failedCredits',
        'RemoveCommodity credits $global.gaRR_failedCredits\n'
        'unset $global.gaRR_playerOwes\n'
        'unset $global.gaRR_failedCredits',
    ),
    'gaVIPRevengeTrick3b': (
        'DialogOptionSelected',
        '$entity.relativeStrength <= 0\n$option == gaVIP_revTrick3',
        'MakeOtherFleetNonHostile gaVIP true\n'
        'MakeOtherFleetGoAway true\n'
        'AddCommodity supplies 50\n'
        'AddCommodity fuel 100\n'
        'AdjustRepActivePerson COOPERATIVE 30',
    ),
    'kdKPAudienceAcceptSel': (
        'DialogOptionSelected',
        '$option == kdKP_audienceAccept',
        '$market.kpAudience = true 3\n'
        '$market.numAudiences++\n'
        'RemoveCommodity credits $kpBribeAmount\n'
        '$market.gotPermissionToLandFromSK = true 3\n'
        'FireBest KDSKShuttleCheck',
    ),
    'kp1milSel': (
        'DialogOptionSelected',
        '$option == kpGift1mil',
        'RemoveCommodity credits 1000000',
    ),
    'kpDealmakerSel': (
        'DialogOptionSelected',
        '$option == kpDealmaker',
        'AddRemoveAnyItem SPECIAL dealmaker_holosuite -1',
    ),
    'kpDroneReplicatorSel2': (
        'DialogOptionSelected',
        '$option == kpDroneReplicator2',
        'AddRemoveAnyItem SPECIAL drone_replicator -1',
    ),
    'kpLobsterSel': (
        'DialogOptionSelected',
        '$option == kpLobster',
        'RemoveCommodity lobster 1000',
    ),
    'pk_diktatCreditsSel2': (
        'DialogOptionSelected',
        '$option == pk_diktatCredits2',
        'AddCommodity credits 500000\n'
        'AdjustRep sindrian_diktat -10\n'
        'AdjustRepActivePerson -25\n'
        'AddRemoveAnyItem SPECIAL planetkiller -1\n'
        '$player.turnedInPlanetkiller = true\n'
        '$global.gavePKtoDiktat = true\n'
        '$global.soldPKtoDiktat = true\n'
        '$player.ethosMercenary++',
    ),
    'rdsmPlanetGetDataDistraction': (
        'DialogOptionSelected',
        '$option == rdsm_getAvoidCombat',
        'AddRemoveCommodity supplies -10',
    ),
    'salSMOLstory1': (
        'DialogOptionSelected',
        '$option == salSMOL_story1',
        'AddCommodity drugs 100',
    ),
    'tut_mainContactReturnCore': (
        'PickGreeting',
        '$tut_mainContact score:100\n$global.tutStage == GOT_AI_CORE',
        'ShowPersonVisual\n'
        'AddRemoveCommodity credits 8000 true\n'
        'AdjustRep $personFaction.id COOPERATIVE 3\n'
        'AdjustRepActivePerson COOPERATIVE 6\n'
        'AddRemoveCommodity gamma_core -1 true',
    ),
    'tut_mainGetDataWhatsInIt': (
        'DialogOptionSelected',
        '$option == tutCont2b',
        'AddRemoveCommodity credits 2000 true',
    ),
}

_CARGO_COMMANDS = frozenset(
    {'AddCommodity', 'RemoveCommodity', 'AddRemoveCommodity', 'AddRemoveAnyItem'}
)
CARGO_SHUTTLE_TRIGGER = 'KDSKShuttleCheck'
_CARGO_SHUTTLE_LEAVES = {
    'kdSKnowStartShuttle': ('!$market.alreadyOnShuttle', 'kantasDen_visit1'),
    'kdSKkeepTakingShuttle': ('$market.alreadyOnShuttle', 'kd_landing1'),
}
_CARGO_SPECIAL_ITEMS = {
    'drone_replicator': ('Combat Drone Replicator', 'GenericSpecialItemPlugin'),
    'dealmaker_holosuite': ('Dealmaker Holosuite', 'GenericSpecialItemPlugin'),
    'planetkiller': ('Planetkiller', 'BaseSpecialItemPlugin'),
}


def cargo_special_items_match(text: str) -> bool:
    """Do not assume a substituted special item plugin has the stock name path."""
    found = set()
    for row in csv.DictReader(io.StringIO(text, newline=None)):
        ident = row.get('id', '')
        if ident not in _CARGO_SPECIAL_ITEMS:
            continue
        name, plugin = _CARGO_SPECIAL_ITEMS[ident]
        if (
            ident in found
            or row.get('name') != name
            or row.get('plugin') != f'com.fs.starfarer.api.campaign.impl.items.{plugin}'
        ):
            return False
        found.add(ident)
    return found == _CARGO_SPECIAL_ITEMS.keys()


def body_command_family(line: str) -> str | None:
    command = line.strip(' \t')
    return next(
        (
            family
            for family, pattern in BODY_COMMAND_FAMILIES.items()
            if pattern.fullmatch(command)
        ),
        None,
    )


def independent_command(line: str) -> bool:
    command = line.strip(' \t')
    return (
        not command
        or command.startswith('#')
        or command.split()[0] in TEXT_INDEPENDENT
        or END_CONVERSATION_NO_DISPATCH.fullmatch(command) is not None
        or BEGIN_CONVERSATION_LITERAL.fullmatch(command) is not None
        or MEMORY_COMMAND.fullmatch(command) is not None
    )


def _body_command_is_independent(line: str) -> bool:
    return independent_command(line) or body_command_family(line) is not None


class RuleDispatchAudit:
    """Prove FireBest independence and gate the explicit RC9 FireAll batch."""

    def __init__(self, rows: dict[str, dict[str, str]]) -> None:
        self.rows = rows
        self.by_trigger: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in rows.values():
            self.by_trigger[row['trigger']].append(row)
        self.proven: set[str] = set()

    @cached_property
    def fire_all_stock_routes(self) -> bool:
        entry = self.rows.get('LKEbornanewVisitOption', {})
        initiator = self.rows.get('LKEbornanewShuttle5', {})
        intercept = self.by_trigger.get(FIRE_ALL_INTERCEPT, [])
        if (
            entry.get('trigger') != 'PopulateOptions'
            or '$market.id == mazalot' not in entry.get('conditions', '').split('\n')
            or 'BeginConversation bornanew'
            not in initiator.get('script', '').split('\n')
            or len(intercept) != 1
            or intercept[0]['id'] != _FIRE_ALL_INTERCEPT_ID
            or intercept[0]['conditions'] != _FIRE_ALL_INTERCEPT_CONDITIONS
            or intercept[0]['text'].strip()
        ):
            return False
        for trigger, size in FIRE_ALL_LEAVES.items():
            bucket = self.by_trigger.get(trigger, [])
            if len(bucket) != size:
                return False
            options = []
            for leaf in bucket:
                cond = (line.strip(' \t') for line in leaf['conditions'].split('\n'))
                layout = fire_all_option_layout(leaf['options'])
                if (
                    leaf['text'].strip()
                    or leaf['script'].strip()
                    or not layout
                    or any(not CONDITION.fullmatch(line) for line in cond if line)
                ):
                    return False
                options.extend(ident for ident, _ in layout)
            if len(options) != size or len(set(options)) != size:
                return False
        return _rule_layout_digest(self.rows) == _RC9_STOCK_RULE_LAYOUT

    def allows_fire_all_body(self, row: dict[str, str]) -> bool:
        ident = row['id']
        if not (trigger := FIRE_ALL_BODY_ROUTES.get(ident)):
            return False
        script = f'FireAll {trigger}'
        if ident == 'gaATGscavScanDialog':
            # The interceptor reads local.$menuState even when entity is separate.
            script = _SCAVENGER_MENU_WRITE + script
            if row['trigger'] != 'OpenCommLink':
                return False
        elif row['trigger'] != 'DialogOptionSelected':
            return False
        if ident == 'aiCores_turnInOptionSelPerseanKazeron' and (
            '$market.id == kazeron' not in row['conditions'].split('\n')
        ):
            return False
        return (
            row['script'] == script
            and not row['options'].strip()
            and self.rows.get(ident) == row
            and self.fire_all_stock_routes
        )

    @cached_property
    def bornanew_stock_routes(self) -> bool:
        return self.bornanew_route_shapes() and (
            _rule_layout_digest(self.rows) == _RC9_STOCK_RULE_LAYOUT
        )

    def bornanew_route_shapes(self) -> bool:
        """Check executable route shapes in stock or the localized overlay."""
        if len(self.by_trigger.get(BORNANEW_TRIGGER, ())) != 6546:
            return False
        for ident, (option, target) in BORNANEW_BODY_ROUTES.items():
            row = self.rows.get(ident, {})
            suffix = (
                '\n$global.bornanewWasShotBySedge'
                if ident.endswith('Inj')
                else '\n$global.bornanewBadBoy > 2'
                if ident.endswith('bb')
                else ''
            )
            if not (
                row.get('trigger') == BORNANEW_TRIGGER
                and row.get('conditions') == f'$option == {option}{suffix}'
                and row.get('script')
                == f'$option = {target} 0\nFireBest {BORNANEW_TRIGGER}'
                and not row.get('options', '').strip()
                and bornanew_literal_text(row.get('text', ''))
            ):
                return False
        for ident, (option, suffix, outputs) in _BORNANEW_LEAVES.items():
            row = self.rows.get(ident, {})
            if not (
                row.get('trigger') == BORNANEW_TRIGGER
                and row.get('conditions') == f'$option == {option}{suffix}'
                and not row.get('script', '').strip()
                and not row.get('text', '').strip()
                and fire_all_option_layout(row.get('options', ''))
                == [(f'bffi_arrestOppo{out}', '') for out in outputs]
            ):
                return False
        for ident, conditions in _BORNANEW_STONEWALL.items():
            row = self.rows.get(ident, {})
            if not (
                row.get('trigger') == BORNANEW_TRIGGER
                and row.get('conditions') == conditions
                and row.get('script') == 'unset $siyavongStonewall'
                and row.get('text', '').strip()
                and fire_all_option_layout(row.get('options', ''))
                == [('cutCommLinkNoText', '')]
            ):
                return False
        loan = self.rows.get(_BORNANEW_LOAN, {})
        injury = self.rows.get(_BORNANEW_INJURY, {})
        return (
            loan.get('trigger') == injury.get('trigger') == BORNANEW_TRIGGER
            and loan.get('conditions') == _BORNANEW_LOAN_CONDITIONS
            and injury.get('conditions') == _BORNANEW_INJURY_CONDITIONS
            and injury.get('script') == '$didInjuredTalk = true 0'
            and injury.get('text', '').strip() != ''
            and fire_all_option_layout(injury.get('options', ''))
            == [('bffi_idolTalkTrouble', '')]
        )

    def allows_bornanew_body(self, row: dict[str, str], localized: str) -> bool:
        return (
            row['id'] in BORNANEW_BODY_ROUTES
            and self.rows.get(row['id']) == row
            and bornanew_literal_text(localized)
            and self.bornanew_stock_routes
        )

    @cached_property
    def cargo_shuttle_bucket_matches(self) -> bool:
        bucket = self.by_trigger.get(CARGO_SHUTTLE_TRIGGER, [])
        if len(bucket) != len(_CARGO_SHUTTLE_LEAVES):
            return False
        return all(
            (leaf := self.rows.get(ident)) is not None
            and leaf['trigger'] == CARGO_SHUTTLE_TRIGGER
            and leaf['conditions'] == condition
            and not leaf['script']
            and not leaf['text']
            and fire_all_option_layout(leaf['options']) == [(option, '')]
            for ident, (condition, option) in _CARGO_SHUTTLE_LEAVES.items()
        )

    def cargo_body_commands(self, row: dict[str, str]) -> tuple[str, ...]:
        """Return the exact transaction commands for a reviewed root (body only)."""
        ident = row['id']
        if (
            self.rows.get(ident) != row
            or CARGO_BODY_RULES.get(ident)
            != (row['trigger'], row['conditions'], row['script'])
            or (
                ident == 'kdKPAudienceAcceptSel'
                and not self.cargo_shuttle_bucket_matches
            )
        ):
            return ()
        return tuple(
            line
            for line in row['script'].split('\n')
            if line.partition(' ')[0] in _CARGO_COMMANDS
        )

    def script_is_independent(
        self, script: str, active: frozenset[str] = frozenset()
    ) -> bool:
        for line in script.split('\n'):
            if _body_command_is_independent(line):
                continue
            match = STATIC_FIRE_BEST.fullmatch(line.strip(' \t'))
            # Do not let the explicit FireAll body approvals propagate here.
            # Other callers can reach FireAllIntercept with different scopes.
            if not match or not self.trigger_is_independent(match[1], active):
                return False
        return True

    def trigger_is_independent(self, trigger: str, active: frozenset[str]) -> bool:
        if trigger in active or len(active) >= 16:
            return False
        if trigger in self.proven:
            return True
        rows = self.by_trigger.get(trigger)
        if not rows:
            return False  # An absent target is not evidence of independent behavior.
        for row in rows:
            conditions = (ln.strip(' \t') for ln in row['conditions'].split('\n'))
            if any(
                not (line.startswith('#') or CONDITION.fullmatch(line))
                for line in conditions
                if line
            ) or not self.script_is_independent(row['script'], active | {trigger}):
                return False
        self.proven.add(trigger)
        return True

    def body_witnesses(self, row: dict[str, str]) -> Iterator[tuple[str, str, str]]:
        """Yield newly proven leaves of an independent script, with their owning row."""
        if not self.script_is_independent(row['script']):
            return
        pending = [row]
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current['id'] in visited:
                continue
            visited.add(current['id'])
            for line in current['script'].split('\n'):
                if family := body_command_family(line):
                    yield current['id'], family, line
                elif match := STATIC_FIRE_BEST.fullmatch(line.strip(' \t')):
                    pending.extend(self.by_trigger[match[1]])


def check_script_display(before: str, after: str) -> str | None:
    old, new = before.split('\n'), after.split('\n')
    if len(old) != len(new):
        return '脚本行数变化'
    for src, dst in zip(old, new, strict=True):
        if src == dst:
            if not independent_command(src):
                return '脚本含未确认命令或递归派发'
            continue
        original, localized = (
            ADD_TEXT_SMALL.fullmatch(src),
            ADD_TEXT_SMALL.fullmatch(dst),
        )
        if (
            not original
            or not localized
            or original['prefix'] != localized['prefix']
            or original['suffix'] != localized['suffix']
        ):
            return '脚本差异不限于 AddTextSmall 的首个显示参数'
        if error := check_display_markup(original['label'], localized['label']):
            return error
    return None


def script_witnesses(rule: str, before: str, after: str):
    """Return the changed command and label after the guard has approved the script."""
    if reason := check_script_display(before, after):
        raise ValueError(f'{rule}: {reason}')
    for old, new in zip(before.split('\n'), after.split('\n'), strict=True):
        if old != new:
            match = ADD_TEXT_SMALL.fullmatch(new)
            if match is None:
                raise ValueError(f'{rule}: 缺少 AddTextSmall 显示参数')
            yield rule, old, new, match['label']


def rule_rows(text: str) -> dict[str, dict[str, str]]:
    rows = csv.DictReader(io.StringIO(text, newline=None))
    result = {}
    for row in rows:
        name = row['id']
        if not name or name.startswith('#'):
            continue
        if name in result:
            raise ValueError(f'rules.csv 中的规则 ID 重复：{name}')
        result[name] = row
    return result


def check_display_markup(before: str, after: str) -> str | None:
    if Counter(VARIABLE.findall(before)) != Counter(VARIABLE.findall(after)):
        return '变量拼写或次数不同'
    if MARKUP.search(VARIABLE.sub('', before) + VARIABLE.sub('', after)):
        return '显示文本含控制标记、特殊引号或转义'
    return None


def check_options(before: str, after: str) -> str | None:
    old_lines, new_lines = before.split('\n'), after.split('\n')
    if len(old_lines) != len(new_lines):
        return '选项行数不同'
    for old, new in zip(old_lines, new_lines, strict=True):
        if not old.strip() or old.lstrip().startswith('#'):
            if old != new:
                return '选项内的注释或空行变化'
            continue
        original, localized = old.split(':'), new.split(':')
        # RC9 Rules 以冒号切分：ID:标签，或浮点优先级:ID:标签。额外字段挂起。
        parts = len(original)
        if (
            parts not in (2, 3)
            or len(localized) != parts
            or original[:-1] != localized[:-1]
            or not OPTION_ID.fullmatch(original[-2])
            or (parts == 3 and not PRIORITY.fullmatch(original[0]))
            or not original[-1].strip()
            or not localized[-1].strip()
        ):
            return '选项优先级、动作 ID 或字段结构不一致'
        if error := check_display_markup(original[-1], localized[-1]):
            return error
    return None


def rule_text_alternatives(text: str) -> list[str]:
    # RC9 Rules trims trailing ASCII whitespace, then splits on the literal LF/OR/LF.
    # Use the same split after line-ending normalization by the CSV parser.
    return text.rstrip(' \t\n\r\v\f').split('\nOR\n')


def check_rule_text(before: str, after: str) -> str | None:
    original, localized = map(rule_text_alternatives, (before, after))
    if len(original) != len(localized) or any(
        not branch.strip() or 'OR' in branch.split('\n')
        for branch in (*original, *localized)
    ):
        return '正文的 OR 备选数量或边界变化'
    for slot, (old, new) in enumerate(zip(original, localized, strict=True), start=1):
        if error := check_display_markup(old, new):
            return f'备选 {slot}: {error}' if len(original) > 1 else error
    return None


# RC9 CoreRuleTokenReplacementGeneratorImpl supplies both exact spellings.
# Repair only this finite family; never infer renamed/missing/mixed-case tokens.
PERSON_TOKEN_CASE = (
    ('$heOrShe', '$HeOrShe'),
    ('$hisOrHer', '$HisOrHer'),
    ('$playerSirOrMadam', '$PlayerSirOrMadam'),
)
# The repair has its own full-script fixture. Keep dispatch, variables in command
# arguments, custom handlers and any highlighting outside this proof.
PERSON_TOKEN_SCRIPT = re.compile(
    rf'(?:{MEMORY}[ \t]+=[ \t]+true(?:[ \t]+[01])?|{MEMORY}\+\+'
    rf'|RemoveOption[ \t]+{_LITERAL_ID}|SetShortcut[ \t]+{_LITERAL_ID}[ \t]+ESCAPE'
    rf'|ShowPersonVisual(?:[ \t]+true[ \t]+{_LITERAL_ID})?'
    r'|MakeOtherFleet(?:NonHostile|GoAway)[ \t]+true)\Z'
)
_OR_SEPARATOR = re.compile(r'((?:\r\n?|\n)OR(?:\r\n?|\n))')


def repair_person_token_case(source: str, localized: str, script: str) -> str | None:
    """Recover an unambiguous source variable spelling, leaving other bytes alone."""
    original = rule_text_alternatives(source)
    chunks = _OR_SEPARATOR.split(localized)
    if len(original) != len(chunks[::2]) or not all(
        not line or line.startswith('#') or PERSON_TOKEN_SCRIPT.fullmatch(line)
        for line in (raw.strip(' \t') for raw in script.split('\n'))
    ):
        return None
    for i, before in enumerate(original):
        after = chunks[2 * i]
        orig_counts, zh_counts = (Counter(VARIABLE.findall(t)) for t in (before, after))
        substitutions = {}
        for pair in PERSON_TOKEN_CASE:
            expected = [name for name in pair if orig_counts[name]]
            actual = [name for name in pair if zh_counts[name]]
            if (
                len(expected) == 1
                and sum(zh_counts[n] for n in actual) == orig_counts[expected[0]]
            ):
                substitutions.update(
                    (name, expected[0]) for name in actual if name != expected[0]
                )
        chunks[2 * i] = VARIABLE.sub(lambda m: substitutions.get(m[0], m[0]), after)
    corrected = ''.join(chunks)
    normalized = corrected.replace('\r\n', '\n').replace('\r', '\n')
    if corrected == localized or check_rule_text(source, normalized):
        return None
    return corrected


def guard_rule(
    source: dict[str, str],
    localized: dict[str, str],
    target: dict[str, str],
    column: str,
    dispatch: RuleDispatchAudit | None = None,
    *,
    cargo: bool = False,
    bornanew: bool = False,
) -> str | None:
    for field in ('trigger', 'conditions', 'script', 'text', 'options'):
        if source[field] != target[field]:
            return f'RC9 同规则的 {field} 变化'
    for field in ('trigger', 'conditions'):
        if source[field] != localized[field]:
            return f'旧译 {field} 与原规则不同'
    if column == 'options':
        return check_options(source[column], localized[column])
    if column == 'text':
        script = target['script']
        if script != localized['script']:
            # Verify every unchanged line and every AddTextSmall edit even when
            # the batch is only writing the body. Keep dispatch out of this path.
            independent = check_script_display(script, localized['script']) is None
        elif dispatch is not None:
            independent = dispatch.script_is_independent(script) or (
                len(rule_text_alternatives(source[column])) == 1
                and len(rule_text_alternatives(localized[column])) == 1
                and (
                    dispatch.allows_fire_all_body(target)
                    or (cargo and bool(dispatch.cargo_body_commands(target)))
                    or (
                        bornanew
                        and dispatch.allows_bornanew_body(target, localized[column])
                    )
                )
            )
        else:
            independent = all(
                _body_command_is_independent(line) for line in script.split('\n')
            )
        if not independent:
            return '正文关联脚本，需联合验证高亮和行为'
        return check_rule_text(source[column], localized[column])
    if column == 'script':
        return check_script_display(source[column], localized[column])
    return '不通用写入规则字段'
