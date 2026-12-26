"""RC10 剧情正文和静态高亮的联动。只在生成时派生参数，不回写词条。"""

import re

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
SCRIPT_KEYS = frozenset(f'rules.csv#{rule}$script' for rule in _BINDINGS)


def _effective(entry: String) -> str:
    if has_translation(entry.translation, entry.stage):
        return entry.translation
    return entry.original


def projected(entries: dict[str, String]) -> dict[str, str]:
    """按生效正文选择高亮。返回须在渲染及反向导出时核对的正文和脚本。"""
    result = {}
    for rule, (template, english, chinese) in _BINDINGS.items():
        text_key = f'rules.csv#{rule}$text'
        script_key = f'rules.csv#{rule}$script'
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
        if not has_translation(text.translation, text.stage):
            target = english
        elif not has_translation(script.translation, script.stage):
            # 只接受正文中唯一出现的已核实短语，不读取脚本草稿。
            matches = [word for word in (english, chinese) if word in body]
            if len(matches) != 1:
                raise ValueError(f'{text_key} 高亮目标不明确，请同时翻译对应脚本')
            target = matches[0]
        if template == _BRIEFING and (
            body.count('Scylla Coureuse') != 1
            or body.find(target) < body.find('Scylla Coureuse') + len('Scylla Coureuse')
        ):
            raise ValueError(
                f'{text_key} 高亮目标须先出现 Scylla Coureuse，再出现 {target}'
            )
        if body.count(target) != 1:
            raise ValueError(f'{script_key} 高亮目标须在正文中恰好出现一次：{target}')
        result[text_key] = body
        result[script_key] = template.format(target)
    return result
