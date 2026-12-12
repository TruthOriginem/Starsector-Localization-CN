"""Manifest, per-command guards, and audit hooks for 19 followup script clues."""

from __future__ import annotations

import argparse
import csv
import json
import re
import tempfile
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal, cast

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    Closure,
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
    MARKUP,
    VARIABLE,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)

Key = tuple[str, str, str]
Disposition = Literal['approved', 'held']
ScriptKind = Literal[
    'wait_assignment',
    'addtext_story_option',
    'set_option_text',
    'make_other_fleet_do_thing',
    'set_story_option',
    'apply_cr_damage',
    'show_map_marker',
    'addtext_no_space',
    'var_and_story_option',
]

MANIFEST_PATH = Path(__file__).with_name('manifest.json')
CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')
_UNESCAPED_QUOTE_RE = re.compile(r'(?<!\\)"')
_ESCAPE_SEQ_RE = re.compile(r'\\.')
_SOURCE_ALLOWED_ESCAPES = frozenset({r'\"', r'\n', r'\''})
_ZH_ALLOWED_ESCAPES = frozenset({r'\"', r'\n'})

_ID_RE = r'[A-Za-z_][A-Za-z_0-9]*'
_LIT = r'(?P<text>(?:[^"\\]|\\.)*)'

_WAIT_RE = re.compile(
    rf'^(?P<head>[ \t]*Wait[ \t]+\S+[ \t]+\S+[ \t]+\S+[ \t]+\S+[ \t]+\S+[ \t]+")'
    rf'{_LIT}(?P<tail>"[ \t]*)\Z'
)
_GIVE_ASSIGNMENT_RE = re.compile(
    rf'^(?P<head>[ \t]*GiveOtherFleetAssignment[ \t]+\S+[ \t]+\S+[ \t]+")'
    rf'{_LIT}(?P<tail>"(?:[ \t]+\S+)?[ \t]*)\Z'
)
_ADD_TEXT_RE = re.compile(
    rf'^(?P<head>[ \t]*AddText[ \t]+"){_LIT}(?P<tail>"(?:[ \t]+\S+)?[ \t]*)\Z'
)
_SET_STORY_OPTION_RE = re.compile(
    rf'^(?P<head>[ \t]*SetStoryOption[ \t]+\S+[ \t]+(?:\d+[ \t]+\S+[ \t]+)?\S+[ \t]+")'
    rf'{_LIT}(?P<tail>"[ \t]*)\Z'
)
_SET_OPTION_TEXT_RE = re.compile(
    rf'^(?P<head>[ \t]*SetOptionText[ \t]+{_ID_RE}[ \t]+"){_LIT}(?P<tail>"[ \t]*)\Z'
)
_MAKE_DO_THING_RE = re.compile(
    rf'^(?P<head>[ \t]*MakeOtherFleetDoThing[ \t]+\S+[ \t]+\S+[ \t]+")'
    rf'{_LIT}(?P<tail>"(?:[ \t]+\S+)?[ \t]*)\Z'
)
_APPLY_CR_DAMAGE_RE = re.compile(
    rf'^(?P<head>[ \t]*ApplyCRDamage[ \t]+\S+[ \t]+\S+[ \t]+\S+[ \t]+")'
    rf'{_LIT}(?P<tail>"[ \t]*)\Z'
)
_SHOW_MAP_MARKER_RE = re.compile(
    rf'^(?P<head>[ \t]*ShowMapMarker[ \t]+\S+[ \t]+\S+[ \t]+")'
    rf'{_LIT}(?P<tail>"[ \t]*)\Z'
)

KIND_PATTERNS: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
    'wait_assignment': (
        ('Wait', _WAIT_RE),
        ('GiveOtherFleetAssignment', _GIVE_ASSIGNMENT_RE),
    ),
    'addtext_story_option': (
        ('AddText', _ADD_TEXT_RE),
        ('SetStoryOption', _SET_STORY_OPTION_RE),
    ),
    'set_option_text': (('SetOptionText', _SET_OPTION_TEXT_RE),),
    'make_other_fleet_do_thing': (('MakeOtherFleetDoThing', _MAKE_DO_THING_RE),),
    'set_story_option': (('SetStoryOption', _SET_STORY_OPTION_RE),),
    'apply_cr_damage': (('ApplyCRDamage', _APPLY_CR_DAMAGE_RE),),
    'show_map_marker': (('ShowMapMarker', _SHOW_MAP_MARKER_RE),),
}


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant is violated."""
    if not condition:
        raise ReviewRequired(message)


@dataclass(frozen=True)
class ScriptReuseSpec:
    """Audit record and legacy witness for one followup $script clue."""

    index: int
    key_str: str
    rule_id: str
    disposition: Disposition
    kind: ScriptKind
    trigger: str
    conditions: str
    notes: str
    same_row_text_state: str
    same_row_options_state: str
    paired_keys: tuple[str, ...]
    rc8_source_script: str
    rc8_translation_script: str
    rc9_stock_script: str
    proposed_script: str | None
    hold_category: str = ''
    hold_reason: str = ''
    command_families: tuple[str, ...] = ()
    dispatch_note: str = ''
    visibility_note: str = ''
    semantic_note: str = ''
    lock_note: str = ''

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key_str)


def _to_spec(raw: Mapping[str, Any]) -> ScriptReuseSpec:
    disposition = cast(Disposition, raw['disposition'])
    require(disposition in ('approved', 'held'), f'未知处置：{disposition}')
    return ScriptReuseSpec(
        index=int(raw['index']),
        key_str=str(raw['key']),
        rule_id=str(raw['rule_id']),
        disposition=disposition,
        kind=cast(ScriptKind, raw['kind']),
        trigger=str(raw['trigger']),
        conditions=str(raw['conditions']),
        notes=str(raw['notes']),
        same_row_text_state=str(raw['same_row_text_state']),
        same_row_options_state=str(raw['same_row_options_state']),
        paired_keys=tuple(str(x) for x in raw.get('paired_keys', ())),
        rc8_source_script=str(raw['rc8_source_script']),
        rc8_translation_script=str(raw['rc8_translation_script']),
        rc9_stock_script=str(raw['rc9_stock_script']),
        proposed_script=(
            str(raw['proposed_script'])
            if raw.get('proposed_script') is not None
            else None
        ),
        hold_category=str(raw.get('hold_category', '')),
        hold_reason=str(raw.get('hold_reason', '')),
        command_families=tuple(str(x) for x in raw.get('command_families', ())),
        dispatch_note=str(raw.get('dispatch_note', '')),
        visibility_note=str(raw.get('visibility_note', '')),
        semantic_note=str(raw.get('semantic_note', '')),
        lock_note=str(raw.get('lock_note', '')),
    )


def load_specs(
    path: Path = MANIFEST_PATH,
) -> tuple[tuple[ScriptReuseSpec, ...], tuple[ScriptReuseSpec, ...]]:
    """Load and validate frozen approved and held specs from manifest.json."""
    payload = json.loads(path.read_text(encoding='utf-8'))
    approved = tuple(_to_spec(row) for row in payload['approved'])
    held = tuple(_to_spec(row) for row in payload['held'])
    require(
        payload.get('approved_count') == len(approved)
        and payload.get('held_count') == len(held)
        and all(s.disposition == 'approved' for s in approved)
        and all(s.disposition == 'held' for s in held),
        '清单计数与条目数不一致',
    )
    return approved, held


def _check_display_literal(before: str, after: str) -> str | None:
    if not before.strip() or not after.strip():
        return '显示参数不能为空'
    if before == after:
        return '显示参数未发生翻译改写'
    if _UNESCAPED_QUOTE_RE.search(before) or _UNESCAPED_QUOTE_RE.search(after):
        return '显示参数含未转义双引号'
    if (before[:1] == ' ') != (after[:1] == ' ') or (
        (before[-1:] == ' ') != (after[-1:] == ' ')
    ):
        return '显示参数首尾空白字符变化'
    if before.startswith(r'\"') != after.startswith(r'\"'):
        return '句首转义引号边界不一致'
    if before.endswith(r'\"') != after.endswith(r'\"'):
        return '句末转义引号边界不一致'

    b_esc = set(_ESCAPE_SEQ_RE.findall(before))
    a_esc = set(_ESCAPE_SEQ_RE.findall(after))
    if b_esc - _SOURCE_ALLOWED_ESCAPES:
        return f'原文含未批准转义：{sorted(b_esc)}'
    if a_esc - _ZH_ALLOWED_ESCAPES:
        return f'译文含未批准转义：{sorted(a_esc)}'
    if r'\"' in a_esc and r'\"' not in b_esc:
        return '译文意外引入转义双引号'

    b_clean = before.replace(r'\"', '').replace(r'\'', "'").replace(r'\n', '\n')
    a_clean = after.replace(r'\"', '').replace(r'\n', '\n')
    if not a_clean.strip():
        return '译文剥离引号后为空'
    if Counter(VARIABLE.findall(b_clean)) != Counter(VARIABLE.findall(a_clean)):
        return '显示参数变量拼写或次数不一致'
    if MARKUP.search(VARIABLE.sub('', b_clean) + VARIABLE.sub('', a_clean)):
        return '显示文本含控制标记、特殊引号或非法转义'
    return None


def check_reused_script(kind: str, before: str, after: str | None) -> str | None:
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

    patterns = KIND_PATTERNS.get(kind)
    if patterns is None:
        return f'未授权的核准脚本类别：{kind}'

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

        matched = False
        for cmd_name, pat in patterns:
            bm = pat.fullmatch(b_line)
            am = pat.fullmatch(a_line)
            if bm is None or am is None:
                continue
            if bm['head'] != am['head'] or bm['tail'] != am['tail']:
                return f'{cmd_name} 命令前缀、控制参数或尾参数发生漂移'
            if err := _check_display_literal(bm['text'], am['text']):
                return f'{cmd_name}: {err}'
            matched = True
            break
        if not matched:
            return f'非授权脚本行被修改：{b_line!r} -> {a_line!r}'

    if changed_lines == 0:
        return '脚本未修改任何显示行'
    return None


APPROVED_SPECS, HELD_SPECS = load_specs()
SPECS: tuple[ScriptReuseSpec, ...] = tuple(
    sorted((*APPROVED_SPECS, *HELD_SPECS), key=lambda s: s.index)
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
    require(len(SPECS) == 19, f'线索清单总条数须为 19，实际 {len(SPECS)}')
    require(len(APPROVED_SPECS) == 15, f'核准条目须为 15，实际 {len(APPROVED_SPECS)}')
    require(len(HELD_SPECS) == 4, f'留审条目须为 4，实际 {len(HELD_SPECS)}')
    require(
        len(set(indices)) == 19 and indices == sorted(indices),
        '线索索引须严格递增且无重复',
    )
    require(len(set(rule_ids)) == 19, '线索规则 ID 不得重复')
    for spec in SPECS:
        require(
            spec.key_str == f'rules.csv#{spec.rule_id}$script'
            and spec.rc8_source_script == spec.rc9_stock_script,
            f'{spec.key_str}: 规范键名不匹配',
        )
        if spec.disposition == 'approved':
            require(
                spec.proposed_script is not None
                and spec.proposed_script
                == spec.rc8_translation_script
                != spec.rc9_stock_script,
                f'{spec.key_str}: 已核准条目必须具备非空且不同于 RC9 的脚本',
            )
            err = check_reused_script(
                spec.kind, spec.rc9_stock_script, spec.proposed_script
            )
            require(err is None, f'{spec.key_str}: 清单脚本未通过守卫：{err}')
        else:
            require(
                spec.proposed_script is None
                and bool(spec.hold_reason)
                and bool(spec.hold_category),
                f'{spec.key_str}: 留审条目不得携带替换脚本且须写明分类和原因',
            )


_check_spec_invariants()


REVIEW_INDEXES = frozenset({1357, 7440, 7443})


def verify_terms_disjoint(
    terms_dirs: Path | Sequence[Path],
    *,
    specs: tuple[ScriptReuseSpec, ...] = SPECS,
) -> None:
    """Allow only the complete three-key empty recheck, or a pre-review baseline."""
    dirs = (terms_dirs,) if isinstance(terms_dirs, Path) else tuple(terms_dirs)
    reviewed = {
        s.key_str: s.rc9_stock_script
        for s in specs
        if s.disposition == 'held' and s.index in REVIEW_INDEXES
    }
    scope = {s.key_str for s in specs}
    for terms_dir in dirs:
        seen: set[str] = set()
        for sub in ('draft', 'recheck'):
            path = terms_dir / sub / 'data' / 'campaign' / 'rules.json'
            require(path.is_file(), f'缺少只读 terms 导出清单：{path}')
            for row in json.loads(path.read_text(encoding='utf-8')):
                key = row['key']
                if key not in scope:
                    continue
                require(
                    sub == 'recheck'
                    and key in reviewed
                    and key not in seen
                    and row.get('original') == reviewed[key]
                    and row.get('stage') == 0
                    and row.get('translation') == '',
                    f'{path}: 非授权脚本或复审内容漂移：{key}',
                )
                seen.add(key)
        require(not seen or seen == reviewed.keys(), f'{terms_dir}: 三格脚本复审缺项')


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    specs: tuple[ScriptReuseSpec, ...] = SPECS,
    terms_dirs: Path | Sequence[Path] | None = None,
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
            spec_val = spec.rule_id if ctrl == 'id' else getattr(spec, ctrl)
            require(
                o_row.get(ctrl) == s_row.get(ctrl) == spec_val,
                f'#{spec.index} {spec.key_str}.{ctrl}: RC8 与 RC9 控制字段漂移',
            )
    if terms_dirs is not None:
        verify_terms_disjoint(terms_dirs, specs=specs)


def approvals(
    original: Mapping[str, Mapping[str, str]],
    localization: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    specs: tuple[ScriptReuseSpec, ...] = SPECS,
    terms_dirs: Path | Sequence[Path] | None = None,
) -> list[Approval]:
    """Return verified Approval items for all 15 approved clues."""
    verify_legacy_sources(
        original, localization, stock, specs=specs, terms_dirs=terms_dirs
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
    """Audit hook: accepts all-old-unapplied (False) or approved-applied (True).

    Rejects partial receipts, held-item writes, control/script drifts, and
    successor-compatible: does NOT lock sibling display columns (`text`,
    `options`) or overlay file counts.
    """
    ordered_keys = list(inventory)
    approved = tuple(s for s in specs if s.disposition == 'approved')

    target_set = {s.canonical_key for s in approved}
    present = target_set & receipts
    if present and present != target_set:
        missing = sorted(k[2] for k in (target_set - present))
        require(
            False,
            f'脚本复用回执不完整（缺失 {len(missing)} 条）：{missing[:3]}',
        )
    batch_active = bool(present)

    for spec in specs:
        key = spec.canonical_key
        require(
            0 <= spec.index < len(ordered_keys) and ordered_keys[spec.index] == key,
            f'#{spec.index} {spec.key_str}: 盘点索引位置偏离',
        )
        entry = inventory[key]
        require(
            entry.status == 'review_rule_action_or_markup'
            and normalize(entry.source) == spec.rc8_source_script
            and normalize(entry.translation) == spec.rc8_translation_script
            and normalize(entry.target or '') == spec.rc9_stock_script,
            f'#{spec.index} {spec.key_str}: 盘点状态、原文或旧译偏离见证',
        )
        s_row = stock.get(spec.rule_id)
        o_row = overlay.get(spec.rule_id)
        require(s_row is not None and o_row is not None, f'{spec.key_str}: 缺少规则')
        assert s_row is not None and o_row is not None
        require(
            s_row.get('script') == spec.rc9_stock_script,
            f'{spec.key_str}: RC9 原版脚本偏离见证',
        )
        for ctrl in CONTROL_FIELDS:
            expected = spec.rule_id if ctrl == 'id' else getattr(spec, ctrl)
            require(
                o_row.get(ctrl) == s_row.get(ctrl) == expected,
                f'{spec.key_str}.{ctrl}: 控制字段偏离见证',
            )
        if spec.disposition == 'held':
            require(
                key not in receipts and o_row.get('script') == spec.rc9_stock_script,
                f'{spec.key_str}: 留审脚本不得写入（{spec.hold_reason}）',
            )
            continue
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
    candidate_dir: Path,
    stock_path: Path,
    output: Path,
    base_audit_dir: Path | None = None,
    relocated: Mapping[Key, tuple[Key, ...]] | None = None,
    closures: dict[Key, Closure] | None = None,
    extended: Mapping[Key, tuple[Key, ...]] | None = None,
) -> Path:
    """Verify exact +15 verified_write / -15 pending delta and held items."""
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

    eff_relocated = RELOCATED if relocated is None else relocated
    eff_closures = known_closures() if closures is None else closures
    eff_extended = EXTENDED if extended is None else extended
    base_res = reconcile(
        inventory, base_receipts, eff_relocated, eff_closures, eff_extended
    )
    cand_res = reconcile(
        inventory, cand_receipts, eff_relocated, eff_closures, eff_extended
    )

    if base_audit_dir is not None:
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
    parser.add_argument('--base-audit', type=Path, default=None)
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
