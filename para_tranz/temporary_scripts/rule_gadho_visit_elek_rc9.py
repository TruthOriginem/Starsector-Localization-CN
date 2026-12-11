"""Append reviewed gaDHOvisitElek* bodies and AddTextSmall scripts to Windows RC9."""

import argparse
import csv
import json
import os
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    rule_key,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.elek_first_option_rc9 import RID as ELEK_FIRST_RID
from para_tranz.temporary_scripts.elek_first_option_rc9 import ZH as ELEK_FIRST_ZH
from para_tranz.temporary_scripts.migrate_data_batch import (
    Site,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import (
    HERE as SHARED_HERE,
)
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import (
    verify_readback,
    write_json,
    write_layer,
)
from para_tranz.temporary_scripts.rule_body_firebest50 import files_in
from para_tranz.temporary_scripts.rule_body_firebest_handoff_rc9 import (
    ROOT,
    Rows,
    read_ledger,
)
from para_tranz.temporary_scripts.rule_body_greetings_rc9 import require
from para_tranz.temporary_scripts.rule_bornanew_buyer_rc9 import (
    JARS,
    display_only_script,
    options_shape,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    ADD_TEXT_SMALL,
    check_display_markup,
    check_rule_text,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_hesperus_initiate_rc9 import (
    read_tsv,
    read_witness,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    apply_batch,
    read_rules_file,
    rule_csv_token,
    rule_rows,
)
from para_tranz.utils.mapping import CsvMapItem

LOCAL_HERE = Path(__file__).resolve().parent
MANIFEST = LOCAL_HERE / 'rule_gadho_visit_elek_rc9.tsv'
HOLDS = LOCAL_HERE / 'rule_gadho_visit_elek_rc9_holds.tsv'
PROBE = LOCAL_HERE / 'VerifyGaDhoVisitElek.java'

BUCKETS = {
    'OpenInteractionDialog': 124,
    'PopulateOptions': 371,
    'PickGreeting': 231,
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
    'GAAgentGreeting': 2,
    'gaDHOvisitElekHub': 7,
    'gaDHOvisitElekAltAskHub': 3,
    'gaDHOvisitElekAltAboutPayCheck': 1,
}
CONTROL = ('trigger', 'conditions', 'script', 'options')
TARGET_TEXT_VARS = {
    'gaDHOvisitElek': (),
    'gaDHOvisitElekIntro8': (),
    'gaDHOvisitElekHubSelA2': (),
    'gaDHOvisitElekHubSelA2a': (),
    'gaDHOvisitElekHubSelA2b': (),
    'gaDHOvisitElekHubSelA4a': (),
    'gaDHOvisitElekHubSelA5b': (),
    'gaDHOvisitElekHubSelA6a': (),
    'gaDHOvisitElekHubSelA6b': (),
    'gaDHOvisitElekHubSelZGRa': (),
    'gaDHOvisitElekHubSelZGRb': (),
    'gaDHOvisitElekHubSelZGRc': (),
    'gaDHOvisitElekHubSelC2a': (),
    'gaDHOvisitElekHubSelC2b': (),
    'gaDHOvisitElekHubSelC2c': (),
    'gaDHOvisitElekAccept': ('$shipOrFleet',),
    'gaDHOvisitElekEnd': (),
    'gaDHOvisitElekAgainAccept': ('$shipOrFleet',),
    'gaDHOvisitElekAltIntroBusiness': (),
    'gaDHOvisitElekAltIntroBusiness100k': (),
    'gaDHOvisitElekAltIntroPiracy': (),
    'gaDHOvisitElekAltIntroPiracyOutA': (),
    'gaDHOvisitElekAltAboutThatPayment': (),
    'gaDHOvisitElekAltPayment50k': (),
    'gaDHOvisitElekAltPayment75k': (),
    'gaDHOvisitElekAltWrapupTT2a': (),
    'gaDHOvisitElekAltWrapUp0': (),
    'gaDHOvisitElekAltEnd': (),
    'gaDHOvisitElekAltEnd2': (),
}
TARGET_SCRIPTS = ('gaDHOvisitElekAccept', 'gaDHOvisitElekAgainAccept')
EXPECTED_HOLD_KEYS = {
    'rules.csv#gaDHOvisitElekIntroz$options',
    'rules.csv#gaDHOvisitElekHubSelA$text',
    'rules.csv#gaDHOvisitElekHubSelA2$options',
    'rules.csv#gaDHOvisitElekAgainDecline$text',
    'rules.csv#gaDHOvisitElekAgainDecline$options',
    'rules.csv#gaDHOvisitElekAltIntroA2b$text',
    'rules.csv#gaDHOvisitElekAltNoPayment$text',
    'rules.csv#gaDHOvisitElekAltNoPaymentLie$text',
    'rules.csv#gaDHOvisitElekAskPatron3$text',
    'rules.csv#gaDHOvisitElekAltPayment100k$text',
    'rules.csv#gaDHOvisitElekAltIntroBusiness$options',
    'rules.csv#gaDHOvisitElekAltIntroBusiness100k$options',
    'rules.csv#gaDHOvisitElekAltIntroBusiness$script',
    'rules.csv#gaDHOvisitElekAltIntroBusiness100k$script',
    'rules.csv#gaDHOvisitElekAltAboutThatPayment$script',
    'rules.csv#gaDHOvisitElekAltIntroPiracyOutB$text',
}
NEIGHBOR_BODY_IDS = (
    'gaDHOvisitElekStart2',
    'gaDHOvisitElekStart2b',
    'gaDHOvisitElekStart3',
    'gaDHOvisitElekStart4',
    'gaDHOvisitElekIntro2',
    'gaDHOvisitElekIntro3',
    'gaDHOvisitElekIntro4',
    'gaDHOvisitElekIntro6',
    'gaDHOvisitElekIntro7',
    'gaDHOvisitElekHubSelA4b',
    'gaDHOvisitElekHubSelA5a',
    'gaDHOvisitElekHubSelA4bKnow',
    'gaDHOvisitElekAskPatron',
    'gaDHOvisitElekAskPatron2b',
    'gaDHOvisitElekHubSelC',
    'gaDHOvisitElekAccept2a',
    'gaDHOvisitElekNotInterested',
    'gaDHOvisitElekIntro2z',
    'gaDHOvisitElekIntro2y',
    'gaDHOvisitElekAltIntroA2c',
    'gaDHOvisitElekAltIntro3',
    'gaDHOvisitElekAltIntroPayment',
    'gaDHOvisitElekAltIntroPayment2b',
    'gaDHOvisitElekAltTransferData',
    'gaDHOvisitElekAltIntro4',
    'gaDHOvisitElekAltWhatIsIt',
    'gaDHOvisitElekAltWhatIsIt2',
    'gaDHOvisitElekAltWhatIsIt3b',
    'gaDHOvisitElekAltWrapup0',
    'gaDHOvisitElekAltWrapup1',
    'gaDHOvisitElekAltWrapup2',
    'gaDHOvisitElekAltWrapup3z',
    'gaDHOvisitElekAltWrapup3b',
    'gaDHOvisitElekAltWrapUp1',
    'gaDHOabyssEndElekAltIntro3',
    'gaScholarshipPitch',
)
EXTRA_OPEN_DISPLAY_SCRIPTS = {
    'abyssalLightBeginAgain': (
        'ShowDefaultVisual\n'
        'AddTextSmall "    - Use an Active Sensor Burst to increase sensor range\\n'
        '    - Use an Interdiction Pulse to increase burn level\\n'
        '    - Lasts for a certain number of light-years traveled\\n'
        '    - Larger increase when used near the Abyssal Light" highlight\n'
        'FireAll AbyssalLightOptions',
        'ShowDefaultVisual\n'
        'AddTextSmall "    - 使用主动传感器扫描来提高传感器探测范围\\n'
        '    - 使用阻断脉冲来提高最大宇宙航速\\n'
        '    - 效果持续到航行若干光年后\\n'
        '    - 在 深渊光点 附近使用时会有更大增幅" highlight\n'
        'FireAll AbyssalLightOptions',
    ),
    'gaDHOjustFoundArrayStart': (
        'ShowDefaultVisual\n'
        'PrintDescription 1\n'
        'AddText "A routine scan shows that this sensor array has been modified."',
        'ShowDefaultVisual\n'
        'PrintDescription 1\n'
        'AddText "常规扫描显示该传感器阵列已被改装。"',
    ),
    'lppExcubitorResponseSevenDaysA': (
        'AddText "You have waited the seven days the Excubitor Orbis demanded."',
        'AddText "你已经按照行星教卫的要求等待了七天。"',
    ),
    'lppExcubitorResponseSevenDaysB': (
        'AddText "You have not yet waited the seven days the Excubitor Orbis demanded. '
        'You suspect that he will not be open-minded about negotiating this delay."',
        'AddText "你还没有按照行星教卫的要求等待七天。'
        '你猜测他不会乐意让这段时间缩短一点。"',
    ),
    'ZGRomkiScanOfferOptCheck': (
        'SetEnabled ZGR_OMKIscanOfferRedux false\n'
        'SetTooltip ZGR_OMKIscanOfferRedux '
        '"Requires that the Onslaught Mk.I is in your fleet."',
        'SetEnabled ZGR_OMKIscanOfferRedux false\n'
        'SetTooltip ZGR_OMKIscanOfferRedux "需要 攻势 Mk.I 处于你的舰队中。"',
    ),
    'sdtuUmbraVIPoptB': (
        'SetStoryOption sdtu_umbraTrickVIP general '
        '"Tricked a leader on Umbra into handing over Caden\'s agent without a fight"\n'
        'FireBest SDTUUmbraVIPwarnCheck',
        'SetStoryOption sdtu_umbraTrickVIP general '
        '"诱骗 Umbra 的一名首领不战而交出 Caden 的特工"\n'
        'FireBest SDTUUmbraVIPwarnCheck',
    ),
    'ome_askSkillsSel': (
        'AddText "You ask $personName some questions to establish '
        'where $hisOrHer skills lie."\n'
        'CallEvent $ome_eventRef printSkills $id\n'
        '$askedSkills = true 0\n'
        'FireAll PopulateOptionsHire\n'
        'unset $askedSkills',
        'AddText "你问了 $personName 一些问题以评估$hisOrHer的能力水平。"\n'
        'CallEvent $ome_eventRef printSkills $id\n'
        '$askedSkills = true 0\n'
        'FireAll PopulateOptionsHire\n'
        'unset $askedSkills',
    ),
    'ome_askHireSel': (
        'AddText "\\"I\'ll expect a $ome_hiringBonus credit hiring bonus, '
        'and afterwards a starting salary of $ome_salary credits per month. '
        'Once the initial transfer is complete, I can be ready to board '
        'within the hour.\\""\n'
        'SetTextHighlightColors hColor hColor\n'
        'SetTextHighlights $ome_hiringBonus $ome_salary\n'
        'CallEvent $ome_eventRef printActive\n'
        'AddText "You have $player.creditsStr credits available."\n'
        'SetTextHighlightColors hColor\n'
        'SetTextHighlights $player.creditsStr\n'
        'FireBest HireOptionSet',
        'AddText "\\"我希望能立刻得到 $ome_hiringBonus 星币的签约佣金。'
        '且每月底薪至少 $ome_salary 星币。在首笔转账完成之后，'
        '我可以在一小时内做好登舰准备。\\""\n'
        'SetTextHighlightColors hColor hColor\n'
        'SetTextHighlights $ome_hiringBonus $ome_salary\n'
        'CallEvent $ome_eventRef printActive\n'
        'AddText "你有 $player.creditsStr 星币可用。"\n'
        'SetTextHighlightColors hColor\n'
        'SetTextHighlights $player.creditsStr\n'
        'FireBest HireOptionSet',
    ),
    'ome_askHireSelAdmin': (
        'AddText "\\"I\'ll expect a $ome_hiringBonus credit hiring bonus, '
        'and afterwards a salary of $ome_salary credits per month. '
        'Once the initial transfer is complete, I will await my assignment '
        'at your pleasure.\\""\n'
        'SetTextHighlightColors hColor hColor\n'
        'SetTextHighlights $ome_hiringBonus $ome_salary\n'
        'AddText "You have $player.creditsStr credits available."\n'
        'SetTextHighlightColors hColor\n'
        'SetTextHighlights $player.creditsStr\n'
        'FireBest HireOptionSet',
        'AddText "\\"我希望能立刻得到 $ome_hiringBonus 星币的签约佣金。'
        '且每月底薪至少是 $ome_salary 星币。在首笔转账完成之后，'
        '我将随时恭候差遣。\\""\n'
        'SetTextHighlightColors hColor hColor\n'
        'SetTextHighlights $ome_hiringBonus $ome_salary\n'
        'AddText "你有 $player.creditsStr 星币。"\n'
        'SetTextHighlightColors hColor\n'
        'SetTextHighlights $player.creditsStr\n'
        'FireBest HireOptionSet',
    ),
    'ome_hireYesSel': (
        'AddText "You cut the comm link after exchanging a few pleasantries."\n'
        'CallEvent $ome_eventRef hireOfficer $id\n'
        'UpdateMemory\n'
        'ShowDefaultVisual\n'
        'EndConversation',
        'AddText "你在寒暄了几句后切断了通讯链接。"\n'
        'CallEvent $ome_eventRef hireOfficer $id\n'
        'UpdateMemory\n'
        'ShowDefaultVisual\n'
        'EndConversation',
    ),
    'gaDHOendingFoundFirst1': (
        'Highlight "Threat"\nSetTextHighlightColors bad\n$sus = true 0',
        'Highlight "威胁"\nSetTextHighlightColors bad\n$sus = true 0',
    ),
}
EXPECTED_HIGHLIGHTS = {
    'gaDHOvisitElekHubSelA2': ['20,000'],
    'gaDHOvisitElekHubSelA2b': ['50,000'],
    'gaDHOvisitElekHubSelA6b': ['200,000'],
    'gaDHOvisitElekHubSelZGRc': ['200,000'],
    'gaDHOvisitElekAltIntroBusiness': ['50,000'],
    'gaDHOvisitElekAltIntroBusiness100k': [],
    'gaDHOvisitElekAltAboutThatPayment': ['50,000'],
}
MIN_BASELINE_RECEIPTS = 14072


def witness() -> tuple[
    Rows,
    list[Approval],
    list[Approval],
    dict[str, dict[str, str]],
]:
    route: Rows = {}
    text_approvals: list[Approval] = []
    script_approvals: list[Approval] = []
    baseline_display: dict[str, dict[str, str]] = {}
    for scope, rid, raw, body, base_disp in read_tsv(
        MANIFEST,
        (
            'scope',
            'id',
            'stock_json',
            'approved_zh_json',
            'baseline_display_json',
        ),
    ):
        row, zh_map, disp = map(json.loads, (raw, body, base_disp))
        require(
            rid not in route
            and scope in ('target', 'route')
            and isinstance(row, dict)
            and row.keys() == (set(CONTROL) | {'text'})
            and all(isinstance(v, str) for v in row.values())
            and isinstance(disp, dict)
            and disp.keys() <= {'script', 'text', 'options'}
            and all(isinstance(v, str) and v != row[k] for k, v in disp.items()),
            f'{rid}: 见证行漂移',
        )
        route[rid] = row
        if disp:
            baseline_display[rid] = disp
        if scope == 'route':
            require(zh_map is None, f'{rid}: 非批准行含旧译')
            continue
        require(
            rid in TARGET_TEXT_VARS
            and isinstance(zh_map, dict)
            and set(zh_map) <= {'text', 'script'}
            and 'text' in zh_map
            and (('script' in zh_map) == (rid in TARGET_SCRIPTS))
            and not (set(zh_map) & set(disp)),
            f'{rid}: 目标字段或已试写标记冲突',
        )
        text_zh = zh_map['text']
        require(isinstance(text_zh, str) and bool(text_zh), f'{rid}: 缺少批准正文')
        text_approvals.append(
            Approval(rule_key(rid, 'text')[2], rid, row['text'], text_zh)
        )
        if 'script' in zh_map:
            script_zh = zh_map['script']
            require(
                isinstance(script_zh, str) and bool(script_zh),
                f'{rid}: 缺少批准脚本',
            )
            script_approvals.append(
                Approval(rule_key(rid, 'script')[2], rid, row['script'], script_zh)
            )

    holds: set[str] = set()
    for key, inv_status, disposition, reason, plan, rc9_j, rc8_j, zh_j in read_tsv(
        HOLDS,
        (
            'key',
            'inventory_status',
            'disposition',
            'reason',
            'followup_plan',
            'rc9_json',
            'rc8_json',
            'rc8_zh_json',
        ),
    ):
        require(
            key not in holds
            and disposition == 'hold'
            and bool(inv_status.strip())
            and bool(reason.strip())
            and bool(plan.strip()),
            f'{key}: 暂挂记录无效',
        )
        for encoded in (rc9_j, rc8_j, zh_j):
            val = json.loads(encoded)
            require(val is None or isinstance(val, str), f'{key}: 暂挂 JSON 值无效')
        holds.add(key)

    require(
        len(route) == 143
        and {a.rule_id for a in text_approvals} == set(TARGET_TEXT_VARS)
        and {a.rule_id for a in script_approvals} == set(TARGET_SCRIPTS)
        and holds == EXPECTED_HOLD_KEYS
        and set(NEIGHBOR_BODY_IDS) <= baseline_display.keys(),
        '见证集合或暂挂台账漂移',
    )
    return route, text_approvals, script_approvals, baseline_display


def check_script_accept(rid: str, en: str, zh: str) -> None:
    en_lines, zh_lines = en.split('\n'), zh.split('\n')
    require(len(en_lines) == len(zh_lines) == 3, f'{rid}: 脚本行数变化')
    m_en, m_zh = (
        ADD_TEXT_SMALL.fullmatch(en_lines[0]),
        ADD_TEXT_SMALL.fullmatch(zh_lines[0]),
    )
    require(
        m_en is not None
        and m_zh is not None
        and m_en['prefix'] == m_zh['prefix']
        and m_en['suffix'] == m_zh['suffix']
        and m_en['label'] != m_zh['label']
        and check_display_markup(m_en['label'], m_zh['label']) is None
        and en_lines[1] == zh_lines[1] == '$global.gaDHO_gotScanPackage = true'
        and en_lines[2] == zh_lines[2] == 'Call $global.gaDHO_ref updateStage',
        f'{rid}: Accept 脚本仅允许修改 AddTextSmall 首个显示参数',
    )


def guard(
    stock: Rows,
    base: Rows,
    old: Rows,
    donor: Rows,
    keys: set[str],
    route: Rows,
    text_approvals: list[Approval],
    script_approvals: list[Approval],
    baseline_display: dict[str, dict[str, str]],
) -> None:
    require(len(stock) == 10627 and list(stock) == list(base), '全表规则 ID 或顺序漂移')
    exceptions: dict[str, tuple[str, str]] = {}
    for trigger, count in BUCKETS.items():
        ordered = [k for k, r in stock.items() if r['trigger'] == trigger]
        require(
            len(ordered) == count
            and ordered == [k for k, r in base.items() if r['trigger'] == trigger],
            f'{trigger}: 桶成员或顺序漂移',
        )
        if trigger.startswith('gaDHOvisitElek'):
            require(set(ordered) <= route.keys(), f'{trigger}: 非见证发布器')
        for rid in ordered:
            a, b = stock[rid], base[rid]
            require(
                a['conditions'] == b['conditions']
                and options_shape(a['options']) == options_shape(b['options']),
                f'{rid}: 匹配分数、谓词或菜单结构漂移',
            )
            if a['script'] != b['script']:
                require(rule_key(rid, 'script')[2] in keys, f'{rid}: 无回执脚本变化')
                if not display_only_script(a['script'], b['script']):
                    exceptions[rid] = (a['script'], b['script'])
    expected_exceptions = read_witness().other_scripts | EXTRA_OPEN_DISPLAY_SCRIPTS
    require(exceptions == expected_exceptions, '已核验的全桶脚本显示差分漂移')

    for rid, expected in route.items():
        require(stock[rid] == (stock[rid] | expected), f'{rid}: 原版见证漂移')
        want_base = stock[rid] | baseline_display.get(rid, {})
        if rid == ELEK_FIRST_RID and rule_key(rid, 'options')[2] in keys:
            want_base = want_base | {'options': ELEK_FIRST_ZH}
        require(base[rid] == want_base, f'{rid}: 参与基底或已试写邻项漂移')
        for field in baseline_display.get(rid, {}):
            require(rule_key(rid, field)[2] in keys, f'{rid}.{field}: 邻项缺少回执')

    for key in EXPECTED_HOLD_KEYS:
        require(key not in keys, f'{key}: 暂挂键在基底已有回执')

    for approval in text_approvals:
        key, rid, en, zh = (
            approval.key,
            approval.rule_id,
            approval.source,
            approval.translation,
        )
        tokens = TARGET_TEXT_VARS[rid]
        if rid == 'gaDHOvisitElekHubSelA2':
            # RC9 edited A2c wording ("That's" -> "That sounds"); text/script match RC8.
            require(
                all(
                    stock[rid][f] == old.get(rid, {}).get(f)
                    for f in ('id', 'trigger', 'conditions', 'script', 'text')
                )
                and options_shape(stock[rid]['options'])
                == options_shape(old[rid]['options']),
                f'{rid}: HubSelA2 非选项字段或选项结构与 RC8 不符',
            )
        else:
            require(stock[rid] == old.get(rid), f'{rid}: RC8 与 RC9 原版行不符')
        require(
            key not in keys
            and base[rid]['text'] == en == stock[rid]['text']
            and donor.get(rid, {}).get('text') == zh,
            f'{rid}: 参与层或旧译正文不符合精确门槛',
        )
        rem_en, rem_zh = en, zh
        for tok in tokens:
            require(
                en.count(tok) == zh.count(tok) == 1,
                f'{rid}: 变量次数不符 {tok}',
            )
            rem_en = rem_en.replace(tok, '')
            rem_zh = rem_zh.replace(tok, '')
        require(
            bool(zh.strip())
            and en != zh
            and '$' not in rem_en
            and '$' not in rem_zh
            and en.count('\n') == zh.count('\n')
            and not check_rule_text(en, zh)
            and len(rule_text_alternatives(en)) == len(rule_text_alternatives(zh)) == 1,
            f'{rid}: 变量、段落或格式校验未通过',
        )

    for approval in script_approvals:
        key, rid, en, zh = (
            approval.key,
            approval.rule_id,
            approval.source,
            approval.translation,
        )
        require(
            key not in keys
            and stock[rid] == old.get(rid)
            and base[rid]['script'] == en == stock[rid]['script']
            and donor.get(rid, {}).get('script') == zh,
            f'{rid}: Accept 脚本基底或旧译不符',
        )
        check_script_accept(rid, en, zh)


def apply_script_approvals(
    raw_before: str,
    raw_stock: str,
    script_approvals: list[Approval],
) -> tuple[str, list[Change]]:
    base_rows = rule_rows(raw_before)
    stock_rows = rule_rows(raw_stock)
    sites = csv_sites(raw_before, RULES, CsvMapItem('csv', RULES, 'id', ['script']))
    edits: list[tuple[Site, str]] = []
    changes: list[Change] = []
    expected = {rid: row.copy() for rid, row in base_rows.items()}
    for approval in script_approvals:
        key, rid = approval.key, approval.rule_id
        require(key == f'rules.csv#{rid}$script', f'{key}: 非 $script 字段')
        site = sites.get(key)
        require(site is not None, f'{key}: 物理脚本字段定位失败')
        if site is None:
            raise AssertionError(f'{key}: 物理脚本字段定位失败')
        require(
            normalize(site.value) == base_rows[rid]['script'] == approval.source
            and stock_rows[rid]['script'] == approval.source,
            f'{key}: 物理脚本字段已改动',
        )
        token = raw_before[site.start : site.end]
        value = rule_csv_token(token, site.value, approval.translation)
        edits.append((site, value))
        changes.append(Change(key, token, value))
        expected[rid]['script'] = approval.translation
    patched = splice(raw_before, edits)
    after_rows = rule_rows(patched)
    require(
        list(after_rows) == list(base_rows) and after_rows == expected,
        '写入脚本改变非批准字段或顺序',
    )
    after_sites = csv_sites(patched, RULES, CsvMapItem('csv', RULES, 'id', ['script']))
    reverse = [(after_sites[c.key], c.before) for c in changes]
    require(splice(patched, reverse) == raw_before, '脚本逆向拼接无法还原')
    return patched, changes


def dispatch(
    stock: Path,
    before: Path,
    structured: Path,
    out: Path,
    route: Rows,
    text_approvals: list[Approval],
    script_approvals: list[Approval],
    tables: tuple[Rows, Rows, Rows],
) -> None:
    core = stock.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    classes = out / 'classes'
    classes.mkdir()
    logging = out / 'log4j.properties'
    logging.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-d',
            str(classes),
            '-cp',
            str(core / '*'),
            str(SHARED_HERE / 'VerifyAddTextSmall.java'),
            str(PROBE),
        ],
        cwd=out,
        check=True,
    )
    traces: list[bytes] = []
    menus_by_label: dict[str, dict[str, list[str]]] = {}
    bodies_by_label: dict[str, dict[str, str]] = {}
    small_by_label: dict[str, dict[str, list[str]]] = {}
    highlights_by_label: dict[str, dict[str, list[dict[str, list[str]]]]] = {}
    target_ids = [a.rule_id for a in text_approvals]
    for label, path, rows in zip(
        ('stock', 'baseline', 'overlay'),
        (stock, before, out / 'overlay' / RULES),
        tables,
        strict=True,
    ):
        root = out / f'input-{label}'
        target = root / RULES
        target.parent.mkdir(parents=True)
        shutil.copyfile(path, target)
        oracle = out / f'expected-{label}.json'
        trace = out / f'trace-{label}.json'
        bodies = out / f'bodies-{label}.json'
        menus = out / f'menus-{label}.json'
        smalls = out / f'small-texts-{label}.json'
        hls = out / f'highlights-{label}.json'
        write_json(
            oracle,
            {
                'rows': {rid: rows[rid]['text'] for rid in route},
                'targets': target_ids,
                'neighbors': list(NEIGHBOR_BODY_IDS),
                'buckets': BUCKETS,
            },
        )
        jars = [] if label == 'stock' else [structured / j for j in JARS]
        log_path = out / f'dispatch-{label}.log'
        with log_path.open('wb') as log:
            result = subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={logging.as_uri()}',
                    f'-Djava.library.path={core / "native/windows"}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    os.pathsep.join(map(str, [classes, *jars, core / '*'])),
                    PROBE.stem,
                    str(root),
                    str(oracle),
                    str(trace),
                    str(bodies),
                    str(menus),
                    str(smalls),
                    str(hls),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-25:]))
        traces.append(trace.read_bytes())
        bodies_by_label[label] = json.loads(bodies.read_bytes())
        menus_by_label[label] = json.loads(menus.read_bytes())
        small_by_label[label] = json.loads(smalls.read_bytes())
        highlights_by_label[label] = json.loads(hls.read_bytes())

    require(
        traces[0] == traces[1] == traces[2],
        '实际菜单、获胜规则、阶段推进或声望/资金轨迹不一致',
    )
    require(
        menus_by_label['baseline'] == menus_by_label['overlay'],
        'Elek 对话菜单文案相对基底发生漂移',
    )

    for label, rows in zip(('stock', 'baseline', 'overlay'), tables, strict=True):
        actual = bodies_by_label[label]
        for rid in target_ids:
            hits = [k for k in actual if k.startswith(rid + '@')]
            require(bool(hits), f'{label}: 目标 {rid} 未命中')
            for body_key in hits:
                fleet_size = (
                    1 if ('_ship_' in body_key or '@hub_c2b_a2a_' in body_key) else 2
                )
                ship_or_fleet = 'ship' if fleet_size == 1 else 'fleet'
                expected_body = (
                    rows[rid]['text'].strip().replace('$shipOrFleet', ship_or_fleet)
                )
                require(
                    actual[body_key].strip() == expected_body,
                    f'{label}: {body_key} 实际正文或变量代入漂移',
                )
        for rid, expected_spans in EXPECTED_HIGHLIGHTS.items():
            hl_entries = [
                v
                for k, v in highlights_by_label[label].items()
                if k.endswith(
                    '@'
                    + {
                        'gaDHOvisitElekHubSelA2': 'sel_a2',
                        'gaDHOvisitElekHubSelA2b': 'sel_a2b',
                        'gaDHOvisitElekHubSelA6b': 'sel_a6b',
                        'gaDHOvisitElekHubSelZGRc': 'zgr',
                        'gaDHOvisitElekAltIntroBusiness': 'alt_biz',
                        'gaDHOvisitElekAltIntroBusiness100k': 'alt_biz100',
                        'gaDHOvisitElekAltAboutThatPayment': 'alt_about_pay',
                    }[rid]
                )
            ]
            # Filter specifically for HubSelZGRc scenario when checking zgr
            if rid == 'gaDHOvisitElekHubSelZGRc':
                hl_entries = [highlights_by_label[label]['hub_zgrc@zgr']]
            require(len(hl_entries) >= 1, f'{label}: 缺少高亮记录 {rid}')
            for entry in hl_entries:
                require(
                    any(item['spans'] == expected_spans for item in entry),
                    f'{label}: {rid} 高亮跨度不符: {entry} != {expected_spans}',
                )

    # Verify AddTextSmall in Accept & AgainAccept across baseline vs overlay
    for scene_key, rid in (
        ('visit_accept_fleet@accept', 'gaDHOvisitElekAccept'),
        ('again_accept_ship@again_accept', 'gaDHOvisitElekAgainAccept'),
    ):
        base_small = small_by_label['baseline'][scene_key]
        over_small = small_by_label['overlay'][scene_key]
        zh_label = ADD_TEXT_SMALL.fullmatch(
            next(a.translation for a in script_approvals if a.rule_id == rid).split(
                '\n'
            )[0]
        )
        en_label = ADD_TEXT_SMALL.fullmatch(
            next(a.source for a in script_approvals if a.rule_id == rid).split('\n')[0]
        )
        if zh_label is None or en_label is None:
            raise AssertionError(f'{rid}: AddTextSmall 解析失败')
        require(
            len(base_small) == 1 and len(over_small) == 1,
            f'{rid}: AddTextSmall 数量不符',
        )
        b_text, b_col = base_small[0].split('|color=', 1)
        o_text, o_col = over_small[0].split('|color=', 1)
        require(
            b_text == en_label['label']
            and o_text == zh_label['label']
            and b_col == o_col,
            f'{rid}: AddTextSmall 原/译文本或颜色变化 ({base_small} -> {over_small})',
        )

    for body_key, val in bodies_by_label['baseline'].items():
        rid = body_key.split('@', 1)[0]
        if rid in NEIGHBOR_BODY_IDS:
            require(
                bodies_by_label['overlay'].get(body_key) == val,
                f'已试写邻项正文漂移: {body_key}',
            )


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        p.resolve() for p in (baseline, stock, structured, out)
    )
    temp = Path(gettempdir()).resolve()
    core = stock.parents[2]
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and out.parent.is_dir()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, structured)),
        '输出须为仓库和输入之外的全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES
        and stock.is_file()
        and PROBE.is_file()
        and HOLDS.is_file()
        and all((structured / j).is_file() for j in JARS),
        '缺少原版、探针、暂挂台账或四 Jar 输入',
    )
    route, text_approvals, script_approvals, baseline_display = witness()
    before = baseline / 'overlay' / RULES
    raw_stock, raw_base = map(read_rules_file, (stock, before))
    stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
    old, donor = (
        rule_rows(read_rules_file(ROOT / p / RULES))
        for p in ('original', 'localization')
    )

    def check(s: str, b: str, keys: set[str]) -> dict[str, object]:
        require((s, b) == (raw_stock, raw_base), '读取时原版或基底改变')
        guard(
            stock_rows,
            base_rows,
            old,
            donor,
            keys,
            route,
            text_approvals,
            script_approvals,
            baseline_display,
        )
        verify_rule_receipts(
            stock_rows, base_rows, {('csv', RULES, key) for key in keys}
        )
        return {}

    with TemporaryDirectory(
        prefix='gadho-visit-elek-stage-', dir=out.parent
    ) as scratch:
        stage = Path(scratch) / 'layer'
        text_count, total_after_text = write_layer(
            baseline, stock, stage, text_approvals, check, structured_jars=structured
        )
        require(
            text_count == 29 and total_after_text - text_count >= MIN_BASELINE_RECEIPTS,
            f'基底须至少包含 {MIN_BASELINE_RECEIPTS} 条回执',
        )
        raw_after_text = read_rules_file(stage / 'overlay' / RULES)
        patched_all, script_changes = apply_script_approvals(
            raw_after_text, raw_stock, script_approvals
        )
        (stage / 'overlay' / RULES).write_bytes(
            patched_all.encode('utf-8', 'surrogateescape')
        )
        # Re-verify full 31-field native readback (29 $text + 2 $script).
        manifest_all = Path(scratch) / 'approved-fields.tsv'
        manifest_lines = [f'{a.rule_id}\ttext' for a in text_approvals] + [
            f'{a.rule_id}\tscript' for a in script_approvals
        ]
        manifest_all.write_text(
            '\n'.join(manifest_lines) + '\n', encoding='utf-8', newline='\n'
        )
        native_log = verify_readback(
            core, before, stage / 'overlay' / RULES, manifest_all, structured
        )
        (stage / 'native-readback.log').write_text(native_log, encoding='utf-8')
        print(native_log.strip())

        # Merge script receipts into result.json, changes.json, verified-mapped.json
        base_files = files_in(baseline / 'overlay')
        after_files = files_in(stage / 'overlay')
        require(
            base_files.keys() == after_files.keys()
            and {
                k
                for k, p in base_files.items()
                if p.read_bytes() != after_files[k].read_bytes()
            }
            == {RULES},
            '输出文件集改变，或有非 rules.csv 字节差异',
        )
        prev_ledger = read_ledger(
            baseline, base_files, {a.key for a in text_approvals + script_approvals}
        )
        text_changes = json.loads((stage / 'changes.json').read_text(encoding='utf-8'))[
            'writes'
        ]
        all_writes = text_changes + [asdict(c) for c in script_changes]
        delta = [['csv', RULES, w['key'], 'verified_write'] for w in all_writes]
        write_json(stage / 'result.json', delta)
        write_json(
            stage / 'changes.json',
            dict(baseline=str(baseline), stock=str(stock), writes=all_writes),
        )
        write_json(stage / 'verified-mapped.json', prev_ledger + delta)

        # Idempotency check on $text + $script
        raw_after = read_rules_file(stage / 'overlay' / RULES)
        again, changes, already = apply_batch(
            raw_after, raw_stock, text_approvals, column='text'
        )
        require(
            again == raw_after and not changes and len(already) == text_count,
            '二次拼接正文漂移',
        )
        after = rule_rows(raw_after)
        approved_text = {a.rule_id: a.translation for a in text_approvals}
        approved_script = {a.rule_id: a.translation for a in script_approvals}
        require(
            list(after) == list(base_rows)
            and all(
                after[rid]
                == (
                    row
                    | ({'text': approved_text[rid]} if rid in approved_text else {})
                    | (
                        {'script': approved_script[rid]}
                        if rid in approved_script
                        else {}
                    )
                )
                for rid, row in base_rows.items()
            ),
            '试写改变非批准单元格',
        )
        dispatch(
            stock,
            before,
            structured,
            stage,
            route,
            text_approvals,
            script_approvals,
            (stock_rows, base_rows, after),
        )
        stage.rename(out)
    return len(all_writes), len(prev_ledger) + len(all_writes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        count, total = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(f'PASS {total - count} + {count} = {total}; 673 unchanged data files')


if __name__ == '__main__':
    main()
