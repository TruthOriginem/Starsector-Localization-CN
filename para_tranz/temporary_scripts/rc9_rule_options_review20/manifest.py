"""Load and validate the 20-key RC9 $options manifest (8 write / 3 retire / 9 hold)."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, normalize
from para_tranz.temporary_scripts.rule_data_guards import (
    OPTION_ID,
    PRIORITY,
    check_options,
)

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
CANDIDATES_TSV = DIR / 'isolated_8_candidates.tsv'
REVIEW20_TSV = ROOT / 'docs/paratranz/data_migration_rule_options_review20.tsv'

CANDIDATES_COLUMNS = [
    'index',
    'old_key',
    'expected_options_json',
    'candidate_options_json',
]
KEY_PATTERN = re.compile(r'rules\.csv#([A-Za-z0-9_]+)\$options\Z')

APPROVED_INDEXES = frozenset({1358, 2089, 2634, 2645, 8062, 11610, 13109, 13112})
RETIRED_INDEXES = frozenset({8129, 10941, 11404})
HELD_INDEXES = frozenset({4502, 4629, 4713, 4846, 5572, 7371, 7374, 9089, 9226})
FORBIDDEN_INDEXES = frozenset({1736, 1737, 1738, 4551, 13089})


@dataclass(frozen=True)
class ApprovedOptionItem:
    index: int
    key: str
    rule_id: str
    old_source: str
    old_translation: str
    expected_options: str
    candidate_options: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class RetiredOptionItem:
    index: int
    key: str
    rule_id: str
    expected_options: str
    old_translation: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class HeldOptionItem:
    index: int
    key: str
    rule_id: str
    expected_options: str
    old_translation: str
    category: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class Review20Manifest:
    approved: tuple[ApprovedOptionItem, ...]
    retired: tuple[RetiredOptionItem, ...]
    held: tuple[HeldOptionItem, ...]

    @property
    def approved_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.approved)

    @property
    def retired_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.retired)

    @property
    def held_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.held)

    @property
    def approved_by_key(self) -> dict[tuple[str, str, str], ApprovedOptionItem]:
        return {item.canonical_key: item for item in self.approved}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_cleaned_option_skeleton(
    rc9_options: str, candidate_options: str, *, context: str = ''
) -> None:
    """Verify RC9 option skeleton, comment bytes, trailing newlines, IDs, and markup."""
    prefix = f'{context}: ' if context else ''
    require(
        rc9_options != candidate_options,
        f'{prefix}候选选项与 RC9 原文无差异（禁止空写）',
    )
    error = check_options(rc9_options, candidate_options)
    require(error is None, f'{prefix}选项结构、注释、换行或标记校验失败: {error}')

    src_lines = rc9_options.split('\n')
    dst_lines = candidate_options.split('\n')
    require(len(src_lines) == len(dst_lines), f'{prefix}物理行数发生漂移')
    has_active_option = False
    for src, dst in zip(src_lines, dst_lines, strict=True):
        if not src.strip() or src.lstrip().startswith('#'):
            require(src == dst, f'{prefix}注释或空行字节发生漂移')
            continue
        has_active_option = True
        src_parts = src.split(':')
        dst_parts = dst.split(':')
        require(
            len(src_parts) in (2, 3)
            and len(dst_parts) == len(src_parts)
            and src_parts[:-1] == dst_parts[:-1]
            and OPTION_ID.fullmatch(src_parts[-2]) is not None
            and (len(src_parts) == 2 or PRIORITY.fullmatch(src_parts[0]) is not None)
            and '{' not in dst_parts[-1]
            and '}' not in dst_parts[-1],
            f'{prefix}选项 ID/优先级/顺序或孤立花括号校验失败',
        )
    require(has_active_option, f'{prefix}候选选项不含活跃选项行')


def _parse_option_key(key: str) -> str:
    match = KEY_PATTERN.fullmatch(key)
    require(match is not None, f'无效 $options 键：{key}')
    assert match is not None
    return match[1]


def _read_review20_tsv(path: Path) -> dict[int, dict[str, str]]:
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', strict=True)
        require(
            reader.fieldnames is not None
            and {
                'ledger_index_zero_based',
                'old_key',
                'rule_id',
                'rc9_source_json',
                'rc8_zh_json',
                'disposition',
            }
            <= set(reader.fieldnames),
            f'{path}: 缺少必要列',
        )
        rows = list(reader)
    require(len(rows) == 20, f'{path}: 期望 20 行，实际 {len(rows)}')
    by_idx: dict[int, dict[str, str]] = {}
    for row in rows:
        idx = int(row['ledger_index_zero_based'])
        require(idx not in by_idx and idx not in FORBIDDEN_INDEXES, f'索引异常：{idx}')
        by_idx[idx] = row
    require(
        set(by_idx) == (APPROVED_INDEXES | RETIRED_INDEXES | HELD_INDEXES),
        f'{path}: 20 键索引集合漂移',
    )
    return by_idx


def load_manifest(
    candidates_tsv: Path = CANDIDATES_TSV, review20_tsv: Path = REVIEW20_TSV
) -> Review20Manifest:
    review_rows = _read_review20_tsv(review20_tsv)
    with candidates_tsv.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', strict=True)
        require(reader.fieldnames == CANDIDATES_COLUMNS, f'{candidates_tsv}: 列名不符')
        cand_rows = list(reader)

    require(len(cand_rows) == 8, f'期望 8 条孤立写入候选，实际 {len(cand_rows)}')
    approved: list[ApprovedOptionItem] = []
    seen_approved: set[int] = set()
    for row in cand_rows:
        idx = int(row['index'])
        key = row['old_key']
        require(
            idx in APPROVED_INDEXES and idx not in seen_approved,
            f'候选索引不在允许的 8 键范围内或重复：#{idx}',
        )
        seen_approved.add(idx)
        rid = _parse_option_key(key)
        expected_opt = normalize(json.loads(row['expected_options_json']))
        candidate_opt = normalize(json.loads(row['candidate_options_json']))
        verify_cleaned_option_skeleton(
            expected_opt, candidate_opt, context=f'#{idx} {key}'
        )

        ref = review_rows[idx]
        require(
            ref['old_key'] == key
            and ref['rule_id'] == rid
            and ref['disposition'] == 'isolated_write_candidate',
            f'#{idx} {key}: 与 20 键复核明细表不一致',
        )
        old_src = normalize(json.loads(ref['rc9_source_json']))
        old_zh = normalize(json.loads(ref['rc8_zh_json']))
        require(old_src == expected_opt, f'#{idx} {key}: 原文与明细表不一致')
        approved.append(
            ApprovedOptionItem(
                index=idx,
                key=key,
                rule_id=rid,
                old_source=old_src,
                old_translation=old_zh,
                expected_options=expected_opt,
                candidate_options=candidate_opt,
            )
        )

    retired: list[RetiredOptionItem] = []
    for idx in sorted(RETIRED_INDEXES):
        ref = review_rows[idx]
        key = ref['old_key']
        rid = _parse_option_key(key)
        require(
            ref['rule_id'] == rid and ref['disposition'] == 'not_loaded',
            f'#{idx} {key}: 核销条目处置异常',
        )
        expected_opt = normalize(json.loads(ref['rc9_source_json']))
        old_zh = normalize(json.loads(ref['rc8_zh_json']))
        nonempty = [line for line in expected_opt.split('\n') if line.strip()]
        require(
            bool(nonempty) and all(line.lstrip().startswith('#') for line in nonempty),
            f'#{idx} {key}: 核销条目必须是整格 # 注释',
        )
        retired.append(RetiredOptionItem(idx, key, rid, expected_opt, old_zh))

    held: list[HeldOptionItem] = []
    for idx in sorted(HELD_INDEXES):
        ref = review_rows[idx]
        key = ref['old_key']
        rid = _parse_option_key(key)
        require(
            ref['rule_id'] == rid and ref['disposition'] == 'hold_followup_candidate',
            f'#{idx} {key}: 暂挂条目处置异常',
        )
        expected_opt = normalize(json.loads(ref['rc9_source_json']))
        old_zh = normalize(json.loads(ref['rc8_zh_json']))
        held.append(
            HeldOptionItem(idx, key, rid, expected_opt, old_zh, ref['category'])
        )

    require(
        len(approved) == 8 and len(retired) == 3 and len(held) == 9,
        '20 键分布异常',
    )
    return Review20Manifest(tuple(approved), tuple(retired), tuple(held))
