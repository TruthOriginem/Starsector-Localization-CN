"""Replay RC8 bar option labels and blurbs with their RC9 event IDs unchanged."""

import json
import re
from pathlib import Path

from para_tranz.temporary_scripts.migrate_nonrule_followup import require
from para_tranz.temporary_scripts.rule_data_guards import check_display_markup
from para_tranz.temporary_scripts.rule_literal_paragraphs_rc9 import Row, main

MANIFEST = Path(__file__).with_name('rule_bar_events_rc9.tsv')
PLAIN = r'[^"\\\x00-\x1f\ud800-\udfff]'
BAR = re.compile(
    r'(?P<head>[ \t]*AddBarEvent[ \t]+(?P<id>[A-Za-z_]\w*)[ \t]+")'
    rf'(?P<label>{PLAIN}+)(?P<between>"[ \t]+")(?P<blurb>{PLAIN}*)'
    r'(?P<tail>"(?:[ \t]+(?P<color>highlight))?[ \t]*)'
)
VIEW = re.compile(r'[ \t]*BarCMD[ \t]+showOptions[ \t]*')


def commands(before: str, after: str) -> list[tuple[str, ...]]:
    left, right = before.split('\n'), after.split('\n')
    require(len(left) == len(right), '酒吧脚本行数变化')
    result = []
    for old, new in zip(left, right, strict=True):
        if old == new and (not old.strip() or VIEW.fullmatch(old)):
            continue
        a, b = BAR.fullmatch(old), BAR.fullmatch(new)
        require(a is not None and b is not None, '含未批准的酒吧脚本命令')
        assert a is not None and b is not None
        require(
            all(a[k] == b[k] for k in ('head', 'between', 'tail')),
            '事件 ID、参数结构或颜色变化',
        )
        require(bool(a['label'].strip() and b['label'].strip()), '酒吧选项为空')
        require(bool(a['blurb']) == bool(b['blurb']), '酒吧说明的空值状态变化')
        require(
            all(
                not check_display_markup('', x[k])
                and (not x[k] or x[k] == x[k].strip())
                for x in (a, b)
                for k in ('label', 'blurb')
            ),
            '酒吧显示参数中有变量、控制符或边界空格',
        )
        if old != new:
            result.append((old, new, a['id'], a['color'] or '', b['label'], b['blurb']))
    require(len(result) == 1, '每个酒吧事件须恰有一条已批准的显示命令')
    return result


def review_source(before: Row, after: Row, approval: Row) -> bool:
    if approval['rc8_conditions_json'] == approval['rc9_conditions_json'] == '-':
        return before == after
    old = json.loads(approval['rc8_conditions_json'])
    new = json.loads(approval['rc9_conditions_json'])
    return (
        isinstance(old, str)
        and isinstance(new, str)
        and old != new
        and before['conditions'] == old
        and after == {**before, 'conditions': new}
    )


if __name__ == '__main__':
    main(
        description=__doc__,
        manifest_path=MANIFEST,
        review=commands,
        review_source=review_source,
    )
