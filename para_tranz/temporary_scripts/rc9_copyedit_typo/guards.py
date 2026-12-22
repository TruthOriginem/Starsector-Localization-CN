"""Manifest, guards, and shared audit hook for 52 tiny_typo candidates."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)

Key = tuple[str, str, str]

APPROVED = 'approved'
HELD = 'held'
CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')


@dataclass(frozen=True)
class TypoSpec:
    index: int
    rule_id: str
    disposition: str
    category: str
    reason: str

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$text'

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


SPECS: tuple[TypoSpec, ...] = (
    TypoSpec(
        index=500,
        rule_id='abyssalLight_maxSensorsSel',
        disposition=HELD,
        category='semantic_fact_changed',
        reason=(
            'RC9 将 "shield bubble an unsteady amber" 改为 '
            '"drive bubble an unsteady amber"，旧译仍写“护盾泡”，'
            '与新原文“驱动泡”事实冲突，且脚本含 DwellerCMD largeFleet；留审改译。'
        ),
    ),
    TypoSpec(
        index=582,
        rule_id='abyssalPlanetoidMiningOp2',
        disposition=APPROVED,
        category='punctuation_hyphen_spacing',
        reason=(
            'RC9 仅将 "nothing- no" 规范为空格连字符 "nothing - no"；'
            '变量 $playerSirOrMadam 一致，下游触发均为独立状态/选项规则，'
            '无高亮耦合，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=741,
        rule_id='StrandedInDeepSpace2',
        disposition=HELD,
        category='dirty_brace_and_highlight',
        reason=(
            '旧译含孤立右花括号 "}"（"横轴跳跃}"），未通过显示标记守卫，'
            '且脚本含 SetTextHighlights "Transverse Jump" 与中文译文不匹配；'
            '留审清理 "}" 并联合核对高亮。'
        ),
    ),
    TypoSpec(
        index=773,
        rule_id='gh_activateSel',
        disposition=APPROVED,
        category='grammar_typo_fix',
        reason=(
            'RC9 仅修正主谓一致 "sensors reports" -> "sensors report"；'
            '变量 $shipOrFleet 一致，GateHaulerCMD 仅扣料并激活任务情报，'
            '无高亮耦合，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=777,
        rule_id='gateHaulerStart4',
        disposition=APPROVED,
        category='hyphenation_only',
        reason=(
            'RC9 仅将 "normal space" 改为 "normal-space"；'
            '变量（$shipOrFleet×2、$entityName）精确匹配，'
            'FireBest GHCheckCanDeploy 仅更新部署按钮状态，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=1602,
        rule_id='lppGileadShrineVisitAgainEndB2',
        disposition=APPROVED,
        category='missing_space_fix',
        reason=(
            'RC9 仅补全 "Faithfulto" -> "Faithful to" 空格笔误；'
            '语义完整无变量/高亮，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=2480,
        rule_id='lkeSedgeEnd2Outside',
        disposition=APPROVED,
        category='spelling_typo_fix',
        reason=(
            'RC9 仅修正 "dipping alley" -> "dripping alley"；'
            '旧译已作合理略译且无语义冲突，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=4168,
        rule_id='BFFIpsDestroyed3',
        disposition=HELD,
        category='semantic_mistranslation',
        reason=(
            'RC8 错拼为 "She was not humble upon or meeting."，'
            'RC9 修正为 "upon our meeting."（会面时她并不谦逊）；'
            '旧译当时据错字臆译为“她既不谦逊，也不愿妥协。”，丢失会面语境且凭空增意，留审改译。'
        ),
    ),
    TypoSpec(
        index=4544,
        rule_id='CMSNTextChangeMind_tritachyon',
        disposition=APPROVED,
        category='paragraph_quote_balance',
        reason=(
            'RC9 为同说话人跨段独白补全段间引号（"naturally.\\n\\nAnything" -> '
            '"naturally."\\n\\n"Anything"）；旧译采用中文规范同人跨段单对引号 '
            '"...\\n\\n..."（与 CMSN 同系列已合入条目一致），原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=4555,
        rule_id='CMSNTextChangeMind_persean',
        disposition=APPROVED,
        category='paragraph_quote_balance',
        reason=(
            'RC9 为同说话人跨段独白补全段间引号；旧译使用中文同人跨段单对引号，'
            '语义忠实无变量/高亮问题，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=4557,
        rule_id='CMSNResignConfirmed_persean',
        disposition=APPROVED,
        category='paragraph_quote_balance',
        reason=(
            'RC9 为同说话人跨段独白补全段间引号；旧译使用中文同人跨段单对引号，'
            '语义忠实无变量/高亮问题，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=4615,
        rule_id='dcall_openComms',
        disposition=APPROVED,
        category='paragraph_quote_balance_and_branch',
        reason=(
            'RC9 补全段间引号并在 conditions 新增 $faction.id != pirates'
            '（排除海盗以匹配“不是海盗”正文，海盗改走 dcall_openCommsPirates）；'
            '旧译语义完全吻合，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=4844,
        rule_id='mercs_checkLeavingInDebt',
        disposition=APPROVED,
        category='paragraph_quote_balance',
        reason=(
            'RC9 为同说话人跨段独白补全段间引号；变量 $HeOrShe 精确匹配，'
            'FireBest MercLeavingOptions 仅生成纯选项，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=4947,
        rule_id='gaMeetHegLieutenantOnCoatlSel',
        disposition=APPROVED,
        category='spelling_typo_fix',
        reason=(
            'RC9 仅修正 "relieves those memories" -> "relives those memories"；'
            '旧译已按“叙旧”准确翻译，变量 $playerName 精确匹配，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=4966,
        rule_id='goToGA_barEvent1a',
        disposition=HELD,
        category='extra_person_variable',
        reason=(
            '原文全程使用写死代词 "he" / "He"（无 $ 变量），'
            '旧译擅自插入 $heOrShe 与 $HeOrShe（2 处多余变量），'
            '未通过变量拼写/次数守卫；留审复核是否保留变量或对齐原文。'
        ),
    ),
    TypoSpec(
        index=4968,
        rule_id='goToGA_barEvent1b',
        disposition=HELD,
        category='extra_person_variable',
        reason=(
            '原文使用 "he winks" -> "He winks." / "He raises"（无 $ 变量），'
            '旧译擅自插入 $heOrShe 与 $HeOrShe（2 处多余变量），'
            '未通过变量拼写/次数守卫；留审复核。'
        ),
    ),
    TypoSpec(
        index=5108,
        rule_id='gaKAArroyoVisit4',
        disposition=APPROVED,
        category='paragraph_and_article',
        reason=(
            'RC9 仅将首句单独分段并将 "the comms ID" 微调为 "a comms ID"；'
            '旧译中 Gargoyle 前后均留有半角空格，可被 SetTextHighlights Gargoyle '
            '稳定命中，FireAll GAKAArroyoHub1 仅生成纯选项，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=5272,
        rule_id='GAKABairdGreeting_RETREIVE_ARCHIVE_Sel',
        disposition=APPROVED,
        category='paragraph_and_punctuation',
        reason=(
            'RC9 仅将动作描写独立分段并将 "shouts:" 改为 "shouts,"；'
            '旧译语义、语气与引号完全一致，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=5564,
        rule_id='GAFCSiyavongFikenhildLongEnough',
        disposition=HELD,
        category='extra_variable_and_wording',
        reason=(
            '旧译多出原文不存在的 $playerName（未通过变量守卫），'
            '且 RC9 将 "reading it" 改为 "glancing at it"、删去 "rather" 并分段；'
            '留审清理多余变量并按 RC9 改译。'
        ),
    ),
    TypoSpec(
        index=5566,
        rule_id='GAFCSiyavongFikenhildLongEnoPL',
        disposition=HELD,
        category='extra_variable_and_wording',
        reason=(
            '同 #5564：旧译多出原文不存在的 $playerName（未通过变量守卫），'
            '且 RC9 将 "reading it" 改为 "glancing at it"、删去 "rather" 并分段；'
            '留审清理并改译。'
        ),
    ),
    TypoSpec(
        index=5944,
        rule_id='gaFCLaicaileVisitStartAlamangYes',
        disposition=HELD,
        category='punctuation_stray_quote',
        reason=(
            'RC9 的唯一改动即删去 "(\'Sub-Kay" 中误植的孤立单引号（改为 "(Sub-Kay"）；'
            '旧译仍原样保留该孤立单引号 "(\'Sub-Kay 牌，蓝调酒吧特供)"，'
            '按禁新译原则不自行删改，留审清理孤立单引号后再复用。'
        ),
    ),
    TypoSpec(
        index=6962,
        rule_id='gaATGgateJanusUseResult',
        disposition=APPROVED,
        category='hyphenation_only',
        reason=(
            'RC9 仅将 "normal space" 改为 "normal-space"；'
            'GateCMD explode 与 FireAll PopulateGateOptions 无正文/高亮副作用，'
            '原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=7917,
        rule_id='pwiOpenComm',
        disposition=APPROVED,
        category='hyphenation_only',
        reason=(
            'RC9 仅将 "star-farer" 改为 "starfarer"；'
            '变量 $HeOrShe 与 $shipOrFleet 精确匹配，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=7938,
        rule_id='pwi2_accept1',
        disposition=APPROVED,
        category='hyphenation_only',
        reason=(
            'RC9 仅将 "star-farer" 改为 "starfarer"；'
            '无变量与高亮问题，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=7940,
        rule_id='ttwiOpenComm',
        disposition=APPROVED,
        category='hyphenation_only',
        reason=(
            'RC9 仅将 "star-farer" 改为 "starfarer"；'
            '变量 $HeOrShe×2 与 $entity.ttwi_credits 精确匹配且前后均有空格，'
            'Highlight $entity.ttwi_credits 稳定命中，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=8041,
        rule_id='gaTJMissionText5',
        disposition=HELD,
        category='dirty_brace_and_highlight',
        reason=(
            '旧译含未闭合左花括号 "{Scylla Coureuse" 及 "{横轴跳跃}"，'
            '未通过显示标记守卫；且脚本含 SetTextHighlights "Scylla Coureuse" '
            '与 "Transverse Jump"（后者与中文不匹配），留审清理标记并联合核对高亮。'
        ),
    ),
    TypoSpec(
        index=8124,
        rule_id='gaIntro2returnSeb5',
        disposition=APPROVED,
        category='paragraph_split_quote',
        reason=(
            'RC9 仅在 "Yes?" 后断段并补全段间引号；'
            '旧译语义与对话衔接流畅，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=8703,
        rule_id='CBPather1Aristo',
        disposition=HELD,
        category='semantic_and_terminology',
        reason=(
            '存在双重语义与术语偏差：(1) RC9 将 "apply technology" 改为 '
            '"use real technology"（讽刺左径口头反科技却动用真正的技术），'
            '旧译仍作“给自己搞到了足够技术力”；(2) 旧译将单数 "An adherent of the '
            "so-called 'Luddic Path'\" 误译为复数且用错派系译名 "
            '"这有群所谓的 \'卢德循径派\'"（应为单数成员及标准译名“卢德左径”）；'
            '留审改译并统一术语。'
        ),
    ),
    TypoSpec(
        index=8888,
        rule_id='LOCRPimprisonPiratesAristo',
        disposition=APPROVED,
        category='punctuation_only',
        reason=(
            'RC9 仅微调两处英文标点（";"->":"、","->"."）；'
            '变量 $Post、$personLastName、$HeOrShe 精确匹配，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=8985,
        rule_id='LOCRLoffloadToChurchSecular2',
        disposition=APPROVED,
        category='plural_and_branch',
        reason=(
            'RC9 将 "their sin." 改为复数 "their sins."（中文“他们的罪孽”已兼容），'
            '脚本由 $menuState = main 0 / FireAll PopulateOptions 迁移为 '
            'FireBest MarketPostDock；无变量或高亮副作用，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=9230,
        rule_id='dhiOfferTextBar',
        disposition=HELD,
        category='missing_variable',
        reason=(
            '原文含 $dhi_marketOnOrAt，旧译漏掉该变量'
            '（直接译作 "$dhi_marketName 上的"），未通过变量拼写/次数守卫；'
            '留审按正式 Jar Market.getOnOrAt() 空串策略复核改译。'
        ),
    ),
    TypoSpec(
        index=9233,
        rule_id='dhiOfferTextBarPirate',
        disposition=APPROVED,
        category='punctuation_only',
        reason=(
            'RC9 仅在 "Make yourself comfortable" 后补全句点 "."；'
            '11 个变量（含 $dhi_marketOnOrAt，已确认正式 Jar 返回空串）'
            '与 Highlight 4 参数前后空格及顺序均精确匹配，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=9308,
        rule_id='hijackOperation3Bar',
        disposition=APPROVED,
        category='missing_space_fix',
        reason=(
            'RC9 仅将 "anyday" 修正为 "any day"；'
            '变量 $personName、$heOrShe 精确匹配，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=9621,
        rule_id='RaoPitchTestTooSoon',
        disposition=APPROVED,
        category='contraction_expansion',
        reason=(
            'RC9 仅将 "You\'ve got promise" 改为 "You have promise"；'
            "已核实 FireAllIntercept 仅作用于 Kanta's Den 主菜单且不干扰 Rao 对话，"
            '原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=9685,
        rule_id='RaoPitchAccept',
        disposition=APPROVED,
        category='article_and_flag',
        reason=(
            'RC9 仅将 "a sly smile" 改为 "his sly smile"，并在脚本新增全局标记 '
            '$global.orcusRaoAcceptPitch = true；语义一致，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=10154,
        rule_id='ZGRstartPitch4',
        disposition=APPROVED,
        category='punctuation_only',
        reason=(
            'RC9 仅将 "? A melodramatic" 改为 "; a melodramatic"；'
            '已核实 ZGRstartPitch4 路由至 ZGRstartPitch4b'
            '（与 foundOneslaught 分支互斥），原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=10583,
        rule_id='sdtuPatrolAgainDidWarrantOpen',
        disposition=HELD,
        category='missing_variable',
        reason=(
            '原文为 "$HeOrShe looks over $hisOrHer shoulder"'
            '（RC9 修正 should->shoulder），旧译简写为 "$HeOrShe回头挥了挥手。"'
            ' 而漏掉 $hisOrHer，未通过变量拼写/次数守卫；留审补全 $hisOrHer 后复核。'
        ),
    ),
    TypoSpec(
        index=10692,
        rule_id='sdtuHyderTalk2BattleLieC2',
        disposition=APPROVED,
        category='synonym_phrase',
        reason=(
            'RC9 仅将 "rotten piece of food" 改为 "morsel of rotten food"；'
            '旧译“已经腐烂的食物”语义忠实，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=10732,
        rule_id='sdtuHyderTalkBossPromotionA',
        disposition=HELD,
        category='semantic_typo_reversal',
        reason=(
            'RC8 错拼为 "empathically"，被旧译按同情误译为“她语气同情”；'
            'RC9 修正拼写为 "emphatically"（坚定地/着重地），与“同情”原意相悖；'
            '留审改译为“坚定地说”等符合语境的表达。'
        ),
    ),
    TypoSpec(
        index=10744,
        rule_id='sdtuHyderTalk3Leadership',
        disposition=HELD,
        category='semantic_contradiction',
        reason=(
            'RC9 在 "cynical laugh" 前新增 "joyless,"（毫无笑意/冷笑）并删去 "itself"；'
            '旧译仍作“她发出愤世嫉俗的大笑。”，“大笑”与新增 "joyless" 直接语义矛盾；'
            '留审改译为冷笑/干笑后复核。'
        ),
    ),
    TypoSpec(
        index=10746,
        rule_id='sdtuHyderTalk3LeadershipCaden',
        disposition=APPROVED,
        category='paragraph_split',
        reason=(
            'RC9 仅在 "She looks away." 后断段；'
            '旧译语义与对话结构完整，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=10801,
        rule_id='sdtuPostHyderHateRespE',
        disposition=APPROVED,
        category='punctuation_only',
        reason=(
            'RC9 仅将 ", \\"How charitable!\\"" 改为 ". \\"How charitable.\\""；'
            '旧译反讽语气准确，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=10807,
        rule_id='sdtuPostHyderLieBacksCaden',
        disposition=APPROVED,
        category='punctuation_only',
        reason=(
            'RC9 仅将 "acceptable substitute - the" '
            '改为 "acceptable... substitute. The"；'
            '旧译已忠实表达犹豫停顿与语气，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=10808,
        rule_id='sdtuPostHyderLieBacksMacario',
        disposition=APPROVED,
        category='punctuation_only',
        reason=(
            'RC9 仅将句末 "." 改为省略号 "..."；'
            '旧译语义忠实、引号配平，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=10920,
        rule_id='sdtuCadenTalk1',
        disposition=APPROVED,
        category='paragraph_split',
        reason=(
            'RC9 仅将 "addressing, \\"You" 断段为 "addressing.\\n\\n\\"You"；'
            '旧译语义准确无误，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=11007,
        rule_id='sdtuCadenPledgeVsMacarioText',
        disposition=APPROVED,
        category='paragraph_and_synonym',
        reason=(
            'RC9 仅在第二段动作后断段并将 "good intuition" 微调为 "sound intuition"；'
            '旧译“优秀的直觉”语义等价且保留一致结尾，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=11138,
        rule_id='sdtuReturnNewsEnd',
        disposition=APPROVED,
        category='punctuation_and_flag',
        reason=(
            'RC9 将 "history!" 改为 "history." 并在脚本新增延迟标记 '
            '$player.delaySD7S = true 1；旧译语义与情绪一致，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=11251,
        rule_id='ImoinuKatoSDcomConfront2',
        disposition=APPROVED,
        category='spelling_and_flag',
        reason=(
            'RC9 修正 "dimissal" -> "dismissal" 并在脚本新增 '
            '$market.sdtu_askedAgentWithSDcom = true；已核实 rc9_imoinu_new_terms '
            '仅登记 $script 为非显示键且不锁 $text，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=11325,
        rule_id='ImoinuKantoUmbraMother1liar',
        disposition=APPROVED,
        category='paragraph_regroup',
        reason=(
            'RC9 仅将 "Huh." 并入下一段引号内；已核实 rc9_imoinu_extensions '
            '仅见证 OPTION_BUCKETS 并不锁 $text，旧译双段引号配平、语义一致，'
            '原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=11585,
        rule_id='plReynardHannanJoinSelYesDev',
        disposition=APPROVED,
        category='spelling_typo_fix',
        reason=(
            'RC9 仅修正 "blanky" -> "blankly"；变量 $playerName 精确匹配，'
            '已核实 rc9_reynard_join_no_options 仅见证其控制列而不锁 $text，'
            '原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=11595,
        rule_id='plReynardHannanJoinSelYes',
        disposition=APPROVED,
        category='paragraph_and_preposition',
        reason=(
            'RC9 仅将 "looks on" 改为 "looks upon" 并分段；'
            '旧译“赞许地看着你”精确吻合，原样复用 RC8 旧译。'
        ),
    ),
    TypoSpec(
        index=12270,
        rule_id='PKGiveToDiktat3',
        disposition=HELD,
        category='amount_changed_and_dirty_brace',
        reason=(
            '双重严重缺陷：(1) RC9 将补偿金额与脚本高亮从 "10,000" 上调为 "100,000"，'
            '旧译仍写 "10,000 星币"；(2) 旧译含孤立左花括号 "{"（"{10,000 星币"），'
            '未通过显示标记守卫且破坏高亮匹配；'
            '留审改译为 "100,000 星币" 并核对高亮。'
        ),
    ),
)

APPROVED_SPECS: tuple[TypoSpec, ...] = tuple(
    s for s in SPECS if s.disposition == APPROVED
)
HELD_SPECS: tuple[TypoSpec, ...] = tuple(s for s in SPECS if s.disposition == HELD)
TARGET_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in APPROVED_SPECS)
HELD_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in HELD_SPECS)
ALL_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in SPECS)
EXPECTED_SITES: tuple[tuple[str, str], ...] = tuple(
    (s.rule_id, 'text') for s in APPROVED_SPECS
)

# Exact RC8 -> RC9 non-text control/script migrations witnessed for this batch.
RC9_CONTROL_MIGRATIONS: dict[str, dict[str, tuple[str, str]]] = {
    'dcall_openComms': {
        'conditions': (
            'RepIsAtWorst $faction.id SUSPICIOUS\n'
            '!$distressTalkedToPlayerBefore\n'
            '$entity.distressResponse score:1000',
            'RepIsAtWorst $faction.id SUSPICIOUS\n'
            '!$distressTalkedToPlayerBefore\n'
            '$faction.id != pirates\n'
            '$entity.distressResponse score:1000',
        ),
    },
    'LOCRLoffloadToChurchSecular2': {
        'script': (
            'AddCommodity crew -198\n'
            'AddXP 5000\n'
            'unset $player.locr_luddicsOnBoard \n'
            'AdjustRep luddic_church FRIENDLY 1\n'
            '$menuState = main 0\n'
            'FireAll PopulateOptions',
            'AddCommodity crew -198\n'
            'AddXP 5000\n'
            'unset $player.locr_luddicsOnBoard \n'
            'AdjustRep luddic_church FRIENDLY 1\n'
            'FireBest MarketPostDock',
        ),
    },
    'RaoPitchAccept': {
        'script': (
            'AddPotentialContact rao\n'
            '$offeredContact = true\n'
            'AdjustRepActivePerson FRIENDLY 5\n'
            '$pitchYes = true\n'
            'FireAll PopulateOptions',
            'AddPotentialContact rao\n'
            '$global.orcusRaoAcceptPitch = true\n'
            '$offeredContact = true\n'
            'AdjustRepActivePerson FRIENDLY 5\n'
            '$pitchYes = true\n'
            'FireAll PopulateOptions',
        ),
    },
    'sdtuReturnNewsEnd': {
        'script': (
            'AddXP $sdtu_xpRewardHigh\n'
            'AddStoryPoints 1\n'
            'EndConversation DO_NOT_FIRE\n'
            'Call $global.sdtu_ref resumeMusic\n'
            '$global.sdtu_completed = true\n'
            'Call $global.sdtu_ref updateStage\n'
            'ShowDefaultVisual',
            '$player.delaySD7S = true 1\n'
            'AddXP $sdtu_xpRewardHigh\n'
            'AddStoryPoints 1\n'
            'EndConversation DO_NOT_FIRE\n'
            'Call $global.sdtu_ref resumeMusic\n'
            '$global.sdtu_completed = true\n'
            'Call $global.sdtu_ref updateStage\n'
            'ShowDefaultVisual',
        ),
    },
    'ImoinuKatoSDcomConfront2': {
        'script': (
            '$ignorePlayerCommRequests = true 30\n'
            'AdjustRepActivePerson VENGEFUL -50\n'
            '#MakeNearbyFleetsHostile pirates 8000 10\n'
            '$ignorePlayerCommRequests = true 90\n'
            'EndConversation\n'
            'ShowDefaultVisual',
            '$ignorePlayerCommRequests = true 30\n'
            '$market.sdtu_askedAgentWithSDcom = true\n'
            'AdjustRepActivePerson VENGEFUL -50\n'
            '#MakeNearbyFleetsHostile pirates 8000 10\n'
            '$ignorePlayerCommRequests = true 90\n'
            'EndConversation\n'
            'ShowDefaultVisual',
        ),
    },
    'PKGiveToDiktat3': {
        'script': (
            'Highlight "10,000"',
            'Highlight "100,000"',
        ),
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def _check_spec_invariants() -> None:
    indices = [s.index for s in SPECS]
    rule_ids = [s.rule_id for s in SPECS]
    require(len(SPECS) == 52, f'候选清单总条数须为 52，实际 {len(SPECS)}')
    require(
        len(set(indices)) == 52 and indices == sorted(indices),
        '清单索引须严格递增且无重复',
    )
    require(len(set(rule_ids)) == 52, '清单规则 ID 不得重复')
    require(len(APPROVED_SPECS) == 37, f'批准条目须为 37，实际 {len(APPROVED_SPECS)}')
    require(len(HELD_SPECS) == 15, f'留审条目须为 15，实际 {len(HELD_SPECS)}')


_check_spec_invariants()


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> None:
    """Verify RC8/RC9 texts, control migrations, guard compliance, and hold reasons."""
    for spec in SPECS:
        rid = spec.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'#{spec.index} {spec.key_str}: 缺少 RC8 原文、旧译或 RC9 原版规则',
        )
        o_row, l_row, s_row = original[rid], localization[rid], stock[rid]
        o_text = o_row.get('text', '')
        s_text = s_row.get('text', '')
        l_text = normalize(l_row.get('text', ''))
        require(
            bool(o_text) and bool(s_text) and bool(l_text),
            f'#{spec.index} {spec.key_str}: 原文或旧译为空',
        )
        require(o_text != s_text, f'#{spec.index} {spec.key_str}: 须属于 RC9 改源正文')
        require(
            l_text != s_text, f'#{spec.index} {spec.key_str}: 旧译不能等于 RC9 原文'
        )
        for label, raw in (
            ('RC8 原文', o_text),
            ('RC8 旧译', l_row.get('text', '')),
            ('RC9 原版', s_text),
        ):
            require(
                not NON_UTF8_ESCAPE_RE.search(raw),
                f'#{spec.index} {spec.key_str}: {label} 存在意外非 UTF-8 字节',
            )

        migrations = RC9_CONTROL_MIGRATIONS.get(rid, {})
        for field in ('trigger', 'conditions', 'script'):
            if field in migrations:
                exp_old, exp_new = migrations[field]
                require(
                    o_row.get(field) == exp_old and s_row.get(field) == exp_new,
                    f'#{spec.index} {spec.key_str}.{field}: RC8->RC9 控制迁移见证不符',
                )
            else:
                require(
                    o_row.get(field) == s_row.get(field),
                    f'#{spec.index} {spec.key_str}.{field}: 预期未变更控制字段发生漂移',
                )

        guard_err = check_rule_text(s_text, l_text)
        if spec.disposition == APPROVED:
            require(
                guard_err is None,
                f'#{spec.index} {spec.key_str}: 未通过正文守卫：{guard_err}',
            )
            require(
                Counter(VARIABLE.findall(s_text)) == Counter(VARIABLE.findall(l_text)),
                f'#{spec.index} {spec.key_str}: 变量拼写或次数与 RC9 不一致',
            )
        else:
            if spec.category in (
                'dirty_brace_and_highlight',
                'extra_person_variable',
                'extra_variable_and_wording',
                'missing_variable',
                'amount_changed_and_dirty_brace',
            ):
                require(
                    guard_err is not None,
                    f'#{spec.index} {spec.key_str}: 留审标记/变量缺陷未被守卫拦截',
                )
            elif spec.category == 'punctuation_stray_quote':
                require(
                    "('Sub-Kay" in o_text
                    and '(Sub-Kay' in s_text
                    and "('Sub-Kay" in l_text,
                    f'#{spec.index} {spec.key_str}: 孤立单引号留审见证不符',
                )


def approvals(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
) -> list[Approval]:
    """Return the 37 verified Approval items from canonical RC8 translations."""
    verify_legacy_sources(original, localization, stock)
    items: list[Approval] = []
    for spec in APPROVED_SPECS:
        rid = spec.rule_id
        s_text = stock[rid]['text']
        l_text = normalize(localization[rid]['text'])
        items.append(
            Approval(
                key=spec.key_str,
                rule_id=rid,
                source=s_text,
                translation=l_text,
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
) -> bool:
    """Shared tunable audit hook: returns True if the 37-write batch is active.

    Does NOT lock sibling display columns (`script`, `options`) or overlay file
    count, so concurrent or successor batches stay compatible.
    """
    ordered_keys = list(inventory)

    # Held items must NEVER be written or receipted.
    for spec in HELD_SPECS:
        key = spec.canonical_key
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} {spec.key_str}: 盘点索引位置偏离',
        )
        entry = inventory.get(key)
        require(
            entry is not None and entry.status == 'changed_source',
            f'#{spec.index} {spec.key_str}: 留审项盘点状态偏离 changed_source',
        )
        require(
            key not in receipts, f'#{spec.index} {spec.key_str}: 留审项不得写入回执'
        )
        s_row = stock.get(spec.rule_id)
        o_row = overlay.get(spec.rule_id)
        require(
            s_row is not None and o_row is not None,
            f'#{spec.index} {spec.key_str}: stock 或 overlay 缺少留审规则',
        )
        assert s_row is not None and o_row is not None
        require(
            o_row.get('text') == s_row.get('text'),
            f'#{spec.index} {spec.key_str}: 留审项正文必须保持 RC9 原版'
            f'不变（{spec.reason}）',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'#{spec.index} {spec.key_str}: 留审项控制字段 {ctrl} 偏离 RC9 原版',
            )

    target_set = set(TARGET_KEYS)
    present = target_set & receipts
    if present and present != target_set:
        missing = sorted(k[2] for k in (target_set - present))
        require(
            False,
            f'37 项勘误复用回执不完整（缺失 {len(missing)} 条）：{missing[:3]}',
        )
    batch_active = bool(present)

    for spec in APPROVED_SPECS:
        key = spec.canonical_key
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} {spec.key_str}: 盘点索引位置偏离',
        )
        entry = inventory.get(key)
        require(entry is not None, f'#{spec.index} {spec.key_str}: 盘点缺失')
        assert entry is not None
        require(
            entry.status == 'changed_source',
            f'#{spec.index} {spec.key_str}: 盘点状态偏离 changed_source',
        )
        s_row = stock.get(spec.rule_id)
        o_row = overlay.get(spec.rule_id)
        require(
            s_row is not None and o_row is not None,
            f'#{spec.index} {spec.key_str}: stock 或 overlay 缺少规则',
        )
        assert s_row is not None and o_row is not None
        require(
            normalize(entry.target or '') == s_row.get('text', ''),
            f'#{spec.index} {spec.key_str}: 盘点 target 与 RC9 原版不符',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'#{spec.index} {spec.key_str}: overlay 控制字段 {ctrl} 偏离 RC9 原版',
            )
        canonical_zh = normalize(entry.translation)
        if original is not None and localization is not None:
            loc_norm = normalize(localization[spec.rule_id].get('text', ''))
            require(
                original[spec.rule_id].get('text') == normalize(entry.source)
                and loc_norm == canonical_zh,
                f'#{spec.index} {spec.key_str}: 盘点源值/旧译与工作区源文件不符',
            )
        expected_text = canonical_zh if batch_active else s_row.get('text')
        actual_text = o_row.get('text')
        require(
            actual_text == expected_text,
            f'#{spec.index} {spec.key_str}: overlay 正文与回执状态不符',
        )
        if batch_active:
            assert actual_text is not None
            err = check_rule_text(s_row['text'], actual_text)
            require(err is None, f'#{spec.index} {spec.key_str}: 正文守卫拦截：{err}')
            require(
                Counter(VARIABLE.findall(s_row['text']))
                == Counter(VARIABLE.findall(actual_text)),
                f'#{spec.index} {spec.key_str}: 变量序列或次数与 RC9 不一致',
            )
        if base_overlay is not None and spec.rule_id in base_overlay:
            # Verify no unrelated columns on target rows changed.
            b_row = base_overlay[spec.rule_id]
            for col in s_row:
                if col != 'text':
                    require(
                        o_row.get(col) == b_row.get(col),
                        f'#{spec.index} {spec.key_str}: 旁列 {col} 发生意外变更',
                    )
    return batch_active


def verify_audit_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> bool:
    """Four-argument shared audit hook for audit_rc9_data_dispositions."""
    return verify_overlay(inventory, stock, overlay, receipts)


def audit_incremental(
    *,
    inventory_path: Path,
    base_dir: Path,
    base_audit_dir: Path,
    candidate_dir: Path,
    stock_path: Path,
    output: Path,
) -> Path:
    """Verify exact +37 verified_write / -37 pending delta."""
    output = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '审计输出必须为尚不存在的 TEMP 目录',
    )
    inventory = read_inventory(inventory_path)
    base_ledger, _ = read_base(base_dir, expected_counts=None)
    cand_ledger, _ = read_base(candidate_dir, expected_counts=None)
    base_receipts = {(k, p, key) for k, p, key, _ in base_ledger}
    cand_receipts = {(k, p, key) for k, p, key, _ in cand_ledger}

    stock_table = rule_rows(read_rules_file(stock_path))
    base_table = rule_rows(read_rules_file(base_dir / 'overlay' / RULES))
    cand_table = rule_rows(read_rules_file(candidate_dir / 'overlay' / RULES))
    verify_rule_receipts(stock_table, base_table, base_receipts)
    verify_rule_receipts(stock_table, cand_table, cand_receipts)

    was_active = verify_overlay(inventory, stock_table, base_table, base_receipts)
    require(not was_active, '基底已激活 37 项勘误写入')
    is_active = verify_overlay(
        inventory,
        stock_table,
        cand_table,
        cand_receipts,
        base_overlay=base_table,
    )
    require(is_active, '候选层未激活 37 项勘误写入')

    closures = known_closures()
    base_res = reconcile(inventory, base_receipts, RELOCATED, closures, EXTENDED)
    cand_res = reconcile(inventory, cand_receipts, RELOCATED, closures, EXTENDED)

    base_summary = json.loads(
        (base_audit_dir / 'summary.json').read_text(encoding='utf-8')
    )
    base_disps = json.loads(
        (base_audit_dir / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    require(
        base_summary['write_receipts'] == len(base_receipts)
        and len(base_disps) == len(inventory),
        '基底审计快照与 verified-mapped.json 不一致',
    )

    before_counts = Counter(r.status for r in base_res.values())
    after_counts = Counter(r.status for r in cand_res.values())
    require(
        after_counts['verified_write'] == before_counts['verified_write'] + 37
        and after_counts['pending'] == before_counts['pending'] - 37
        and after_counts.keys() == before_counts.keys()
        and all(
            after_counts[k] == before_counts[k]
            for k in before_counts
            if k not in ('verified_write', 'pending')
        ),
        f'处置总数变化不符合 +37 verified_write / -37 pending：'
        f'{dict(before_counts)} -> {dict(after_counts)}',
    )
    changed_keys = [k for k in inventory if base_res[k] != cand_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果变化键集合偏离 37 个批准目标：{changed_keys}',
    )
    for spec in HELD_SPECS:
        require(
            cand_res[spec.canonical_key].status == 'pending',
            f'#{spec.index} {spec.key_str}: 留审项不得离开 pending',
        )

    pending_by_status = Counter(
        inventory[k].status for k, r in cand_res.items() if r.status == 'pending'
    )
    summary = {
        'total': len(inventory),
        'write_receipts': len(cand_receipts),
        'dispositions': dict(after_counts),
        'pending_inventory_status': dict(pending_by_status),
        'batch_approved': len(APPROVED_SPECS),
        'batch_held': len(HELD_SPECS),
    }
    output.mkdir(parents=True)
    (output / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (output / 'mapped-dispositions.json').write_text(
        json.dumps(
            [
                asdict(inventory[key]) | {'resolution': asdict(res)}
                for key, res in cand_res.items()
            ],
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--base-audit', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        out = audit_incremental(
            inventory_path=args.inventory,
            base_dir=args.base,
            base_audit_dir=args.base_audit,
            candidate_dir=args.candidate,
            stock_path=args.stock,
            output=args.output,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()
