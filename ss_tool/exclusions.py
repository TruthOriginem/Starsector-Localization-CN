"""已核实仅供开发、调试或日志使用的原版位置。"""

import json
from pathlib import Path

from ss_tool.files import unique_members

MARKER = '历史退役：0.98.5a-RC10 开发调试或日志专用，保留原文'


def _load() -> dict[str, frozenset[str]]:
    path = Path(__file__).resolve().parents[1] / 'para_tranz/excluded.json'
    groups = json.loads(
        path.read_text(encoding='utf-8'), object_pairs_hook=unique_members
    )
    if not isinstance(groups, dict):
        raise ValueError('排除清单须按词条文件分组')
    for name, keys in groups.items():
        if (
            not name.endswith('.json')
            or not isinstance(keys, list)
            or not keys
            or not all(isinstance(key, str) and key for key in keys)
            or keys != sorted(set(keys))
        ):
            raise ValueError(f'排除清单须按文件列出有序且不重复的键：{name}')
    return {name: frozenset(keys) for name, keys in groups.items()}


# 只匹配完整文件名和词条键；同文、同一规则的其他列不受影响。
EXCLUDED = _load()
