"""RC9 starfarer.api.jar events/sd/* 与 SDR_CMD 常量分类与审核清单。"""

from __future__ import annotations

from dataclasses import dataclass

from para_tranz.utils.mapping import ClassFileMapItem, JarMapItem

SD_PACKAGE_PREFIX = 'com/fs/starfarer/api/impl/campaign/intel/events/sd/'
SDR_CMD_CLASS = 'com/fs/starfarer/api/impl/campaign/rulecmd/SDR_CMD.class'

# 仅由 askoniaCrisis2.csv DEVsdseOptions* 调试规则构造，不随在役剧情加载。
DEV_TEST_CLASSES: frozenset[str] = frozenset(
    {
        f'{SD_PACKAGE_PREFIX}SDDTestDevastationFactor.class',
        f'{SD_PACKAGE_PREFIX}SDDTestDevastationFactor$1.class',
        f'{SD_PACKAGE_PREFIX}SDDTestDevastationSubFactor.class',
        f'{SD_PACKAGE_PREFIX}SDDTestDevastationSubFactor$1.class',
        f'{SD_PACKAGE_PREFIX}SDRTestAchillesFactor.class',
        f'{SD_PACKAGE_PREFIX}SDRTestAchillesFactor$1.class',
        f'{SD_PACKAGE_PREFIX}SDRTestHectorFactor.class',
        f'{SD_PACKAGE_PREFIX}SDRTestHectorFactor$1.class',
    }
)

# 完整无可见文本的内部工具/常量/枚举类（含 0 常量及纯 ID/枚举名类）。
NON_VISIBLE_ONLY_CLASSES: frozenset[str] = frozenset(
    {
        f'{SD_PACKAGE_PREFIX}AchillesForces$1.class',
        f'{SD_PACKAGE_PREFIX}CadenFleetFactor.class',
        f'{SD_PACKAGE_PREFIX}HyderFleetFactor.class',
        f'{SD_PACKAGE_PREFIX}LeashAssignmentAI.class',
        f'{SD_PACKAGE_PREFIX}SDDPoints.class',
        f'{SD_PACKAGE_PREFIX}SDDevastation$Stage.class',
        f'{SD_PACKAGE_PREFIX}SDRPoints.class',
        f'{SD_PACKAGE_PREFIX}SDRShowEndingScript.class',
        f'{SD_PACKAGE_PREFIX}SDResolution$3.class',
        f'{SD_PACKAGE_PREFIX}SDResolution$4.class',
        f'{SD_PACKAGE_PREFIX}SDResolution$CivOnlyChecker.class',
        f'{SD_PACKAGE_PREFIX}SDResolution$Stage.class',
        f'{SD_PACKAGE_PREFIX}SDResolution$StandoffWinner.class',
        f'{SD_PACKAGE_PREFIX}SDShipsDestroyedFactor$ShipsDestroyedType.class',
    }
)

# 每个类精确核实的可见待译/复用字符串（与 ClassFileMapItem.include_strings 一致）。
VISIBLE_STRINGS_BY_CLASS: dict[str, tuple[str, ...]] = {
    f'{SD_PACKAGE_PREFIX}AchillesFleetFactor.class': ("Achilles' fleet defeated",),
    f'{SD_PACKAGE_PREFIX}AchillesFleetFactor$1.class': (
        'The fleet commanded by Achilles Andrada has been destroyed. It is a huge '
        'blow to his prospects of becoming the next Supreme Executor.',
    ),
    f'{SD_PACKAGE_PREFIX}AchillesForces.class': (
        "Achilles' Fleet",
        "Hector's Fleet",
        'preparing for departure',
    ),
    f'{SD_PACKAGE_PREFIX}CadenFleetFactor$1.class': (
        'The fleet commanded by Horacio Caden has been defeated.',
    ),
    f'{SD_PACKAGE_PREFIX}HectorFleetFactor.class': ("Hector's fleet defeated",),
    f'{SD_PACKAGE_PREFIX}HectorFleetFactor$1.class': (
        'The fleet commanded by Hector Andrada has been destroyed. This is a huge '
        'blow to his prospects of securing his place as Supreme Executor.',
    ),
    f'{SD_PACKAGE_PREFIX}HyderFleetFactor$1.class': (
        'The fleet commanded by Oxana Hyder has been defeated.',
    ),
    f'{SD_PACKAGE_PREFIX}SDDFuelFactor.class': ('Reduced fuel production ',),
    f'{SD_PACKAGE_PREFIX}SDDFuelFactor$1.class': (
        ' %s: %s points ',
        'Reduced fuel production ',
        'of event progress per point of fuel production below %s.',
    ),
    f'{SD_PACKAGE_PREFIX}SDDHighCommandFactor.class': ('Disrupted High Command ',),
    f'{SD_PACKAGE_PREFIX}SDDHighCommandFactor$1.class': (
        ' are disrupted.',
        'High Command',
        'If the operations of the High Command ',
    ),
    f'{SD_PACKAGE_PREFIX}SDDInstabilityFactor.class': ('Instability ',),
    f'{SD_PACKAGE_PREFIX}SDDInstabilityFactor$1.class': (
        ' %s: %s points ',
        'Instability ',
        'of event progress per point of stability below %s.',
    ),
    f'{SD_PACKAGE_PREFIX}SDDInsurgentACAFactor.class': ('ACA raiding',),
    f'{SD_PACKAGE_PREFIX}SDDInsurgentACAFactor$1.class': (
        'Askonia Charterist Alliance',
        'inexplicable',
        'Sindrian Diktat Absolutist forces have suffered from a series of '
        'inexplicable intelligence failures in their attempts to deal with the '
        'ACA rebels.',
        "The ACA is receiving additional materiel from Arroyo's smuggling operation.",
        'The Nortia-based Askonia Charterist Alliance (ACA) is participating in the '
        'United Front uprising, carrying out a campaign of subversion, sabotage, '
        'and raids against official Sindrian Diktat forces.',
        'Through Arnaud Iscare you have provided the ACA with credits, fuel, and '
        'supplies which greatly increases their effectiveness.',
    ),
    f'{SD_PACKAGE_PREFIX}SDDInsurgentARCFactor.class': ('ARC insurgency',),
    f'{SD_PACKAGE_PREFIX}SDDInsurgentARCFactor$1.class': (
        'A talented young pilot has led the ARC on several daring raids, freeing '
        'political prisoners from Cruor and infiltrating heavily-defended Diktat '
        "military installations. A happenstance holo-image of this mop-haired youth's "
        'grimly determined expression has spread throughout the Sector as a symbol of '
        'any and all rebellion against authority.',
        'ARC',
        'inexplicable',
        'Sindrian Diktat Absolutist forces have suffered from a series of '
        'inexplicable intelligence failures in their attempts to deal with the '
        'ARC rebels.',
        "The ARC is receiving additional materiel from Arroyo's smuggling operation.",
        'The Umbra-based ARC is participating in a general uprising, carrying out a '
        'campaign of subversion, sabotage, and assassination against the Sindrian '
        'Diktat.',
        'Through Imoinu Kato you have provided the ARC with heavy weapons, fuel, '
        'and supplies which greatly increases their effectiveness.',
        'youth',
    ),
    f'{SD_PACKAGE_PREFIX}SDDInsurgentVSDCFactor.class': ('VSDC uprising',),
    f'{SD_PACKAGE_PREFIX}SDDInsurgentVSDCFactor$1.class': (
        'retired general',
        'The Volturnian Self Defense Covenant (VSDC) is participating in a general '
        'uprising across the Askonia system, carrying out a campaign of subversion, '
        'sabotage, and assassination against the Sindrian Diktat.',
        'The VSDC has demonstrated unexpectedly competent strategic ability. Some '
        'speak of the Blessing of Providence, but others whisper that a retired '
        'general of the Hegemony Legion is secretly assisting their cause.',
        "The VSDC is receiving additional materiel from Arroyo's smuggling operation.",
        'Through Moyra Standfast you have provided the VSDC with heavy weapons, '
        'credits, and supplies which greatly increases the impact of their '
        'insurgency.',
        'Volturnian Self Defense Covenant',
    ),
    f'{SD_PACKAGE_PREFIX}SDDRaoBacksAntisFactor.class': (
        'Covert Hegemony? intervention',
        "Orcus Rao's secret war",
    ),
    f'{SD_PACKAGE_PREFIX}SDDRaoBacksAntisFactor$1.class': (
        'Horus Yaribay is channelling support to Askonian rebels in close '
        "coordination with Orcus Rao's covert campain.",
        'Horus Yaribay is channelling support to Askonian rebels in close '
        'coordination with suspected Hegemony covert action.',
        "Orcus Rao has organized the Hegemony's covert backing of the United Front "
        'of the Askonian Resistance, providing intel, credits, and weapons for '
        'their parallel campaigns of subversion and sabotage against the Sindrian '
        'Diktat.',
        'Ragnar Complex',
        'Recent attacks on Ragnar Complex are rumored to have disrupted the '
        'suspected Hegemony covert intervention in the Second Askonia Crisis.',
        "Recent attacks on Ragnar Complex have disrupted the Hegemony's covert "
        'intervention in the Second Askonia Crisis.',
        'There are rumors that the Hegemony is covertly backing the United Front of '
        'the Askonian Resistance, providing intel, credits, and weapons for their '
        'parallel campaigns of subversion and sabotage against the Sindrian '
        'Diktat.\n\nThe name Orcus Rao is whispered in association with covert '
        'shipments of arms, supplies, and credits.',
    ),
    f'{SD_PACKAGE_PREFIX}SDDTradeShipsDestroyedFactor.class': (
        'Sindrian Diktat traders destroyed',
    ),
    f'{SD_PACKAGE_PREFIX}SDDTradeShipsDestroyedFactor$1.class': (
        'Destroyed ships belonging to Sindrian Diktat trade fleets.',
    ),
    f'{SD_PACKAGE_PREFIX}SDDevastation.class': (
        ' defeated',
        ' destroyed',
        'Blasted derelicts drift where once trade convoys packed with fuel roamed. '
        'The cities burn, industry lies smoldering, and the skies are regularly '
        'filled with new novae of battle and slaughter.',
        'Scars of rebellion and war are evident throughout the Askonia system. Cold '
        'wrecks drift on lost orbits; the corridors of civilian habitats have grown '
        'checkpoints and battle-damage.',
        'Sindrian Diktat Devastation',
        'The Askonia system lies in ruin. The Sindrian Diktat has been effectively '
        'destroyed.',
        'The fleets and infrastructure of the Sindrian Diktat are in a condition much '
        'as they were in recent cycles.',
        'The Sindrian Diktat cannot stop the devastation spreading across the '
        'Askonia system.',
        'The Sindrian Diktat has been crippled by the ravages of war and insurrection.',
        'The Sindrian Diktat is beginning to suffer the effects of civil war.',
        "The Sindrian Diktat is in ruin. It's fleets are burned and scattered, or "
        'rife with mutiny; its planets engulfed in endless uprisings, their '
        'industries crumbling. The grim faces on the news-holos ask the silent '
        'question: what is there left to be fought over?',
        'The Sindrian Diktat is suffering mounting losses to fleets and industry.',
        'The state of Askonia can be seen in faces - no longer so eager for battle, '
        'but grim and fearful. Acrid smoke taints the atmo of warship and civilian '
        'hab alike, as both suffer violence and destruction.',
        'The uniforms of the Sindrian Diktat are not quite so bright, the hulls of '
        'their ships not so perfect and polished. The effects of conflict are '
        'beginning to show themselves.',
    ),
    f'{SD_PACKAGE_PREFIX}SDDevastation$1.class': (
        'Absolute Ruin',
        'Devastated',
        'Faltering',
        'Suffering',
        'Untouched',
        'Widespread Destruction',
    ),
    f'{SD_PACKAGE_PREFIX}SDFuelShortage.class': (
        'Outbreak of civil war in the Sindrian Diktat',
        'Sindrian Diktat civil war',
    ),
    f'{SD_PACKAGE_PREFIX}SDLGShipsDestroyedFactor.class': (
        "Lion's Guard ships destroyed",
    ),
    f'{SD_PACKAGE_PREFIX}SDLGShipsDestroyedFactor$1.class': (
        "Destroyed Lion's Guard fleet elements.",
    ),
    f'{SD_PACKAGE_PREFIX}SDRArroyoFactor.class': ("Arroyo's smuggling operation",),
    f'{SD_PACKAGE_PREFIX}SDRArroyoFactor$1.class': (
        "Achilles'",
        "He has agreed to back Achilles' Reformer faction.",
        "He has agreed to back Hector's Absolutist faction.",
        'He has agreed to back the rebels of the United Front in their uprising '
        'against the Sindrian Diktat.',
        "Hector's",
        "Rayan Arroyo's network of gray-market contacts, rogue traders, and "
        'countless front companies allows him to deliver sensitive commodities - '
        'weapons, for instance - past sanctions and blockades.',
        'United Front',
    ),
    f'{SD_PACKAGE_PREFIX}SDRCadenFactor.class': (
        "The Lion's Guard",
        'The resentment of Horatio Caden',
    ),
    f'{SD_PACKAGE_PREFIX}SDRCadenFactor$1.class': (
        '\nForces of the the Sindrian Diktat navy under the de-facto leadership of '
        "Oxana Hyder are working closely with the Lion's Guard. Such cooperation "
        'has not been seen for many cycles.',
        "The fleets and paramilitary forces of the Lion's Guard, led by Guard High "
        'Deputy Executor Horacio Caden are eager to fight, and merciless, if not '
        'particularly skillfully led.',
        "The fleets and paramilitary forces of the Lion's Guard, led by Guard High "
        'Deputy Executor Horacio Caden are not quite as responsive to the strategic '
        'directives of Supreme Executor Hector Andrada as one would expect.',
    ),
    f'{SD_PACKAGE_PREFIX}SDRGensKatoFactor.class': (
        'Gens Kato openly backs Achilles Andrada',
    ),
    f'{SD_PACKAGE_PREFIX}SDRGensKatoFactor$1.class': (
        'Fortuna Kato is using the wealth and influence of Gens Kato to openly '
        'support Achilles Andrada and his reformer faction as the next Supreme '
        'Executor.',
        'Horus Yaribay has thrown the support of Gens Yaribay behind Fortuna '
        "Kato's efforts to install Achilles Andrada as the next Supreme Executor. "
        'The influence of Gens Kato and Yaribay together are able to override the '
        'veto of the Prime Demarchon.',
        'Horus Yaribay has thrown the support of Gens Yaribay behind Reynard '
        'Hannan. With overwhelming votes in the All-League Council the Prime '
        'Demarchon may legally draw upon exceptional powers to stymie Fortuna '
        "Kato's efforts.",
        'However, Reynard Hannan is using the power of the office of Prime '
        'Demarchon to undercut Gens Kato support for Achilles Andrada through '
        'various bureaucratic maneuvers.',
        'Reynard Hannan is trying to use the power of the office of Prime Demarchon '
        'to undercut Gens Kato support for Achilles Andrada through various '
        'bureaucratic maneuvers.',
    ),
    f'{SD_PACKAGE_PREFIX}SDRHyderFactor.class': (
        'Hyder arrested for treason against the Sindrian Diktat',
        'Hyder pledges support for Achilles',
    ),
    f'{SD_PACKAGE_PREFIX}SDRHyderFactor$1.class': (
        'Oxana Hyder has thrown her support behind Achilles Andrada, bringing with '
        'her the Askonia System Defense Armada and mid-level elements of the '
        "Sindrian Diktat Navy. This is a serious blow to Hector Andrada's "
        'Absolutist faction.',
        'Oxana Hyder was arrested and stripped of command at the order of Chief '
        'High Inspector-General Dolos Macario.\n\nShe is accused of plotting to '
        'defect to the usurper Achilles, providing material assistance to '
        'terrorists, theft of naval assets, smuggling, spreading defeatism, and '
        'for conspiracy to assassinate the Supreme Executor.This is a serious blow '
        'to the morale of the Sindrian Diktat Navy.',
        "Oxana Hyder'",
    ),
    f'{SD_PACKAGE_PREFIX}SDRInesisFactor.class': (
        "Faro Inesis' intel and logistics operation",
        "Faro Inesis' intelligence operation",
    ),
    f'{SD_PACKAGE_PREFIX}SDRInesisFactor$1.class': (
        "At your request, he is targeting Dolos Macario's intelligence apparatus. "
        "This slightly impairs Hector's Absolutists - and will reduce Macario's "
        'influence.',
        'communications network',
        "Faro Inesis's network of spies and black-tech contacts allows him to feed "
        'technology and intel to whoever happens to be his present ally and '
        'disinformation to whoever finds themselves to be his enemy.',
        'He is providing support to Achilles and his Reformer faction to diminish '
        "Fortuna Kato's influence.",
        'He is providing support to Hector and his absolutist faction.',
        'He is providing support to Hector and his Absolutist faction while '
        "specifically attacking Dolos Macario's intelligence apparatus.",
        'With your assistance, Inesis has infiltrated the Askonian communications '
        'network, enhancing his ability to manipulate involved parties.',
    ),
    f'{SD_PACKAGE_PREFIX}SDRInsurgentACAFactor.class': (
        'Charterist raiding in Askonia',
    ),
    f'{SD_PACKAGE_PREFIX}SDRInsurgentACAFactor$1.class': (
        'A talented young pilot has led the ACA on several daring raids, freeing '
        'political prisoners from Cruor and infiltrating heavily-defended Diktat '
        'military installations. This mop-haired youth has become a hero of the '
        'uprising; his image is shown throughout the Sector as a symbol of the '
        'cause.',
        'Charterists',
        'hinder',
        'The Charterists (ACA) favor neither side of the Sindrian Diktat civil '
        "war, and opportunistically attack the forces of both Hector's absolutists "
        "and Achilles' reformers.",
        'The effect of Charterist resistance will hinder whichever heir appears to '
        'be winning the conflict.',
        'youth',
    ),
    f'{SD_PACKAGE_PREFIX}SDRMacarioFactor.class': (
        'The machinations of Dolos Macario',
    ),
    f'{SD_PACKAGE_PREFIX}SDRMacarioFactor$1.class': (
        'At your instigation, Faro Inesis is running a counter-intelligence '
        'operation to specifically hinder and discredit Macrio.',
        'At your instigation, Faro Inesis is running a counter-intelligence '
        'operation to thwart the machinations of Dolos Macrio.',
        "The scheming of Dolos Macario slowly but surely advances Hector's "
        'victory in the struggle for control of the Sindrian Diktat.',
        "There are reports of unusual friction between the Lion's Guard and the "
        'internal security ministry of the Sindrian Diktat. There have already '
        'been arrests and counter-purges while the Askonian population suffers '
        'contradictory enforcement operations.',
        'unusual friction',
    ),
    f'{SD_PACKAGE_PREFIX}SDRPlayerColonyFactor.class': (' support',),
    f'{SD_PACKAGE_PREFIX}SDRPlayerColonyFactor$1.class': (
        'appreciable',
        'meaningful',
        'significant',
        'small',
        'You have pledged the support of your colonial polity to the cause of '
        'Achilles Andrada. Though distant and insignifcant compared to the Core '
        'Worlds, you can provide much needed war materiel and a safe volume for '
        'training and outfitting.',
        'You have pledged the support of your colonial polity to the cause of '
        'Hector Andrada. Though distant and insignifcant compared to the Core '
        'Worlds, you can provide much needed war materiel and a safe volume for '
        'training and outfitting.',
        'Your colonial development is extensive, providing significant facilities '
        'and means to influence the outcome of the conflict.',
        'Your colonial development is limited, providing a small but appreciable '
        'influence on the outcome of the conflict.',
        'Your colonial development is primitive and provides only a small influence '
        'on the outcome of the conflict.',
        'Your colonial development is respectable, providing a meaningful influence '
        'on the outcome of the conflict.',
    ),
    f'{SD_PACKAGE_PREFIX}SDRTriTachyonFactor.class': (
        'Covert support from unknown faction',
        'Covert Tri-Tachyon support',
    ),
    f'{SD_PACKAGE_PREFIX}SDRTriTachyonFactor$1.class': (
        'An outside faction is covertly backing the Sindrian Diktat Absolutists.',
        'Covert support for Hector from unknown faction',
        'Covert Tri-Tachyon support',
        'It is nearly an open secret that Tri-Tachyon is backing the Sindrian '
        'Diktat Absolutists with high-tech weapons and surveillence technology. '
        "The full extent of Company involvement may not even be known to it's own "
        'top executives.',
        'outside faction',
        'Tri-Tachyon',
    ),
    f'{SD_PACKAGE_PREFIX}SDRVolturnVSDCFactor.class': ('VSDC uprising on Volturn',),
    f'{SD_PACKAGE_PREFIX}SDRVolturnVSDCFactor$1.class': (
        "Arroyo's smuggling operation is supporting the insurrection on Volturn.",
        'experienced officer',
        'no distinction',
        'The uprising of the Volturn Self Defense Covenant is a drain on the '
        'resources and legitimacy of the Sindrian Diktat occupiers. The VSDC makes '
        "no distinction between Achilles' reformers and Hector's absolutists, "
        'viewing both as enemies of Blessed Peace.',
        'The VSDC is displaying unusually skillful operational planning, as if '
        'their forces were advised by an experienced officer.',
    ),
    f'{SD_PACKAGE_PREFIX}SDResolution.class': (
        'Achilles Andrada declares victory',
        'attacking ',
        'banditry',
        'conducting training exercise',
        'counter-insurgency campaign',
        'counter-insurgency operations',
        'de-Andradification campaign',
        'Determines whether Hector or Achilles - or what remains of their faction - '
        'ultimately wins control of the Askonia system.',
        'Hector Andrada declares victory',
        "Hector's forces launch a last-ditch attack",
        'Hegemony occupation',
        'Knights of Ludd pacification campaign',
        'League-backed occupation',
        'League-sponsored counter-insugency',
        'League-sponsored counter-insurgency',
        'making final preparations',
        'Persean League occupation',
        'pirate takeover',
        'preparing for revenge',
        'rampant banditry',
        'Sindrian Diktat',
        'Sindrian Diktat Civil War',
        'Sindrian Diktat counter-insurgency',
        'The forces of Achilles launch a last-ditch attack',
        'The Sindrian Diktat has collapsed.',
        'The Sindrian Diktat is no longer an independent polity.',
        'The Sindrian Diktat is no more.',
        'Tri-Tachyon transitional administration',
        'unrestrained counter-insurgency',
    ),
    f'{SD_PACKAGE_PREFIX}SDResolution$1.class': (
        'Achilles seeks to claim legitimacy as heir to Philip Andrada. He is '
        'backed by the Reformer faction which believes in reforming the ossified '
        'hierarchy of the Sindrian Diktat while building alliances with outside '
        'factions.',
        'Achilles Victory',
        'Hector Andrada seeks to claim legitimacy as heir to Philip Andrada. He is '
        'backed by the Absolutist faction which believes in upholding the absolute '
        'and unlimited power of the Supreme Executor and his right to conquest.',
        'Hector Victory',
        'Impending Defeat of Achilles',
        'Impending Defeat of Hector',
        'With all nearly lost, the forces of Achilles will launch a desperate last '
        'attack that will decide the issue once and for all.',
        "With all nearly lost, Hector's forces will launch a desperate last attack "
        'that will decide the issue once and for all.',
    ),
    f'{SD_PACKAGE_PREFIX}SDResolution$2.class': (
        ' has been arrested and stripped of command at the order of Chief High '
        'Inspector-General Dolos Macario',
        ' has pledged the ',
        ' thwarted an arrest attempt by INTSEC then pledged the ',
        ' to the cause of Achilles Andrada',
        'declaring for Achilles',
    ),
    f'{SD_PACKAGE_PREFIX}SDResolution$5.class': ('attacking ',),
    f'{SD_PACKAGE_PREFIX}SDResolution$6.class': (
        'eliminating competition',
        'Executive Armada',
    ),
    f'{SD_PACKAGE_PREFIX}SDResolution$7.class': ('Mercenary Force',),
    f'{SD_PACKAGE_PREFIX}SDResolution$8.class': (
        'pursuing enemies of the Supreme Executor',
        "The Lion's Sword",
    ),
    f'{SD_PACKAGE_PREFIX}SDResolution$9.class': (
        'pursuing enemies of the Supreme Executor',
        "The Lion's Shield",
    ),
    f'{SD_PACKAGE_PREFIX}SDShipsDestroyedFactor.class': (
        'Absolutist fleet elements destroyed',
        'Reformer fleet elements destroyed',
        'Sindrian Diktat fleet elements destroyed',
    ),
    f'{SD_PACKAGE_PREFIX}SDShipsDestroyedFactor$1.class': (
        'Destroyed Sindrian Diktat fleet elements aligned with Achilles Andrada.',
        'Destroyed Sindrian Diktat fleet elements aligned with Hector Andrada.',
        'Destroyed Sindrian Diktat fleet elements.',
    ),
    f'{SD_PACKAGE_PREFIX}SDStationDestroyedFactor.class': (' destroyed',),
    f'{SD_PACKAGE_PREFIX}SDStationDestroyedFactor$1.class': (
        ' orbital platform destroyed.',
    ),
    SDR_CMD_CLASS: (
        'ACA insurgent activity',
        'ARC insurgent activity',
        'insurgency',
        'VSDC insurgent activity',
    ),
}

# 所有未收录的常量必须精确归入以下某类排除原因；未知值一律拒绝导出。
CONTROL_CHECK_BY_CLASS: dict[str, frozenset[str]] = {
    f'{SD_PACKAGE_PREFIX}SDDevastation.class': frozenset({"lion's guard"}),
    f'{SD_PACKAGE_PREFIX}SDResolution.class': frozenset({"lion's guard", 'navigation'}),
}

SDR_CMD_ACTION_STRINGS: frozenset[str] = frozenset(
    {
        'addARCunrest',
        'addInesisEffects',
        'addSDInsurgentActivity',
        'addTriTachyonEffects',
        'addVSDCunrest',
        'doHyderDecision',
        'doStartUpdate',
        'hectorCheckRagnar',
        'removeAllArroyoEffects',
        'testAchilles100',
        'testAchilles75',
        'testDevastation100',
        'testDevastationSub100',
        'testHector100',
        'testHector75',
        'updateACAeffects',
        'updateARCeffects',
        'updateArroyoAssistHeir',
        'updateArroyoAssistRebels',
        'updateCaden',
        'updateGensKatoEffects',
        'updatePlayerFactionEffect',
        'updateRaoSupportRebels',
        'updateVSDCeffects',
    }
)

DEV_LOG_STRINGS_BY_CLASS: dict[str, frozenset[str]] = {
    f'{SD_PACKAGE_PREFIX}SDResolution.class': frozenset(
        {
            'SDResolution starting endStandoffInAskonia',
            'SDResolution finished endStandoffInAskonia',
            '*** SDResolution calculation dump ***',
            '\n* winner == ACHILLES',
            '\n* winner == HECTOR',
            '\n* sddDevastationLevel: ',
            '\n* _sindrianDiktatCollapse: ',
            '\n* _cadenBlowsUpSindria: ',
            '\n* _achillesIsNotClientOfKatoScore: ',
            '\n* sdse_achillesWonNotClient: ',
            '\n* sdse_achillesWonPL: ',
            '\n* _hectorDumpsMacarioScore: ',
            '\n* _nortiaToHegemonyScore: ',
            '\n* _nortiaToPLScore: ',
            '\n* _nortiaToPiratesScore: ',
            '\n* _umbraToIndieScore: ',
            '\n* _hegInfluence: ',
            '\n* _leagueInfluence: ',
            '\n* _ttInfluence: ',
            '\n* _pirateInfluence: ',
            '\n* _churchInfluence: ',
            '\n* _indieInfluenceScore: ',
            '\n******',
        }
    ),
    SDR_CMD_CLASS: frozenset(
        {
            'SDR_CMD hyderDecision scores:\n_toAchillesScore: ',
            '\n',
            '_toHectorScore: ',
            '_arrestScore: ',
            '\tRESULT: Hyder will be arrested by Macario',
            '\tRESULT: Hyder will switch sides to Achilles',
            '\tRESULT: Hyder will stay and back Hector',
        }
    ),
}

PERSON_NAME_HIGHLIGHT_STRINGS: frozenset[str] = frozenset(
    {
        'Achilles',
        'Achilles Andrada',
        'Arnaud Iscare',
        'Arroyo',
        'Dolos Macario',
        'Faro Inesis',
        'Fortuna Kato',
        'Hector',
        'Hector Andrada',
        'Horacio Caden',
        'Horus Yaribay',
        'Imoinu Kato',
        'Moyra Standfast',
        'Orcus Rao',
        'Oxana Hyder',
        'Rayan Arroyo',
        'Reynard Hannan',
    }
)

PERSON_SURNAME_SETLAST_BY_CLASS: dict[str, frozenset[str]] = {
    f'{SD_PACKAGE_PREFIX}AchillesForces.class': frozenset({'Andrada'}),
    f'{SD_PACKAGE_PREFIX}SDResolution.class': frozenset({'Hannan', 'Kato', 'Yaribay'}),
}

WHITESPACE_SEPARATOR_STRINGS: frozenset[str] = frozenset({' '})

TECHNICAL_ID_STRINGS: frozenset[str] = frozenset(
    {
        '_',
        'aggressive',
        'alpha_core',
        'askonia_nav_buoy',
        'askonia_sensor_array',
        'aurora_Advanced',
        'aurora_Classified',
        'aurora_Restricted',
        'auto_penalty',
        'automated_ships',
        'ballistic_mastery',
        'battlestation',
        'best_of_the_best',
        'carrier_group',
        'characters',
        'combat_endurance',
        'combat_fleet_spawn_rate_mult',
        'consistent_weapon_drops',
        'coordinated_maneuvers',
        'crew_training',
        'cruor',
        'cybernetic_augmentation',
        'damage_control',
        'decivilized',
        'diktat_achilles',
        'DiktatSuppliedMercHail',
        'dolos_macario2',
        'eagle_LG_Mercenary',
        'afflictor_Mercenary',
        'econ',
        'electronic_warfare',
        'energy_weapon_mastery',
        'events',
        'factionLost',
        'fading_out_and_expiring',
        'field_modulation',
        'fighter_uplink',
        'flux_regulation',
        'fuel',
        'fuelprod',
        'gens_hannan',
        'gens_kato',
        'gens_yaribay',
        'gigacannon',
        'gunnery_implants',
        'hegemony',
        'helmsmanship',
        'heron_Mercenary',
        'highcommand',
        'illustrations',
        'impact_mitigation',
        'independent',
        'involuntary_retirement',
        'kineticblaster',
        'kite_s_Command',
        'LG_bp',
        'LGKillFleet',
        'LGKillFleet2',
        'LGKillFleet2Hail',
        'LGKillFleetHail',
        'lions_guard',
        'local',
        'luddic_church',
        'luddic_path',
        'lumen_Mercenary',
        'medusa_Advanced',
        'mercenary',
        'militarybase',
        'mine',
        'no_autofit',
        'nomios',
        'non_clickable',
        'nortia',
        'objective',
        'officer_management',
        'officer_training',
        'ordnance_expert',
        'orthrus',
        'paragon_Executive',
        'patrolLarge',
        'permanent_staff',
        'persean',
        'phase_corps',
        'pirate_station',
        'pirates',
        'planet_cruor_deciv',
        'planet_cruor_league',
        'planet_cruor_pirate',
        'planet_nortia_heg',
        'planet_nortia_pirates',
        'planet_nortia_pl',
        'planet_nortia_sd',
        'planet_nortia_tt',
        'planet_sindria_hector',
        'planet_sindria_independent',
        'planet_sindria_pl',
        'planet_umbra_heg',
        'planet_umbra_indie',
        'planet_umbra_pl',
        'planet_umbra_sd',
        'planet_umbra_tt',
        'planet_volturn_achilles',
        'planet_volturn_church',
        'planet_volturn_indie',
        'planet_volturn_persean',
        'player',
        'qaras',
        'radiant_Advanced',
        'radiant_Restricted',
        'ragnar_complex',
        'reckless',
        'sd_devastation',
        'sd_devastation_',
        'sd_resolution',
        'sd_resolution_imminent_attack_achilles',
        'sd_resolution_imminent_attack_hector',
        'sd_resolution_stage',
        'SDFuelShortage',
        'SDResolution',
        'sensors',
        'sindria',
        'sindria_relay',
        'sindrian_diktat',
        'spaceport',
        'Story',
        'support_doctrine',
        'SupremeExecutorFinished',
        'systems_expertise',
        'tactical_drills',
        'target_analysis',
        'taskForce',
        'trade',
        'tritachyon',
        'TTCompetingExecutive',
        'TTCompetingExecutiveHail',
        'umbra',
        'urban01',
        'volturn',
        'wolfpack_tactics',
        'yesod',
    }
)


@dataclass(frozen=True)
class ReusableItemSpec:
    class_path: str
    original: str
    reuse_kind: str  # 'safe_standalone' | 'glossary_coupled_highlight'
    source_file: str
    source_key: str
    existing_translation: str
    formal_id: str
    notes: str


REUSABLE_ITEMS: tuple[ReusableItemSpec, ...] = (
    ReusableItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}AchillesForces.class',
        original='preparing for departure',
        reuse_kind='safe_standalone',
        source_file='para_tranz/output/starfarer.api.json',
        source_key=(
            'starfarer.api.jar:com/fs/starfarer/api/impl/campaign/intel/group/'
            'GenericRaidFGI.class#"preparing for departure"'
        ),
        existing_translation='准备启程',
        formal_id='starfarer.api.jar#003755',
        notes='独立 FleetAssignment.ORBIT_PASSIVE 动作文本，语境完全一致，可安全复用。',
    ),
    ReusableItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDDHighCommandFactor$1.class',
        original='High Command',
        reuse_kind='glossary_coupled_highlight',
        source_file='para_tranz/output/starfarer.api.json',
        source_key=(
            'starfarer.api.jar:com/fs/starfarer/api/impl/campaign/intel/events/'
            'HAColonyDefensesFactor$1.class#"High Command"'
        ),
        existing_translation='最高指挥部',
        formal_id='starfarer.api.jar#003136',
        notes='与同行 addPara 正文耦合的高亮词，须随正文译文一并审核写回。',
    ),
    ReusableItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDDRaoBacksAntisFactor$1.class',
        original='Ragnar Complex',
        reuse_kind='glossary_coupled_highlight',
        source_file='para_tranz/output/data/scripts/world/systems/Valhalla.json',
        source_key='data/scripts/world/systems/Valhalla.java#"Ragnar Complex"',
        existing_translation='Ragnar 综合设施',
        formal_id='',
        notes='符合 format_standard.md 规范示例，与两段正文耦合，须随正文一并审核。',
    ),
    ReusableItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDRTriTachyonFactor$1.class',
        original='Tri-Tachyon',
        reuse_kind='glossary_coupled_highlight',
        source_file='para_tranz/output/starfarer.api.json',
        source_key=(
            'starfarer.api.jar:com/fs/starfarer/api/impl/campaign/intel/events/'
            'TriTachyonHostileActivityFactor.class#"Tri-Tachyon":0'
        ),
        existing_translation='速子科技',
        formal_id='',
        notes='与正文耦合的高亮词，须随正文译文一并审核写回。',
    ),
    ReusableItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDResolution.class',
        original='Sindrian Diktat',
        reuse_kind='glossary_coupled_highlight',
        source_file='para_tranz/output/starfarer.api.json',
        source_key=(
            'starfarer.api.jar:com/fs/starfarer/api/impl/campaign/intel/'
            'SindrianDiktatFuelDeal.class#"Sindrian Diktat"'
        ),
        existing_translation='辛达强权',
        formal_id='',
        notes='与 MessageIntel 三段提示语耦合的高亮词，须随提示语一并审核。',
    ),
)


@dataclass(frozen=True)
class ReviewHoldItemSpec:
    class_path: str
    original: str
    category: str
    notes: str


REVIEW_HOLD_ITEMS: tuple[ReviewHoldItemSpec, ...] = (
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDDevastation.class',
        original="lion's guard",
        category='control_compat_risk',
        notes=(
            '原版 .getName().toLowerCase().contains("lion\'s guard") 控制判等，'
            '不可翻译；因 lions_guard.faction 将势力名译为「狮心卫队」，'
            '后续需关注是否补字节码双判。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDResolution.class',
        original="lion's guard",
        category='control_compat_risk',
        notes=(
            'triggerHyderChangesSides 中 .getName().toLowerCase().contains('
            '"lion\'s guard") 控制判等，不可翻译；同上存在汉化舰队名兼容风险。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDResolution.class',
        original='navigation',
        category='control_compat_risk',
        notes=(
            'achillesArrivedAtVolturn 中 .getName().toLowerCase().contains('
            '"navigation") 控制判等，不可翻译；Askonia.java 已将导航浮标译为'
            '「Salus 导航浮标」，后续需评估字节码双判。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDRHyderFactor$1.class',
        original="Oxana Hyder'",
        category='highlight_typo_coupling',
        notes=(
            '原版高亮实参多出末尾单引号（正文为 Oxana Hyder），译文需改为 '
            'Oxana Hyder 才能命中高亮；同行第一段原版亦有 Executor.This 缺空格。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDRArroyoFactor$1.class',
        original="Hector's",
        category='highlight_possessive_coupling',
        notes='英文所有格高亮实参，译为中文时须与正文「Hector 的」/「Hector」对齐。',
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDRArroyoFactor$1.class',
        original="Achilles'",
        category='highlight_possessive_coupling',
        notes=(
            '英文所有格高亮实参，译为中文时须与正文「Achilles 的」/「Achilles」对齐。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDDFuelFactor$1.class',
        original=' %s: %s points ',
        category='concat_get_on_or_at',
        notes=(
            '与 market.getOnOrAt() 拼接（formal 中文版 Market.getOnOrAt 返回空串），'
            '须结合前后片段与 %s 顺序整句审核。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDDInstabilityFactor$1.class',
        original=' %s: %s points ',
        category='concat_get_on_or_at',
        notes=(
            '与 market.getOnOrAt() 拼接（formal 中文版返回空串），'
            '须结合前后片段与 %s 顺序整句审核。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDDHighCommandFactor$1.class',
        original='If the operations of the High Command ',
        category='concat_get_on_or_at',
        notes=(
            '原版拼接 market.getOnOrAt() 后传入 market.getName() 高亮实参但串内无 %s，'
            '须与「 are disrupted.」及「High Command」一并核对。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDRPlayerColonyFactor$1.class',
        original='significant',
        category='false_reuse_and_highlight_coupling',
        notes=(
            'SalvageEntity 曾将 significant 译为「显著」，此处修饰殖民地规模/设施，'
            '不可盲目复用，须与正文一同翻译并保持高亮匹配。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDDevastation.class',
        original=' destroyed',
        category='concat_fragment_false_reuse',
        notes=(
            'starfarer_obf C.class 曾译为「 摧毁」，'
            '此处为 curr.getName() + " destroyed"，'
            '须按中文舰队战报语序审核（如「 已被摧毁」），勿盲目复用。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDStationDestroyedFactor.class',
        original=' destroyed',
        category='concat_fragment_false_reuse',
        notes='为 name + " destroyed"，须与「 orbital platform destroyed.」配套审译。',
    ),
    ReviewHoldItemSpec(
        class_path=f'{SD_PACKAGE_PREFIX}SDResolution.class',
        original='League-sponsored counter-insugency',
        category='vanilla_typo_preserved',
        notes=(
            '原版源码拼写漏 r（insugency），original 须逐字节保留，翻译按正常语义处理。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=SDR_CMD_CLASS,
        original='ACA insurgent activity',
        category='cross_file_unrest_consistency',
        notes=(
            '与 askoniaCrisis2.csv#IscareACAOfferDoneUprising 共用动荡来源词，'
            '须统一译名。'
        ),
    ),
    ReviewHoldItemSpec(
        class_path=SDR_CMD_CLASS,
        original='ARC insurgent activity',
        category='cross_file_unrest_consistency',
        notes='与 rules.csv#ARCduringStandoffUnrest 共用动荡来源词，须统一译名。',
    ),
    ReviewHoldItemSpec(
        class_path=SDR_CMD_CLASS,
        original='VSDC insurgent activity',
        category='cross_file_unrest_consistency',
        notes=(
            'rules.csv#VSDCduringStandoffUnrest 原版漏写 action 名，'
            '仅 SDR_CMD.addVSDCStartUnrest 可写入；仍须统一动荡来源译名。'
        ),
    ),
)

ANH_FACTOR_CLASSES: tuple[str, ...] = (
    f'{SD_PACKAGE_PREFIX}SDDInsurgentARCFactor.class',
    f'{SD_PACKAGE_PREFIX}SDDInsurgentARCFactor$1.class',
    f'{SD_PACKAGE_PREFIX}SDDInsurgentVSDCFactor.class',
    f'{SD_PACKAGE_PREFIX}SDDInsurgentVSDCFactor$1.class',
    f'{SD_PACKAGE_PREFIX}SDRInsurgentACAFactor.class',
    f'{SD_PACKAGE_PREFIX}SDRInsurgentACAFactor$1.class',
    f'{SD_PACKAGE_PREFIX}SDRVolturnVSDCFactor.class',
    f'{SD_PACKAGE_PREFIX}SDRVolturnVSDCFactor$1.class',
)


def classify_excluded_constant(
    class_path: str,
    value: str,
    is_extra_ref: bool,
) -> str | None:
    """Return exclusion reason for a non-included constant, or None if unknown."""
    if is_extra_ref:
        return 'enum_extra_ref'
    if class_path in DEV_TEST_CLASSES:
        return 'dev_test_only'
    if value in CONTROL_CHECK_BY_CLASS.get(class_path, ()):
        return 'control_string'
    if class_path == SDR_CMD_CLASS and value in SDR_CMD_ACTION_STRINGS:
        return 'control_dispatch'
    if value in DEV_LOG_STRINGS_BY_CLASS.get(class_path, ()):
        return 'dev_log'
    if value in PERSON_SURNAME_SETLAST_BY_CLASS.get(class_path, ()):
        return 'person_name_keep_en'
    if value in PERSON_NAME_HIGHLIGHT_STRINGS:
        return 'person_name_keep_en'
    if value in WHITESPACE_SEPARATOR_STRINGS:
        return 'whitespace_sep'
    if value.startswith('$') and len(value) > 1 and ' ' not in value:
        return 'id_or_memkey'
    if value in TECHNICAL_ID_STRINGS:
        return 'id_or_memkey'
    return None


def build_jar_map_item() -> JarMapItem:
    """Build isolated JarMapItem compatible with para_tranz.jar_loader."""
    class_files = [
        ClassFileMapItem(path=class_path, include_strings=list(strings))
        for class_path, strings in sorted(VISIBLE_STRINGS_BY_CLASS.items())
    ]
    return JarMapItem(type='jar', path='starfarer.api.jar', class_files=class_files)
