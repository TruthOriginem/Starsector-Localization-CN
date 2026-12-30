"""SDR_CMD 初始动乱和规则援助共用的 RecentUnrest 计时键。"""

import re

from para_tranz.utils.util import String
from para_tranz.values import has_translation

API = 'starfarer.api.json'
RULES = 'data/campaign/rules.json'
ARC_UNREST = 'starfarer.api.jar#008199'
SCRIPT_KEY = 'rules.csv#ARCduringStandoffUnrest$script'
ENGLISH = 'ARC insurgent activity'
SCRIPT = f'SDR_CMD addSDInsurgentActivity 1 "{ENGLISH}"'


def effective(
    jar: String | None, script: String | None, *, jar_only: bool = False
) -> str | None:
    """返回双方确认的原因，None 表示两侧都保留原文。"""
    if jar is None or jar.original != ENGLISH:
        raise ValueError(f'{ARC_UNREST} 动乱原因缺失或原文不符')
    active = has_translation(jar.translation, jar.stage)
    if active and not jar.translation.strip():
        raise ValueError(f'{ARC_UNREST} 动乱原因不能为空白')
    if jar_only:
        return None
    if script is None or script.original != SCRIPT:
        raise ValueError(f'{SCRIPT_KEY} 动乱命令缺失或原文不符')
    if not has_translation(script.translation, script.stage):
        return None
    match = re.fullmatch(
        r'SDR_CMD addSDInsurgentActivity 1 "([^"\r\n]+)"', script.translation
    )
    if not match or not match[1].strip():
        raise ValueError(
            f'{SCRIPT_KEY} 动乱命令格式错误或原因为空：{script.translation!r}'
        )
    if not active:
        return None
    if match[1] != jar.translation:
        raise ValueError(f'{SCRIPT_KEY} 动乱原因须与 {ARC_UNREST} 逐字同译')
    return jar.translation
