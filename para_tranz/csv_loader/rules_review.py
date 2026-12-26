"""RC10 已逐条核对的剧情合段与原版遗留高亮。仅过滤对应诊断，不改游戏数据。"""

import json
from pathlib import Path

from para_tranz.version import GAME_VERSION

# 逐项核准过的连续对白和动作合段。只比较正文，改译后重新提示。
_REVIEWED_REFLOWS = json.loads(
    Path(__file__).with_name('reviewed_reflows.json').read_text(encoding='utf-8')
)


def reviewed_reflow(path: Path, key: str, original: str, translation: str) -> bool:
    return (
        GAME_VERSION == '0.98.5a-RC10'
        and path == Path('data/campaign/rules.csv')
        and _REVIEWED_REFLOWS.get(key) == [original, translation]
    )


# 原版把快捷键命令粘在了金额变量后面；另外两行沿用了相邻对话的高亮。
_BRIBE = 'SetTextHighlights $ise_bribeAmountDGSSetShortcut cutCommLink "ESCAPE"'
_THREATS = 'AdjustRepActivePerson VENGEFUL -50\nSetTextHighlightColors bad\n'
_HYDER = (
    '$global.sdse_hyderDeniedNegotiations = true\n'
    'AddTextSmall "Hyder unequivocally rejects your assistance" highlight\n'
    'Highlight "critical high interest"\nResumeNormalMusic\n'
    'EndConversation DO_NOT_FIRE\nHideVisual'
)


def stock_missing(
    path: Path, row_id: tuple, original: dict, translated: dict
) -> set[str]:
    if GAME_VERSION != '0.98.5a-RC10':
        return set()
    source, script = original['script'], translated['script']
    body = original['text'] + '\n' + original.get('options', '')
    if path == Path('data/campaign/rules.csv'):
        if (
            row_id == ('ise_offerBribeSelNotEnough',)
            and source == script == _BRIBE
            and 'ESCAPE' not in body
        ):
            return {'ESCAPE'}
        if (
            row_id == ('PLLeaveThreatsC2',)
            and source == _THREATS + 'Highlight "will never be allowed to rejoin"'
            and 'will never be allowed to rejoin' not in body
            and script == _THREATS + 'Highlight "再也不能加入联盟"'
        ):
            return {'再也不能加入联盟'}
    if (
        path == Path('data/campaign/rules/askoniaCrisis2.csv')
        and row_id == ('SDSErelayHyderInterruptAngry3',)
        and source == script == _HYDER
        and 'critical high interest' not in body
        and original == translated
    ):
        return {'critical high interest'}
    return set()
