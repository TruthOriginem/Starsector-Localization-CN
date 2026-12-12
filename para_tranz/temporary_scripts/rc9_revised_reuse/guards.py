"""Manifest, guards, lock-handoff, and shared audit hook for rc9_revised_reuse."""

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
from para_tranz.temporary_scripts.rc9_mk1_interrupt import guards as mk1_guards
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

APPROVED = 'approved'
HELD_MARKUP = 'hold_markup'
HELD_EXISTING_LOCK = 'hold_existing_lock'
HELD_UNREACHABLE = 'hold_control_unreachable'

CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')
PENDING_RESOLUTION: dict[str, object] = {
    'status': 'pending',
    'target': None,
    'additional_targets': [],
}


@dataclass(frozen=True)
class ReuseSpec:
    """Single audited clue among the 8+1 rc9_revised_text_terms reuse candidates."""

    index: int
    rule_id: str
    disposition: str
    category: str
    needs_retranslation: bool
    reason: str

    @property
    def key_str(self) -> str:
        return f'rules.csv#{self.rule_id}$text'

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


SPECS: tuple[ReuseSpec, ...] = (
    ReuseSpec(
        index=4529,
        rule_id='CMSNTextSuitedPart1_hegemony',
        disposition=APPROVED,
        category='paragraph_quote_balance',
        needs_retranslation=False,
        reason=(
            'RC9 仅补全 3 段英文成对双引号，词句与语义未变；'
            'RC8 旧译采用同人跨段单对引号，无变量、无标记、无脚本与既有锁，原样复用。'
        ),
    ),
    ReuseSpec(
        index=4551,
        rule_id='CMSNTextSuitedPart1_persean',
        disposition=HELD_MARKUP,
        category='markup_square_brackets',
        needs_retranslation=False,
        reason=(
            'RC9 仅微调 "Hmm. Yes"、"a veto" 与分段引号，语义与旧译一致无需重译；'
            '但旧译含 [联盟宪章] 方括号触发 check_rule_text 标记拦截，'
            '遵循不自行改写且不绕过校验原则，保持 pending 待平台/人审处理括号。'
        ),
    ),
    ReuseSpec(
        index=4562,
        rule_id='CMSNTextSuitedPart1_sindrian_diktat',
        disposition=APPROVED,
        category='paragraph_quote_balance',
        needs_retranslation=False,
        reason=(
            'RC9 仅补全第 1-2 段闭合引号及第 3 段段首引号，词句与语义未变；'
            'RC8 旧译采用同人跨段单对引号，无变量、无标记、无脚本与既有锁，原样复用。'
        ),
    ),
    ReuseSpec(
        index=6685,
        rule_id='gaATGdaudMeeting3c',
        disposition=APPROVED,
        category='duplicate_word_typo_and_score',
        needs_retranslation=False,
        reason=(
            'RC9 正文仅删去重复词笔误 "stares you down at you" -> '
            '"stares down at you"，并在 conditions 补 score:2 消除与 3b 平局；'
            'script 仅派发已入库且无高亮的 gaATGdaudMeeting4，'
            '变量 $playerName 一致，原样复用。'
        ),
    ),
    ReuseSpec(
        index=9435,
        rule_id='defaultJaspisGreeting',
        disposition=APPROVED,
        category='article_insertion',
        needs_retranslation=False,
        reason=(
            'RC9 仅补定冠词 "toward comms feed" -> "toward the comms feed"；'
            'BeginConversation jaspis 与 FireAll PopulateOptions 无正文高亮耦合，'
            '无变量与标记，原样复用。'
        ),
    ),
    ReuseSpec(
        index=9486,
        rule_id='raoWarHero1',
        disposition=APPROVED,
        category='punctuation_dash_to_period',
        needs_retranslation=False,
        reason=(
            'RC9 仅将 "display- for" 改为 "display. For"；'
            '$saidWarHero = true 与 FireAll PopulateOptions 无正文高亮耦合，'
            '无变量与标记，原样复用。'
        ),
    ),
    ReuseSpec(
        index=10861,
        rule_id='sdtuUmbraAskAgentSD',
        disposition=APPROVED,
        category='omitted_phrase_and_option_refresh',
        needs_retranslation=False,
        reason=(
            'RC9 正文仅删去旧译本未译出的 "at first"；script 新增 '
            '$market.sdtu_askedAgentWithSDcom = true 与 FireAll PopulateOptions '
            '用于隐藏 Umbra VIP 选项，SDTUUmbraMakeFleetsHostile 仅调 '
            'MakeNearbyFleetsHostile 置舰队敌对记忆，经 JAR 字节码与原生运行期'
            '实测无 TextPanel/高亮耦合；$HeOrShe(2)/$heOrShe(2) 精确匹配，'
            '原样复用。'
        ),
    ),
    ReuseSpec(
        index=11061,
        rule_id='sdtuPostCaden1',
        disposition=APPROVED,
        category='clarified_full_name',
        needs_retranslation=False,
        reason=(
            'RC9 将 "Rao?" 补全为 "Orcus Rao?"，RC8 旧译已先期译作 "Orcus Rao"；'
            'script 仅调好感与布尔置位（script_is_independent），'
            '无变量与标记，原样复用。'
        ),
    ),
    ReuseSpec(
        index=12920,
        rule_id='gaDHO_mk1explore8interruptC',
        disposition=HELD_EXISTING_LOCK,
        category='homologous_apostrophe_locked_by_mk1_interrupt',
        needs_retranslation=False,
        reason=(
            'RC9 仅修正 "elses\'" -> "else\'s"，旧译语义忠实且通过 check_rule_text，'
            'RC9 新增可达规则 gaDHO_mk1explore8interruptD$text 与之逐字同源；'
            '但既有共享审计钩子 rc9_mk1_interrupt.guards.verify_overlay 仍锁定 '
            'C$text 与 D$text 必须保持原版且禁止写入回执，且 '
            'audit_rc9_data_dispositions.EXTENDED 尚未登记 C$text -> D$text '
            '扩展映射，故本批不绕过校验，保持 pending 待统一锁交接。'
        ),
    ),
)

APPROVED_SPECS: tuple[ReuseSpec, ...] = tuple(
    s for s in SPECS if s.disposition == APPROVED
)
HELD_SPECS: tuple[ReuseSpec, ...] = tuple(s for s in SPECS if s.disposition != APPROVED)
TARGET_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in APPROVED_SPECS)
HELD_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in HELD_SPECS)
ALL_KEYS: tuple[Key, ...] = tuple(s.canonical_key for s in SPECS)
EXPECTED_SITES: tuple[tuple[str, str], ...] = tuple(
    (s.rule_id, 'text') for s in APPROVED_SPECS
)

# Adjacent RC9-new rules checked alongside #12920 C$text.
ADJACENT_MK1_NEW_HELD: tuple[tuple[str, str, str, str], ...] = (
    (
        mk1_guards.INTERRUPT_D_RULE,
        'text',
        HELD_EXISTING_LOCK,
        '与 #12920 C$text 逐字同源且在 RC9 可达（declinedTwice2 score:4），'
        '受 rc9_mk1_interrupt 既有锁保护，待与 C$text 一并交接按 EXTENDED 复用',
    ),
    (
        mk1_guards.INTERRUPT_CALT_RULE,
        'text',
        HELD_UNREACHABLE,
        'RC9 中 $global.gaDHO_declinedTwice2 与 $gaDHO_stage == ABYSS_NO_ELEK '
        '不可兼得，强行同置亦与 D 同为 6 分平局，不可达且永久保持原版',
    ),
    (
        mk1_guards.INTERRUPT_CALT_RULE,
        'options',
        HELD_UNREACHABLE,
        'RC9 中 $global.gaDHO_declinedTwice2 与 $gaDHO_stage == ABYSS_NO_ELEK '
        '不可兼得，不可达且永久保持原版',
    ),
)

RC9_CONTROL_MIGRATIONS: dict[str, dict[str, tuple[str, str]]] = {
    'gaATGdaudMeeting3c': {
        'conditions': (
            'RepLTE $faction.id SUSPICIOUS',
            'RepLTE $faction.id SUSPICIOUS score:2',
        ),
    },
    'sdtuUmbraAskAgentSD': {
        'script': (
            'AdjustRepActivePerson VENGEFUL -10\nFireAll SDTUUmbraMakeFleetsHostile',
            '$market.sdtu_askedAgentWithSDcom = true\n'
            'AdjustRepActivePerson VENGEFUL -10\n'
            'FireAll SDTUUmbraMakeFleetsHostile\n'
            'FireAll PopulateOptions',
        ),
    },
}

ADJACENT_WITNESS_CONTROLS: dict[str, dict[str, str]] = {
    'gaATGdaudMeeting4': {
        'id': 'gaATGdaudMeeting4',
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == gaATG_daudMeeting4',
        'script': '',
    },
    'sdtuUmbraMakeFleetsHostile': {
        'id': 'sdtuUmbraMakeFleetsHostile',
        'trigger': 'SDTUUmbraMakeFleetsHostile',
        'conditions': '',
        'script': 'MakeNearbyFleetsHostile pirates 100000 30 true ',
        'text': '',
        'options': '',
    },
    'sdtuUmbraVIPoptA': {
        'id': 'sdtuUmbraVIPoptA',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$market.id == umbra\n'
            '$personFaction.id == pirates\n'
            '!$market.sdtu_askedAgentWithSDcom\n'
            'PersonIsDefaultMarketPost\n'
            'Call $global.sdtu_ref updateData\n'
            '$sdtu_stage == EXTRACT_AGENT'
        ),
        'script': '',
        'text': '',
    },
    'sdtuUmbraVIPoptB': {
        'id': 'sdtuUmbraVIPoptB',
        'trigger': 'PopulateOptions',
        'conditions': (
            '$market.id == umbra\n'
            '$personFaction.id == pirates\n'
            '!$market.sdtu_askedAgentWithSDcom\n'
            'PersonIsDefaultMarketPost\n'
            'Call $global.sdtu_ref updateData\n'
            '$sdtu_stage == EXTRACT_AGENT\n'
            '!$liedAboutSDTUagent\n'
            '!$expressedSupport'
        ),
        'text': '',
    },
    **{
        rid: dict(expected)
        for rid, expected in mk1_guards.WITNESS_CONTROLS.items()
        if rid
        in (
            'gaDHO_mk1explore8interruptA',
            'gaDHO_mk1explore8interruptC',
            'gaDHO_mk1explore8interruptD',
            'gaDHO_mk1explore8interruptCalt',
            'gaDHO_mk1explore8interruptOutB',
        )
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def _check_spec_invariants() -> None:
    indices = [s.index for s in SPECS]
    rule_ids = [s.rule_id for s in SPECS]
    require(len(SPECS) == 9, f'清单总条数须为 9，实际 {len(SPECS)}')
    require(
        len(set(indices)) == 9 and indices == sorted(indices),
        '清单索引须严格递增且无重复',
    )
    require(len(set(rule_ids)) == 9, '清单规则 ID 不得重复')
    require(len(APPROVED_SPECS) == 7, f'批准复用须为 7 项，实际 {len(APPROVED_SPECS)}')
    require(len(HELD_SPECS) == 2, f'留审/锁定须为 2 项，实际 {len(HELD_SPECS)}')
    require(
        all(not s.needs_retranslation for s in SPECS),
        '9 项中不应混入需语义重译项',
    )


_check_spec_invariants()


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> None:
    """Verify RC8/RC9 texts, control migrations, D/Calt witnesses, and JAR symbols."""
    for spec in SPECS:
        rid = spec.rule_id
        require(
            rid in original and rid in localization and rid in stock,
            f'#{spec.index} {spec.key_str}: 缺少 RC8 原文、旧译或 RC9 原版规则',
        )
        o_row, l_row, s_row = original[rid], localization[rid], stock[rid]
        o_text = o_row.get('text', '')
        s_text = s_row.get('text', '')
        l_text = normalize(l_row.get('text', ''))
        require(
            bool(o_text) and bool(s_text) and bool(l_text),
            f'#{spec.index} {spec.key_str}: 原文或旧译为空',
        )
        require(o_text != s_text, f'#{spec.index} {spec.key_str}: 须属于 RC9 改源正文')
        require(
            l_text != s_text, f'#{spec.index} {spec.key_str}: 旧译不能等于 RC9 原文'
        )
        for label, raw in (
            ('RC8 原文', o_text),
            ('RC8 旧译', l_row.get('text', '')),
            ('RC9 原版', s_text),
        ):
            require(
                not NON_UTF8_ESCAPE_RE.search(raw),
                f'#{spec.index} {spec.key_str}: {label} 存在意外非 UTF-8 字节',
            )

        migrations = RC9_CONTROL_MIGRATIONS.get(rid, {})
        for field in ('trigger', 'conditions', 'script'):
            if field in migrations:
                exp_old, exp_new = migrations[field]
                require(
                    o_row.get(field) == exp_old and s_row.get(field) == exp_new,
                    f'#{spec.index} {spec.key_str}.{field}: RC8->RC9 控制迁移见证不符',
                )
            else:
                require(
                    o_row.get(field) == s_row.get(field),
                    f'#{spec.index} {spec.key_str}.{field}: 预期未变更控制字段发生漂移',
                )

        guard_err = check_rule_text(s_text, l_text)
        if spec.disposition == APPROVED:
            require(
                guard_err is None,
                f'#{spec.index} {spec.key_str}: 未通过正文守卫：{guard_err}',
            )
            require(
                Counter(VARIABLE.findall(s_text)) == Counter(VARIABLE.findall(l_text)),
                f'#{spec.index} {spec.key_str}: 变量拼写或次数与 RC9 不一致',
            )
        elif spec.disposition == HELD_MARKUP:
            require(
                guard_err == '显示文本含控制标记、特殊引号或转义'
                and '[联盟宪章]' in l_text
                and check_rule_text(s_text, l_text.replace('[联盟宪章]', '联盟宪章'))
                is None,
                f'#{spec.index} {spec.key_str}: 预期仅 [联盟宪章] 触发 MARKUP 拦截',
            )
        elif spec.disposition == HELD_EXISTING_LOCK:
            require(
                guard_err is None
                and "elses'" in o_text
                and "else's" in s_text
                and o_text.replace("elses'", "else's") == s_text,
                f"#{spec.index} {spec.key_str}: #12920 仅预期 elses' -> else's 差异",
            )

    for rid in (mk1_guards.INTERRUPT_D_RULE, mk1_guards.INTERRUPT_CALT_RULE):
        require(
            rid not in original and rid not in localization,
            f'RC8 不应存在 RC9 新增规则 {rid}',
        )
        s_row = stock.get(rid)
        require(s_row is not None, f'RC9 原版缺少相邻规则 {rid}')
        assert s_row is not None
        require(
            s_row.get('text') == stock[mk1_guards.INTERRUPT_C_RULE].get('text')
            and s_row.get('options') == mk1_guards.INTERRUPT_STOCK_OPT,
            f'RC9 {rid} 正文或选项与同源 C 规则不一致',
        )

    for rid, expected in ADJACENT_WITNESS_CONTROLS.items():
        s_row = stock.get(rid)
        require(s_row is not None, f'RC9 原版缺少控制见证规则 {rid}')
        assert s_row is not None
        for field, value in expected.items():
            require(
                s_row.get(field) == value,
                f'RC9 原版 {rid}.{field} 控制见证不符',
            )

    if core_dir is not None and (core_dir / 'starfarer.api.jar').is_file():
        with zipfile.ZipFile(core_dir / 'starfarer.api.jar', 'r') as zf:
            hostile_cls = zf.read(
                'com/fs/starfarer/api/impl/campaign/rulecmd/'
                'MakeNearbyFleetsHostile.class'
            )
            for sym in (b'$cfai_makeHostile', b'$sawPlayerTransponderOn'):
                require(
                    sym in hostile_cls,
                    f'MakeNearbyFleetsHostile.class 缺少预期符号 {sym.decode("ascii")}',
                )
            for absent_sym in (b'TextPanel', b'addPara', b'highlight'):
                require(
                    absent_sym not in hostile_cls,
                    f'MakeNearbyFleetsHostile.class 不应包含显示符号 '
                    f'{absent_sym.decode("ascii")}',
                )
            gadho_cls = zf.read(
                'com/fs/starfarer/api/impl/campaign/missions/academy/'
                'GADetectHyperspaceOddity.class'
            )
            for sym in (
                b'ABYSS_NO_ELEK',
                b'$gaDHO_playerMadeElekMad',
                b'$gaDHO_declinedTwice2',
                b'ARRAY_THEN_ABYSS',
                b'INVESTIGATE_SHIP',
            ):
                require(
                    sym in gadho_cls,
                    f'GADetectHyperspaceOddity.class 缺少符号 {sym.decode("ascii")}',
                )


def approvals(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    core_dir: Path | None = None,
) -> list[Approval]:
    """Return the 7 verified Approval items from canonical RC8 translations."""
    verify_legacy_sources(original, localization, stock, core_dir=core_dir)
    items: list[Approval] = []
    for spec in APPROVED_SPECS:
        rid = spec.rule_id
        items.append(
            Approval(
                key=spec.key_str,
                rule_id=rid,
                source=stock[rid]['text'],
                translation=normalize(localization[rid]['text']),
            )
        )
    return items


def verify_lock_handoff(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
) -> None:
    """Confirm #12920/D/Calt lock status and EXTENDED map before or after handoff."""
    mk1_locked = (
        mk1_guards.INTERRUPT_C_TEXT_KEY in mk1_guards.HELD_RECEIPT_KEYS
        and mk1_guards.INTERRUPT_D_TEXT_KEY in mk1_guards.HELD_RECEIPT_KEYS
    )
    extended_has_c_text = mk1_guards.INTERRUPT_C_TEXT_KEY in EXTENDED

    require(
        mk1_guards.INTERRUPT_CALT_TEXT_KEY not in receipts
        and mk1_guards.INTERRUPT_CALT_OPT_KEY not in receipts,
        '不可达规则 gaDHO_mk1explore8interruptCalt 永远不得写入回执',
    )
    require(
        overlay[mk1_guards.INTERRUPT_CALT_RULE].get('text')
        == stock[mk1_guards.INTERRUPT_CALT_RULE].get('text')
        and overlay[mk1_guards.INTERRUPT_CALT_RULE].get('options')
        == stock[mk1_guards.INTERRUPT_CALT_RULE].get('options'),
        '不可达规则 gaDHO_mk1explore8interruptCalt 必须永远保持 RC9 原版',
    )

    if mk1_locked or not extended_has_c_text:
        require(
            mk1_guards.INTERRUPT_C_TEXT_KEY not in receipts
            and mk1_guards.INTERRUPT_D_TEXT_KEY not in receipts,
            '既有锁尚未交接且 EXTENDED 未登记 C$text->D$text，'
            '不得写入 C$text 或 D$text 回执',
        )
        for rid in (mk1_guards.INTERRUPT_C_RULE, mk1_guards.INTERRUPT_D_RULE):
            require(
                overlay[rid].get('text') == stock[rid].get('text'),
                f'{rid}$text 在锁交接前必须保持 RC9 原版',
            )
    else:
        c_in = mk1_guards.INTERRUPT_C_TEXT_KEY in receipts
        d_in = mk1_guards.INTERRUPT_D_TEXT_KEY in receipts
        require(
            c_in == d_in,
            '锁交接后 C$text 与 D$text 必须成对写入或同时留空',
        )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    original: Mapping[str, Mapping[str, str]] | None = None,
    localization: Mapping[str, Mapping[str, str]] | None = None,
    base_overlay: Mapping[str, Mapping[str, str]] | None = None,
) -> bool:
    """Shared tunable audit hook: returns True if the 7-write batch is active.

    Does NOT lock sibling display columns (`script`, `options`) or overlay file
    count, so concurrent or successor batches stay compatible.
    """
    ordered_keys = list(inventory)

    # #4551 must remain unreceipted & stock EN until bracket markup is resolved.
    persean_spec = next(s for s in HELD_SPECS if s.disposition == HELD_MARKUP)
    persean_key = persean_spec.canonical_key
    require(
        0 <= persean_spec.index < len(ordered_keys)
        and ordered_keys[persean_spec.index] == persean_key,
        f'#{persean_spec.index} {persean_spec.key_str}: 盘点索引位置偏离',
    )
    persean_entry = inventory.get(persean_key)
    require(
        persean_entry is not None and persean_entry.status == 'changed_source',
        f'#{persean_spec.index} {persean_spec.key_str}: 盘点状态偏离 changed_source',
    )
    require(
        persean_key not in receipts,
        f'#{persean_spec.index} {persean_spec.key_str}: 含方括号标记拦截，不得写入回执',
    )
    require(
        overlay[persean_spec.rule_id].get('text')
        == stock[persean_spec.rule_id].get('text'),
        f'#{persean_spec.index} {persean_spec.key_str}: 标记留审项必须保持 RC9 原版',
    )
    for ctrl in CONTROL_FIELDS:
        require(
            overlay[persean_spec.rule_id].get(ctrl)
            == stock[persean_spec.rule_id].get(ctrl),
            f'#{persean_spec.index} {persean_spec.key_str}: '
            f'控制字段 {ctrl} 偏离 RC9 原版',
        )

    # #12920 + D/Calt lock handoff check.
    c_spec = next(s for s in HELD_SPECS if s.disposition == HELD_EXISTING_LOCK)
    c_key = c_spec.canonical_key
    require(
        0 <= c_spec.index < len(ordered_keys) and ordered_keys[c_spec.index] == c_key,
        f'#{c_spec.index} {c_spec.key_str}: 盘点索引位置偏离',
    )
    c_entry = inventory.get(c_key)
    require(
        c_entry is not None and c_entry.status == 'changed_source',
        f'#{c_spec.index} {c_spec.key_str}: 盘点状态偏离 changed_source',
    )
    for rid, expected in ADJACENT_WITNESS_CONTROLS.items():
        require(rid in stock and rid in overlay, f'缺少控制见证规则 {rid}')
        for field, value in expected.items():
            require(
                stock[rid].get(field) == value and overlay[rid].get(field) == value,
                f'{rid}.{field}: 相邻控制或留审见证偏离 RC9 原版',
            )
    verify_lock_handoff(stock, overlay, receipts)

    target_set = set(TARGET_KEYS)
    present = target_set & receipts
    if present and present != target_set:
        missing = sorted(k[2] for k in (target_set - present))
        require(
            False,
            f'7 项复用回执不完整（缺失 {len(missing)} 条）：{missing}',
        )
    batch_active = bool(present)

    for spec in APPROVED_SPECS:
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
            normalize(entry.target or '') == s_row.get('text', ''),
            f'#{spec.index} {spec.key_str}: 盘点 target 与 RC9 原版不符',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                o_row.get(ctrl) == s_row.get(ctrl),
                f'#{spec.index} {spec.key_str}: overlay 控制字段 {ctrl} 偏离 RC9 原版',
            )
        canonical_zh = normalize(entry.translation)
        if original is not None and localization is not None:
            loc_norm = normalize(localization[spec.rule_id].get('text', ''))
            require(
                original[spec.rule_id].get('text') == normalize(entry.source)
                and loc_norm == canonical_zh,
                f'#{spec.index} {spec.key_str}: 盘点源值/旧译与工作区源文件不符',
            )
        expected_text = canonical_zh if batch_active else s_row.get('text')
        actual_text = o_row.get('text')
        require(
            actual_text == expected_text,
            f'#{spec.index} {spec.key_str}: overlay 正文与回执状态不符',
        )
        if batch_active:
            assert actual_text is not None
            err = check_rule_text(s_row['text'], actual_text)
            require(err is None, f'#{spec.index} {spec.key_str}: 正文守卫拦截：{err}')
            require(
                Counter(VARIABLE.findall(s_row['text']))
                == Counter(VARIABLE.findall(actual_text)),
                f'#{spec.index} {spec.key_str}: 变量序列或次数与 RC9 不一致',
            )
        if base_overlay is not None and spec.rule_id in base_overlay:
            b_row = base_overlay[spec.rule_id]
            for col in s_row:
                if col != 'text':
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


def verify_terms_no_overlap(terms_dir: Path) -> None:
    """Confirm terms/{draft,recheck}/data/campaign/rules.json exclude all 9+2 clues."""
    forbidden = {s.key_str for s in SPECS} | {
        f'rules.csv#{rid}${field}' for rid, field, _, _ in ADJACENT_MK1_NEW_HELD
    }
    for sub in ('draft', 'recheck'):
        p = terms_dir / sub / 'data/campaign/rules.json'
        require(p.is_file(), f'缺少只读术语草稿文件：{p}')
        entries = json.loads(p.read_text(encoding='utf-8'))
        keys = {str(e.get('key', '')) for e in entries}
        overlap = forbidden & keys
        require(
            not overlap,
            f'terms/{sub} 不得混入本批复用/留审/不可达键：{sorted(overlap)}',
        )


def audit_incremental(
    *,
    inventory_path: Path,
    base_dir: Path,
    base_audit_dir: Path,
    candidate_dir: Path,
    stock_path: Path,
    output: Path,
    terms_dir: Path | None = None,
) -> Path:
    """Verify exact +7 verified_write / -7 pending delta and zero lock violations."""
    output = output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(
        output != temp and output.is_relative_to(temp) and not output.exists(),
        '审计输出必须为尚不存在的 TEMP 目录',
    )
    if terms_dir is not None:
        verify_terms_no_overlap(terms_dir)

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
    require(not was_active, '基底已激活 7 项复用写入')
    is_active = verify_overlay(
        inventory,
        stock_table,
        cand_table,
        cand_receipts,
        base_overlay=base_table,
    )
    require(is_active, '候选层未激活 7 项复用写入')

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

    before_counts = Counter(r.status for r in base_res.values())
    after_counts = Counter(r.status for r in cand_res.values())
    require(
        after_counts['verified_write'] == before_counts['verified_write'] + 7
        and after_counts['pending'] == before_counts['pending'] - 7
        and after_counts.keys() == before_counts.keys()
        and all(
            after_counts[k] == before_counts[k]
            for k in before_counts
            if k not in ('verified_write', 'pending')
        ),
        f'对账处置总数变化不符合 +7 verified_write / -7 pending：'
        f'{dict(before_counts)} -> {dict(after_counts)}',
    )
    changed_keys = [k for k in inventory if base_res[k] != cand_res[k]]
    require(
        changed_keys == list(TARGET_KEYS),
        f'对账结果变化键集合偏离 7 个批准目标：{changed_keys}',
    )
    for key in HELD_KEYS:
        require(
            cand_res[key].status == 'pending',
            f'留审/锁定键 {key[2]} 不得离开 pending 状态',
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
    parser.add_argument('--terms', type=Path, default=None)
    args = parser.parse_args()
    try:
        out = audit_incremental(
            inventory_path=args.inventory,
            base_dir=args.base,
            base_audit_dir=args.base_audit,
            candidate_dir=args.candidate,
            stock_path=args.stock,
            output=args.output,
            terms_dir=args.terms,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(out)


if __name__ == '__main__':
    main()
