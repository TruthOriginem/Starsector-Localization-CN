"""Manifest, source/control/token guards, and audit for B1 8 cells."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
import zipfile
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    known_closures,
    read_inventory,
    reconcile,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
    repair_person_token_case,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)

Key = tuple[str, str, str]

EXACT_APPROVED = 'exact_approved'
PERSON_CASE_REPAIRED = 'person_case_repaired'
HELD = 'held'

HIGHLIGHT_COMMANDS = ('Highlight', 'SetTextHighlights', 'SetTextHighlightColors')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')


@dataclass(frozen=True)
class CellSpec:
    index: int
    rule_id: str
    disposition: str
    subcat: str
    non_utf8_bytes: tuple[tuple[str, int], ...]
    reason: str

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$text'

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


SPECS: tuple[CellSpec, ...] = (
    CellSpec(
        index=4976,
        rule_id='gaRequestMeeting',
        disposition=EXACT_APPROVED,
        subcat='text_pass_guard_simple_script',
        non_utf8_bytes=(('\udc92', 1),),
        reason=(
            'RC8 与 RC9 全字段同源（含 1 处 0x92）；'
            'Call $global.gaIntro_ref updateStage '
            '仅更新阶段，无文本或高亮副作用；'
            '"come back in-" 截断衔接在立即召见语境下合理，'
            '原样复用 RC8 旧译。'
        ),
    ),
    CellSpec(
        index=7404,
        rule_id='asebAskedForWorkBairdTalk',
        disposition=EXACT_APPROVED,
        subcat='text_pass_guard_simple_script',
        non_utf8_bytes=(('\udc92', 1),),
        reason=(
            'RC8 与 RC9 全字段同源（含 1 处 0x92）；'
            'BeginMission gaTTB 仅初始化任务实例，'
            '无对话文本或高亮副作用；语义忠实且无变量或标记问题，'
            '原样复用 RC8 旧译。'
        ),
    ),
    CellSpec(
        index=7420,
        rule_id='gaDataMissionTextRemnants2',
        disposition=EXACT_APPROVED,
        subcat='text_pass_guard_simple_script',
        non_utf8_bytes=(('\udc92', 1),),
        reason=(
            'RC8 与 RC9 全字段同源（含 1 处 0x92）；'
            'Call $global.gaData_ref showMap 仅调用星图标记，无文本或高亮副作用；'
            '$personLastName 与 $heOrShe 拼写及计数精确匹配，'
            '原样复用 RC8 旧译。'
        ),
    ),
    CellSpec(
        index=7444,
        rule_id='gaDataPirateConvAfterGotData',
        disposition=EXACT_APPROVED,
        subcat='text_pass_guard_simple_script',
        non_utf8_bytes=(('\udc92', 1),),
        reason=(
            'RC8 与 RC9 全字段同源（含 1 处 0x92）；$transmitNoun 与 SetStoryOption '
            '仅作用于选项确认，无正文或高亮副作用；语义忠实，原样复用 RC8 旧译。'
        ),
    ),
    CellSpec(
        index=7447,
        rule_id='gaDataGiveCoordsSel',
        disposition=EXACT_APPROVED,
        subcat='text_pass_guard_simple_script',
        non_utf8_bytes=(('\udc92', 2),),
        reason=(
            'RC8 与 RC9 全字段同源（含 2 处 0x92）；'
            'Call updateStage 与 MakeOtherFleet* 仅改阶段和舰队指派，'
            '无正文或高亮副作用；语义忠实，原样复用 RC8 旧译。'
        ),
    ),
    CellSpec(
        index=7569,
        rule_id='gaCOPatherOpenComm',
        disposition=EXACT_APPROVED,
        subcat='text_pass_guard_simple_script',
        non_utf8_bytes=(('\udc94', 1),),
        reason=(
            'RC8 与 RC9 全字段同源（含 1 处 0x94）；'
            'Call $global.gaCO_ref updateData 与 SetStoryOption '
            '不改正文也不设高亮；$HeOrShe 与 $heOrShe 拼写及计数精确匹配，'
            '原样复用 RC8 旧译。'
        ),
    ),
    CellSpec(
        index=7930,
        rule_id='pwi2Bluff',
        disposition=PERSON_CASE_REPAIRED,
        subcat='text_person_case_narrow_script',
        non_utf8_bytes=(('\udc93', 1),),
        reason=(
            'RC8 与 RC9 全字段同源（含 1 处 0x93），脚本为空且无高亮；'
            '仅第 2 段 $HeOrShe 大小写偏离原文 $heOrShe，'
            '通过既有窄规则 repair_person_token_case 唯一对齐为 $heOrShe'
            '（不改其余散文），保留 $BrotherOrSister 与 $heOrShe 双变量。'
        ),
    ),
    CellSpec(
        index=10166,
        rule_id='ZGRstartPitch7',
        disposition=HELD,
        subcat='text_pass_guard_simple_script',
        non_utf8_bytes=(),
        reason=(
            'RC9 正文同源且新增脚本仅设 '
            '$global.gaDHO_zgrHintedButDidNotNameThreat = true；'
            '但 RC8 旧译将 "Early Domain"（人之领早期）误译为 '
            '"早于 人之领 时期"，颠倒时代设定，不合格，不复用，'
            '保留 pending 并维持 RC9 原文与脚本不变。'
        ),
    ),
)

APPROVED_SPECS: tuple[CellSpec, ...] = tuple(s for s in SPECS if s.disposition != HELD)
HELD_SPECS: tuple[CellSpec, ...] = tuple(s for s in SPECS if s.disposition == HELD)
TARGET_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in APPROVED_SPECS)
HELD_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in HELD_SPECS)
ALL_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in SPECS)
EXPECTED_SITES: tuple[tuple[str, str], ...] = tuple(
    (s.rule_id, 'text') for s in APPROVED_SPECS
)

# Exact RC9 stock controls for the 8 target rules and their immediate context rules.
RULE_CONTROLS: dict[str, dict[str, str]] = {
    'gaRequestMeeting': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaRequestMeeting',
        'script': (
            '$player.metBaird = true\n'
            '$market.gaIntro_completed = true\n'
            'Call $global.gaIntro_ref updateStage'
        ),
    },
    'asebAskedForWorkBairdTalk': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == mh_open\n'
            '$id == sebestyen score:1000\n'
            '$global.asebSayBairdWantsToTalk score:1000\n'
            '!$gaTTB_askedAlready'
        ),
        'script': (
            '$gaTTB_askedAlready = true\n'
            '$global.bairdWillTalk = true\n'
            'BeginMission gaTTB'
        ),
    },
    'gaDataMissionTextRemnants2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaData_remCont',
        'script': 'Call $global.gaData_ref showMap "Target: $gaData_planetName"',
    },
    'gaDataPirateConvAfterGotData': {
        'trigger': 'GADataPirateConvStart',
        'conditions': '$global.gaData_gotData',
        'script': (
            '$transmitNoun = "this data" 0\n'
            'SetStoryOption gaData_bluff 1 gaData_bluff general '
            '"Bluffed pirates into giving you supplies and fuel"'
        ),
    },
    'gaDataGiveCoordsSel': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaData_transmitCoords',
        'script': (
            '$global.gaData_gaveCoordsToPirates = true\n'
            'Call $global.gaData_ref updateStage\n'
            'MakeOtherFleetNonHostile gaData true\n'
            'MakeOtherFleetDoThing $gaData_planetId 2 '
            '"retrieving data from the ruins" true\n'
            'MakeOtherFleetGoAway false'
        ),
    },
    'gaCOPatherOpenComm': {
        'trigger': 'OpenCommLink',
        'conditions': (
            '$entity.gaCO_patherMissionInProgress score:1000\n'
            '!$entity.ignorePlayerCommRequests\n'
            'Call $global.gaCO_ref updateData'
        ),
        'script': (
            '$entity.ignorePlayerCommRequests = true\n'
            'SetStoryOption gaCO_convince 1 gaCO_convince general '
            '"Convinced Pather captain you were one of them"'
        ),
    },
    'pwi2Bluff': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == pwi2_bluff',
        'script': '',
    },
    'ZGRstartPitch7': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == zgr_makePitch7',
        'script': '$global.gaDHO_zgrHintedButDidNotNameThreat = true',
    },
}

WITNESS_NEIGHBOR_CONTROLS: dict[str, dict[str, str]] = {
    'gaAddOptionMeetProvost': {
        'trigger': 'PopulateOptions',
        'conditions': '$id == station_galatia_academy\n!$player.metBaird',
        'script': '',
    },
    'gaRequestMeeting1': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaRequestMeeting1',
        'script': '',
    },
    'asebAskedForWorkBairdTalk2': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == mh_open\n'
            '$id == sebestyen score:1000\n'
            '$global.asebSayBairdWantsToTalk score:1000\n'
            '$gaTTB_askedAlready'
        ),
        'script': '$global.bairdWillTalk = true',
    },
    'asebHowAboutAMission': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaTTB_howAbout',
        'script': '',
    },
    'gaDataMissionTextRemnants': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaData_start\n$gaData_variation == REMNANTS',
        'script': '$missionId = gaData\nSetTextHighlights $gaData_dist $gaData_reward',
    },
    'gaDataPirateConvBeforeGotData': {
        'trigger': 'GADataPirateConvStart',
        'conditions': '!$global.gaData_gotData',
        'script': (
            '$transmitNoun = "these coordinates" 0\n'
            'SetStoryOption gaData_bluff 1 gaData_bluff general '
            '"Bluffed pirates into giving you supplies and fuel"'
        ),
    },
    'gaDataGiveCoordsSelAngry': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaDataCutCommAngry',
        'script': '$option = cutCommLink 0\nFireBest DialogOptionSelected',
    },
    'gaCOPatherReject': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaCO_reject',
        'script': '',
    },
    'gaCOPatherConvince1': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaCO_convince',
        'script': '',
    },
    'pwi2OpenComm': {
        'trigger': 'OpenCommLink',
        'conditions': (
            '$entity.pwi2_wantsItem score:1000\n!$entity.ignorePlayerCommRequests'
        ),
        'script': (
            '$entity.ignorePlayerCommRequests = true\n'
            'SetStoryOption pwi2_bluff general '
            '"Bluffed Pather to keep $entity.pwi2_item"'
        ),
    },
    'pwi2Bluff1': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == pwi2_bluff1',
        'script': (
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetGoAway true\n'
            'AdjustRep $personFaction.id COOPERATIVE 5'
        ),
    },
    'ZGRstartPitch6a': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == zgr_makePitch6a',
        'script': '$option = zgr_makePitch7 0\nFireBest DialogOptionSelected',
    },
    'ZGRstartPitch8': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == zgr_makePitch8',
        'script': 'FireAll ZGRstartPitch8opts',
    },
    'ArroyoAskAboutZGR4noOMKI': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == arroyo_askAboutZGR4\n'
            '$global.gaDHO_zgrHintedButDidNotNameThreat\n'
            '!$global.foundOneslaught'
        ),
        'script': '$player.askedArroyoAboutZGR = true',
    },
}

REQUIRED_MISSIONS = ('gaIntro', 'gaTTB', 'gaData', 'gaCO')
REQUIRED_JAR_CLASSES = (
    'com/fs/starfarer/api/impl/campaign/CoreRuleTokenReplacementGeneratorImpl.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GAIntro.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GATalkToBaird.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GADataFromRuins.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GACelestialObject.class',
    'com/fs/starfarer/api/impl/campaign/missions/hub/BaseHubMission.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/BeginMission.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/Call.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/CallEvent.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/MakeOtherFleetDoThing.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/MakeOtherFleetGoAway.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/MakeOtherFleetNonHostile.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/SetStoryOption.class',
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def _check_non_utf8_bytes(spec: CellSpec, raw_text: str) -> None:
    counts = Counter(NON_UTF8_ESCAPE_RE.findall(raw_text))
    expected = Counter(dict(spec.non_utf8_bytes))
    require(
        counts == expected,
        f'{spec.rule_id}: 物理非 UTF-8 字节计数偏离预期 '
        f'{dict(expected)} vs {dict(counts)}',
    )


def _has_highlight_command(script: str) -> bool:
    for raw in script.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.split()[0] in HIGHLIGHT_COMMANDS:
            return True
    return False


def _normalize_inventory_source(raw: str) -> str:
    """Match CsvFile's pre-CSV replace_weird_chars + DictReader quote decoding."""
    return normalize(
        raw.replace('\udc92', "'")
        .replace('\udc91', "'")
        .replace('\udc93', '"')
        .replace('\udc94', '"')
    )


def compute_translation(
    spec: CellSpec,
    stock_text: str,
    loc_text: str,
    stock_script: str,
) -> str:
    """Validate and derive the exact approved translation without relaxing guards."""
    require(
        spec.disposition != HELD,
        f'{spec.rule_id}: 留审项不得生成写入译文（{spec.reason}）',
    )
    normalized_source = _normalize_inventory_source(stock_text)
    if spec.disposition == EXACT_APPROVED:
        err = check_rule_text(normalized_source, loc_text)
        require(err is None, f'{spec.rule_id}: 严格正文守卫未通过：{err}')
        require(
            not NON_UTF8_ESCAPE_RE.search(loc_text),
            f'{spec.rule_id}: 旧译含非法非 UTF-8 字节',
        )
        require(loc_text != normalized_source, f'{spec.rule_id}: 译文不能与原文相同')
        return loc_text

    if spec.disposition == PERSON_CASE_REPAIRED:
        err_before = check_rule_text(normalized_source, loc_text)
        require(
            err_before == '变量拼写或次数不同',
            f'{spec.rule_id}: 称谓大小写修复仅允许用于变量拼写/次数不匹配，'
            f'实际：{err_before}',
        )
        repaired = repair_person_token_case(normalized_source, loc_text, stock_script)
        require(
            repaired is not None,
            f'{spec.rule_id}: repair_person_token_case 拒绝修复（非窄脚本或存在歧义）',
        )
        assert repaired is not None
        err_after = check_rule_text(normalized_source, repaired)
        require(
            err_after is None, f'{spec.rule_id}: 修复后仍未通过正文守卫：{err_after}'
        )
        require(
            not NON_UTF8_ESCAPE_RE.search(repaired),
            f'{spec.rule_id}: 修复后译文含非法非 UTF-8 字节',
        )
        return repaired

    raise ReviewRequired(f'{spec.rule_id}: 未知处置 {spec.disposition}')


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> None:
    """Verify RC8 original/localization and RC9 stock controls, scripts, and bytes."""
    for spec in SPECS:
        rid = spec.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'{rid}: 缺少 RC8 原文、RC8 旧译或 RC9 原版行',
        )
        orig_row = original[rid]
        loc_row = localization[rid]
        stock_row = stock[rid]

        expected_ctrl = RULE_CONTROLS[rid]
        for field, expected_val in expected_ctrl.items():
            require(
                stock_row.get(field) == expected_val,
                f'RC9 原版 {rid}.{field} 控制偏离预期见证',
            )
            require(
                not _has_highlight_command(stock_row.get('script', '')),
                f'{rid}.script 不得含正文高亮命令',
            )
        for field in ('trigger', 'conditions', 'options', 'notes'):
            require(
                orig_row.get(field) == stock_row.get(field),
                f'{rid}.{field} 在 RC8 与 RC9 原版间发生变化',
            )
        if rid == 'ZGRstartPitch7':
            require(
                orig_row.get('script') == '' and loc_row.get('script') == '',
                'ZGRstartPitch7 RC8 脚本应为空',
            )
            require(
                'Early Domain' in stock_row.get('text', '')
                and '早于 人之领 时期' in loc_row.get('text', ''),
                'ZGRstartPitch7 误译见证偏离预期',
            )
        else:
            require(
                orig_row.get('script') == stock_row.get('script'),
                f'{rid}.script 在 RC8 与 RC9 原版间发生变化',
            )

        require(
            orig_row.get('text') == stock_row.get('text'),
            f'{rid}.text 在 RC8 与 RC9 原版间发生变化',
        )
        _check_non_utf8_bytes(spec, stock_row.get('text', ''))
        require(
            orig_row.get('trigger') == loc_row.get('trigger')
            and orig_row.get('conditions') == loc_row.get('conditions'),
            f'{rid}: RC8 旧译行触发器或条件与原文不一致',
        )

    for rid, expected_ctrl in WITNESS_NEIGHBOR_CONTROLS.items():
        row = stock.get(rid)
        require(row is not None, f'RC9 原版缺少控制见证规则：{rid}')
        assert row is not None
        for field, expected_val in expected_ctrl.items():
            require(
                row.get(field) == expected_val,
                f'RC9 原版控制见证 {rid}.{field} 与预期不符',
            )

    if core_dir is not None:
        missions_csv = core_dir / 'data/campaign/person_missions.csv'
        if missions_csv.is_file():
            raw_missions = missions_csv.read_text(encoding='utf-8-sig')
            present_missions = {
                row[0]
                for row in csv.reader(raw_missions.splitlines())
                if row and not row[0].startswith('#')
            }
            for mission_id in REQUIRED_MISSIONS:
                require(
                    mission_id in present_missions,
                    f'RC9 person_missions.csv 缺少任务定义：{mission_id}',
                )
        api_jar = core_dir / 'starfarer.api.jar'
        if api_jar.is_file():
            with zipfile.ZipFile(api_jar, 'r') as zf:
                names = set(zf.namelist())
                for cls in REQUIRED_JAR_CLASSES:
                    require(cls in names, f'RC9 starfarer.api.jar 缺少类：{cls}')


def approvals(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> list[Approval]:
    """Verify legacy/stock witnesses and build the 7 approved Approval records."""
    verify_legacy_sources(original, localization, stock, core_dir=core_dir)
    items: list[Approval] = []
    for spec in APPROVED_SPECS:
        stock_row = stock[spec.rule_id]
        loc_row = localization[spec.rule_id]
        translation = compute_translation(
            spec,
            stock_row['text'],
            loc_row['text'],
            stock_row['script'],
        )
        items.append(
            Approval(
                key=spec.key_str,
                rule_id=spec.rule_id,
                source=stock_row['text'],
                translation=translation,
            )
        )
    return items


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    original: Mapping[str, Mapping[str, str]] | None = None,
    localization: Mapping[str, Mapping[str, str]] | None = None,
    base_overlay: Mapping[str, Mapping[str, str]] | None = None,
) -> None:
    """Verify all 8 inventory records, held ZGRstartPitch7, and 7-cell exactness."""
    ordered_keys = list(inventory)
    for spec in SPECS:
        key = spec.canonical_key
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} 与预期键 {spec.key_str} 不符',
        )
        entry = inventory.get(key)
        require(
            entry is not None and entry.status == 'same_key_same_source_candidate',
            f'#{spec.index} {spec.key_str}: '
            '盘点记录缺失或状态非 same_key_same_source_candidate',
        )
        assert entry is not None
        stock_row = stock.get(spec.rule_id)
        require(stock_row is not None, f'RC9 原版缺少规则：{spec.rule_id}')
        assert stock_row is not None
        expected_source = _normalize_inventory_source(stock_row['text'])
        require(
            normalize(entry.source) == expected_source
            and normalize(entry.target or '') == expected_source,
            f'#{spec.index} {spec.key_str}: 盘点原文或目标与 RC9 原版规范化正文不符',
        )
        if original is not None:
            require(
                original.get(spec.rule_id, {}).get('text') == stock_row['text'],
                f'#{spec.index} {spec.key_str}: RC8、RC9 原始正文不一致',
            )
        if localization is not None:
            loc_row = localization.get(spec.rule_id)
            require(loc_row is not None, f'RC8 旧译缺少规则：{spec.rule_id}')
            assert loc_row is not None
            require(
                normalize(entry.translation) == normalize(loc_row['text']),
                f'#{spec.index} {spec.key_str}: 盘点旧译与 localization/ 不符',
            )

    # #10166 ZGRstartPitch7 must NEVER be written or receipted.
    for spec in HELD_SPECS:
        key = spec.canonical_key
        require(
            key not in receipts,
            f'#{spec.index} {spec.key_str} 不得写入回执：{spec.reason}',
        )
        s_row = stock[spec.rule_id]
        o_row = overlay.get(spec.rule_id)
        require(o_row is not None, f'覆盖层缺少留审规则：{spec.rule_id}')
        assert o_row is not None
        require(
            o_row.get('text') == s_row.get('text')
            and o_row.get('script') == s_row.get('script')
            and o_row.get('trigger') == s_row.get('trigger')
            and o_row.get('conditions') == s_row.get('conditions'),
            f'{spec.rule_id}: 留审规则正文或控制字段必须保持 RC9 原版不变',
        )

    present = set(TARGET_KEYS) & receipts
    require(
        len(present) in (0, len(TARGET_KEYS)),
        f'7 格已核定正文回执必须同时存在或同时留空，实际：{sorted(present)}',
    )

    # Three control witnesses also have independently reviewed display arguments.
    # Accept only the sealed donor text, with its own receipt and the original control.
    from para_tranz.temporary_scripts.rc9_showmap_titles.guards import load_specs
    from para_tranz.temporary_scripts.rc9_story_option_scripts.guards import (
        load_manifest,
    )

    approved_scripts = {
        item.rule_id: item
        for item in (*load_specs(), *load_manifest().approved)
        if item.index in (7419, 7568, 7927)
    }
    for rid, expected_ctrl in (RULE_CONTROLS | WITNESS_NEIGHBOR_CONTROLS).items():
        for label, rows in (('RC9 原版', stock), ('覆盖层', overlay)):
            row = rows.get(rid)
            require(row is not None, f'{label} 缺少控制见证规则：{rid}')
            assert row is not None
            for field, expected_val in expected_ctrl.items():
                key = ('csv', RULES, f'rules.csv#{rid}$script')
                if (
                    rows is overlay
                    and field == 'script'
                    and rid in approved_scripts
                    and key in receipts
                ):
                    approved = approved_scripts[rid]
                    require(
                        approved.source == expected_val
                        and key in inventory
                        and normalize(inventory[key].translation)
                        == approved.translation,
                        f'{rid}: 同行脚本旧译或控制见证漂移',
                    )
                    expected_val = approved.translation
                require(
                    row.get(field) == expected_val,
                    f'{label} {rid}.{field} 控制发生漂移',
                )

    for spec in APPROVED_SPECS:
        rid = spec.rule_id
        key = spec.canonical_key
        s_row = stock[rid]
        o_row = overlay[rid]
        require(
            o_row.get('notes') == s_row.get('notes'),
            f'{rid}.notes 必须与 RC9 原版一致',
        )
        if key in receipts:
            entry = inventory[key]
            expected_zh = compute_translation(
                spec, s_row['text'], entry.translation, s_row['script']
            )
            require(
                o_row.get('text') == expected_zh,
                f'{rid}.text 覆盖层正文与核准译文不符',
            )
            require(
                Counter(VARIABLE.findall(_normalize_inventory_source(s_row['text'])))
                == Counter(VARIABLE.findall(o_row['text'])),
                f'{rid}.text 变量计数不一致',
            )
        else:
            require(
                o_row.get('text') == s_row.get('text'),
                f'{rid}.text 未持回执但与 RC9 原版不一致',
            )

    if base_overlay is not None:
        require(list(base_overlay) == list(overlay), '基底与覆盖层规则 ID 或顺序不一致')
        diffs = [
            (rid, field)
            for rid, b_row in base_overlay.items()
            for field in b_row
            if b_row[field] != overlay[rid][field]
        ]
        expected_diffs = list(EXPECTED_SITES) if present else []
        require(
            diffs == expected_diffs,
            f'基底到覆盖层仅允许精确目标差量 {expected_diffs}，实际：{diffs}',
        )


def audit_candidate(
    *,
    inventory_path: Path,
    base_dir: Path,
    candidate_dir: Path,
    stock_path: Path,
    output_dir: Path,
    base_audit_dir: Path | None = None,
    original_path: Path | None = None,
    localization_path: Path | None = None,
) -> Path:
    """Reconcile base & candidate against inventory and write audit."""
    output_dir = output_dir.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output_dir != temp
        and output_dir.is_relative_to(temp)
        and not output_dir.exists(),
        '审计输出必须是尚不存在的 TEMP 目录',
    )

    inventory = read_inventory(inventory_path)
    closures = known_closures()

    base_ledger, _ = read_base(base_dir, expected_counts=None)
    base_receipts = {(kind, path, key) for kind, path, key, _ in base_ledger}
    base_res = reconcile(inventory, base_receipts, RELOCATED, closures, EXTENDED)

    cand_ledger, _ = read_base(candidate_dir, expected_counts=None)
    cand_receipts = {(kind, path, key) for kind, path, key, _ in cand_ledger}
    cand_res = reconcile(inventory, cand_receipts, RELOCATED, closures, EXTENDED)

    raw_stock = read_rules_file(stock_path)
    raw_base = read_rules_file(base_dir / 'overlay' / RULES)
    raw_cand = read_rules_file(candidate_dir / 'overlay' / RULES)
    stock = rule_rows(raw_stock)
    base_table = rule_rows(raw_base)
    cand_table = rule_rows(raw_cand)

    orig_table = rule_rows(read_rules_file(original_path)) if original_path else None
    loc_table = (
        rule_rows(read_rules_file(localization_path)) if localization_path else None
    )

    verify_rule_receipts(stock, base_table, base_receipts)
    verify_rule_receipts(stock, cand_table, cand_receipts)
    verify_overlay(
        inventory,
        stock,
        base_table,
        base_receipts,
        original=orig_table,
        localization=loc_table,
    )
    verify_overlay(
        inventory,
        stock,
        cand_table,
        cand_receipts,
        original=orig_table,
        localization=loc_table,
        base_overlay=base_table,
    )

    base_totals = Counter(r.status for r in base_res.values())
    cand_totals = Counter(r.status for r in cand_res.values())
    base_pending = Counter(
        inventory[k].status for k, r in base_res.items() if r.status == 'pending'
    )
    cand_pending = Counter(
        inventory[k].status for k, r in cand_res.items() if r.status == 'pending'
    )

    require(
        len(cand_receipts) == len(base_receipts) + len(APPROVED_SPECS),
        f'写入回执增量应为 +{len(APPROVED_SPECS)}，实际：'
        f'{len(base_receipts)} -> {len(cand_receipts)}',
    )
    require(
        cand_totals['verified_write'] == base_totals['verified_write'] + 7
        and cand_totals['pending'] == base_totals['pending'] - 7
        and cand_totals.keys() == base_totals.keys()
        and all(
            cand_totals[k] == base_totals[k]
            for k in base_totals
            if k not in ('verified_write', 'pending')
        ),
        f'对账处置变化不符合 +7 verified_write / -7 pending：'
        f'{dict(base_totals)} -> {dict(cand_totals)}',
    )
    require(
        cand_pending['same_key_same_source_candidate']
        == base_pending['same_key_same_source_candidate'] - 7
        and cand_pending.keys() == base_pending.keys()
        and all(
            cand_pending[k] == base_pending[k]
            for k in base_pending
            if k != 'same_key_same_source_candidate'
        ),
        f'pending 盘点子类变化不符合 -7 same_key_same_source_candidate：'
        f'{dict(base_pending)} -> {dict(cand_pending)}',
    )

    changed_keys = [k for k in inventory if base_res[k] != cand_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果仅允许更新 7 个已核准键，实际变化：{changed_keys}',
    )
    for key in TARGET_KEYS:
        require(
            base_res[key].status == 'pending'
            and cand_res[key].status == 'verified_write'
            and cand_res[key].target == key
            and cand_res[key].additional_targets == (),
            f'目标键 {key[2]} 对账转换异常',
        )
    for key in HELD_KEYS:
        require(
            base_res[key].status == 'pending' and cand_res[key].status == 'pending',
            f'留审键 {key[2]} 必须保持 pending',
        )

    if base_audit_dir is not None:
        base_summary_path = base_audit_dir / 'summary.json'
        if base_summary_path.is_file():
            expected_base_summary = json.loads(
                base_summary_path.read_text(encoding='utf-8')
            )
            actual_base_summary = {
                'total': len(inventory),
                'write_receipts': len(base_receipts),
                'dispositions': dict(base_totals),
                'pending_inventory_status': dict(base_pending),
            }
            require(
                actual_base_summary == expected_base_summary,
                '基底审计汇总与实际重算不一致：'
                f'{actual_base_summary} vs {expected_base_summary}',
            )

    summary = {
        'total': len(inventory),
        'write_receipts': len(cand_receipts),
        'dispositions': dict(cand_totals),
        'pending_inventory_status': dict(cand_pending),
    }
    dispositions = [
        asdict(inventory[key]) | {'resolution': asdict(result)}
        for key, result in cand_res.items()
    ]
    output_dir.mkdir(parents=True)
    for name, payload in (
        ('summary.json', summary),
        ('mapped-dispositions.json', dispositions),
    ):
        (output_dir / name).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--base-audit', type=Path, default=None)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    try:
        out = audit_candidate(
            inventory_path=args.inventory,
            base_dir=args.base,
            candidate_dir=args.candidate,
            stock_path=args.stock,
            output_dir=args.output,
            base_audit_dir=args.base_audit,
            original_path=repo / 'original' / RULES,
            localization_path=repo / 'localization' / RULES,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()
