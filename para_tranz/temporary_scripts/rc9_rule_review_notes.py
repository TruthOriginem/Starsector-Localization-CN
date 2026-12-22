"""RC9 主表复审：索引只用于核对，按完整键导出，不写回译文。"""

# 省译或代词大小写差异本身不足以推定错误；只收录另有复核依据的项。
REVIEW_NOTES = {
    805: (
        'marketPostOpenNoTrade$text',
        '核对 after you identify yourself 的时序，'
        '并与同行 transponder turned off 高亮联审。',
    ),
    809: (
        'marketPostOpenNoTradeOffOpen$text',
        '核对 after you identify yourself 和 '
        'prevent identification，留意 might 的语气及同行高亮。',
    ),
    1427: (
        'sal_derelictDefault$text',
        '$aOrAn 修饰的实体未必是舰船；核对旧译固定量词。',
    ),
    1479: (
        'lppHookResponseTroll$options',
        '新增 (provoke)，与 lppHookResponseProAI 的 (truth) 和同行 SetTooltip 区分。',
    ),
    1530: (
        'lppHookCurateInfoDump$text',
        '核对首句中各圣地的关系及额外引入的画线说明；'
        "两处 Pilgrim's Path 与高亮须一致。",
    ),
    1868: (
        'lppVolturnShrineRevisit2$options',
        '选项已改为进入 Standfast 对话，点蜡烛移至 '
        'lppVolturnShrineCandleOpt，勿沿用旧动作。',
    ),
    2251: (
        'lkeChalcedonGreetLokeRaid$text',
        '备选 2 遗漏了 Captain $PlayerName，分支间不得串用变量。',
    ),
    2485: (
        'lkePatherFleetStartCotton$text',
        '复核 I know not what to make of this 的含义，区分判断和行动。',
    ),
    2870: (
        'lkeVirensRaidFinishedB$script',
        '首行 MarketCMD addUnrest 的动荡原因与 '
        'AddTextSmall 均可见；保留命令、市场 ID、数值及控制行。',
    ),
    4073: (
        'BFFIstationTalk2fight$text',
        '核对 catches $himOrHerself，原文未提及压低嗓音。',
    ),
    4116: (
        'BFFIpsRuseOpenMean$text',
        '核对秘密提供安全代码的人，勿与前句的复数主语混淆。',
    ),
    4694: (
        'tut_janContactReport1$text',
        '第一段缺闭引号，且漏掉说话和放下数据板的动作。',
    ),
    4768: (
        'scavBuyHTDataSel2$script',
        '仅改显示参数，第三个高亮须与同行正文词界匹配，'
        '保留新增 DoCanAffordCheck 和颜色顺序。',
    ),
    4769: (
        'scavBuyHTDataSel2$text',
        '旧译额外添加当地测绘信息，须区分近期已获得数据的分支，'
        '与同行 Highlight 的第三个参数联审。',
    ),
    4807: (
        'ttli_extendLoanTextMajor$text',
        '核对 as if to $himOrHerself 和 $ttli_repaymentAmount 后的孤立右花括号。',
    ),
    4822: (
        'saic_initialText$text',
        '原文未指定在酒吧见面；核对 $saic_marketOnOrAt、$saic_marketName 的组合。',
    ),
    4829: (
        'cTap_defenderDesc$text',
        '区分开头的 $shipOrFleet 与末句写明的 fleet；核对 shapes detach 的动作。',
    ),
    4858: (
        'psi_pilotGreeting$text',
        '旧译漏句 $HeOrShe almost looks natural.，另核对同行通讯选项。',
    ),
    4859: (
        'psi_pilotGreeting$options',
        '旧译遗漏 then consider the price；保留选项顺序、ID 与 $personName。',
    ),
    4861: (
        'psi_pilotGreetingTalkedTo$options',
        '旧译遗漏 then consider the price；与 psi_pilotGreeting 首项标点有别。',
    ),
    4862: (
        'psi_pilotBarter$text',
        '核对 $psi_credits 后的孤立右花括号、议价对象及 Like we should have。',
    ),
    4937: (
        'gaOpenDialogDuringTutorial$text',
        '核对 harried-looking 和 who screwed up here 的指代及分工，注意原文引号边界。',
    ),
    4974: ('goToGA_barEvent4$text', '首段引号未闭合；区分原文写定的人称和动态代词。'),
    5306: (
        'gaKA_ttBusinessSel$text',
        '复核 conclusion leapt at 与偏见的因果关系，勿添加原文没有的对象。',
    ),
    5310: (
        'gaKA_ttAppreciateSel$text',
        '核对 drops the perfect smile，旧译反义；'
        '另漏掉 By entering Tri-Tachyon space-。',
    ),
    5513: (
        'gaFCFikenhildCavinLeaveInterruptA-PL$text',
        '旧译缺 Demarchon $PlayerName 中的玩家名，注意变量大小写。',
    ),
    5557: (
        'GAFCSiyavongFikenhildGreet3$text',
        "核对 don't we 后的 $playerName，旧译省去了玩家名。",
    ),
    5767: (
        'gaFCKapteynBossAppealFailure$text',
        '核对 for a handful of credits and a pat on the head 的报酬与语气。',
    ),
    5814: ('gaFCKapteynBarBribe1$text', '$shipOrFleet 可指单舰，旧译固定为舰队。'),
    5893: (
        'gaFCArchonAskGalatia$text',
        '核对前两段引号，并补查 A note of indignation '
        'enters $hisOrHer speech. 的漏译。',
    ),
    5924: (
        'gaFCArchonLetMeSeeHerAvoid$text',
        "核对 if that's really who you are 对玩家身份的质疑及 $playerName。",
    ),
    5945: ('gaFCLaicailleVisit1$text', '核对 Archon $personLastName，旧译省去了姓氏。'),
    6163: (
        'gaPZTalkCulannAdmin$text',
        '旧译误解 major polities，且 $playerName 大小写错误。',
    ),
    6354: (
        'gaPZ_hegHubVanish2$text',
        '旧译把最后一处 $personRank 固定为男性代词，须保留职级信息。',
    ),
    6472: (
        'gaPZ_diktatSecondCont$text',
        '核对 in this volume 所指的空间范围，勿误作交易量。',
    ),
    6761: (
        'gaATGhegFleetCom2$text',
        '核对 deliberately 的语气及说话人性别，勿固定为男性。',
    ),
    7466: (
        'gaDAMissionTextRemnants$text',
        '复核 eyes go wide 的含义和读数据板时的动作，注意原文引号边界。',
    ),
    7515: ('gaDAKantaSentMe2a$text', '核对 Freedom! At last!，勿与 at least 混淆。'),
    7536: (
        'gaDAScavBluff3$text',
        "核对 can't even bring $himOrHerself "
        'to say it 及 as they say，避免漏句或误指。',
    ),
    7609: (
        'gaProbeObjectInteractionBlewUp1$text',
        '核对 pull the $shipOrFleet back，旧译固定为舰队。',
    ),
    7666: ('gaProbeConfrontAfter2$text', '旧译漏掉 $HeOrShe stammers 的动作和说话人。'),
    7754: ('gaVIPRevengeTrick$text', 'You interrupt 未指定对方性别；旧译写死为男性。'),
    7870: (
        'gaBAPatherConfront$text',
        '核对 $gaBA_costNormal 前的孤立左花括号、反身代词和价格高亮。',
    ),
    7881: ('gaBAPatherBluff2$text', '原文未指定男性；核对 $hisOrHer fellows 的关系。'),
    7883: (
        'gaBAPatherBluff3$text',
        '旧译添加了 $brotherOrSister 和额外对白；复核 traitorous revelation。',
    ),
    7957: (
        'gaRRMissionTextPirate1$text',
        '第三段对白缺闭引号；复核地点变量及同行高亮。',
    ),
    7998: (
        'GARRPirateMainOptions$text',
        '核对 $gaRR_costHigh 前的孤立左花括号及同行高亮。',
    ),
    8013: (
        'gaRRPirateBluff$text',
        '核对 when dealing with shiny-clean academics 的主语及上下句人称。',
    ),
    8017: (
        'gaRRPirateBluff2$text',
        '核对 cracked datapad 中 cracked 的物理含义，旧译作“破解版”。',
    ),
    8038: (
        'gaTJMissionText4$text',
        '末段缺闭引号；核对研究员登舰的指代和同行距离高亮。',
    ),
    8054: (
        'gaTJPlanetContact$text',
        '核对 rads and ruin 与时间跨度的关系，原文并未说当地一无所有。',
    ),
    8064: (
        'gaTJPlanetContactHaveTJ$text',
        '复核 primary reactor is missing some '
        'shielding 的比喻与人称；联审 Transverse Jump 高亮。',
    ),
    8068: (
        'gaTJPlanetContactTakeNN$text',
        '检查“马上就回来找你了”的用字和多出的 $gaTJ_heOrShe。',
    ),
    8400: (
        'contactGreetingSpacer$text',
        '第二个备选把 $heOrShe 替换为了 $personName，核对分支变量。',
    ),
    8450: (
        'cheapComPickupGreeting$text',
        '原文未写明货物滞销或玩家著名；核对交货数量、单价及收货条件。',
    ),
    8465: (
        'proComTextRemote$text',
        '核对“介于”用字及 $proCom_PersonPost 与 $proCom_personName 间的关系。',
    ),
    8469: (
        'proComTextLocalBarUnderworld$text',
        '核对 brushes off 的动作及后续说话语气，旧译额外加入粗俗措辞。',
    ),
    8478: (
        'proComDeliverGreetingUnderworld$text',
        "第二个备选中人物神情及 I thought you'd look different 均被反译。",
    ),
    8508: (
        'dcomOfferTextBar2$text',
        '核对 logistics zone 的具体含义和 $dcom_marketFactionArticle 的拼接。',
    ),
    8511: (
        'dcomOfferTextContact$text',
        '核对 logistics zone 的具体含义、地点变量及人物代词。',
    ),
    8515: (
        'DCOMMercHail$text',
        '核对战斗警报的反光与人物情绪的区别，保留地点和人物变量。',
    ),
    8561: (
        'cpcOfferTextBar2$text',
        '核对 $cpc_costPercent 后的孤立右花括号及同行高亮。',
    ),
    8578: (
        'cpcOfferTextBarCoilGun4$text',
        '核对 $cpc_costPercent 后的孤立右花括号及同行高亮。',
    ),
    8645: (
        'extrOfferTextBar1$text',
        '核对 holds, or has held, command 的时态以及遗漏的 colony。',
    ),
    8651: (
        'extrOfferTextBar2$text',
        '核对被识破者性别及 $extr_marketOnOrAt、$extr_marketName 出现位置，联审高亮。',
    ),
    8654: (
        'extrOfferTextContact2$text',
        '核对 retinue、市场地点及重复出现的 $extr_marketName；复核控制面板动作的主语。',
    ),
    8657: (
        'extrOfferTextBar3$text',
        '勿写死被发现者的性别；核对地点变量及重复出现的 $extr_marketName。',
    ),
    8660: (
        'extrOfferTextContact3$text',
        '核对 Pathers 高亮与孤立右花括号；注意操作控制面板的主语。',
    ),
    8963: ('LOCRLsayPather$text', '漏译 blinks，旧译还将物主代词写死为男性。'),
    9008: (
        'locrlfOfferTextBarAgain$script',
        '联审 SetTooltip 与 showMap。引号必须正确转义，保留 '
        'FireAll locrlfOfferTextBar2opts 和任务变量。',
    ),
    9018: (
        'locrlfOfferBarCynicalRewardAsk$text',
        '核对 Ruralist 和 Currying talent，区分酒吧分支的 $locrlf_HeOrShe 与普通代词。',
    ),
    9025: (
        'locrlfOfferCynicalRewardAsk$text',
        '本通讯分支使用 $HeOrShe，旧译误用酒吧分支的 $locrlf_HeOrShe。',
    ),
    9078: (
        'LPTcheckNonMarketContRichOneOff$text',
        '核对 $lpt_HeOrShe、$lpt_hisOrHer 的指代，避免硬编码男性。',
    ),
    9117: (
        'MOTRplayerColonyNarcNo$text',
        '复核 we had a good run 的语境及后一句的主语。',
    ),
    9262: ('taboOfferTextBar$text', '$tabo_reward 前有孤立左花括号，核对报酬高亮。'),
    9306: (
        'hijackOperation2$text',
        '核对 skeleton crew stowing sidearms 的人数和动作，以及 $himOrHerself 的强调。',
    ),
    9317: (
        'jabrOfferTextBar1$text',
        '$jabr_marketName 后有孤立右花括号，核对地点和高亮。',
    ),
    9320: (
        'jabrOfferTextContact1$text',
        '核对两处 $jabr_marketName、市场防御说明及 '
        '$jabr_marketFaction、$jabr_reward 的标记边界。',
    ),
    9409: ('fwtOpenCommMercAggroNoPay$text', '核对耸肩时的语气、哼歌动作及反身代词。'),
    9704: (
        'kdOtherPostAskKanta$text',
        '按 OR 分段核对 lets that hang 和 Only goes one way.，注意联络方向。',
    ),
    10312: (
        'ttContactBribeRep10mOffer$text',
        '金额前有孤立左花括号，保留 10,000,000 并联审高亮。',
    ),
    10336: (
        'andradaOfficeBook$options',
        '注意 (lie) 和新增的 andradaOffice_book1sd 分支，与同行 SetTooltip 配套。',
    ),
    10597: (
        'sdtuTraitorPatrolDemandSurrenderB$text',
        '核对 your fleet 及回头的动作，旧译另加了 $shipOrFleet。',
    ),
    10858: (
        'sdtuUmbraAskAgentQM4$options',
        '第一项改由玩家作出保证；核对两项中 they 的指代。',
    ),
    11116: (
        'sdtuMercGreetingGotDebrisHeg$text',
        '旧译增加了一整句停顿和解释，注意原文的人称变量数量。',
    ),
    11434: (
        'kpContact$options',
        '保留优先级 10:，$foundContactFaction '
        '可能自带空格和“的”，核对与 $foundContactPost 的拼接。',
    ),
    11638: (
        'plLeaveLeagueMulti$options',
        '多殖民地分支，保留 3: 和动作 ID，复核与单殖民地版本的区分。',
    ),
    11640: (
        'plLeaveLeagueMultiRH$options',
        'Reynard Hannan 的多殖民地分支，保留 3: 并与 plLeaveLeagueMulti 对照。',
    ),
    11670: ('notRH_joinLeagueSel$text', '复核目光移开和耸肩两个动作的主语。'),
    11751: (
        'ttMakeDealOptSelContactArroyo2$text',
        "核对 your colonies' 所指势力及市场规模的归属，"
        '与 increased accessibility 高亮联审。',
    ),
    11757: (
        'ttVIPCounterRaidingSel0$text',
        '核对 admission of guilt 的具体含义及协定名称标点。',
    ),
    11885: (
        'kolt_handoverConfirmSel$text',
        '核对骑士长官的单复数、Seconds are called '
        'in 的主语及 genuine giddiness 的语气。',
    ),
    11901: (
        'sdPunExComms2$options',
        '新增第三项 sdPunEx_sayDirect，核对同行提示，保留其他动作和优先级。',
    ),
    11932: ('SDMakeDealSelCom$text', '眼神、说话和摇头的主语混淆，核对两处 $heOrShe。'),
    12198: (
        'pk_uselessPatherSel$text',
        '核对 stops $himOrHerself 与 realizing 的主语，旧译误指玩家。',
    ),
    12261: (
        'pk_ttFreeSel$text',
        '核对 I include myself among that esteemed group 中包含的人及厌恶表情。',
    ),
    12485: ('shrineConvJobResponse$text', '结尾的对白缺闭引号。'),
    12847: (
        'gaDHOvisitElekHubSelA2$options',
        "第三项由 That's 改为 That sounds，核对语气与三个动作 ID。",
    ),
}
