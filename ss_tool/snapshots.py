"""离线读取有效快照，按键校验词条及跨文件依赖。"""

import json
from pathlib import Path

from para_tranz import arc_unrest
from para_tranz.config import split_header
from para_tranz.utils.util import String
from para_tranz.values import VALID_STAGES
from ss_tool import quality


def read_entries(path: Path) -> dict[str, String]:
    return read_snapshot(path)[0]


def read_snapshot(path: Path) -> tuple[dict[str, String], dict[str, dict]]:
    """同时保留平台原始字段与 String 解码换行后的游戏视图。"""
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, list):
        raise ValueError(f'词条文件不是数组：{path}')
    result = {}
    for row in data:
        if (
            not isinstance(row, dict)
            or not all(
                isinstance(row.get(k), str)
                for k in ('key', 'original', 'translation', 'context')
            )
            or type(row.get('stage')) is not int
            or row['stage'] not in VALID_STAGES
        ):
            raise ValueError(f'词条字段无效：{path}')
        entry = String(
            **{
                k: row[k]
                for k in ('key', 'original', 'translation', 'stage', 'context')
            }
        )
        if entry.key in result:
            raise ValueError(f'重复词条：{entry.key}')
        result[entry.key] = entry
    return result, {row['key']: row for row in data}


def check_snapshot(snapshot: Path) -> int:
    """仅检查本地快照的词条内容，不依赖原版或渲染目录。"""
    count = 0
    sort_keys: set[str] = set()
    jar = script = None
    for path in sorted(snapshot.rglob('*.json')):
        entries = read_entries(path)
        if path == snapshot / arc_unrest.API:
            jar = entries.get(arc_unrest.ARC_UNREST)
        if path == snapshot / arc_unrest.RULES:
            script = entries.get(arc_unrest.SCRIPT_KEY)
        for entry in entries.values():
            _, order, _ = split_header(entry.context)
            if order:
                if order in sort_keys:
                    raise ValueError(f'{path}: 排序键重复：{order}')
                sort_keys.add(order)
            quality.check_entry(entry)
            count += 1
    if jar or script:
        arc_unrest.effective(jar, script)
    if not count:
        raise ValueError('本地词条快照缺失或为空')
    return count
