"""RC10 剧情正文和静态高亮的联动。只在生成时派生参数，不回写词条。"""

import re
from collections.abc import Callable

from para_tranz.utils.util import String
from para_tranz.values import has_translation

# 仅这三处已确认作用于本行正文。不能从选项、其他段落或未生效的草稿猜测目标。
_JUMP = 'Transverse Jump'
_ORIGINAL_BRIEFING = (
    'SetTextHighlights "Scylla Coureuse"\nSetTextHighlights "Transverse Jump"\n'
    'FireBest gaTJ_briefing5response'
)
_BRIEFING = 'SetTextHighlights "Scylla Coureuse" "{}"\nFireBest gaTJ_briefing5response'
_BINDINGS = {
    'StrandedInDeepSpace2': ('SetTextHighlights "{}"', _JUMP, '横轴跳跃'),
    'gaTJMissionText5': (_BRIEFING, _JUMP, '横轴跳跃'),
    'mercs_leavingInitial': (
        'Highlight "{}"',
        'high-priority call',
        '高优先级通讯请求',
    ),
}
REVIEW_GROUPS = {
    rule: (f'rules.csv#{rule}$text', f'rules.csv#{rule}$script') for rule in _BINDINGS
}
SCRIPT_KEYS = frozenset(script for _, script in REVIEW_GROUPS.values())


def _effective(entry: String) -> str:
    if has_translation(entry.translation, entry.stage):
        return entry.translation
    return entry.original


def projected(
    entries: dict[str, String], *, warn: Callable[[str], None] | None = None
) -> dict[str, str]:
    """按生效正文选择高亮。返回须在渲染及反向导出时核对的正文和脚本。"""
    result = {}
    for rule, (template, english, chinese) in _BINDINGS.items():
        text_key, script_key = REVIEW_GROUPS[rule]
        if text_key not in entries and script_key not in entries:
            continue
        if text_key not in entries or script_key not in entries:
            raise ValueError(f'{script_key} 的高亮联审缺少正文或脚本')
        text, script = entries[text_key], entries[script_key]
        body, command = _effective(text), _effective(script)
        stock = template.format(english)
        if template == _BRIEFING:
            # 原版第二条命令清除第一条。英文回退也须保留合并和后续 FireBest。
            stock = _ORIGINAL_BRIEFING
        if script.original != stock or text.original.count(english) != 1:
            raise ValueError(f'{script_key} 高亮联审原文不匹配')
        if command == stock:
            command = template.format(english)
        prefix, suffix = template.split('{}')
        match = re.fullmatch(
            re.escape(prefix) + r'([^"\\\r\n$]+)' + re.escape(suffix), command
        )
        if not match or not (target := match[1]).strip():
            raise ValueError(f'{script_key} 高亮命令或控制字段不匹配')
        # 仅在生成时报告显示疑点，回读时不重复提示。不能确定译名时保留生效脚本。
        problem = None
        if not has_translation(text.translation, text.stage):
            target = english
        elif not has_translation(script.translation, script.stage):
            matches = [word for word in (english, chinese) if word in body]
            if len(matches) == 1 and body.count(matches[0]) == 1:
                target = matches[0]
            else:
                problem = '无法从正文唯一确定高亮词，保留英文高亮'
        if not problem and body.count(target) != 1:
            problem = f'正文中高亮词「{target}」缺失或重复'
        if (
            not problem
            and template == _BRIEFING
            and (
                body.count('Scylla Coureuse') != 1
                or body.find(target)
                < body.find('Scylla Coureuse') + len('Scylla Coureuse')
            )
        ):
            problem = f'正文中应先出现一次 Scylla Coureuse，再出现 {target}'
        if problem and warn:
            warn(f'{script_key}：{problem}，请核对正文和高亮脚本')
        result[text_key] = body
        result[script_key] = template.format(target)
    return result
