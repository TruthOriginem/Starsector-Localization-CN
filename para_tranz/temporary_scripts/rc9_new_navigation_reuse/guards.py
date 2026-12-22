"""Manifest, line-level guards, historical lock checks, and audit entrypoints."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    EXTENDED,
    RELOCATED,
    STANDFAST_VSDC_RULES,
    known_closures,
    read_inventory,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_elek_comms import guards as elek_guards
from para_tranz.temporary_scripts.rc9_mk1_interrupt import guards as mk1_guards
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_options,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)
from para_tranz.utils.util import contains_chinese

Key = tuple[str, str, str]
Rows = Mapping[str, Mapping[str, str]]

MANIFEST_PATH = Path(__file__).with_name('manifest.json')
EXPECTED_APPROVED_COUNT = 104
EXPECTED_LOCKED_COUNT = 5
EXPECTED_HOLD_COUNT = 15
EXPECTED_TOTAL_COUNT = 124
EXPECTED_BATCH_COUNTS = {
    'D': {'approved': 49, 'locked': 2, 'hold': 11},
    'E': {'approved': 55, 'locked': 3, 'hold': 4},
}

LOCK_DISPOSITIONS = frozenset({'hold_existing_lock', 'hold_control_unreachable'})
CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')
NON_OPTION_DISPLAY_FIELDS: tuple[str, ...] = ('script', 'text')
OPTION_LINE_RE = re.compile(r'^((?:[0-9]+:)?)([A-Za-z0-9_]+):([^\r\n]+)$')
NON_UTF8_ESCAPE_RE = re.compile(r'[\udc80-\udcff]')

HISTORICAL_LOCKED_KEYS: frozenset[str] = frozenset(
    {
        'rules.csv#standfastShrineLeave$options',
        'rules.csv#standfastVSDCOfferDoneB$options',
        'rules.csv#gaDHO_mk1explore8interruptCalt$options',
        'rules.csv#gaDHOvisitElekCommsStart2$options',
        'rules.csv#gaDHOvisitElekCommsStart2B$options',
    }
)


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant fails."""
    if not condition:
        raise ReviewRequired(message)


@dataclass(frozen=True)
class LineMapping:
    """Line-level mapping from one RC9 option line to a verified donor line."""

    priority: str
    option_id: str
    source_label: str
    donor_option_id: str
    donor_label: str
    translated_label: str


@dataclass(frozen=True)
class NavigationReuseEntry:
    """Single approved RC9-new navigation option reuse candidate."""

    key: str
    rule_id: str
    source_batch: str
    original_decision: str
    disposition: str
    donor_key: str
    donor_rule_id: str
    donor_source: str
    donor_translation: str
    expected_source: str
    expected_translation: str
    line_mappings: tuple[LineMapping, ...]
    reason: str
    hint: str

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key)

    @property
    def donor_canonical_key(self) -> Key:
        return ('csv', RULES, self.donor_key)

    def to_approval(self) -> Approval:
        return Approval(
            key=self.key,
            rule_id=self.rule_id,
            source=self.expected_source,
            translation=self.expected_translation,
        )


@dataclass(frozen=True)
class NavigationHoldEntry:
    """Single non-reused (historically locked or held) RC9 navigation item."""

    key: str
    rule_id: str
    source_batch: str
    original_decision: str
    disposition: str
    lock_guard: str
    donor_key: str | None
    expected_source: str
    reason: str
    hint: str
    original_reason: str = ''

    @property
    def canonical_key(self) -> Key:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class NavigationReuseManifest:
    """Validated manifest covering all 124 audited D/E reuse & hold items."""

    version: str
    approved: tuple[NavigationReuseEntry, ...]
    locked: tuple[NavigationHoldEntry, ...]
    held: tuple[NavigationHoldEntry, ...]

    @property
    def non_approved(self) -> tuple[NavigationHoldEntry, ...]:
        return (*self.locked, *self.held)

    @property
    def all_keys(self) -> frozenset[str]:
        return frozenset(
            [e.key for e in self.approved] + [e.key for e in self.non_approved]
        )

    @property
    def approved_by_rule(self) -> dict[str, NavigationReuseEntry]:
        return {e.rule_id: e for e in self.approved}

    @property
    def non_approved_by_rule(self) -> dict[str, NavigationHoldEntry]:
        return {e.rule_id: e for e in self.non_approved}


def parse_option_lines(raw: str, *, context: str) -> tuple[tuple[str, str, str], ...]:
    """Strictly parse non-comment, non-blank option lines as (priority, id, label)."""
    require(bool(raw), f'{context}: 选项文本为空')
    require(raw == raw.strip(), f'{context}: 选项首尾存在多余空白字符: {raw!r}')
    require('\r' not in raw, f'{context}: 存在未归一化 CR 字符')
    require(
        not NON_UTF8_ESCAPE_RE.search(raw),
        f'{context}: 存在非 UTF-8 转义字节',
    )
    parsed: list[tuple[str, str, str]] = []
    for raw_line in raw.split('\n'):
        require(
            bool(raw_line) and raw_line == raw_line.strip(),
            f'{context}: 存在空行或行首尾多余空白: {raw!r}',
        )
        require(
            not raw_line.startswith('#'),
            f'{context}: 不允许注释行参与自动复用: {raw_line!r}',
        )
        match = OPTION_LINE_RE.fullmatch(raw_line)
        require(match is not None, f'{context}: 选项格式无效: {raw_line!r}')
        assert match is not None
        parsed.append((match.group(1), match.group(2), match.group(3)))
    return tuple(parsed)


def derive_translation_from_donor(
    target_source: str,
    donor_source: str,
    donor_translation: str,
    *,
    key: str,
) -> tuple[str, tuple[LineMapping, ...]]:
    """Derive target options translation line-by-line from a verified donor."""
    donor_src_lines = parse_option_lines(donor_source, context=f'{key} donor_source')
    donor_dst_lines = parse_option_lines(
        donor_translation, context=f'{key} donor_translation'
    )
    require(
        len(donor_src_lines) == len(donor_dst_lines),
        f'{key}: 来源译文行数与原文不一致',
    )
    require(
        check_options(donor_source, donor_translation) is None,
        f'{key}: 来源本身未通过 check_options 校验',
    )
    donor_map: dict[str, tuple[str, str]] = {}
    for (s_prio, s_oid, s_lbl), (t_prio, t_oid, t_lbl) in zip(
        donor_src_lines, donor_dst_lines, strict=True
    ):
        require(
            s_prio == t_prio and s_oid == t_oid,
            f'{key}: 来源译文改动了优先级或选项 ID '
            f'({s_prio}{s_oid} vs {t_prio}{t_oid})',
        )
        require(
            contains_chinese(t_lbl),
            f'{key}: 来源译文不含中文，不可复用: {t_lbl!r}',
        )
        if s_lbl in donor_map:
            require(
                donor_map[s_lbl][1] == t_lbl,
                f'{key}: 同一来源内部对 {s_lbl!r} 存在不同译文',
            )
        else:
            donor_map[s_lbl] = (s_oid, t_lbl)

    target_lines = parse_option_lines(target_source, context=key)
    mappings: list[LineMapping] = []
    out_lines: list[str] = []
    for prio, oid, lbl in target_lines:
        require(
            lbl in donor_map,
            f'{key}: 目标标签 {lbl!r} 不在来源 {donor_map.keys()} 中',
        )
        donor_oid, zh_lbl = donor_map[lbl]
        require(
            VARIABLE.findall(lbl) == VARIABLE.findall(zh_lbl),
            f'{key}: 变量计数或顺序不匹配 ({lbl!r} vs {zh_lbl!r})',
        )
        require(
            lbl.count('"') == zh_lbl.count('"'),
            f'{key}: 引号计数不匹配 ({lbl!r} vs {zh_lbl!r})',
        )
        mappings.append(
            LineMapping(
                priority=prio,
                option_id=oid,
                source_label=lbl,
                donor_option_id=donor_oid,
                donor_label=lbl,
                translated_label=zh_lbl,
            )
        )
        out_lines.append(f'{prio}{oid}:{zh_lbl}')

    derived = '\n'.join(out_lines)
    err = check_options(target_source, derived)
    require(err is None, f'{key}: check_options 失败: {err}')
    return derived, tuple(mappings)


def _parse_line_mappings(raw_list: object, *, key: str) -> tuple[LineMapping, ...]:
    require(
        isinstance(raw_list, list) and bool(raw_list),
        f'{key}: line_mappings 必须为非空列表',
    )
    assert isinstance(raw_list, list)
    items: list[LineMapping] = []
    for raw in raw_list:
        require(isinstance(raw, Mapping), f'{key}: line_mappings 元素必须为映射')
        assert isinstance(raw, Mapping)
        items.append(
            LineMapping(
                priority=str(raw['priority']),
                option_id=str(raw['option_id']),
                source_label=str(raw['source_label']),
                donor_option_id=str(raw['donor_option_id']),
                donor_label=str(raw['donor_label']),
                translated_label=str(raw['translated_label']),
            )
        )
    return tuple(items)


def load_manifest(path: Path = MANIFEST_PATH) -> NavigationReuseManifest:
    """Load and validate the self-contained 124-item reuse/hold manifest."""
    raw = json.loads(path.read_text(encoding='utf-8'))
    require(isinstance(raw, Mapping), 'manifest 顶层必须为对象')
    assert isinstance(raw, Mapping)
    version = str(raw.get('version', ''))
    require(version == '0.98.5a-RC9', f'manifest 版本异常: {version!r}')

    approved_raw = raw.get('approved', [])
    locked_raw = raw.get('locked', [])
    held_raw = raw.get('held', [])
    require(
        isinstance(approved_raw, list)
        and isinstance(locked_raw, list)
        and isinstance(held_raw, list)
        and len(approved_raw) == EXPECTED_APPROVED_COUNT
        and len(locked_raw) == EXPECTED_LOCKED_COUNT
        and len(held_raw) == EXPECTED_HOLD_COUNT,
        'manifest 条目总数偏离预期 (104 approved + 5 locked + 15 hold = 124)',
    )

    approved: list[NavigationReuseEntry] = []
    for item in approved_raw:
        key = str(item['key'])
        rid = str(item['rule_id'])
        require(key == f'rules.csv#{rid}$options', f'{key}: 键格式异常')
        require(
            item.get('disposition') == 'approved'
            and item.get('original_decision') == 'reuse'
            and item.get('source_batch') in ('D', 'E'),
            f'{key}: approved 条目元信息异常',
        )
        require(
            key not in HISTORICAL_LOCKED_KEYS,
            f'{key}: 命中历史专题锁，禁止列入 approved',
        )
        donor_key = str(item['donor_key'])
        donor_rid = str(item['donor_rule_id'])
        require(
            donor_key == f'rules.csv#{donor_rid}$options',
            f'{key}: donor_key 格式异常 {donor_key!r}',
        )
        mappings = _parse_line_mappings(item.get('line_mappings'), key=key)
        derived, expected_mappings = derive_translation_from_donor(
            str(item['expected_source']),
            str(item['donor_source']),
            str(item['donor_translation']),
            key=key,
        )
        require(
            derived == str(item['expected_translation']),
            f'{key}: expected_translation 与逐行推导结果不一致',
        )
        require(
            mappings == expected_mappings,
            f'{key}: line_mappings 与逐行推导结果不一致',
        )
        approved.append(
            NavigationReuseEntry(
                key=key,
                rule_id=rid,
                source_batch=str(item['source_batch']),
                original_decision=str(item['original_decision']),
                disposition=str(item['disposition']),
                donor_key=donor_key,
                donor_rule_id=donor_rid,
                donor_source=str(item['donor_source']),
                donor_translation=str(item['donor_translation']),
                expected_source=str(item['expected_source']),
                expected_translation=derived,
                line_mappings=mappings,
                reason=str(item['reason']),
                hint=str(item.get('hint', '')),
            )
        )

    locked: list[NavigationHoldEntry] = []
    for item in locked_raw:
        key = str(item['key'])
        rid = str(item['rule_id'])
        require(key == f'rules.csv#{rid}$options', f'{key}: 键格式异常')
        require(
            item.get('disposition') in LOCK_DISPOSITIONS
            and item.get('original_decision') == 'reuse'
            and item.get('source_batch') in ('D', 'E')
            and bool(item.get('lock_guard')),
            f'{key}: locked 条目元信息异常',
        )
        locked.append(
            NavigationHoldEntry(
                key=key,
                rule_id=rid,
                source_batch=str(item['source_batch']),
                original_decision=str(item['original_decision']),
                disposition=str(item['disposition']),
                lock_guard=str(item['lock_guard']),
                donor_key=(
                    None if item.get('donor_key') is None else str(item['donor_key'])
                ),
                expected_source=str(item['expected_source']),
                reason=str(item['reason']),
                hint=str(item.get('hint', '')),
                original_reason=str(item.get('original_reason', '')),
            )
        )

    held: list[NavigationHoldEntry] = []
    for item in held_raw:
        key = str(item['key'])
        rid = str(item['rule_id'])
        require(key == f'rules.csv#{rid}$options', f'{key}: 键格式异常')
        require(
            item.get('disposition') == 'hold_review'
            and item.get('original_decision') == 'hold'
            and item.get('source_batch') in ('D', 'E'),
            f'{key}: held 条目元信息异常',
        )
        held.append(
            NavigationHoldEntry(
                key=key,
                rule_id=rid,
                source_batch=str(item['source_batch']),
                original_decision=str(item['original_decision']),
                disposition=str(item['disposition']),
                lock_guard=str(item.get('lock_guard', '')),
                donor_key=(
                    None if item.get('donor_key') is None else str(item['donor_key'])
                ),
                expected_source=str(item['expected_source']),
                reason=str(item['reason']),
                hint=str(item.get('hint', '')),
            )
        )

    from para_tranz.temporary_scripts import rc9_rule_coverage as coverage

    require(
        {e.rule_id for e in (*approved, *locked)} == set(coverage.REUSE['options'])
        and {e.rule_id for e in held} == set(coverage.HOLD['options']),
        '导航选项与主表补查清单不符',
    )
    all_entries = [*approved, *locked, *held]
    require(
        len({e.key for e in all_entries}) == EXPECTED_TOTAL_COUNT
        and len({e.rule_id for e in all_entries}) == EXPECTED_TOTAL_COUNT,
        'manifest 存在重复 key 或 rule_id',
    )
    require(
        {e.key for e in locked} == HISTORICAL_LOCKED_KEYS,
        'manifest locked 集合与 HISTORICAL_LOCKED_KEYS 不一致',
    )
    for batch_name, expected_counts in EXPECTED_BATCH_COUNTS.items():
        actual_counts = {
            'approved': sum(1 for e in approved if e.source_batch == batch_name),
            'locked': sum(1 for e in locked if e.source_batch == batch_name),
            'hold': sum(1 for e in held if e.source_batch == batch_name),
        }
        require(
            actual_counts == expected_counts,
            f'批次 {batch_name} 计数异常: {actual_counts} vs {expected_counts}',
        )

    return NavigationReuseManifest(
        version=version,
        approved=tuple(approved),
        locked=tuple(locked),
        held=tuple(held),
    )


def verify_disjoint_and_locks(
    manifest: NavigationReuseManifest,
    receipts: set[Key],
    *,
    inventory: Mapping[Key, Candidate] | None = None,
    existing_term_keys: Iterable[str] | None = None,
) -> None:
    """Verify no double-counting with RC8 inventory, missing_key, or ParaTranz terms."""
    all_target_keys = {('csv', RULES, k) for k in manifest.all_keys}
    overlap_receipts = all_target_keys & receipts
    require(
        not overlap_receipts,
        f'目标键不得已存在于主表回执中: {sorted(k[2] for k in overlap_receipts)[:5]}',
    )

    relocated_targets = {t for targets in RELOCATED.values() for t in targets}
    extended_targets = {t for targets in EXTENDED.values() for t in targets}
    closure_keys = set(known_closures())
    for label, conflict_set in (
        ('RELOCATED 目标', relocated_targets),
        ('EXTENDED 目标', extended_targets),
        ('known_closures', closure_keys),
    ):
        overlap = all_target_keys & conflict_set
        require(
            not overlap,
            f'目标键与 {label} 重叠（避免重复计算）: '
            f'{sorted(k[2] for k in overlap)[:5]}',
        )

    if inventory is not None:
        overlap_inv = all_target_keys & set(inventory)
        require(
            not overlap_inv,
            f'RC9 新增目标键不得出现在 RC8 盘点中: '
            f'{sorted(k[2] for k in overlap_inv)[:5]}',
        )

    if existing_term_keys is not None:
        overlap_terms = manifest.all_keys & set(existing_term_keys)
        require(
            not overlap_terms,
            f'目标键不得与现有 ParaTranz 词条重复: {sorted(overlap_terms)[:5]}',
        )

    # Confirm historical topic locks remain aligned with upstream guard definitions.
    for rid in ('standfastShrineLeave', 'standfastVSDCOfferDoneB'):
        require(rid in STANDFAST_VSDC_RULES, f'{rid} 预期在 STANDFAST_VSDC_RULES 中')
    require(
        mk1_guards.INTERRUPT_CALT_OPT_KEY in mk1_guards.HELD_RECEIPT_KEYS,
        'gaDHO_mk1explore8interruptCalt$options 预期在 mk1_interrupt 锁中',
    )
    for rid in ('gaDHOvisitElekCommsStart2', 'gaDHOvisitElekCommsStart2B'):
        require(
            rid in elek_guards.UNREACHABLE_RULE_IDS,
            f'{rid} 预期在 rc9_elek_comms 不可达锁中',
        )


def verify_reuse_sources(
    stock: Rows,
    overlay: Rows,
    receipts: set[Key],
    *,
    inventory: Mapping[Key, Candidate] | None = None,
    existing_term_keys: Iterable[str] | None = None,
    manifest: NavigationReuseManifest | None = None,
) -> NavigationReuseManifest:
    """Verify every approved donor receipt, line mapping, and lock/hold baseline."""
    mf = manifest or load_manifest()
    verify_disjoint_and_locks(
        mf,
        receipts,
        inventory=inventory,
        existing_term_keys=existing_term_keys,
    )

    for entry in mf.approved:
        require(
            entry.donor_canonical_key in receipts,
            f'{entry.key}: 复用来源 {entry.donor_key} 尚未进入主表已验证回执',
        )
        t_stock = stock.get(entry.rule_id)
        t_overlay = overlay.get(entry.rule_id)
        d_stock = stock.get(entry.donor_rule_id)
        d_overlay = overlay.get(entry.donor_rule_id)
        require(
            t_stock is not None
            and t_overlay is not None
            and d_stock is not None
            and d_overlay is not None,
            f'{entry.key}: 原版或隔离层缺少目标或来源规则',
        )
        assert (
            t_stock is not None
            and t_overlay is not None
            and d_stock is not None
            and d_overlay is not None
        )
        require(
            not entry.rule_id.upper().startswith('DEV')
            and 'isDevMode' not in t_stock.get('conditions', ''),
            f'{entry.key}: 不得包含 DEV/isDevMode 规则',
        )
        require(
            t_stock.get('options') == entry.expected_source,
            f'{entry.key}: RC9 原版选项与清单不一致',
        )
        require(
            d_stock.get('options') == entry.donor_source,
            f'{entry.key}: 来源 {entry.donor_key} RC9 原版选项与清单不一致',
        )
        require(
            d_overlay.get('options') == entry.donor_translation,
            f'{entry.key}: 来源 {entry.donor_key} 在隔离层中的实际译文与清单不一致',
        )
        derived, _ = derive_translation_from_donor(
            t_stock['options'],
            d_stock['options'],
            d_overlay['options'],
            key=entry.key,
        )
        require(
            derived == entry.expected_translation,
            f'{entry.key}: 实时推导结果偏离清单',
        )
        for ctrl in CONTROL_FIELDS:
            require(
                t_overlay.get(ctrl) == t_stock.get(ctrl),
                f'{entry.key}: 控制字段 {ctrl} 偏离 RC9 原版',
            )
        for sib in NON_OPTION_DISPLAY_FIELDS:
            if t_overlay.get(sib) != t_stock.get(sib):
                sib_key: Key = ('csv', RULES, f'rules.csv#{entry.rule_id}${sib}')
                require(
                    sib_key in receipts,
                    f'{entry.key}: 旁列 {sib} 存在未持回执的改动',
                )

    for hold_entry in mf.non_approved:
        s_row = stock.get(hold_entry.rule_id)
        o_row = overlay.get(hold_entry.rule_id)
        require(
            s_row is not None and o_row is not None,
            f'{hold_entry.key}: 原版或隔离层缺少留审/锁定规则',
        )
        assert s_row is not None and o_row is not None
        require(
            all(o_row.get(c) == s_row.get(c) for c in CONTROL_FIELDS)
            and not hold_entry.rule_id.upper().startswith('DEV')
            and 'isDevMode' not in s_row.get('conditions', ''),
            f'{hold_entry.key}: 留审入口变化',
        )
        require(
            s_row.get('options') == hold_entry.expected_source,
            f'{hold_entry.key}: 留审/锁定规则原版选项偏离清单',
        )
        require(
            o_row.get('options') == s_row.get('options'),
            f'{hold_entry.key}: 留审/锁定规则不得写入译文 ({hold_entry.disposition})',
        )

    return mf


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Rows,
    overlay: Rows,
    receipts: set[Key],
    *,
    base_overlay: Rows | None = None,
    existing_term_keys: Iterable[str] | None = None,
    manifest: NavigationReuseManifest | None = None,
) -> bool:
    """Verify either un-applied baseline (False) or full 104-cell overlay (True)."""
    mf = verify_reuse_sources(
        stock,
        overlay,
        receipts,
        inventory=inventory,
        existing_term_keys=existing_term_keys,
        manifest=manifest,
    )

    applied: list[str] = []
    unapplied: list[str] = []
    for entry in mf.approved:
        actual = overlay[entry.rule_id]['options']
        if actual == entry.expected_translation:
            applied.append(entry.key)
        elif actual == entry.expected_source:
            unapplied.append(entry.key)
        else:
            raise ReviewRequired(
                f'{entry.key}: 隔离层选项既非原版亦非核准复用译文: {actual!r}'
            )
        if base_overlay is not None:
            b_row = base_overlay.get(entry.rule_id)
            require(b_row is not None, f'{entry.key}: 基底缺少目标规则')
            assert b_row is not None
            for col in ('id', 'trigger', 'conditions', 'script', 'text', 'notes'):
                require(
                    overlay[entry.rule_id].get(col) == b_row.get(col),
                    f'{entry.key}: 不得改动非 options 字段 {col}',
                )

    require(
        len(applied) in (0, len(mf.approved)),
        f'104 项新导航复用必须全量应用或全量保持原版，当前已应用 {len(applied)} 项'
        f'（示例缺失: {unapplied[:5]}）',
    )
    return len(applied) == len(mf.approved)


def approvals(
    stock: Rows,
    overlay: Rows,
    receipts: set[Key],
    *,
    inventory: Mapping[Key, Candidate] | None = None,
    existing_term_keys: Iterable[str] | None = None,
    manifest: NavigationReuseManifest | None = None,
) -> list[Approval]:
    """Validate sources and return the 104 Approval records."""
    mf = verify_reuse_sources(
        stock,
        overlay,
        receipts,
        inventory=inventory,
        existing_term_keys=existing_term_keys,
        manifest=manifest,
    )
    return [entry.to_approval() for entry in mf.approved]


def audit_candidate(
    *,
    inventory_path: Path,
    base_dir: Path,
    candidate_dir: Path,
    stock_path: Path,
    terms_dir: Path | None = None,
) -> dict[str, object]:
    """Audit a candidate overlay against base, stock, inventory, and terms."""
    inventory = read_inventory(inventory_path.resolve(strict=True))
    stock_raw = read_rules_file(stock_path.resolve(strict=True))
    base_raw = read_rules_file((base_dir / 'overlay' / RULES).resolve(strict=True))
    cand_raw = read_rules_file((candidate_dir / 'overlay' / RULES).resolve(strict=True))

    stock_table = rule_rows(stock_raw)
    base_table = rule_rows(base_raw)
    cand_table = rule_rows(cand_raw)

    base_ledger, _ = read_base(base_dir.resolve(strict=True), expected_counts=None)
    cand_ledger, _ = read_base(candidate_dir.resolve(strict=True), expected_counts=None)
    require(
        base_ledger == cand_ledger,
        '候选层不得改动主表回执 verified-mapped.json',
    )
    receipts: set[Key] = {(k, p, key) for k, p, key, _ in base_ledger}
    verify_rule_receipts(stock_table, base_table, receipts)

    existing_keys: set[str] | None = None
    if terms_dir is not None:
        existing_keys = set()
        for sub in ('draft', 'recheck'):
            term_file = terms_dir / sub / 'data/campaign/rules.json'
            require(term_file.is_file(), f'缺少主表词条：{term_file}')
            items = json.loads(term_file.read_text(encoding='utf-8'))
            existing_keys.update(str(row['key']) for row in items)

    base_active = verify_overlay(
        inventory,
        stock_table,
        base_table,
        receipts,
        existing_term_keys=existing_keys,
    )
    require(not base_active, '基底不应已写入本批 104 项新导航复用')
    cand_active = verify_overlay(
        inventory,
        stock_table,
        cand_table,
        receipts,
        base_overlay=base_table,
        existing_term_keys=existing_keys,
    )
    require(cand_active, '候选层未激活本批 104 项新导航复用')

    mf = load_manifest()
    require(
        list(base_table) == list(cand_table), '新增选项回放的规则集合或顺序发生变化'
    )
    diffs = [
        (rid, col)
        for rid, b_row in base_table.items()
        for col in b_row
        if cand_table[rid][col] != b_row[col]
    ]
    expected_diffs = [(e.rule_id, 'options') for e in mf.approved]
    require(
        sorted(diffs) == sorted(expected_diffs),
        f'基底到候选差量必须恰好为 104 项 $options，实际 {len(diffs)} 处',
    )
    return {
        'approved_count': len(mf.approved),
        'locked_count': len(mf.locked),
        'hold_count': len(mf.held),
        'receipts_unchanged': len(receipts),
        'candidate_active': cand_active,
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--stock', required=True, type=Path)
    parser.add_argument('--terms', type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        summary = audit_candidate(
            inventory_path=args.inventory,
            base_dir=args.base,
            candidate_dir=args.candidate,
            stock_path=args.stock,
            terms_dir=args.terms,
        )
    except (OSError, ValueError, csv.Error, KeyError, ReviewRequired) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
