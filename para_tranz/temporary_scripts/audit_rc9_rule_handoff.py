"""Check RC9 rule handoffs without authorizing a write, alias or retirement."""

import argparse
import json
from collections import Counter
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts import rc9_rule_coverage as coverage
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.export_rc9_rule_draft import (
    RECHECK,
    REPO,
    REVIEW_NOTES,
    REVISIONS,
    RULES,
    _require,
    check_disjoint,
    check_elek_scope,
    check_followup_scope,
    coverage_sites,
    normalized_cell,
    read_rules_file,
    rule_rows,
    verify_league_routes,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_anh_amounts.guards import (
    verify_audit_overlay as verify_anh_amounts,
)
from para_tranz.temporary_scripts.rc9_new_navigation_reuse.guards import (
    verify_reuse_sources,
)
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text

# 旧格 → 现行显示位置或功能入口。共享入口、拆分和改写均不构成译文等价证明。
# 各目标与该旧格同列；按实际来源核验，禁止将独立导航计入主表回执。
MISSING: dict[int, tuple[str, str, tuple[str, ...]]] = {
    1738: (
        'lppVolturnShrineOptionPostLPP$options',
        'receipt',
        ('lppVolturnShrineOptionAgain',),
    ),
    5259: (
        'GAKARayanArroyo_expensesSel$text',
        'draft',
        ('GAKAarroyoGargoyleExpensesSel',),
    ),
    5457: (
        'gaFCFikenhildCavinStartInterruptPL2$text',
        'draft',
        ('gaFCFikenhildCavinStartInterruptPL',),
    ),
    5462: (
        'gaFCFikenhildSiyavongInterruptA-PL$text',
        'draft',
        ('gaFCFikenhildSiyavongInterruptA',),
    ),
    5464: (
        'gaFCFikenhildSiyavongInterruptB-PL$text',
        'draft',
        ('gaFCFikenhildSiyavongInterruptB',),
    ),
    5554: (
        'GAFCSiyavongFikenhildGreet1PL$text',
        'draft',
        ('GAFCSiyavongFikenhildGreet1',),
    ),
    5605: (
        'GAFCSiyavongStonewallGreeting$text',
        'draft',
        ('gaFCsiyavongGreeting', 'SiyavongGreetingFirst', 'SiyavongGreeting'),
    ),
    9615: ('RaoAskDiktatDolosOptsAsel$text', 'draft', ('RaoAskDolosOptsAsel1',)),
    9616: ('RaoAskDiktatDolosOptsEsel$text', 'draft', ('RaoAskDolosOptsEsel1',)),
    9618: ('RaoAskDiktatDolosOptsE2$text', 'draft', ('RaoAskDolosOptsEsel2',)),
    9619: ('RaoAskDiktatDolosOptsFsel$text', 'draft', ('RaoAskDolosOptsFsel1',)),
    9805: ('YaribayFollowupNotDone$text', 'excluded', ('HorusPostGAATGnoDealNag',)),
    9825: ('DevHYaribayUnhideOption$options', 'dev', ('DEVhorusUnhideOpt',)),
    9826: ('DevHYaribayUnhideOptionSel$text', 'dev', ('DEVhorusSetUnhidden',)),
    10340: (
        'defaultHyderGreeting$text',
        'draft',
        ('HyderGreetingStart', 'HyderGreetDefault'),
    ),
    10341: ('defaultHyderGreeting$options', 'receipt', ('convOptionLeave',)),
    10342: (
        'defaultHyderGreetingHostile$text',
        'draft',
        ('HyderGreetingStart', 'HyderGreetDefaultHostile'),
    ),
    10343: (
        'defaultHyderGreetingHostile$options',
        'nav',
        ('HyderGreetDefaultHostile',),
    ),
    10344: (
        'postSDTUHyderGreeting$text',
        'draft',
        ('HyderGreetingStart', 'HyderGreetDefaultPostSTDU'),
    ),
    10345: ('postSDTUHyderGreeting$options', 'receipt', ('convOptionLeave',)),
    10346: (
        'postSDTUHyderGreetingTrust$text',
        'draft',
        ('HyderGreetingStart', 'HyderGreetDefaultTrustPostSTDU'),
    ),
    10347: ('postSDTUHyderGreetingTrust$options', 'receipt', ('convOptionLeave',)),
    10348: ('defaultCadenGreetingPreSDTU$text', 'draft', ('defaultCadenGreeting',)),
    10358: (
        'defaultCadenGreetPostSDTUcommission$text',
        'draft',
        ('defaultCadenGreetPostSDTUcom',),
    ),
    11243: (
        'ImoinuUmbraGreetingSupplied$text',
        'excluded',
        ('ImoinuGreetDefaultNice',),
    ),
    11245: ('ImoinuUmbraGreetingsLiar$text', 'draft', ('ImoinuGreetDefaultLiar',)),
    11246: ('ImoinuUmbraGreetingsLiarAgain$text', 'draft', ('ImoinuGreetDefaultLiar',)),
    11253: (
        'ImoinuKatoUmbraSupportedCheck$script',
        'draft',
        ('ImoinuKatoUmbraSupportedCheckA', 'ImoinuKatoUmbraSupportedCheckB'),
    ),
    11366: (
        'imoinuUmbraOfferHelpCheckArms$script',
        'draft',
        ('imoinuARCofferWeapons',),
    ),
    11367: (
        'imoinuUmbraOfferHelpCheckCredits$script',
        'draft',
        ('imoinuARCofferFuel',),
    ),
    11368: (
        'imoinuUmbraOfferHelpCheckSup$script',
        'draft',
        ('imoinuARCofferSupplies',),
    ),
    11369: (
        'imoinuUmbraOfferHelpCredits$text',
        'draft',
        ('imoinuUmbraOfferHelpFuel2', 'imoinuUmbraOfferHelpFuel2b'),
    ),
    11372: (
        'imoinuUmbraOfferHelpBack$text',
        'receipt',
        ('imoinuUmbraOfferHelpDoneCheckA', 'imoinuUmbraOfferHelpDoneCheckC'),
    ),
    11374: ('kpAudienceHasProtection$options', 'draft', ('kdKantaAudienceHubLeave',)),
    11376: ('kpAudienceHadProtection$options', 'draft', ('kdKantaAudienceHubLeave',)),
    11377: (
        'kpAudience1$text',
        'draft',
        ('kdKantaAudienceIn', 'kdKantaAudienceInColNoProt'),
    ),
    11378: (
        'kpAudience1$options',
        'draft',
        ('kdKantaAudienceHubA', 'kdKantaAudienceHubLeave'),
    ),
    11379: ('kpAudience1Bluffs$text', 'draft', ('kdKantaAudience1Bluffs',)),
    11381: ('kpAudience1Bluffs2$text', 'draft', ('kdKantaAudience1Bluffs2',)),
    11382: (
        'kpAudience1Bluffs2$options',
        'draft',
        ('kdKantaAudienceHubA', 'kdKantaAudienceHubLeave'),
    ),
    11387: ('kpAudience2$text', 'draft', ('kpAudienceStart',)),
    11582: (
        'plReynardHannanJoinSelNoDev$script',
        'draft',
        ('plReynardHannanJoinSelNoMoreDEV',),
    ),
    11583: (
        'plReynardHannanJoinSelNoDev$text',
        'draft',
        ('plReynardHannanJoinSelNo', 'plReynardHannanJoinSelNoMoreDEV'),
    ),
    11647: ('re_leaveConfirmSel1rh$text', 'draft', ('ReynardLeavePLconfirmSelA',)),
    11648: ('re_leaveConfirmSel1rh$options', 'nav', ('ReynardLeavePLconfirmSelA',)),
    11649: ('re_leaveConfirmSel2rh$text', 'draft', ('ReynardLeavePLconfirmSelB',)),
    11650: ('re_leaveConfirmSel2rh$options', 'nav', ('ReynardLeavePLconfirmSelB',)),
    12660: (
        'ttDevMakeArroyoContactOption$options',
        'dev',
        ('DEVttMakeArroyoContactOption',),
    ),
}

# RC9 保留规则行但已移除显示格。#9017 的两个换行也不生成词条。
EMPTY = {
    1292: 'convEnd2$text',
    1870: 'lppVolturnShrineRevisitCandle$options',
    4031: 'BFFIstationMedConsultStart$options',
    4985: 'gaRequestMeeting4noTutorial$options',
    4987: 'gaRequestMeeting4$options',
    7033: 'gaATGkantaMeeting2$options',
    7035: 'gaATGkantaMeetingThief$options',
    9010: 'locrlfOfferTextBarAgain$options',
    9017: 'locrlfOfferTextBar2$options',
    9024: 'locrlfOfferTextContact2$options',
    9731: 'kdTrafficControlRevisitBribe$options',
    9809: 'YaribayFollowup1$options',
    9811: 'YaribayFollowup2$options',
    10355: 'defaultCadenGreetPostSDTU$options',
    10361: 'defaultCadenGreetPostSDTUbacker$options',
    11064: 'sdtuPostCadenInterruption$options',
    11241: 'ImoinuUmbraGreeting$text',
    11365: 'imoinuUmbraOfferHelp$options',
    11579: 'plReynardHannanJoinSelNo$script',
}

DEV = {
    9841: 'RHannanMessageHubDEV$options',
    10395: 'sdDevOptionHubC$options',
    12661: 'bqfsAskForSuppliesOptionDEV$options',
}
CONTROL = {
    7369: 'asebScholarshipPitch$script',
    7372: 'asebScholarshipPitchAgainSel$script',
    11363: 'imoinuUmbraOfferHelp$script',
}
UNPUBLISHED = {10631: 'sdtuHyderTalk1DServeHeg$text'}
Rows = dict[str, dict[str, str]]


# 保留原因仅供交接，不作核销。每个旧键只能归入一个主因。
SCRIPT_HOLDS: dict[str, dict[int, str]] = {
    '提示控制缺陷': {
        3342: 'BFFImmBornBuyerOptHubFno',
        7375: 'asebScholarshipCredCheck1',
        7376: 'asebScholarshipCredCheck2',
        7377: 'asebScholarshipCredCheck3',
        10592: 'sdtuPatrolOptionHelpYou',
    },
    '停用、开发或仅见注释入口': {
        1392: 'ise_greetingTOn',
        1404: 'igr_greetingTOn',
        8761: 'LOCRMaskPayment',
        12789: 'gaDHOhookStartDev',
    },
    '旧译合并高亮': {
        2632: 'LKEaskMazalotBar2',
        4645: 'tut_mainGetDataGoDark',
        5037: 'bairdIntro7',
        7363: 'asebGivePlayerNDetectorOnAccept',
        8040: 'gaTJMissionText5',
    },
    '小字、混合命令或旁列锁': {
        488: 'abyssalLight_whatSel2',
        1010: 'TTpatrolWeirdMods6',
        4899: 'zig_encounterDesc1',
        7446: 'gaDataGiveCoordsSel',
        8734: 'LOCRMremoveBecauseColony2',
        12782: 'mk1_explore7',
    },
    '配对或跨段高亮': {
        4648: 'tut_mainGetDataEBurn',
        8986: 'LOCRLoffloadToPathMarket',
        10159: 'ZGRstartPitch4OMKIelek',
        11609: 'PLDealArgumentsHannanNanoforge',
        11664: 'PLLeaveThreatsC2',
    },
    'Elek 金额无落点': {
        13107: 'gaDHOvisitElekAltIntroBusiness',
        13110: 'gaDHOvisitElekAltIntroBusiness100k',
        13134: 'gaDHOvisitElekAltAboutThatPayment',
    },
}


def check_script_holds(same: dict[int, str]) -> dict[str, list[int]]:
    expected = {
        i: f'rules.csv#{rid}$script'
        for group in SCRIPT_HOLDS.values()
        for i, rid in group.items()
    }
    actual = {i: key for i, key in same.items() if key.endswith('$script')}
    _require(
        len(expected) == sum(map(len, SCRIPT_HOLDS.values()))
        and len(set(expected.values())) == len(expected)
        and actual == expected,
        '同源脚本留审范围变化，须复核交接清单',
    )
    return {reason: sorted(group) for reason, group in SCRIPT_HOLDS.items()}


def check_routes(stock: Rows, buckets: dict[str, set[str]]) -> dict[str, str]:
    """Resolve each destination exactly once, even when several old keys share it."""
    routes: dict[str, str] = {}
    for index, (suffix, expected, targets) in MISSING.items():
        rid, field = suffix.split('$')
        _require(
            rid not in stock and bool(targets) and len(set(targets)) == len(targets),
            f'#{index} 旧规则恢复或目标清单异常',
        )
        for target in targets:
            key = f'rules.csv#{target}${field}'
            actual = {name for name, keys in buckets.items() if key in keys}
            _require(
                bool(stock.get(target, {}).get(field, '').strip())
                and actual == {expected},
                f'#{index} {key} 目标为空、去向缺失或冲突：{sorted(actual)}',
            )
            routes[key] = expected
    return routes


def check_controls(stock: Rows) -> None:
    for i, suffix in EMPTY.items():
        rid, field = suffix.split('$')
        _require(stock[rid][field] == ('\n\n' if i == 9017 else ''), f'#{i} 显示格恢复')
    _require(
        all(
            '$global.isDevMode' in stock[rid]['conditions'].splitlines()
            for rid in (
                'RHannanMessageHubDEV',
                'bqfsAskForSuppliesOptionDEV',
                'sdOpenDevOptions',
            )
        )
        and '180:sd_openDevOptions1:' in stock['sdOpenDevOptions']['options']
        and stock['sdOpenDevOptions1']['conditions'] == '$option == sd_openDevOptions1'
        and stock['sdOpenDevOptions1']['script'] == 'FireAll SDdevOptionHub'
        and stock['sdDevOptionHubC']['trigger'] == 'SDdevOptionHub',
        '开发菜单入口变化',
    )
    pitch = (
        'FireAll ASEBscholarshipCredCheck\nHighlight "100,000" "$player.creditsStrC"'
    )
    _require(
        stock['asebScholarshipPitch']['script']
        == '$gotFirstScholarshipPitch = true\n' + pitch
        and stock['asebScholarshipPitchAgainSel']['script'] == pitch
        and stock['imoinuUmbraOfferHelp']['script']
        == 'FireAll ImoinuOfferAcknowledge\nFireAll ImoinuKatoOfferCheck',
        '余额高亮或 Imoinu 派发脚本变化',
    )
    action = 'sdtu_hyderTalk1ServeHeg'
    _require(
        stock['sdtuHyderTalk1DServeHeg']['conditions'] == '$option == ' + action
        and not any(
            action in row[field]
            for row in stock.values()
            for field in ('options', 'script')
        ),
        '#10631 出现新入口，须重审',
    )


def check_recheck(notes: dict[str, str], row_numbers: dict[str, int]) -> None:
    """The handoff is for the current, post-withdrawal layer only."""
    expected = {'rules.csv#' + suffix: hint for suffix, _, hint in RECHECK.values()}
    expected.update(
        {
            'rules.csv#' + suffix: hint
            for suffix, hint in REVIEW_NOTES.values()
            if suffix.endswith('$text')
        }
    )
    _require(
        notes.keys() == expected.keys(),
        f'同源复审键集变化：{sorted(notes.keys() ^ expected.keys())}',
    )
    for key, hint in expected.items():
        rid = key.removeprefix('rules.csv#').split('$')[0]
        context = (
            '版本：0.98.5a-RC9 词条格式：v2\n文件：rules.csv\n'
            f'行：{row_numbers[rid]:05d}\n{hint}'
        )
        _require(notes[key] == context, f'{key} 复审行号或提示变化')


def audit_handoff(core: Path, layer: Path, inventory: Path, terms: Path) -> dict:
    """Reconcile against the candidate itself, not a cached audit."""
    stock, overlay, old, loc = [
        rule_rows(read_rules_file(root / RULES))
        for root in (core, layer / 'overlay', REPO / 'original', REPO / 'localization')
    ]
    rows, _ = read_base(layer, expected_counts=None)
    receipts = {(kind, path, key) for kind, path, key, _ in rows}
    verify_rule_receipts(stock, overlay, receipts)
    written = {k for _, path, k in receipts if path == RULES}
    ledger = read_inventory(inventory)
    verify_anh_amounts(ledger, stock, overlay, receipts)
    resolutions = reconcile(ledger, receipts, RELOCATED, known_closures(), EXTENDED)
    rel = Path(RULES).with_suffix('.json')
    draft, recheck = [
        CsvFile.read_json_strings(terms / name / rel) for name in ('draft', 'recheck')
    ]
    check_disjoint(draft + recheck, written)
    for term in draft + recheck:
        rid, field = term.key.removeprefix('rules.csv#').split('$')
        _require(
            term.original == normalized_cell(stock[rid][field]),
            f'{term.key} 草稿原文漂移',
        )
    keys = {term.key for term in draft + recheck}
    nav = verify_reuse_sources(
        stock, overlay, receipts, inventory=ledger, existing_term_keys=keys
    )
    buckets = {
        'draft': {term.key for term in draft},
        'recheck': {term.key for term in recheck},
        'nav': {item.key for item in nav.approved},
        'receipt': written,
        'dev': {f'rules.csv#{r}${c}' for r, c in coverage_sites(coverage.DEV)},
        'excluded': {f'rules.csv#{r}${c}' for r, c in coverage_sites(coverage.EXCLUDE)},
    }
    check_elek_scope(keys)
    check_followup_scope(buckets['draft'], buckets['recheck'])
    routes = check_routes(stock, buckets)
    check_controls(stock)
    verify_league_routes(stock)
    pending = {
        i: ledger[k] for i, k in enumerate(ledger) if resolutions[k].status == 'pending'
    }
    # A relocated RC8 menu can leave its old ID free for a new RC9 option.
    # Only same-source pending cells may enter the recheck queue.
    same_keys = {row.key for row in pending.values() if row.source == row.target}
    _require(
        buckets['recheck'] <= same_keys and buckets['draft'].isdisjoint(same_keys),
        '改源或新增与同源复审队列混用',
    )
    outstanding = {i: row for i, row in pending.items() if row.key not in keys}
    held = EMPTY | DEV | CONTROL | UNPUBLISHED
    _require(
        {i for i, row in pending.items() if row.status == 'missing_key'}
        == MISSING.keys()
        and {i for i, row in outstanding.items() if row.status == 'changed_source'}
        == held.keys(),
        '缺键或改源待审范围变化，须复核交接清单',
    )
    blocked = keys | written | nav.all_keys
    for i, suffix in sorted(
        held.items() | {(i, spec[0]) for i, spec in MISSING.items()}
    ):
        row = pending[i]
        rid, field = suffix.split('$')
        _require(
            row.kind == 'csv'
            and row.path == RULES
            and row.key == 'rules.csv#' + suffix
            and row.source == normalized_cell(old[rid][field])
            and row.translation == normalized_cell(loc[rid][field])
            and row.target
            == (None if i in MISSING else normalized_cell(stock[rid][field]))
            and row.key not in blocked,
            f'#{i} {row.key} 旧键、译文、候选或回执漂移',
        )
    # CsvFile counts CSV records, including comments, not physical lines.
    _, records, _ = CsvFile.load_csv(core / RULES, 'id')
    row_numbers = {row['id']: i for i, row in enumerate(records, 1)}
    check_recheck({term.key: term.context for term in recheck}, row_numbers)
    for i, (suffix, _, _) in REVISIONS.items():
        _require(
            pending[i].key == 'rules.csv#' + suffix
            and pending[i].key in buckets['draft'],
            f'#{i} 缺 draft 词条',
        )
    same = {
        i: row.key
        for i, row in outstanding.items()
        if i not in MISSING and i not in held
    }
    _require(
        all(outstanding[i].source == outstanding[i].target for i in same),
        '同源队列混入改源格',
    )
    # First failed check only; neither a translation verdict nor a write permit.
    checks = Counter(
        (
            check_rule_text(outstanding[i].source, outstanding[i].translation)
            or '通过正文检查，仍需专题核对'
        ).split(': ')[-1]
        for i, key in same.items()
        if key.endswith('$text')
    )
    return {
        'same_source_text_checks': dict(checks),
        'same_source_script_holds': check_script_holds(same),
        'pending': len(pending),
        'stage0_pending': len(pending) - len(outstanding),
        'missing_keys': len(MISSING),
        'unique_targets': dict(Counter(routes.values())),
        'changed_held': {
            'empty': len(EMPTY),
            'dev': len(DEV),
            'control': len(CONTROL),
            'unpublished': len(UNPUBLISHED),
        },
        'same_source': dict(Counter(k.rsplit('$', 1)[1] for k in same.values())),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('core', 'layer', 'inventory', 'terms'):
        parser.add_argument('--' + name, required=True, type=Path)
    print(
        json.dumps(
            audit_handoff(**vars(parser.parse_args())), ensure_ascii=False, indent=2
        )
    )
