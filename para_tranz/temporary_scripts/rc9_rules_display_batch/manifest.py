"""Load and validate the fixed 65-options and 58-text RC9 adjudication manifests."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, normalize
from para_tranz.temporary_scripts.rule_data_guards import (
    OPTION_ID,
    PRIORITY,
    check_options,
    check_rule_text,
)

DIR = Path(__file__).resolve().parent
OPTIONS_MANIFEST = DIR / 'options_adjudication_65.json'
TEXT_MANIFEST = DIR / 'text_exact_adjudication_58.json'

OPTIONS_APPROVED_DISPOSITION = '可合批的纯标签'
TEXT_APPROVED_DISPOSITION = 'exact_approved_for_isolated'
KEY_PATTERN = re.compile(r'rules\.csv#([A-Za-z0-9_]+)\$(options|text)\Z')

FORBIDDEN_INDEXES = frozenset({1736, 1737, 1738, 4551, 13089})
FORBIDDEN_KEYS = frozenset(
    {
        'rules.csv#lppVolturnShrineOption$options',
        'rules.csv#lppVolturnShrineOptionAgain$options',
        'rules.csv#lppVolturnShrineOptionPostLPP$options',
        'rules.csv#CMSNTextSuitedPart1_persean$text',
        'rules.csv#gaDHOvisitElekIntroz$options',
    }
)


@dataclass(frozen=True)
class ApprovedItem:
    index: int
    key: str
    rule_id: str
    field: str
    old_source: str
    old_translation: str
    rc9_target: str
    approved_value: str
    reason: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class HoldItem:
    index: int
    key: str
    field: str
    disposition: str
    reason: str
    next_action: str

    @property
    def canonical_key(self) -> tuple[str, str, str]:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class BatchManifest:
    approved_options: tuple[ApprovedItem, ...]
    held_options: tuple[HoldItem, ...]
    approved_text: tuple[ApprovedItem, ...]
    held_text: tuple[HoldItem, ...]

    @property
    def approved_items(self) -> tuple[ApprovedItem, ...]:
        return (*self.approved_options, *self.approved_text)

    @property
    def held_items(self) -> tuple[HoldItem, ...]:
        return (*self.held_options, *self.held_text)

    @property
    def approved_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.approved_items)

    @property
    def held_keys(self) -> frozenset[tuple[str, str, str]]:
        return frozenset(item.canonical_key for item in self.held_items)

    @property
    def approved_by_key(self) -> dict[tuple[str, str, str], ApprovedItem]:
        return {item.canonical_key: item for item in self.approved_items}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_option_skeleton(
    rc9_options: str, old_zh_options: str, new_options: str, *, context: str = ''
) -> None:
    """Prove RC9 option ID, priority, line order, variables, and label skeleton."""
    prefix = f'{context}: ' if context else ''
    error = check_options(rc9_options, new_options)
    require(error is None, f'{prefix}选项结构或变量校验失败: {error}')
    src_lines = rc9_options.split('\n')
    zh_lines = old_zh_options.split('\n')
    dst_lines = new_options.split('\n')
    require(
        len(src_lines) == len(zh_lines) == len(dst_lines),
        f'{prefix}选项行数与 RC9 或旧译不一致',
    )
    for src, zh, dst in zip(src_lines, zh_lines, dst_lines, strict=True):
        if not src.strip() or src.lstrip().startswith('#'):
            require(src == dst == zh, f'{prefix}选项注释或空行骨架变化')
            continue
        src_parts = src.split(':')
        zh_parts = zh.split(':')
        dst_parts = dst.split(':')
        require(
            len(src_parts) in (2, 3)
            and len(zh_parts) in (2, 3)
            and len(dst_parts) == len(src_parts)
            and src_parts[:-1] == dst_parts[:-1]
            and OPTION_ID.fullmatch(src_parts[-2]) is not None
            and (len(src_parts) == 2 or PRIORITY.fullmatch(src_parts[0]) is not None)
            and dst_parts[-1] == zh_parts[-1],
            f'{prefix}选项 ID/优先级/顺序/非标签骨架或旧译标签漂移',
        )


def _parse_key(key: str, expected_field: str) -> str:
    match = KEY_PATTERN.fullmatch(key)
    require(
        match is not None and match[2] == expected_field,
        f'无效字段键 {key}（期望 ${expected_field}）',
    )
    assert match is not None
    return match[1]


def load_manifest(
    options_path: Path = OPTIONS_MANIFEST, text_path: Path = TEXT_MANIFEST
) -> BatchManifest:
    opt_doc = json.loads(options_path.read_text(encoding='utf-8'))
    txt_doc = json.loads(text_path.read_text(encoding='utf-8'))
    require(
        isinstance(opt_doc, dict)
        and isinstance(opt_doc.get('rows'), list)
        and len(opt_doc['rows']) == 65,
        'options 清单须恰含 65 行',
    )
    require(
        isinstance(txt_doc, dict)
        and isinstance(txt_doc.get('rows'), list)
        and len(txt_doc['rows']) == 58,
        'text 清单须恰含 58 行',
    )

    seen_indexes: set[int] = set()
    seen_keys: set[str] = set()
    approved_options: list[ApprovedItem] = []
    held_options: list[HoldItem] = []
    approved_text: list[ApprovedItem] = []
    held_text: list[HoldItem] = []

    def claim(idx: int, key: str) -> None:
        require(
            idx not in FORBIDDEN_INDEXES and key not in FORBIDDEN_KEYS,
            f'清单禁止包含排除条目：#{idx} {key}',
        )
        require(
            idx not in seen_indexes and key not in seen_keys,
            f'清单索引或键重复：#{idx} {key}',
        )
        seen_indexes.add(idx)
        seen_keys.add(key)

    for row in opt_doc['rows']:
        idx = row['canonical_index_zero_based']
        key = row['old_key']
        require(
            isinstance(idx, int) and isinstance(key, str), f'无效 options 行：{row}'
        )
        claim(idx, key)
        rid = _parse_key(key, 'options')
        disp = row['disposition']
        reason = row['reason']
        next_action = row['next_action']
        require(isinstance(reason, str) and bool(reason.strip()), f'#{idx} 缺少理由')
        if disp == OPTIONS_APPROVED_DISPOSITION:
            suggested = row['suggested_exact_new_field']
            require(
                isinstance(suggested, str)
                and bool(suggested.strip())
                and next_action is None,
                f'#{idx} 已批准选项字段或 next_action 无效',
            )
            old_src = normalize(row['old_source'])
            old_zh = normalize(row['old_translation'])
            rc9_src = normalize(row['rc9_exact_field'])
            new_val = normalize(suggested)
            verify_option_skeleton(rc9_src, old_zh, new_val, context=f'#{idx} {key}')
            approved_options.append(
                ApprovedItem(
                    idx, key, rid, 'options', old_src, old_zh, rc9_src, new_val, reason
                )
            )
        else:
            require(
                row['suggested_exact_new_field'] is None
                and isinstance(next_action, str)
                and bool(next_action.strip()),
                f'#{idx} 留审选项须保留 next_action 且不得含写入值',
            )
            held_options.append(
                HoldItem(idx, key, 'options', disp, reason, next_action)
            )

    for row in txt_doc['rows']:
        idx = row['canonical_index_zero_based']
        key = row['old_key']
        require(isinstance(idx, int) and isinstance(key, str), f'无效 text 行：{row}')
        claim(idx, key)
        rid = _parse_key(key, 'text')
        disp = row['disposition']
        reason = row['reason']
        next_action = row['next_action']
        require(isinstance(reason, str) and bool(reason.strip()), f'#{idx} 缺少理由')
        if disp == TEXT_APPROVED_DISPOSITION:
            approved_zh = row['approved_translation']
            old_src = normalize(row['old_source'])
            old_zh = normalize(row['old_translation'])
            rc9_src = normalize(row['rc9_exact_target'])
            require(
                isinstance(approved_zh, str)
                and normalize(approved_zh) == old_zh
                and next_action is None
                and check_rule_text(rc9_src, old_zh) is None,
                f'#{idx} 已批准正文须严格等于 canonical 旧译且通过守卫',
            )
            approved_text.append(
                ApprovedItem(
                    idx, key, rid, 'text', old_src, old_zh, rc9_src, old_zh, reason
                )
            )
        else:
            require(
                disp == 'held'
                and row['approved_translation'] is None
                and isinstance(next_action, str)
                and bool(next_action.strip()),
                f'#{idx} 留审正文须保留 next_action 且不得含写入值',
            )
            held_text.append(HoldItem(idx, key, 'text', disp, reason, next_action))

    require(
        len(approved_options) == 32, f'期望 32 条 options，实际 {len(approved_options)}'
    )
    require(
        len(held_options) == 33, f'期望 33 条留审 options，实际 {len(held_options)}'
    )
    require(len(approved_text) == 42, f'期望 42 条 text，实际 {len(approved_text)}')
    require(len(held_text) == 16, f'期望 16 条留审 text，实际 {len(held_text)}')
    return BatchManifest(
        tuple(approved_options),
        tuple(held_options),
        tuple(approved_text),
        tuple(held_text),
    )
