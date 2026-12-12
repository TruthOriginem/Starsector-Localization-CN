"""Source, variable, control, and overlay guards for RC9 B10 FireBest/FireAll text."""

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
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

Key = tuple[str, str, str]

MANIFEST_PATH = Path(__file__).with_name('manifest.json')
EXPECTED_APPROVED_COUNT = 8
EXPECTED_HELD_COUNT = 9
EXPECTED_TOTAL_COUNT = 17

_CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'notes')
_NON_UTF8_RE = re.compile(r'[\udc80-\udcff]')
_UNPUBLISHED_HELD_OPTIONS = (
    ('lppHookCurateNope', 'lpp_hookCurateNope'),
    ('BFFImpBuyerCallRaid', 'bffi_mpBuyerCallRaid'),
    ('imoinuUmbraGoGargoyle3a', 'imoinuUmbra_goGargoyle'),
)
_SHRINE_SHADOW_CALLERS = (
    'lppHookCurateCredits',
    'lppHookCurateCharity',
    'lppHookCurateVisit',
    'lppHookCuratePilgrimage',
)
_REQUIRED_CONTEXT_RULES = (
    'gaATGsiyavongQuestioningStart',
    'gaATGsiyavongQuestioning1',
    'gaATGsiyavongQuestioning5',
    'gaATGsiyavongQuestioningEnd',
    'lcMakeDealSel',
    'lcMakeDealIntro2',
    'PKPatherRecoverMissionSel',
    'pkPatherMissionBeginReal',
    'bqfsAskedForSuppliesScam',
    'bqfsAskedForSuppliesScamOut',
    'lppHookCurateShrineCoordinates',
)


@dataclass(frozen=True)
class FireTextEntry:
    """Single B10 FireBest/FireAll text candidate (approved or held)."""

    index: int
    key: str
    rule_id: str
    subcat: str
    trigger: str
    conditions_rc8: str
    conditions_rc9: str
    script_rc8: str
    script_rc9: str
    source: str
    translation: str
    approved: bool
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
class FireTextManifest:
    """Validated manifest of all 17 B10 FireBest/FireAll text entries."""

    approved: tuple[FireTextEntry, ...]
    held: tuple[FireTextEntry, ...]

    @property
    def all_entries(self) -> tuple[FireTextEntry, ...]:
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


def normalize_stock_text(raw: str) -> str:
    """Normalize known Windows-1252 surrogate quotes in stock/original rules.csv."""
    return (
        raw.replace('\udc92', "'")
        .replace('\udc91', "'")
        .replace('\udc93', '"')
        .replace('\udc94', '"')
    )


def _check_non_utf8(entry: FireTextEntry, raw_text: str) -> None:
    actual = Counter(_NON_UTF8_RE.findall(raw_text))
    expected = Counter(dict(entry.non_utf8_bytes))
    require(
        actual == expected,
        f'{entry.key}：非 UTF-8 字节计数偏离预期 {dict(expected)} vs {dict(actual)}',
    )


def _parse_entry(raw: Mapping[str, object], *, approved: bool) -> FireTextEntry:
    raw_bytes = raw.get('non_utf8_bytes') or {}
    require(isinstance(raw_bytes, Mapping), 'non_utf8_bytes 必须为映射')
    assert isinstance(raw_bytes, Mapping)
    byte_pairs: list[tuple[str, int]] = []
    for k, v in raw_bytes.items():
        ch = chr(0xDC00 + int(str(k), 16))
        byte_pairs.append((ch, int(str(v))))

    text_field = 'translation' if approved else 'legacy_translation'
    entry = FireTextEntry(
        index=int(str(raw['index'])),
        key=str(raw['key']),
        rule_id=str(raw['id']),
        subcat=str(raw['subcat']),
        trigger=str(raw['trigger']),
        conditions_rc8=str(raw['conditions_rc8']),
        conditions_rc9=str(raw['conditions_rc9']),
        script_rc8=str(raw['script_rc8']),
        script_rc9=str(raw['script_rc9']),
        source=str(raw['source']),
        translation=str(raw[text_field]),
        approved=approved,
        reason='' if approved else str(raw.get('reason', '')),
        non_utf8_bytes=tuple(byte_pairs),
    )
    require(
        entry.key == f'rules.csv#{entry.rule_id}$text'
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
        err = check_rule_text(entry.source, entry.translation)
        require(err is None, f'{entry.key}：正文守卫未通过：{err}')
    else:
        require(bool(entry.reason), f'{entry.key}：留审条目缺少原因说明')
    return entry


def load_manifest(path: Path = MANIFEST_PATH) -> FireTextManifest:
    """Load and validate the 8 approved and 9 held B10 FireBest/FireAll entries."""
    raw = json.loads(path.read_text(encoding='utf-8'))
    approved_raw = raw.get('approved', [])
    held_raw = raw.get('held', [])
    require(
        len(approved_raw) == EXPECTED_APPROVED_COUNT
        and len(held_raw) == EXPECTED_HELD_COUNT
        and raw.get('total_candidates') == EXPECTED_TOTAL_COUNT,
        'B10 清单数量不符（应为 8 核准 + 9 留审 = 17）',
    )
    approved = tuple(_parse_entry(item, approved=True) for item in approved_raw)
    held = tuple(_parse_entry(item, approved=False) for item in held_raw)

    all_entries = (*approved, *held)
    require(
        len({e.key for e in all_entries}) == EXPECTED_TOTAL_COUNT
        and len({e.rule_id for e in all_entries}) == EXPECTED_TOTAL_COUNT
        and len({e.index for e in all_entries}) == EXPECTED_TOTAL_COUNT,
        'B10 清单存在重复键、规则或索引',
    )
    return FireTextManifest(approved=approved, held=held)


def approvals(path: Path = MANIFEST_PATH) -> list[Approval]:
    """Return Approval records for the 8 safe B10 FireBest text entries."""
    return [item.to_approval() for item in load_manifest(path).approved]


def _has_active_option_publisher(
    stock: Mapping[str, Mapping[str, str]], option_id: str
) -> bool:
    opt_pat = re.compile(rf'(?:^|\n)(?:\d+(?:\.\d+)?:)?{re.escape(option_id)}:')
    assign_pat = re.compile(rf'\$option\s*=\s*{re.escape(option_id)}\b')
    for row in stock.values():
        if opt_pat.search(row.get('options', '')) or assign_pat.search(
            row.get('script', '')
        ):
            return True
    return False


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    manifest: FireTextManifest | None = None,
) -> None:
    """Verify RC8/RC9 texts, control migrations, and upstream/downstream witnesses."""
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
            old_row.get('text') == rc9_row.get('text')
            and normalize_stock_text(rc9_row.get('text', '')) == entry.source
            and zh_row.get('text') == entry.translation,
            f'{entry.key}：RC8 原文、旧译或 RC9 正文不符',
        )
        _check_non_utf8(entry, rc9_row.get('text', ''))
        require(
            old_row.get('trigger') == entry.trigger
            and rc9_row.get('trigger') == entry.trigger
            and old_row.get('options') == rc9_row.get('options')
            and old_row.get('notes') == rc9_row.get('notes'),
            f'{entry.key}：RC8 与 RC9 控制或选项字段发生变化',
        )
        require(
            old_row.get('conditions') == entry.conditions_rc8
            and rc9_row.get('conditions') == entry.conditions_rc9
            and old_row.get('script') == entry.script_rc8
            and rc9_row.get('script') == entry.script_rc9,
            f'{entry.key}：RC8/RC9 条件或脚本迁移见证偏离预期',
        )

    for rid in _REQUIRED_CONTEXT_RULES:
        require(rid in stock, f'RC9 原版缺少上下游见证规则：{rid}')
    for caller in _SHRINE_SHADOW_CALLERS:
        row = stock.get(caller)
        require(row is not None, f'RC9 原版缺少神殿调用见证规则：{caller}')
        assert row is not None
        require(
            '$didShrineJobInfo = true' in row.get('script', '')
            and 'FireBest LPPHookCurateShrineCoordsIntro' in row.get('script', ''),
            f'{caller}：神殿坐标分支遮蔽见证失效',
        )
    for held_rid, opt_id in _UNPUBLISHED_HELD_OPTIONS:
        require(
            not _has_active_option_publisher(stock, opt_id),
            f'{held_rid}：原版意外出现 {opt_id} 主动发布者，须重新核查',
        )


def verify_overlay(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: FireTextManifest | None = None,
) -> None:
    """Verify exact text/receipt state for the 8 approved and 9 held rules.

    Sibling display columns (`options`, `script`) on target rows are intentionally
    not locked to English stock so concurrent or subsequent batches remain compatible.
    """
    mf = manifest or load_manifest()
    present = mf.approved_keys & receipts
    require(
        len(present) in (0, len(mf.approved_keys)),
        f'B10 核准回执必须全量存在或全量未写，'
        f'实际 {len(present)}/{len(mf.approved_keys)}',
    )
    applied = bool(present)

    for item in mf.approved:
        s_row = stock.get(item.rule_id)
        o_row = overlay.get(item.rule_id)
        require(s_row is not None and o_row is not None, f'{item.key}：缺少规则行')
        assert s_row is not None and o_row is not None
        require(s_row.get('text') == item.source, f'{item.key}：RC9 原版正文不符')
        for field in _CONTROL_FIELDS:
            require(
                o_row.get(field) == s_row.get(field),
                f'{item.key}：非显示控制字段 {field} 发生变化',
            )
        expected = item.translation if applied else item.source
        require(
            o_row.get('text') == expected,
            f'{item.key}：隔离层正文与回执状态不符',
        )
        require(
            Counter(VARIABLE.findall(s_row.get('text', '')))
            == Counter(VARIABLE.findall(o_row.get('text', ''))),
            f'{item.key}：覆盖层变量计数不一致',
        )

    for h in mf.held:
        require(
            h.canonical_key not in receipts,
            f'{h.key}：留审规则不得写入回执（{h.reason}）',
        )
        s_row = stock.get(h.rule_id)
        o_row = overlay.get(h.rule_id)
        require(s_row is not None and o_row is not None, f'{h.key}：缺少留审规则行')
        assert s_row is not None and o_row is not None
        require(
            normalize_stock_text(s_row.get('text', '')) == h.source,
            f'{h.key}：RC9 原版留审正文不符',
        )
        _check_non_utf8(h, s_row.get('text', ''))
        for field in _CONTROL_FIELDS:
            require(
                o_row.get(field) == s_row.get(field),
                f'{h.key}：留审规则控制字段 {field} 发生变化',
            )
        require(
            o_row.get('text') == s_row.get('text'),
            f'{h.key}：留审规则正文必须保持 RC9 原版英文（{h.reason}）',
        )


def verify_audit_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: FireTextManifest | None = None,
) -> None:
    """Shared-audit hook checking inventory alignment and exact 17-cell disposition."""
    mf = manifest or load_manifest()
    for entry in mf.all_entries:
        cand = inventory.get(entry.canonical_key)
        require(cand is not None, f'{entry.key}：盘点缺少该键')
        assert cand is not None
        expected_source = normalize(entry.source)
        require(
            cand.status == 'same_key_same_source_candidate'
            and normalize(cand.source) == expected_source
            and normalize(cand.target or '') == expected_source
            and normalize(cand.translation) == normalize(entry.translation),
            f'{entry.key}：盘点状态、原文或旧译witness不符',
        )
    verify_overlay(stock, overlay, receipts, manifest=mf)
