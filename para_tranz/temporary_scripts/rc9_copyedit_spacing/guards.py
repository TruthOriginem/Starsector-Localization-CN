"""Lightweight manifest, intersection, and guards for B8 26 copyedit cells."""

from __future__ import annotations

import json
import re
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

EXACT_APPROVED = 'exact_approved'
HELD = 'held'

PARAGRAPH_SPLIT = 'paragraph_split'
TRAILING_NEWLINE_TRIMMED = 'trailing_newline_trimmed'
EMPHASIS_TERM_CAPITALIZATION = 'emphasis_term_capitalization'

HIGHLIGHT_COMMANDS = ('Highlight', 'SetTextHighlights', 'SetTextHighlightColors')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')
PENDING_RESOLUTION = {'status': 'pending', 'target': None, 'additional_targets': []}
BATCH_NAME = 'B8_pending_changed_text_whitespace_case'


@dataclass(frozen=True)
class CellSpec:
    index: int
    rule_id: str
    disposition: str
    change_kind: str
    reason: str

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$text'

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


SPECS: tuple[CellSpec, ...] = (
    CellSpec(
        index=1711,
        rule_id='lppJaspisBaird1',
        disposition=HELD,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将 "She sits back, cradling her teacup." 拆为独立段；'
            '但 RC8 旧译将 "I hold not your work for her against your character." '
            '误译为 "我觉得你为她干的活并不符合你的性格。"（语义反转），'
            '且漏译 "suitability for what is in my mind" 并缺失句末句号，'
            '不合格，保留 pending 待重译。'
        ),
    ),
    CellSpec(
        index=4993,
        rule_id='gaMeetingScholarship',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将 "The provost shakes her head..." 拆为独立段；'
            '无变量、无 OR、无高亮；FireAll GARequestMeeting5extras '
            '仅含 3 条纯选项规则；旧译语义忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=5081,
        rule_id='gaKAArroyoProvostSel2',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将开场叙述与引号对话分段；无变量、无 OR、无高亮；'
            'Call $global.gaKA_ref updateStage（GAKallichore）仅推进阶段；'
            '既有中文选项 cutCommLinkNoText 保留不变；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=6601,
        rule_id='gaATGcontactYaribayStart',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 将后半句问话独立成段，并在条件新增 score:1000（已位于基底）；'
            'ShowPersonVisual 与 FireAll gaATGcontactYaribayStartOpts（2 条纯选项规则）'
            '无正文或高亮耦合；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=6630,
        rule_id='gaATGcontactYaribayA3',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将动作叙述与引语分段；无变量、无 OR、无高亮；'
            'FireAll GAATGcontactYaribayHub 仅含 4 条纯选项规则；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=6631,
        rule_id='gaATGcontactYaribayA4',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将动作叙述与引语分段；无变量、无 OR、无高亮；'
            'AdjustRepPerson 与 FireAll GAATGcontactYaribayHub 无正文耦合；'
            '旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=8337,
        rule_id='soeDuelPrepLeaveDatingSim',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将首句对话与后文动作分段；无变量、无 OR、无高亮；'
            'AdjustRepPerson 与布尔赋值无正文耦合，'
            '既有选项 soe_duelPrepLeaveEnd 保持不变；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=9581,
        rule_id='raoNerieneConvOut3',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将 "He looks away." 独立成段并去除 script 首行空行；'
            'FireBest DialogOptionSelected 派发至已入库且无高亮的 '
            'raoNerieneConvOutPitchCheckA/B；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=9585,
        rule_id='raoAskDiktatMerc2',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将第二句问话独立成段；FireAll MostLuddicEthosRefresh 仅做内存重置；'
            '既有选项 rao_askDiktatMerc3 保持不变；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=9713,
        rule_id='kdSKConvoStart',
        disposition=EXACT_APPROVED,
        change_kind=TRAILING_NEWLINE_TRIMMED,
        reason=(
            'RC9 仅在末尾追加两个换行，Rules 加载期 replaceAll("\\\\s+$", "") '
            '会完整裁去，运行期正文与 RC8 完全等价；BeginConversation '
            'POST:stationCommander 与 FireBest kdKanta_openComms 下游 6 条规则'
            '已入库且无高亮耦合；原样复用旧译。'
        ),
    ),
    CellSpec(
        index=9767,
        rule_id='kdLandingDeniedTransponder',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 将末句 "They smile crookedly." 独立成段并补全选项（另一批次）；'
            '脚本为 EndConversation DO_NOT_FIRE 与 ShowDefaultVisual，无正文耦合，'
            '与兄弟规则 kdLandingDenied 同源表述一致；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=9769,
        rule_id='kdLandingDeniedStopMe',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将动作叙述独立成段；脚本仅 RemoveOption kd_landingDeniedStopMe；'
            '无变量、无 OR、无高亮；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=9786,
        rule_id='kdKantaFirstIntro4stand',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将喊话与后文叙述分段；脚本仅 AdjustRepActivePerson COOPERATIVE 5；'
            '既有中文选项 kd_kantaIntro5 保持不变；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=9869,
        rule_id='RHannanMsgFollowupHub',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将开场动作与引语分段并新增 $followedUpOnAnyMessage = true 0'
            '（已位于基底）；FireAll RHannanMsgFollowHub 仅含 7 条纯选项规则；'
            '旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10626,
        rule_id='sdtuHyderOfficerSmuggling',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将 "Disgust fully enters..." 独立成段；'
            'FireBest 仅派发至无正文的 sdtuHyderTalk1Responses；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10631,
        rule_id='sdtuHyderTalk1DServeHeg',
        disposition=HELD,
        change_kind=PARAGRAPH_SPLIT,
        reason='sdtu_hyderTalk1ServeHeg 未见选项发布者；强制派发不能证明入口可达。',
    ),
    CellSpec(
        index=10632,
        rule_id='sdtuHyderTalk1DontApprove',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将末句 "She pauses, seething." 独立成段；'
            'FireBest 仅接已入库的 sdtuHyderTalk1Results；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10698,
        rule_id='sdtuHyderTalk3Start2',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将问句 "What is it, captain." 独立成段；'
            'FireBest SDTUHyderTalk3judgment 与 FireAll SDTUHyderTalk3Options '
            '下游正文均已入库且无高亮耦合；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10733,
        rule_id='sdtuHyderTalkBossPromotionB',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将 "She looks conflicted." 独立成段；'
            'FireAll SDTUHyderTalkBossPromotionOpts 下游唯一正文已入库且无高亮耦合；'
            '旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10815,
        rule_id='sdtuPostHyderUsefulnessCheckA',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将首句对话与 Macario 动作叙述分段；'
            '脚本仅 AdjustRepPerson macario VENGEFUL -1；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10821,
        rule_id='sdtuPostHyderMission2a',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将神态叙述与引语分段；'
            'Call $global.sdtu_ref updateStage（TheUsurpers）仅推进阶段，'
            'FireBest 接已入库且无高亮的 sdtuMacarioPostHyderEnd；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10822,
        rule_id='sdtuPostHyderMission2b',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将神态叙述与首句引语分段；脚本与 2a 同构且无高亮耦合；'
            '旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10823,
        rule_id='sdtuPostHyderMission2c',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将首句感叹与次句引语分段；'
            '脚本仅 RemoveOption sdtu_postHyderMission2c；旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=10831,
        rule_id='sdtuUmbraRaidStart',
        disposition=HELD,
        change_kind=EMPHASIS_TERM_CAPITALIZATION,
        reason=(
            'RC9 将 ARC/Anti-affiliated 改写为 ARC/ANTI-affiliated'
            '（Askonia 危机专名/强调大写），非普通排版空白；且 RC8 旧译 '
            '"在 Umbra 的革命者委员会和狮心卫队内部" '
            '整段漏译了 "/Anti-affiliated insurrectionists"，保留 pending 待重译。'
        ),
    ),
    CellSpec(
        index=10851,
        rule_id='sdtuUmbraAskAgentQM2',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将问句与神态叙述分段；脚本为空，既有 3 个中文选项保持不变；'
            '旧译忠实，原样复用。'
        ),
    ),
    CellSpec(
        index=11385,
        rule_id='kpAudience1StoleZal2',
        disposition=EXACT_APPROVED,
        change_kind=PARAGRAPH_SPLIT,
        reason=(
            'RC9 仅将首段描述与末句分段并更新脚本状态与继续选项'
            '（kpAudienceStart，均已在基底对齐）；'
            '无变量、无 OR、无高亮；旧译忠实，原样复用。'
        ),
    ),
)

APPROVED_SPECS: tuple[CellSpec, ...] = tuple(s for s in SPECS if s.disposition != HELD)
HELD_SPECS: tuple[CellSpec, ...] = tuple(s for s in SPECS if s.disposition == HELD)
TARGET_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in APPROVED_SPECS)
HELD_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in HELD_SPECS)
ALL_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in SPECS)
EXPECTED_SITES: tuple[tuple[str, str], ...] = tuple(
    (s.rule_id, 'text') for s in APPROVED_SPECS
)

# Exact RC9 stock controls for all 26 target rules.
RULE_CONTROLS: dict[str, dict[str, str]] = {
    'lppJaspisBaird1': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == lpp_jaspisRemindBaird',
        'script': '$askedJaspis++ 0\n$askedBaird = true 0\nFireAll LPPEndingJaspisHub',
        'options': '',
    },
    'gaMeetingScholarship': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaMeetingScholarship',
        'script': '$player.askedScholarship = true 0\nFireAll GARequestMeeting5extras',
        'options': '',
    },
    'gaKAArroyoProvostSel2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaKA_arroyoProvost2',
        'script': (
            '$toldToVisitChalet = true\n'
            '$global.gaKA_visitArroyo = true\n'
            'Call $global.gaKA_ref updateStage'
        ),
        'options': 'cutCommLinkNoText:Continue',
    },
    'gaATGcontactYaribayStart': {
        'trigger': 'PickGreeting',
        'conditions': (
            '$id == horus_yaribay score:1000\n'
            '$global.gaATG_goTalkToYaribay score:1000\n'
            '!$player.gotYaribayCredentials score:1000'
        ),
        'script': 'ShowPersonVisual\nFireAll gaATGcontactYaribayStartOpts',
        'options': '',
    },
    'gaATGcontactYaribayA3': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaATG_contactYaribayA3',
        'script': 'FireAll GAATGcontactYaribayHub',
        'options': '',
    },
    'gaATGcontactYaribayA4': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaATG_contactYaribayA4',
        'script': (
            'AdjustRepPerson horus_yaribay INHOSPITABLE -2\n'
            'FireAll GAATGcontactYaribayHub'
        ),
        'options': '',
    },
    'soeDuelPrepLeaveDatingSim': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == soe_duelPrepLeaveDatingSim',
        'script': (
            'AdjustRepPerson neriene_rao FRIENDLY 1\n'
            '$player.soe_wasNiceToNeriene = true'
        ),
        'options': 'soe_duelPrepLeaveEnd:Leave',
    },
    'raoNerieneConvOut3': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == rao_nerieneConvOut4',
        'script': (
            '$option = rao_nerieneConvOutPitchCheck 0\nFireBest DialogOptionSelected'
        ),
        'options': '',
    },
    'raoAskDiktatMerc2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == rao_askDiktatMerc2',
        'script': 'FireAll MostLuddicEthosRefresh\n$askedAboutDiktatMerc = true',
        'options': (
            'rao_askDiktatMerc3:"I think they were working for you. '
            'And under orders not to say so."'
        ),
    },
    'kdSKConvoStart': {
        'trigger': 'KDSKConvoStart',
        'conditions': '',
        'script': (
            'BeginConversation POST:stationCommander\n'
            '$option = kdKanta_openComms 0\n'
            'FireBest DialogOptionSelected\n'
            '$kpBribeAmount = 10,000 0'
        ),
        'options': '',
    },
    'kdLandingDeniedTransponder': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == kd_landing1\n'
            '!$market.gaATG_talkToKanta\n'
            '$player.numColonies == 0\n'
            '$player.transponderOn\n'
            'RepLTE pirates INHOSPITABLE'
        ),
        'script': 'EndConversation DO_NOT_FIRE\nShowDefaultVisual',
        'options': (
            'kd_landingDeniedMust:"I really must speak with Kanta."\n'
            'kd_landingDeniedStopMe:"Are you going to stop me?"\n'
            "kd_landingDeniedOtherOptions:See what else can be bought on Kanta's Den"
        ),
    },
    'kdLandingDeniedStopMe': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == kd_landingDeniedStopMe',
        'script': 'RemoveOption kd_landingDeniedStopMe',
        'options': '',
    },
    'kdKantaFirstIntro4stand': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == kd_kantaIntro4stand',
        'script': 'AdjustRepActivePerson COOPERATIVE 5',
        'options': 'kd_kantaIntro5:Continue',
    },
    'RHannanMsgFollowupHub': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == RHannan_msgFollowup',
        'script': '$followedUpOnAnyMessage = true 0\nFireAll RHannanMsgFollowHub',
        'options': '',
    },
    'sdtuHyderOfficerSmuggling': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_hyderOfficerSmuggling',
        'script': (
            '$option = sdtu_hyderTalk1Responses 0\n'
            'FireBest DialogOptionSelected\n'
            '$global.sdtu_HyderSaidMacarioOpsTreason = true'
        ),
        'options': '',
    },
    'sdtuHyderTalk1DServeHeg': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_hyderTalk1ServeHeg',
        'script': '$option = sdtu_hyderTalk1Results 0\nFireBest DialogOptionSelected',
        'options': '',
    },
    'sdtuHyderTalk1DontApprove': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_hyderTalk1DontApprove',
        'script': '$option = sdtu_hyderTalk1Results 0\nFireBest DialogOptionSelected',
        'options': '',
    },
    'sdtuHyderTalk3Start2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_hyderTalk3start2',
        'script': 'FireBest SDTUHyderTalk3judgment\nFireAll SDTUHyderTalk3Options',
        'options': '',
    },
    'sdtuHyderTalkBossPromotionB': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_hyderTalk3BossPromotion\n!$saidAndrada',
        'script': '$saidPromotion = true 0\nFireAll SDTUHyderTalkBossPromotionOpts',
        'options': '',
    },
    'sdtuPostHyderUsefulnessCheckA': {
        'trigger': 'SDTUPostHyderUsefulnessCheck',
        'conditions': '$saidStuff <= 1',
        'script': 'AdjustRepPerson macario VENGEFUL -1',
        'options': '',
    },
    'sdtuPostHyderMission2a': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_postHyderMission2a',
        'script': (
            '$global.sdtu_extractAgent = true\n'
            'Call $global.sdtu_ref updateStage\n'
            '$option = sdtu_macarioPostHyderEnd 0\n'
            'FireBest DialogOptionSelected'
        ),
        'options': 'sdtu_macarioPostHyderEnd:End',
    },
    'sdtuPostHyderMission2b': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_postHyderMission2b',
        'script': (
            '$global.sdtu_extractAgent = true\n'
            'Call $global.sdtu_ref updateStage\n'
            '$option = sdtu_macarioPostHyderEnd 0\n'
            'FireBest DialogOptionSelected'
        ),
        'options': '',
    },
    'sdtuPostHyderMission2c': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_postHyderMission2c',
        'script': 'RemoveOption sdtu_postHyderMission2c',
        'options': '',
    },
    'sdtuUmbraRaidStart': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_umbraRaidStart',
        'script': (
            '$raidDifficulty = $sdtu_extractAgentRaidDifficulty 0\n'
            '$raidGoBackTrigger = PopulateOptions 0\n'
            '$raidContinueTrigger = SDTUUmbraRaidFinishedB 0\n'
            'AddRaidObjective genericIcon "Capture the Lion\'s Guard double agent" '
            'HIGH 3000 SDTUUmbraRaidFinishedA true\n'
            '$raidRestrictToTrigger = SDTUUmbraRaidFinishedA 0\n'
            'ShowImageVisual raid_prepare'
        ),
        'options': 'mktRaidNonMarket:Continue',
    },
    'sdtuUmbraAskAgentQM2': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == sdtu_umbraAskAgent\n$id == imoinu_kato\n$player.helpedUmbraARC'
        ),
        'script': '',
        'options': (
            'sdtu_umbraImoinuAgent2:Explain the true situation\n'
            'sdtu_umbraTrickVIP:Explain as if they were a triple-agent (lie)\n'
            'sdtu_umbraAskAgentBack:"Um, never mind actually."'
        ),
    },
    'kpAudience1StoleZal2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == kp_stoleZal2',
        'script': (
            '$didZalResponse = true\n'
            '$assumeGift = true 0\n'
            '$presumedVisitPurpose = true 0\n'
            '$global.kantaPettyRevenge++'
        ),
        'options': 'kpAudienceStart:Continue',
    },
}

WITNESS_NEIGHBOR_CONTROLS: dict[str, dict[str, str]] = {
    'convEndNoText': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == cutCommLinkNoText',
        'script': 'ShowDefaultVisual\nEndConversation NO_CONTINUE',
    },
    'kdKantaGreetingRouteFirstTime': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == kdKanta_openComms\n!$player.metKDSK',
        'script': '$player.metKDSK = true\nFireAll KDStationKingOptions',
    },
    'kdLandingDenied': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == kd_landing1\n'
            '!$market.gaATG_talkToKanta\n'
            '$player.numColonies == 0'
        ),
        'script': 'EndConversation DO_NOT_FIRE\nShowDefaultVisual',
    },
    'RHannanMsgFollowupDoYouEven': {
        'trigger': 'RHannanMsgFollowHub',
        'conditions': '!$askedDoYouEvenReadYourMessages\n$followedUpOnAnyMessage',
        'script': '',
    },
    'sdtuHyderTalk1Responses': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_hyderTalk1Responses',
        'script': '',
    },
    'sdtuHyderTalk1Results': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_hyderTalk1Results',
        'script': '',
    },
    'sdtuMacarioPostHyderEnd': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == sdtu_macarioPostHyderEnd',
        'script': 'unset $global.sdtu_reportToMacario1',
    },
    'kpAudienceStart': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == kpAudienceStart',
        'script': '$kpNumGifts = 0\nFireAll KPFindGifts',
    },
}

REQUIRED_JAR_CLASSES = (
    'com/fs/starfarer/api/impl/campaign/missions/academy/GAKallichore.class',
    'com/fs/starfarer/api/impl/campaign/missions/askonia/TheUsurpers.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/BeginConversation.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/Call.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/EndConversation.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/RemoveOption.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/ShowDefaultVisual.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/ShowImageVisual.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/ShowPersonVisual.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/salvage/AddRaidObjective.class',
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def _has_highlight_command(script: str) -> bool:
    for raw in script.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.split()[0] in HIGHLIGHT_COMMANDS:
            return True
    return False


def _verify_text_change_kind(spec: CellSpec, orig_text: str, stock_text: str) -> None:
    require(orig_text != stock_text, f'{spec.rule_id}: 预期 RC8 与 RC9 正文存在差异')
    require(
        not NON_UTF8_ESCAPE_RE.search(orig_text)
        and not NON_UTF8_ESCAPE_RE.search(stock_text),
        f'{spec.rule_id}: 原文含意外非 UTF-8 字节',
    )
    require(
        not VARIABLE.findall(orig_text) and not VARIABLE.findall(stock_text),
        f'{spec.rule_id}: 不应出现变量变化',
    )
    require(
        len(rule_text_alternatives(orig_text)) == 1
        and len(rule_text_alternatives(stock_text)) == 1,
        f'{spec.rule_id}: 不应含 OR 随机备选',
    )
    if spec.change_kind == PARAGRAPH_SPLIT:
        # Exactly one ASCII space replaced by '\n\n'.
        prefix = 0
        limit = min(len(orig_text), len(stock_text))
        while prefix < limit and orig_text[prefix] == stock_text[prefix]:
            prefix += 1
        suffix_orig = len(orig_text)
        suffix_stock = len(stock_text)
        while (
            suffix_orig > prefix
            and suffix_stock > prefix
            and orig_text[suffix_orig - 1] == stock_text[suffix_stock - 1]
        ):
            suffix_orig -= 1
            suffix_stock -= 1
        require(
            orig_text[prefix:suffix_orig] == ' '
            and stock_text[prefix:suffix_stock] == '\n\n',
            f'{spec.rule_id}: 非单一空格->双换行分段改动',
        )
    elif spec.change_kind == TRAILING_NEWLINE_TRIMMED:
        require(
            stock_text == orig_text + '\n\n'
            and stock_text.rstrip(' \t\n\r\v\f') == orig_text,
            f'{spec.rule_id}: 非末尾双换行裁切改动',
        )
    elif spec.change_kind == EMPHASIS_TERM_CAPITALIZATION:
        require(
            orig_text.replace('ARC/Anti-affiliated', 'ARC/ANTI-affiliated')
            == stock_text,
            f'{spec.rule_id}: 非预期 Anti->ANTI 强调/专名改写',
        )
    else:
        raise ReviewRequired(f'{spec.rule_id}: 未知改动类别 {spec.change_kind}')


def intersect_with_audit(
    *,
    batch_candidates_path: Path,
    base_audit_dir: Path,
    base_receipts: set[Key],
) -> list[CellSpec]:
    """Intersect B8_pending_changed_text_whitespace_case with current audit pending."""
    batch_data = json.loads(batch_candidates_path.read_text(encoding='utf-8'))
    require(BATCH_NAME in batch_data, f'缺少批次：{BATCH_NAME}')
    items = batch_data[BATCH_NAME]['items']
    require(
        len(items) == len(SPECS),
        f'{BATCH_NAME} 条目数偏离 {len(SPECS)}：{len(items)}',
    )

    mapped_path = base_audit_dir / 'mapped-dispositions.json'
    require(mapped_path.is_file(), f'找不到当前审计：{mapped_path}')
    mapped_list = json.loads(mapped_path.read_text(encoding='utf-8'))
    mapped_by_key = {(d['kind'], d['path'], d['key']): d for d in mapped_list}

    ordered_specs = {s.key_str: s for s in SPECS}
    intersected: list[CellSpec] = []
    for item in items:
        key_str = item['key']
        require(key_str in ordered_specs, f'未知 B8 键：{key_str}')
        spec = ordered_specs[key_str]
        require(int(item['index']) == spec.index, f'{key_str}: 索引偏离 {spec.index}')
        canon = spec.canonical_key
        require(canon not in base_receipts, f'{key_str}: 基底回执已占用')
        aud = mapped_by_key.get(canon)
        require(aud is not None, f'{key_str}: 当前审计缺失')
        assert aud is not None
        require(
            aud.get('status') == 'changed_source'
            and aud.get('resolution') == PENDING_RESOLUTION,
            f'{key_str}: 当前审计非 pending/changed_source：{aud.get("resolution")}',
        )
        intersected.append(spec)
    return intersected


def compute_translation(
    spec: CellSpec,
    stock_text: str,
    loc_text: str,
) -> str:
    """Validate and return canonical old translation only for safe approved cells."""
    require(
        spec.disposition != HELD,
        f'{spec.rule_id}: 留审项不得生成写入译文（{spec.reason}）',
    )
    require(spec.disposition == EXACT_APPROVED, f'{spec.rule_id}: 未知处置')
    err = check_rule_text(stock_text, loc_text)
    require(err is None, f'{spec.rule_id}: 严格正文守卫未通过：{err}')
    require(
        not NON_UTF8_ESCAPE_RE.search(loc_text),
        f'{spec.rule_id}: 旧译含非法非 UTF-8 字节',
    )
    require(
        not VARIABLE.findall(loc_text),
        f'{spec.rule_id}: 旧译不应出现未预期变量',
    )
    require(
        normalize(loc_text) != normalize(stock_text),
        f'{spec.rule_id}: 译文不能与原文相同',
    )
    return loc_text


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> None:
    """Verify RC8 original/localization, RC9 stock controls, and text diff kinds."""
    for spec in SPECS:
        rid = spec.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'{rid}: 缺少 RC8 原文、RC8 旧译或 RC9 原版行',
        )
        orig_row = original[rid]
        loc_row = localization[rid]
        stock_row = stock[rid]

        expected_ctrl = RULE_CONTROLS[rid]
        for field, expected_val in expected_ctrl.items():
            require(
                stock_row.get(field) == expected_val,
                f'RC9 原版 {rid}.{field} 控制偏离预期见证',
            )
        require(
            not _has_highlight_command(stock_row.get('script', '')),
            f'{rid}.script 不得含正文高亮命令',
        )
        require(
            orig_row.get('trigger') == stock_row.get('trigger'),
            f'{rid}.trigger 在 RC8 与 RC9 原版间发生变化',
        )
        if rid == 'kpAudience1StoleZal2':
            require(
                orig_row.get('notes') == ''
                and stock_row.get('notes') == '# goes straight to gift-giving for KP',
                f'{rid}.notes 见证偏离预期',
            )
        else:
            require(
                orig_row.get('notes') == stock_row.get('notes'),
                f'{rid}.notes 在 RC8 与 RC9 原版间发生变化',
            )
        require(
            orig_row.get('trigger') == loc_row.get('trigger')
            and orig_row.get('conditions') == loc_row.get('conditions'),
            f'{rid}: RC8 旧译行触发器或条件与原文不一致',
        )

        # Verify expected RC8->RC9 non-text evolutions vs exact equality.
        if rid == 'gaATGcontactYaribayStart':
            require(
                orig_row.get('conditions') == '$id == horus_yaribay\n'
                '$global.gaATG_goTalkToYaribay score:1000\n'
                '!$player.gotYaribayCredentials score:1000',
                f'{rid}: RC8 条件偏离预期',
            )
        else:
            require(
                orig_row.get('conditions') == stock_row.get('conditions'),
                f'{rid}.conditions 在 RC8 与 RC9 原版间发生变化',
            )

        if rid == 'raoNerieneConvOut3':
            require(
                orig_row.get('script') == '\n' + stock_row.get('script', ''),
                f'{rid}: RC8 脚本首行空行见证偏离预期',
            )
        elif rid == 'RHannanMsgFollowupHub':
            require(
                orig_row.get('script') == 'FireAll RHannanMsgFollowHub',
                f'{rid}: RC8 脚本见证偏离预期',
            )
        elif rid == 'kpAudience1StoleZal2':
            require(
                orig_row.get('script') == '$didZalResponse = true',
                f'{rid}: RC8 脚本见证偏离预期',
            )
        else:
            require(
                orig_row.get('script') == stock_row.get('script'),
                f'{rid}.script 在 RC8 与 RC9 原版间发生变化',
            )

        if rid == 'kdLandingDeniedTransponder':
            require(orig_row.get('options') == '', f'{rid}: RC8 选项应为空')
        elif rid == 'kpAudience1StoleZal2':
            require(
                orig_row.get('options') == 'kpAudience2:Continue',
                f'{rid}: RC8 选项见证偏离预期',
            )
        else:
            require(
                orig_row.get('options') == stock_row.get('options'),
                f'{rid}.options 在 RC8 与 RC9 原版间发生变化',
            )

        _verify_text_change_kind(
            spec, orig_row.get('text', ''), stock_row.get('text', '')
        )

        if rid == 'lppJaspisBaird1':
            require(
                '不符合你的性格' in loc_row.get('text', '')
                and '印证我的想法"' in loc_row.get('text', ''),
                'lppJaspisBaird1 误译见证偏离预期',
            )
        elif rid == 'sdtuUmbraRaidStart':
            require(
                'Umbra 的革命者委员会和狮心卫队' in loc_row.get('text', ''),
                'sdtuUmbraRaidStart 漏译见证偏离预期',
            )

    for rid, expected_ctrl in WITNESS_NEIGHBOR_CONTROLS.items():
        row = stock.get(rid)
        require(row is not None, f'RC9 原版缺少控制见证规则：{rid}')
        assert row is not None
        for field, expected_val in expected_ctrl.items():
            require(
                row.get(field) == expected_val,
                f'RC9 原版控制见证 {rid}.{field} 与预期不符',
            )

    if core_dir is not None:
        api_jar = core_dir / 'starfarer.api.jar'
        if api_jar.is_file():
            with zipfile.ZipFile(api_jar, 'r') as zf:
                names = set(zf.namelist())
                for cls in REQUIRED_JAR_CLASSES:
                    require(cls in names, f'RC9 starfarer.api.jar 缺少类：{cls}')


def approvals(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> list[Approval]:
    """Verify legacy/stock witnesses and build the 23 approved Approval records."""
    verify_legacy_sources(original, localization, stock, core_dir=core_dir)
    items: list[Approval] = []
    for spec in APPROVED_SPECS:
        stock_row = stock[spec.rule_id]
        loc_row = localization[spec.rule_id]
        translation = compute_translation(spec, stock_row['text'], loc_row['text'])
        items.append(
            Approval(
                key=spec.key_str,
                rule_id=spec.rule_id,
                source=stock_row['text'],
                translation=translation,
            )
        )
    return items


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    original: Mapping[str, Mapping[str, str]] | None = None,
    localization: Mapping[str, Mapping[str, str]] | None = None,
    base_overlay: Mapping[str, Mapping[str, str]] | None = None,
) -> None:
    """Lightweight guard for all 26 inventory records, 3 held items, and 23 writes."""
    for rows in (stock, overlay):
        require(
            not any(
                'sdtu_hyderTalk1ServeHeg' in row.get(field, '')
                for row in rows.values()
                for field in ('options', 'script')
            ),
            '发现 sdtu_hyderTalk1ServeHeg 发布者，需要复核 #10631',
        )
    ordered_keys = list(inventory)
    for spec in SPECS:
        key = spec.canonical_key
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} 与预期键 {spec.key_str} 不符',
        )
        entry = inventory.get(key)
        require(
            entry is not None and entry.status == 'changed_source',
            f'#{spec.index} {spec.key_str}: 盘点记录缺失或状态非 changed_source',
        )
        assert entry is not None
        stock_row = stock.get(spec.rule_id)
        require(stock_row is not None, f'RC9 原版缺少规则：{spec.rule_id}')
        assert stock_row is not None
        require(
            normalize(entry.target or '') == normalize(stock_row['text']),
            f'#{spec.index} {spec.key_str}: 盘点目标与 RC9 原版规范化正文不符',
        )
        if original is not None:
            orig_row = original.get(spec.rule_id)
            require(orig_row is not None, f'RC8 原文缺少规则：{spec.rule_id}')
            assert orig_row is not None
            require(
                normalize(entry.source) == normalize(orig_row['text']),
                f'#{spec.index} {spec.key_str}: 盘点原文与 original/ 不符',
            )
            _verify_text_change_kind(spec, orig_row['text'], stock_row['text'])
        if localization is not None:
            loc_row = localization.get(spec.rule_id)
            require(loc_row is not None, f'RC8 旧译缺少规则：{spec.rule_id}')
            assert loc_row is not None
            require(
                normalize(entry.translation) == normalize(loc_row['text']),
                f'#{spec.index} {spec.key_str}: 盘点旧译与 localization/ 不符',
            )

    for spec in HELD_SPECS:
        key = spec.canonical_key
        require(
            key not in receipts,
            f'#{spec.index} {spec.key_str} 不得写入回执：{spec.reason}',
        )
        s_row = stock[spec.rule_id]
        o_row = overlay.get(spec.rule_id)
        require(o_row is not None, f'覆盖层缺少留审规则：{spec.rule_id}')
        assert o_row is not None
        expected_script = s_row.get('script')
        raid_key = ('csv', RULES, 'rules.csv#sdtuUmbraRaidStart$script')
        if spec.index == 10831 and raid_key in receipts:
            from para_tranz.temporary_scripts.rc9_raid_objective_scripts.guards import (
                load_manifest as load_raids,
            )

            raid = next(e for e in load_raids().approved if e.index == 10830)
            require(
                raid.source == expected_script
                and raid_key in inventory
                and inventory[raid_key].translation == raid.translation,
                '双面特工突袭目标或回执来源变化',
            )
            expected_script = raid.translation
        require(
            o_row.get('text') == s_row.get('text')
            and o_row.get('script') == expected_script
            and o_row.get('trigger') == s_row.get('trigger')
            and o_row.get('conditions') == s_row.get('conditions'),
            f'{spec.rule_id}: 留审规则正文或控制字段必须保持 RC9 原版不变',
        )

    present = set(TARGET_KEYS) & receipts
    require(
        len(present) in (0, len(TARGET_KEYS)),
        f'23 格已核定正文回执必须同时存在或同时留空，实际：{sorted(present)}',
    )
    if not present:
        for spec in APPROVED_SPECS:
            o_row = overlay.get(spec.rule_id)
            require(
                o_row is not None and o_row.get('text') == stock[spec.rule_id]['text'],
                f'{spec.rule_id}: 未持回执时正文必须保持 RC9 原版',
            )
        return

    for spec in APPROVED_SPECS:
        entry = inventory[spec.canonical_key]
        s_row = stock[spec.rule_id]
        o_row = overlay.get(spec.rule_id)
        require(o_row is not None, f'覆盖层缺少规则：{spec.rule_id}')
        assert o_row is not None
        for ctrl in ('trigger', 'conditions', 'script'):
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'{spec.rule_id}.{ctrl}: 覆盖层控制字段偏离 RC9 原版',
            )
        require(
            not _has_highlight_command(s_row.get('script', '')),
            f'{spec.rule_id}: 脚本含高亮命令',
        )
        if base_overlay is not None:
            b_row = base_overlay.get(spec.rule_id)
            require(b_row is not None, f'基底缺少规则：{spec.rule_id}')
            assert b_row is not None
            require(
                o_row.get('options') == b_row.get('options')
                and o_row.get('notes') == b_row.get('notes'),
                f'{spec.rule_id}: 不得改动 options 或 notes',
            )
        loc_text = (
            localization[spec.rule_id]['text']
            if localization is not None
            else normalize(entry.translation)
        )
        expected_text = compute_translation(spec, s_row['text'], loc_text)
        require(
            o_row.get('text') == expected_text,
            f'{spec.rule_id}: 覆盖层正文偏离已批准旧译',
        )
