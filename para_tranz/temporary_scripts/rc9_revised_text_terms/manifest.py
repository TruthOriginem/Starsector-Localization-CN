"""Audited 102-item classification manifest for subcat=changed_text_substantive."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Disposition = Literal[
    'retranslate',
    'reusable',
    'excluded_terms_draft',
    'excluded_obsolete',
]


@dataclass(frozen=True)
class AuditItem:
    """Single audited cell from pending_1289_classified (changed_text_substantive)."""

    tsv_index: int
    key: str
    csv_id: str
    disposition: Disposition
    diff_summary: str
    hint: str
    visibility_note: str


ITEMS: tuple[AuditItem, ...] = (
    AuditItem(
        tsv_index=1018,
        key='rules.csv#greetingDiktatHostileStronger$text',
        csv_id='greetingDiktatHostileStronger',
        disposition='retranslate',
        diff_summary=(
            '第3个 OR 分支首段新增 "The comms flicker into being."，星域补作 "Perse'
            'an Sector"，并改为 $post 冷笑发言。'
        ),
        hint=(
            '保留 4 段 OR 结构与变量 $personRank、$PersonRank、$personName、'
            '$post；核对第3分支新增 $post。'
        ),
        visibility_note='OpenCommLink 辛达强权敌对且势均力敌或更强时触发。',
    ),
    AuditItem(
        tsv_index=1020,
        key='rules.csv#greetingDiktatNeutral$text',
        csv_id='greetingDiktatNeutral',
        disposition='retranslate',
        diff_summary=(
            '第1个 OR 分支改句式并新增 $heOrShe 变量（moving 改为 motioning）。'
        ),
        hint=(
            '保留 3 段 OR 结构与变量 $personRank、'
            '$heOrShe；另注旧译第3分支曾漏译 ANTIs，复译时可一并补正。'
        ),
        visibility_note='OpenCommLink 辛达强权中立时触发，后接 PopulateOptions。',
    ),
    AuditItem(
        tsv_index=1292,
        key='rules.csv#convEnd2$text',
        csv_id='convEnd2',
        disposition='excluded_obsolete',
        diff_summary='RC9 已清空正文并改为纯跳转脚本。',
        hint='RC9 text 为空，不再向玩家展示。',
        visibility_note=(
            '失效：$option = cutCommLink 0; FireBest DialogOptionSelected。'
        ),
    ),
    AuditItem(
        tsv_index=1610,
        key='rules.csv#lppGileadShrineStartHubTextC$text',
        csv_id='lppGileadShrineStartHubTextC',
        disposition='retranslate',
        diff_summary=(
            '第2段由 "have done what you have done" 改为 "so willfully scorn the Fa'
            'ith"。'
        ),
        hint='保留变量 $playerName，第2段按“如此执意藐视信仰”重译。',
        visibility_note='LPPGileadShrineStartHubA（教会关系低于等于冷漠时）触发。',
    ),
    AuditItem(
        tsv_index=1867,
        key='rules.csv#lppVolturnShrineRevisit2$text',
        csv_id='lppVolturnShrineRevisit2',
        disposition='retranslate',
        diff_summary='删去原第3段圣地观察窗与点烛描写，改由下游继续按钮承接。',
        hint='保留2段结构；原第3段已删，切勿沿用旧译末段。',
        visibility_note=(
            'DialogOptionSelected($option==lpp_volturnShrineRevisit1) 未毁坏分支。'
        ),
    ),
    AuditItem(
        tsv_index=1873,
        key='rules.csv#lppVolturnShrineRevisitRazed$text',
        csv_id='lppVolturnShrineRevisitRazed',
        disposition='retranslate',
        diff_summary=(
            '由1段扩写为4段：新增前厅如空棺比喻、轻武器弹痕、海底破洞与冷烛细节。'
        ),
        hint='保留4段结构，按 RC9 新增段落完整重译。',
        visibility_note=('askoniaStandoffCompleted 且辛达强权控制时重访毁坏圣地触发。'),
    ),
    AuditItem(
        tsv_index=2084,
        key='rules.csv#lppHesperusExcubitorWait2$text',
        csv_id='lppHesperusExcubitorWait2',
        disposition='retranslate',
        diff_summary=(
            '第2段新增 "keep you cool"，并将 "feet on the ground" 改为 "feet on the'
            ' deck"。'
        ),
        hint='注意补出“保持凉爽”并将地面改为“甲板”。',
        visibility_note=('DialogOptionSelected($option==lpp_hesperusExcubitorWait2)。'),
    ),
    AuditItem(
        tsv_index=4266,
        key='rules.csv#BFFIarrestNoMove0$text',
        csv_id='BFFIarrestNoMove0',
        disposition='retranslate',
        diff_summary=(
            '首句新增 "Keepfaith lunges for the carbine."，后文改用 "her hands"。'
        ),
        hint='补译开篇“Keepfaith 扑向卡宾枪”动作并对应衔接代词。',
        visibility_note='DialogOptionSelected($option==bffi_arrestNoMove0)。',
    ),
    AuditItem(
        tsv_index=4529,
        key='rules.csv#CMSNTextSuitedPart1_hegemony$text',
        csv_id='CMSNTextSuitedPart1_hegemony',
        disposition='reusable',
        diff_summary='仅补全原文3个段落的英文成对双引号，词句与语义未变。',
        hint='旧译已含完整多段引号且语义、术语一致，明确可复用（不写覆盖）。',
        visibility_note='CMSNTextSuitedPart1($faction.id==hegemony)。',
    ),
    AuditItem(
        tsv_index=4540,
        key='rules.csv#CMSNTextSuitedPart1_tritachyon$text',
        csv_id='CMSNTextSuitedPart1_tritachyon',
        disposition='excluded_terms_draft',
        diff_summary='已由 display110 terms/draft 收录。',
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note='CMSNTextSuitedPart1($faction.id==tritachyon)。',
    ),
    AuditItem(
        tsv_index=4541,
        key='rules.csv#CMSNTextSuitedPart2_tritachyon$text',
        csv_id='CMSNTextSuitedPart2_tritachyon',
        disposition='excluded_terms_draft',
        diff_summary='已由 display110 terms/draft 收录。',
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note='CMSNTextSuitedPart2($faction.id==tritachyon)。',
    ),
    AuditItem(
        tsv_index=4542,
        key='rules.csv#CMSNTextWelcomePart1_tritachyon$text',
        csv_id='CMSNTextWelcomePart1_tritachyon',
        disposition='excluded_terms_draft',
        diff_summary='已由 display110 terms/draft 收录。',
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note='CMSNTextWelcomePart1($faction.id==tritachyon)。',
    ),
    AuditItem(
        tsv_index=4551,
        key='rules.csv#CMSNTextSuitedPart1_persean$text',
        csv_id='CMSNTextSuitedPart1_persean',
        disposition='reusable',
        diff_summary='仅改 "Hmm, yes" 为 "Hmm. Yes"、补冠词 "a veto" 及分段引号。',
        hint=(
            '旧译语义完全一致，明确可复用（不写覆盖）；注：旧译含 [联盟宪章] 方括号'
            '，属既有文风（同 gaDHOhook1）。'
        ),
        visibility_note='CMSNTextSuitedPart1($faction.id==persean)。',
    ),
    AuditItem(
        tsv_index=4562,
        key='rules.csv#CMSNTextSuitedPart1_sindrian_diktat$text',
        csv_id='CMSNTextSuitedPart1_sindrian_diktat',
        disposition='reusable',
        diff_summary='仅补全第1-2段英文段落引号，词句与语义未变。',
        hint='旧译已含成对引号且语义一致，明确可复用（不写覆盖）。',
        visibility_note='CMSNTextSuitedPart1($faction.id==sindrian_diktat)。',
    ),
    AuditItem(
        tsv_index=5022,
        key='rules.csv#bairdIntroHubWhyShould$text',
        csv_id='bairdIntroHubWhyShould',
        disposition='retranslate',
        diff_summary='第1段 "pay in cash" 改为 "pay in credits"；第2段补逗号。',
        hint='旧译“现金付款”须改为“以星币支付/星币付款”。',
        visibility_note='DialogOptionSelected($option==bairdIntro_whyShould)。',
    ),
    AuditItem(
        tsv_index=5213,
        key='rules.csv#gaKAReturnToAcademy2$text',
        csv_id='gaKAReturnToAcademy2',
        disposition='retranslate',
        diff_summary='段首新增可见场景分隔符 "* * *"（独立首段）。',
        hint='保留首段 "* * *" 场景分隔符，勿在译文中省略。',
        visibility_note='DialogOptionSelected($option==gaKA_return2)。',
    ),
    AuditItem(
        tsv_index=5455,
        key='rules.csv#gaFCFikenhildCavinStartInterrupt$text',
        csv_id='gaFCFikenhildCavinStartInterrupt',
        disposition='retranslate',
        diff_summary='第2段称呼由 "$playerName" 改为 "$TitlePL $playerName"。',
        hint='保留变量 $TitlePL、$playerName，按联盟头衔动态称呼复译。',
        visibility_note=(
            'DialogOptionSelected($option==gaFC_fikenhildCavinStartInterrupt)。'
        ),
    ),
    AuditItem(
        tsv_index=5456,
        key='rules.csv#gaFCFikenhildCavinStartInterruptPL$text',
        csv_id='gaFCFikenhildCavinStartInterruptPL',
        disposition='retranslate',
        diff_summary=(
            '台词大幅改写：改用 "$TitlePL '
            '$playerName" 致歉延迟答复官方问询，并提出协助寻找特定人物。'
        ),
        hint='保留变量 $TitlePL、$playerName，按 RC9 新台词完整重译。',
        visibility_note='联盟成员且调用 VIP 人情后在门前打断时触发。',
    ),
    AuditItem(
        tsv_index=5461,
        key='rules.csv#gaFCFikenhildSiyavongInterruptA$text',
        csv_id='gaFCFikenhildSiyavongInterruptA',
        disposition='retranslate',
        diff_summary='称呼 "captain" 改为变量 "$titlePL"。',
        hint='保留变量 $titlePL，勿写死“舰长”。',
        visibility_note=(
            'DialogOptionSelected($option==gaFC_fikenhildSiyavongInterruptA)。'
        ),
    ),
    AuditItem(
        tsv_index=5463,
        key='rules.csv#gaFCFikenhildSiyavongInterruptB$text',
        csv_id='gaFCFikenhildSiyavongInterruptB',
        disposition='retranslate',
        diff_summary='称呼 "captain" 改为变量 "$titlePL"。',
        hint='保留变量 $titlePL，勿写死“舰长”。',
        visibility_note=(
            'DialogOptionSelected($option==gaFC_fikenhildSiyavongInterruptB)。'
        ),
    ),
    AuditItem(
        tsv_index=5553,
        key='rules.csv#GAFCSiyavongFikenhildGreet1$text',
        csv_id='GAFCSiyavongFikenhildGreet1',
        disposition='retranslate',
        diff_summary=(
            '首句 "Captain $playerName" 改为 "$TitlePL '
            '$playerName"，第2段补 "he says"。'
        ),
        hint='保留变量 $TitlePL、$playerName，第1句勿写死“舰长”。',
        visibility_note='FCFikenhildSiyavongGreeting 初见正常进入分支。',
    ),
    AuditItem(
        tsv_index=5567,
        key='rules.csv#GAFCSiyavongFikenhildWhereScylla$text',
        csv_id='GAFCSiyavongFikenhildWhereScylla',
        disposition='retranslate',
        diff_summary='删去 "Agent Siyavong" 中的 "Agent" 头衔。',
        hint='人物叙述改作“Siyavong”，删去旧译“Siyavong 特工”。',
        visibility_note=(
            'DialogOptionSelected($option==gaFC_fikenhildSiyavongWhereScylla)。'
        ),
    ),
    AuditItem(
        tsv_index=5979,
        key='rules.csv#gaFCReturnToAcademy2$text',
        csv_id='gaFCReturnToAcademy2',
        disposition='retranslate',
        diff_summary='段首新增可见分隔符 "* * *"。',
        hint=(
            '保留首段 "* * *"；另注旧译第1段漏译科学家在穿梭机上一路沉默且把学院站'
            '译作学院，一并按原文重译。'
        ),
        visibility_note='DialogOptionSelected($option==gaFC_return2)。',
    ),
    AuditItem(
        tsv_index=5992,
        key='rules.csv# gaFCReturnHubLeague$text',
        csv_id=' gaFCReturnHubLeague',
        disposition='retranslate',
        diff_summary=(
            '删去 "can" 与 "best"（"this is the best way forward" 改为 "this is the'
            ' way forward"）。'
        ),
        hint=(
            '规则 ID 含前导空格（" gaFCReturnHubLeague"），请勿改 key；旧译“能让星'
            '域更快地向前发展”偏离原意，按 RC9 重译。'
        ),
        visibility_note='DialogOptionSelected($option==gaFC_returnHubLeague)。',
    ),
    AuditItem(
        tsv_index=6432,
        key='rules.csv#gaPZDiktatEncounterOnlyZig2$text',
        csv_id='gaPZDiktatEncounterOnlyZig2',
        disposition='retranslate',
        diff_summary=('"the Diktat intelligence ministry" 改为专名 "Diktat INTSEC"。'),
        hint=(
            '保留变量 $post、$hisOrHer、'
            '$rank；机构改译为“辛达强权 INTSEC / 内务安全局”（按专名统一）。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==gaPZ_diktatEncounterOnlyZig2)。'
        ),
    ),
    AuditItem(
        tsv_index=6632,
        key='rules.csv#gaATGcontactYaribayB1$text',
        csv_id='gaATGcontactYaribayB1',
        disposition='retranslate',
        diff_summary=(
            '删去 "Horus looks to the side, and"，并将后续台词拆为独立第3段。'
        ),
        hint='保留4段结构，删去旧译“Horus 看向一边”。',
        visibility_note='DialogOptionSelected($option==gaATG_contactYaribayB1)。',
    ),
    AuditItem(
        tsv_index=6685,
        key='rules.csv#gaATGdaudMeeting3c$text',
        csv_id='gaATGdaudMeeting3c',
        disposition='reusable',
        diff_summary=(
            '仅删去英文重复词笔误（"stares you down at you" 改为 "stares down at yo'
            'u"）。'
        ),
        hint='旧译完全忠实，无变量或高亮差异，明确可复用（不写覆盖）。',
        visibility_note='GAATGdaudMeetingFirearm(RepLTE $faction.id SUSPICIOUS)。',
    ),
    AuditItem(
        tsv_index=6697,
        key='rules.csv#gaATGdaudMeeting8a$text',
        csv_id='gaATGdaudMeeting8a',
        disposition='retranslate',
        diff_summary=(
            '第1段大幅改写，删去全息广播对比，新增“当面威压并非廉价通讯修饰或宣传花'
            '招”。'
        ),
        hint='按 RC9 新第1段重译，保留后续3段结构。',
        visibility_note=(
            'DialogOptionSelected($option==gaATG_daudMeeting8 且 '
            '$player.discussedHegemonyDefeat)。'
        ),
    ),
    AuditItem(
        tsv_index=6737,
        key='rules.csv#gaATGdaudMeetingHubD2$text',
        csv_id='gaATGdaudMeetingHubD2',
        disposition='retranslate',
        diff_summary='第2段末删去 ", not asks"。',
        hint='删去旧译末尾“语气并非疑问”。',
        visibility_note='DialogOptionSelected($option==gaATG_daudMeetingHubD2)。',
    ),
    AuditItem(
        tsv_index=6740,
        key='rules.csv#gaATGdaudMeetingHubEnd$text',
        csv_id='gaATGdaudMeetingHubEnd',
        disposition='retranslate',
        diff_summary=(
            '删去第2-3段随行人员与护送回穿梭机描写，已拆往 gaATG_daudMeetingHubEnd2。'
        ),
        hint='仅保留首句解除隐私场描写，勿保留已删的第2-3段。',
        visibility_note='DialogOptionSelected($option==gaATG_daudMeetingHubEnd)。',
    ),
    AuditItem(
        tsv_index=7032,
        key='rules.csv#gaATGkantaMeeting2$text',
        csv_id='gaATGkantaMeeting2',
        disposition='retranslate',
        diff_summary=(
            '"family" 改大写 "Family"，"Not this day." 改为独立第2段 "Not yet," 并'
            '新增伺服机构嗓音描写。'
        ),
        hint='保留4段结构，按 RC9 第2段改写重译。',
        visibility_note='DialogOptionSelected($option==gaATG_kantaMeeting2)。',
    ),
    AuditItem(
        tsv_index=7370,
        key='rules.csv#asebScholarshipPitch$text',
        csv_id='asebScholarshipPitch',
        disposition='excluded_terms_draft',
        diff_summary=(
            '已由 display110 terms/draft 收录（rc9_scholarship_credit 复核）。'
        ),
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note='DialogOptionSelected($option==aseb_scholarShipPitch)。',
    ),
    AuditItem(
        tsv_index=7373,
        key='rules.csv#asebScholarshipPitchAgainSel$text',
        csv_id='asebScholarshipPitchAgainSel',
        disposition='excluded_terms_draft',
        diff_summary=(
            '已由 display110 terms/draft 收录（rc9_scholarship_credit 复核）。'
        ),
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note=(
            'DialogOptionSelected($option==aseb_scholarShipPitch 且已初访)。'
        ),
    ),
    AuditItem(
        tsv_index=7392,
        key='rules.csv#asebScholarshipCauseCsel$text',
        csv_id='asebScholarshipCauseCsel',
        disposition='retranslate',
        diff_summary='删去 "once"，并将咳嗽借口句从第1段末拆为独立第2段。',
        hint='保留3段结构，动作句独立成第2段并去掉“一声”。',
        visibility_note='DialogOptionSelected($option==aseb_scholarshipCauseC)。',
    ),
    AuditItem(
        tsv_index=7393,
        key='rules.csv#asebScholarshipCauseDsel$text',
        csv_id='asebScholarshipCauseDsel',
        disposition='retranslate',
        diff_summary='删去 "once"，并将咳嗽借口句从第1段末拆为独立第2段。',
        hint='保留3段结构，动作句独立成第2段并去掉“一声”。',
        visibility_note='DialogOptionSelected($option==aseb_scholarshipCauseD)。',
    ),
    AuditItem(
        tsv_index=7415,
        key='rules.csv#gaDataMissionTextBasicOrPirates$text',
        csv_id='gaDataMissionTextBasicOrPirates',
        disposition='retranslate',
        diff_summary=(
            '新增独立第2段 "He looks up at you optimistically."，后句拆分为第3段。'
        ),
        hint=(
            '保留3段结构与变量 $gaData_planetName、$gaData_systemName、$heOrShe、'
            '$gaData_dist、$gaData_target、$gaData_reward；保留高亮变量提示（script'
            ' 含 SetTextHighlights $gaData_dist '
            '$gaData_reward，变量前后须留空格或英文标点）；原版末尾 0x93 字节已由 C'
            'svFile 归一化为 "。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==gaData_start, $gaData_variation==BASIC)。'
        ),
    ),
    AuditItem(
        tsv_index=7962,
        key='rules.csv#gaRRMissionTextPirate3$text',
        csv_id='gaRRMissionTextPirate3',
        disposition='retranslate',
        diff_summary='删去 "apparently" 与 "by this"，并将问句拆为独立第2段。',
        hint=(
            '保留2段结构；去掉旧译“显然对此”；script 含 Call showMap 与正文无文本耦合。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==gaRR_briefing3, $gaRR_variation==PIRATE)。'
        ),
    ),
    AuditItem(
        tsv_index=7971,
        key='rules.csv#gaRRMissionTextChurch3$text',
        csv_id='gaRRMissionTextChurch3',
        disposition='retranslate',
        diff_summary='删去 "apparently" 与 "by this"，并将问句拆为独立第2段。',
        hint='保留2段结构；去掉旧译“显然对此”。',
        visibility_note=(
            'DialogOptionSelected($option==gaRR_briefing3, $gaRR_variation==CHURCH)。'
        ),
    ),
    AuditItem(
        tsv_index=7977,
        key='rules.csv#gaRRChurchGreeting1faithful$text',
        csv_id='gaRRChurchGreeting1faithful',
        disposition='retranslate',
        diff_summary=(
            '原文删去多余 "you"（"assurance you that" -> "assurance that"）；旧译变'
            '量错配。'
        ),
        hint=(
            '保留变量 $HeOrShe、$playerBrotherOrSister、$HisOrHer、'
            '$himOrHerself；注意旧译第2段将 $HisOrHer 误作 '
            '$HeOrShe 且第2-3段译文松散，须修正变量并重译。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==gaRR_churchAsk, '
            '$player.luddicFaithfulOrChurchCom)。'
        ),
    ),
    AuditItem(
        tsv_index=7986,
        key='rules.csv#gaRRChurchAccept3$text',
        csv_id='gaRRChurchAccept3',
        disposition='retranslate',
        diff_summary='"released" 改为 "freed"，2段拆分为4段，调整第2段时态。',
        hint=(
            '保留4段结构；旧译“气色飞速好转”“不是我瞎编”等意译偏离原文，按 RC9 重译。'
        ),
        visibility_note='DialogOptionSelected($option==gaRR_acceptChurch2)。',
    ),
    AuditItem(
        tsv_index=8189,
        key='rules.csv#soeHouseRaoUnsure1$text',
        csv_id='soeHouseRaoUnsure1',
        disposition='retranslate',
        diff_summary=(
            '原文删去重复的 "and influence"；且旧译将 Hegemony navy 误译为“后备舰队”。'
        ),
        hint=(
            '保留变量 '
            '$PlayerSirOrMadam；重点修正旧译“后备舰队的太空元帅”为“霸主海军太空元帅'
            '”并理顺首段“大厅/空间内”。'
        ),
        visibility_note='DialogOptionSelected($option==soe_houseRaoUnsure)。',
    ),
    AuditItem(
        tsv_index=8401,
        key='rules.csv#contactGreetingAristo$text',
        csv_id='contactGreetingAristo',
        disposition='retranslate',
        diff_summary='第1分支改写后半句，并新增2条 OR 随机问候分支。',
        hint=(
            '保留3条 OR 分支与全部变量 $personName、$playerName、$heOrShe、$hisOrHer。'
        ),
        visibility_note='PickGreeting(MissionHubCMD hasHub, $voice==aristo)。',
    ),
    AuditItem(
        tsv_index=8420,
        key='rules.csv#contactPrintAcceptTextAristo$text',
        csv_id='contactPrintAcceptTextAristo',
        disposition='retranslate',
        diff_summary='由6条 OR 分支重构并精简为3条新 OR 分支。',
        hint='保留3条 OR 分支与变量 $heOrShe。',
        visibility_note='ContactPrintAcceptText($voice==aristo)。',
    ),
    AuditItem(
        tsv_index=8449,
        key='rules.csv#cheapComTextRemoteBar$text',
        csv_id='cheapComTextRemoteBar',
        disposition='retranslate',
        diff_summary=(
            '第3段删去变量 "$cheapCom_personPost"（仅留 $cheapCom_personName）。'
        ),
        hint=(
            '保留变量 $HeOrShe、$heOrShe、$hisOrHer、$cheapCom_quantity、'
            '$cheapCom_commodityName、$cheapCom_marketOnOrAt、$cheapCom_marketName'
            '、$cheapCom_dist、$cheapCom_pricePerUnit、$cheapCom_totalPrice、'
            '$cheapCom_personName；移除已删除的 $cheapCom_personPost 及旧译多余 "}"'
            '；保留高亮变量提示（SetTextHighlights $cheapCom_quantity '
            '$cheapCom_marketName $cheapCom_dist $cheapCom_pricePerUnit '
            '$cheapCom_totalPrice，变量前后留空格或英文标点）。'
        ),
        visibility_note=(
            'CheapComOfferText($cheapCom_variation==REMOTE, $cheapCom_barEvent)。'
        ),
    ),
    AuditItem(
        tsv_index=8454,
        key='rules.csv#proComBlurbAristo$text',
        csv_id='proComBlurbAristo',
        disposition='retranslate',
        diff_summary=('整段改写：由“家族要求展示主动性”改为“本人判断需维持适度库存”。'),
        hint='保留变量 $proCom_commodityName，按 RC9 重译。',
        visibility_note='proCom_blurb($voice==aristo)。',
    ),
    AuditItem(
        tsv_index=8485,
        key='rules.csv#hmdfBlurbAristo$text',
        csv_id='hmdfBlurbAristo',
        disposition='retranslate',
        diff_summary=(
            '整段改写：由“父亲命令处理旧货船”改为“旧货船占用家族机库容积想换新车/新'
            '船”。'
        ),
        hint='按 RC9 重译；旧译曾将 Father 误作“神父”，现原文已不提 Father。',
        visibility_note='hmdf_blurb($voice==aristo)。',
    ),
    AuditItem(
        tsv_index=8491,
        key='rules.csv#hmdfOfferTextContactAristo$text',
        csv_id='hmdfOfferTextContactAristo',
        disposition='retranslate',
        diff_summary=(
            '第1段改写后半句，第2段删去“按父亲要求培养商业意识”改为“照顾舰长尊严收'
            '个公道价”。'
        ),
        hint=(
            '保留变量 $hmdf_hullClass、'
            '$hmdf_price；保留高亮变量提示（SetTextHighlights '
            '$hmdf_price，前后留空格或英文标点）。'
        ),
        visibility_note=('DialogOptionSelected($option==hmdf_start, $voice==aristo)。'),
    ),
    AuditItem(
        tsv_index=8497,
        key='rules.csv#hmdfLookAtFreighterAristo$text',
        csv_id='hmdfLookAtFreighterAristo',
        disposition='retranslate',
        diff_summary='第2段改写，删去“别告诉父亲”转为“你怎么看？”。',
        hint='保留变量 $personName，按 RC9 第2段重译。',
        visibility_note=('DialogOptionSelected($option==hmdf_look, $voice==aristo)。'),
    ),
    AuditItem(
        tsv_index=8692,
        key='rules.csv#mcbOfferTextContact$text',
        csv_id='mcbOfferTextContact',
        disposition='retranslate',
        diff_summary='第1段删去 "$post" 变量（仅留 "$personLastName"）。',
        hint='保留变量 $personLastName，移除旧译中的 $post。',
        visibility_note='DialogOptionSelected($option==mcb_start)。',
    ),
    AuditItem(
        tsv_index=8693,
        key='rules.csv#mcbOfferTextBar$text',
        csv_id='mcbOfferTextBar',
        disposition='retranslate',
        diff_summary='"the $rank $personLastName" 改为 "$Rank $personLastName"。',
        hint='保留变量 $Rank（首字母大写）、$personLastName、$heOrShe、$hisOrHer。',
        visibility_note='DialogOptionSelected($option==mcb_startBar)。',
    ),
    AuditItem(
        tsv_index=8701,
        key='rules.csv#CBPirateAristo$text',
        csv_id='CBPirateAristo',
        disposition='retranslate',
        diff_summary=(
            '第2段删去 "the hard-earned"（"stealing the hard-earned wealth" -> "ste'
            'aling wealth"）。'
        ),
        hint=(
            '保留变量 $HeOrShe、$PersonName、$hisOrHer、$bcb_TargetHeOrShe、'
            '$bcb_systemName、$bcb_dist、$bcb_reward、'
            '$bcb_days；删去旧译“辛苦挣来的”；保留高亮变量提示（Highlight $bcb_dist'
            ' $bcb_reward $bcb_days）。'
        ),
        visibility_note='CBPirateOfferDesc($voice==aristo)。',
    ),
    AuditItem(
        tsv_index=9013,
        key='rules.csv#locrlfOfferTextBar$text',
        csv_id='locrlfOfferTextBar',
        disposition='retranslate',
        diff_summary=(
            '第2段删去 "false and"，第3段拆出独立叙事段 "'
            '$locrlf_HisOrHer eyes are wide with alarm."。'
        ),
        hint=(
            '保留4段结构与变量 $locrlf_HeOrShe、$locrlf_heOrShe、$locrlf_hisOrHer、'
            '$locrlf_HisOrHer；修正旧译误用的 $locrlf_HeOrShe 及漏字“处异端”。'
        ),
        visibility_note='DialogOptionSelected($option==locrlf_startBar)。',
    ),
    AuditItem(
        tsv_index=9057,
        key='rules.csv#lptOfferTextBarRich$text',
        csv_id='lptOfferTextBarRich',
        disposition='retranslate',
        diff_summary=(
            '第2段将 "the shrine of $lpt_entityName" 改为 "the $lpt_visitTargetName'
            ' - on '
            '$lpt_entityName, of course -"，"I can, of course," 改为 "Naturally I s'
            'hall"。'
        ),
        hint=(
            '保留变量 $lpt_hisOrHer、$lpt_heOrShe、$lpt_visitTargetName、'
            '$lpt_entityName、$lpt_systemName、$lpt_reward、$lpt_dist；清理旧译多余'
            ' "{"；保留高亮变量提示（SetTextHighlights $lpt_entityName $lpt_reward '
            '$lpt_dist）。'
        ),
        visibility_note='DialogOptionSelected($option==lpt_startBarRich)。',
    ),
    AuditItem(
        tsv_index=9060,
        key='rules.csv#lptOfferTextBarPoor$text',
        csv_id='lptOfferTextBarPoor',
        disposition='retranslate',
        diff_summary='第3段 "The shrine" 改为 "The $lpt_visitTargetName"。',
        hint=(
            '保留变量 $lpt_heOrShe、$lpt_hisOrHer、$playerSirOrMadam、'
            '$lpt_entityName、$lpt_systemName、$lpt_visitTargetName、'
            '$lpt_HeOrShe；保留高亮变量提示（SetTextHighlights $lpt_entityName）。'
        ),
        visibility_note='DialogOptionSelected($option==lpt_startBarPoor)。',
    ),
    AuditItem(
        tsv_index=9068,
        key='rules.csv#LPTcheckCompletionContRich$text',
        csv_id='LPTcheckCompletionContRich',
        disposition='retranslate',
        diff_summary='"the local Luddic shrine" 改为 "the $lpt_visitTargetName"。',
        hint='保留变量 $lpt_sourceName、$lpt_visitTargetName。',
        visibility_note=(
            'DialogOptionSelected($option==lpt_deliverContinue, $lpt_wealth==rich)。'
        ),
    ),
    AuditItem(
        tsv_index=9070,
        key='rules.csv#LPTcheckCompletionContRichOneOff$text',
        csv_id='LPTcheckCompletionContRichOneOff',
        disposition='retranslate',
        diff_summary=(
            '第2段 "the shrine" 改为 "the '
            '$lpt_visitTargetNameShort"（第3段仍保留 shrine）。'
        ),
        hint=(
            '保留变量 $lpt_sourceName、$lpt_hisOrHer、$lpt_heOrShe、'
            '$lpt_visitTargetNameShort、$lpt_HeOrShe、'
            '$lpt_himOrHer；修正旧译主格/宾格/所有格代词错配。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==lpt_deliverContinue, '
            '$lpt_wealth==rich 首次提示)。'
        ),
    ),
    AuditItem(
        tsv_index=9074,
        key='rules.csv#LPTcheckNonMarketContGeneric$text',
        csv_id='LPTcheckNonMarketContGeneric',
        disposition='retranslate',
        diff_summary=(
            '"the local Luddic shrine" 改为 "the local $lpt_visitTargetNameShort"。'
        ),
        hint='保留变量 $lpt_sourceName、$lpt_visitTargetNameShort。',
        visibility_note=(
            'DialogOptionSelected($option==lpt_deliverNonMarketContinue)。'
        ),
    ),
    AuditItem(
        tsv_index=9076,
        key='rules.csv#LPTcheckNonMarketContRich$text',
        csv_id='LPTcheckNonMarketContRich',
        disposition='retranslate',
        diff_summary='"the local Luddic shrine" 改为 "the $lpt_visitTargetName"。',
        hint='保留变量 $lpt_sourceName、$lpt_visitTargetName。',
        visibility_note=(
            'DialogOptionSelected($option==lpt_deliverNonMarketContinue, '
            '$lpt_wealth==rich)。'
        ),
    ),
    AuditItem(
        tsv_index=9372,
        key='rules.csv#fwtOpenCommGenericAggroNoPay$text',
        csv_id='fwtOpenCommGenericAggroNoPay',
        disposition='retranslate',
        diff_summary=(
            '原文修两处拼写（star-farer->starfarer, charitably->charity）；旧译代词'
            '大小写错配。'
        ),
        hint=(
            '保留变量 $Rank、$personName、$heOrShe（2次）、'
            '$entity.fwt_thingDesc；注意旧译将2处 $heOrShe 误作 '
            '$HeOrShe，须修正为小写 $heOrShe。'
        ),
        visibility_note='OpenCommLink fwt 强硬无酬索物分支。',
    ),
    AuditItem(
        tsv_index=9432,
        key='rules.csv#defaultGargoyleGreeting$text',
        csv_id='defaultGargoyleGreeting',
        disposition='retranslate',
        diff_summary=(
            '第1段 "the ID" 明确为 "the comms ID"，第2段末尾台词拆为独立第3段。'
        ),
        hint='保留3段结构与变量 $playerFirstName，补出“通讯 ID”。',
        visibility_note='PickGreeting($id==gargoyle score:1000)。',
    ),
    AuditItem(
        tsv_index=9435,
        key='rules.csv#defaultJaspisGreeting$text',
        csv_id='defaultJaspisGreeting',
        disposition='reusable',
        diff_summary=(
            '仅补定冠词 "the"（"toward comms feed" -> "toward the comms feed"）。'
        ),
        hint='旧译完全忠实，无变量或高亮差异，明确可复用（不写覆盖）。',
        visibility_note='PickGreeting($id==jaspis score:1000)。',
    ),
    AuditItem(
        tsv_index=9482,
        key='rules.csv#defaultRaoGreeting$text',
        csv_id='defaultRaoGreeting',
        disposition='retranslate',
        diff_summary='"this backwater outpost" 改为 "this insignificant outpost"。',
        hint='旧译“穷乡僻巷”与 insignificant 语义不符，按“不起眼的前哨”重译。',
        visibility_note=(
            'PickGreeting($id==rao score:1000)，条件新增 FireBest SetHegTitle。'
        ),
    ),
    AuditItem(
        tsv_index=9486,
        key='rules.csv#raoWarHero1$text',
        csv_id='raoWarHero1',
        disposition='reusable',
        diff_summary='仅将英文标点由破折号 "- for" 改为句号分割 ". For"。',
        hint=('旧译“—— 或许是在看时间。”语义与语气完全一致，明确可复用（不写覆盖）。'),
        visibility_note='DialogOptionSelected($option==rao_warHero1)。',
    ),
    AuditItem(
        tsv_index=9588,
        key='rules.csv#raoAskDiktatMerc3$text',
        csv_id='raoAskDiktatMerc3',
        disposition='retranslate',
        diff_summary=(
            '第1段删去 "still"（"his affect still casual" -> "his affect casual"）。'
        ),
        hint=(
            '删去旧译“依然”；同规则 script 含 SetTooltip rao_askDiktatMerc4c（无正'
            '文高亮耦合）。'
        ),
        visibility_note='DialogOptionSelected($option==rao_askDiktatMerc3)。',
    ),
    AuditItem(
        tsv_index=9594,
        key='rules.csv#raoAskDiktatMerc4b$text',
        csv_id='raoAskDiktatMerc4b',
        disposition='retranslate',
        diff_summary=(
            '首段问句改写并新增破折号插入语 "- there are no other words for it -"。'
        ),
        hint='补译“简直找不到别的词来形容”插入语。',
        visibility_note='DialogOptionSelected($option==rao_askDiktatMerc4b)。',
    ),
    AuditItem(
        tsv_index=9608,
        key='rules.csv#raoAskDiktatDolos2$text',
        csv_id='raoAskDiktatDolos2',
        disposition='retranslate',
        diff_summary=(
            '第1段从“才华”改为“时尚品味”；第2段改写坐姿描写并拆为独立第3段提问。'
        ),
        hint='保留3段结构，按“欣赏我的着装品味”等新句重译。',
        visibility_note='DialogOptionSelected($option==rao_askDiktatName)。',
    ),
    AuditItem(
        tsv_index=9677,
        key='rules.csv#RaoPitchOptRespect$text',
        csv_id='RaoPitchOptRespect',
        disposition='retranslate',
        diff_summary=(
            '"when they\'re members" 改为 "when that fool is an honorable member"。'
        ),
        hint='补译“尤其是当那蠢材还是战略大会的尊敬成员时”反讽语气。',
        visibility_note='DialogOptionSelected($option==rao_pitchOptRespect)。',
    ),
    AuditItem(
        tsv_index=9680,
        key='rules.csv#RaoPitchOptWhatNeed2$text',
        csv_id='RaoPitchOptWhatNeed2',
        disposition='retranslate',
        diff_summary=(
            '"have energetic freelancers available" 改为 "associate with energetic '
            'freelancers"。'
        ),
        hint='语义由“手头备有”改为“与充满干劲的自由职业者打交道/往来”。',
        visibility_note='DialogOptionSelected($option==rao_pitchOptWhatNeed2)。',
    ),
    AuditItem(
        tsv_index=9681,
        key='rules.csv#RaoPitchOptTakeCircumstances$text',
        csv_id='RaoPitchOptTakeCircumstances',
        disposition='retranslate',
        diff_summary=(
            '第2段 "a sly smile" 改为 "his sly smile"，删去 "Slowly"（"Slowly grind'
            'ing" -> "Grinding"）。'
        ),
        hint='删去旧译“缓慢地”。',
        visibility_note=('DialogOptionSelected($option==rao_pitchOptCircumstances)。'),
    ),
    AuditItem(
        tsv_index=9768,
        key='rules.csv#kdLandingDeniedMust$text',
        csv_id='kdLandingDeniedMust',
        disposition='retranslate',
        diff_summary=(
            '"They put on a regretful look." 改为 "You get a regretful look." 并拆'
            '分为2段。'
        ),
        hint='保留2段结构，按“对方投来遗憾的一瞥”重译。',
        visibility_note='DialogOptionSelected($option==kd_landingDeniedMust)。',
    ),
    AuditItem(
        tsv_index=9776,
        key='rules.csv#kdKantaFirstIntro1$text',
        csv_id='kdKantaFirstIntro1',
        disposition='retranslate',
        diff_summary='1段拆分为3段，末段主语由 "They" 改为 "The pirates"。',
        hint=(
            '保留3段结构，末段主语明确为“这些海盗”；另注首段 prizes 为“战利品”（非'
            '奖章）。'
        ),
        visibility_note='DialogOptionSelected($option==kd_kantaFirstIntro1)。',
    ),
    AuditItem(
        tsv_index=9808,
        key='rules.csv#YaribayFollowup1$text',
        csv_id='YaribayFollowup1',
        disposition='retranslate',
        diff_summary=(
            '第1段 "enjoy the fruits of this effort" 改为 "for this effort to bear '
            'fruit"，第2段 "Yaribay name" 改为 "name of Gens Yaribay"。'
        ),
        hint=(
            '改译“让这份努力开花结果”与“Yaribay 氏族之名”；script 含 AddTextSmall（'
            '无正文高亮耦合）。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==yaribay_followup1, '
            '$player.gaveDaudYaribayContact)。'
        ),
    ),
    AuditItem(
        tsv_index=9894,
        key='rules.csv#RayanArroyoDefaultGreeting$text',
        csv_id='RayanArroyoDefaultGreeting',
        disposition='retranslate',
        diff_summary=(
            '3条 OR 分支均调整段落拆分；第1/3分支对调动画商标描写并删去 "this time"。'
        ),
        hint='保留3条 OR 分支及各自内部2-3段结构，按 RC9 重译。',
        visibility_note='PickGreeting($id==arroyo score:1000)。',
    ),
    AuditItem(
        tsv_index=10010,
        key='rules.csv#ZGRtechTurnInResponseFirst$text',
        csv_id='ZGRtechTurnInResponseFirst',
        disposition='retranslate',
        diff_summary=(
            '新增第2-4段，Glamor Rotanev 引荐 Magec 星系 Achaman 企业站的 Faro Inesis。'
        ),
        hint=(
            '保留4段结构；保留高亮提示：同规则 script 含 Highlight "Faro Inesis"，'
            '译文中须保留英文原名 "Faro Inesis" 且前后留空格或英文标点。'
        ),
        visibility_note='ZGRItemsTurnedIn($id==glamor_rotanev 首次交付触发)。',
    ),
    AuditItem(
        tsv_index=10111,
        key='rules.csv#ZGRacknowledgeTTcom$text',
        csv_id='ZGRacknowledgeTTcom',
        disposition='retranslate',
        diff_summary='第2段删去 "Well,"、"I believe" 及重复递进 "more, so"。',
        hint='第2段按“我离题了。你有能力成就更多。”重译。',
        visibility_note='ZGRbigUps($player.fcm_faction==tritachyon)。',
    ),
    AuditItem(
        tsv_index=10352,
        key='rules.csv#defaultCadenGreetHostile$text',
        csv_id='defaultCadenGreetHostile',
        disposition='retranslate',
        diff_summary='末句删去 "without waiting for your reply"。',
        hint='删去旧译末尾“不等你的回答”，仅留通讯切断。',
        visibility_note='OpenCommLink($id==caden, $faction.isHostile)。',
    ),
    AuditItem(
        tsv_index=10360,
        key='rules.csv#defaultCadenGreetPostSDTUbacker$text',
        csv_id='defaultCadenGreetPostSDTUbacker',
        disposition='retranslate',
        diff_summary='第1段拆出开场台词成独立第2段，并删去末段“不等回复即断联”。',
        hint='保留变量 $playerName 与3段结构；删去旧译末尾断联整段。',
        visibility_note=(
            'OpenCommLink($id==caden, sdtu_missionCompleted 且支持 Caden)。'
        ),
    ),
    AuditItem(
        tsv_index=10660,
        key='rules.csv#sdtuHyderTalk2TransferPromise$text',
        csv_id='sdtuHyderTalk2TransferPromise',
        disposition='retranslate',
        diff_summary='第1段删去 "in the Persean Sector"。',
        hint='删去旧译“在英仙座星域”。',
        visibility_note=(
            'SDTUHyderOfficerCheckPromise($global.sdtu_promisedToHelpPatrolLeader)。'
        ),
    ),
    AuditItem(
        tsv_index=10719,
        key='rules.csv#sdtuHyderTalk3HegemonyB$text',
        csv_id='sdtuHyderTalk3HegemonyB',
        disposition='retranslate',
        diff_summary=(
            '第2段 "She pauses" 拆为独立第3段；末句 "is not really an answer to" 改'
            '为 "does not answer"。'
        ),
        hint='保留4段结构，末段按“并没有回答你的问题”重译。',
        visibility_note=(
            'DialogOptionSelected($option==sdtu_hyderTalk3Hegemony, $trust>=2)。'
        ),
    ),
    AuditItem(
        tsv_index=10730,
        key='rules.csv#sdtuHyderTalkBossC$text',
        csv_id='sdtuHyderTalkBossC',
        disposition='retranslate',
        diff_summary='"loyalty" 改加讽刺引号 "\'loyalty\'"，并删去 "he can find"。',
        hint='第1段“忠诚”加引号并去掉“想方设法”。',
        visibility_note=(
            'DialogOptionSelected($option==sdtu_hyderTalk3Boss, $trust>=2)。'
        ),
    ),
    AuditItem(
        tsv_index=10813,
        key='rules.csv#sdtuPostHyderLieWantsToDefect$text',
        csv_id='sdtuPostHyderLieWantsToDefect',
        disposition='retranslate',
        diff_summary=(
            '第2段 "Rao\'s work" 改为 "Daud\'s work"，第3段末新增 "He chose well in m'
            'aking Rao his attack-hound."。'
        ),
        hint='补译第3段末尾新增句“他挑中 Rao 当自己的猎犬倒是颇有眼光”。',
        visibility_note=(
            'DialogOptionSelected($option==sdtu_postHyderLieWantsToDefect)。'
        ),
    ),
    AuditItem(
        tsv_index=10854,
        key='rules.csv#sdtuUmbraAskAgentQM3$text',
        csv_id='sdtuUmbraAskAgentQM3',
        disposition='retranslate',
        diff_summary=(
            '末段由 "with a look of grave concern" 改为 "her expression grim"。'
        ),
        hint='末段神态由“深切忧虑”改译为“神情严峻/阴沉”。',
        visibility_note='DialogOptionSelected($option==sdtu_umbraImoinuAgent2)。',
    ),
    AuditItem(
        tsv_index=10861,
        key='rules.csv#sdtuUmbraAskAgentSD$text',
        csv_id='sdtuUmbraAskAgentSD',
        disposition='reusable',
        diff_summary=(
            '仅删去第1段 "at first"，旧译本未译出 "起初" 且变量、语义全一致。'
        ),
        hint=(
            '保留变量 $HeOrShe(2)、$heOrShe(2) 均与旧译一致，明确可复用（不写覆盖）。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==sdtu_umbraAskAgent, 强权委任)。'
        ),
    ),
    AuditItem(
        tsv_index=10908,
        key='rules.csv#sdtuUmbraReleaseArcAgentLet$text',
        csv_id='sdtuUmbraReleaseArcAgentLet',
        disposition='retranslate',
        diff_summary=(
            '由“在穿梭机内目送”改为“在穿梭机停机坪目送”，重组段落并新增 "before tur'
            'ning away"。'
        ),
        hint='保留2段结构，按 RC9 场景与转身动作重译。',
        visibility_note=(
            'DialogOptionSelected($option==sdtu_umbraReleaseArcAgentLet)。'
        ),
    ),
    AuditItem(
        tsv_index=10950,
        key='rules.csv#sdtuCadenAgentMacarioSecondLie2$text',
        csv_id='sdtuCadenAgentMacarioSecondLie2',
        disposition='retranslate',
        diff_summary=(
            '第1段末改单数 "thought"，并新增独立第2段 "His hand lowers considerably."。'
        ),
        hint='保留4段结构，补译新增第2段“他的手显著放低了些”。',
        visibility_note=(
            'DialogOptionSelected($option==sdtu_cadenAgentMacarioSecondLie2)。'
        ),
    ),
    AuditItem(
        tsv_index=10955,
        key='rules.csv#sdtuCadenAgentMacarioSecondLie3b$text',
        csv_id='sdtuCadenAgentMacarioSecondLie3b',
        disposition='retranslate',
        diff_summary='末句 "for this threat" 改为 "for this bullying threat"。',
        hint='补译“欺凌/霸凌式的威胁”；script 含 AddTextSmall（无正文高亮耦合）。',
        visibility_note=(
            'DialogOptionSelected('
            '$option==sdtu_cadenAgentMacarioSecondLie3 且已对 Macario 撒谎)。'
        ),
    ),
    AuditItem(
        tsv_index=10972,
        key='rules.csv#sdtuCadenMacPuppet2a$text',
        csv_id='sdtuCadenMacPuppet2a',
        disposition='retranslate',
        diff_summary='第2段 "let him talk" 改为 "allow him to talk foolishness"。',
        hint='补译“让他去大放厥词/说些蠢话”。',
        visibility_note=(
            'DialogOptionSelected($option==sdtu_cadenMacPuppet2 且已获 Macario 评价)。'
        ),
    ),
    AuditItem(
        tsv_index=10982,
        key='rules.csv#sdtuCadenMacFreelancer1$text',
        csv_id='sdtuCadenMacFreelancer1',
        disposition='retranslate',
        diff_summary=(
            '第2段 "No offense intended" 改为 "No personal offense intended"。'
        ),
        hint='改为“并非针对你个人”，并补全旧译末段缺失的句号。',
        visibility_note='DialogOptionSelected($option==sdtu_cadenMacFreelancer1)。',
    ),
    AuditItem(
        tsv_index=10987,
        key='rules.csv#sdtuCadenExecRepliesB2$text',
        csv_id='sdtuCadenExecRepliesB2',
        disposition='retranslate',
        diff_summary=(
            "句末新增 'Nonetheless...\" He frowns, examining you once more.'。"
        ),
        hint='补译末尾转折“不过……”及皱眉再次打量描写。',
        visibility_note='DialogOptionSelected($option==sdtu_cadenExecRepliesB)。',
    ),
    AuditItem(
        tsv_index=11061,
        key='rules.csv#sdtuPostCaden1$text',
        csv_id='sdtuPostCaden1',
        disposition='reusable',
        diff_summary=(
            '第2段 "Rao" 补全为 "Orcus Rao"，RC8 旧译已先期译作 "Orcus Rao"。'
        ),
        hint='无变量与高亮差异，旧译全文已吻合 RC9，明确可复用（不写覆盖）。',
        visibility_note='DialogOptionSelected($option==sdtu_postCaden1)。',
    ),
    AuditItem(
        tsv_index=11241,
        key='rules.csv#ImoinuUmbraGreeting$text',
        csv_id='ImoinuUmbraGreeting',
        disposition='excluded_obsolete',
        diff_summary='RC9 已清空正文并改为 FireBest ImoinuGreeting 路由规则。',
        hint='RC9 text 为空且已由 rc9_imoinu_new_terms 核实排除。',
        visibility_note='失效：PickGreeting($id==imoinu_kato) 纯转发规则。',
    ),
    AuditItem(
        tsv_index=11317,
        key='rules.csv#ImoinuUmbraGoVolturn$text',
        csv_id='ImoinuUmbraGoVolturn',
        disposition='excluded_terms_draft',
        diff_summary=(
            '已由 display110 terms/draft 收录（rc9_imoinu_new_terms 复核）。'
        ),
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note='DialogOptionSelected($option==imoinu_goVolturn)。',
    ),
    AuditItem(
        tsv_index=11362,
        key='rules.csv#imoinuUmbraOfferHelpTooSoon$text',
        csv_id='imoinuUmbraOfferHelpTooSoon',
        disposition='excluded_terms_draft',
        diff_summary=(
            '已由 display110 terms/draft 收录（rc9_imoinu_new_terms 复核）。'
        ),
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note=(
            'DialogOptionSelected($option==imoinuUmbra_offerHelp 冷却提示)。'
        ),
    ),
    AuditItem(
        tsv_index=11370,
        key='rules.csv#imoinuUmbraOfferHelpSupplies$text',
        csv_id='imoinuUmbraOfferHelpSupplies',
        disposition='excluded_terms_draft',
        diff_summary=(
            '已由 display110 terms/draft 收录（rc9_imoinu_new_terms 复核）。'
        ),
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note=(
            'DialogOptionSelected($option==imoinuUmbra_offerHelpSupplies)。'
        ),
    ),
    AuditItem(
        tsv_index=11371,
        key='rules.csv#imoinuUmbraOfferHelpWeapons$text',
        csv_id='imoinuUmbraOfferHelpWeapons',
        disposition='excluded_terms_draft',
        diff_summary=(
            '已由 display110 terms/draft 收录（rc9_imoinu_new_terms 复核）。'
        ),
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note=(
            'DialogOptionSelected($option==imoinuUmbra_offerHelpWeapons)。'
        ),
    ),
    AuditItem(
        tsv_index=11383,
        key='rules.csv#kpAudience1StoleZal$text',
        csv_id='kpAudience1StoleZal',
        disposition='retranslate',
        diff_summary=(
            '"the strange doctor" 改为 "the Doctor Cydonia, spittle flying"，almost'
            ' 改为 nearly。'
        ),
        hint='保留变量 $playerName，人物改称“Cydonia 博士”并补出“唾沫横飞”。',
        visibility_note='KDaudienceIntro（未经突袭带走 Zal 分支）。',
    ),
    AuditItem(
        tsv_index=11384,
        key='rules.csv#kpAudience1StoleZalRaid$text',
        csv_id='kpAudience1StoleZalRaid',
        disposition='retranslate',
        diff_summary=(
            '"the strange doctor" 改为 "Doctor Cydonia"，并新增 "daring to" 与 "dea'
            'r"（"dear warlord"）。'
        ),
        hint='保留变量 $playerName，改称“Cydonia 博士”并补出“竟敢”“尊敬的军阀”。',
        visibility_note='KDaudienceIntro（突袭带走 Zal 分支）。',
    ),
    AuditItem(
        tsv_index=11418,
        key='rules.csv#kpCorruptedForgeSel$text',
        csv_id='kpCorruptedForgeSel',
        disposition='retranslate',
        diff_summary='新增中段第2段，描写围观海盗察觉 Cydonia 谎言但无人敢质疑。',
        hint='保留3段结构，完整补译新增中段。',
        visibility_note='DialogOptionSelected($option==kpCorruptedForge)。',
    ),
    AuditItem(
        tsv_index=11580,
        key='rules.csv#plReynardHannanJoinSelNo$text',
        csv_id='plReynardHannanJoinSelNo',
        disposition='excluded_terms_draft',
        diff_summary=(
            '已由 display110 terms/draft 收录（rc9_reynard_join_no_options 复核）。'
        ),
        hint='排除：已在 terms/draft/data/campaign/rules.json。',
        visibility_note=(
            'DialogOptionSelected($option==rh_joinLeague, !HA_CMD canJoinLeague)。'
        ),
    ),
    AuditItem(
        tsv_index=12272,
        key='rules.csv#pk_diktatComplySel$text',
        csv_id='pk_diktatComplySel',
        disposition='retranslate',
        diff_summary=(
            '第2段新增 "A weapon such as this... it will ensure the reign of the Si'
            'ndrian Diktat for a thousand cycles!"；第3段 reward 改 payment 并拆分'
            '为第3-4段。'
        ),
        hint=(
            '保留4段结构与变量 $rank、$shipOrFleet、$heOrShe、'
            '$hisOrHer；补译千年统治台词并改 reward 为“报酬/款项”。'
        ),
        visibility_note=(
            'DialogOptionSelected('
            '$option==pk_diktatComply, script 奖励由 1 万调至 10 万)。'
        ),
    ),
    AuditItem(
        tsv_index=12274,
        key='rules.csv#pk_diktatComplyHappySel$text',
        csv_id='pk_diktatComplyHappySel',
        disposition='retranslate',
        diff_summary=(
            '第2段新增千年统治台词，且 "let\'s just double that reward" 改为 "let\'s '
            'add a little to that reward"。'
        ),
        hint=(
            '保留3段结构与变量 $rank、$shipOrFleet、$heOrShe、'
            '$HeOrShe；切勿保留旧译“加倍”（RC9 奖励由 2 万调至 12 万，改为“稍微加点'
            '赏金”）。'
        ),
        visibility_note='DialogOptionSelected($option==pk_diktatComplyHappy)。',
    ),
    AuditItem(
        tsv_index=12357,
        key='rules.csv#PKSentinelHubConfInB$text',
        csv_id='PKSentinelHubConfInB',
        disposition='retranslate',
        diff_summary=(
            '删去 "established"；旧译含“发现 。”多余空格及偏扭句式，Sentinel 批已单'
            '列不沿用。'
        ),
        hint=(
            '删去旧译“发现 。”多余空格并理顺后句“你料想从死守‘纪律’的 Skiron 口中……”。'
        ),
        visibility_note=(
            'DialogOptionSelected($option==pk_sentinelHubConfront, $gainedSomeTrust)。'
        ),
    ),
)

ITEMS_BY_KEY: dict[str, AuditItem] = {item.key: item for item in ITEMS}
RETRANSLATE_ITEMS: tuple[AuditItem, ...] = tuple(
    item for item in ITEMS if item.disposition == 'retranslate'
)
REUSABLE_ITEMS: tuple[AuditItem, ...] = tuple(
    item for item in ITEMS if item.disposition == 'reusable'
)
EXCLUDED_DRAFT_ITEMS: tuple[AuditItem, ...] = tuple(
    item for item in ITEMS if item.disposition == 'excluded_terms_draft'
)
EXCLUDED_OBSOLETE_ITEMS: tuple[AuditItem, ...] = tuple(
    item for item in ITEMS if item.disposition == 'excluded_obsolete'
)


def validate_manifest() -> None:
    """Assert manifest completeness, uniqueness, and disposition counts."""
    if len(ITEMS) != 102:
        raise ValueError(f'期望 102 项清单，实际 {len(ITEMS)}')
    if len(ITEMS_BY_KEY) != 102:
        raise ValueError('清单存在重复 key')
    if len({item.tsv_index for item in ITEMS}) != 102:
        raise ValueError('清单存在重复 tsv_index')
    expected_counts = {
        'retranslate': 82,
        'reusable': 8,
        'excluded_terms_draft': 10,
        'excluded_obsolete': 2,
    }
    actual_counts = {
        'retranslate': len(RETRANSLATE_ITEMS),
        'reusable': len(REUSABLE_ITEMS),
        'excluded_terms_draft': len(EXCLUDED_DRAFT_ITEMS),
        'excluded_obsolete': len(EXCLUDED_OBSOLETE_ITEMS),
    }
    if actual_counts != expected_counts:
        raise ValueError(f'分类数量不符: {actual_counts} != {expected_counts}')
    for item in ITEMS:
        expected_key = f'rules.csv#{item.csv_id}$text'
        if item.key != expected_key:
            raise ValueError(f'{item.key} 与 csv_id {item.csv_id!r} 不一致')
