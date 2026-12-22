"""Manifest, per-command script guards, and tunable audit hooks for 15 RC9 clues."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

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
from para_tranz.temporary_scripts.rc9_showmap_titles.guards import check_showmap_arg
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_display_markup,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)

Key = tuple[str, str, str]
Disposition = Literal['approved', 'held']
ScriptKind = Literal[
    'addtextsmall_highlight',
    'settooltip',
    'addtextsmall',
    'showmap',
    'addtextsmall_addpopgrowth',
]

CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')
_UNESCAPED_QUOTE_RE = re.compile(r'(?<!\\)"')

_ID_RE = r'[A-Za-z_][A-Za-z_0-9]*'
_ADD_TEXT_SMALL_RE = re.compile(
    r'^(?P<indent>[ \t]*)AddTextSmall[ \t]+"(?P<text>(?:[^"\\]|\\.)*)"'
    r'(?P<color>(?:[ \t]+[A-Za-z_][A-Za-z_0-9]*)?)(?P<post>[ \t]*)\Z'
)
_SET_TEXT_HIGHLIGHTS_RE = re.compile(
    r'^(?P<indent>[ \t]*)SetTextHighlights[ \t]+"(?P<arg>(?:[^"\\]|\\.)*)"'
    r'(?P<post>[ \t]*)\Z'
)
_SET_TOOLTIP_RE = re.compile(
    rf'^(?P<indent>[ \t]*)SetTooltip[ \t]+(?P<opt>{_ID_RE})'
    r'[ \t]+"(?P<text>(?:[^"\\]|\\.)*)"(?P<post>[ \t]*)\Z'
)
_ADD_POP_GROWTH_RE = re.compile(
    r'^(?P<indent>[ \t]*)AddPopGrowth[ \t]+(?P<amt>-?\d+(?:\.\d+)?)'
    r'[ \t]+(?P<days>\d+(?:\.\d+)?)[ \t]+"(?P<desc>(?:[^"\\]|\\.)*)"'
    r'(?P<post>[ \t]*)\Z'
)
_SHOWMAP_LINE_RE = re.compile(
    r'^(?P<prefix>[ \t]*Call[ \t]+(?P<ref>\$[A-Za-z0-9_.]+)[ \t]+showMap[ \t]+")'
    r'(?P<arg>[^"\r\n\\]*)(?P<suffix>"[ \t]*)\Z'
)


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant is violated."""
    if not condition:
        raise ReviewRequired(message)


@dataclass(frozen=True)
class ScriptReuseSpec:
    """Audit record and legacy witness for one changed_source $script clue."""

    index: int
    rule_id: str
    disposition: Disposition
    kind: ScriptKind
    same_row_text_state: str
    terminology_note: str
    highlight_note: str
    dispatch_note: str
    askonia_note: str
    rc8_source_script: str
    rc8_translation_script: str
    rc9_stock_script: str
    proposed_script: str | None
    hold_reason: str = ''

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$script'

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


SPECS: tuple[ScriptReuseSpec, ...] = (
    ScriptReuseSpec(
        index=1246,
        rule_id='ngcMercPicked',
        disposition='approved',
        kind='addtextsmall_highlight',
        same_row_text_state='empty',
        terminology_note='1 级军官（officer=军官，与 ngcPickSecondShip 一致）。',
        highlight_note=(
            'SetTextHighlights "1 级军官" 在 RC9 原生 oO0o 稳定命中 '
            'AddTextSmall "获得一名 1 级军官" 的 [1 级军官]，保留 good 色标。'
        ),
        dispatch_note=(
            'ngcMercStart（AddNewGameChoices, !$extendedMode）压入 ngcMerc；'
            '保留 RC9 末尾控制派发 FireBest NGCSelectDifficulty。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'NGCAddShip hammerhead_Balanced\n'
            'NGCAddShip drover_Starting\n'
            'NGCAddShip centurion_Starting\n'
            'NGCAddShip lasher_CS\n'
            'NGCAddShip dram_Light\n'
            'NGCAddCredits 18000\n'
            '$ngcMercSelected = true\n'
            'AddTextSmall "Acquired level 1 officer" good\n'
            'SetTextHighlights "level 1 officer"\n'
            '$ngcAddOfficer = true\n'
            'FireAll NGCDifficultyOptions'
        ),
        rc8_translation_script=(
            'NGCAddShip hammerhead_Balanced\n'
            'NGCAddShip drover_Starting\n'
            'NGCAddShip centurion_Starting\n'
            'NGCAddShip lasher_CS\n'
            'NGCAddShip dram_Light\n'
            'NGCAddCredits 18000\n'
            '$ngcMercSelected = true\n'
            'AddTextSmall "获得一名 1 级军官" good\n'
            'SetTextHighlights "1 级军官"\n'
            '$ngcAddOfficer = true\n'
            'FireAll NGCDifficultyOptions'
        ),
        rc9_stock_script=(
            'NGCAddShip hammerhead_Balanced\n'
            'NGCAddShip drover_Starting\n'
            'NGCAddShip centurion_Starting\n'
            'NGCAddShip lasher_CS\n'
            'NGCAddShip dram_Light\n'
            'NGCAddCredits 18000\n'
            '$ngcMercSelected = true\n'
            'AddTextSmall "Acquired level 1 officer" good\n'
            'SetTextHighlights "level 1 officer"\n'
            '$ngcAddOfficer = true\n'
            'FireBest NGCSelectDifficulty'
        ),
        proposed_script=(
            'NGCAddShip hammerhead_Balanced\n'
            'NGCAddShip drover_Starting\n'
            'NGCAddShip centurion_Starting\n'
            'NGCAddShip lasher_CS\n'
            'NGCAddShip dram_Light\n'
            'NGCAddCredits 18000\n'
            '$ngcMercSelected = true\n'
            'AddTextSmall "获得一名 1 级军官" good\n'
            'SetTextHighlights "1 级军官"\n'
            '$ngcAddOfficer = true\n'
            'FireBest NGCSelectDifficulty'
        ),
    ),
    ScriptReuseSpec(
        index=1251,
        rule_id='ngcKitePicked',
        disposition='approved',
        kind='addtextsmall_highlight',
        same_row_text_state='empty',
        terminology_note='1 级军官（与 #1246 一致）。',
        highlight_note=(
            'SetTextHighlights "1 级军官" 在 RC9 原生 oO0o 稳定命中 [1 级军官]，'
            '保留 good 色标。'
        ),
        dispatch_note=(
            'ngcPickSecondShip（NGCSecondShipOptions）压入 ngcKite；'
            '保留 RC9 末尾控制派发 FireBest NGCSelectDifficulty。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'NGCAddShip kite_Starting\n'
            'AddTextSmall "Acquired level 1 officer" good\n'
            'SetTextHighlights "level 1 officer"\n'
            '$ngcAddOfficer = true\n'
            'FireAll NGCDifficultyOptions'
        ),
        rc8_translation_script=(
            'NGCAddShip kite_Starting\n'
            'AddTextSmall "获得一名 1 级军官" good\n'
            'SetTextHighlights "1 级军官"\n'
            '$ngcAddOfficer = true\n'
            'FireAll NGCDifficultyOptions'
        ),
        rc9_stock_script=(
            'NGCAddShip kite_Starting\n'
            'AddTextSmall "Acquired level 1 officer" good\n'
            'SetTextHighlights "level 1 officer"\n'
            '$ngcAddOfficer = true\n'
            'FireBest NGCSelectDifficulty'
        ),
        proposed_script=(
            'NGCAddShip kite_Starting\n'
            'AddTextSmall "获得一名 1 级军官" good\n'
            'SetTextHighlights "1 级军官"\n'
            '$ngcAddOfficer = true\n'
            'FireBest NGCSelectDifficulty'
        ),
    ),
    ScriptReuseSpec(
        index=3338,
        rule_id='BFFImmBornBuyerOptHubD',
        disposition='approved',
        kind='settooltip',
        same_row_text_state='empty (options=verified_write)',
        terminology_note=(
            'RC9 将 demarch 规范为 demarchon，RC8 旧译已作“民选统领”'
            '（对齐 gaFCArchonSearchHubOptionPL / BFFImmBornBuyerLeague '
            '等 verified_write）；Menes Yaribay 保持不译。'
        ),
        highlight_note=(
            '无高亮命令；同行 $options 为 bffi_mmBornBuyerLeague（已写回）。'
        ),
        dispatch_note=(
            '由 BFFImmBornBuyerOpt3 / League / OptSelAgain 派发 '
            'FireAll BFFImmBornBuyerOptHub，条件 !$saidBuyerDemarch 不变。'
        ),
        askonia_note='与 Askonia 中 demarchon -> 统领/大统领 译法体系一致。',
        rc8_source_script=(
            'SetTooltip bffi_mmBornBuyerLeague "Menes Yaribay is more likely to trust '
            'the word - and credit - of someone who is technically a fellow demarch '
            'of the Persean League." '
        ),
        rc8_translation_script=(
            'SetTooltip bffi_mmBornBuyerLeague "Menes Yaribay 更可能相信一个 '
            '英仙座联盟 民选统领的话语 —— 以及星币。"'
        ),
        rc9_stock_script=(
            'SetTooltip bffi_mmBornBuyerLeague "Menes Yaribay is more likely to trust '
            'the word - and credit - of someone who is technically a fellow demarchon '
            'of the Persean League." '
        ),
        proposed_script=(
            'SetTooltip bffi_mmBornBuyerLeague "Menes Yaribay 更可能相信一个 '
            '英仙座联盟 民选统领的话语 —— 以及星币。"'
        ),
    ),
    ScriptReuseSpec(
        index=5441,
        rule_id='gaFCFikenhildBioneB2',
        disposition='approved',
        kind='addtextsmall',
        same_row_text_state='verified_write_zh',
        terminology_note=(
            '获得了 Finlay Siyavong 的通讯 ID（与 lppJaspisWrapUp5 / '
            'gaKAArroyoVisit4 / gaFCFikenhildCavinB2 已写回译法一致）。'
        ),
        highlight_note='无文本高亮耦合；保留 AddTextSmall highlight 色标。',
        dispatch_note=(
            'gaFCFikenhildBioneB 压入 gaFC_fikenhildBioneB2；'
            '保留 RC9 新增 MovePersonToMarket siyavong fikenhild true 与重排后置的 '
            'SetPersonHidden siyavong false。'
        ),
        askonia_note=(
            'Askonia 独立表 recheck 中 SD7SPLdecryptionSel2a / '
            'SD7SdecryptionPLreynard2 / SD7SdecryptionPLhorus3 '
            '曾因主表捐赠键尚属 stage:1 且未写回而暂挂；'
            '本批落层后可供 Askonia 后续复核参考，本次不改 askonia/。'
        ),
        rc8_source_script=(
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "Received comms ID for Finlay Siyavong" highlight'
        ),
        rc8_translation_script=(
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight'
        ),
        rc9_stock_script=(
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "Received comms ID for Finlay Siyavong" highlight\n'
            'MovePersonToMarket siyavong fikenhild true\n'
            'SetPersonHidden siyavong false'
        ),
        proposed_script=(
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight\n'
            'MovePersonToMarket siyavong fikenhild true\n'
            'SetPersonHidden siyavong false'
        ),
    ),
    ScriptReuseSpec(
        index=5466,
        rule_id='gaFCFikenhildSiyavongInterruptEnd',
        disposition='approved',
        kind='addtextsmall',
        same_row_text_state='verified_write_zh',
        terminology_note='获得了 Finlay Siyavong 的通讯 ID（同 #5441）。',
        highlight_note='无文本高亮耦合；保留 AddTextSmall highlight 色标。',
        dispatch_note=(
            '由 gaFCFikenhildSiyavongInterruptA/B/C 派发；'
            '保留 ShowPersonVisual、MovePersonToMarket 与 SetPersonHidden 顺序。'
        ),
        askonia_note='同 #5441（Askonia recheck 3 项通讯 ID 同源对照）。',
        rc8_source_script=(
            'ShowPersonVisual false siyavong\n'
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "Received comms ID for Finlay Siyavong" highlight'
        ),
        rc8_translation_script=(
            'ShowPersonVisual false siyavong\n'
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight'
        ),
        rc9_stock_script=(
            'ShowPersonVisual false siyavong\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "Received comms ID for Finlay Siyavong" highlight\n'
            'MovePersonToMarket siyavong fikenhild true\n'
            'SetPersonHidden siyavong false'
        ),
        proposed_script=(
            'ShowPersonVisual false siyavong\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight\n'
            'MovePersonToMarket siyavong fikenhild true\n'
            'SetPersonHidden siyavong false'
        ),
    ),
    ScriptReuseSpec(
        index=5517,
        rule_id='gaFCFikenhildCavinLeave3End',
        disposition='approved',
        kind='addtextsmall',
        same_row_text_state='verified_write_zh',
        terminology_note='获得了 Finlay Siyavong 的通讯 ID（同 #5441）。',
        highlight_note='无文本高亮耦合；保留 AddTextSmall highlight 色标。',
        dispatch_note=(
            '由 gaFCFikenhildCavinLeaveInterruptA..C 派发；'
            '保留 MovePersonToMarket、SetPersonHidden 与 '
            'FireBest DialogOptionSelected。'
        ),
        askonia_note='同 #5441（Askonia recheck 3 项通讯 ID 同源对照）。',
        rc8_source_script=(
            'AddTextSmall "Received comms ID for Finlay Siyavong" highlight\n'
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            '$option = gaFC_fikenhildCavinLeaveEnd 0\n'
            'FireBest DialogOptionSelected'
        ),
        rc8_translation_script=(
            'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight\n'
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            '$option = gaFC_fikenhildCavinLeaveEnd 0\n'
            'FireBest DialogOptionSelected'
        ),
        rc9_stock_script=(
            'AddTextSmall "Received comms ID for Finlay Siyavong" highlight\n'
            'MovePersonToMarket siyavong fikenhild true\n'
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            '$option = gaFC_fikenhildCavinLeaveEnd 0\n'
            'FireBest DialogOptionSelected'
        ),
        proposed_script=(
            'AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight\n'
            'MovePersonToMarket siyavong fikenhild true\n'
            'SetPersonHidden siyavong false\n'
            '$global.gaFC_knowSiyavongContact = true\n'
            '$option = gaFC_fikenhildCavinLeaveEnd 0\n'
            'FireBest DialogOptionSelected'
        ),
    ),
    ScriptReuseSpec(
        index=5666,
        rule_id='gaFCScavengerWait3',
        disposition='approved',
        kind='addtextsmall',
        same_row_text_state='verified_write_zh',
        terminology_note=(
            '原样复用 RC8 旧译“探测到货仓离舰”；注记该词条用“货仓”，与相邻规则 '
            'gaFCScavengerDefeated 等“货舱”存在同音字差异'
            '（不自译修改，交接提示可按需平台统一）。'
        ),
        highlight_note='无文本高亮耦合；保留 AddTextSmall highlight 色标。',
        dispatch_note=(
            'gaFCScavengerWait2 压入 gaFC_scavengerWait3；'
            '完整保留注释行 #Call $global.gaFC_ref updateStage 与 RC9 末行 '
            '$entity.ignorePlayerCommRequests = true （含尾空格）。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'AddTextSmall "Detected ejection of cargo pod" highlight\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            '$global.gaFC_triggerPatherAmbush = true\n'
            '#Call $global.gaFC_ref updateStage\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true'
        ),
        rc8_translation_script=(
            'AddTextSmall "探测到货仓离舰" highlight\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            '$global.gaFC_triggerPatherAmbush = true\n'
            '#Call $global.gaFC_ref updateStage\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true'
        ),
        rc9_stock_script=(
            'AddTextSmall "Detected ejection of cargo pod" highlight\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            '$global.gaFC_triggerPatherAmbush = true\n'
            '#Call $global.gaFC_ref updateStage\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true\n'
            '$entity.ignorePlayerCommRequests = true '
        ),
        proposed_script=(
            'AddTextSmall "探测到货仓离舰" highlight\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            '$global.gaFC_triggerPatherAmbush = true\n'
            '#Call $global.gaFC_ref updateStage\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true\n'
            '$entity.ignorePlayerCommRequests = true '
        ),
    ),
    ScriptReuseSpec(
        index=5675,
        rule_id='gaFCScavengerThreaten2',
        disposition='approved',
        kind='addtextsmall',
        same_row_text_state='verified_write_zh',
        terminology_note=(
            '同 #5666，原样复用“探测到货仓离舰”（注记“货仓”vs 同行正文“货舱”）。'
        ),
        highlight_note='无文本高亮耦合；保留 AddTextSmall highlight 色标。',
        dispatch_note=(
            'gaFCScavengerThreaten1 压入 gaFC_scavengerThreaten2；'
            '保留 AdjustRep* 与 RC9 末行 '
            '$entity.ignorePlayerCommRequests = true （含尾空格）。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'AddTextSmall "Detected ejection of cargo pod" highlight\n'
            'AdjustRepActivePerson INHOSPITABLE -20\n'
            'AdjustRep $faction.id INHOSPITABLE -1\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true'
        ),
        rc8_translation_script=(
            'AddTextSmall "探测到货仓离舰" highlight\n'
            'AdjustRepActivePerson INHOSPITABLE -20\n'
            'AdjustRep $faction.id INHOSPITABLE -1\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true'
        ),
        rc9_stock_script=(
            'AddTextSmall "Detected ejection of cargo pod" highlight\n'
            'AdjustRepActivePerson INHOSPITABLE -20\n'
            'AdjustRep $faction.id INHOSPITABLE -1\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true\n'
            '$entity.ignorePlayerCommRequests = true '
        ),
        proposed_script=(
            'AddTextSmall "探测到货仓离舰" highlight\n'
            'AdjustRepActivePerson INHOSPITABLE -20\n'
            'AdjustRep $faction.id INHOSPITABLE -1\n'
            'Call $global.gaFC_ref dropStolenProbe\n'
            'MakeOtherFleetGoAway true\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetAvoidContact true\n'
            '$gafcProbe_finishedEncounter = true\n'
            '$global.gaFC_scavengerDroppedProbe = true\n'
            '$entity.ignorePlayerCommRequests = true '
        ),
    ),
    ScriptReuseSpec(
        index=8037,
        rule_id='gaTJMissionText4',
        disposition='approved',
        kind='showmap',
        same_row_text_state='pending_en',
        terminology_note=(
            'Target: $gaTJ_planetName -> 目标：$gaTJ_planetName （ParaTranz stage:5，'
            '符合 rc9_showmap_titles 全部 Target: 词条规范）。'
        ),
        highlight_note=(
            '同行 $text 在当前覆盖层仍为 pending 英文（旧译缺句末引号且变量无空格）；'
            'RC9 首行 Highlight $gaTJ_dist 在当前英文 $text 与干净中文译文中'
            '均经原生 oO0o 实测稳定命中，且 showMap 地图标题独立于 $text。'
        ),
        dispatch_note=(
            'gaTJMissionText3 压入 gaTJ_accept；保留首行 Highlight $gaTJ_dist。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=('Call $global.gaTJ_ref showMap "Target: $gaTJ_planetName"'),
        rc8_translation_script=(
            'Call $global.gaTJ_ref showMap "目标：$gaTJ_planetName "'
        ),
        rc9_stock_script=(
            'Highlight $gaTJ_dist\n'
            'Call $global.gaTJ_ref showMap "Target: $gaTJ_planetName"'
        ),
        proposed_script=(
            'Highlight $gaTJ_dist\n'
            'Call $global.gaTJ_ref showMap "目标：$gaTJ_planetName "'
        ),
    ),
    ScriptReuseSpec(
        index=8790,
        rule_id='LOCRPremoveBecauseColony2',
        disposition='approved',
        kind='addtextsmall_addpopgrowth',
        same_row_text_state='verified_write_zh',
        terminology_note=(
            'AddTextSmall "被困海盗已获救"、AddPopGrowth "获救的被困海盗"'
            '（原文含 maroooned 笔误，旧译准确且保留 2 90 数值与 highlight）。'
        ),
        highlight_note='无文本高亮耦合；保留 AddTextSmall highlight 色标。',
        dispatch_note=(
            'LOCRPremoveBecauseColony 压入 locrp_removeBecauseColony2；'
            '保留 RC9 末行控制派发 FireBest MarketPostDock。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'AddTextSmall "Marooned pirates rescued" highlight\n'
            'AddPopGrowth 2 90 "Rescued maroooned pirates"\n'
            '$menuState = main 0\n'
            'FireAll PopulateOptions'
        ),
        rc8_translation_script=(
            'AddTextSmall "被困海盗已获救" highlight\n'
            'AddPopGrowth 2 90 "获救的被困海盗"\n'
            '$menuState = main 0\n'
            'FireAll PopulateOptions'
        ),
        rc9_stock_script=(
            'AddTextSmall "Marooned pirates rescued" highlight\n'
            'AddPopGrowth 2 90 "Rescued maroooned pirates"\n'
            'FireBest MarketPostDock'
        ),
        proposed_script=(
            'AddTextSmall "被困海盗已获救" highlight\n'
            'AddPopGrowth 2 90 "获救的被困海盗"\n'
            'FireBest MarketPostDock'
        ),
    ),
    ScriptReuseSpec(
        index=8904,
        rule_id='LOCRLremoveBecauseColonyA2',
        disposition='approved',
        kind='addtextsmall_addpopgrowth',
        same_row_text_state='verified_write_zh',
        terminology_note=(
            '卢德异端获救 / 被救回的卢德异端（与 LOCRL* 卢德异端译法一致）。'
        ),
        highlight_note=(
            '无文本高亮耦合；保留 AddTextSmall highlight 与 AddPopGrowth 5 90。'
        ),
        dispatch_note=(
            'LOCRLremoveBecauseColonyA 压入 locrl_removeBecauseColonyA；'
            '保留 unset $locr_luddic 与 RC9 FireBest MarketPostDock。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'unset $locr_luddic\n'
            'AddTextSmall "Luddic heretics rescued" highlight\n'
            'AddPopGrowth 5 90 "Rescued Luddic heretics"\n'
            '$menuState = main 0\n'
            'FireAll PopulateOptions'
        ),
        rc8_translation_script=(
            'unset $locr_luddic\n'
            'AddTextSmall "卢德异端获救" highlight\n'
            'AddPopGrowth 5 90 "被救回的卢德异端"\n'
            '$menuState = main 0\n'
            'FireAll PopulateOptions'
        ),
        rc9_stock_script=(
            'unset $locr_luddic\n'
            'AddTextSmall "Luddic heretics rescued" highlight\n'
            'AddPopGrowth 5 90 "Rescued Luddic heretics"\n'
            'FireBest MarketPostDock'
        ),
        proposed_script=(
            'unset $locr_luddic\n'
            'AddTextSmall "卢德异端获救" highlight\n'
            'AddPopGrowth 5 90 "被救回的卢德异端"\n'
            'FireBest MarketPostDock'
        ),
    ),
    ScriptReuseSpec(
        index=8909,
        rule_id='LOCRLremoveBecauseColonyB2',
        disposition='approved',
        kind='addtextsmall_addpopgrowth',
        same_row_text_state='verified_write_zh',
        terminology_note='卢德异端获救 / 被救回的卢德异端（同 #8904）。',
        highlight_note=(
            '无文本高亮耦合；保留 AddTextSmall highlight 与 AddPopGrowth 5 90。'
        ),
        dispatch_note=(
            'LOCRLremoveBecauseColonyB 压入 locrl_removeBecauseColonyB；'
            '保留 unset 两行与 RC9 FireBest MarketPostDock。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'unset $locr_luddic\n'
            'unset $entity.locrl_contacted\n'
            'AddTextSmall "Luddic heretics rescued" highlight\n'
            'AddPopGrowth 5 90 "Rescued Luddic heretics"\n'
            '$menuState = main 0\n'
            'FireAll PopulateOptions'
        ),
        rc8_translation_script=(
            'unset $locr_luddic\n'
            'unset $entity.locrl_contacted\n'
            'AddTextSmall "卢德异端获救" highlight\n'
            'AddPopGrowth 5 90 "被救回的卢德异端"\n'
            '$menuState = main 0\n'
            'FireAll PopulateOptions'
        ),
        rc9_stock_script=(
            'unset $locr_luddic\n'
            'unset $entity.locrl_contacted\n'
            'AddTextSmall "Luddic heretics rescued" highlight\n'
            'AddPopGrowth 5 90 "Rescued Luddic heretics"\n'
            'FireBest MarketPostDock'
        ),
        proposed_script=(
            'unset $locr_luddic\n'
            'unset $entity.locrl_contacted\n'
            'AddTextSmall "卢德异端获救" highlight\n'
            'AddPopGrowth 5 90 "被救回的卢德异端"\n'
            'FireBest MarketPostDock'
        ),
    ),
    ScriptReuseSpec(
        index=9015,
        rule_id='locrlfOfferTextBar2',
        disposition='approved',
        kind='showmap',
        same_row_text_state='pending_en_b7_dirty_brace',
        terminology_note=(
            'Target: $locrlf_systemName -> 目标：$locrlf_systemName'
            '（符合 showMap 规范；RC9 已将含未转义引号缺陷的旧 SetTooltip '
            '迁出至 locrlfOfferTextBar2optA）。'
        ),
        highlight_note=(
            '同行 $text 在当前覆盖层仍为 pending 英文'
            '（B7 因旧译含 "{$locrlf_rewardAmount" 留审）；'
            '原版首行 Highlight $locrlf_rewardAmount 未改且在当前英文 $text '
            '经原生 oO0o 实测稳定命中，showMap 独立于 $text；'
            'B7 审计钩子未锁定本 $script 键。'
        ),
        dispatch_note=(
            'locrlfOfferTextBar 压入 locrlf_startBar2；'
            '保留 Highlight $locrlf_rewardAmount 与 '
            'RC9 FireAll locrlfOfferTextBar2opts。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'Highlight $locrlf_rewardAmount\n'
            'SetTooltip locrlf_offerBarCynicalRewardAsk "You\'re cynical enough to see '
            "through the piety of the 'Faithful'. It's always about credits in the "
            'end."\n'
            'FireBest LOCRLFOfferTextBarRemoveCynical\n'
            'Call $locrlf_ref showMap "Target: $locrlf_systemName"'
        ),
        rc8_translation_script=(
            'Highlight $locrlf_rewardAmount\n'
            'SetTooltip locrlf_offerBarCynicalRewardAsk "你足够愤世嫉俗，能够看穿'
            '这些所谓"信徒"的虔诚。最终，最重要的还是星币。"\n'
            'FireBest LOCRLFOfferTextBarRemoveCynical\n'
            'Call $locrlf_ref showMap "目标：$locrlf_systemName"'
        ),
        rc9_stock_script=(
            'Highlight $locrlf_rewardAmount\n'
            'FireAll locrlfOfferTextBar2opts\n'
            'Call $locrlf_ref showMap "Target: $locrlf_systemName"'
        ),
        proposed_script=(
            'Highlight $locrlf_rewardAmount\n'
            'FireAll locrlfOfferTextBar2opts\n'
            'Call $locrlf_ref showMap "目标：$locrlf_systemName"'
        ),
    ),
    ScriptReuseSpec(
        index=9022,
        rule_id='locrlfOfferTextContact2',
        disposition='approved',
        kind='showmap',
        same_row_text_state='pending_en_b7_dirty_brace',
        terminology_note=(
            'Target: $locrlf_systemName -> 目标：$locrlf_systemName'
            '（同 #9015，仅复用存活 showMap 行，不回带已迁出的缺陷 SetTooltip）。'
        ),
        highlight_note=(
            '同行 $text 在当前覆盖层仍为 pending 英文'
            '（B7 因旧译含 "{$locrlf_rewardAmount" 留审）；'
            '原版首行 Highlight $locrlf_rewardAmount 在当前英文 $text '
            '经原生 oO0o 稳定命中，B7 审计钩子未锁定本 $script 键。'
        ),
        dispatch_note=(
            'locrlfOfferTextContact 压入 locrlf_startContact2；'
            '保留 Highlight $locrlf_rewardAmount 与 '
            'RC9 FireAll locrlfOfferTextContact2opts。'
        ),
        askonia_note='无 Askonia 同源词条。',
        rc8_source_script=(
            'Highlight $locrlf_rewardAmount\n'
            'SetTooltip locrlf_offerCynicalRewardAsk "You\'re cynical enough to see '
            "through the performance of piety these so-called 'Faithful' put on. "
            'In the end, all that matters are credits and power."\n'
            'FireBest LOCRLFOfferTextRemoveCynical\n'
            'Call $locrlf_ref showMap "Target: $locrlf_systemName"'
        ),
        rc8_translation_script=(
            'Highlight $locrlf_rewardAmount\n'
            'SetTooltip locrlf_offerCynicalRewardAsk "你足够愤世嫉俗，能够看穿这些所谓'
            '"信徒"的伪善表演。说到底，最重要的还是星币和权力。"\n'
            'FireBest LOCRLFOfferTextRemoveCynical\n'
            'Call $locrlf_ref showMap "目标：$locrlf_systemName"'
        ),
        rc9_stock_script=(
            'Highlight $locrlf_rewardAmount\n'
            'FireAll locrlfOfferTextContact2opts\n'
            'Call $locrlf_ref showMap "Target: $locrlf_systemName"'
        ),
        proposed_script=(
            'Highlight $locrlf_rewardAmount\n'
            'FireAll locrlfOfferTextContact2opts\n'
            'Call $locrlf_ref showMap "目标：$locrlf_systemName"'
        ),
    ),
    ScriptReuseSpec(
        index=10764,
        rule_id='sdtuPostHyderPrisonerRespA',
        disposition='approved',
        kind='addtextsmall',
        same_row_text_state='verified_write_zh',
        terminology_note=(
            "'叛国' 的军官被转交给 辛达强权 INTSEC 羁押（与已写入的 batch7 #10771 "
            'sdtuPostHyderPrisonerRespC3 逐字一致）。'
        ),
        highlight_note='无文本高亮耦合；保留 AddTextSmall highlight 色标。',
        dispatch_note=(
            'sdtuPostHyderPrisonerOptA 压入 sdtu_postHyderPrisonerOptA；'
            '完整保留 RC9 首部 3 条内存赋值、AdjustRep 与 '
            'FireAll SDTUPostHyderReports。'
        ),
        askonia_note='Askonia 中 INTSEC 同为专名不译，术语一致。',
        rc8_source_script=(
            "AddTextSmall \"'Traitor' officer transferred to Sindrian Diktat "
            'INTSEC custody" highlight\n'
            'AdjustRep sindrian_diktat 1\n'
            'FireAll SDTUPostHyderReports'
        ),
        rc8_translation_script=(
            'AddTextSmall "\'叛国\' 的军官被转交给 辛达强权 INTSEC 羁押" highlight\n'
            'AdjustRep sindrian_diktat 1\n'
            'FireAll SDTUPostHyderReports'
        ),
        rc9_stock_script=(
            '$global.sdtu_didPatrolTraitorTransfer = true\n'
            '$global.sdtu_renegedOnPromisePatrolLeader = true\n'
            '$player.ethosDishonorable++\n'
            "AddTextSmall \"'Traitor' officer transferred to Sindrian Diktat "
            'INTSEC custody" highlight\n'
            'AdjustRep sindrian_diktat 1\n'
            'FireAll SDTUPostHyderReports'
        ),
        proposed_script=(
            '$global.sdtu_didPatrolTraitorTransfer = true\n'
            '$global.sdtu_renegedOnPromisePatrolLeader = true\n'
            '$player.ethosDishonorable++\n'
            'AddTextSmall "\'叛国\' 的军官被转交给 辛达强权 INTSEC 羁押" highlight\n'
            'AdjustRep sindrian_diktat 1\n'
            'FireAll SDTUPostHyderReports'
        ),
    ),
)

APPROVED_SPECS: tuple[ScriptReuseSpec, ...] = tuple(
    s for s in SPECS if s.disposition == 'approved'
)
HELD_SPECS: tuple[ScriptReuseSpec, ...] = tuple(
    s for s in SPECS if s.disposition == 'held'
)
TARGET_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in APPROVED_SPECS)
HELD_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in HELD_SPECS)
ALL_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in SPECS)
EXPECTED_SITES: tuple[tuple[str, str], ...] = tuple(
    (s.rule_id, 'script') for s in APPROVED_SPECS
)


def _check_spec_invariants() -> None:
    indices = [s.index for s in SPECS]
    rule_ids = [s.rule_id for s in SPECS]
    require(len(SPECS) == 15, f'线索清单总条数须为 15，实际 {len(SPECS)}')
    require(
        len(set(indices)) == 15 and indices == sorted(indices),
        '线索索引须严格递增且无重复',
    )
    require(len(set(rule_ids)) == 15, '线索规则 ID 不得重复')
    for spec in SPECS:
        if spec.disposition == 'approved':
            require(
                spec.proposed_script is not None
                and spec.proposed_script != spec.rc9_stock_script,
                f'{spec.key_str}: 已核准条目必须具备非空且不同于 RC9 的脚本',
            )
            err = check_reused_script(
                spec.kind, spec.rc9_stock_script, spec.proposed_script
            )
            require(err is None, f'{spec.key_str}: 清单脚本未通过守卫：{err}')
        else:
            require(
                spec.proposed_script is None and bool(spec.hold_reason),
                f'{spec.key_str}: 留审条目不得携带替换脚本且须写明原因',
            )


def _check_display_literal(before: str, after: str) -> str | None:
    if not before.strip() or not after.strip():
        return '显示参数不能为空'
    if _UNESCAPED_QUOTE_RE.search(before) or _UNESCAPED_QUOTE_RE.search(after):
        return '显示参数含未转义双引号'
    if err := check_display_markup(before, after):
        return err
    if Counter(VARIABLE.findall(before)) != Counter(VARIABLE.findall(after)):
        return '显示参数变量拼写或次数不一致'
    return None


def check_reused_script(kind: ScriptKind, before: str, after: str | None) -> str | None:
    """Validate that a script edit only swaps allowed display args inside RC9 script."""
    if after is None or not after.strip():
        return '脚本不能为空'
    if '\r' in before or '\r' in after:
        return '脚本含未规范化 CR 换行符'
    if NON_UTF8_ESCAPE_RE.search(after):
        return '脚本含非 UTF-8 代理字节'
    if '{' in after or '}' in after:
        return '脚本含禁止花括号标记'
    if before == after:
        return '脚本未发生预期显示改写'

    before_lines = before.split('\n')
    after_lines = after.split('\n')
    if len(before_lines) != len(after_lines):
        return f'脚本行数发生变化({len(before_lines)}!={len(after_lines)})'

    changed_lines = 0
    for b_line, a_line in zip(before_lines, after_lines, strict=True):
        if b_line == a_line:
            continue
        changed_lines += 1
        if b_line.lstrip().startswith('#'):
            return '禁止修改注释脚本行'

        if kind in (
            'addtextsmall',
            'addtextsmall_highlight',
            'addtextsmall_addpopgrowth',
        ):
            bm = _ADD_TEXT_SMALL_RE.fullmatch(b_line)
            am = _ADD_TEXT_SMALL_RE.fullmatch(a_line)
            if bm and am:
                if (bm['indent'], bm['color'], bm['post']) != (
                    am['indent'],
                    am['color'],
                    am['post'],
                ):
                    return 'AddTextSmall 缩进、色标或尾空白发生漂移'
                if err := _check_display_literal(bm['text'], am['text']):
                    return f'AddTextSmall: {err}'
                continue

        if kind == 'addtextsmall_highlight':
            bm = _SET_TEXT_HIGHLIGHTS_RE.fullmatch(b_line)
            am = _SET_TEXT_HIGHLIGHTS_RE.fullmatch(a_line)
            if bm and am:
                if (bm['indent'], bm['post']) != (am['indent'], am['post']):
                    return 'SetTextHighlights 缩进或尾空白发生漂移'
                if err := _check_display_literal(bm['arg'], am['arg']):
                    return f'SetTextHighlights: {err}'
                continue

        if kind == 'addtextsmall_addpopgrowth':
            bm = _ADD_POP_GROWTH_RE.fullmatch(b_line)
            am = _ADD_POP_GROWTH_RE.fullmatch(a_line)
            if bm and am:
                if (bm['indent'], bm['amt'], bm['days'], bm['post']) != (
                    am['indent'],
                    am['amt'],
                    am['days'],
                    am['post'],
                ):
                    return 'AddPopGrowth 缩进、数值参数或尾空白发生漂移'
                if err := _check_display_literal(bm['desc'], am['desc']):
                    return f'AddPopGrowth: {err}'
                continue

        if kind == 'settooltip':
            bm = _SET_TOOLTIP_RE.fullmatch(b_line)
            am = _SET_TOOLTIP_RE.fullmatch(a_line)
            if bm and am:
                if (bm['indent'], bm['opt']) != (am['indent'], am['opt']):
                    return 'SetTooltip 缩进或目标选项 ID 发生漂移'
                if err := _check_display_literal(bm['text'], am['text']):
                    return f'SetTooltip: {err}'
                continue

        if kind == 'showmap':
            bm = _SHOWMAP_LINE_RE.fullmatch(b_line)
            am = _SHOWMAP_LINE_RE.fullmatch(a_line)
            if bm and am:
                if bm['prefix'] != am['prefix']:
                    return 'showMap 命令前缀或 $ref 句柄发生变化'
                if (
                    bm['suffix'].rstrip(' \t') != '"'
                    or am['suffix'].rstrip(' \t') != '"'
                ):
                    return 'showMap 引号闭合后存在非空白参数'
                if err := check_showmap_arg(bm['arg'], am['arg']):
                    return err
                continue

        return f'非授权脚本行被修改：{b_line!r} -> {a_line!r}'

    if changed_lines == 0:
        return '脚本未修改任何显示行'
    return None


_check_spec_invariants()


def verify_terms_disjoint(
    terms_dir: Path,
    *,
    specs: tuple[ScriptReuseSpec, ...] = SPECS,
) -> None:
    """Ensure no target key or sibling field overlaps terms/{draft,recheck}."""
    checked_rids = {s.rule_id for s in specs}
    target_keys = {s.key_str for s in specs}
    for sub in ('draft', 'recheck'):
        path = terms_dir / sub / 'data' / 'campaign' / 'rules.json'
        require(path.is_file(), f'缺少只读 terms 导出清单：{path}')
        rows = json.loads(path.read_text(encoding='utf-8'))
        keys = {row['key'] for row in rows}
        overlap = target_keys & keys
        require(not overlap, f'目标脚本键与 terms/{sub} 重叠：{sorted(overlap)}')
        for row in rows:
            key = row['key']
            if key.startswith('rules.csv#') and '$' in key:
                rid = key.removeprefix('rules.csv#').split('$', 1)[0]
                if rid in checked_rids:
                    require(
                        key.endswith('$text') or key.endswith('$options'),
                        f'意外规则字段与 terms/{sub} 重叠：{key}',
                    )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    specs: tuple[ScriptReuseSpec, ...] = SPECS,
    terms_dir: Path | None = None,
) -> None:
    """Verify RC8/RC9 scripts, control fields, and terms disjointness."""
    for spec in specs:
        rid = spec.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'#{spec.index} {spec.key_str}: 缺少 RC8 原文、旧译或 RC9 原版规则',
        )
        o_row, l_row, s_row = original[rid], localization[rid], stock[rid]
        require(
            o_row.get('script') == spec.rc8_source_script,
            f'#{spec.index} {spec.key_str}: RC8 原文脚本与见证不符',
        )
        require(
            normalize(l_row.get('script', '')) == spec.rc8_translation_script,
            f'#{spec.index} {spec.key_str}: RC8 旧译脚本与见证不符',
        )
        require(
            s_row.get('script') == spec.rc9_stock_script,
            f'#{spec.index} {spec.key_str}: RC9 原版脚本与见证不符',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'#{spec.index} {spec.key_str}.{ctrl}: RC8 与 RC9 控制字段漂移',
            )
    if terms_dir is not None:
        verify_terms_disjoint(terms_dir, specs=specs)


def approvals(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    specs: tuple[ScriptReuseSpec, ...] = SPECS,
    terms_dir: Path | None = None,
) -> list[Approval]:
    """Return verified Approval items for all approved clues."""
    verify_legacy_sources(
        original, localization, stock, specs=specs, terms_dir=terms_dir
    )
    items: list[Approval] = []
    for spec in specs:
        if spec.disposition != 'approved':
            continue
        assert spec.proposed_script is not None
        items.append(
            Approval(
                key=spec.key_str,
                rule_id=spec.rule_id,
                source=stock[spec.rule_id]['script'],
                translation=spec.proposed_script,
            )
        )
    return items


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    specs: tuple[ScriptReuseSpec, ...] = SPECS,
    base_overlay: Mapping[str, Mapping[str, str]] | None = None,
) -> bool:
    """Tunable audit hook: returns True if the approved script-reuse batch is active.

    Successor-compatible: does NOT lock sibling display columns (`text`, `options`)
    or overlay file counts.
    """
    ordered_keys = list(inventory)
    approved = tuple(s for s in specs if s.disposition == 'approved')
    held = tuple(s for s in specs if s.disposition == 'held')

    for spec in held:
        key = spec.canonical_key
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} {spec.key_str}: 盘点索引位置偏离',
        )
        entry = inventory.get(key)
        require(
            entry is not None and entry.status == 'changed_source',
            f'#{spec.index} {spec.key_str}: 留审项盘点状态偏离 changed_source',
        )
        require(
            key not in receipts,
            f'#{spec.index} {spec.key_str}: 留审项不得写入回执',
        )
        s_row = stock.get(spec.rule_id)
        o_row = overlay.get(spec.rule_id)
        require(
            s_row is not None and o_row is not None,
            f'#{spec.index} {spec.key_str}: stock 或 overlay 缺少留审规则',
        )
        assert s_row is not None and o_row is not None
        require(
            o_row.get('script') == s_row.get('script'),
            f'#{spec.index} {spec.key_str}: 留审脚本必须保持 RC9 原版不变'
            f'（{spec.hold_reason}）',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'#{spec.index} {spec.key_str}.{ctrl}: 留审控制字段偏离 RC9 原版',
            )

    target_set = {s.canonical_key for s in approved}
    present = target_set & receipts
    if present and present != target_set:
        missing = sorted(k[2] for k in (target_set - present))
        require(
            False,
            f'脚本复用回执不完整（缺失 {len(missing)} 条）：{missing[:3]}',
        )
    batch_active = bool(present)

    for spec in approved:
        key = spec.canonical_key
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} {spec.key_str}: 盘点索引位置偏离',
        )
        entry = inventory.get(key)
        require(entry is not None, f'#{spec.index} {spec.key_str}: 盘点缺失')
        assert entry is not None
        require(
            entry.status == 'changed_source',
            f'#{spec.index} {spec.key_str}: 盘点状态偏离 changed_source',
        )
        s_row = stock.get(spec.rule_id)
        o_row = overlay.get(spec.rule_id)
        require(
            s_row is not None and o_row is not None,
            f'#{spec.index} {spec.key_str}: stock 或 overlay 缺少规则',
        )
        assert s_row is not None and o_row is not None
        require(
            normalize(entry.target or '')
            == s_row.get('script', '')
            == spec.rc9_stock_script,
            f'#{spec.index} {spec.key_str}: 盘点 target 与 RC9 原版脚本不符',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'#{spec.index} {spec.key_str}.{ctrl}: overlay 控制字段偏离 RC9 原版',
            )
        expected_script = spec.proposed_script if batch_active else s_row.get('script')
        actual_script = o_row.get('script')
        require(
            actual_script == expected_script,
            f'#{spec.index} {spec.key_str}: overlay 脚本与回执状态不符',
        )
        if batch_active:
            err = check_reused_script(spec.kind, s_row['script'], actual_script)
            require(err is None, f'#{spec.index} {spec.key_str}: 脚本守卫拦截：{err}')
        if base_overlay is not None and spec.rule_id in base_overlay:
            b_row = base_overlay[spec.rule_id]
            for col in s_row:
                if col != 'script':
                    require(
                        o_row.get(col) == b_row.get(col),
                        f'#{spec.index} {spec.key_str}: 旁列 {col} 发生意外变更',
                    )
    return batch_active


def verify_audit_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> bool:
    """Four-argument shared audit hook compatible with audit_rc9_data_dispositions."""
    return verify_overlay(inventory, stock, overlay, receipts)


def audit_incremental(
    *,
    inventory_path: Path,
    base_dir: Path,
    base_audit_dir: Path,
    candidate_dir: Path,
    stock_path: Path,
    output: Path,
) -> Path:
    """Verify exact +approved verified_write / -approved pending delta."""
    output = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '审计输出必须为尚不存在的 TEMP 目录',
    )
    inventory = read_inventory(inventory_path)
    base_ledger, _ = read_base(base_dir, expected_counts=None)
    cand_ledger, _ = read_base(candidate_dir, expected_counts=None)
    base_receipts = {(k, p, key) for k, p, key, _ in base_ledger}
    cand_receipts = {(k, p, key) for k, p, key, _ in cand_ledger}

    stock_table = rule_rows(read_rules_file(stock_path))
    base_table = rule_rows(read_rules_file(base_dir / 'overlay' / RULES))
    cand_table = rule_rows(read_rules_file(candidate_dir / 'overlay' / RULES))
    verify_rule_receipts(stock_table, base_table, base_receipts)
    verify_rule_receipts(stock_table, cand_table, cand_receipts)

    was_active = verify_overlay(inventory, stock_table, base_table, base_receipts)
    require(not was_active, '基底已激活本批脚本复用写入')
    is_active = verify_overlay(
        inventory,
        stock_table,
        cand_table,
        cand_receipts,
        base_overlay=base_table,
    )
    require(is_active, '候选层未激活本批脚本复用写入')

    closures = known_closures()
    base_res = reconcile(inventory, base_receipts, RELOCATED, closures, EXTENDED)
    cand_res = reconcile(inventory, cand_receipts, RELOCATED, closures, EXTENDED)

    base_summary = json.loads(
        (base_audit_dir / 'summary.json').read_text(encoding='utf-8')
    )
    base_disps = json.loads(
        (base_audit_dir / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    require(
        base_summary['write_receipts'] == len(base_receipts)
        and len(base_disps) == len(inventory),
        '基底审计快照与 verified-mapped.json 不一致',
    )

    n_approved = len(APPROVED_SPECS)
    before_counts = Counter(r.status for r in base_res.values())
    after_counts = Counter(r.status for r in cand_res.values())
    require(
        after_counts['verified_write'] == before_counts['verified_write'] + n_approved
        and after_counts['pending'] == before_counts['pending'] - n_approved
        and after_counts.keys() == before_counts.keys()
        and all(
            after_counts[k] == before_counts[k]
            for k in before_counts
            if k not in ('verified_write', 'pending')
        ),
        f'处置总数变化不符合 +{n_approved} verified_write / -{n_approved} pending：'
        f'{dict(before_counts)} -> {dict(after_counts)}',
    )
    changed_keys = [k for k in inventory if base_res[k] != cand_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果变化键集合偏离批准目标：{changed_keys}',
    )
    for spec in HELD_SPECS:
        require(
            cand_res[spec.canonical_key].status == 'pending',
            f'#{spec.index} {spec.key_str}: 留审项不得离开 pending',
        )

    pending_by_status = Counter(
        inventory[k].status for k, r in cand_res.items() if r.status == 'pending'
    )
    summary = {
        'total': len(inventory),
        'write_receipts': len(cand_receipts),
        'dispositions': dict(after_counts),
        'pending_inventory_status': dict(pending_by_status),
        'batch_approved': len(APPROVED_SPECS),
        'batch_held': len(HELD_SPECS),
    }
    output.mkdir(parents=True)
    (output / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    (output / 'mapped-dispositions.json').write_text(
        json.dumps(
            [
                asdict(inventory[key]) | {'resolution': asdict(res)}
                for key, res in cand_res.items()
            ],
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--base-audit', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        out = audit_incremental(
            inventory_path=args.inventory,
            base_dir=args.base,
            base_audit_dir=args.base_audit,
            candidate_dir=args.candidate,
            stock_path=args.stock,
            output=args.output,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()
