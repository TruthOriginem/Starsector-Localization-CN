"""已核实仅供开发、调试或日志使用的原版位置。"""

import json
from pathlib import Path

from ss_tool.files import unique_members


def load_exclusions(path: Path) -> dict[str, frozenset[str]]:
    """只匹配完整文件名和词条键；同文、同一规则的其他列不受影响。"""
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
