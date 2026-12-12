"""同源对话复审：只导出空译，不批准改写或解除专题锁。"""

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import _require

NILE = 'AddTextSmall "Received tactical data for Nile Virens compounds" highlight'
NILE_NOTE = (
    '核对 tactical data for Nile Virens compounds，勿增写突袭方案；'
    '与同组七处小字统一，保留控制命令。'
)
CHURCH = 'Luddic Majority may be lost upon colony growth.'
CHURCH_NOTE = (
    '核对 may be lost 的可能性，区别于立即移除正面效果。'
    '保留 lcDealConfirm、两次 Luddic Majority 高亮及小字命令顺序。'
)

# 旧账索引 → RC9 字段、原文定位短语、复审提示。#2695 已由旧花括号联审收录。
SPECS = {
    1224: (
        'optionRefuseCIFinePassRep$text',
        'carefully',
        '核对 carefully 的神态，避免添加原文没有的恐惧。',
    ),
    1580: (
        'lppBeholderShrineOfferingEnough$text',
        '10 units of supplies',
        '保留数字 10 及两侧半角空格，避免中文逗号紧邻数字导致 SetTextHighlights 失配。',
    ),
    1582: (
        'lppBeholderShrineOfferingNotEnough$text',
        '10 units of supplies',
        '保留数字 10 及两侧半角空格，避免中文句号紧邻数字导致高亮失配。'
        '核对 each shift 的频次。',
    ),
    1981: (
        'lppJangalaProtestWrapup2$text',
        'cold and martial',
        '核对 cold and martial 对人物举止的描写。',
    ),
    2558: ('LKEmazalotPMquietly$script', NILE, NILE_NOTE),
    2572: ('LKEmazQMTryYaribayA3b$script', NILE, NILE_NOTE),
    2606: ('LKEmazAdminAskBornanewPL2$script', NILE, NILE_NOTE),
    2651: ('lkeMazBarAgentHelp1$script', NILE, NILE_NOTE),
    2682: ('lkeMazBarAgentRespBribe4$script', NILE, NILE_NOTE),
    2705: ('LKEmazalotFreebieAdvance3$script', NILE, NILE_NOTE),
    3167: (
        'BFINaskConflicts$script',
        'SetTextHighlights "Persean League" "Church"',
        '与配对正文同步 Persean League、Church 的高亮目标；'
        '保留 SetTextHighlights 及 $askedAboutFactions = true 0。',
    ),
    3168: (
        'BFINaskConflicts$text',
        'an insider or an infiltrator',
        '核对 insider or an infiltrator 的身份和不确定语气；'
        '与脚本同步 Persean League、Church 的高亮词。',
    ),
    3781: (
        'BFFItalkToEngineer12$text',
        '10,000 credits',
        '保持 10,000 的千位逗号及两侧半角空格，与 SetTextHighlights 参数逐字匹配。',
    ),
    3870: (
        'BFFIulmusTalkPcBad2b$text',
        'invasive brain-interfacer',
        '核对 invasive brain-interfacer 与 brain-interface 的设备含义，'
        '并与同场选项术语协调。',
    ),
    4964: (
        'goToGA_barEvent$text',
        'movers and shakers',
        '核对 reputation to movers and shakers 的指向，保留 $playerName。',
    ),
    5373: (
        'gaFCFikenhildBotherVIPoptAsel$text',
        '"$PlayerSirOrMadam.',
        '核对引语开头的 $PlayerSirOrMadam，旧译改成小写变量会影响英文称谓的首字母。',
    ),
    5384: (
        'gaFCfikenhildBotherVIPoptPLcom$text',
        'King or the Prime Demarchon',
        '核对 King or the Prime Demarchon 的择一关系，以及联盟公民身处联盟世界的条件。',
    ),
    5882: (
        'gaFCArchonPLtellIntel$text',
        'League Fleet intel operation',
        '核对 League Fleet intel operation、'
        'a line-item for a safehouse 与停止搜索时间的可疑吻合。',
    ),
    5914: (
        'gaFCArchonTellIntel$text',
        'League Fleet intel operation',
        '核对 League Fleet intel operation、'
        'a line-item for a safehouse 与停止搜索时间的可疑吻合。',
    ),
    6065: (
        'gaPZIntro5$text',
        'algorithmically stripped of contextual descriptions',
        '核对 algorithmically stripped of contextual descriptions；'
        'Alpha Site 与配对 Highlight 脚本须联审，脚本未就绪前保持留审，'
        '不单独回写。',
    ),
    6470: (
        'gaPZDiktatEncounterComm2$text',
        '$rank straightens $hisOrHer uniform, clearly uncomfortable',
        '核对 $rank straightens $hisOrHer uniform, clearly uncomfortable '
        '中不自在的对象。',
    ),
    7439: (
        'gaDataPirateOpenComm$text',
        'You hear, quietly,',
        '核对 quietly 所修饰的声音，以及船员回应 Aye 的内容。',
    ),
    7527: (
        'gaDAScavThreatenScavWeaker$text',
        "We're going to do it like that",
        "核对 We're going to do it like that 的回应语气与 a matter of business。",
    ),
    7530: (
        'gaDAScavThreatenScavPayText$text',
        'Until next time',
        '核对 Until next time 的告别含义及记住玩家面孔的语境。',
    ),
    7573: (
        'gaCOPatherReject1$text',
        'eject the instrument package',
        '核对玩家 eject the instrument package 后仪器被炮火摧毁的顺序。',
    ),
    7589: (
        'gaCOEjectAfter1$text',
        'mumble along with the rest',
        '核对 stumble through the bits 和 mumble along with the rest '
        '的指代，保留祷告情境。',
    ),
    7638: (
        'gaProbePatherOpenComm$text',
        'beyond all reckoning',
        '核对 beyond all reckoning 的含义及断句，保留探测器警告。',
    ),
    7704: (
        'gaVIPPirateDemandPaymentConfirm$text',
        'damage control',
        '核对 Academy 不满后的 damage control，保留仍需处理后果的意思。',
    ),
    7721: (
        'gaVIPMercOption2Sel$text',
        'letter of marque',
        '核对 letter of marque 的私掠授权性质，'
        '与随后选项中的 no warrant 区分；保留 $gaVIP_theMercFaction。',
    ),
    7730: (
        'gaVIPMercAgree$text',
        'pris- passenger',
        '保留 pris- passenger 的中途改口及移送旗舰的要求。',
    ),
    7803: (
        'gaOpPlanetRogueAIConfront1$text',
        'assume denied',
        '核对 assume denied 的假定语气与 CORE ERROR 的含义，'
        '保留故障式断续及 $player.name。',
    ),
    7885: (
        'gaBAPirateGreeting$text',
        'Patchy decryption artifacts',
        '核对 patchy decryption artifacts 与海盗面容逐渐显现的关系。',
    ),
    7925: (
        'pwi_accept$text',
        'via a battered datapad',
        '核对 confirms ... via a battered datapad 的动作关系，'
        '保留弹出 technology package。',
    ),
    7936: (
        'pwi2_accept$text',
        'doing least-harm to holy Creation',
        '核对 doing least-harm to holy Creation，保留祈祷与减轻伤害的意思。',
    ),
    7975: (
        'gaRRChurchGreeting1$text',
        'The Knight',
        '结合前一问候的 knight-captain 与现有军衔术语，'
        '核对 The Knight 的称谓；保留限制及设备销毁事实。',
    ),
    7990: (
        'gaRRChurchBluff1$text',
        'With the office comes power to do some good, I realize',
        '核对 With the office comes power to do some good, I realize '
        '与后文善恶并存的关系。',
    ),
    7996: (
        'gaRRPirateGreeting$text',
        'patchy decryption artifacts',
        '核对 questions 的抱怨对象，'
        '并核对 patchy decryption artifacts 与面容显现的关系。',
    ),
    8384: (
        'fusionLampBeginPlayer$text',
        '[COMMS ID CORRUPTED]',
        '核对 CORRUPTED 的损坏含义，保留通讯、客户和产品字段的方括号。',
    ),
    8389: (
        'fusionLampColorOptions$text',
        '[COLONISTS / EMPLOYEES / CUSTOMERS / OTHER]',
        '核对设备提示语的英文双引号和旁白边界，保留方括号内的四类对象及分隔符。',
    ),
    8446: (
        'cheapComTextRemote$text',
        'surplus stockpile',
        '核对库存过剩是否等同于滞销。保留联系人、商品、地点、数量与价格，'
        '核对同行高亮和地图目标。',
    ),
    8474: (
        'proComDeliverGreetingNotEnough$text',
        'units, exact.',
        "核对 OR 后的第二条备选中的 exact 与 That's the deal，"
        '保留 $proCom_quantity 和 $proCom_commodityName。',
    ),
    8489: (
        'hmdfOfferTextBar$text',
        'It was good to me, once',
        '核对 It was good to me, once 的时间与情绪转折，'
        '保留 $hmdf_hullClass 和 $hmdf_price。',
    ),
    8539: (
        'cpmOfferTextContactUW$text',
        'operation to be set up',
        '核对 operation to be set up 的期限，保留 $cpm_missionCycles 和付款变量。',
    ),
    8565: (
        'cpcOfferTextBar4$text',
        'rare ships and weapons',
        '核对 rare ships and weapons 的货物范围，保留 $cpc_maxCapacity、'
        '$cpc_costPercent 和 $cpc_days。',
    ),
    8585: (
        'psbOfferTextContact$text',
        'in or near $psb_systemName',
        '核对 in or near $psb_systemName 的范围，保留 $psb_dist、'
        '$psb_baseBounty 和 $psb_days。',
    ),
    8648: (
        'extrOfferTextContact1$text',
        'The situation is enough of a mess as it is',
        '核对 The situation is enough of a mess as it is，勿擅加特工落网；'
        '保留 $extr_reward、$extr_marketFaction、'
        '$extr_marines 并与高亮脚本联审。',
    ),
    8952: (
        'LOCRLFbringNews1$text',
        'we would be most blessed and thankful',
        '核对 we would be most blessed and thankful 的受益者，保留 $PersonName。',
    ),
    8954: (
        'LOCRLFbringNews1path$text',
        'we would be most blessed and thankful',
        '核对 we would be most blessed and thankful 的受益者，保留 $PersonName。',
    ),
    9042: (
        'locrlfToldReturningHereticsChurch$text',
        "I didn't know anything about this",
        "核对 I didn't know anything about this 的否认知情含义；"
        "I'll specifically say 未指定听取说明的人。",
    ),
    9098: (
        'AVIPTcheckCompletionCont$text',
        'It seems the politick thing to do',
        '核对 It seems the politick thing to do 与送 VIP 离舰的关系。',
    ),
    9134: (
        'rdsmOfferAsk2$text',
        'polities across the Sector',
        '核对 polities across the Sector 是申请专利所涉政治实体，'
        '保留 $rdsm_megacorpName、$playerName 和 $rdsm_reward。',
    ),
    9225: (
        'dhiBlurb$text',
        'call in a favor',
        '核对 call in a favor 的人情关系，'
        '与同行任务选项联审 $dhi_industry、$dhi_marketName 和地点介词。',
    ),
    9250: (
        'dspOfferTextBar3$text',
        'no terror bombing',
        '核对 no terror bombing 的轰炸限制；保留 $dsp_disruptDays、'
        '$dsp_dist、$dsp_reward、$dsp_marines 的显示与高亮，'
        '核对产业和地点变量。',
    ),
    9275: (
        'TABOPatrolHailTriTachyon$text',
        'attack on our bottom line',
        '核对 attack on our bottom line 的商业含义。',
    ),
    9283: (
        'secoOfferTextBar$text',
        'breaching the security system',
        '核对突破安保与系统瘫痪的区别，保留 $shipOrFleet、$seco_faction、'
        '$seco_price 及一次性优势。',
    ),
    9337: (
        'ddroOfferTextBar1$text',
        'specified location',
        '补核 specified location 与 $ddro_systemName 的关系，'
        '保留 $ddro_dist、$ddro_reward。',
    ),
    9398: (
        'fwtBluffPather2$text',
        'on such short notice',
        '核对 on such short notice 的时间含义，保留 $entity.fwt_theThing。',
    ),
    9402: (
        'fwtOpenComm$text',
        'handmade mechanical wrist chronometer',
        '核对 strange affect 和 handmade mechanical wrist chronometer，'
        '避免增写发光；保留 $entity.fwt_payment、$entity.fwt_thingDesc、'
        '$fwt_itOrThem。',
    ),
    9419: (
        'fwtOpenCommRemnantAggroNoPay$text',
        'capital assurance protocol engaged',
        '核对协议已启用与仅纳入考量的区别，保留 $fwt_thingDesc、方括号及 // 消息结构。',
    ),
    9423: (
        'fwtOpenCommRemnantNoAggroPay$text',
        'CASE terminate-',
        '对照相邻分支的 CASE terminate target_fleet，'
        '保留本行 CASE terminate- 的中断形式、'
        '伦理协议覆写及原有变量和符号。',
    ),
    10335: (
        'andradaOfficeBook$text',
        'a short book of wisdom',
        '核对 a short book of wisdom 及后续读书和研读选项的关系。',
    ),
    11066: (
        'sdtuPostCadenInt2$script',
        'Received secret transponder frequency',
        '核对 Received secret transponder frequency 中 secret 的含义；'
        '与正文同步 fringe jump-point 高亮，'
        '保留 highlight 和 Call $global.sdtu_ref endMusic。',
    ),
    11067: (
        'sdtuPostCadenInt2$text',
        'coming in through the fringe jump-point',
        '核对 coming in through the fringe jump-point 的行动者和路线；'
        '与脚本同步该短语的高亮。',
    ),
    11493: (
        'pirateStationKingBusinessSelEndedFaceToFace$text',
        'Come now',
        '结合对话语气核对 Come now 的劝说或反驳语气，避免理解为移动指令。',
    ),
    11503: (
        'pirateSKtooMuchReasonableC$text',
        'each must contribute what they are best able',
        '核对 each must contribute what they are best able，体现各自贡献最擅长的事。',
    ),
    11508: (
        'pirateStationKingAcceptSel$text',
        "seems that your 'arrangement' is sealed",
        "核对 seems that your 'arrangement' is sealed "
        '的语气及旧译结尾“证实签订”的用字。',
    ),
    11535: (
        'plEnforcerJoinLeagueGoodSel2$text',
        'Lieutenant',
        '核对 Lieutenant 的项目既有军衔译法，并修正登船检查命令中多余的“得”。',
    ),
    11541: (
        'plPunExComms2$text',
        'the Persean League $post',
        '核对两个 OR 备选中 $post 的大小写，以及首段没有理由交谈与不愿交谈的区别。',
    ),
    11548: (
        'PLArmadaWhyBlockade$text',
        'each member polity',
        '核对 each member polity，体现联盟维护各成员政体的权利和自由。',
    ),
    11800: (
        'LCP_cynical$text',
        'godlessly cynical',
        '结合前文核对 godlessly cynical，体现对方指责的犬儒或愤世嫉俗态度。',
    ),
    11823: ('lcMakeDealSelAgainReview$script', CHURCH, CHURCH_NOTE),
    11853: ('lcMakeDealProposal2$script', CHURCH, CHURCH_NOTE + '保留首行赋值。'),
    11893: (
        'sdRaiderCommsAskCommission$text',
        'interfere with Sindrian exports',
        '核对 demonstration of Diktat power、'
        'interfere with Sindrian exports 与 fuel production competition '
        '的关系。',
    ),
    11906: (
        'sdPunExSayDeal$text',
        'follow my orders or find glorious death',
        '结合誓死执行命令的语境核对 follow my orders or find glorious '
        'death；核对 Your destruction 的指向，勿自行限定为殖民地。',
    ),
    11911: (
        'sdPunExCommsSDcom$text',
        'the comms stabilize',
        '核对通讯恢复稳定的含义及 Sindrian Diktat 的身份，'
        '保留 $Post 与 $PlayerName 的大小写。',
    ),
    11936: (
        'SDMakeDealSelCom2spider$text',
        'rooting out',
        '结合询问蜘蛛在做什么的上文，核对 Why 的语气和 rooting out 的回答。',
    ),
    11975: (
        'hegInevestigatorRespAItoolSel$text',
        'legally caretake such devices',
        '核对 legally caretake such devices，区分保管与使用。',
    ),
    12062: (
        'PKPathRecoverMission3$text',
        'Until the end of the world',
        '核对 shall end 与 Until the end of the world 的期限关系，避免增加永久承诺。',
    ),
    12079: (
        'PKPatherRecoverMissionSelGenFail$text',
        'use the information so-revealed to ourselves for your own ends',
        '核对 use the information so-revealed to ourselves for your own '
        'ends 的利用关系；保留原文情报来源的歧义，勿预设由哪一方透露。',
    ),
    12196: (
        'pk_givePKPatherSel$text',
        'Word of your... cooperation shall be spread',
        '核对 True Faithful 在左径语境中的信徒身份；'
        '核对 Word of your... cooperation shall be spread '
        '的消息内容和传播对象。',
    ),
    12223: (
        'pk_hegPaySelAdmiral$text',
        'Central Command',
        '核对将军分支的 Central Command，区别于普通军官的 superior officer。',
    ),
    12290: (
        'PKDiktatExecutorNotReady$text',
        "It's not ready.",
        '结合随后 Executor-class battleship 已准备好的分支，明确 It 所指的舰船。',
    ),
    12465: (
        'PKTellAboutSentinelAIFleet$text',
        'goes still',
        '核对 goes still 的动作；保留 COMSEC 威胁及对方故作轻松的语气。',
    ),
    12467: (
        'PKTellAboutSentinelAIFleetHegCom$text',
        'as per the conditions of your condition',
        '核对 goes still 和 as per the conditions of your condition，保留 COMSEC。',
    ),
    12496: (
        'shrineConvAskJangala2$text',
        'what is said of idleness',
        '核对 what is said of idleness，体现对闲谈或闲散的告诫。',
    ),
    12689: (
        'bqfsASkedForSuppliesDeclineColony$text',
        '$hisOrHer words alone would imply',
        '核对 $hisOrHer words alone would imply，区分客套措辞与实际语气。',
    ),
    12807: (
        'gaDHOhook3$script',
        'Highlight "vast fortune" highlight',
        '与正文同步 vast fortune 的高亮词和词界。'
        '保留 Highlight 及末尾额外的 highlight 参数，不改命令结构。',
    ),
    12808: (
        'gaDHOhook3$text',
        'The message cuts off.',
        '核对 The message cuts off 的表述，'
        '不要将未明确证实的断讯原因写成事实；'
        '注意与既有 vast fortune 高亮配对。',
    ),
    12908: (
        'gaDHOnamelessRock2$text',
        '"$PlayerSirOrMadam,',
        '保留句首 $PlayerSirOrMadam 的大写形式，与阵列对话的玩家称谓联审。',
    ),
}

# 只验证与复审理由直接相关的旁列；其它已有回执的显示格仍由全表对账。
PAIRS = {
    3167: 'SetTextHighlights "Persean League" "Church"\n$askedAboutFactions = true 0',
    11066: (
        'SetTextHighlights "fringe jump-point"\n'
        'AddTextSmall "Received secret transponder frequency" highlight\n'
        'Call $global.sdtu_ref endMusic'
    ),
    12807: 'Highlight "vast fortune" highlight',
}
NILE_SCRIPTS = (2558, 2572, 2606, 2651, 2682, 2695, 2705)


def verify_evidence(index: int, row: dict, previous: str) -> None:
    """Verify paired review evidence without granting write permission."""
    script = row['script']
    if index in NILE_SCRIPTS:
        _require(
            script.splitlines().count(NILE) == 1
            and previous.splitlines().count(
                'AddTextSmall "获得了突袭 Nile Virens 藏身处的方案" highlight'
            )
            == 1,
            f'#{index} Nile Virens 小字变化',
        )
    elif index in PAIRS:
        _require(
            script == PAIRS[index] and SPECS[index + 1][1] in row['text'],
            f'#{index} 联审正文或高亮脚本变化',
        )
    elif index in (11823, 11853):
        prefix = (
            ['$player.wasOfferedChurchImmigrationDeal = true'] if index == 11853 else []
        )
        lines = script.splitlines()
        _require(
            len(lines) == len(prefix) + 4
            and lines[:-4] == prefix
            and lines[-4].startswith('SetTooltip lcDealConfirm "')
            and CHURCH in lines[-4]
            and lines[-3]
            == (
                'SetTooltipHighlights lcDealConfirm "Knights of Ludd" "Luddic '
                'Majority" "Luddic Majority"'
            )
            and lines[-2].split()
            == ['SetTooltipHighlightColors', 'lcDealConfirm', 'luddic_church']
            and lines[-1]
            == (
                'AddTextSmall "Removes benefits of Luddic Majority on your '
                'colonies" highlight'
            )
            and row['options'].startswith('lcDealConfirm:')
            and '将失去 卢德信众' in previous,
            f'#{index} 协约提示或绑定变化',
        )
    elif index in (1580, 1582, 3781):
        amount, defect = {
            1580: ('10', '，10 单位'),
            1582: ('10', '。10 单位'),
            3781: ('10,000', ' 10000 星币'),
        }[index]
        _require(
            f'SetTextHighlights {amount}' in script.splitlines() and defect in previous,
            f'#{index} 数字或高亮边界变化',
        )
    elif index in (5373, 12908):
        _require(
            '"$PlayerSirOrMadam' in row['text'] and '"$playerSirOrMadam' in previous,
            f'#{index} 玩家称谓大小写变化',
        )
    elif index in (11541, 11911):
        source, old = row['text'].split('\nOR\n'), previous.split('\nOR\n')
        expected, prior, count = (
            ('$post', '$Post', 2) if index == 11541 else ('$Post', '$post', 1)
        )
        _require(
            len(source) == len(old) == count
            and all(
                expected in a and prior in b for a, b in zip(source, old, strict=True)
            ),
            f'#{index} 职务变量或备选变化',
        )
    elif index == 6065:
        _require(
            script == "Highlight 'Alpha Site'" and 'Alpha Site' in row['text'],
            '#6065 高亮变化',
        )
    elif index == 8389:
        _require(
            row['text'].count('"') == 2 and '"' not in previous, '#8389 设备引语变化'
        )


def verify_routes(table: dict) -> None:
    for target, senders in (
        (
            'gaDHO_namelessRock2',
            ('gaDHOnamelessRockA', 'gaDHOnamelessRockB', 'gaDHOnamelessRockC'),
        ),
        (
            'lcMakeDealProposal2',
            ('lcMakeDealProposal1secular', 'lcMakeDealProposal1faithful'),
        ),
    ):
        for rid in senders:
            _require(
                table[rid]['script']
                == f'$option = {target} 0\nFireBest DialogOptionSelected',
                f'{rid} 转发变化',
            )
    for rid, action in (
        ('gaFCFikenhildBotherVIPoptA1', 'gaFC_fikenhildBotherVIPoptAsel1'),
        ('gaFCFikenhildBotherVIPoptA2', 'gaFC_fikenhildBotherVIPoptAsel1'),
        ('lcMakeDealSelAgain', 'lcMakeDealReview'),
        ('gaDHOhook2', 'gaDHO_hook3'),
    ):
        options = table[rid]['options'].splitlines()
        _require(
            len(options) == 1 and options[0].startswith(action + ':'),
            f'{rid} 选项入口变化',
        )
