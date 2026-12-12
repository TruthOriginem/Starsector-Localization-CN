"""RC8 旧花括号标记复审。只选择正文和逐项核定的联审脚本，不生成回执。"""

import re

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import _require
from para_tranz.temporary_scripts.rc9_paired_highlight.guards import (
    parse_highlight_line,
)

# 正文索引: (规则 ID, 正文高亮行, 是否同时收录前一格脚本)。
# 不含停用调查事件、注释入口、开发入口、原版同段双高亮或整句无落点的 LOCRL 分支。
SITES = {
    531: (
        'shroudedSubstrateOptSelF',
        'Highlight $player.shroudedSubstrateAvailable',
        False,
    ),
    533: (
        'shroudedSubstrateWasAnalyzed',
        'Highlight $player.shroudedSubstrateAvailable',
        False,
    ),
    535: (
        'SubstrateWeaponsPicked',
        'Highlight $player.shroudedSubstrateAvailable',
        False,
    ),
    551: ('ShroudedHullmodItemRCMantle6', 'Highlight "literally demonic"', True),
    559: ('ShroudedHullmodItemRCTH4', 'Highlight "literally demonic"', True),
    570: ('ShroudedHullmodItemRCL5', 'Highlight "literally demonic"', True),
    783: ('gh_deployGateSel', 'Highlight "DEPLOY?"', True),
    1302: (
        'generic_refuseToDealKnownInhospitable',
        'Highlight  "transponder off"',
        True,
    ),
    1305: ('mpm_greetingNeedTOff', 'Highlight  "turning your transponder off"', True),
    1370: ('tOffCargoScanClean', 'Highlight "transponder"', True),
    2208: ('lkeJaspisStart', 'SetTextHighlights "Jethro Bornanew"', False),
    2353: ('lkeChalcedonBarBribeWalk', 'SetTextHighlights "2,000 credits"', True),
    2356: ('lkeChalcedonBarBribeWalkB', 'SetTextHighlights "2,000 credits"', True),
    2570: ('LKEmazQMTryYaribayA3', 'Highlight "Nile Virens"', False),
    2655: ('lkeMazBarAgentRespArchcurate', 'SetTextHighlights "5,000"', False),
    2670: ('lkeMazBarFineEyeContact', 'SetTextHighlights "5,000"', False),
    2696: ('lkeMazBarAgentRespSiyavong4', 'Highlight "Nile Virens"', True),
    2703: ('LKEmazalotFreebieAdvance2', 'Highlight "Nile Virens"', False),
    3164: ('BFINremindReward', 'SetTextHighlights 50,000 50,000', False),
    3171: ('BFINaskConflicts2', 'SetTextHighlights "Luddic Path" "Kanta"', True),
    3197: ('BFFIonBoardYarbStart', 'Highlight "Menes Yaribay"', False),
    3213: ('BFFIonBoardYarb3', 'Highlight "Olinadu"', False),
    3392: (
        'BFFImmBornDoRaid2',
        'SetTextHighlights "100 marines" "transponder off"',
        True,
    ),
    4665: (
        'tut_mainContactProbe3',
        'SetTextHighlights "\\"Active Sensor Burst\\""',
        True,
    ),
    4688: (
        'tut_mainContactStabilized2',
        'SetTextHighlights "\\"Distress Call\\""',
        True,
    ),
    4806: (
        'ttli_extendLoanText',
        'SetTextHighlights $ttli_extensionDays $ttli_repaymentAmount',
        False,
    ),
    4837: ('cTap_printEffect', 'SetTextHighlights 10 1 "hypershunt tap"', True),
    5033: ('bairdIntro_whatSel', 'Highlight "re-open the Gates"', True),
    5348: ('gaFCFikenhildVisit_stageA', 'Highlight "Adonya Coureuse"', False),
    5349: ('gaFCFikenhildVisit_stageB', 'Highlight "Bione Lata"', False),
    5420: ('gaFCFikenhildAdonyaB2', 'Highlight "Elissa Zal"', False),
    5436: ('gaFCQuestionBioneElissaZal', 'Highlight "Elissa Zal"', False),
    5756: ('gaFCKapteynBossBribeStart', 'Highlight $gaFC_kapteynBribeCost', False),
    5810: ('gaFCAskAroundKapteynBarMore', 'Highlight $gaFC_kapteynBarBribeCost', False),
    6155: ('gaPZ_returnArroyo3', 'Highlight "Callisto Ibrahim"', False),
    6203: ('gaPZ_calHamatsu4', 'Highlight $gaPZ_relaySystem', False),
    6256: ('gaRH_noHamatsu1', 'Highlight "100,000"', False),
    6567: ('gaATGIntroWrap1', 'Highlight "Gate scanner"', True),
    6584: ('gaATGgetScanner4', 'Highlight "scan six different Gates"', True),
    7767: ('gaOpMissionText', 'SetTextHighlights $gaOp_dist $gaOp_reward', False),
    7809: (
        'gaOpPlanetRogueAINegotiate2',
        'Highlight $gaOp_supplies $gaOp_machinery $gaOp_fuel',
        False,
    ),
    7814: (
        'gaOpCanAccept',
        'Highlight $player.fuel $player.supplies $player.machinery',
        False,
    ),
    7815: (
        'gaOpCanNotAccept',
        'Highlight $player.fuel $player.supplies $player.machinery',
        False,
    ),
    7873: ('gaBAPatherThreaten', 'Highlight $gaBA_costVeryLow', False),
    7897: ('gaBAPirateConfront', 'Highlight $gaBA_costNormal', False),
    7900: ('gaBAPirateThreaten', 'Highlight $gaBA_costVeryLow', False),
    8006: ('gaRRPirateConfront', 'Highlight $gaRR_costNormal', False),
    8059: ('gaTJPlanetContact3', 'SetTextHighlights "Transverse Jump"', True),
    8084: ('gaIntro2start2', 'Highlight "Galatia Academy" "18,000"', True),
    8128: ('gaIntro2returnSeb7', 'SetTextHighlights "$gaIntro2_credits"', False),
    8428: ('genericGreetingNeedTOff', 'Highlight  "your transponder turned off"', True),
    8621: (
        'ssatOfferTextBarUW',
        'SetTextHighlights $ssat_marketName $ssat_reward',
        False,
    ),
    8715: ('CBEnemyStation', 'Highlight $bcb_reward $bcb_dist $bcb_days', False),
    8732: ('LOCRMremoveBecauseColony', 'Highlight "flagged for your attention"', True),
    8743: (
        'LOCRMcontact2',
        'Highlight "136 crew berths" "12 units of heavy machinery"',
        True,
    ),
    8748: (
        'LOCRMcontact2again',
        'Highlight "136 crew berths" "12 units of heavy machinery"',
        True,
    ),
    8767: ('LOCRMsurveyOre', 'Highlight "ultra-rich ore"', True),
    8769: ('LOCRMsurveyVolatiles', 'Highlight "plentiful volatiles"', True),
    8771: ('LOCRMsurveyOrganics', 'Highlight "plentiful organics"', True),
    8773: ('LOCRMsurveyRareOre', 'Highlight "ultra-rich rare ore"', True),
    8780: ('LOCRMoffloadMiners', 'Highlight "offloading the miners you rescued"', True),
    8784: (
        'LOCRMoffloadMinersOwnColony',
        'Highlight "suitable for resettlement of the rescued miners"',
        True,
    ),
    8788: ('LOCRPremoveBecauseColony', 'Highlight "flagged for your attention"', True),
    8844: ('LOCRPofferTransportSpace', 'Highlight "54 crew berths"', True),
    8846: ('LOCRPofferWorkSpace', 'Highlight "54 crew berths"', True),
    8867: (
        'LOCRPoffloadPirates',
        'Highlight "offload the formerly marooned pirates"',
        True,
    ),
    8870: (
        'LOCRPoffloadPiratesNext',
        'Highlight "offload the formerly marooned pirates"',
        True,
    ),
    8875: (
        'LOCRPoffloadPiratesLuddic',
        'Highlight "offload the formerly marooned pirates"',
        True,
    ),
    8902: ('LOCRLremoveBecauseColonyA', 'Highlight "flagged for your attention"', True),
    8907: ('LOCRLremoveBecauseColonyB', 'Highlight "flagged for your attention"', True),
    8979: (
        'LOCRLoffloadToChurch',
        'Highlight "suitable for offloading the Luddic heretics"',
        True,
    ),
    8983: (
        'LOCRLoffloadToChurchSecular',
        'Highlight "suitable for offloading the Luddic heretics"',
        True,
    ),
    9016: ('locrlfOfferTextBar2', 'Highlight $locrlf_rewardAmount', False),
    9023: ('locrlfOfferTextContact2', 'Highlight $locrlf_rewardAmount', False),
    9123: (
        'rdsmOfferTextContact',
        'SetTextHighlights $rdsm_planetName $rdsm_systemName $rdsm_dist $rdsm_reward',
        False,
    ),
    9126: (
        'rdsmOfferTextContactDeciv',
        'SetTextHighlights $rdsm_planetName $rdsm_systemName $rdsm_dist $rdsm_reward',
        False,
    ),
    9223: (
        'smug_checkCompletionNotSneaking',
        'Highlight "coming in with your transponder turned off" '
        '"without attracting the attention of patrols"',
        True,
    ),
    9356: ('sitmOfferTextContact1', 'Highlight $sitm_price', False),
    9358: ('sitmOfferTextContact1_villain', 'Highlight $sitm_price', False),
    9383: ('fwtOpenCommPirates', 'Highlight $fwt_thingDesc', False),
    10491: ('sdtuRamSafehouse5', 'SetTextHighlights "Horacio Caden"', False),
    11486: (
        'pirateStationKingBusinessSel',
        'Highlight "10% of the gross income"',
        True,
    ),
    11622: ('rh_continueToGoodDealSel', 'Highlight "waive the usual dues"', True),
    11625: ('rh_continueToGoodDealSelWeary', 'Highlight "waive the usual dues"', True),
    11667: ('PLLeaveThreatsD2', 'Highlight "will never be allowed to rejoin"', True),
    11742: (
        'ttMakeDealOptSelContact2',
        'SetTextHighlights "increased accessibility"',
        True,
    ),
    11827: ('lcMakeDealSel', 'SetTextHighlights "concordat"', True),
    13186: ('adonyaTell2', 'Highlight "traverse the Gates"', True),
}

# 只提示复审点；不在 context 中提供新译文。
NOTES = {
    531: '核对句首 $PlayerSirOrMadam 的大小写。',
    533: '核对 $PlayerSirOrMadam 和段末空白。',
    1305: '保留 $mpm_commodityName。',
    1370: '核对 $PersonRank $personName 的语序及 displeased 的含义。',
    2356: '对照另一条行贿分支，复核 Other spaces。',
    2655: '5,000 在正文；AddText 后的余额另有高亮，勿混用。',
    2696: '同时核对两条 AddTextSmall，注意 tactical data 与突袭方案的区别。',
    3164: '两次 50,000 分别对应预付及尾款，核对 satisfactory 的限定。',
    3392: '保留 $shipOrFleet，区分两个高亮目标。',
    4665: '核对能力名的引号与转义，检查第二段末的额外闭引号。',
    4688: '核对能力名的引号与转义。',
    4806: '复核第二处 $heOrShe 的大小写及首段转折。',
    4837: '旧译以汉字代替数字 1，须使 10 和 1 都有独立落点。',
    5420: '复核 the best thing that ever happened to Scylla 的语气。',
    5756: '注意 reasons 的双关。',
    6203: "核对 If we're agreed 的条件语气。",
    6256: '核对 for the hull, in any state 及 fool enough not to play it safe。',
    7815: '对照 gaOpCanAccept，保留资源不足的分支语义。',
    7873: '核对 So you could captain 的语境。',
    7897: '区分 $HeOrShe、$heOrShe 与 $hisOrHer 的格和次数。',
    7900: '核对两处 $heOrShe 的大小写。',
    8059: '核对 $gaTJ_hisOrHer 与 $gaTJ_heOrShe 各两处，'
    '并与 gaTJPlanetContact4response1 联审。',
    8128: '沿用 RC9 的带引号金额变量，不恢复注释选项。',
    8428: '核对末尾 this person，旧译另加了 $HeOrShe。',
    8621: '核对代词主格与属格；避免市场名误命中同名 $ssat_systemName 的前缀。',
    8743: '与再次联系分支核对 136 和 12 的单位、顺序。',
    8748: '与首次联系分支核对 136 和 12，保留再次联系的区别。',
    8780: '使用 RC9 的 !$noOffloadMiners 条件，不改卸客分支。',
    8870: '保留对 $player.locrp_toldNextPort 的清除。',
    9123: '避免行星名误命中同名星系的前缀。',
    9126: '注意行星与星系同名。DECIV 正文没有 $rdsm_reward，勿为匹配脚本添加报酬。',
    9223: '保留两个 bad 颜色的顺序和末尾 FireBest MarketPostDock。',
    11486: '核对 10% 的计算基数为 gross income。',
    11667: '核对二次退盟后果及 come with fire 的语气。',
    11827: '结合协议语境复审 concordat 的含义。',
}
RESPONSE = 'gaTJPlanetContact4response1'


def review_specs() -> dict[int, tuple[str, str, str]]:
    specs = {}
    for index, (rid, line, paired) in SITES.items():
        parsed = parse_highlight_line(line)
        if not parsed:
            raise ValueError(f'{rid}: 高亮行无效')
        note = NOTES.get(index, '')
        specs[index] = (
            rid + '$text',
            parsed[1][0],
            '清理旧花括号标记，核对高亮词界与空格。'
            + ('与同行脚本联审。' if paired else '')
            + f'正文高亮：{line}。'
            + note,
        )
        if paired:
            specs[index - 1] = (
                rid + '$script',
                line,
                '与同行正文联审高亮，保留命令、变量、引号、参数顺序和控制行。' + note,
            )
    specs[8060] = (
        RESPONSE + '$script',
        SITES[8059][1],
        '本行正文为空；已掌握能力时由 gaTJPlanetContact3 派发，'
        '核对该正文及两处高亮用词。',
    )
    _require(len(SITES) == 88 and len(specs) == 137, '旧高亮复审范围变化')
    return specs


def verify_body(index: int, translation: str, stock: dict, current: dict) -> None:
    rid, line, paired = SITES[index]
    parsed = parse_highlight_line(line)
    assert parsed is not None
    body = stock['text']
    targets = parsed[1]
    # 退化殖民地分支原版沿用常规脚本，但正文没有报酬；不得补造变量。
    missing = [t for t in targets if t not in body]
    _require(
        any(c in translation for c in '{}')
        and not any(c in body for c in '{}')
        and missing == (['$rdsm_reward'] if index == 9126 else [])
        and (index != 3164 or body.count('50,000') == 2)
        and (index != 4837 or re.search(r'\b1\b', body) is not None)
        and (not paired or current['script'] == stock['script']),
        f'{rid}: 旧标记、正文高亮落点或联审脚本变化',
    )
    for row in (stock, current):
        # #2655 的第二次高亮针对新增的余额段，不属于正文。
        highlights = [
            s.strip() for s in row['script'].splitlines() if parse_highlight_line(s)
        ]
        expected = [line]
        if index == 2655:
            expected.append('SetTextHighlights $player.creditsStrC')
            _require(
                '\nAddText '
                in row['script'].partition(line)[2].partition(expected[1])[0],
                '余额分段变化',
            )
        _require(highlights == expected, f'{rid}: 高亮命令或参数变化')


def verify_response(rows: dict) -> None:
    parent = rows[SITES[8059][0]]
    child = rows[RESPONSE]
    _require(
        parent['script'].endswith('\nFireBest gaTJ_planetContact4response')
        and child['trigger'] == 'gaTJ_planetContact4response'
        and child['conditions'] == '$player.ability:fracture_jump'
        and child['script'] == SITES[8059][1]
        and not child['text'],
        '横轴跳跃高亮的跨规则派发变化',
    )
