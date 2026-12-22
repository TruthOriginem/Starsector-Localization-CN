"""Strict source, syntax, highlight, and overlay guards for RC9 B5 tooltip scripts."""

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
from para_tranz.temporary_scripts.rule_data_guards import OPTION_ID, VARIABLE
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

MANIFEST_PATH = Path(__file__).with_name('manifest.json')
EXPECTED_APPROVED_COUNT = 39
EXPECTED_HELD_COUNT = 8
EXPECTED_TOTAL_COUNT = 47

_ID = r'[A-Za-z_][A-Za-z_0-9]*'
_SET_TOOLTIP_RE = re.compile(
    rf'^(?P<indent>[ \t]*)SetTooltip[ \t]+(?P<id>{_ID})'
    r'[ \t]+"(?P<label>[^\r\n]*)"(?P<post>[ \t]*)$'
)
_SET_HL_RE = re.compile(
    rf'^(?P<indent>[ \t]*)SetTooltipHighlights[ \t]+(?P<id>{_ID})'
    r'[ \t]+(?P<args>.+?)(?P<post>[ \t]*)$'
)
_SET_HL_ANY_RE = re.compile(r'^[ \t]*SetTooltipHighlights(?:\s|$)')
_HL_ARG_RE = re.compile(r'"((?:[^"\\]|\\.)*)"|(\S+)')
_UNESCAPED_QUOTE_RE = re.compile(r'(?<!\\)"')
_FORBIDDEN_TEXT_MARKUP_RE = re.compile(r'[\[\]{}\^$“”]')
_ALLOWED_ESCAPE_RE = re.compile(r'\\([\\n"])')
_CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'notes')

_SAFE_UNCHANGED_RE = re.compile(
    rf'^(?:'
    rf'SetEnabled[ \t]+{_ID}[ \t]+(?:true|false)'
    rf'|SetShortcut[ \t]+{_ID}[ \t]+"[^"\r\n]*"(?:[ \t]+(?:true|false))?'
    rf'|SetTooltipHighlightColors[ \t]+{_ID}(?:[ \t]+\S+)+'
    rf'|SetTooltipHighlights[ \t]+{_ID}(?:[ \t]+(?:"[^"\r\n]*"|\S+))+'
    rf'|SetTooltipHighlights[ \t]+100'
    rf'|RepairAll'
    rf'|ShowLargePlanet'
    rf'|BarCMD[ \t]+leaveBar'
    rf'|SetTextHighlights[ \t]+\$global\.repairSupplyCost'
    rf'|\$global\.sdtu_umbraAgentCoop[ \t]*=[ \t]*true'
    rf')[ \t]*$'
)


@dataclass(frozen=True)
class TooltipApproval:
    """Approved B5 tooltip script entry with optional pinned conditions diff."""

    index: int
    key: str
    rule_id: str
    subcat: str
    source: str
    translation: str
    conditions_rc8: str | None = None
    conditions_rc9: str | None = None

    def to_approval(self) -> Approval:
        return Approval(
            key=self.key,
            rule_id=self.rule_id,
            source=self.source,
            translation=self.translation,
        )


@dataclass(frozen=True)
class HeldTooltipEntry:
    """Held B5 tooltip script entry that must remain untranslated in RC9."""

    index: int
    key: str
    rule_id: str
    subcat: str
    source: str
    legacy_translation: str
    reason: str


@dataclass(frozen=True)
class TooltipCommand:
    """Single script line witness for approved SetTooltip / SetTooltipHighlights."""

    line_no: int
    kind: str
    before: str
    after: str
    option_id: str
    source_label: str = ''
    target_label: str = ''


@dataclass(frozen=True)
class TooltipManifest:
    """Validated manifest of the 47 B5 tooltip script candidates."""

    approved: tuple[TooltipApproval, ...]
    held: tuple[HeldTooltipEntry, ...]

    @property
    def approved_keys(self) -> set[Key]:
        return {('csv', RULES, item.key) for item in self.approved}

    @property
    def held_keys(self) -> set[Key]:
        return {('csv', RULES, item.key) for item in self.held}


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant fails."""
    if not condition:
        raise ReviewRequired(message)


def _split_hl_args(args_str: str) -> list[str] | None:
    pos = 0
    out: list[str] = []
    n = len(args_str)
    while pos < n:
        while pos < n and args_str[pos] in ' \t':
            pos += 1
        if pos >= n:
            break
        m = _HL_ARG_RE.match(args_str, pos)
        if not m:
            return None
        out.append(m.group(1) if m.group(1) is not None else m.group(2))
        pos = m.end()
    return out


def _check_tooltip_literal(before: str, after: str) -> str | None:
    if not before.strip() or not after.strip():
        return '提示正文为空'
    if _UNESCAPED_QUOTE_RE.search(before) or _UNESCAPED_QUOTE_RE.search(after):
        return '提示正文含未转义双引号'
    if Counter(VARIABLE.findall(before)) != Counter(VARIABLE.findall(after)):
        return '变量拼写或次数不同'
    before_no_var = VARIABLE.sub('', before)
    after_no_var = VARIABLE.sub('', after)
    if _FORBIDDEN_TEXT_MARKUP_RE.search(
        before_no_var
    ) or _FORBIDDEN_TEXT_MARKUP_RE.search(after_no_var):
        return '提示正文含禁止控制标记或特殊引号'
    # Allow only \\, \n, \" escapes, and require identical escape + % counts.
    for raw_text in (before_no_var, after_no_var):
        stripped_esc = _ALLOWED_ESCAPE_RE.sub('', raw_text)
        if '\\' in stripped_esc:
            return '提示正文含非预期反斜杠转义'
    if Counter(_ALLOWED_ESCAPE_RE.findall(before_no_var)) != Counter(
        _ALLOWED_ESCAPE_RE.findall(after_no_var)
    ):
        return '换行或引号转义次数不一致'
    if before_no_var.count('%') != after_no_var.count('%'):
        return '百分号次数不一致'
    return None


def _is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch in ('_', '$')


def _find_with_boundary(haystack: str, needle: str, start: int) -> int:
    pos = start
    while True:
        idx = haystack.find(needle, pos)
        if idx < 0:
            return -1
        end = idx + len(needle)
        left_ok = (
            idx == 0
            or not _is_word_char(needle[0])
            or not _is_word_char(haystack[idx - 1])
        )
        right_ok = (
            end == len(haystack)
            or not _is_word_char(needle[-1])
            or not _is_word_char(haystack[end])
        )
        if left_ok and right_ok:
            return idx
        pos = idx + 1


def check_tooltip_script(before: str, after: str) -> list[TooltipCommand] | None:
    """Validate script edits restricted to SetTooltip and safe SetTooltipHighlights."""
    left = before.split('\n')
    right = after.split('\n')
    if len(left) != len(right):
        return None
    commands: list[TooltipCommand] = []
    tooltips_by_opt: dict[str, str] = {}
    changed_hl: list[tuple[int, str, list[str]]] = []
    changed_count = 0

    for line_no, (old, new) in enumerate(zip(left, right, strict=True), start=1):
        if old == new:
            stripped = old.strip()
            if not stripped or stripped.startswith('#'):
                continue
            tip_m = _SET_TOOLTIP_RE.match(old)
            if tip_m:
                tooltips_by_opt[tip_m['id']] = tip_m['label']
                commands.append(
                    TooltipCommand(
                        line_no=line_no,
                        kind='SetTooltip_unchanged',
                        before=old,
                        after=new,
                        option_id=tip_m['id'],
                    )
                )
                continue
            if not _SAFE_UNCHANGED_RE.match(stripped):
                return None
            commands.append(
                TooltipCommand(
                    line_no=line_no,
                    kind='unchanged',
                    before=old,
                    after=new,
                    option_id='',
                )
            )
            continue

        changed_count += 1
        src_tip = _SET_TOOLTIP_RE.match(old)
        dst_tip = _SET_TOOLTIP_RE.match(new)
        if src_tip and dst_tip:
            if (src_tip['indent'], src_tip['id']) != (dst_tip['indent'], dst_tip['id']):
                return None
            if _check_tooltip_literal(src_tip['label'], dst_tip['label']) is not None:
                return None
            opt_id = src_tip['id']
            tooltips_by_opt[opt_id] = dst_tip['label']
            commands.append(
                TooltipCommand(
                    line_no=line_no,
                    kind='SetTooltip',
                    before=old,
                    after=new,
                    option_id=opt_id,
                    source_label=src_tip['label'],
                    target_label=dst_tip['label'],
                )
            )
            continue

        src_hl = _SET_HL_RE.match(old)
        dst_hl = _SET_HL_RE.match(new)
        if src_hl and dst_hl:
            if (src_hl['indent'], src_hl['id'], src_hl['post']) != (
                dst_hl['indent'],
                dst_hl['id'],
                dst_hl['post'],
            ):
                return None
            opt_id = src_hl['id']
            if not OPTION_ID.fullmatch(opt_id):
                return None
            old_args = _split_hl_args(src_hl['args'])
            new_args = _split_hl_args(dst_hl['args'])
            if not old_args or not new_args or len(old_args) != len(new_args):
                return None
            if Counter(VARIABLE.findall(src_hl['args'])) != Counter(
                VARIABLE.findall(dst_hl['args'])
            ):
                return None
            if any(
                _FORBIDDEN_TEXT_MARKUP_RE.search(VARIABLE.sub('', arg))
                or not arg.strip()
                for arg in new_args
            ):
                return None
            changed_hl.append((line_no, opt_id, new_args))
            commands.append(
                TooltipCommand(
                    line_no=line_no,
                    kind='SetTooltipHighlights',
                    before=old,
                    after=new,
                    option_id=opt_id,
                    source_label=src_hl['args'],
                    target_label=dst_hl['args'],
                )
            )
            continue

        return None

    if not changed_count or not any(c.kind == 'SetTooltip' for c in commands):
        return None
    for _, opt_id, hl_args in changed_hl:
        tip_text = tooltips_by_opt.get(opt_id)
        if tip_text is None:
            return None
        cursor = 0
        for arg in hl_args:
            pos = _find_with_boundary(tip_text, arg, cursor)
            if pos < 0:
                return None
            cursor = pos + len(arg)
    return commands


def load_manifest(path: Path = MANIFEST_PATH) -> TooltipManifest:
    """Load and validate the 39 approved and 8 held B5 tooltip entries."""
    raw = json.loads(path.read_text(encoding='utf-8'))
    approved_raw = raw.get('approved', [])
    held_raw = raw.get('held', [])
    require(
        len(approved_raw) == EXPECTED_APPROVED_COUNT
        and len(held_raw) == EXPECTED_HELD_COUNT
        and raw.get('total_candidates') == EXPECTED_TOTAL_COUNT,
        'B5 提示脚本清单数量不符',
    )
    approved = tuple(
        TooltipApproval(
            index=int(item['index']),
            key=item['key'],
            rule_id=item['id'],
            subcat=item['subcat'],
            source=item['source'],
            translation=item['translation'],
            conditions_rc8=item.get('conditions_rc8'),
            conditions_rc9=item.get('conditions_rc9'),
        )
        for item in approved_raw
    )
    held = tuple(
        HeldTooltipEntry(
            index=int(item['index']),
            key=item['key'],
            rule_id=item['id'],
            subcat=item['subcat'],
            source=item['source'],
            legacy_translation=item['legacy_translation'],
            reason=item['reason'],
        )
        for item in held_raw
    )
    all_keys = [*(a.key for a in approved), *(h.key for h in held)]
    all_ids = [*(a.rule_id for a in approved), *(h.rule_id for h in held)]
    all_indices = [*(a.index for a in approved), *(h.index for h in held)]
    require(
        len(set(all_keys)) == EXPECTED_TOTAL_COUNT
        and len(set(all_ids)) == EXPECTED_TOTAL_COUNT
        and len(set(all_indices)) == EXPECTED_TOTAL_COUNT,
        'B5 提示脚本清单存在重复键、规则或索引',
    )
    for item in approved:
        require(
            item.key == f'rules.csv#{item.rule_id}$script'
            and bool(item.source)
            and bool(item.translation)
            and item.source != item.translation
            and check_tooltip_script(item.source, item.translation) is not None,
            f'核准项未通过脚本守卫：{item.key}',
        )
    for h in held:
        require(
            h.key == f'rules.csv#{h.rule_id}$script'
            and bool(h.source)
            and bool(h.legacy_translation)
            and bool(h.reason),
            f'留审项清单字段缺失：{h.key}',
        )
    return TooltipManifest(approved=approved, held=held)


def approvals(path: Path = MANIFEST_PATH) -> list[Approval]:
    """Return Approval records for the 39 safe tooltip script entries."""
    return [item.to_approval() for item in load_manifest(path).approved]


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    manifest: TooltipManifest | None = None,
) -> None:
    """Verify RC8 source/translation and RC9 control fields for all 47 B5 entries."""
    mf = manifest or load_manifest()
    for item in mf.approved:
        old_row = original.get(item.rule_id)
        zh_row = translated.get(item.rule_id)
        rc9_row = stock.get(item.rule_id)
        require(
            old_row is not None and zh_row is not None and rc9_row is not None,
            f'{item.key}：缺少 RC8 原版、旧译或 RC9 规则行',
        )
        assert old_row is not None and zh_row is not None and rc9_row is not None
        require(
            old_row.get('script') == item.source
            and rc9_row.get('script') == item.source
            and zh_row.get('script') == item.translation,
            f'{item.key}：RC8 原文、旧译或 RC9 原版脚本不符',
        )
        for field in ('id', 'trigger', 'notes'):
            require(
                old_row.get(field) == rc9_row.get(field),
                f'{item.key}：RC9 控制字段 {field} 发生变化',
            )
        if item.conditions_rc8 is not None or item.conditions_rc9 is not None:
            require(
                old_row.get('conditions') == item.conditions_rc8
                and rc9_row.get('conditions') == item.conditions_rc9,
                f'{item.key}：RC9 固定条件迁移见证发生偏离',
            )
        else:
            require(
                old_row.get('conditions') == rc9_row.get('conditions'),
                f'{item.key}：RC9 conditions 发生未预期变化',
            )
    for h in mf.held:
        old_row = original.get(h.rule_id)
        zh_row = translated.get(h.rule_id)
        rc9_row = stock.get(h.rule_id)
        require(
            old_row is not None and zh_row is not None and rc9_row is not None,
            f'{h.key}：留审规则缺少 RC8 原版、旧译或 RC9 规则行',
        )
        assert old_row is not None and zh_row is not None and rc9_row is not None
        require(
            old_row.get('script') == h.source
            and rc9_row.get('script') == h.source
            and zh_row.get('script') == h.legacy_translation,
            f'{h.key}：留审规则原文或旧译witness不符',
        )


def verify_overlay(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    manifest: TooltipManifest | None = None,
) -> None:
    """Verify exact script/receipt state for the 39 safe and 8 held rules.

    Note: Unrelated display columns (`text`, `options`) on the same rules may be
    populated by other batches and are intentionally not pinned to English stock.
    """
    mf = manifest or load_manifest()
    for item in mf.approved:
        key: Key = ('csv', RULES, item.key)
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
        expected = item.translation if key in receipts else item.source
        require(
            o_row.get('script') == expected,
            f'{item.key}：隔离层脚本与回执状态不符',
        )
    for h in mf.held:
        key = ('csv', RULES, h.key)
        require(key not in receipts, f'{h.key}：留审规则不得写入回执（{h.reason}）')
        s_row = stock.get(h.rule_id)
        o_row = overlay.get(h.rule_id)
        require(s_row is not None and o_row is not None, f'{h.key}：缺少留审规则行')
        assert s_row is not None and o_row is not None
        require(
            s_row.get('script') == h.source and o_row.get('script') == h.source,
            f'{h.key}：留审规则脚本必须保持 RC9 原版英文（{h.reason}）',
        )


def verify_audit_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    manifest: TooltipManifest | None = None,
) -> None:
    """Audit hook verifying inventory alignment plus exact script/receipt state."""
    mf = manifest or load_manifest()
    for entry in (*mf.approved, *mf.held):
        key: Key = ('csv', RULES, entry.key)
        cand = inventory.get(key)
        require(cand is not None, f'{entry.key}：USE 盘点缺少该键')
        assert cand is not None
        expected_inv_source = normalize(entry.source).replace('\\n', '^n')
        require(
            cand.status == 'review_rule_action_or_markup'
            and normalize(cand.source) == expected_inv_source
            and normalize(cand.target or '') == expected_inv_source,
            f'{entry.key}：USE 盘点状态或原文不符',
        )
    verify_overlay(stock, overlay, receipts, manifest=mf)
