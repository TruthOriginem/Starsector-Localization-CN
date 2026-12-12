"""RC9 主表补查。按字段列出在役、另核旧译、不可达与开发入口，ID 区分大小写。"""

# 不能依据 ID 是否含 Dev 判断。开发菜单的子规则通常只检查所选动作。
# 未完工的 gaKAFC 链无入口；战后 Volturn 再访由五分规则遮蔽；
# Imoinu 首次回访标志在问候之前设置。其余排除项为互斥前置、未置位、禁用入口或纯控制。
# 三条退休脚本的提示 ID 含多余冒号，不能绑定按钮，保留原版待控制复核。

DRAFT = {
    'text': (
        """
        stellarShadeDialog abyssalLight_dwellerContSelJuv
        abandonedStationDisallowUseExt greetingsPirateAskoniaARC
        greetingsPirateAskoniaARC2 relLevelSDHectorMoreInfo
        relLevelSDHectorMoreInfoCol convDefaultGreetingSoldierTOff
        convDefaultGreetingSpacerTOff convDefaultGreetingOfficialToff
        convDefaultGreetingBusinessToff convDefaultGreetingVillainToff
        convDefaultGreeting2Toff convEndRude tOffPatrolOpenCommWeirdHulls
        sal_forceRecoveryOptNoSel lppHookCurateSegueNot lppVolturnVisitDenied
        lppVolturnVisitRazedSD lppVolturnVisitRazedSDfirstTime
        lppVolturnVisitRazedNotSD lppVolturnVisitRazedLuddicFirstEver
        lppVolturnVisitRazedLuddicFirstAgain lppVolturnVisitRazed2
        lppVolturnVisitRazed2firstTime lppVolturnVisitRazed2Luddic
        lppVolturnShrineRevisitRazedLuddicA PostSDRvolturnShrineRevisit3Luddic
        lppVolturnShrineRevisitRazedOther lppVolturnShrineRevisitRazedLuddic
        lppVolturnShrineRazedLeave lppVolturnRazedAskWhat1sd lppVolturnRazedAskWhat1
        lppVolturnRazedAskWhatSD2 lppVolturnRazedAskWhat2 lppVolturnRazedDoLeave
        lppVolturnRazedLuddicCurate1 lppVolturnRazedLuddicCurate2
        lppVolturnRazedLuddicCurate2revisit lppVolturnRazedLuddicCurate3
        lppVolturnRazedLuddicCurate4a lppVolturnRazedLuddicCurate4aRe
        lppVolturnRazedLuddicCurateLookA lppVolturnRazedLuddicCurateLookB
        lppVolturnRazedLuddicCurateLookBalt lppVolturnRazedLuddicCurate4b
        lppShrineRazedFirstTime1 lppShrineRazedFirstTime2 lppShrineRazedFirstTime3
        lppShrineRazedFirstTime4a lppShrineRazedFirstTime4aMet
        lppShrineRazedFirstTimeLookA lppShrineRazedFirstTimeLookB
        lppShrineRazedFirstTime4b lppShrineRazedFirstTime5 lppShrineRazedFirstTime5do
        lppShrineRazedFirstTime5dont lppShrineRazedFirstTime5dontB
        lppShrineRazedDone1a lppShrineRazedDone1b PostSDRvolturnShrineRevisit
        PostSDRvolturnShrineRevisitStillSD PostSDRvolturnShrineRevisitSDhec
        PostSDRvolturnShrineRevisit2 PostSDRvolturnShrineRevisit3
        lppVolturnShrineRevisitTalk aem_runSensorPackageOptionNoScan
        dcall_openCommsPirates tut_stationCommanderComms buyHTDataNeverMindSelAristo
        bar_descDiktatReformer bar_descNomios cTap_defenderDesc2 oc_check
        oc_officerAnswerSelFirstComplaint oc_officerAnswerSelComplainAgain
        oc_offerApologySel oc_savingOnCombaPaySel oc_convinceToStaySel oc_letThemGoSel
        oc_cutCommLinkOfficerConvSel bairdIntroHubWhyShouldPost2AC
        GAKAarroyoGargoyleExpensesSel SiyavongGreetingFirst SiyavongGreeting
        SiyavongGreetingAgain gaFCsiyavongGreeting GAATGintroAsk3daud
        GAATGintroAsk3daudA GAATGintroAsk3daudB GAATGintroAsk3daudC gaATGIntroAsk3daud
        gaATGcontactYaribay5aHegDef gaATGcontactYaribayA2daud
        gaATGdaudMeetingSetupHegDef gaATGdaudMeeting3hegdef gaATGdaudMeeting6hegdef
        gaATGdaudMeeting7again gaATGdaudMeetingHubEnd2 asebDefaultGreetingAgain
        contactMHOpenTextSR contactMHOpenTextSD contactMHOpenTextFF
        contactMHOpenTextAR contactMHOpenTextOF contactMHOpenTextBS
        contactMHOpenTextSC contactMHOpenTextVN contactMHOpenTextPA mcbBlurbHighImport
        mcbBlurbTT mcbBlurbTTHighImport mcbOfferTextContactHighImport
        SDRgreetingStandfastFromReynard SDRgreetingStandfastFromOrcus
        SDRstandfastIntroOptAsel SDRstandfastIntroOptAselRao SDRstandfastIntroOptBsel
        SDRstandfastIntroOptBselRao SDRstandfastIntroOptCsel
        SDRstandfastIntroOptCselRao SDRstandfastIntro1sd SDRstandfastIntro1sda
        SDRstandfastIntro1Rao SDRstandfastIntro2 SDRstandfastIntro3a
        SDRstandfastIntro3b SDRstandfastIntro3c standfastShrineLeave2
        standfastVSDCofferTooSoonA standfastVSDCofferTooSoonB
        standfastVSDCofferHelpFirst standfastVSDCofferHelpFirstShrine
        standfastVSDCofferHelp standfastVSDCacknowledgeWeapons
        standfastVSDCacknowledgeCredits standfastVSDCofferHelpCredits
        standfastVSDCofferHelpCredits2 standfastVSDCofferHelpCredits2b
        standfastVSDCOfferHelpSupplies2 standfastVSDCOfferHelpSupplies2b
        standfastVSDCOfferHelpWeapons2 standfastVSDCOfferHelpWeapons2b
        standfastVSDCOfferDone2 standfastVSDCOfferDone2during defaultRaoGreetingAgreed
        defaultRaoCommission2b SD7SconfrontRaoAboutKillingSelA
        SD7SconfrontRaoAboutKillingSelB SD7SconfrontRaoAboutKillingSelC
        SD7SconfrontRaoAboutKillingOpts RaoConfrontAboutKilling2aHeg
        RaoConfrontAboutKilling2aPL RaoConfrontAboutKilling2a
        RaoConfrontAboutKilling2b RaoConfrontAboutKilling2d RaoConfrontAboutKillingOut
        RaoAskDolosOptsAsel1 RaoAskDolosOptsAsel2 RaoAskDolosOptsBsel1
        RaoAskDolosCreditsA RaoAskDolosCreditsB RaoAskDolosCredits2
        RaoAskDolosCredits3a RaoAskDolosCredits3b RaoAskDolosCredits4
        RaoAskDolosOptsCsel1 RaoAskDolosOptsCsel2a RaoAskDolosOptsCsel2b
        RaoAskDolosOptsCsel2c RaoAskDolosOptsDsel1 RaoAskDolosOptsDsel2a
        RaoAskDolosOptsDsel2b RaoAskDolosOptsEsel1 RaoAskDolosOptsEsel2
        RaoAskDolosOptsFsel1 RaoAskDiktatDolosYourTurnSel bellamyAskKantaSel
        bellamyAskKanta2a KDSKgreetingMurderedLoke KDSKgreetingMurderedLoke2
        KDSKgreeting2a KDSKaskToMeetKantaSel kdKantaAudienceIn
        kdKantaAudienceInColNoProt kdKantaAudience1Bluffs kdKantaAudience1Bluffs2
        kdKantaAudienceHubFromKPpres kdKantaAudienceHubFromKP
        FortunaKatoDefaultGreeting FortunaKatoDefaultGreetingDefault
        SDSEFortunaKatoGreetingToAchilles FortunaKatoDefaultGreetingHorus
        FortunaKatoDefaultGreetingNeutral FortunaKatoDefaultGreetingReynard
        FortunaKatoDefaultGreetToReynardA FortunaKatoDefaultGreetToReynardB
        FortunaKatoDefaultGreetToHorusA FortunaKatoDefaultGreetToHorusB
        FortunaKatoDefaultGreetingReynardB HorusGreetingDefaultAgain
        HorusGreetingKnown HorusGreetingContact HorusGreetingContactAgain
        SD7SyaribayDiscussStartSel SD7SyaribayDiscussStart2 SD7SyaribayDiscussStart3
        SD7SyaribayDiscussStartGive SD7SyaribayDiscussStartGiveB SD7SyaribayDiscussSiy
        SD7SyaribayDiscussSiySelA SD7SyaribayDiscussSiySelD
        SD7SyaribayDiscussSiySelDyes SD7SyaribayDiscussSiySelDno HorusAskFortunaHub
        HorusAskFortunaVisionLeague HorusAskFortunaLuddicDardan
        SDRhorusAskFortunaBackAchilles SDRhorusAskFortunaBackAchillesA
        SDRhorusAskFortunaBackAchillesB SDSEyarAskReySupportSel
        SDSEhorusSelectSideMehA SDSEyarAskReySupportSide SDSEyarAskReySupportSideSDR
        YaribayAskReynardAskonia YaribayAskReynardAskoniaA YaribayAskReynardAskoniaB
        RHannanGreetingRealFavor RHannanGreetingReal2dislike SD7SzgrBringFiles2
        SD7SzgrBringFiles2b ZGRpostGADHOelekPrefer3found ZGRacknowledgeDiktatBalt
        ZGRacknowledgeDiktatC ZGRacknowledgeDiktatCalt ZGRstartPitch10another
        ZGRstartPitch10mercsAnother ZGRstartPitch12again HyderGreetingStart
        HyderGreetDefault HyderGreetDefaultHostile HyderGreetDefaultSD
        HyderGreetDefaultTrustPostSTDU HyderGreetDefaultPostSTDU
        HyderGreetDefaultSDPostSTDU defaultCadenGreeting defaultCadenGreetPostSDTUcom
        PostSD7SMacarioStart SD7SmacarioUrgentMatter1 SD7SmacarioBringMatter2SDcom
        SD7SmacarioBringMatter2 SD7SmacarioTellFoundSons SD7SmacarioTellFoundSons2
        SD7SmacarioTellFoundSons3 SD7SmacarioTellFoundSons3check
        SD7SmacarioTellFoundSons4 SD7SmacarioTellFoundSons5 sdtuSafehouseEndSD
        umbraWarbossHelpFight1b kpAudienceStart kpLeonidas_sel
        ReynardLeavePLconfirmSelA ReynardLeavePLconfirmSelB
        LeavePLduringSDSEblurbGeneric ReynardLeavePLcheckSDSEb LeavePLcheckSDSEb2yes
        LeavePLcheckSDSEb2no barPAA0 barPAA0b barPAA1 barPAA1b barPAA2
        gaDHOvisitElekHubSelA2c defaultElekGreeting defaultElekGreetingAgain
        KOjoveOpenComms KOjoveOpenCommsOwe100k KOjoveOwe100kPaySel
        KOjoveOwe100kOptsNoSel KOjoveOwe100kOptsNoLieSel KOjoveOwe100kOptsNeverSel
        KOjoveOwe100kOptsNeverCancel KOjoveOwe100kOptsNeverConfirm GalluBlancGreeting
        GalluBlancGreetingTT GalluBlancGreetingAgain GalluBlancGreetingAgainMad
        BlancDefaultBack BlancTalkCryosanctumStart BlancCryoAccounts1mSel
        BlancCryoAccountsMilLieSel BlancCryoAccountsMilLie2
        BlancCryoAccounts500kSelBut BlancCryoAccounts500kSel BlancCryoAccountsDsel
        BlancCryoAccountsCsel BlancCryoAccountsC2 BlancCryoAccountsC3
        BlancCryoAccountsPass BlancTalkCryosanctumHub BlancCryoStoreLeo
        BlancCryoStoreLeoAgain BlancCryoStoreLeoAccept BlancTalkCryoPackageSel
        BlancTalkCryoPackageBudget BlancTalkCryoPackageBudget2 BlancTalkCryoPackageMid
        BlancTalkCryoPackageMid2 BlancTalkCryoPackageDeluxe BlancTalkCryoPackageBest
        BlancTalkCryoPackageBudgetSel BlancTalkCryoPackageMidSel
        BlancTalkCryoPackageDeluxeSel BlancTalkCryoPackageBestSel
        personnelOfficerGreeting personnelOfficerGreetingTooSoon
        personnelOfficerLookForOfficersSel PersonnelOfficerPersonalityPicked
        PersonnelOfficerPicksMade CallSupportFleetPickTargetSupport
        CallSupportFleetPickTargetCombat CallSupportFleetTargetSupportBase
        CallSupportFleetTargetCombatBase CallFleetTargetSelected csf_normalSel
        csf_instantSel resupplyOpenComms resupplyOpenCommsAlreadyGave
        csf_giveResourcesSel sellStuffToFleetSelSupport sellStuffToFleetSelScav
        sellStuffToFleetSelScavHostile SellToFleetFinishedSupport
        SellToFleetFinishedScav taskForceOpenComms taskForceOpenCommsReturn
        csf_followMeSel csf_staySel csf_extendSel
        """.split()
        + ['SD7SyaribayDiscussStartGive2 ']
    ),
    'options': (
        """
        lppHookResponseProAI lppVolturnVisitRazed2 lppVolturnVisitRazed2firstTime
        lppVolturnVisitRazed2LuddicOptA lppVolturnVisitRazed2LuddicOptB
        lppVolturnShrineRazedLeave lppVolturnRazedAskWhat1sd lppVolturnRazedAskWhat1
        lppVolturnRazedAskWhatSD2 lppVolturnRazedAskWhat2 lppVolturnRazedLuddicCurate1
        lppVolturnRazedLuddicCurate2 lppVolturnRazedLuddicCurate2revisit
        lppVolturnRazedLuddicCurate3 lppVolturnRazedLuddicCurate4a
        lppVolturnRazedLuddicCurate4aRe lppShrineRazedFirstTime2
        lppShrineRazedFirstTime3 lppShrineRazedFirstTime4a
        lppShrineRazedFirstTime4aMet lppShrineRazedFirstTime5
        lppShrineRazedFirstTime5dont lppShrineRazedFirstDone
        lppShrineRazedFirstDoneLit lppShrineRazedFirstAlready
        PostSDRvolturnShrineRevisit3 oc_officerAnswerSelFirstComplaint
        oc_officerAnswerSelComplainAgain gaFCCavinInterruptOptions1b
        gaATGIntroHub1option3daud GAATGintroAsk3daud gaATGdaudMeeting6hegdef
        locrlfOfferTextBar2optA SDRstandfastIntroOptA SDRstandfastIntroOptB
        SDRstandfastIntroOptBrao SDRstandfastIntroOptC SDRstandfastIntroOptAsel
        SDRstandfastIntroOptAselRao SDRstandfastIntroOptBsel
        SDRstandfastIntroOptBselRao SDRstandfastIntroOptCsel
        SDRstandfastIntroOptCselRao SDRstandfastIntro1sd SDRstandfastIntro1sda
        SDRstandfastIntro1Rao SDRstandfastIntro2 standfastOfferSupport
        standfastVSDCofferWeapons standfastVSDCofferFuel standfastVSDCofferSupplies
        SD7SconfrontRaoAboutKillingOpt SD7SconfrontRaoAboutKillingOpts
        raoAskDiktatDolos RaoAskDolosOptsAsel1 RaoAskDolosOpts2heg RaoAskDolosOpts2a
        RaoAskDolosOpts2b RaoAskDolosOpts2c RaoAskDolosOpts2d RaoAskDolosCredits2
        RaoAskDolosOptsCsel1opts RaoAskDolosOptsCsel1optsHegCom RaoAskDolosOptsDsel1
        RaoAskDolosOptsEsel2 bellamyAskKantaOpt bellamyAskKantaSel KDSKaskToMeetKanta
        kdKantaAudienceHubNashE kdKantaAudienceHubA kdKantaAudienceHubLeave
        FortunaKatoDefaultGreeting SD7SyaribayDiscussStartOpt
        SD7SyaribayDiscussStartSel SD7SyaribayDiscussStart2 SD7SyaribayDiscussStart3
        SD7SyaribayDiscussSiyOptA SD7SyaribayDiscussSiyOptB SD7SyaribayDiscussSiyOptD
        SD7SyaribayDiscussSiySelD HorusTalkAboutFortunaOption
        HorusAskFortunaSDSEsupport HorusAskFortunaVisionLeagueOpt
        HorusAskFortunaLuddicDardanOpt SDRhorusAskFortunaBackAchilles
        SDSEyaribayAskReynardSupportOpt SDSEyarAskReySupportSel
        HYaribayAskReynardAskonia YaribayAskReynardAskonia InesisOfferContactStart
        SD7SzgrBringFiles SD7SmacarioUrgentMatter SD7SmacarioBringMatter
        SD7SmacarioFoundSons SD7SmacarioUrgentMatter2Opt SD7SmacarioUrgentMatter2OptSD
        SD7SmacarioFoundSonsOptsA SD7SmacarioFoundSonsOptsB SD7SmacarioFoundSonsOptsC
        SD7SmacarioFoundSonsOptsD SD7SmacarioFoundSonsOptsE SD7SmacarioFoundSonsOptsF
        sdtuMacrioIntroHubGalt sdtuMacrioIntroHubA3sd sdtuSafehouseWrapHubOpt0sd
        sdtuPostCadenInterruptionOptsB sdtuNewsEndOptionsSD kpLeonidas
        ReynardLeavePLcheckSDSEb barPAA0b barPAA1b KOjoveSD7SpostAgent
        KOjoveSD7SpostAgentSD KOjoveOwe100kOptsPay KOjoveOwe100kOptsB
        KOjoveOwe100kOptsC KOjoveOwe100kOptsD KOjoveOwe100kOptsNeverSel
        BlancAskCryosanctum BlancCryoAccountsA BlancCryoAccountsB
        BlancCryoAccountsMilLie BlancCryoAccountsC BlancCryoAccountsD
        BlancCryoAccountsMilLieSel BlancCryoAccountsDsel BlancCryoAccountsCsel
        BlancTalkCryoPackageHub BlancTalkCryoLeonidas BlancTalkCryoHubBackOpt
        BlancCryoStoreLeoHubOptA BlancCryoStoreLeoHubOptBack BlancTalkCryoPackageSel
        BlancTalkCryoPackageBudget BlancTalkCryoPackageBudget2 BlancTalkCryoPackageMid
        BlancTalkCryoPackageMid2 BlancTalkCryoPackageDeluxe BlancTalkCryoPackageBest
        personnelOfficerLookForOfficersOpt personnelOfficerLookForOfficersSel
        PersonnelOfficerPersonalityPicked CallSupportFleetPickTargetSupport
        CallSupportFleetPickTargetCombat CallSupportFleetTargetSupportBase
        CallSupportFleetTargetCombatBase CallFleetTargetSelected resupplyOpenComms
        resupplyOpenCommsAlreadyGave csf_giveResourcesSel
        csf_sellStuffOptResupplyFleet csf_sellStuffOptOther sellStuffToFleetSelSupport
        sellStuffToFleetSelScav taskForceOptionsFollow taskForceOptionsStay
        taskForceOptionsExtend
        """.split()
    ),
    'script': (
        """
        greetingsPirateAskoniaARC2 flavorTextMarketDiktatHector
        flavorTextMarketDiktatAchilles flavorTextMarketDiktatVolturnHector
        flavorTextMarketDiktatVolturnAchilles lppHookResponseTroll
        lppVolturnShrineDenied oc_check oc_officerAnswerSelComplainAgain
        mercs_leavingInitial locrlfOfferTextBar2optA locrlfOfferTextContact2optA
        standfastOfferDoneCheck standfastOfferRecentCheck
        standfastOfferRecentCheckDuring standfastOfferCheckSDcom
        standfastVSDCofferTooSoonA standfastVSDCofferTooSoonB
        standfastVSDCofferWeapons standfastVSDCofferFuel standfastVSDCofferSupplies
        standfastVSDCofferWeaponsDone standfastVSDCofferCreditsDone
        standfastVSDCofferSuppliesDone standfastVSDCofferHelpCredits
        standfastVSDCOfferHelpSupplies standfastVSDCOfferHelpWeapons
        RaoAskDolosOpts2bCheck SD7SyaribayDiscussStart2 SD7SyaribayDiscussStartGive
        SD7SyaribayDiscussStartGiveB YaribayDaudFollowup YaribayFollowup1
        SDRhorusAskFortunaBackAchillesB SD7SzgrBringFiles2b ZGRtechTurnInResponseFirst
        kpLeonidas_sel sdPunExComms2 BlancCryoAccountsAno BlancCryoAccountsBno
        BlancCryoAccountsMilLie BlancCryoAccountsMilLieNoNeed
        BlancCryoAccountsMilLieSel BlancCryoStoreLeoAccept BlancTalkCryoPackageSel
        BlancTalkCryoPackageBudget2 BlancTalkCryoPackageMid2
        BlancTalkCryoPackageDeluxe BlancTalkCryoPackageBest
        BlancTalkCryoPackageBudgetSel BlancTalkCryoPackageMidSel
        BlancTalkCryoPackageDeluxeSel BlancTalkCryoPackageBestSel
        PersonnelOfficerPicksMade CallFleetTargetSelected taskForceOptionsExtend
        lppJangalaProtestMarines3 SetPLtitleA SetPLtitleB SetHegTitleA SetHegTitleB
        """.split()
    ),
}

REUSE = {
    'text': (
        """
        lppHookProAI gaATGdaudMeetingHubEndSel KDSKgreetingDefault KDSKgreeting2b
        HorusGreetingDefault sdtuNewsEndOptionsSD sdtuNewsEndHullEagle
        """.split()
    ),
    'options': (
        """
        abandonedStationDisallowUseExt greetingsPirateAskoniaARC
        greetingsPirateAskoniaARC2 tOffPatrolOpenCommWeirdHulls sal_forceRecoveryOptNo
        lppHookProAI lppVolturnVisitDenied lppVolturnVisitRazedSD
        lppVolturnVisitRazedSDfirstTime lppVolturnVisitRazedNotSD
        lppVolturnVisitRazedLuddicFirstEver lppVolturnVisitRazedLuddicFirstAgain
        lppVolturnShrineRevisitRazedLuddicA PostSDRvolturnShrineRevisit3Luddic
        lppVolturnShrineRevisitRazedOther lppVolturnShrineRevisitRazedLuddic
        lppVolturnRazedLuddicCurateLookB lppVolturnRazedLuddicCurateLookBalt
        lppShrineRazedFirstTime1 lppShrineRazedFirstTimeLookB
        PostSDRvolturnShrineRevisit PostSDRvolturnShrineRevisitStillSD
        PostSDRvolturnShrineRevisitSDhec PostSDRvolturnShrineRevisit2
        aem_runSensorPackageOptionNoScan tut_stationCommanderComms oc_check
        oc_offerApologySel oc_savingOnCombaPaySel oc_convinceToStaySel oc_letThemGoSel
        oc_cutCommLinkOfficerConvSel gaATGcontactYaribay5aHegDef
        gaATGdaudMeetingSetupHegDef gaATGdaudMeeting3hegdef gaATGdaudMeeting7again
        gaATGdaudMeetingHubEnd locrlfOfferTextBar2optB locrlfOfferTextBar2optC
        locrlfOfferTextContact2optB standfastShrineLeave standfastVSDCOfferDoneB
        defaultRaoCommissionWillHelp RaoAskDolosOpts2e RaoAskDolosCredits4
        RaoAskDolosOptsCsel2b RaoAskDolosOptsCsel2c KDSKgreetingMurderedLoke
        kdLandingDeniedTransponder SD7SyaribayDiscussStartGive HorusAskFortunaHubBack
        ZGRtechReturnDisableOMKIcheck ZGRacknowledgeDiktatBalt ZGRacknowledgeDiktatC
        ZGRacknowledgeDiktatCalt ZGRacknowledgeDiktatD ZGRacknowledgeDiktatDalt
        ZGRstartPitch10another HyderGreetDefaultHostile SD7SmacarioEarlyCut
        SD7SmacarioBringMatter2SDcom SD7SmacarioBringMatter2 SD7SmacarioTellFoundSons
        SD7SmacarioTellFoundSons4 SD7SmacarioTellFoundSons5 sdtuPostCadenSDcom
        sdtuNewsEndHullEagle sdtuNewsEndGlory kpLeonidas_sel ReynardLeavePLconfirmSelA
        ReynardLeavePLconfirmSelB barPAA0 barPAA1 barPAA2
        gaDHO_mk1explore8interruptCalt gaDHOvisitElekCommsStart2
        gaDHOvisitElekCommsStart2B KOjoveOwe100kOptsCutComms KOjoveOwe100kOptsNoSel
        KOjoveOwe100kOptsNeverConfirm BlancCryoAccountsC2
        BlancTalkCryoPackageBudgetSel BlancTalkCryoPackageMidSel
        BlancTalkCryoPackageDeluxeSel BlancTalkCryoPackageBestSel
        PersonnelOfficerPicksMade csf_normalSel csf_instantSel
        sellStuffToFleetSelScavHostile SellToFleetFinishedSupport
        SellToFleetFinishedScav taskForceOptionsCutComms csf_followMeSel csf_staySel
        RetireGileadSel RetireTartessusSel RetireQarasSel RetireChalcedonSel
        RetireEochuBresSel RetireGalatiaSel RetireFikenhildSel RetireKazeronHannanSel
        RetireKazeronYaribaySel RetireKazeronKatoSel RetireColonySel
        RetireDemarchonSel RetireAsharuSel RetireNovaMaxiosSel RetireNeutralSel
        """.split()
    ),
    'script': (
        """
        gaTJMissionText4
        """.split()
    ),
}

HOLD = {
    'text': (
        """
        gaDHO_mk1explore8interruptD
        """.split()
    ),
    'options': (
        """
        lppShrineRazedFirstTime5do lppShrineRazedFirstTime5dontB
        lppVolturnShrineCandleOpt gaRequestMeeting4opts locrlfOfferTextContact2optA
        locrlfOfferTextContact2optC standfastVSDCofferBack kdKantaAudienceHubNashA
        kdKantaAudienceHubNashB kdKantaAudienceHubNashC kdKantaAudienceHubNashD
        sdtuPostCadenInterruptionOptsA LeavePLcheckSDSEb2yes LeavePLcheckSDSEb2no
        taskForceOpenCommsReturn
        """.split()
    ),
    'script': (
        """
        BeginRetirementCheckA retire_optionNoCydonia retire_optionNo
        """.split()
    ),
}

EXCLUDE = {
    'text': (
        """
        lppVolturnVisitRazedNotSDagain lppVolturnVisitRazedLuddicFirstAgain2
        standfastVSDCacknowledgeSupplies standfastVSDCackSuppliesDuring
        HorusPostGAATGnoDealNag SD7SyaribayDiscussSiySelC SDSEhorusSelectSideMehB
        ZGRacknowledgeDiktatD ZGRacknowledgeDiktatDalt ImoinuGreetDefault
        ImoinuGreetDefaultNice ImoinuGreetPostSDRhappy ImoinuGreetPostSDRblowup
        LeavePLduringSDSEblurbReynard gaDHO_mk1explore8interruptCalt
        gaDHOvisitElekCommsStart2 gaDHOvisitElekCommsStart2B gaKAFCreturnToAcademy1
        gaKAFCreturnToAcademy2 gaKAFCreturnToAcademy3 gaKAFCreturnToAcademy4a
        gaKAFCreturnToAcademy4 gaKAFCreturnToAcademy5 gaKAFCreturnToAcademy6
        gaKAFCreturnToAcademy7 GAKAFCBairdHubAsel GAKAFCBairdHubBsel
        GAKAFCBairdHubCsel gaKAFCreturnToAcademy8 gaKAFCreturnToAcademy9
        gaKAFCreturnToAcademy10 gaKAFCreturnToAcademy11
        """.split()
    ),
    'options': (
        """
        lppVolturnVisitRazedNotSDagain lppVolturnVisitRazedLuddicFirstAgain2
        gaDHOvisitElekIntroMetComms
        gaDHOabyssEndElekStartComms gaDHOabyssEndElekStartCommsB
        gaKAFCreturnToAcademy1 gaKAFCreturnToAcademy2 gaKAFCreturnToAcademy3
        gaKAFCreturnToAcademy4 gaKAFCreturnToAcademy5 gaKAFCreturnToAcademy6
        GAKAFCBairdHubA GAKAFCBairdHubB GAKAFCBairdHubC GAKAFCBairdHubD
        gaKAFCreturnToAcademy8 gaKAFCreturnToAcademy9 gaKAFCreturnToAcademy10
        """.split()
    ),
    'script': (
        """
        sitmBlurb1 sitmBlurb1_villain gaDHOvisitElekHubSelA2c KOjoveOpenCommsOwe100k
        BlancCryoStoreLeo BlancCryoStoreLeoAgain
        """.split()
    ),
}

DEV = {
    'text': (
        """
        DEVjangalaMakeItRainSel DEVmazalotUnrestTest BFINdevSetStartStation2
        DEVgaFinishAllMissionsSel DEVstandfastVSDCoffersReset2
        DEVstandfastVSDCCoffers2 raoDevOptionHubHyderNotTrust
        raoDevOptionHubHyderTrust raoDevOptionHubMakeContact raoDevOptionHubHegSDR
        raoDevOptionHubC0 DEVkantasDenSelA DEVkantasDenSelB DEVkantasDenSelC
        DEVkantasDenSelD DEVkantasDenSelEb DEVkantasDenSelF DEVhorusSetUnhidden
        DEVhorusSupportReynardSel DEVhorusSupportFortunaSel DEVhorusSupportHegemonySel
        DEVYaribayDaudCryptokey DEVyaribayAbusedTrustSel DEVkazeronAtrocity
        DEVkazeronOptsMetEveryone DEVkazeronOptsMoveKatoSel
        DEVkazeronReynardPromiseSel DEVkazeronOptsYaribayTrust
        DEVkazeronSetMetSiyavongA DEVkazeronSetMetSiyavongB DEVkazeronPlaceSiyavong
        DEVkazeronSetMetReynard DEVkazeronSetPayingHannan dev_KazeronOptsHubBa
        dev_KazeronOptsHubBb dev_KazeronOptsHubBc dev_KazeronOptsHubBd
        DEVhyderMenuOptionSel devVolturnOptShrineAcheck devVolturnOptShrineBcheck
        devVolturnOptShrineAcheck2 devVolturnOptShrineBcheck2
        devVolturnUnhideStandfast devVolturnStartStandfastConv
        DEVvolturnSetShrineVisited DEVvolturnForceVisitShrine
        DevVolturnOptShrineAselOn DevVolturnOptShrineBselOn DevVolturnOptShrineAselOff
        DevVolturnOptShrineBselOff devSDTUmacarioGaveExecutor
        devSDSEhyderContactedFiles devSDSEhyderBelievesAboutFiles
        devSDTUtoldCadenMacarioBacksHyder devSDTUtoldCadenHyderBacksHyder
        devSDTUtoldMacarioHyderBacksHyder devSDTUtoldMacarioHyderWantsToDefect
        devSDTUsetHyderTrust devSDTUsetMetHyderEver sdDevOptionHubOptionC
        sdDevOptionHubOptionC2 sdDevOptionHubOptionC3 DEVimoinuARCoffersReset2
        DEVimoinuFulfillAllARCoffers2 RHdealArgumentDev LCDEVsetBFFIdoneSel
        DEVttOptionsArroyoContactTest DevSetInesisHelpHector DEVttMakeInesisDecrypted
        DEVtibicenaResetLeoSel DEVttMakeZGRvisible2 DEVttMakeArroyoContactOption2
        DEVttMakeInesisContactOption2 DEVttGiveDwellerLootSel DEVttGiveThreatLootSel
        SD7SleoToOwnColonyDEVsel DEVqarasUnsetJoveAway DEVqarasReynardGift
        DEVqarasShowKOJove DEVqarasSetJoveMacarioSel DEVqarasSetAskoniaStandoffDone
        DEVqarasChooseWeapon DEVqarasChooseGrenade DEVqarasChoosePistol
        DEVqarasChooseKnife DEVqarasChooseSpray DEVqarasChooseWire DEVqarasChooseNone
        DEVqarasChooseSword DEVretirementFlagsA DEVretirementFlagsHannan
        DEVretirementFlagsKato DEVretirementFlagsYaribay DEVretirementTest
        DEVretirementTestH
        """.split()
    ),
    'options': (
        """
        devGateOptions devGatesBackOpt DEVjangalaMakeItRainOpt LKEmazTestOptionD
        LKEmazTestSetting4 DEVgaFinishAllMissionsOpt DEVgaGoToVerySpecificLineOpt
        DEVstandfastVSDCoffersReset DEVstandfastVSDCoffers devChicoDevOption
        devChicoDevOptionSel DEVkantasDenOption DEVkantasDenOptsA DEVkantasDenOptsB
        DEVkantasDenOptsC DEVkantasDenOptsBack DEVYaribayOptions DEVhorusUnhideOpt
        DEVYaribayDaudCryptokeyOpt DEVyaribayAbusedTrust DEVhorusTestPostSDRtalkOpt
        DEVhorusSupportReynardOpt DEVhorusSupportFortunaOpt DEVhorusSupportHegemonyOpt
        DEVYaribayBackOpt DEVkazeronOpts DEVkazeronOptsB DEVkazeronOptsMet
        DEVkazeronOptsA DEVkazeronOptsC DEVkazeronOptsD DEVkazeronOptsE
        DEVkazeronOptsF DEVkazeronOptsG DEVkazeronOptsHorus DEVkazeronOptsMoveKato
        DEVkazeronOptsBack DevKazeronOptsHubB-A DEVhyderMenuOption
        DEVhyderMenuOptionSel devVolturnOpenOption devVolturnOptA devVolturnOptB
        devVolturnOptC devVolturnOptD devVolturnOptShrineA devVolturnOptShrineB
        devVolturnOptBack sdDevOptionHubC2 sdDevOptionHubC3 sdDevOptionHubMacExec
        devSDTUhyderOptions devSDTUchooseWeapon devSDTUhyderOptsA
        DEVimoinuARCoffersReset DEVimoinuFulfillAllARCoffers PLDealArgumentsHannanDEV
        LCDEVsetBFFIdone DEVtibicenaResetLeo DEVttMakeZGRvisible
        DEVttMakeArroyoContactOption DEVttMakeInesisContactOption
        DEVttMakeInesisDecryptOpt DEVttGiveDwellerLootOpt DEVttGiveThreatLootOpt
        DevSetInesisHelpHectorOpt DEVplayerColonyMenuOpt SD7SleoToOwnColonyDEV
        DEVplayerColonyMenuBack DEVqarasOpt DEVqarasOptSel DEVqarasChooseWeapon
        DEVretirementTestsOption DEVretirementTestParent DEVretirementTest
        """.split()
    ),
    'script': (
        """
        DEVstandfastVSDCCoffers2 DEVkazeronOptsB devVolturnOpenOption
        devSDTUchooseWeapon DEVimoinuFulfillAllARCoffers2 DEVretirementTest
        """.split()
    ),
}


# 两表正文共用的称谓。仅这四对已核实的局部赋值属于显示文本，不能放开通用赋值。
TITLE_ASSIGNMENTS = {
    'SetPLtitleA': (
        '$player.isLeagueMember',
        '$titlePL = demarchon 0\n$TitlePL = Demarchon 0',
    ),
    'SetPLtitleB': ('', '$titlePL = captain 0\n$TitlePL = Captain 0'),
    'SetHegTitleA': (
        '$player.fcm_faction == hegemony',
        '$titleHeg = "captain-auxiliary" 0\n$TitleHeg = "Captain-auxiliary" 0',
    ),
    'SetHegTitleB': ('', '$titleHeg = captain 0\n$TitleHeg = Captain 0'),
}

CONTROL_TO_DISPLAY = {
    'YaribayFollowup1': 'AddTextSmall "Earned the trust of Horus Yaribay" highlight',
    'ZGRtechTurnInResponseFirst': (
        'AddTextSmall "Received comms ID for Faro Inesis" highlight'
    ),
    'lppJangalaProtestMarines3': (
        'MarketCMD addUnrest jangala 3 "Strikes and protests due to '
        'vigilante anti-Luddic violence"'
    ),
}

# 具体控制缺陷由管理员核查，译者只处理显示参数。
HINTS = {
    'SetHegTitleA': '正式军礼和问责对话也使用此称谓，须统一术语，保留双引号。',
    'stellarShadeDialog': '在 PrintDescription 1 前单独显示。',
    'SD7SyaribayDiscussStartGive2 ': '规则 ID 末尾有一个空格，须原样保留。',
    'SD7SyaribayDiscussStartGive': '自动跳转未命中，仍会显示 Continue。',
    'mercs_leavingInitial': '联审正文。中文标点无法隔开高亮词。',
    'standfastVSDCofferFuel': '按实际动作与金额核对，规则名与星币选项不一致。',
    'standfastVSDCofferCreditsDone': '提示写 fuel，实际判定为星币，须复核。',
    'standfastVSDCOfferHelpWeapons': '提示写 supplies，实际扣除 hand_weapons，须复核。',
    'standfastVSDCofferWeaponsDone': '注意原文 armamements 拼写。',
    'BlancTalkCryoPackageBudget2': 'DoCanAffordCheck 的目标和本行选项不同，不改派发。',
    'ZGRtechTurnInResponseFirst': '保留 Faro Inesis 高亮，仅译提示。',
    'locrlfOfferTextBar2optA': '旧提示含未转义的双引号，会截断 SetTooltip 参数。',
    'locrlfOfferTextContact2optA': '旧提示含未转义的双引号，会截断 SetTooltip 参数。',
    'lppJangalaProtestMarines3': '只译首行 addUnrest 的原因。',
}
