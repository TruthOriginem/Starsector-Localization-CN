"""Manifest, source/control/token-alignment guards, and audit for B6 38 cells."""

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
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)

Key = tuple[str, str, str]

TOKEN_CASE_ALIGNED = 'token_case_aligned'
HELD = 'held'

REASON_HARDCODED_GENDER = 'hardcoded_gender_pronoun'
REASON_SEMANTIC_MISTRANSLATION = 'semantic_mistranslation'

HELD_REASON_LABELS: dict[str, str] = {
    REASON_HARDCODED_GENDER: '硬编码性别代词冲突（动态 NPC 女性时与 $heOrShe 矛盾）',
    REASON_SEMANTIC_MISTRANSLATION: '旧译存在关键语义误译或动词漏译',
}

HIGHLIGHT_COMMANDS = ('Highlight', 'SetTextHighlights', 'SetTextHighlightColors')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')


@dataclass(frozen=True)
class CellSpec:
    index: int
    rule_id: str
    disposition: str
    held_reason_code: str
    token_edits: tuple[tuple[int, str, str], ...]
    non_utf8_bytes: tuple[tuple[str, int], ...]
    rc9_control_diffs: tuple[str, ...]
    reason: str

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$text'

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


SPECS: tuple[CellSpec, ...] = (
    CellSpec(
        index=498,
        rule_id='abyssalLight_dwellerContSel',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$shipOrFleet', '$ShipOrFleet'),),
        non_utf8_bytes=(),
        rc9_control_diffs=('conditions',),
        reason=(
            'RC9 仅新增 !$juvenileDweller 条件分流幼体分支，'
            '非幼体正文与脚本（空）不变；对齐 $shipOrFleet -> $ShipOrFleet 后'
            '与原生 CoreRuleTokenReplacementGeneratorImpl 一致。'
        ),
    ),
    CellSpec(
        index=865,
        rule_id='TTmarketWeirdModsOutro2a',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((2, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=('options',),
        reason=(
            'RC9 将选项 ID 由 cutCommLink 改派为 '
            'TTmarket_weirdModsFakeCutOut（基底已迁），'
            '正文完全同源；EndConversation 与 ShowDefaultVisual 无正文高亮副作用；'
            '按句位将第 4 段句首 $heOrShe 对齐为 $HeOrShe。'
        ),
    ),
    CellSpec(
        index=871,
        rule_id='TTmarketWeirdModsOutro2c',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=('options',),
        reason=(
            'RC9 将选项 ID 由 cutCommLink 改派为 '
            'TTmarket_weirdModsFakeCutOut（基底已迁），'
            '正文完全同源；EndConversation 与 ShowDefaultVisual 无正文高亮副作用；'
            '唯一对齐 $heOrShe -> $HeOrShe。'
        ),
    ),
    CellSpec(
        index=991,
        rule_id='TTpatrolWeirdMods0',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((2, '$hisOrHer', '$HisOrHer'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本为空；'
            '保留第 2 段 $hisOrHer，将第 3 段句首 $hisOrHer 按位对齐为 $HisOrHer。'
        ),
    ),
    CellSpec(
        index=4074,
        rule_id='BFFIstationTalk2sedge',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$HisOrHer', '$hisOrHer'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本仅计数与置旗标；'
            '保留第 1 段 $HisOrHer，将第 2 段 $HisOrHer 按位对齐为 $hisOrHer。'
        ),
    ),
    CellSpec(
        index=4076,
        rule_id='BFFIstationTalk2sedgeZ',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$HisOrHer', '$hisOrHer'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，条件分流后正文与 #4074 相同；'
            '按位将第 2 段 $HisOrHer 对齐为 $hisOrHer。'
        ),
    ),
    CellSpec(
        index=4512,
        rule_id='CMSNResignAskToConfirm_default',
        disposition=HELD,
        held_reason_code=REASON_SEMANTIC_MISTRANSLATION,
        token_edits=(),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            '漏译 "needs"，将 "$TheFaction needs people it can rely on" 误译为 '
            '"$theFaction 信赖可靠的人"（且未对齐 $TheFaction），留审不写。'
        ),
    ),
    CellSpec(
        index=5383,
        rule_id='gaFCFikenhildBotherVIPoptDsel',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；声望/走私嫌疑/EndConversation/ShowDefaultVisual '
            '无正文高亮副作用；保留 $hisOrHer，按位对齐 $heOrShe -> $HeOrShe。'
        ),
    ),
    CellSpec(
        index=5393,
        rule_id='gaFCFikenhildBotherQM2',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本为空；'
            '第 1 段按位对齐 $heOrShe -> $HeOrShe，第 2 段保留 $heOrShe。'
        ),
    ),
    CellSpec(
        index=5845,
        rule_id='gaFCarchonAskDemarchonAgainNo',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本为空；'
            '保留第 1 段 $heOrShe，第 3 段按位对齐 $heOrShe -> $HeOrShe。'
        ),
    ),
    CellSpec(
        index=5854,
        rule_id='gaFCarchonAskDemOptsCsel2b',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$heOrShe', '$HeOrShe'), (1, '$hisOrHer', '$HisOrHer')),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；FireBest gaFCarchonPLdislike 仅调声望与置标，'
            '无正文输出；按位对齐 $HeOrShe 与 $HisOrHer。'
        ),
    ),
    CellSpec(
        index=5868,
        rule_id='gaFCarchBeatReynard',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；FireBest DialogOptionSelected 路由至 '
            'gaFCarchPLexcuse；第 1 段对齐 $heOrShe -> $HeOrShe，第 3 段保留 $heOrShe。'
        ),
    ),
    CellSpec(
        index=6040,
        rule_id='postGAFCretiredArchonPL1',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本仅置 $askedAboutArchon = true；'
            '第 2 段按位对齐 $heOrShe -> $HeOrShe，'
            '其余 $HeOrShe/$heOrShe/$hisOrHer 精确匹配。'
        ),
    ),
    CellSpec(
        index=6179,
        rule_id='gaPZ_adminAstraia7',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$heOrShe', '$HeOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；Call $global.gaPZ_ref updateStage 仅推进阶段；'
            '第 1 段对齐 $heOrShe -> $HeOrShe，第 2 段保留 $heOrShe。'
        ),
    ),
    CellSpec(
        index=6191,
        rule_id='gaPZ_rkAgree',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$heOrShe', '$HeOrShe'), (2, '$hisOrHer', '$HisOrHer')),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；扣款、舰队离场与 makeUnimportant 无正文高亮副作用；'
            '按位对齐第 2 段 $HeOrShe 与第 3 段 $HisOrHer。'
        ),
    ),
    CellSpec(
        index=6212,
        rule_id='gaPZmercOpenComm',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$playername', '$PlayerName'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；脚本仅置忽略重呼标志；'
            '将 $playername 规范对齐为原文 $PlayerName。'
        ),
    ),
    CellSpec(
        index=7587,
        rule_id='gaCOPatherOpenCommAfter',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(('\udc93', 1), ('\udc94', 1), ('\udc92', 1)),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源（含 0x93/0x94/0x92 各 1 处）；'
            'DoCanAffordCheck 仅控选项可用性；按位对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=7646,
        rule_id='gaProbeDenyAid',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；makeUnimportant 无正文高亮副作用；'
            '保留 $himOrHer，第 2 段对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=7652,
        rule_id='gaProbeScavCommBefore',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；保留基底 RC9 SetStoryOption 脚本不变，'
            '仅将正文 $HeOrShe 对齐为 $heOrShe。'
        ),
    ),
    CellSpec(
        index=7654,
        rule_id='gaProbeConfront',
        disposition=HELD,
        held_reason_code=REASON_SEMANTIC_MISTRANSLATION,
        token_edits=(),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            '"It\'s ours fair and square" 误译为 "这是为了我们的公平和公正"，'
            '且 "With a dry throat; you can tell." 译作 '
            '"多么喉咙干哑的声音，令你印象深刻。"，留审不写。'
        ),
    ),
    CellSpec(
        index=7662,
        rule_id='gaProbeConfrontAfter',
        disposition=HELD,
        held_reason_code=REASON_SEMANTIC_MISTRANSLATION,
        token_edits=(),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            '与 #7654 同源语义误译（"这是为了我们的公平和公正" / '
            '"多么喉咙干哑的声音"），留审不写。'
        ),
    ),
    CellSpec(
        index=7668,
        rule_id='gaProbeConfrontAfter3',
        disposition=HELD,
        held_reason_code=REASON_SEMANTIC_MISTRANSLATION,
        token_edits=(),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            '通讯结束语 "signs off" 误译为 "然后签了字"'
            '（应为结束/挂断通讯），留审不写。'
        ),
    ),
    CellSpec(
        index=7695,
        rule_id='gaVIPPirateOpenComm',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；保留基底 RC9 SetStoryOption 脚本不变，'
            '第 2 段首处对齐 $HeOrShe -> $heOrShe，其余两处保留 $HeOrShe。'
        ),
    ),
    CellSpec(
        index=7726,
        rule_id='gaVIPReturnToHubGoHostile',
        disposition=HELD,
        held_reason_code=REASON_HARDCODED_GENDER,
        token_edits=(),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            '"Finally, the dam breaks." 误译并硬编码男性代词 "终于，他崩溃了。"，'
            '女性 NPC 触发时与后文动态代词冲突，留审不写。'
        ),
    ),
    CellSpec(
        index=7739,
        rule_id='gaVIPConMerc',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本为空；'
            '第 1 段对齐 $HeOrShe -> $heOrShe，第 2 段保留 $HeOrShe。'
        ),
    ),
    CellSpec(
        index=7895,
        rule_id='gaBAPirateAccept1',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；扣款与 Call updateStage 无正文高亮副作用；'
            '唯一对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=7902,
        rule_id='gaBAPirateAccept2',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；声望/扣款/updateStage 无正文高亮副作用；'
            '唯一对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=7904,
        rule_id='gaBAPirateBluff',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本为空；'
            '第 1 处保留 $HeOrShe，第 2 处按位对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=7942,
        rule_id='ttwi_accept',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；加款/声望/舰队离场无正文高亮副作用；'
            '唯一对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=9167,
        rule_id='RSOMofferTextContact2',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((2, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源，脚本为空；'
            '保留 $hisOrHer 与第 3 段句首 $HeOrShe，末处按位对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=9380,
        rule_id='fwt_acceptSelPay',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；中文将从句 $heOrShe 提前变位至 '
            '$faction $personRank 之前，语义一致，将变位后的 $HeOrShe 对齐为 $heOrShe。'
        ),
    ),
    CellSpec(
        index=9389,
        rule_id='fwtAcceptPirates',
        disposition=HELD,
        held_reason_code=REASON_SEMANTIC_MISTRANSLATION,
        token_edits=(),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            '怀旧感叹截断句 "why back in-" 误译为疑问句 "为什么要回到 ——"，'
            '且两处 $HeOrShe 未对齐，留审不写。'
        ),
    ),
    CellSpec(
        index=9392,
        rule_id='fwtOpenCommPatherAggroNoPay',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((3, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；保留基底 RC9 SetStoryOption 脚本与 '
            '$entity.fwt_theThing/$entity.fwt_TheThing，按位对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=9400,
        rule_id='fwt_acceptPather',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((3, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；第 1 段 $hisOrHer 提前变位至 $rank 前已精确匹配，'
            '第 2 段按位对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=9404,
        rule_id='fwt_acceptTriTach',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$hisOrHer', '$HisOrHer'), (3, '$HeOrShe', '$heOrShe')),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；第 1 段首处对齐 $hisOrHer -> $HisOrHer '
            '并保留次处 $hisOrHer，第 2 段对齐 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=10304,
        rule_id='ttContactBribeRep500kAccept',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=('script',),
        reason=(
            'RC9 脚本将 AdjustRep 对象由 $personFaction.id 修正为 tritachyon，'
            '正文不含势力名且完全同源；第 1 段保留首处 $HeOrShe，'
            '按位对齐次处 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=10308,
        rule_id='ttContactBribeRep1mAccept',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((1, '$HeOrShe', '$heOrShe'),),
        non_utf8_bytes=(),
        rc9_control_diffs=('script',),
        reason=(
            'RC9 脚本将 AdjustRep 对象由 $personFaction.id 修正为 tritachyon，'
            '正文不含势力名且完全同源；第 1 段保留首处 $HeOrShe，'
            '按位对齐次处 $HeOrShe -> $heOrShe。'
        ),
    ),
    CellSpec(
        index=11908,
        rule_id='sdPunExCommsHostile',
        disposition=TOKEN_CASE_ALIGNED,
        held_reason_code='',
        token_edits=((0, '$post', '$Post'),),
        non_utf8_bytes=(),
        rc9_control_diffs=(),
        reason=(
            'RC8/RC9 全字段同源；'
            '将 $post 对齐为 CoreCampaignPluginImpl 提供的首字母大写键 $Post。'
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

HELD_REASONS_BY_CODE: dict[str, tuple[CellSpec, ...]] = {
    code: tuple(s for s in HELD_SPECS if s.held_reason_code == code)
    for code in HELD_REASON_LABELS
}

RULE_CONTROLS: dict[str, dict[str, str]] = {
    'abyssalLight_dwellerContSel': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == abyssalLight_dwellerCont\n!$juvenileDweller',
        'script': '',
    },
    'TTmarketWeirdModsOutro2a': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == TTmarket_weirdModsOutro2a',
        'script': 'EndConversation\nShowDefaultVisual',
    },
    'TTmarketWeirdModsOutro2c': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == TTmarket_weirdModsOutro2c',
        'script': 'EndConversation\nShowDefaultVisual',
    },
    'TTpatrolWeirdMods0': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == TTpatrol_weirdMods0',
        'script': '',
    },
    'BFFIstationTalk2sedge': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == bffi_stationTalk2sedge',
        'script': '$madeCase++\n$saidSedge = true 0',
    },
    'BFFIstationTalk2sedgeZ': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == bffi_stationTalk2sedge\n$player.bffi_playerKilledSedgeAfterPond'
        ),
        'script': '$madeCase++\n$saidSedge = true 0',
    },
    'CMSNResignAskToConfirm_default': {
        'trigger': 'CMSNResignAskToConfirm',
        'conditions': '',
        'script': '',
    },
    'gaFCFikenhildBotherVIPoptDsel': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaFC_fikenhildBotherVIPoptDsel',
        'script': (
            '$player.ethosSarcastic++\n'
            'AdjustRepActivePerson INHOSPITABLE -3\n'
            'AdjustRep persean SUSPICIOUS -1\n'
            '$ignorePlayerCommRequests = true 7\n'
            'IncreaseSmugglingSuspicion 0.25\n'
            'EndConversation\n'
            'ShowDefaultVisual'
        ),
    },
    'gaFCFikenhildBotherQM2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaFC_fikenhildBotherQM2',
        'script': '',
    },
    'gaFCarchonAskDemarchonAgainNo': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaFC_archonAskDemarchon\n$didGAFCarchonPLdislike score:2'
        ),
        'script': '',
    },
    'gaFCarchonAskDemOptsCsel2b': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaFC_archonAskDemOptsCsel2b',
        'script': 'FireBest gaFCarchonPLdislike',
    },
    'gaFCarchBeatReynard': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaFCarch_beatReynard',
        'script': '$option = gaFCarch_PLexcuse 0\nFireBest DialogOptionSelected',
    },
    'postGAFCretiredArchonPL1': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == postGAFC_retiredArchonPL1',
        'script': '$askedAboutArchon = true',
    },
    'gaPZ_adminAstraia7': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaPZ_adminAstraia7',
        'script': (
            '$global.gaPZ_talkToCallisto = true\nCall $global.gaPZ_ref updateStage'
        ),
    },
    'gaPZ_rkAgree': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaPZ_rkAgree',
        'script': (
            'AddCredits -$gaPZ_rkTithe\n'
            '$player.gaPZ_metRogueKnightTithed = true\n'
            'MakeOtherFleetNonHostile gaPZ true\n'
            'MakeOtherFleetGoAway true\n'
            'Call $entity.gaPZ_ref makeUnimportant'
        ),
    },
    'gaPZmercOpenComm': {
        'trigger': 'OpenCommLink',
        'conditions': (
            '$entity.gaPZ_ttMerc score:1000\n'
            '!$entity.ignorePlayerCommRequests\n'
            'Call $global.gaPZ_ref updateData'
        ),
        'script': '$entity.ignorePlayerCommRequests = true',
    },
    'gaCOPatherOpenCommAfter': {
        'trigger': 'OpenCommLink',
        'conditions': (
            '!$entity.gaCO_patherMissionInProgress\n'
            '$entity.gaCO_patherPermanentFlag score:1000\n'
            '!$entity.ignorePlayerCommRequests'
        ),
        'script': (
            '$entity.ignorePlayerCommRequests = true\n'
            'DoCanAffordCheck $entity.gaCO_patherTithe gaCO_ejectAfter false'
        ),
    },
    'gaProbeDenyAid': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaProbe_denyAid',
        'script': (
            '$entity.gaProbe_finishedEncounter = true\n'
            'Call $entity.gaProbe_ref makeUnimportant'
        ),
    },
    'gaProbeScavCommBefore': {
        'trigger': 'OpenCommLink',
        'conditions': (
            '$entity.gaProbe_scavenger score:1000\n'
            '!$entity.gavePackageToPlayer\n'
            'Call $global.gaProbe_ref updateData\n'
            '$gaProbe_stage == GO_TO_PROBE'
        ),
        'script': (
            'SetStoryOption gaProbe_confront 1 gaProbe_confront general '
            '"Confronted a scavenger to retrieve an instrument package they took"'
        ),
    },
    'gaProbeConfront': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaProbe_confront',
        'script': '',
    },
    'gaProbeConfrontAfter': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaProbe_confrontAfter',
        'script': '',
    },
    'gaProbeConfrontAfter3': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaProbe_confrontAfter3',
        'script': (
            '$entity.gavePackageToPlayer = true\n'
            '$global.gaProbe_canReturn = true\n'
            'Call $global.gaProbe_ref updateStage'
        ),
    },
    'gaVIPPirateOpenComm': {
        'trigger': 'OpenCommLink',
        'conditions': (
            '$entity.gaVIP_pirate score:1000\n'
            '!$entity.ignorePlayerCommRequests\n'
            'Call $global.gaVIP_ref updateData'
        ),
        'script': (
            '$entity.ignorePlayerCommRequests = true\n'
            'SetStoryOption gaVIP_pirateBluff 1 gaVIP_pirateBluff general '
            '"Convinced pirate kidnapper you were working for Kanta"'
        ),
    },
    'gaVIPReturnToHubGoHostile': {
        'trigger': 'DialogOptionSelected',
        'conditions': (
            '$option == gaVIP_mercHub\n'
            '$askedWhatCrime\n'
            '$askedWhatAuthority\n'
            '$askedOrElse'
        ),
        'script': 'MakeOtherFleetNoRepImpact true',
    },
    'gaVIPConMerc': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaVIP_mercSendFake',
        'script': '',
    },
    'gaBAPirateAccept1': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaBA_acceptPirate',
        'script': (
            'RemoveCommodity credits $gaBA_cost\n'
            '$global.gaBA_needToReturn = true\n'
            'Call $global.gaBA_ref updateStage'
        ),
    },
    'gaBAPirateAccept2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaBA_acceptPirate2',
        'script': (
            'AdjustRep $personFaction.id VENGEFUL -3\n'
            'RemoveCommodity credits $gaBA_cost\n'
            '$global.gaBA_needToReturn = true\n'
            'Call $global.gaBA_ref updateStage'
        ),
    },
    'gaBAPirateBluff': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaBA_bluffPirate',
        'script': '',
    },
    'ttwi_accept': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == ttwi_accept',
        'script': (
            'AddCommodity credits $entity.ttwi_credits\n'
            'AdjustRep $personFaction.id COOPERATIVE 3\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetGoAway true\n'
            'unset $entity.wantsItem'
        ),
    },
    'RSOMofferTextContact2': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == rsom_offerAsk2',
        'script': '',
    },
    'fwt_acceptSelPay': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == fwt_accept\n$entity.fwt_payment > 0',
        'script': (
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetGoAway true\n'
            'FireBest $entity.fwt_missionFailTrigger\n'
            'AddCommodity credits $entity.fwt_payment\n'
            'unset $entity.fwt_wantsThing'
        ),
    },
    'fwtAcceptPirates': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == fwt_acceptPirates',
        'script': (
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetGoAway true\n'
            'FireBest $entity.fwt_missionFailTrigger\n'
            'unset $entity.fwt_wantsThing'
        ),
    },
    'fwtOpenCommPatherAggroNoPay': {
        'trigger': 'OpenCommLink',
        'conditions': (
            '!$entity.fwt_encounteredAlready\n'
            '$entity.fwt_wantsThing score:1000\n'
            '$faction.id == luddic_path score:1000\n'
            '$entity.fwt_aggressive\n'
            '$entity.fwt_payment <= 0\n'
            '!$entity.ignorePlayerCommRequests'
        ),
        'script': (
            '$entity.fwt_encounteredAlready = true\n'
            '$entity.ignorePlayerCommRequests = true\n'
            'MakeOtherFleetImportant false\n'
            'SetStoryOption fwt_bluffPather general '
            '"Bluffed Pather to keep $entity.fwt_thing"'
        ),
    },
    'fwt_acceptPather': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == fwt_acceptPather',
        'script': (
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetGoAway true\n'
            'AdjustRep $personFaction.id COOPERATIVE 1\n'
            'FireBest $entity.fwt_missionFailTrigger\n'
            'unset $entity.fwt_wantsThing'
        ),
    },
    'fwt_acceptTriTach': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == fwt_acceptTT',
        'script': (
            'AddCommodity credits $entity.fwt_payment\n'
            'AdjustRep $personFaction.id COOPERATIVE 3\n'
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetGoAway true\n'
            'unset $entity.fwt_wantsThing'
        ),
    },
    'ttContactBribeRep500kAccept': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == ttContact_bribeRep500kAccept',
        'script': (
            'AddRemoveCommodity credits -500000 true\n'
            'AdjustRep tritachyon INHOSPITABLE 50\n'
            '$global.didTTrepBribe++'
        ),
    },
    'ttContactBribeRep1mAccept': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == ttContact_bribeRep1mAccept',
        'script': (
            'AddRemoveCommodity credits -1000000 true\n'
            'AdjustRep tritachyon INHOSPITABLE 50\n'
            '$global.didTTrepBribe++'
        ),
    },
    'sdPunExCommsHostile': {
        'trigger': 'OpenCommLink',
        'conditions': '$entity.SDPE_fleet score:1000\n$entity.isHostile',
        'script': '$entity.ignorePlayerCommRequests = true 7',
    },
}

WITNESS_NEIGHBOR_CONTROLS: dict[str, dict[str, str]] = {
    'abyssalLight_dwellerContSelJuv': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == abyssalLight_dwellerCont\n$juvenileDweller',
        'script': 'DwellerCMD juvenileFleet',
    },
    'CMSNResignAskToConfirm_hegemony': {
        'trigger': 'CMSNResignAskToConfirm',
        'conditions': '$faction.id == hegemony',
        'script': '',
    },
    'gaFCarchonPLdislike': {
        'trigger': 'gaFCarchonPLdislike',
        'conditions': '!$didGAFCarchonPLdislike',
        'script': (
            'AdjustRepActivePerson INHOSPITABLE -1\n$didGAFCarchonPLdislike = true'
        ),
    },
    'gaFCarchPLexcuse': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaFCarch_PLexcuse',
        'script': '$global.gaFC_archonPLin = true\nFireAll gaFCArchonPLexcuseOpts',
    },
    'gaCOEjectAfter1': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaCO_ejectAfter',
        'script': (
            'RemoveCommodity credits $entity.gaCO_patherTithe\n'
            'MakeOtherFleetNonHostile gaCO true\n'
            'MakeOtherFleetGoAway true\n'
            'AdjustRep $personFaction.id COOPERATIVE 2'
        ),
    },
    'FWTDefaultFailTrigger': {
        'trigger': 'FWTDefaultFailTrigger',
        'conditions': '',
        'script': 'Call $entity.fwt_ref endFailure',
    },
    'fwt_acceptSelNoPay': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == fwt_accept',
        'script': (
            'MakeOtherFleetNonHostile true\n'
            'MakeOtherFleetGoAway true\n'
            'FireBest $entity.fwt_missionFailTrigger\n'
            'unset $entity.fwt_wantsThing'
        ),
    },
    'ttContactBribeRep500kOffer': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == ttContact_bribeRep2',
        'script': (
            'SetTextHighlights "500,000"\n'
            'DoCanAffordCheck 500000 ttContact_bribeRep500kAccept false'
        ),
    },
    'ttContactBribeRep1mOffer': {
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == ttContact_bribeRep2\n$global.didTTrepBribe == 1',
        'script': (
            'SetTextHighlights "1,000,000"\n'
            'DoCanAffordCheck 1000000 ttContact_bribeRep1mAccept false'
        ),
    },
    'sdPunExComms': {
        'trigger': 'OpenCommLink',
        'conditions': '$entity.SDPE_fleet score:1000',
        'script': '$entity.ignorePlayerCommRequests = true 7',
    },
}

REQUIRED_MISSIONS = ('gaCO', 'gaProbe', 'gaVIP', 'gaBA', 'gaFC', 'gaPZ')
REQUIRED_JAR_CLASSES = (
    'com/fs/starfarer/api/impl/campaign/CoreCampaignPluginImpl.class',
    'com/fs/starfarer/api/impl/campaign/CoreRuleTokenReplacementGeneratorImpl.class',
    'com/fs/starfarer/api/impl/campaign/intel/group/SindrianDiktatPunitiveExpedition.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GABuyArtifact.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GACelestialObject.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GADeliverVIP.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GAFCReplaceArchon.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GAFindingCoureuse.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GAProbePackage.class',
    'com/fs/starfarer/api/impl/campaign/missions/academy/GAProjectZiggurat.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/AddCommodity.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/AddCredits.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/AddRemoveCommodity.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/AdjustRep.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/AdjustRepActivePerson.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/Call.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/DoCanAffordCheck.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/EndConversation.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/FireBest.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/IncreaseSmugglingSuspicion.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/MakeOtherFleetGoAway.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/MakeOtherFleetImportant.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/MakeOtherFleetNoRepImpact.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/MakeOtherFleetNonHostile.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/RemoveCommodity.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/SetStoryOption.class',
    'com/fs/starfarer/api/impl/campaign/rulecmd/ShowDefaultVisual.class',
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


def align_token_case(spec: CellSpec, loc_text: str) -> str:
    """Align only exact $variable token casings without modifying any prose."""
    require(
        bool(spec.token_edits),
        f'{spec.rule_id}: 缺少显式变量大小写对齐见证',
    )
    matches = list(VARIABLE.finditer(loc_text))
    edits_by_idx = {idx: (old, new) for idx, old, new in spec.token_edits}
    require(
        len(edits_by_idx) == len(spec.token_edits),
        f'{spec.rule_id}: token_edits 存在重复位置索引',
    )
    for idx, (old, new) in edits_by_idx.items():
        require(
            0 <= idx < len(matches),
            f'{spec.rule_id}: 变量位置索引越界 {idx} >= {len(matches)}',
        )
        require(
            old != new and old.lower() == new.lower(),
            f'{spec.rule_id}: 仅允许同变量大小写对齐，禁止跨变量替换 {old} -> {new}',
        )
        actual = matches[idx].group(0)
        require(
            actual == old,
            f'{spec.rule_id}: 第 {idx} 处变量预期 {old}，实际 {actual}',
        )

    parts: list[str] = []
    pos = 0
    for idx, match in enumerate(matches):
        parts.append(loc_text[pos : match.start()])
        if idx in edits_by_idx:
            parts.append(edits_by_idx[idx][1])
        else:
            parts.append(match.group(0))
        pos = match.end()
    parts.append(loc_text[pos:])
    aligned = ''.join(parts)

    require(
        VARIABLE.sub('', aligned) == VARIABLE.sub('', loc_text),
        f'{spec.rule_id}: 变量对齐不得改动任何中文散文或标点',
    )
    return aligned


def compute_translation(
    spec: CellSpec,
    stock_text: str,
    loc_text: str,
) -> str:
    """Validate and derive the exact approved translation without new prose."""
    require(
        spec.disposition != HELD,
        f'{spec.rule_id}: 留审项不得生成写入译文'
        f'（{spec.held_reason_code}：{spec.reason}）',
    )
    require(
        spec.disposition == TOKEN_CASE_ALIGNED,
        f'{spec.rule_id}: 未知处置 {spec.disposition}',
    )
    normalized_source = _normalize_inventory_source(stock_text)
    err_before = check_rule_text(normalized_source, loc_text)
    require(
        err_before == '变量拼写或次数不同',
        f'{spec.rule_id}: 仅允许用于变量大小写差异条目，实际守卫：{err_before}',
    )
    aligned = align_token_case(spec, loc_text)
    err_after = check_rule_text(normalized_source, aligned)
    require(
        err_after is None,
        f'{spec.rule_id}: 对齐后仍未通过严格正文守卫：{err_after}',
    )
    require(
        not NON_UTF8_ESCAPE_RE.search(aligned),
        f'{spec.rule_id}: 译文含非法非 UTF-8 字节',
    )
    require(aligned != normalized_source, f'{spec.rule_id}: 译文不能与原文相同')
    return aligned


def verify_b6_batch_scope(
    batch_candidates_path: Path,
    base_receipts: set[Key],
) -> None:
    """Verify B6 scope matches SPECS after excluding other_team/other/migrated."""
    payload = json.loads(batch_candidates_path.read_text(encoding='utf-8'))
    b6_items = payload['B6_pending_text_person_case_broader']['items']
    other_keys = {
        item['key']
        for name, group in payload.items()
        if name != 'B6_pending_text_person_case_broader'
        for item in group['items']
    }
    eligible: list[tuple[int, str]] = []
    for item in b6_items:
        require(
            item.get('other_team') == 'False',
            f'B6 发现未排除的 other_team 项：{item["key"]}',
        )
        require(
            item['key'] not in other_keys,
            f'B6 与其他批次存在键重叠：{item["key"]}',
        )
        canonical: Key = ('csv', RULES, item['key'])
        require(
            canonical not in base_receipts,
            f'B6 包含基底已迁项：{item["key"]}',
        )
        eligible.append((int(item['index']), item['key']))
    expected = [(spec.index, spec.key_str) for spec in SPECS]
    require(
        eligible == expected,
        f'B6 有效清单与 SPECS 不符：{eligible} vs {expected}',
    )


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

        diff_fields = set(spec.rc9_control_diffs)
        for field in ('trigger', 'conditions', 'script', 'options', 'notes'):
            if field in diff_fields:
                require(
                    orig_row.get(field) != stock_row.get(field),
                    f'{rid}.{field} 声明存在 RC9 改动但实际未变化',
                )
            else:
                require(
                    orig_row.get(field) == stock_row.get(field),
                    f'{rid}.{field} 在 RC8 与 RC9 原版间发生未声明变化',
                )

        if rid == 'abyssalLight_dwellerContSel':
            require(
                orig_row.get('conditions') == '$option == abyssalLight_dwellerCont',
                'abyssalLight_dwellerContSel RC8 条件见证不符',
            )
        elif rid in ('TTmarketWeirdModsOutro2a', 'TTmarketWeirdModsOutro2c'):
            require(
                orig_row.get('options') == 'cutCommLink:Cut the link'
                and stock_row.get('options')
                == 'TTmarket_weirdModsFakeCutOut:Cut the link',
                f'{rid} RC8/RC9 选项见证不符',
            )
        elif rid == 'ttContactBribeRep500kAccept':
            require(
                orig_row.get('script') == 'AddRemoveCommodity credits -500000 true\n'
                'AdjustRep $personFaction.id INHOSPITABLE 50\n'
                '$global.didTTrepBribe++',
                'ttContactBribeRep500kAccept RC8 脚本见证不符',
            )
        elif rid == 'ttContactBribeRep1mAccept':
            require(
                orig_row.get('script') == 'AddRemoveCommodity credits -1000000 true\n'
                'AdjustRep $personFaction.id INHOSPITABLE 50\n'
                '$global.didTTrepBribe++',
                'ttContactBribeRep1mAccept RC8 脚本见证不符',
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
    """Verify legacy/stock witnesses and build the 32 approved Approval records."""
    verify_legacy_sources(original, localization, stock, core_dir=core_dir)
    items: list[Approval] = []
    for spec in APPROVED_SPECS:
        stock_row = stock[spec.rule_id]
        loc_row = localization[spec.rule_id]
        translation = compute_translation(
            spec,
            stock_row['text'],
            loc_row['text'],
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
    """Verify all 38 inventory records, 6 held items, and 32-cell exactness."""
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

    for spec in HELD_SPECS:
        key = spec.canonical_key
        require(
            key not in receipts,
            f'#{spec.index} {spec.key_str} 不得写入回执：'
            f'[{spec.held_reason_code}] {spec.reason}',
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
        f'{len(TARGET_KEYS)} 格已核定正文回执必须同时存在或同时留空，'
        f'实际：{len(present)}',
    )

    # Only these sibling logs were migrated by the SetStoryOption batch.
    from para_tranz.temporary_scripts.rc9_story_option_scripts.guards import (
        load_manifest as load_story_options,
    )

    story_logs = {
        item.rule_id: item
        for item in load_story_options().approved
        if item.rule_id in {'gaProbeScavCommBefore', 'gaVIPPirateOpenComm'}
    }
    for rid, expected_ctrl in (RULE_CONTROLS | WITNESS_NEIGHBOR_CONTROLS).items():
        for label, rows in (('RC9 原版', stock), ('覆盖层', overlay)):
            row = rows.get(rid)
            require(row is not None, f'{label} 缺少控制见证规则：{rid}')
            assert row is not None
            for field, expected_val in expected_ctrl.items():
                if rows is overlay and field == 'script' and rid in story_logs:
                    log = story_logs[rid]
                    if log.receipt_key in receipts:
                        require(expected_val == log.source, f'{rid}: 故事选项原文漂移')
                        expected_val = log.translation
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
            expected_zh = compute_translation(spec, s_row['text'], entry.translation)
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


def held_reasons_payload() -> dict[str, object]:
    """Build categorized held-item mapping with explicit canonical keys."""
    return {
        'held_count': len(HELD_SPECS),
        'approved_count': len(APPROVED_SPECS),
        'total_b6_count': len(SPECS),
        'by_reason': {
            code: {
                'label': HELD_REASON_LABELS[code],
                'count': len(specs),
                'keys': [spec.key_str for spec in specs],
                'items': [
                    {
                        'index': spec.index,
                        'key': spec.key_str,
                        'rule_id': spec.rule_id,
                        'reason': spec.reason,
                    }
                    for spec in specs
                ],
            }
            for code, specs in HELD_REASONS_BY_CODE.items()
        },
    }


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

    delta_n = len(APPROVED_SPECS)
    require(
        len(cand_receipts) == len(base_receipts) + delta_n,
        f'写入回执增量应为 +{delta_n}，实际：'
        f'{len(base_receipts)} -> {len(cand_receipts)}',
    )
    require(
        cand_totals['verified_write'] == base_totals['verified_write'] + delta_n
        and cand_totals['pending'] == base_totals['pending'] - delta_n
        and cand_totals.keys() == base_totals.keys()
        and all(
            cand_totals[k] == base_totals[k]
            for k in base_totals
            if k not in ('verified_write', 'pending')
        ),
        f'对账处置变化不符合 +{delta_n} verified_write / -{delta_n} pending：'
        f'{dict(base_totals)} -> {dict(cand_totals)}',
    )
    require(
        cand_pending['same_key_same_source_candidate']
        == base_pending['same_key_same_source_candidate'] - delta_n
        and cand_pending.keys() == base_pending.keys()
        and all(
            cand_pending[k] == base_pending[k]
            for k in base_pending
            if k != 'same_key_same_source_candidate'
        ),
        f'pending 盘点子类变化不符合 -{delta_n} same_key_same_source_candidate：'
        f'{dict(base_pending)} -> {dict(cand_pending)}',
    )

    changed_keys = [k for k in inventory if base_res[k] != cand_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果仅允许更新 {delta_n} 个已核准键，实际变化：{changed_keys}',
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

    held_payload = held_reasons_payload()
    summary = {
        'total': len(inventory),
        'write_receipts': len(cand_receipts),
        'dispositions': dict(cand_totals),
        'pending_inventory_status': dict(cand_pending),
        'held_by_reason': {
            code: [spec.key_str for spec in specs]
            for code, specs in HELD_REASONS_BY_CODE.items()
        },
    }
    dispositions = [
        asdict(inventory[key]) | {'resolution': asdict(result)}
        for key, result in cand_res.items()
    ]
    output_dir.mkdir(parents=True)
    for name, payload in (
        ('summary.json', summary),
        ('mapped-dispositions.json', dispositions),
        ('held-reasons.json', held_payload),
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
