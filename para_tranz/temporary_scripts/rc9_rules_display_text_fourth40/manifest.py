"""Load and validate the fourth 40-row same-source rules.csv $text manifest."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, normalize
from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
    load_manifest as load_review20_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_batch.manifest import (
    load_manifest as load_74_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import (
    CASE_REPAIRED,
    EXACT_APPROVED,
    FORBIDDEN_INDEXES,
    FORBIDDEN_KEYS,
    KEY_PATTERN,
    ApprovedTextItem,
    load_text40_manifest,
    require,
)
from para_tranz.temporary_scripts.rc9_rules_display_text_second40.manifest import (
    load_second40_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_text_third40.manifest import (
    load_third40_manifest,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
    repair_person_token_case,
)

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
EVIDENCE_TSV = ROOT / 'docs/paratranz/data_migration_rule_text_fourth40_evidence.tsv'

HELD_OVERLAP = 'held_existing_overlap'
HELD_CN_OMISSION = 'held_cn_omission_followup_candidate'
HELD_OTHER = 'held'
HELD_DISPOSITIONS = frozenset({HELD_OVERLAP, HELD_CN_OMISSION, HELD_OTHER})

APPROVED_EXACT_INDEXES = frozenset({4459, 4460, 4463, 4464, 4827, 4935})
CASE_REPAIRED_INDEXES = frozenset(
    {4090, 4097, 4104, 4110, 4118, 4129, 4778, 4780, 4781}
)
APPROVED_INDEXES = APPROVED_EXACT_INDEXES | CASE_REPAIRED_INDEXES
OVERLAP_HELD_INDEXES = frozenset()
CN_OMISSION_HELD_INDEXES = frozenset({4088, 4116, 4810, 4851})
MIXED_CASE_HELD_INDEXES = frozenset({4092, 4113, 4119, 4120})
OTHER_HELD_INDEXES = frozenset(
    {
        4092,
        4113,
        4119,
        4120,
        4512,
        4646,
        4649,
        4665,
        4688,
        4694,
        4769,
        4776,
        4806,
        4807,
        4822,
        4829,
        4837,
        4841,
        4847,
        4858,
        4862,
    }
)
EXPECTED_INDEXES = tuple(
    sorted(APPROVED_INDEXES | CN_OMISSION_HELD_INDEXES | OTHER_HELD_INDEXES)
)
REQUIRED_COLUMNS = frozenset(
    {
        'canonical_index_zero_based',
        'old_key',
        'rule_id',
        'disposition',
        'existing_hold_overlap',
        'evidence_and_next_action',
        'rc9_text_json',
        'old_translation_json',
    }
)


@dataclass(frozen=True)
class HeldFourth40Item:
    index: int
    key: str
    rule_id: str
    disposition: str
    existing_hold_overlap: str
    rc9_target: str
    old_translation: str
    next_action: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class Fourth40Manifest:
    approved: tuple[ApprovedTextItem, ...]
    held: tuple[HeldFourth40Item, ...]

    @property
    def approved_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.approved)

    @property
    def held_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.held)

    @property
    def approved_by_key(self) -> dict[tuple[str, str, str], ApprovedTextItem]:
        return {item.canonical_key: item for item in self.approved}

    @property
    def exact_approved(self) -> tuple[ApprovedTextItem, ...]:
        return tuple(
            item for item in self.approved if item.disposition == EXACT_APPROVED
        )

    @property
    def case_repaired(self) -> tuple[ApprovedTextItem, ...]:
        return tuple(
            item for item in self.approved if item.disposition == CASE_REPAIRED
        )

    @property
    def cn_omission_held(self) -> tuple[HeldFourth40Item, ...]:
        return tuple(item for item in self.held if item.disposition == HELD_CN_OMISSION)

    @property
    def mixed_case_held(self) -> tuple[HeldFourth40Item, ...]:
        return tuple(
            item for item in self.held if item.index in MIXED_CASE_HELD_INDEXES
        )


def load_fourth40_manifest(path: Path = EVIDENCE_TSV) -> Fourth40Manifest:
    """Load and strictly validate the 40-item fourth-slice evidence table."""
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', strict=True)
        require(
            reader.fieldnames is not None
            and REQUIRED_COLUMNS <= set(reader.fieldnames),
            f'{path}: 缺少必要证据列',
        )
        rows = list(reader)
    require(len(rows) == 40, f'{path}: 期望 40 行，实际 {len(rows)}')

    batch74 = load_74_manifest()
    text40 = load_text40_manifest()
    review20 = load_review20_manifest()
    second40 = load_second40_manifest()
    third40 = load_third40_manifest()
    prior_batch_keys = (
        {item.key for item in batch74.approved_items}
        | {item.key for item in batch74.held_items}
        | {item.key for item in text40.approved}
        | {item.key for item in text40.held}
        | {item.key for item in review20.approved}
        | {item.key for item in review20.retired}
        | {item.key for item in review20.held}
        | {item.key for item in second40.approved}
        | {item.key for item in second40.held}
        | {item.key for item in third40.approved}
        | {item.key for item in third40.held}
    )

    seen_indexes: list[int] = []
    seen_keys: set[str] = set()
    approved: list[ApprovedTextItem] = []
    held: list[HeldFourth40Item] = []

    for row in rows:
        idx = int(row['canonical_index_zero_based'])
        key = row['old_key']
        require(
            idx not in FORBIDDEN_INDEXES and key not in FORBIDDEN_KEYS,
            f'清单禁止包含排除条目：#{idx} {key}',
        )
        require(
            key not in prior_batch_keys,
            f'清单禁止与既有批次键重叠：#{idx} {key}',
        )
        require(
            idx not in seen_indexes and key not in seen_keys,
            f'清单索引或键重复：#{idx} {key}',
        )
        match = KEY_PATTERN.fullmatch(key)
        require(match is not None, f'无效规则正文字段键：{key}')
        assert match is not None
        rid = match[1]
        require(row['rule_id'] == rid, f'#{idx} rule_id 与 key 不一致')

        seen_indexes.append(idx)
        seen_keys.add(key)

        disp = row['disposition']
        overlap = row['existing_hold_overlap']
        next_action = row['evidence_and_next_action']
        rc9_src = normalize(json.loads(row['rc9_text_json']))
        if idx == 4935:
            require(rc9_src.count('\udc92') == 2, '#4935: 原始编码见证偏离')
            rc9_src = rc9_src.replace('\udc92', "'")
        else:
            require('\udc92' not in rc9_src, f'#{idx}: 意外的 0x92 原文字节')
        old_zh = normalize(json.loads(row['old_translation_json']))
        require(
            bool(rc9_src.strip())
            and bool(old_zh.strip())
            and bool(next_action.strip()),
            f'#{idx} {key}: 缺少原文、旧译或依据说明',
        )

        if disp in (EXACT_APPROVED, CASE_REPAIRED):
            require(
                overlap == 'none',
                f'#{idx} {key}: 批准项不得存在存量暂挂重叠 ({overlap})',
            )
            if disp == EXACT_APPROVED:
                require(
                    idx in APPROVED_EXACT_INDEXES,
                    f'#{idx} {key}: 非原样批准索引',
                )
                approved_val = old_zh
            else:
                require(
                    idx in CASE_REPAIRED_INDEXES,
                    f'#{idx} {key}: 非称谓大小写修复批准索引',
                )
                repaired = repair_person_token_case(rc9_src, old_zh, '')
                require(
                    repaired is not None,
                    f'#{idx} {key}: 唯一称谓大小写对齐失败',
                )
                assert repaired is not None
                approved_val = normalize(repaired)
                require(
                    approved_val != old_zh,
                    f'#{idx} {key}: 称谓大小写修复未改变文本',
                )
            require(
                check_rule_text(rc9_src, approved_val) is None,
                f'#{idx} {key}: 未通过严格正文守卫 check_rule_text',
            )
            require(
                VARIABLE.findall(rc9_src) == VARIABLE.findall(approved_val),
                f'#{idx} {key}: 变量序列与 RC9 不一致',
            )
            approved.append(
                ApprovedTextItem(
                    index=idx,
                    key=key,
                    rule_id=rid,
                    disposition=disp,
                    old_source=rc9_src,
                    old_translation=old_zh,
                    rc9_target=rc9_src,
                    approved_value=approved_val,
                    reason=next_action,
                )
            )
        else:
            expected_idx_group = {
                HELD_OVERLAP: OVERLAP_HELD_INDEXES,
                HELD_CN_OMISSION: CN_OMISSION_HELD_INDEXES,
                HELD_OTHER: OTHER_HELD_INDEXES,
            }.get(disp)
            require(
                disp in HELD_DISPOSITIONS
                and expected_idx_group is not None
                and idx in expected_idx_group,
                f'#{idx} {key}: 留审分类或索引分组异常 ({disp})',
            )
            if disp == HELD_OVERLAP:
                require(overlap != 'none', f'#{idx} {key}: overlap 标记为空')
            else:
                require(overlap == 'none', f'#{idx} {key}: 意外 overlap={overlap}')
            if disp == HELD_CN_OMISSION:
                require(
                    check_rule_text(rc9_src, old_zh) is not None,
                    f'#{idx} {key}: 省译留审条目不应通过全局 check_rule_text',
                )
            if idx in MIXED_CASE_HELD_INDEXES:
                require(
                    check_rule_text(rc9_src, old_zh) is not None
                    and repair_person_token_case(rc9_src, old_zh, '') is None,
                    f'#{idx} {key}: 混用大小写/变量拼写异常条目不应通过自动修复或守卫',
                )
            held.append(
                HeldFourth40Item(
                    index=idx,
                    key=key,
                    rule_id=rid,
                    disposition=disp,
                    existing_hold_overlap=overlap,
                    rc9_target=rc9_src,
                    old_translation=old_zh,
                    next_action=next_action,
                )
            )

    require(
        tuple(seen_indexes) == EXPECTED_INDEXES,
        f'清单索引集或升序偏离预期：{seen_indexes}',
    )
    require(len(approved) == 15, f'期望 15 条安全写入，实际 {len(approved)}')
    require(len(held) == 25, f'期望 25 条留审，实际 {len(held)}')
    return Fourth40Manifest(tuple(approved), tuple(held))
