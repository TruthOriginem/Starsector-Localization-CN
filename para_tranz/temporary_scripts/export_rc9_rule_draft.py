"""Combine RC9 drafts and separate the review of unchanged originals."""

import argparse
import json
import re
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts import rc9_rule_coverage as coverage
from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    REPO,
    RULES,
    _require,
    export,
    read_rules_file,
    rule_rows,
)
from para_tranz.temporary_scripts.rc9_imoinu_new_terms.export import export_imoinu_terms
from para_tranz.temporary_scripts.rc9_revised_text_terms.export import review_note
from para_tranz.temporary_scripts.rc9_revised_text_terms.manifest import (
    RETRANSLATE_ITEMS,
    validate_manifest,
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

RECHECK = {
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


APOSTROPHE_BYTES = {7351: 1, 7423: 2, 7464: 2, 7557: 1}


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
        if script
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
        and previous['stage'] == (5 if index in (4841, 7717, 8476) else 1)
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
        len(sites) == 926 and list(map(len, groups)) == [561, 117, 19, 53, 176],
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


def check_disjoint(entries: list[String], receipts: set[str]) -> None:
    keys = {entry.key for entry in entries}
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
