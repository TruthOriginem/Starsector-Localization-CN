"""Combine RC9 drafts and separate the review of unchanged originals."""

import argparse
import json
import re
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts import rc9_brace_review as braces
from para_tranz.temporary_scripts import rc9_dialogue_review as dialogue
from para_tranz.temporary_scripts import rc9_rule_coverage as coverage
from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    REPO,
    RULES,
    ExportRejected,
    _require,
    export,
    read_rules_file,
    rule_rows,
)
from para_tranz.temporary_scripts.rc9_elek_comms import guards as elek
from para_tranz.temporary_scripts.rc9_imoinu_new_terms.export import export_imoinu_terms
from para_tranz.temporary_scripts.rc9_mk1_interrupt import guards as mk1
from para_tranz.temporary_scripts.rc9_revised_text_terms.export import review_note
from para_tranz.temporary_scripts.rc9_revised_text_terms.manifest import (
    RETRANSLATE_ITEMS,
    validate_manifest,
)
from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
    load_manifest as load_options_review,
)
from para_tranz.temporary_scripts.rc9_rule_review_notes import REVIEW_NOTES
from para_tranz.temporary_scripts.rule_data_guards import VARIABLE
from para_tranz.utils.util import String, replace_weird_chars

# Canonical index, target, required wording in RC9 and translator context.
SCHOLARSHIP_NOTE = (
    '余额变量 $player.creditsStrC 自带 ¢，勿重复单位。与 100,000 一并高亮，'
    '紧接中文句号会丢失余额高亮。保留同行 RC9 脚本。'
)
REVISIONS = {
    3554: (
        'BFFImpBuyerHub3OptB$options',
        'fellow demarchon of the League',
        '联盟成员专属选项。demarch 改为 demarchon，和 SetPLtitleA 统一称谓。'
        '保留动作 ID bffi_mpBuyerHub3OptDemarch，勿套用同动作的独立殖民地台词。',
    ),
    4551: (
        'CMSNTextSuitedPart1_persean$text',
        'tagged you with a veto.',
        '委任说明分三段，各段独立使用英文双引号。核对首句和否决措辞；'
        '旧译在联盟宪章处额外加入方括号，须按新版原文复审标记。',
    ),
    9947: (
        'ZGRpostGADHOimply3b$text',
        'acquired something special indeed',
        '第二段改写并删去了未感意外的旁白，核对引语边界。',
    ),
    9960: (
        'ZGRpostGADHOelekHowKnow$text',
        'exploit their own resources',
        '首段删去 curtly，末句改写，核对动机与资源利用的关系。',
    ),
    11177: (
        'anhDiktatPatrolGreeting$text',
        'Diktat officer says',
        '原文改为单数，旧译最后一句旁白多出闭引号。核对两处 $HeOrShe。',
    ),
    12893: (
        'gaDHOvisitElekAgainDecline$text',
        'of, of, of wealth',
        '注意反复停顿和感叹语气，通讯切断的动作已单独成段。',
    ),
    13023: (
        'gaDHOjustFoundArray2$text',
        "$PlayerSirOrMadam. It's clean.",
        '首句保留 $PlayerSirOrMadam 的大写 P，旧译会把英文称谓变成小写。'
        '按新版去掉正文末尾换行。',
    ),
    13095: (
        'gaDHOvisitElekAltIntroA2b$text',
        "it's very...",
        '第二段独立成句，原文删去 dangerous，注意欲言又止的语气。',
    ),
    500: ('abyssalLight_maxSensorsSel$text', 'drive bubble', '注意 RC9 改动的场类型。'),
    741: (
        'StrandedInDeepSpace2$text',
        'Transverse Jump',
        '旧译含孤立右花括号，联审同行高亮。',
    ),
    4168: (
        'BFFIpsDestroyed3$text',
        'upon our meeting',
        '按修正后的会面语境复核人物评价。',
    ),
    4966: (
        'goToGA_barEvent1a$text',
        'he grins',
        '核对固定人称，旧译额外增加两处变量。',
    ),
    4968: ('goToGA_barEvent1b$text', 'He wi', '核对固定人称，旧译额外增加两处变量。'),
    5564: (
        'GAFCSiyavongFikenhildLongEnough$text',
        'glancing at it',
        '核对观察动作、分段及多余的 $playerName。',
    ),
    5566: (
        'GAFCSiyavongFikenhildLongEnoPL$text',
        'glancing at it',
        '核对观察动作、分段及多余的 $playerName。',
    ),
    5944: (
        'gaFCLaicaileVisitStartAlamangYes$text',
        'Sub-Kay',
        '旧译沿用了 RC8 多余的单引号。',
    ),
    8041: (
        'gaTJMissionText5$text',
        'Transverse Jump',
        '旧译花括号未闭合，核对人名和高亮配对。',
    ),
    8703: (
        'CBPather1Aristo$text',
        'use real technology',
        '注意单复数、派别译名及技术描述。',
    ),
    9230: (
        'dhiOfferTextBar$text',
        '$dhi_marketOnOrAt',
        '核对省略的介词变量及地点拼接。',
    ),
    10583: (
        'sdtuPatrolAgainDidWarrantOpen$text',
        'shoulder',
        '核对修正后的动作与属格变量。',
    ),
    10732: (
        'sdtuHyderTalkBossPromotionA$text',
        'emphatically',
        '注意与 RC8 的 empathically 意思不同。',
    ),
    10744: ('sdtuHyderTalk3Leadership$text', 'joyless', '核对 RC9 对笑声新增的修饰。'),
    12270: ('PKGiveToDiktat3$text', '100,000', '金额和高亮已变，旧译含未闭合的标记。'),
    1711: (
        'lppJaspisBaird1$text',
        'I hold not your work for her against your character.',
        '核对否定关系及后文 suitability 的对象；按 RC9 分段。',
    ),
    10831: (
        'sdtuUmbraRaidStart$text',
        'ARC/ANTI-affiliated insurrectionists',
        '旧译遗漏 ANTI 阵营关联，注意 RC9 专名大小写。',
    ),
    7370: (
        'asebScholarshipPitch$text',
        'You have $player.creditsStrC available.',
        SCHOLARSHIP_NOTE,
    ),
    7373: (
        'asebScholarshipPitchAgainSel$text',
        'You have $player.creditsStrC available.',
        SCHOLARSHIP_NOTE,
    ),
    11252: (
        'ImoinuKatoUmbraSupported$options',
        'imoinuUmbra_offerHelp:"I\'d like to help your cause."',
        '支援选项改为直接提出协助。',
    ),
    11317: (
        'ImoinuUmbraGoVolturn$text',
        'a cell network on Volturn',
        '卢德派反应与 ARC 在 Volturn 的组织描述有改动。',
    ),
    11362: (
        'imoinuUmbraOfferHelpTooSoon$text',
        'about a month',
        '支援分发与囤积问题有改写，时间词须与同规则 Highlight 参数一致。',
    ),
    11370: (
        'imoinuUmbraOfferHelpSupplies$text',
        'underground resistance fighters',
        '补给接收方有新增，保留 $playerName。',
    ),
    11371: (
        'imoinuUmbraOfferHelpWeapons$text',
        'from the start',
        '物资短缺的时间及分段有变化，留意原文第一段引号未闭合。',
    ),
}
WITHDRAWN_TEXT = {
    3950: (
        'BFFIulmusSedge8$text',
        '$bffi_patherStationSystem.',
        '星系变量自带类型，勿重复。高亮目标含紧随变量的英文句点，旧译未命中。',
    ),
    8537: (
        'cpmOfferTextBarUW2$text',
        '$cpm_monthlyPayment',
        '高亮按顺序匹配，$cpm_monthlyPayment 须先于 $cpm_contractCycles，'
        '旧译倒序导致合同年数不亮。',
    ),
    9165: (
        'RSOMofferTextContact$text',
        '$rsom_planetName in the $rsom_systemName',
        '高亮按顺序匹配，$rsom_planetName 须先于 $rsom_systemName。'
        '注意同名行星与星系的误命中，保留同行地图标题。',
    ),
}

SCHOLARSHIP_OPTIONS = (
    '前两项金额后旧译各残留一个右花括号。两处奖学金菜单须一致，'
    '保留四个动作 ID、金额和顺序，与同行已改源的余额正文联审。'
)
OPTION_RECHECK = {
    4502: (
        'cmsn_meetsCriteria2$options',
        '0:cmsn_accept:',
        '保留 0: 和 1:、动作 ID 及 $faction，复核旧译省去 $factionAOrAn 的处理。',
    ),
    4629: (
        'dcall_paymentOptions$options',
        '[$distressPaymentC]',
        '复核旧译省去的方括号。金额自带 ¢，保留优先级、动作 ID 和 $himOrHer。',
    ),
    4713: (
        'RACA_force$options',
        '(dev)RACA_override:',
        '仅第三项限开发模式；保留 (dev) 动作前缀、方括号及 only 的限定。',
    ),
    4846: (
        'mercs_leavingOptions$options',
        'mercs_letGoJerk:',
        '核对第 2、3 项的 $hisOrHer 及三处 $himOrHer，勿改动作 ID 或故事点绑定。',
    ),
    5572: (
        'GAFCSiyavongFikenhildHubB4$options',
        'secret project."\n',
        '旧译遗漏 secret project 的关键含义，保留动作 ID、成对双引号及末尾换行。',
    ),
    7371: (
        'asebScholarshipPitch$options',
        'aseb_scholarship100k:',
        SCHOLARSHIP_OPTIONS,
    ),
    7374: (
        'asebScholarshipPitchAgainSel$options',
        'aseb_scholarship100k:',
        SCHOLARSHIP_OPTIONS,
    ),
    9089: (
        'AVIPTtextBar2$options',
        'avipt_textBarDeclineRude:',
        '第三项原文为 they，旧译额外引入 $hisOrHer，须核对指代。保留三项动作 ID。',
    ),
    9226: (
        'dhiOfferOption$options',
        'dhi_start:',
        '与 dhiOfferTextBar 联审 $dhi_marketOnOrAt 的省略，'
        '保留产业、市场变量和动作 ID。',
    ),
}
REVIEWED_STAGE_FIVE = {
    740,
    782,
    783,
    804,
    808,
    1073,
    1529,
    2606,
    4841,
    5572,
    7717,
    8060,
    8083,
    8476,
    9089,
    9098,
    9225,
    9226,
}

FOLLOWUP_RECHECK = {
    1357: (
        'tOffPatrolOpenCommNotFirstTime$script',
        'I told you last time',
        '再次被查时的警告，旧译漏掉 last time。保留首行 AddText '
        '紧接引号的写法、转义引号、注释及全部控制行。',
    ),
    7440: (
        'gaDataPirateConvBeforeGotData$script',
        'Bluffed pirates into giving you supplies and fuel',
        '取得数据前，$transmitNoun 指坐标。与取得数据后的日志联审：'
        'gaDataBluff 是假借任务安排蒙骗海盗，旧译误作威胁。'
        '保留赋值期限与故事选项参数。',
    ),
    7443: (
        'gaDataPirateConvAfterGotData$script',
        'Bluffed pirates into giving you supplies and fuel',
        '取得数据后，$transmitNoun 指数据。与取得数据前的日志联审：'
        'gaDataBluff 是假借任务安排蒙骗海盗，旧译误作威胁。'
        '保留赋值期限与故事选项参数。',
    ),
}
RANK_HINT = '仅提供 $rank 时，原版 $ranks 会在军衔后留下字母 s。勿自动替换，须联审。'
BOUNTY_HINT = (
    '原文 REDACTED 无方括号。保留 $bcb_dist、$bcb_reward、$bcb_days 及高亮词界，'
    '不要替换或重排同行高亮脚本。'
)
DISPLAY_RECHECK = {
    1073: (
        'greetingRemnantFriendly$text',
        '[TARGET FRIENDLY]',
        '友好通讯有两个 OR 备选。首段旧译分段和方括号有变化；'
        '中断处原文仅有右括号，勿自动配平。',
    ),
    1074: (
        'greetingRemnantHostile$text',
        '[TARGET HOSTILE]',
        '敌对通讯有两个 OR 备选。核对未收到识别信号的含义'
        '和第二条残句 -SERIAL]，勿自行补左括号。',
    ),
    1076: (
        'greetingRemnantNeutral$text',
        '[TARGET UNKNOWN]',
        '中立通讯有两个 OR 备选。not received 描述未收到识别信号，'
        '勿误解成目标并非未知；保留中断和残句。',
    ),
    1078: (
        'greetingDerelictHostile$text',
        'MINEX Establishment Act',
        '核对财产归属与警告措辞，旧译为法案名称添加了原文没有的方括号。',
    ),
    1475: (
        'lppHookStartAgain2$text',
        'Sacred Texts of Ludd',
        '再次遇见传教士。经书名原文无方括号，保留第二段被选项接续的停顿。',
    ),
    5193: (
        'gaKAPatrolRefuse$text',
        '$ranks eyes widen',
        '与 gaKAPatrolCut 联审。旧译将 $ranks 改为 $rank，且漏译 inspection。'
        '核对 $HisOrHer。' + RANK_HINT,
    ),
    5195: (
        'gaKAPatrolCut$text',
        '$ranks eyes start to widen',
        '与 gaKAPatrolRefuse 联审。原文是 $ranks，旧译改为 $rank。'
        '保留 $hisOrHer 与 $PlayerSirOrMadam 的大小写。' + RANK_HINT,
    ),
    6348: (
        'gaPZ_hegHub3$text',
        'Interstellar Transit Accords of cycle 81',
        '核对纪年与条约名称，原文无方括号。区分首段'
        ' $personRank 和末段 $PersonRank，核对第二段引语边界。',
    ),
    6960: (
        'gaATGgateJanusNeedScan$text',
        'UNKNOWN GATE SIGNATURE, SCAN REQUIRED',
        '扫描警告独立成段，原文无方括号；不要与已扫描的星门提示混用。',
    ),
    8709: ('CBDerelict$text', 'REDACTED blocks', '人之领遗留无人舰队。' + BOUNTY_HINT),
    8710: ('CBRemnant$text', 'REDACTED blocks', '余辉舰队。' + BOUNTY_HINT),
    8712: (
        'CBRemnantStation1$text',
        'REDACTED warnings',
        '霸主发布的余辉空间站悬赏。区分 $Rank 和 $rank。' + BOUNTY_HINT,
    ),
    9421: (
        'fwtOpenCommRemnantAggroPay$text',
        'transfer to [target_fleet]',
        '有偿且敌对的分支。旧译转账目标缺方括号。'
        '保留 $fwt_thingDesc 和 $fwt_payment，'
        '勿将正文变量换成高亮脚本中的实体变量。',
    ),
}

RECHECK = {
    **DISPLAY_RECHECK,
    **OPTION_RECHECK,
    **FOLLOWUP_RECHECK,
    13034: (
        'gaDHOjustFoundArray5$text',
        '$PlayerSirOrMadam.',
        '与 gaDHOjustFoundArray2 联审首句称谓，保留 $PlayerSirOrMadam 的大写 P。'
        '区分两个拒绝分支的末段，不改同行坐标脚本。',
    ),
    740: (
        'StrandedInDeepSpace2$script',
        'SetTextHighlights "Transverse Jump"',
        '与改源正文联审跳跃能力名及高亮词界，勿带入旧正文残留的右花括号。',
    ),
    804: (
        'marketPostOpenNoTrade$script',
        'transponder turned off',
        '与同行正文联审应答器高亮。保留命令后的双空格、交易模式和停靠派发。',
    ),
    808: (
        'marketPostOpenNoTradeOffOpen$script',
        'turning off your transponder',
        '与同行正文联审应答器高亮，区分另一条拒绝停靠提示。保留双空格及控制行。',
    ),
    1424: (
        'sal_tutorial_storyPointUse1$script',
        'appropriate option',
        '第二段旧译能命中高亮，但残留花括号。核对操作顺序、故事点颜色和词界。',
    ),
    1466: (
        'pods_stabilizeSel$script',
        'will destabilize the orbit',
        '旧译第二处高亮紧贴汉字，未命中。核对 $stabilizeDays 与短语的顺序及词界，'
        '保留成本检查。',
    ),
    1529: (
        'lppHookCurateInfoDump$script',
        "Pilgrim's Path",
        '与同行正文两处同名短语联审。保留单个高亮参数，不增补参数。',
    ),
    6586: (
        'gaATGgetScanner5$script',
        'Highlight "Janus Device"',
        '联审设备名称高亮及接收提示，区分正文称呼与小字，保留任务阶段和计数。',
    ),
    6587: (
        'gaATGgetScanner5$text',
        'Janus Device',
        '旧译设备名后残留右花括号。核对引号、词界和同行高亮。',
    ),
    8063: (
        'gaTJPlanetContactHaveTJ$script',
        'SetTextHighlights "Transverse Jump"',
        '与同行正文联审能力名高亮。保留舰队触发、注释与 AddAbility 参数。',
    ),
    8650: (
        'extrOfferTextBar2$script',
        'Highlight "pirates"',
        '原版正文报酬在 pirates 之前，按脚本顺序会漏亮报酬。'
        '联审词序和颜色，保留变量及地图调用。',
    ),
    8659: (
        'extrOfferTextContact3$script',
        'Highlight "Pathers"',
        '联审正文与三处高亮的顺序及配色。地图标题旧译在 $extr_marketName 后多出空格。',
    ),
    10590: (
        'sdtuPatrolOptionMutiny$script',
        'without a fight',
        '旧提示遗漏 without a fight，联审同行选项和故事点日志，保留两处动作 ID。',
    ),
    11750: (
        'ttMakeDealOptSelContactArroyo2$script',
        'increased accessibility',
        '联审同行正文的市场属性短语及高亮词界。',
    ),
    7471: (
        'gaDAMissionReturn$text',
        'He considers for a moment',
        '保留独立的 OR 行。备选二把固定人称换成了变量，核对数据板及物件名后的感叹。',
    ),
    8608: (
        'ssatBlurbBar$text',
        'perfect posture',
        '旧译重复使用 $ssat_manOrWoman；核对坐姿，以及点头动作的不确定语气。',
    ),
    8610: (
        'ssatBlurbBarUW$text',
        'nursing a drink',
        '旧译重复使用 $ssat_manOrWoman；核对饮酒动作，以及点头动作的不确定语气。',
    ),
    9088: (
        'AVIPTtextBar2$text',
        '$avipt_marketName',
        '旧译目的地后多出右花括号。原脚本重复高亮报酬，勿重复写金额。联审选项，勿改地图标题。',
    ),
    10121: (
        'ZGRstartPitch0OMKIb$script',
        'Highlight "Onslaught Mk.I"',
        '仅复核高亮参数与正文中的舰级名称，保留赋值、到期值和 FireBest。',
    ),
    10122: (
        'ZGRstartPitch0OMKIb$text',
        'Onslaught Mk.I',
        '核对旧译“那所”的量词及舰级名称的高亮词界。',
    ),
    11192: (
        'anhDiktatPatrolGreetingAgain$text',
        'knowing you know',
        '核对双方知道对方知情的层次、两处 $heOrShe 及旧译“说到”的用字。',
    ),
    11215: (
        'anhDiktatPatrolMixedEnd$text',
        'hisOrHer bridge crew',
        '核对 now、“说到”和军官人称。仅交出一人，区分 $personRank 和 $PersonRank。',
    ),
    11217: (
        'anhDiktatPatrolBothEnd$text',
        'and his accomplice',
        '核对 now 的时间含义、旧译“说到”的用字和军官人称。注意同伙与机器人的不同身份。',
    ),
    11487: (
        'pirateStationKingBusinessSelUntrusted$script',
        'Highlight "10% of the gross income"',
        '高亮短语须与正文匹配。保留百分比及下行 FireAll。',
    ),
    11488: (
        'pirateStationKingBusinessSelUntrusted$text',
        '10% of the gross income',
        '核对旧译中包围分成比例的花括号及高亮词界，与同行脚本联审。',
    ),
    12284: (
        'pk_executorInsistSel2$script',
        'Highlight "one week"',
        '只核对高亮参数，勿改声望、时限及 $removeSpecialModifications = false。',
    ),
    12285: (
        'pk_executorInsistSel2$text',
        'one week',
        '旧译时限带花括号，高亮未命中。联审同行脚本，注意本分支含 power armor。',
    ),
    12287: (
        'pk_executorSpecialSel$script',
        'Highlight "one week"',
        '只核对高亮参数，勿改声望、时限及 $removeSpecialModifications = true。',
    ),
    12288: (
        'pk_executorSpecialSel$text',
        'demeaning extortion',
        '旧译时限带花括号，高亮未命中。联审同行脚本，注意与一般请求分支的措辞差异。',
    ),
    12792: (
        'gaDHOhookStart$script',
        'Highlight "message for you"',
        '联审同行消息提示的高亮短语和词界，保留命令和双引号。',
    ),
    12793: (
        'gaDHOhookStart$text',
        'message for you',
        '旧译消息提示带花括号，核对高亮词界，保留 $shipOrFleet 和 $PlayerSirOrMadam。',
    ),
    12869: (
        'gaDHOvisitElekAskPatron3$text',
        'Zunya Glamor-Rotanev',
        '姓名后残留右花括号，核对姓名高亮词界及末段的语序。',
    ),
    13138: (
        'gaDHOvisitElekAltPayment100k$text',
        '75,000',
        '旧译金额后残留右花括号，高亮需匹配 75,000，保留 $playerSirOrMadam。',
    ),
    **WITHDRAWN_TEXT,
    4841: (
        'mercs_leavingInitial$text',
        'high-priority call',
        '与新增脚本一起审核。旧译高亮短语两侧紧贴汉字，原生渲染零命中。',
    ),
    7861: (
        'GABAPatherMainOptions$script',
        'Bluffed Pather',
        '核对同行者身份与安抚话术，旧译误作恐吓。保留物品变量及脚本参数。',
    ),
    7888: (
        'GABAPirateMainOptions$script',
        'Bluffed pirate',
        '核对下游玩笑与吹捧话术，旧译误作恐吓。注意物品变量和尾部空格。',
    ),
    7997: (
        'GARRPirateMainOptions$script',
        'Bluffed pirate kidnapper',
        '核对欺瞒对象和赎人语境，统一日志与突袭目标中的人物称谓。',
    ),
    8513: (
        'dcomOpenMarket$script',
        'Raid designated warehouse',
        '核对 warehouse 所指的具体任务目标，旧译过于笼统。',
    ),
    9145: (
        'rdsmDecivInteractionRaidOptions$script',
        'swap the datacore',
        '核对 swap 和 retrieve 的区别，旧译遗漏替换动作。',
    ),
    7423: (
        'gaDataMissionTextDeciv$text',
        'take on a spaceship',
        '核对能否对付飞船与可否在舰上搭载的区别，以及伤亡、表情描述。',
    ),
    7464: (
        'gaDAMissionTextBasic$text',
        "I guess it's in the ship?",
        '旧译第二段缺起始引号，核对引语和叙述边界。',
    ),
    7557: (
        'gaCOMissionTextBasicPulsar$text',
        'sweep',
        '结合仪器和轨道观测任务核对 sweep，旧译误作清扫。',
    ),
    8476: (
        'proComDeliverGreeting$text',
        'yes, it says here',
        '核对 yes 的肯定语气，旧译误作否定。',
    ),
    8555: (
        'cpcOfferTextContact1$text',
        'a million-credit smile',
        '核对笑容的比喻，原文没有放贷人身份。',
    ),
    8557: (
        'cpcOfferTextBar1$text',
        'let me waste no time in laying out terms',
        '核对是否马上说明条件，旧译把不耽搁说成不花时间陈述条件。',
    ),
    4512: (
        'CMSNResignAskToConfirm_default$text',
        '$TheFaction needs',
        '核对 needs 与 rely on 的关系及势力变量大小写。',
    ),
    5435: (
        'gaFCFikenhildBioneAstart$text',
        'Unless she thought the teacher was wrong',
        '核对学习表现、对老师的异议及引语断句。',
    ),
    7351: (
        'asebMeetDo$text',
        'run jobs by the finance office',
        '核对财务部门与任务的关系、见面语境及院长称呼间距。',
    ),
    7654: (
        'gaProbeConfront$text',
        'ours fair and square',
        '核对打捞权语境下的物品归属及代词。',
    ),
    7662: (
        'gaProbeConfrontAfter$text',
        'ours fair and square',
        '与 gaProbeConfront 对照，核对打捞权与物品归属。',
    ),
    7668: (
        'gaProbeConfrontAfter3$text',
        'signs off',
        '核对通讯结束时的动作，旧译误作签字。',
    ),
    7726: (
        'gaVIPReturnToHubGoHostile$text',
        'Finally, the dam breaks.',
        '旧译写死男性，与后文动态人物代词冲突。',
    ),
    9389: (
        'fwtAcceptPirates$text',
        'why back in-',
        '核对末句追忆往事的语气和通讯中断位置。',
    ),
    10163: (
        'ZGRstartPitch6a$text',
        'we have people for that',
        '核对后句 they 指代前文的人员。',
    ),
    1338: (
        'ome_askSkillsSelNoSkillAdmin$script',
        'capable administrator',
        '核对管理员称谓与 $heOrShe 次数。',
    ),
    1340: (
        'ome_askHireSelMerc$script',
        '$ome_salary credits',
        '核对月薪单位、段首空格和高亮顺序，保留 ^n。',
    ),
    4864: (
        'psi_disableIfCanNotPay$script',
        '$psi_playerCredits on hand.',
        '余额变量自带 ¢，留意重复单位和句末标点。',
    ),
    7717: (
        'gaVIPMercOption6$script',
        'looking to kidnap',
        '核对意图绑架者和受骗者的关系。',
    ),
    8757: (
        'LOCRMofferTransportCrewCheck$script',
        '$player.crewRoomStr',
        '保留斜线及人数先后顺序，核对两处高亮。',
    ),
    8945: (
        'LOCRLjudgeOptionLast$script',
        'The true Luddic Path',
        '旧译引号导致提示截断，核对术语及高亮。',
    ),
    9339: (
        'ddroOfferTextContact1$script',
        'Destination:',
        '核对地图前缀，与同任务 ddroOfferTextBar1 对照。',
    ),
    9382: (
        'fwtOpenCommPirates$script',
        'to keep $entity.fwt_thing',
        '核对 keep 的含义及变量边界。',
    ),
    9391: (
        'fwtOpenCommPatherAggroNoPay$script',
        'Bluffed Pather',
        '注意日志中动作、对象及物品归属。',
    ),
    11791: (
        'lcSacredProtectorsGiveSuppliesFaith$script',
        '$SP_supplies units',
        '核对数量与单位末端的高亮词界。',
    ),
    12665: (
        'bqfsAskForSuppliesOptAgainCheck$script',
        '$daysLeft days',
        '天数与势力依次匹配高亮和颜色，不可颠倒。',
    ),
    10166: (
        'ZGRstartPitch7$text',
        'Early Domain.',
        '核对 Early Domain 的时间关系；RC8 旧译把它理解成早于该时期。',
    ),
}


BRACE_RECHECK = braces.review_specs()
_require(
    BRACE_RECHECK.keys().isdisjoint(RECHECK | REVISIONS | REVIEW_NOTES),
    '旧高亮复审与已有清单重叠',
)
RECHECK.update(BRACE_RECHECK)

_require(
    dialogue.SPECS.keys().isdisjoint(RECHECK | REVISIONS | REVIEW_NOTES),
    '同源对话复审重复登记',
)
RECHECK.update(dialogue.SPECS)

APOSTROPHE_BYTES = {7351: 1, 7423: 2, 7439: 1, 7464: 2, 7557: 1}


def normalized_cell(value: str) -> str:
    # CsvFile 转义发生在解析 CSV 之前；已拆列的 0x93 和 0x94 各对应一个双引号。
    return replace_weird_chars(
        value.replace('\udc93', '"').replace('\udc94', '"')
    ).replace('\\n', '^n')


def verify_review(
    row: dict,
    previous: dict,
    source: str,
    translated: str,
    target: str,
    current: str,
    *,
    index: int,
) -> tuple[str, str]:
    """Fail closed when the canonical record, its proof or the live cell moves."""
    revised = index in REVISIONS
    suffix, phrase, note = (REVISIONS if revised else RECHECK)[index]
    key = 'rules.csv#' + suffix
    if index in APOSTROPHE_BYTES:
        _require(
            current == target == source
            and target.count('\udc92') == APOSTROPHE_BYTES[index],
            f'{key}: RC8/RC9 单引号字节变化',
        )
        source = current = target = replace_weird_chars(target)
    script = suffix.endswith('$script')
    if script:
        source, translated, target, current = (
            value.replace('\\n', '^n')
            for value in (source, translated, target, current)
        )
    status = (
        'changed_source'
        if revised
        else 'review_rule_action_or_markup'
        if script or suffix.endswith('$options')
        else 'same_key_same_source_candidate'
    )
    _require(
        row['key'] == previous['key'] == key
        and row['kind'] == 'csv'
        and row['path'] == RULES
        and row['status'] == status
        and row['resolution']['status'] == 'pending'
        and row['source'] == previous['original'] == source
        and row['translation'] == previous['translation'] == translated
        and previous['stage'] == (5 if index in REVIEWED_STAGE_FIVE else 1)
        and bool(translated)
        and row['target'] == current == target
        and phrase in target
        and (target != source) == revised,
        f'{key}: 复核来源、回执状态或原文变化',
    )
    return key, note


def verify_review_note(
    index: int,
    row: dict,
    previous: dict,
    old: dict,
    loc: dict,
    stock: dict,
    current: dict,
) -> tuple[str, str]:
    """Verify the RC8 source and translation, RC9 target and unchanged pending cell."""
    suffix, note = REVIEW_NOTES[index]
    rid, field = suffix.split('$')
    key = 'rules.csv#' + suffix
    changed = field != 'text'
    original = normalized_cell(old[field])
    target = normalized_cell(stock[field])
    _require(
        row['key'] == previous['key'] == key
        and row['kind'] == 'csv'
        and row['path'] == RULES
        and row['status']
        == ('changed_source' if changed else 'same_key_same_source_candidate')
        and row['resolution']
        == {'status': 'pending', 'target': None, 'additional_targets': []}
        and row['source'] == previous['original'] == original
        and row['translation'] == previous['translation'] == normalized_cell(loc[field])
        and previous['stage'] == (5 if index == 809 else 1)
        and bool(row['translation'])
        and bool(target.strip())
        and row['target'] == target
        and (original != target) == changed
        and stock[field] == current[field]
        and stock['id'] == current['id'] == rid
        and stock['conditions'] == current['conditions']
        and stock['trigger'] == current['trigger']
        and 'isDevMode' not in stock['conditions']
        and not rid.upper().startswith('DEV'),
        f'#{index} {key}: 复审来源、入口、回执或目标漂移',
    )
    return key, note


def verify_league_routes(rows: dict[str, dict[str, str]]) -> None:
    """Keep the shared action distinct from the membership-only option."""
    action = 'bffi_mpBuyerHub3OptDemarch'
    member = rows['BFFImpBuyerHub3OptB']
    colony = rows['BFFImpBuyerHub3OptBv2']
    receiver = rows['BFFImpBuyerHub3OptDemarch']
    _require(
        member['trigger'] == colony['trigger'] == 'BFFImpBuyerHub3Opts'
        and member['conditions'] == '!$madeArgDemarch\n$player.isLeagueMember'
        and colony['conditions']
        == '!$madeArgDemarch\n!$player.isLeagueMember\n$player.numColonies > 0'
        and member['options']
        == action
        + ':"Surely my status as a fellow demarchon of the League means something."'
        and colony['options'].partition(':')[0] == action
        and receiver['trigger'] == 'DialogOptionSelected'
        and receiver['conditions'] == '$option == ' + action
        and 'FireAll BFFImpBuyerHub3Opts' in receiver['script'].splitlines(),
        '#3554 联盟成员选项或同动作分支漂移',
    )
    entry = rows['cmsn_meetsCriteria']
    speech = rows['CMSNTextSuitedPart1_persean']
    paragraphs = speech['text'].split('\n\n')
    _require(
        entry['trigger'] == 'DialogOptionSelected'
        and entry['conditions']
        == '$option == cmsn_askCommission\nCommission playerMeetsCriteria'
        and entry['script'] == 'FireBest CMSNTextSuitedPart1'
        and speech['trigger'] == 'CMSNTextSuitedPart1'
        and speech['conditions'] == '$faction.id == persean'
        and not speech['script']
        and len(paragraphs) == 3
        and all(re.fullmatch(r'"[^"\n]+"', part) for part in paragraphs)
        and not any(c in speech['text'] for c in '[]'),
        '#4551 联盟委任入口、段落引号或方括号漂移',
    )


def verify_display_review(
    index: int, text: str, translation: str, row: dict[str, str]
) -> None:
    """Verify why a same-source cell needs review; never auto-repair the original."""
    if index in (5193, 5195):
        valid = (
            row['trigger'] == 'DialogOptionSelected'
            and row['conditions']
            == '$option == gaKA_patrol' + ('Refuse' if index == 5193 else 'Cut')
            and '$ranks' in VARIABLE.findall(text)
            and '$rank' in VARIABLE.findall(translation)
            and '$ranks' not in VARIABLE.findall(translation)
        )
    elif index in (1073, 1074, 1076):
        marker = DISPLAY_RECHECK[index][1]
        valid = (
            row['trigger'] == 'OpenCommLink'
            and row['conditions'].splitlines()
            == [
                '$faction.id == remnant score:1000',
                {
                    1073: '$faction.friendlyToPlayer',
                    1074: '$entity.isHostile',
                    1076: '$faction.neutralToPlayer',
                }[index],
            ]
            and marker in text
            and text.count('\nOR\n') == translation.count('\nOR\n') == 1
        )
    elif index == 9421:
        valid = (
            row['trigger'] == 'OpenCommLink'
            and {'$entity.fwt_aggressive', '$entity.fwt_payment > 0'}
            <= set(row['conditions'].splitlines())
            and 'Highlight $entity.fwt_payment' in row['script'].splitlines()
            and text.count('[') == 6
            and translation.count('[') == 5
        )
    else:
        valid = (
            '[' not in text
            and ']' not in text
            and '[' in translation
            and ']' in translation
        )
        if index in (1078, 1475, 6348, 6960):
            trigger, condition = {
                1078: ('OpenCommLink', '$faction.id == derelict score:1000'),
                1475: ('DialogOptionSelected', '$option == lpp_hookStart2'),
                6348: ('DialogOptionSelected', '$option == gaPZ_hegHub3'),
                6960: ('OpenInteractionDialog', '$global.gaATG_useJanusPrototype'),
            }[index]
            valid = (
                valid
                and row['trigger'] == trigger
                and condition in row['conditions'].splitlines()
            )
        if index in (8709, 8710, 8712):
            creator = {8709: 'CBDerelict', 8710: 'CBRemnant', 8712: 'CBRemnantStation'}[
                index
            ]
            valid = (
                valid
                and row['trigger'] == creator + 'OfferDesc'
                and row['conditions']
                == ('$personFaction.id == hegemony' if index == 8712 else '')
                and row['script'] == 'Highlight $bcb_dist $bcb_reward $bcb_days'
                and all(
                    VARIABLE.findall(text).count(v) == 1
                    for v in row['script'].split()[1:]
                )
            )
    _require(valid, f'#{index} 显示复审的变量、标记或入口漂移')


def review_entries(
    core: Path, layer: Path, audit: Path, work: Path
) -> tuple[list[String], list[String]]:
    ledger = json.loads(
        (audit / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    old, loc, stock, current = [
        rule_rows(read_rules_file(root / RULES))
        for root in (REPO / 'original', REPO / 'localization', core, layer / 'overlay')
    ]
    previous = CsvFile.read_json_strings(
        REPO / 'para_tranz/output' / Path(RULES).with_suffix('.json')
    )
    prior = {entry.key: entry.as_dict() for entry in previous}
    _require(
        len(ledger) == 17847 and len(prior) == len(previous), '旧盘点或旧项目键异常'
    )
    from para_tranz.temporary_scripts.rc9_imoinu_extensions.guards import (
        HELD_REUSABLE_ITEM as back,
    )

    try:
        mk1.verify_export_terms(old, loc, stock, current, list(prior.values()))
    except mk1.ExportRejected as exc:
        raise ExportRejected(str(exc)) from exc
    key = back.target_key[2]
    source = ledger[back.inventory_index]
    _require(
        source['key'] == back.claimed_source_key[2]
        and source['resolution']['status'] == 'pending'
        and source['target'] == ''
        and key not in prior
        and stock[back.target_rule_id]['options']
        == current[back.target_rule_id]['options']
        == back.target_source,
        'Imoinu 返回项拆分来源或动作漂移',
    )
    notes = {key: 'RC8 多行菜单拆出，动作 ID 已改，旧菜单未核销，须单独确认。'}
    selected = {back.target_rule_id}
    withdrawn = {ledger[i]['resolution']['status'] for i in WITHDRAWN_TEXT}
    _require(withdrawn in ({'verified_write'}, {'pending'}), '高亮撤回状态不一致')
    historical = withdrawn == {'verified_write'}
    held_options = {item.index: item for item in load_options_review().held}
    _require(held_options.keys() == OPTION_RECHECK.keys(), '九格选项复审清单漂移')
    for table in (stock, current):
        dialogue.verify_routes(table)
        braces.verify_response(table)
        verify_league_routes(table)
    for index, (suffix, _, _) in (REVISIONS | RECHECK).items():
        if historical and index in WITHDRAWN_TEXT:
            _require(ledger[index]['key'] == 'rules.csv#' + suffix, '撤回前旧键漂移')
            continue
        rid, field = suffix.split('$')
        selected.add(rid)
        key, note = verify_review(
            ledger[index],
            prior['rules.csv#' + suffix],
            old[rid][field],
            loc[rid][field],
            stock[rid][field],
            current[rid][field],
            index=index,
        )
        _require(
            all(
                stock[rid][c] == current[rid][c]
                for c in ('id', 'trigger', 'conditions')
            )
            and 'isDevMode' not in stock[rid]['conditions']
            and not rid.upper().startswith('DEV'),
            f'{rid}: 复审规则入口漂移',
        )
        if index in dialogue.SPECS or index == 2695:
            for table in (stock, current):
                dialogue.verify_evidence(
                    index, table[rid], ledger[index]['translation']
                )
        if index in DISPLAY_RECHECK:
            for table in (stock, current):
                verify_display_review(
                    index,
                    ledger[index]['source'],
                    ledger[index]['translation'],
                    table[rid],
                )
        if index in braces.SITES:
            braces.verify_body(
                index, ledger[index]['translation'], stock[rid], current[rid]
            )
        _require(key not in notes, f'{key}: 复核清单重键')
        if index in held_options:
            item = held_options[index]
            _require(
                key == item.key
                and ledger[index]['target'] == item.expected_options
                and ledger[index]['translation'] == item.old_translation,
                f'{key}: 留审选项与既有专题不符',
            )
        if index in REVISIONS:
            _require(
                not any(entry.original == stock[rid][field] for entry in previous),
                f'{rid}: 改源格找到旧词条',
            )
        notes[key] = note
    for index, (suffix, _) in REVIEW_NOTES.items():
        rid, _ = suffix.split('$')
        key, note = verify_review_note(
            index,
            ledger[index],
            prior['rules.csv#' + suffix],
            old[rid],
            loc[rid],
            stock[rid],
            current[rid],
        )
        _require(key not in notes, f'{key}: 复核清单重键')
        selected.add(rid)
        notes[key] = note
    validate_manifest()
    for item in RETRANSLATE_ITEMS:
        rid = item.csv_id
        row = ledger[item.tsv_index]
        target = stock[rid]['text']
        if item.tsv_index == 7415:
            _require(target.endswith('\udc93'), f'{rid}: 末尾引号字节变化')
        _require(
            row['key'] == item.key == f'rules.csv#{rid}$text'
            and item.key not in notes
            and row['kind'] == 'csv'
            and row['path'] == RULES
            and row['status'] == 'changed_source'
            and row['resolution']['status'] == 'pending'
            and row['source']
            == prior[item.key]['original']
            == normalized_cell(old[rid]['text'])
            and row['translation']
            == prior[item.key]['translation']
            == normalized_cell(loc[rid]['text'])
            and row['target'] == normalized_cell(target) != row['source']
            and bool(target)
            and target == current[rid]['text']
            and 'isDevMode' not in stock[rid]['conditions']
            and not rid.upper().startswith('DEV'),
            f'{item.key}: 实质改源键、状态或原文变化',
        )
        selected.add(rid)
        notes[item.key] = review_note(item, stock[rid])
    for table in (stock, current):
        for rid in ('asebScholarshipPitch', 'asebScholarshipPitchAgainSel'):
            _require(
                table[rid]['script'] == stock[rid]['script']
                and table[rid]['script'].endswith(
                    'Highlight "100,000" "$player.creditsStrC"'
                ),
                f'{rid}: 余额高亮脚本变化',
            )
        volturn = table['ImoinuUmbraGoVolturn']
        zgr = table['ZGRstartPitch7']
        _require(
            volturn['trigger'] == zgr['trigger'] == 'DialogOptionSelected'
            and volturn['conditions'] == '$option == imoinu_goVolturn'
            and volturn['script'] == 'FireAll ImoinuUmbraGoOpts'
            and 'imoinu_goVolturn:' in table['ImoinuKatoUmbraSalute2a']['options']
            and zgr['conditions'] == '$option == zgr_makePitch7'
            and zgr['script'] == '$global.gaDHO_zgrHintedButDidNotNameThreat = true'
            and '早于 人之领 时期' in loc['ZGRstartPitch7']['text'],
            '改源或复审入口漂移',
        )
    loader = CsvFile(
        Path(RULES),
        'id',
        {'text', 'options', 'script'},
        original_path=core / RULES,
        translation_path=work / 'no-translation.csv',
    )
    loader.original_id_data = {
        k: row for k, row in loader.original_id_data.items() if k[0] in selected
    }
    revised, held = [], []
    for entry in loader.get_strings():
        if entry.key not in notes:
            continue
        rid, field = entry.key.removeprefix('rules.csv#').split('$')
        _require(
            entry.original == normalized_cell(stock[rid][field]),
            f'{rid}: 复核原文回读变化',
        )
        entry.context = (
            '版本：0.98.5a-RC9 '
            + entry.context.split(' ', 1)[1]
            + '\n'
            + notes[entry.key]
        )
        (
            held
            if rid in old and entry.original == normalized_cell(old[rid][field])
            else revised
        ).append(entry)
    _require(
        len(revised) == len(REVISIONS) + 1 + len(RETRANSLATE_ITEMS) + 14
        and len(held) == len(RECHECK) + 84 - (len(WITHDRAWN_TEXT) if historical else 0),
        '改源或复审词条缺失',
    )
    return revised, held


def coverage_sites(group: Mapping[str, Sequence[str]]) -> set[tuple[str, str]]:
    sites = {(rid, col) for col, ids in group.items() for rid in ids}
    _require(len(sites) == sum(map(len, group.values())), '补查清单重键')
    return sites


def coverage_note(row: dict[str, str], field: str) -> str:
    value = row[field]
    notes = []
    if field == 'options':
        notes.append('保留每行的动作 ID、优先级、注释和顺序。')
    if field == 'script':
        if row['id'] in coverage.TITLE_ASSIGNMENTS:
            notes.append(
                '只译等号右侧的两处称谓，不加首尾空格。保留变量大小写与行尾 0。'
            )
        else:
            notes.append('仅处理显示参数，保留命令、动作 ID、控制值与调用顺序。')
    if field == 'text':
        branches = value.split('\nOR\n')
        if len(branches) > 1:
            notes.append(f'保留 {len(branches)} 个候选分支和独立成行的 OR。')
        if '* * *' in value:
            notes.append('保留 * * * 分隔行。')
    if field in ('text', 'script') and re.search(
        r'(?m)^(?:SetTextHighlights|Highlight)\s', row['script']
    ):
        notes.append('与同行正文和脚本联审，按变量替换后的顺序和词界核对高亮。')
    if variables := VARIABLE.findall(value):
        notes.append('逐项保留变量：' + '、'.join(variables) + '。')
    if field != 'script' and value.count('"') % 2:
        notes.append('原文双引号为奇数，核对引语范围。')
    if hint := coverage.HINTS.get(row['id']):
        notes.append(hint)
    return ''.join(notes)


def verify_new_cell(
    row: dict, candidate: dict, field: str, legacy: str, prior: dict | None
) -> None:
    rid = row['id']
    value = row[field]
    _require(
        bool(value.strip())
        and all(
            row[c] == candidate[c]
            for c in ('id', 'trigger', 'conditions', 'notes', field)
        )
        and 'isDevMode' not in row['conditions']
        and not rid.lower().startswith('dev'),
        f'{rid}${field}: 补查字段或入口漂移',
    )
    if field == 'script' and rid in coverage.CONTROL_TO_DISPLAY:
        _require(
            prior is not None
            and prior['stage'] == 5
            and prior['original'] == prior['translation'] == normalized_cell(legacy)
            and bool(legacy)
            and coverage.CONTROL_TO_DISPLAY[rid] in value.splitlines()
            and legacy != value,
            f'{rid}: 原纯控制脚本或新增显示命令漂移',
        )
    else:
        _require(not legacy.strip() and prior is None, f'{rid}${field}: 已有旧词条')
    if field == 'script' and rid in coverage.TITLE_ASSIGNMENTS:
        condition, script = coverage.TITLE_ASSIGNMENTS[rid]
        _require(
            row['trigger'] == rid[:-1]
            and row['conditions'] == condition
            and value == script,
            f'{rid}: 称谓赋值、期限或委任条件偏离',
        )
    elif field == 'script':
        _require(
            bool(
                re.search(
                    r'(?m)^(?:AddText(?:Small)?|SetTooltip|SetStoryOption|'
                    r'Highlight|SetTextHighlights|MarketCMD addUnrest) [^\n]*"[A-Za-z]',
                    value,
                )
            ),
            f'{rid}: 脚本缺少可见参数',
        )


def coverage_entries(
    core: Path, layer: Path, work: Path, covered: set[str]
) -> list[String]:
    groups = [
        coverage_sites(g)
        for g in (
            coverage.DRAFT,
            coverage.REUSE,
            coverage.HOLD,
            coverage.EXCLUDE,
            coverage.DEV,
        )
    ]
    sites = set().union(*groups)
    _require(
        len(sites) == 926 and list(map(len, groups)) == [558, 118, 18, 56, 176],
        '补查分组重叠或数量不符',
    )
    old, stock, current = [
        rule_rows(read_rules_file(d / RULES))
        for d in (REPO / 'original', core, layer / 'overlay')
    ]
    prior = {
        e.key: e.as_dict()
        for e in CsvFile.read_json_strings(
            REPO / 'para_tranz/output' / Path(RULES).with_suffix('.json')
        )
    }
    # 从全表反推新增正文和选项。脚本仅取逐项核实的显示命令。
    unmatched = {
        (rid, col)
        for rid, row in stock.items()
        for col in ('text', 'options')
        if not old.get(rid, {}).get(col, '').strip()
        and any(
            line.strip() and not line.lstrip().startswith('#')
            for line in row[col].splitlines()
        )
        and f'rules.csv#{rid}${col}' not in covered
    }
    expected = {
        (rid, col)
        for rid, col in sites
        if col != 'script' and f'rules.csv#{rid}${col}' not in covered
    }
    _require(
        unmatched == expected,
        f'补查正文或选项全集偏离：{sorted(unmatched ^ expected)[:5]}',
    )
    selected = {rid for rid, _ in groups[0]}
    loader = CsvFile(
        Path(RULES),
        'id',
        {'text', 'options', 'script'},
        original_path=core / RULES,
        translation_path=work / 'absent.csv',
    )
    loader.original_id_data = {
        k: r for k, r in loader.original_id_data.items() if k[0] in selected
    }
    result = []
    for entry in loader.get_strings():
        rid, col = entry.key.removeprefix('rules.csv#').split('$')
        if (rid, col) not in groups[0]:
            continue
        row = stock[rid]
        verify_new_cell(
            row, current[rid], col, old.get(rid, {}).get(col, ''), prior.get(entry.key)
        )
        _require(
            entry.key not in covered and entry.original == normalized_cell(row[col]),
            f'{entry.key}: 已有结果或原文回读漂移',
        )
        entry.context = '版本：0.98.5a-RC9 ' + entry.context.split(' ', 1)[1]
        if note := coverage_note(row, col):
            entry.context += '\n' + note
        result.append(entry)
    _require(len(result) == len(groups[0]), '补查导出缺键')
    return result


def check_followup_scope(draft: set[str], recheck: set[str]) -> None:
    from para_tranz.temporary_scripts.rc9_script_followup_reuse.guards import (
        REVIEW_INDEXES,
        SPECS,
    )

    scope = {s.key_str for s in SPECS}
    approved_review = {
        s.key_str
        for s in SPECS
        if s.disposition == 'held' and s.index in FOLLOWUP_RECHECK
    }
    _require(
        FOLLOWUP_RECHECK.keys() == REVIEW_INDEXES
        and len(approved_review) == 3
        and draft.isdisjoint(scope)
        and (recheck & scope) == approved_review,
        '后续脚本仅允许三处旧译语义问题进入复审',
    )


def check_elek_scope(keys: set[str]) -> None:
    # 专题已核对可达性，补查不得重新带入不可达分支。
    scope = {
        f'rules.csv#{rid}${field}'
        for rid in elek.TARGET_RULE_IDS
        for field in ('text', 'options', 'script')
    }
    drift = (keys & scope) ^ elek.EXPORT_KEYS
    _require(not drift, f'Elek 通讯合并范围漂移：{sorted(drift)}')


def check_disjoint(entries: list[String], receipts: set[str]) -> None:
    keys = {entry.key for entry in entries}
    excluded = {k[2] for k in (*mk1.TEXT_PAIR, *mk1.HELD_RECEIPT_KEYS)}
    _require(keys.isdisjoint(excluded), 'Mk.I 成对复用或不可达项不得导出')
    _require(
        len(entries) == len(keys) and keys.isdisjoint(receipts), '草稿重复或已写入'
    )
    _require(
        all(
            entry.original
            and not entry.translation
            and entry.stage == 0
            and entry.context.startswith('版本：0.98.5a-RC9 ')
            for entry in entries
        ),
        '草稿版本、原文或翻译状态异常',
    )


def build(core: Path, layer: Path, audit: Path, output: Path) -> None:
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    output = output.resolve()
    _require(
        output.is_relative_to(temp)
        and not output.exists()
        and output.parent.is_dir()
        and not any(
            output.is_relative_to(p.resolve()) for p in (core, layer, audit, REPO)
        ),
        '仅允许新 TEMP 目录',
    )
    rel = Path(RULES).with_suffix('.json')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        base, _ = export(core / RULES, layer, work / 'base')
        extra = export_imoinu_terms(core, layer, audit, work / 'extra')
        revised, held = review_entries(core, layer, audit, work)
        entries = (
            CsvFile.read_json_strings(base)
            + CsvFile.read_json_strings(Path(str(extra['draft'])))
            + revised
        )
        receipts = json.loads(
            (layer / 'verified-mapped.json').read_text(encoding='utf-8')
        )
        summary = json.loads((audit / 'summary.json').read_text(encoding='utf-8'))
        _require(summary['write_receipts'] == len(receipts), '候选回执与审计基线不匹配')
        written = {
            k for kind, path, k, _ in receipts if kind == 'csv' and path == RULES
        }
        entries += coverage_entries(
            core, layer, work, written | {e.key for e in entries + held}
        )
        check_disjoint(entries + held, written)
        check_elek_scope({e.key for e in entries + held})
        check_followup_scope({e.key for e in entries}, {e.key for e in held})
        for name, batch in [('draft', entries), ('recheck', held)]:
            dest = work / 'result' / name / rel
            CsvFile.write_json_strings(dest, batch)
            _require(
                CsvFile.read_json_strings(dest) == sorted(batch, key=lambda e: e.key),
                f'{name}: 合并回读失败',
            )
        (work / 'result').rename(output)
    print(f'新增或改源 {len(entries)}，同源旧译复审 {len(held)}：{output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('core', 'layer', 'audit', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    build(**vars(parser.parse_args()))
