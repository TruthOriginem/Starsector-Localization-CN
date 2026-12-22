"""Load and validate the 40-row same-source rules.csv $text adjudication manifest."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, normalize
from para_tranz.temporary_scripts.rc9_rules_display_batch.manifest import (
    load_manifest as load_74_manifest,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
    repair_person_token_case,
)

DIR = Path(__file__).resolve().parent
MANIFEST_PATH = DIR / 'adjudication_40.json'

EXACT_APPROVED = 'exact_approved_for_isolated'
CASE_REPAIRED = 'person_case_repaired_for_isolated'
HELD = 'held'
KEY_PATTERN = re.compile(r'rules\.csv#([A-Za-z0-9_]+)\$text\Z')

FORBIDDEN_INDEXES = frozenset({498, 871, 1736, 1737, 1738, 4551, 12908, 13089})
FORBIDDEN_KEYS = frozenset(
    {
        'rules.csv#abyssalLight_dwellerContSel$text',
        'rules.csv#TTmarketWeirdModsOutro2c$text',
        'rules.csv#lppVolturnShrineOption$options',
        'rules.csv#lppVolturnShrineOptionAgain$options',
        'rules.csv#lppVolturnShrineOptionPostLPP$options',
        'rules.csv#CMSNTextSuitedPart1_persean$text',
        'rules.csv#gaDHOnamelessRock2$text',
        'rules.csv#gaDHOvisitElekIntroz$options',
    }
)
EXPECTED_INDEXES = (
    493,
    531,
    533,
    535,
    551,
    559,
    570,
    783,
    800,
    805,
    806,
    807,
    809,
    844,
    845,
    846,
    849,
    854,
    855,
    865,
    867,
    878,
    881,
    884,
    887,
    899,
    901,
    903,
    905,
    907,
    927,
    973,
    991,
    1000,
    1003,
    1005,
    1008,
    1009,
    1011,
    1053,
)


@dataclass(frozen=True)
class ApprovedTextItem:
    index: int
    key: str
    rule_id: str
    disposition: str
    old_source: str
    old_translation: str
    rc9_target: str
    approved_value: str
    reason: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class HeldTextItem:
    index: int
    key: str
    rule_id: str
    reason: str
    next_action: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class Text40Manifest:
    approved: tuple[ApprovedTextItem, ...]
    held: tuple[HeldTextItem, ...]

    @property
    def approved_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.approved)

    @property
    def held_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.held)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load_text40_manifest(path: Path = MANIFEST_PATH) -> Text40Manifest:
    doc = json.loads(path.read_text(encoding='utf-8'))
    require(
        isinstance(doc, dict)
        and isinstance(doc.get('rows'), list)
        and len(doc['rows']) == 40,
        '40 条裁定清单须恰含 40 行',
    )

    batch74 = load_74_manifest()
    overlap_74_keys = {item.key for item in batch74.approved_items} | {
        item.key for item in batch74.held_items
    }

    seen_indexes: list[int] = []
    seen_keys: set[str] = set()
    approved: list[ApprovedTextItem] = []
    held: list[HeldTextItem] = []

    for row in doc['rows']:
        idx = row['canonical_index_zero_based']
        key = row['old_key']
        require(isinstance(idx, int) and isinstance(key, str), f'无效清单行：{row}')
        require(
            idx not in FORBIDDEN_INDEXES and key not in FORBIDDEN_KEYS,
            f'清单禁止包含排除条目：#{idx} {key}',
        )
        require(
            key not in overlap_74_keys,
            f'清单禁止与 74-batch 键重叠：#{idx} {key}',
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
        reason = row['reason']
        next_action = row['next_action']
        old_src = normalize(row['old_source'])
        old_zh = normalize(row['old_translation'])
        rc9_src = normalize(row['rc9_exact_target'])
        require(old_src == rc9_src, f'#{idx} {key} 非同源条目')
        require(isinstance(reason, str) and bool(reason.strip()), f'#{idx} 缺少理由')

        if disp in (EXACT_APPROVED, CASE_REPAIRED):
            val = row['approved_value']
            require(
                isinstance(val, str) and bool(val.strip()) and next_action is None,
                f'#{idx} {key} 批准值或 next_action 无效',
            )
            assert isinstance(val, str)
            norm_val = normalize(val)
            require(
                check_rule_text(rc9_src, norm_val) is None,
                f'#{idx} {key} 未通过正文守卫',
            )
            require(
                VARIABLE.findall(rc9_src) == VARIABLE.findall(norm_val),
                f'#{idx} {key} 变量序列与 RC9 不一致',
            )
            if disp == EXACT_APPROVED:
                require(norm_val == old_zh, f'#{idx} {key} 偏离 canonical 旧译')
            else:
                repaired = repair_person_token_case(rc9_src, old_zh, '')
                require(
                    repaired is not None and norm_val == normalize(repaired),
                    f'#{idx} {key} 不符合唯一称谓大小写修复规则',
                )
            approved.append(
                ApprovedTextItem(
                    idx, key, rid, disp, old_src, old_zh, rc9_src, norm_val, reason
                )
            )
        else:
            require(
                disp == HELD
                and row['approved_value'] is None
                and isinstance(next_action, str)
                and bool(next_action.strip()),
                f'#{idx} {key} 留审行须含 next_action 且不得含写入值',
            )
            held.append(HeldTextItem(idx, key, rid, reason, next_action))

    require(
        tuple(seen_indexes) == EXPECTED_INDEXES,
        f'清单索引集或升序偏离预期：{seen_indexes}',
    )
    require(len(approved) == 9, f'期望 9 条安全写入，实际 {len(approved)}')
    require(len(held) == 31, f'期望 31 条留审，实际 {len(held)}')
    return Text40Manifest(tuple(approved), tuple(held))
