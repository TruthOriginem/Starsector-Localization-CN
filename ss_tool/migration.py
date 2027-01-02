"""低频离线通用 ParaTranz 词条变更清单工具（仅依赖 Python 3.14 标准库）。

面向单份 ParaTranz JSON 词条文件（``list[dict]``），提供离线迁移清单生成、
可逆批次应用与当前有效词条导出，不访问线上 ParaTranz API 或本地游戏目录。

核心流程：
1. ``plan(old, current, ...)``：
   对比旧快照 ``old`` 与目标定义 ``current``，结合显式 ``renames``（旧键→新键）、
   ``retire``（明确退役旧键）、``historical_retire``（双版均未启用的历史键）
   与 ``questions``（新键→疑问说明），生成包含完整
   ``before``/``after`` 快照与顺序的变更清单。
2. ``apply(rows, changes, *, reverse=False)``：
   将整份或小批变更清单应用到 ``rows``；``reverse=True`` 时按 ``after``→``before``
   可逆还原，并在前后两个方向执行漂移与冲突检查。
3. ``export_active(rows, *, active_keys=None, snapshot_fields_only=False)``：
   过滤已在 ``context`` 标记退役的旧词条，仅导出当前有效词条
   （含尚未翻译的新增项）。可通过 ``active_keys`` 对照目标键集合做完整性校验，
   并通过 ``snapshot_fields_only=True`` 剥离平台 ``id`` 与自定义属性，生成仅含
   ``key/original/translation/stage/context`` 的 Git 工作树快照。
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from para_tranz.config import merge_notes, split_header, split_navigation
from para_tranz.jar_loader.v3_context import merge_context as merge_jar_context
from para_tranz.values import VALID_STAGES, is_intentional_empty

VALID_OPS: frozenset[str] = frozenset({'add', 'update', 'rename', 'retire'})
SNAPSHOT_FIELDS: tuple[str, ...] = (
    'key',
    'original',
    'translation',
    'stage',
    'context',
)
DEFAULT_RETIRED_VERSION = '0.98a-RC8'
RETIRED_CONTEXT_PREFIX = '最后适用版本：'
# 这项证据只适用于本次核过的两个版本，不能从收录时间推断最后使用时间。
HISTORICAL_PREFIX = '历史退役：'
HISTORICAL_MARKER = (
    f'{HISTORICAL_PREFIX}最后收录版本：{DEFAULT_RETIRED_VERSION}；'
    '0.98a-RC8 与 0.98.5a-RC9 均未启用'
)
QUESTION_CONTEXT_PREFIX = '疑问说明：'


def _require_non_empty_str(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f'{label} 必须为非空字符串')
    return value


def _require_str(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f'{label} 必须为字符串')
    return value


def _require_stage(value: Any, label: str) -> int:
    if type(value) is not int or value not in VALID_STAGES:
        raise ValueError(f'{label} 存在非法 stage：{value!r}')
    return value


def _extract_jar_name(key: str) -> str | None:
    """提取 Jar 词条键所属的 .jar 文件名；非 Jar 键返回 None。"""
    head = key.split('#', 1)[0].split(':', 1)[0]
    if head.lower().endswith('.jar'):
        return head
    return None


def _ensure_single_jar_scope(
    keys: Iterable[str], scope_name: str
) -> tuple[bool, str | None]:
    """校验同一输入集合内不混用不同 Jar 或混杂 Jar 与非 Jar 键。"""
    saw_any = False
    jar_names: set[str | None] = set()
    for key in keys:
        saw_any = True
        jar_names.add(_extract_jar_name(key))
    if len(jar_names) > 1:
        names = sorted(str(x) for x in jar_names)
        raise ValueError(f'{scope_name} 存在跨 Jar 或 Jar 与非 Jar 混用：{names}')
    return saw_any, next(iter(jar_names)) if jar_names else None


def _validate_cross_jar_pair(old_key: str, new_key: str, context: str) -> None:
    old_jar = _extract_jar_name(old_key)
    new_jar = _extract_jar_name(new_key)
    if old_jar != new_jar:
        raise ValueError(f'{context} 跨 Jar 错配：{old_key!r} -> {new_key!r}')


def is_retired(row: Mapping[str, Any]) -> bool:
    """判断词条是否已在 context 中标注退役。"""
    context = row.get('context', '')
    if not isinstance(context, str) or not context:
        return False
    return any(
        line.strip().startswith((RETIRED_CONTEXT_PREFIX, HISTORICAL_PREFIX))
        for line in context.splitlines()
    )


def _append_context_line(base: str, line: str) -> str:
    trimmed = base.rstrip('\n')
    if not trimmed:
        return line
    if any(existing == line for existing in trimmed.splitlines()):
        return base
    return f'{trimmed}\n{line}'


def _validate_old_rows(
    rows: Sequence[Mapping[str, Any]], scope_name: str = 'old'
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    if isinstance(rows, (str, bytes)) or not isinstance(rows, Sequence):
        raise TypeError(f'{scope_name} 必须为词条列表')
    copied: list[dict[str, Any]] = []
    by_key: dict[str, dict[str, Any]] = {}
    seen_ids: set[Any] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise ValueError(f'{scope_name}[{index}] 必须为 dict')
        key = _require_non_empty_str(row.get('key'), f'{scope_name}[{index}].key')
        if key in by_key:
            raise ValueError(f'{scope_name} 存在重复 key：{key!r}')
        _require_str(row.get('original'), f'{scope_name}[{index}].original')
        _require_str(row.get('translation'), f'{scope_name}[{index}].translation')
        _require_stage(row.get('stage'), f'{scope_name}[{index}].stage')
        if 'context' in row:
            _require_str(row['context'], f'{scope_name}[{index}].context')
        if 'id' in row and row['id'] is not None:
            row_id = row['id']
            if isinstance(row_id, bool) or not isinstance(row_id, (int, str)):
                raise ValueError(f'{scope_name}[{index}].id 类型非法：{row_id!r}')
            if row_id in seen_ids:
                raise ValueError(f'{scope_name} 存在重复 id：{row_id!r}')
            seen_ids.add(row_id)
        item = copy.deepcopy(dict(row))
        copied.append(item)
        by_key[key] = item
    return copied, by_key


def _validate_current_rows(
    rows: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    if isinstance(rows, (str, bytes)) or not isinstance(rows, Sequence):
        raise TypeError('current 必须为词条列表')
    copied: list[dict[str, Any]] = []
    by_key: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise ValueError(f'current[{index}] 必须为 dict')
        key = _require_non_empty_str(row.get('key'), f'current[{index}].key')
        if key in by_key:
            raise ValueError(f'current 存在重复 key：{key!r}')
        _require_str(row.get('original'), f'current[{index}].original')
        if 'context' in row:
            split_header(_require_str(row['context'], f'current[{index}].context'))
        item: dict[str, Any] = {
            'key': key,
            'original': row['original'],
        }
        if 'context' in row:
            item['context'] = row['context']
        copied.append(item)
        by_key[key] = item
    return copied, by_key


def _normalize_renames(
    renames: Mapping[str, str] | None,
    old_by_key: Mapping[str, Mapping[str, Any]],
    current_by_key: Mapping[str, Mapping[str, Any]],
) -> dict[str, str]:
    if renames is None:
        return {}
    if not isinstance(renames, Mapping):
        raise TypeError('renames 必须为旧键→新键映射')
    normalized: dict[str, str] = {}
    reverse_seen: dict[str, str] = {}
    for raw_old, raw_new in renames.items():
        old_key = _require_non_empty_str(raw_old, 'renames 旧键')
        new_key = _require_non_empty_str(raw_new, 'renames 新键')
        if old_key == new_key:
            raise ValueError(f'renames 不允许自映射：{old_key!r}')
        if old_key not in old_by_key:
            raise ValueError(f'renames 中的旧键不存在于 old：{old_key!r}')
        if is_retired(old_by_key[old_key]):
            raise ValueError(f'renames 不能操作已退役词条：{old_key!r}')
        if new_key not in current_by_key:
            raise ValueError(f'renames 中的新键不存在于 current：{new_key!r}')
        _validate_cross_jar_pair(old_key, new_key, 'renames')
        if new_key in reverse_seen:
            first_key = reverse_seen[new_key]
            raise ValueError(
                f'renames 多对一冲突：{first_key!r} 与 {old_key!r} 均指向 {new_key!r}'
            )
        reverse_seen[new_key] = old_key
        normalized[old_key] = new_key
    return normalized


def _normalize_retire(
    retire: Iterable[str],
    old_by_key: Mapping[str, Mapping[str, Any]],
    current_by_key: Mapping[str, Mapping[str, Any]],
    renames: Mapping[str, str],
) -> set[str]:
    if isinstance(retire, (str, bytes)):
        raise TypeError('retire 必须为旧键可迭代集合，不能为单个字符串')
    retire_set: set[str] = set()
    for raw_key in retire:
        key = _require_non_empty_str(raw_key, 'retire 键')
        if key in retire_set:
            raise ValueError(f'retire 存在重复键：{key!r}')
        if key not in old_by_key:
            raise ValueError(f'retire 中的键不存在于 old：{key!r}')
        if is_retired(old_by_key[key]):
            raise ValueError(f'retire 中的键已处于退役状态：{key!r}')
        if key in renames:
            raise ValueError(f'词条键同时出现在 retire 与 renames 中：{key!r}')
        if key in current_by_key:
            raise ValueError(f'retire 中的键仍存在于 current 中：{key!r}')
        retire_set.add(key)
    return retire_set


def _normalize_questions(
    questions: Mapping[str, str] | None,
    current_by_key: Mapping[str, Mapping[str, Any]],
) -> dict[str, str]:
    if questions is None:
        return {}
    if not isinstance(questions, Mapping):
        raise TypeError('questions 必须为新键→说明映射')
    normalized: dict[str, str] = {}
    for raw_key, raw_note in questions.items():
        key = _require_non_empty_str(raw_key, 'questions 键')
        if key not in current_by_key:
            raise ValueError(f'questions 中的键不存在于 current：{key!r}')
        note = _require_str(raw_note, f'questions[{key!r}]').strip()
        if not note:
            raise ValueError(f'questions[{key!r}] 疑问说明不能为空')
        normalized[key] = note
    return normalized


_SOURCE = re.compile(
    r'\r?\n(?:文件：[^\r\n]+\.csv\r?\n行：[0-9]{5}'
    r'|源文件：[^\r\n]+\.txt'
    r'|源文件：[^\r\n]+\r?\n数据路径：\$[^\r\n]+(?:\r?\n（词条内容为json key值）)?'
    r'|文件：[^\r\n]+\.java\r?\n源码序号：[0-9]+(?:\r?\n同值序号：[0-9]+)?'
    r'\r?\n原始数据："[^\r\n]*"\r?\n译文数据："[^\r\n]*")(?=\r?\n|\Z)'
)


def _text_parts(text: str) -> tuple[str, str]:
    version, _, body = split_header(text)
    if not version:
        return '', '\n' + text if text else ''
    source = _SOURCE.match(body)
    notes = body[source.end() :] if source else body
    return text[: len(text) - len(notes)], notes


def merge_context(key: str, current: str, previous: Mapping[str, Any]) -> str:
    """只采用目标定义中的机器头和导航；双方的人工附注按整行合并。"""
    current, link = split_navigation(current)
    old, _ = split_navigation(previous.get('context', ''))
    if key.partition('#')[0].endswith('.jar'):
        merged = merge_jar_context(key, current, dict(previous, context=old))
    else:
        header, notes = _text_parts(current)
        if not header:
            return current + link
        previous_header, prior = _text_parts(old)
        merged = merge_notes(header, prior, notes, previous_header=previous_header)
    return merged + link


def _build_matched_after(
    old_row: Mapping[str, Any],
    cur_row: Mapping[str, Any],
    target_key: str,
    question_note: str | None,
) -> dict[str, Any]:
    after = copy.deepcopy(dict(old_row))
    after['key'] = target_key
    source_changed = old_row['original'] != cur_row['original']
    after['original'] = cur_row['original']

    if 'context' in cur_row:
        base_context = merge_context(target_key, cur_row['context'], old_row)
    elif 'context' in old_row:
        base_context = old_row['context']
    else:
        base_context = None

    if is_intentional_empty(old_row['translation'], old_row['stage']):
        if question_note is not None:
            raise ValueError(f'有意写空的词条 {target_key!r} 不能改为疑问状态')
    elif source_changed:
        if question_note is not None:
            raise ValueError(
                f'原文已变化的词条 {target_key!r} 必须重置为 stage 0，'
                '不能标记疑问 stage 2'
            )
        # 旧原文的逐字副本会覆盖新版命令；不对真实译文做归一化猜测。
        if old_row['translation'] == old_row['original']:
            after['translation'] = ''
        after['stage'] = 0
    elif question_note is not None:
        after['stage'] = 2
        base_context, link = split_navigation(base_context or '')
        note_line = f'{QUESTION_CONTEXT_PREFIX}{question_note}'
        if not base_context:
            base_context = note_line
        elif note_line not in base_context.splitlines():
            separator = '' if base_context.endswith('\n') else '\n'
            base_context += separator + note_line
        base_context += link

    if base_context is not None:
        after['context'] = base_context
    return after


def plan(
    old: Sequence[Mapping[str, Any]],
    current: Sequence[Mapping[str, Any]],
    *,
    renames: Mapping[str, str] | None = None,
    retire: Iterable[str] = (),
    historical_retire: Iterable[str] = (),
    questions: Mapping[str, str] | None = None,
    last_version: str = DEFAULT_RETIRED_VERSION,
) -> list[dict[str, Any]]:
    """对比旧快照与目标定义，生成离线可逆的词条变更清单。"""
    if not isinstance(last_version, str) or not last_version.strip():
        raise ValueError('last_version 必须为非空版本字符串')
    retired_version = last_version.strip()

    old_rows, old_by_key = _validate_old_rows(old, 'old')
    current_rows, current_by_key = _validate_current_rows(current)

    has_old, old_jar = _ensure_single_jar_scope(old_by_key.keys(), 'old')
    has_cur, cur_jar = _ensure_single_jar_scope(current_by_key.keys(), 'current')
    if has_old and has_cur and old_jar != cur_jar:
        raise ValueError(f'old 与 current 所属包体不匹配：{old_jar!r} != {cur_jar!r}')

    rename_map = _normalize_renames(renames, old_by_key, current_by_key)
    retire_set = _normalize_retire(retire, old_by_key, current_by_key, rename_map)
    history = _normalize_retire(
        historical_retire, old_by_key, current_by_key, rename_map
    )
    if history:
        if not old_jar or retired_version != DEFAULT_RETIRED_VERSION:
            raise ValueError('历史退役仅适用于已复核的 RC8 Jar 旧键')
        if history & retire_set:
            raise ValueError('同一旧键不能同时指定最后适用版本与历史退役')
        retire_set.update(history)
    question_map = _normalize_questions(questions, current_by_key)

    for old_key, old_row in old_by_key.items():
        if is_retired(old_row):
            if old_key in current_by_key or old_key in question_map:
                raise ValueError(
                    f'已退役词条不能重新进入 current 或 questions：{old_key!r}'
                )
            continue
        if (
            old_key not in current_by_key
            and old_key not in rename_map
            and old_key not in retire_set
        ):
            raise ValueError(f'未明确处置的缺失旧词条，拒绝擅自退役：{old_key!r}')

    # 检测 rename 目标键与未迁移的同键旧词条冲突
    for old_key, new_key in rename_map.items():
        if (
            new_key in old_by_key
            and not is_retired(old_by_key[new_key])
            and new_key not in rename_map
            and new_key not in retire_set
        ):
            raise ValueError(
                f'renames 目标键冲突：{old_key!r} -> {new_key!r} 与既有未迁移词条冲突'
            )

    matched_targets: set[str] = set()
    changes: list[dict[str, Any]] = []

    for old_row in old_rows:
        old_key = old_row['key']
        if is_retired(old_row):
            continue
        if old_key in retire_set:
            after = copy.deepcopy(old_row)
            marker = (
                HISTORICAL_MARKER
                if old_key in history
                else f'{RETIRED_CONTEXT_PREFIX}{retired_version}'
            )
            after['context'] = _append_context_line(old_row.get('context', ''), marker)
            changes.append(
                {
                    'op': 'retire',
                    'old_key': old_key,
                    'new_key': None,
                    'before': copy.deepcopy(old_row),
                    'after': after,
                }
            )
            continue

        target_key = rename_map.get(old_key, old_key)
        cur_row = current_by_key[target_key]
        matched_targets.add(target_key)
        after = _build_matched_after(
            old_row, cur_row, target_key, question_map.get(target_key)
        )
        if old_key != target_key:
            changes.append(
                {
                    'op': 'rename',
                    'old_key': old_key,
                    'new_key': target_key,
                    'before': copy.deepcopy(old_row),
                    'after': after,
                }
            )
        elif after != old_row:
            changes.append(
                {
                    'op': 'update',
                    'old_key': old_key,
                    'new_key': target_key,
                    'before': copy.deepcopy(old_row),
                    'after': after,
                }
            )

    for cur_row in current_rows:
        target_key = cur_row['key']
        if target_key in matched_targets:
            continue
        if target_key in question_map:
            raise ValueError(
                f'新增词条 {target_key!r} 一律为空译 stage 0，不能标记疑问 stage 2'
            )
        changes.append(
            {
                'op': 'add',
                'old_key': None,
                'new_key': target_key,
                'before': None,
                'after': {
                    'key': target_key,
                    'original': cur_row['original'],
                    'translation': '',
                    'stage': 0,
                    'context': cur_row.get('context', ''),
                },
            }
        )

    return changes


def _validate_change_record(change: Mapping[str, Any], index: int) -> dict[str, Any]:
    if not isinstance(change, Mapping):
        raise ValueError(f'changes[{index}] 必须为 dict')
    op = change.get('op')
    if op not in VALID_OPS:
        raise ValueError(f'changes[{index}].op 非法：{op!r}')
    before = change.get('before')
    after = change.get('after')

    if op == 'add':
        if before is not None:
            raise ValueError(f'changes[{index}] add 操作的 before 必须为 None')
        if not isinstance(after, Mapping):
            raise ValueError(f'changes[{index}] add 操作缺少 after')
        if 'id' in after:
            raise ValueError(f'changes[{index}] 新增词条不得包含或伪造平台 id')
        new_key = _require_non_empty_str(
            after.get('key'), f'changes[{index}].after.key'
        )
        _require_str(after.get('original'), f'changes[{index}].after.original')
        if (
            after.get('translation') != ''
            or type(after.get('stage')) is not int
            or after.get('stage') != 0
        ):
            raise ValueError(f'changes[{index}] 新增词条必须为空译且 stage 为 0')
        if 'context' in after:
            _require_str(after['context'], f'changes[{index}].after.context')
        if 'old_key' in change and change['old_key'] is not None:
            raise ValueError(f'changes[{index}] add 操作 old_key 必须为 None')
        if 'new_key' in change and change['new_key'] != new_key:
            raise ValueError(f'changes[{index}] new_key 与 after.key 不一致')
        return {'op': op, 'before': None, 'after': copy.deepcopy(dict(after))}

    if not isinstance(before, Mapping) or not isinstance(after, Mapping):
        raise ValueError(f'changes[{index}] {op} 操作必须同时包含 before 与 after')
    _, before_by_key = _validate_old_rows([before], f'changes[{index}].before')
    _, after_by_key = _validate_old_rows([after], f'changes[{index}].after')
    old_key = next(iter(before_by_key))
    new_key = next(iter(after_by_key))

    if 'old_key' in change and change['old_key'] != old_key:
        raise ValueError(f'changes[{index}] old_key 与 before.key 不一致')

    if op == 'retire':
        if old_key != new_key:
            raise ValueError(
                f'changes[{index}] retire 操作不能修改 key：{old_key!r} -> {new_key!r}'
            )
        if 'new_key' in change and change['new_key'] is not None:
            raise ValueError(f'changes[{index}] retire 操作 new_key 必须为 None')
        if is_retired(before):
            raise ValueError(f'changes[{index}] retire 操作的 before 已处于退役状态')
        if not is_retired(after):
            raise ValueError(
                f'changes[{index}] retire 操作的 after.context 缺少退役版本标记'
            )
    elif op == 'rename':
        if old_key == new_key:
            raise ValueError(
                f'changes[{index}] rename 操作 old_key 与 new_key 不能相同'
            )
        if 'new_key' in change and change['new_key'] != new_key:
            raise ValueError(f'changes[{index}] new_key 与 after.key 不一致')
        _validate_cross_jar_pair(old_key, new_key, f'changes[{index}]')
    elif op == 'update':
        if old_key != new_key:
            raise ValueError(
                f'changes[{index}] update 操作不能修改 key：{old_key!r} -> {new_key!r}'
            )
        if 'new_key' in change and change['new_key'] != new_key:
            raise ValueError(f'changes[{index}] new_key 与 after.key 不一致')
        if before == after:
            raise ValueError(f'changes[{index}] update 操作的 before 与 after 完全相同')

    return {
        'op': op,
        'before': copy.deepcopy(dict(before)),
        'after': copy.deepcopy(dict(after)),
    }


def apply(
    rows: Sequence[Mapping[str, Any]],
    changes: Sequence[Mapping[str, Any]],
    *,
    reverse: bool = False,
) -> list[dict[str, Any]]:
    """离线应用或可逆回退词条变更清单，并在操作前检测漂移与冲突。"""
    if isinstance(changes, (str, bytes)) or not isinstance(changes, Sequence):
        raise TypeError('changes 必须为变更记录列表')

    base_rows, base_by_key = _validate_old_rows(rows, 'rows')
    ordered_changes = [_validate_change_record(c, i) for i, c in enumerate(changes)]
    if reverse:
        ordered_changes = list(reversed(ordered_changes))

    existing_changes: dict[str, dict[str, Any]] = {}
    adds: list[dict[str, Any]] = []
    removals: dict[str, dict[str, Any]] = {}
    produced_keys: set[str] = set()

    for change in ordered_changes:
        op = change['op']
        if not reverse:
            if op == 'add':
                target_key = change['after']['key']
                if target_key in produced_keys:
                    raise ValueError(f'变更清单存在重复目标键：{target_key!r}')
                produced_keys.add(target_key)
                adds.append(copy.deepcopy(change['after']))
                continue

            src_key = change['before']['key']
            dst_key = change['after']['key']
            if src_key in existing_changes:
                raise ValueError(f'变更清单重复操作源键：{src_key!r}')
            if src_key not in base_by_key:
                raise ValueError(f'漂移检测失败：rows 中缺少待变更词条 {src_key!r}')
            if base_by_key[src_key] != change['before']:
                raise ValueError(
                    f'漂移检测失败：词条 {src_key!r} 当前内容与 before 不一致'
                )
            if dst_key in produced_keys:
                raise ValueError(f'变更清单存在重复目标键：{dst_key!r}')
            produced_keys.add(dst_key)
            existing_changes[src_key] = copy.deepcopy(change['after'])
        else:
            if op == 'add':
                src_key = change['after']['key']
                if src_key in removals or src_key in existing_changes:
                    raise ValueError(f'变更清单重复回退键：{src_key!r}')
                if src_key not in base_by_key:
                    raise ValueError(
                        f'漂移检测失败：rows 中缺少待回退新增词条 {src_key!r}'
                    )
                if base_by_key[src_key] != change['after']:
                    raise ValueError(
                        f'漂移检测失败：新增词条 {src_key!r} 当前内容与 after 不一致'
                    )
                removals[src_key] = change['after']
                continue

            src_key = change['after']['key']
            dst_key = change['before']['key']
            if src_key in existing_changes or src_key in removals:
                raise ValueError(f'变更清单重复回退键：{src_key!r}')
            if src_key not in base_by_key:
                raise ValueError(f'漂移检测失败：rows 中缺少待回退词条 {src_key!r}')
            if base_by_key[src_key] != change['after']:
                raise ValueError(
                    f'漂移检测失败：词条 {src_key!r} 当前内容与 after 不一致'
                )
            if dst_key in produced_keys:
                raise ValueError(f'回退清单存在重复恢复键：{dst_key!r}')
            produced_keys.add(dst_key)
            existing_changes[src_key] = copy.deepcopy(change['before'])

    consumed_keys = set(existing_changes.keys()) | set(removals.keys())
    untouched_keys = set(base_by_key.keys()) - consumed_keys
    collisions = untouched_keys & produced_keys
    if collisions:
        sample = ', '.join(sorted(collisions)[:3])
        raise ValueError(f'键冲突：目标键已被未变更词条占用：{sample}')

    result: list[dict[str, Any]] = []
    for row in base_rows:
        key = row['key']
        if key in removals:
            continue
        if key in existing_changes:
            result.append(existing_changes[key])
        else:
            result.append(copy.deepcopy(row))
    if not reverse:
        result.extend(adds)

    _validate_old_rows(result, 'result')
    _ensure_single_jar_scope((row['key'] for row in result), 'result')
    return result


def export_active(
    rows: Sequence[Mapping[str, Any]],
    *,
    active_keys: Iterable[str] | None = None,
    snapshot_fields_only: bool = False,
) -> list[dict[str, Any]]:
    """导出当前有效词条，自动过滤已标记退役的记录。

    参数说明：
    - ``rows``：待导出的 ParaTranz 词条列表（通常来自 ``apply`` 输出或本地快照）。
    - ``active_keys``：可选的目标有效键集合；传入时校验导出结果与目标集合完全一致，
      防止漏导、多导或把已退役键误作有效项。
    - ``snapshot_fields_only``：默认 ``False`` 保留 ``id`` 与自定义属性；
      设为 ``True`` 时仅保留 ``key/original/translation/stage/context``，
      用于生成干净的 Git 快照。
    """
    validated_rows, _ = _validate_old_rows(rows, 'rows')
    active_rows = [row for row in validated_rows if not is_retired(row)]

    if active_keys is not None:
        if isinstance(active_keys, (str, bytes)):
            raise TypeError('active_keys 必须为键集合，不能为单个字符串')
        expected_keys: set[str] = set()
        for raw_key in active_keys:
            expected_keys.add(_require_non_empty_str(raw_key, 'active_keys 元素'))
        actual_keys = {row['key'] for row in active_rows}
        missing = expected_keys - actual_keys
        extra = actual_keys - expected_keys
        if missing or extra:
            parts: list[str] = []
            if missing:
                parts.append(f'缺少有效词条 {sorted(missing)[:3]}')
            if extra:
                parts.append(f'存在多余有效词条 {sorted(extra)[:3]}')
            raise ValueError('有效词条与 active_keys 不一致：' + '；'.join(parts))

    if not snapshot_fields_only:
        return active_rows

    return [
        {
            'key': row['key'],
            'original': row['original'],
            'translation': row['translation'],
            'stage': row['stage'],
            'context': row.get('context', ''),
        }
        for row in active_rows
    ]
