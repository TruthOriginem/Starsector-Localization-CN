"""Strict guards for B4 SetStoryOption-only rule scripts."""

from __future__ import annotations

import json
import re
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
CONTROL_FIELDS: tuple[str, ...] = ('id', 'trigger', 'conditions', 'notes')

APPROVED_INDICES: frozenset[int] = frozenset(
    {
        503,
        1754,
        2258,
        2497,
        2643,
        3559,
        4093,
        4121,
        4845,
        5186,
        5189,
        5192,
        5685,
        6131,
        6335,
        6437,
        6775,
        6850,
        6874,
        7493,
        7518,
        7568,
        7651,
        7694,
        7751,
        7811,
        7916,
        7927,
        7979,
        8314,
        8670,
        9325,
        11439,
        11482,
        11489,
        11492,
        11795,
        12031,
        12114,
    }
)
HELD_INDICES: frozenset[int] = frozenset({7717, 9382, 9391})

SET_STORY_OPTION_RE = re.compile(
    r'^SetStoryOption\s+(?P<option_id>\S+)\s+'
    r'(?:(?P<num_points>\d+)\s+(?P<bonus_xp_id>\S+)\s+)?'
    r'(?P<sound_id>\S+)\s+"(?P<log_text>(?:[^"\\]|\\.)*)"\s*$'
)
VAR_TOKEN_RE = re.compile(r'\$[A-Za-z0-9_.]+')


@dataclass(frozen=True)
class SetStoryOptionCall:
    option_id: str
    arg_count: int
    num_points: int
    bonus_xp_id: str
    sound_id: str
    log_text: str
    variables: tuple[str, ...]


@dataclass(frozen=True)
class StoryOptionItem:
    index: int
    key: str
    rule_id: str
    option_id: str
    option_owner_id: str
    arg_count: int
    num_points: int
    bonus_xp_id: str
    sound_id: str
    variables: tuple[str, ...]
    source: str
    translation: str

    @property
    def receipt_key(self) -> Key:
        return ('csv', RULES, self.key)

    def to_approval(self) -> Approval:
        return Approval(self.key, self.rule_id, self.source, self.translation)


@dataclass(frozen=True)
class HeldStoryOptionItem:
    index: int
    key: str
    rule_id: str
    option_id: str
    option_owner_id: str
    arg_count: int
    num_points: int
    bonus_xp_id: str
    sound_id: str
    variables: tuple[str, ...]
    disposition: str
    reason: str
    source: str
    rc8_translation: str

    @property
    def receipt_key(self) -> Key:
        return ('csv', RULES, self.key)


@dataclass(frozen=True)
class StoryOptionBatchManifest:
    approved: tuple[StoryOptionItem, ...]
    held: tuple[HeldStoryOptionItem, ...]

    @property
    def approved_keys(self) -> set[Key]:
        return {item.receipt_key for item in self.approved}

    @property
    def held_keys(self) -> set[Key]:
        return {item.receipt_key for item in self.held}


def parse_set_story_option_line(line: str, *, context: str) -> SetStoryOptionCall:
    """Parse one SetStoryOption command line into args and $variables."""
    match = SET_STORY_OPTION_RE.fullmatch(line)
    if not match:
        raise ReviewRequired(f'{context}：非合法 SetStoryOption 命令行：{line!r}')
    option_id = match.group('option_id')
    raw_points = match.group('num_points')
    raw_bxp = match.group('bonus_xp_id')
    sound_id = match.group('sound_id')
    log_text = match.group('log_text')
    if raw_points is not None:
        assert raw_bxp is not None
        arg_count = 5
        num_points = int(raw_points)
        bonus_xp_id = raw_bxp
    else:
        arg_count = 3
        num_points = 1
        bonus_xp_id = option_id
    variables = tuple(VAR_TOKEN_RE.findall(log_text))
    return SetStoryOptionCall(
        option_id=option_id,
        arg_count=arg_count,
        num_points=num_points,
        bonus_xp_id=bonus_xp_id,
        sound_id=sound_id,
        log_text=log_text,
        variables=variables,
    )


def verify_story_option_script_diff(
    source: str, translation: str, *, context: str
) -> SetStoryOptionCall:
    """Verify only one SetStoryOption logText differs while args stay fixed."""
    src_lines = source.splitlines()
    zh_lines = translation.splitlines()
    if len(src_lines) != len(zh_lines):
        raise ReviewRequired(
            f'{context}：$script 行数变化（{len(src_lines)} -> {len(zh_lines)}）'
        )
    diffs: list[tuple[str, str]] = [
        (s_line, z_line)
        for s_line, z_line in zip(src_lines, zh_lines, strict=True)
        if s_line != z_line
    ]
    if len(diffs) != 1:
        raise ReviewRequired(
            f'{context}：预期恰好 1 行 SetStoryOption 变更，实际 {len(diffs)} 行'
        )
    s_line, z_line = diffs[0]
    src_call = parse_set_story_option_line(s_line, context=f'{context}[原文]')
    zh_call = parse_set_story_option_line(z_line, context=f'{context}[译文]')
    if (
        src_call.option_id != zh_call.option_id
        or src_call.arg_count != zh_call.arg_count
        or src_call.num_points != zh_call.num_points
        or src_call.bonus_xp_id != zh_call.bonus_xp_id
        or src_call.sound_id != zh_call.sound_id
    ):
        raise ReviewRequired(f'{context}：SetStoryOption 非显示参数发生变化')
    if src_call.variables != zh_call.variables:
        raise ReviewRequired(
            f'{context}：变量占位符不一致'
            f'（{src_call.variables} != {zh_call.variables}）'
        )
    if not zh_call.log_text.strip() or zh_call.log_text == src_call.log_text:
        raise ReviewRequired(f'{context}：SetStoryOption 日志文本为空或未翻译')
    return src_call


def load_manifest(path: Path = MANIFEST_PATH) -> StoryOptionBatchManifest:
    """Load and validate the 39 approved and 3 held B4 SetStoryOption entries."""
    raw = json.loads(path.read_text(encoding='utf-8'))
    raw_approved = raw['approved']
    raw_held = raw['held']
    if {int(r['index']) for r in raw_approved} != APPROVED_INDICES or len(
        raw_approved
    ) != len(APPROVED_INDICES):
        raise ReviewRequired('B4 SetStoryOption 批准清单索引不符')
    if {int(r['index']) for r in raw_held} != HELD_INDICES or len(raw_held) != len(
        HELD_INDICES
    ):
        raise ReviewRequired('B4 SetStoryOption 留审清单索引不符')

    approved: list[StoryOptionItem] = []
    for row in raw_approved:
        key = str(row['key'])
        rid = str(row['id'])
        if key != f'rules.csv#{rid}$script':
            raise ReviewRequired(f'{key}：批准清单键格式错误')
        call = verify_story_option_script_diff(
            row['source'], row['translation'], context=key
        )
        if (
            call.option_id != row['option_id']
            or call.arg_count != int(row['arg_count'])
            or call.num_points != int(row['num_points'])
            or call.bonus_xp_id != row['bonus_xp_id']
            or call.sound_id != row['sound_id']
            or list(call.variables) != list(row['variables'])
        ):
            raise ReviewRequired(f'{key}：批准清单元数据与脚本解析结果不符')
        approved.append(
            StoryOptionItem(
                index=int(row['index']),
                key=key,
                rule_id=rid,
                option_id=call.option_id,
                option_owner_id=str(row['option_owner_id']),
                arg_count=call.arg_count,
                num_points=call.num_points,
                bonus_xp_id=call.bonus_xp_id,
                sound_id=call.sound_id,
                variables=call.variables,
                source=str(row['source']),
                translation=str(row['translation']),
            )
        )

    held: list[HeldStoryOptionItem] = []
    for row in raw_held:
        key = str(row['key'])
        rid = str(row['id'])
        if key != f'rules.csv#{rid}$script':
            raise ReviewRequired(f'{key}：留审清单键格式错误')
        call = verify_story_option_script_diff(
            row['source'], row['rc8_translation'], context=key
        )
        if (
            call.option_id != row['option_id']
            or call.arg_count != int(row['arg_count'])
            or call.num_points != int(row['num_points'])
            or call.bonus_xp_id != row['bonus_xp_id']
            or call.sound_id != row['sound_id']
            or list(call.variables) != list(row['variables'])
        ):
            raise ReviewRequired(f'{key}：留审清单元数据与脚本解析结果不符')
        held.append(
            HeldStoryOptionItem(
                index=int(row['index']),
                key=key,
                rule_id=rid,
                option_id=call.option_id,
                option_owner_id=str(row['option_owner_id']),
                arg_count=call.arg_count,
                num_points=call.num_points,
                bonus_xp_id=call.bonus_xp_id,
                sound_id=call.sound_id,
                variables=call.variables,
                disposition=str(row['disposition']),
                reason=str(row['reason']),
                source=str(row['source']),
                rc8_translation=str(row['rc8_translation']),
            )
        )

    return StoryOptionBatchManifest(approved=tuple(approved), held=tuple(held))


def approvals() -> list[Approval]:
    """Return the 39 approved SetStoryOption script entries as Approval objects."""
    return [item.to_approval() for item in load_manifest().approved]


def verify_option_associations(
    rows: Mapping[str, Mapping[str, str]],
    *,
    manifest: StoryOptionBatchManifest | None = None,
) -> None:
    """Verify every SetStoryOption option_id is defined in its owner rule's options."""
    loaded = manifest if manifest is not None else load_manifest()
    for item in (*loaded.approved, *loaded.held):
        owner = rows.get(item.option_owner_id)
        if owner is None:
            raise ReviewRequired(f'{item.key}：缺少选项宿主规则 {item.option_owner_id}')
        options_text = owner.get('options', '')
        pattern = re.compile(rf'(?m)^(?:\d+:)?{re.escape(item.option_id)}:')
        if not pattern.search(options_text):
            raise ReviewRequired(
                f'{item.key}：宿主规则 {item.option_owner_id}$options '
                f'中未声明选项 {item.option_id}'
            )


def verify_legacy_sources(
    original: Mapping[str, Mapping[str, str]],
    translated: Mapping[str, Mapping[str, str]],
    stock: Mapping[str, Mapping[str, str]],
    *,
    manifest: StoryOptionBatchManifest | None = None,
) -> None:
    """Verify RC8 source, RC8 translation and RC9 control fields for 42 rules."""
    loaded = manifest if manifest is not None else load_manifest()
    for item in loaded.approved:
        old_row = original.get(item.rule_id, {})
        zh_row = translated.get(item.rule_id, {})
        rc9_row = stock.get(item.rule_id, {})
        if (
            old_row.get('script') != item.source
            or rc9_row.get('script') != item.source
            or zh_row.get('script') != item.translation
            or any(old_row.get(f) != rc9_row.get(f) for f in CONTROL_FIELDS)
        ):
            raise ReviewRequired(f'{item.key}：RC8 原文、旧译或 RC9 控制字段不符')
    for held_item in loaded.held:
        old_row = original.get(held_item.rule_id, {})
        zh_row = translated.get(held_item.rule_id, {})
        rc9_row = stock.get(held_item.rule_id, {})
        if (
            old_row.get('script') != held_item.source
            or rc9_row.get('script') != held_item.source
            or zh_row.get('script') != held_item.rc8_translation
            or any(old_row.get(f) != rc9_row.get(f) for f in CONTROL_FIELDS)
        ):
            raise ReviewRequired(
                f'{held_item.key}：留审项 RC8 原文、旧译或 RC9 控制字段不符'
            )
    verify_option_associations(stock, manifest=loaded)


def verify_overlay(
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: StoryOptionBatchManifest | None = None,
) -> None:
    """Verify exact script state for the 39 approved and 3 held B4 rules.

    Note: sibling display columns (`text`, `options`) on the same rule rows are
    deliberately NOT asserted to remain English, so concurrent batches (such as
    #7444 / 678 same-key text reuse) can translate them independently.
    """
    loaded = manifest if manifest is not None else load_manifest()
    approved_keys = loaded.approved_keys
    present = approved_keys & receipts
    if present and present != approved_keys:
        missing = sorted(approved_keys - present)
        raise ReviewRequired(
            f'B4 SetStoryOption 39 键回执不完整（缺失 {len(missing)} 条）：'
            f'{missing[:3]}'
        )
    batch_applied = bool(present)

    for item in loaded.approved:
        stock_row = stock.get(item.rule_id)
        overlay_row = overlay.get(item.rule_id)
        if stock_row is None or overlay_row is None:
            raise ReviewRequired(
                f'{item.key}：stock 或 overlay 缺少规则 {item.rule_id}'
            )
        if stock_row.get('script') != item.source:
            raise ReviewRequired(f'{item.key}：RC9 原版脚本原文不符')
        for ctrl in CONTROL_FIELDS:
            if stock_row.get(ctrl) != overlay_row.get(ctrl):
                raise ReviewRequired(f'{item.key}：overlay 控制字段 {ctrl} 偏离 stock')
        expected = item.translation if batch_applied else item.source
        if overlay_row.get('script') != expected:
            raise ReviewRequired(f'{item.key}：脚本译文或回执状态不符')

    for held_item in loaded.held:
        stock_row = stock.get(held_item.rule_id)
        overlay_row = overlay.get(held_item.rule_id)
        if stock_row is None or overlay_row is None:
            raise ReviewRequired(
                f'{held_item.key}：stock 或 overlay 缺少留审规则 {held_item.rule_id}'
            )
        if stock_row.get('script') != held_item.source:
            raise ReviewRequired(f'{held_item.key}：留审规则原版脚本原文不符')
        for ctrl in CONTROL_FIELDS:
            if stock_row.get(ctrl) != overlay_row.get(ctrl):
                raise ReviewRequired(
                    f'{held_item.key}：留审规则控制字段 {ctrl} 偏离 stock'
                )
        if held_item.receipt_key in receipts or (
            overlay_row.get('script') != stock_row.get('script')
        ):
            raise ReviewRequired(f'{held_item.key}：{held_item.reason}')


def verify_inventory_and_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[Key],
    *,
    manifest: StoryOptionBatchManifest | None = None,
) -> None:
    """Audit hook combining inventory binding checks with verify_overlay."""
    loaded = manifest if manifest is not None else load_manifest()
    for item in loaded.approved:
        entry = inventory.get(item.receipt_key)
        if entry is None:
            raise ReviewRequired(f'{item.key}：盘点缺失')
        if (
            entry.status != 'review_rule_action_or_markup'
            or normalize(entry.source) != item.source
            or normalize(entry.translation) != item.translation
            or normalize(entry.target or '') != item.source
        ):
            raise ReviewRequired(f'{item.key}：盘点记录与批准清单不符')
    for held_item in loaded.held:
        entry = inventory.get(held_item.receipt_key)
        if entry is None:
            raise ReviewRequired(f'{held_item.key}：留审项盘点缺失')
        if (
            entry.status != 'review_rule_action_or_markup'
            or normalize(entry.source) != held_item.source
            or normalize(entry.translation) != held_item.rc8_translation
            or normalize(entry.target or '') != held_item.source
        ):
            raise ReviewRequired(f'{held_item.key}：留审项盘点记录与清单不符')
    verify_overlay(stock, overlay, receipts, manifest=loaded)
