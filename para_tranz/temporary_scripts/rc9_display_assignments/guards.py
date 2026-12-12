"""Source, variable, equality, control, and overlay guards for RC9 assignments."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

MANIFEST_PATH = Path(__file__).with_name('manifest.json')
HOLD_CATEGORIES = frozenset({'retranslate', 'control', 'unreachable'})
SUBCAT_SALVAGE = 'script_salvageLeaveText_only'
SUBCAT_GAOP = 'script_gaOp_bizarreProjectStr_only'
EXPECTED_SALVAGE_COUNT = 9
EXPECTED_GAOP_COUNT = 7
EXPECTED_APPROVED_COUNT = 16
EXPECTED_HELD_COUNT = 0
EXPECTED_TOTAL_COUNT = 16

_CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'notes')
_NON_UTF8_RE = re.compile(r'[\udc80-\udcff]')
_EQUALITY_RE = re.compile(
    r'\$(?:salvageLeaveText|gaOp_bizarreProjectStr)\b[ \t]*(?:==|!=)'
)
_DISPLAY_OPTION_LINE = '100:defaultLeave:$salvageLeaveText'

_REQUIRED_SALVAGE_OPEN_RULES = (
    'GS_AI_CORES_open',
    'GS_TRI_TACHYON_open',
    'GS_ADVENTURERS_open',
    'GS_OPIS_open',
    'GS_PIRATES_open',
    'GS_ZGR_MERC_open',
    'GS_ACADEMY_open',
    'sal_default',
    'salRuins_scattered',
)
_SALVAGE_OPTION_CONSUMERS = (
    'sal_defaultLeave1',
    'sal_showRatingAndCostUnable',
    'sal_optionLeave',
)
_REQUIRED_GAOP_RULES = (
    'gaOpPlanetRogueAI',
    'gaOpPlanetRogueAICont',
    'gaOpPlanetRogueAICont2',
    'gaOpPlanetRogueAICont3',
)


@dataclass(frozen=True)
class DisplayAssignmentEntry:
    """Single script display-variable assignment candidate (approved or held)."""

    index: int
    key: str
    rule_id: str
    subcat: str
    variable: str
    trigger: str
    conditions_rc8: str
    conditions_rc9: str
    options_rc8: str
    options_rc9: str
    notes_rc8: str
    notes_rc9: str
    source: str
    translation: str
    expected_display_value: str
    expected_expire: str | None
    approved: bool
    hold_category: str = ''
    reason: str = ''
    non_utf8_bytes: tuple[tuple[str, int], ...] = ()

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key)

    def to_approval(self) -> Approval:
        require(self.approved, f'{self.key}：留审条目不得转为写入 Approval')
        return Approval(
            key=self.key,
            rule_id=self.rule_id,
            source=self.source,
            translation=self.translation,
        )


@dataclass(frozen=True)
class DisplayAssignmentManifest:
    """Validated manifest for the 16 display-assignment script candidates."""

    approved: tuple[DisplayAssignmentEntry, ...]
    held: tuple[DisplayAssignmentEntry, ...]

    @property
    def all_entries(self) -> tuple[DisplayAssignmentEntry, ...]:
        return (*self.approved, *self.held)

    @property
    def approved_keys(self) -> set[Key]:
        return {item.canonical_key for item in self.approved}

    @property
    def held_keys(self) -> set[Key]:
        return {item.canonical_key for item in self.held}


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant fails."""
    if not condition:
        raise ReviewRequired(message)


def _check_non_utf8(entry: DisplayAssignmentEntry, raw_text: str) -> None:
    actual = Counter(_NON_UTF8_RE.findall(raw_text))
    expected = Counter(dict(entry.non_utf8_bytes))
    require(
        actual == expected,
        f'{entry.key}：非 UTF-8 字节计数偏离预期 {dict(expected)} vs {dict(actual)}',
    )


def _extract_assigned_literal(
    line: str, expected_var: str, expected_expire: str | None
) -> str:
    """Parse `<var> = <token>[ <expire>]` matching RC9 Misc.tokenize literal rules."""
    prefix = f'{expected_var} = '
    require(line.startswith(prefix), f'脚本赋值行必须以 {prefix!r} 开头：{line!r}')
    rest = line[len(prefix) :]
    if rest.startswith('"'):
        chars: list[str] = []
        i = 1
        closed = False
        while i < len(rest):
            ch = rest[i]
            if ch == '\\':
                require(i + 1 < len(rest), f'字符串末尾存在悬空转义符：{line!r}')
                chars.append(rest[i + 1])
                i += 2
                continue
            if ch == '"':
                closed = True
                i += 1
                break
            chars.append(ch)
            i += 1
        require(closed, f'字符串引号未闭合：{line!r}')
        tail = rest[i:].strip()
        value = ''.join(chars)
    else:
        parts = rest.split()
        require(1 <= len(parts) <= 2, f'无引号赋值令牌数量异常：{line!r}')
        value = parts[0]
        tail = parts[1] if len(parts) == 2 else ''

    actual_expire = tail if tail else None
    require(
        actual_expire == expected_expire,
        f'过期参数不符：预期 {expected_expire!r}，实际 {actual_expire!r}',
    )
    require('$' not in value, f'赋值显示文本不得含未预期 $ 变量：{value!r}')
    require('\\' not in value, f'解析后的赋值显示文本不得含残留反斜杠：{value!r}')
    return value


def _check_assignment_script(entry: DisplayAssignmentEntry) -> None:
    src_lines = entry.source.split('\n')
    dst_lines = entry.translation.split('\n')
    require(
        len(src_lines) == len(dst_lines),
        f'{entry.key}：脚本行数发生变化（{len(src_lines)} vs {len(dst_lines)}）',
    )
    changed_indices = [
        idx
        for idx, (s_line, d_line) in enumerate(zip(src_lines, dst_lines, strict=True))
        if s_line != d_line
    ]
    require(
        len(changed_indices) == 1,
        f'{entry.key}：仅允许改动 1 行显示变量赋值，实际改动行索引：{changed_indices}',
    )
    assign_idx = changed_indices[0]
    _extract_assigned_literal(
        src_lines[assign_idx], entry.variable, entry.expected_expire
    )
    dst_value = _extract_assigned_literal(
        dst_lines[assign_idx], entry.variable, entry.expected_expire
    )
    require(
        dst_value == entry.expected_display_value,
        f'{entry.key}：赋值文本解析结果与清单不符：'
        f'{dst_value!r} vs {entry.expected_display_value!r}',
    )


def _parse_entry(
    raw: Mapping[str, object], *, approved: bool
) -> DisplayAssignmentEntry:
    raw_bytes = raw.get('non_utf8_bytes') or {}
    require(isinstance(raw_bytes, Mapping), 'non_utf8_bytes 必须为映射')
    assert isinstance(raw_bytes, Mapping)
    byte_pairs: list[tuple[str, int]] = []
    for k, v in raw_bytes.items():
        ch = chr(0xDC00 + int(str(k), 16))
        byte_pairs.append((ch, int(str(v))))

    text_field = 'translation' if approved else 'legacy_translation'
    raw_expire = raw.get('expected_expire')
    expected_expire = None if raw_expire is None else str(raw_expire)
    hold_category = '' if approved else str(raw.get('hold_category', ''))
    reason = '' if approved else str(raw.get('reason', ''))
    entry = DisplayAssignmentEntry(
        index=int(str(raw['index'])),
        key=str(raw['key']),
        rule_id=str(raw['id']),
        subcat=str(raw['subcat']),
        variable=str(raw['variable']),
        trigger=str(raw['trigger']),
        conditions_rc8=str(raw['conditions_rc8']),
        conditions_rc9=str(raw['conditions_rc9']),
        options_rc8=str(raw['options_rc8']),
        options_rc9=str(raw['options_rc9']),
        notes_rc8=str(raw['notes_rc8']),
        notes_rc9=str(raw['notes_rc9']),
        source=str(raw['source']),
        translation=str(raw[text_field]),
        expected_display_value=str(raw['expected_display_value']),
        expected_expire=expected_expire,
        approved=approved,
        hold_category=hold_category,
        reason=reason,
        non_utf8_bytes=tuple(byte_pairs),
    )
    require(
        entry.key == f'rules.csv#{entry.rule_id}$script'
        and entry.subcat in (SUBCAT_SALVAGE, SUBCAT_GAOP)
        and entry.variable
        == (
            '$salvageLeaveText'
            if entry.subcat == SUBCAT_SALVAGE
            else '$gaOp_bizarreProjectStr'
        )
        and bool(entry.source)
        and bool(entry.translation)
        and entry.source != entry.translation,
        f'{entry.key}：清单基本字段无效',
    )
    if approved:
        require(not entry.non_utf8_bytes, f'{entry.key}：核准条目不得含非 UTF-8 字节')
        require(
            not _NON_UTF8_RE.search(entry.translation),
            f'{entry.key}：核准译文含非法非 UTF-8 字节',
        )
        _check_assignment_script(entry)
    else:
        require(
            entry.hold_category in HOLD_CATEGORIES,
            f'{entry.key}：留审分类必须属于 {sorted(HOLD_CATEGORIES)}，'
            f'实际为 {entry.hold_category!r}',
        )
        require(bool(entry.reason), f'{entry.key}：留审条目缺少原因说明')
    return entry


def load_manifest(path: Path = MANIFEST_PATH) -> DisplayAssignmentManifest:
    """Load and validate the 16 RC9 display-assignment entries (9 + 7)."""
    raw = json.loads(path.read_text(encoding='utf-8'))
    approved_raw = raw.get('approved', [])
    held_raw = raw.get('held', [])
    require(
        len(approved_raw) == EXPECTED_APPROVED_COUNT
        and len(held_raw) == EXPECTED_HELD_COUNT
        and raw.get('total_candidates') == EXPECTED_TOTAL_COUNT,
        '清单数量不符（应为 16 核准 + 0 留审 = 16）',
    )
    approved = tuple(_parse_entry(item, approved=True) for item in approved_raw)
    held = tuple(_parse_entry(item, approved=False) for item in held_raw)

    all_entries = (*approved, *held)
    require(
        len({e.key for e in all_entries}) == EXPECTED_TOTAL_COUNT
        and len({e.rule_id for e in all_entries}) == EXPECTED_TOTAL_COUNT
        and len({e.index for e in all_entries}) == EXPECTED_TOTAL_COUNT,
        '清单存在重复键、规则或索引',
    )
    subcat_counts = Counter(e.subcat for e in all_entries)
    require(
        subcat_counts[SUBCAT_SALVAGE] == EXPECTED_SALVAGE_COUNT
        and subcat_counts[SUBCAT_GAOP] == EXPECTED_GAOP_COUNT,
        f'子类别计数不符：{dict(subcat_counts)}',
    )
    return DisplayAssignmentManifest(approved=approved, held=held)


def approvals(path: Path = MANIFEST_PATH) -> list[Approval]:
    """Return Approval records for the approved script display-assignment entries."""
    return [item.to_approval() for item in load_manifest(path).approved]


def _check_no_variable_equality(
    table: Mapping[str, Mapping[str, str]], label: str
) -> None:
    for rid, row in table.items():
        for field in ('conditions', 'script', 'text', 'options'):
            val = row.get(field, '')
            if _EQUALITY_RE.search(val):
                raise ReviewRequired(
                    f'{label} {rid}.{field} 出现显示变量判等，禁止直接复用：{val!r}'
                )


def verify_context_witnesses(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]] | None = None,
) -> None:
    """Verify upstream/downstream consumers and absence of equality checks."""
    _check_no_variable_equality(stock, 'RC9 原版')
    if overlay is not None:
        _check_no_variable_equality(overlay, '隔离层')

    for rid in _REQUIRED_SALVAGE_OPEN_RULES:
        require(rid in stock, f'RC9 原版缺少打捞上游入口见证规则：{rid}')

    for rid in _SALVAGE_OPTION_CONSUMERS:
        s_row = stock.get(rid)
        require(s_row is not None, f'RC9 原版缺少打捞离开选项消费规则：{rid}')
        assert s_row is not None
        require(
            _DISPLAY_OPTION_LINE in s_row.get('options', '').split('\n'),
            f'{rid}：RC9 原版缺少 {_DISPLAY_OPTION_LINE!r}',
        )
        if overlay is not None:
            o_row = overlay.get(rid)
            require(
                o_row is not None
                and _DISPLAY_OPTION_LINE in o_row.get('options', '').split('\n'),
                f'{rid}：隔离层缺少 {_DISPLAY_OPTION_LINE!r}',
            )

    default_leave = stock.get('defaultLeave')
    require(
        default_leave is not None
        and '$option == defaultLeave' in default_leave.get('conditions', '')
        and 'DismissDialog' in default_leave.get('script', ''),
        'defaultLeave：RC9 原版退出控制规则偏离预期',
    )
    ruins_leave = stock.get('salRuins_leaveToMenu')
    require(
        ruins_leave is not None
        and '$option == defaultLeave' in ruins_leave.get('conditions', '')
        and '$leaveGoesToMenu' in ruins_leave.get('conditions', '')
        and 'FireAll PopulateOptions' in ruins_leave.get('script', ''),
        'salRuins_leaveToMenu：RC9 原版废墟返回菜单规则偏离预期',
    )

    for rid in _REQUIRED_GAOP_RULES:
        require(rid in stock, f'RC9 原版缺少研究前哨站见证规则：{rid}')
    cont = stock['gaOpPlanetRogueAICont']
    require(
        'FireBest GAOpUpdateBizarreProject' in cont.get('script', ''),
        'gaOpPlanetRogueAICont：缺少 FireBest GAOpUpdateBizarreProject 派发',
    )
    cont2 = stock['gaOpPlanetRogueAICont2']
    require(
        '$gaOp_bizarreProjectStr' in cont2.get('text', ''),
        'gaOpPlanetRogueAICont2：RC9 原版正文缺少 $gaOp_bizarreProjectStr 展示位点',
    )
    if overlay is not None:
        o_cont2 = overlay.get('gaOpPlanetRogueAICont2')
        require(
            o_cont2 is not None
            and '$gaOp_bizarreProjectStr' in o_cont2.get('text', ''),
            'gaOpPlanetRogueAICont2：隔离层正文缺少 $gaOp_bizarreProjectStr 展示位点',
        )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    manifest: DisplayAssignmentManifest | None = None,
) -> None:
    """Verify RC8/RC9 scripts, control fields, and upstream/downstream witnesses."""
    mf = manifest or load_manifest()
    for entry in mf.all_entries:
        old_row = original.get(entry.rule_id)
        zh_row = translated.get(entry.rule_id)
        rc9_row = stock.get(entry.rule_id)
        require(
            old_row is not None and zh_row is not None and rc9_row is not None,
            f'{entry.key}：缺少 RC8 原版、旧译或 RC9 规则行',
        )
        assert old_row is not None and zh_row is not None and rc9_row is not None
        require(
            old_row.get('script') == entry.source
            and rc9_row.get('script') == entry.source
            and zh_row.get('script') == entry.translation,
            f'{entry.key}：RC8 原文、旧译或 RC9 脚本不符',
        )
        _check_non_utf8(entry, rc9_row.get('script', ''))
        require(
            old_row.get('trigger') == entry.trigger
            and rc9_row.get('trigger') == entry.trigger
            and old_row.get('conditions') == entry.conditions_rc8
            and rc9_row.get('conditions') == entry.conditions_rc9
            and old_row.get('options') == entry.options_rc8
            and rc9_row.get('options') == entry.options_rc9
            and old_row.get('notes') == entry.notes_rc8
            and rc9_row.get('notes') == entry.notes_rc9,
            f'{entry.key}：RC8 与 RC9 控制、条件或选项字段发生变化',
        )
    verify_context_witnesses(stock)


def verify_overlay(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: DisplayAssignmentManifest | None = None,
) -> None:
    """Verify exact script/receipt state for approved and held display assignments.

    Sibling display columns (`text`, `options`) on target rows are intentionally
    not locked to English stock so concurrent or subsequent batches remain compatible.
    """
    mf = manifest or load_manifest()
    present = mf.approved_keys & receipts
    require(
        len(present) in (0, len(mf.approved_keys)),
        f'显示变量赋值核准回执必须全量存在或全量未写，'
        f'实际 {len(present)}/{len(mf.approved_keys)}',
    )
    applied = bool(present)

    verify_context_witnesses(stock, overlay)

    for item in mf.approved:
        s_row = stock.get(item.rule_id)
        o_row = overlay.get(item.rule_id)
        require(s_row is not None and o_row is not None, f'{item.key}：缺少规则行')
        assert s_row is not None and o_row is not None
        require(s_row.get('script') == item.source, f'{item.key}：RC9 原版脚本不符')
        for field in _CONTROL_FIELDS:
            require(
                o_row.get(field) == s_row.get(field),
                f'{item.key}：非显示控制字段 {field} 发生变化',
            )
        expected = item.translation if applied else item.source
        require(
            o_row.get('script') == expected,
            f'{item.key}：隔离层脚本与回执状态不符',
        )

    for h in mf.held:
        require(
            h.canonical_key not in receipts,
            f'{h.key}：留审规则[{h.hold_category}]不得写入回执（{h.reason}）',
        )
        s_row = stock.get(h.rule_id)
        o_row = overlay.get(h.rule_id)
        require(s_row is not None and o_row is not None, f'{h.key}：缺少留审规则行')
        assert s_row is not None and o_row is not None
        require(s_row.get('script') == h.source, f'{h.key}：RC9 原版留审脚本不符')
        _check_non_utf8(h, s_row.get('script', ''))
        for field in _CONTROL_FIELDS:
            require(
                o_row.get(field) == s_row.get(field),
                f'{h.key}：留审规则控制字段 {field} 发生变化',
            )
        require(
            o_row.get('script') == s_row.get('script'),
            f'{h.key}：留审规则[{h.hold_category}]脚本必须保持 RC9 原版英文'
            f'（{h.reason}）',
        )


def verify_audit_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: DisplayAssignmentManifest | None = None,
) -> None:
    """Shared-audit hook checking inventory alignment and exact 16-cell disposition."""
    mf = manifest or load_manifest()
    for entry in mf.all_entries:
        cand = inventory.get(entry.canonical_key)
        require(cand is not None, f'{entry.key}：盘点缺少该键')
        assert cand is not None
        expected_source = normalize(entry.source)
        require(
            cand.status == 'review_rule_action_or_markup'
            and normalize(cand.source) == expected_source
            and normalize(cand.target or '') == expected_source
            and normalize(cand.translation) == normalize(entry.translation),
            f'{entry.key}：盘点状态、原文或旧译witness不符',
        )
    verify_overlay(stock, overlay, receipts, manifest=mf)
