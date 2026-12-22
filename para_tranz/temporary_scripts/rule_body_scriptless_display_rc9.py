"""10 fixed scriptless RC9 bodies; preserve the already localized option cells."""

import base64
import json
import re
from pathlib import Path

from .rule_body_display_overlay_rc9 import HERE, run_cli, write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_greetings_rc9 import require
from .rule_data_guards import check_options, check_rule_text, rule_rows
from .rule_options_first_batch import RULES, Approval, read_rules_file

MANIFEST = HERE / 'rule_body_scriptless_display_rc9.tsv'
COLUMNS = [
    'rule',
    'trigger',
    'conditions',
    'script',
    'rc8_options',
    'stock_options',
    'merged_options',
    'stock',
    'old',
]
BRACKETS = frozenset(
    (
        'gaPZHegemonyEncounterStandard',
        'gaATGluddicScanGate',
        'gaOpPlanetRogueAINegotiate1',
        'gaOpPlanetRogueAINegAccept',
        'gaOpPlanetRogueAINegConvince1',
        'gaDHOhook1',
        'gaDHOhook1metBefore',
    )
)
IDS = BRACKETS | {
    'lppJangalaattendantVisit',
    'ZGRfirstVisitIntro3',
    'LCP_notEnoughLieSel2',
}
LITERAL_BRACKET = re.compile(r'\[([^\[\]\n]{1,100})\]')


def strip_literal_brackets(text: str) -> str:
    for match in LITERAL_BRACKET.finditer(text):
        require(bool(match[1].strip()) and '$' not in match[1], '未证实的方括号表达式')
    updated = LITERAL_BRACKET.sub(r'\1', text)
    require('[' not in updated and ']' not in updated, '方括号嵌套、未配对或跨行')
    return updated


def read_manifest() -> list[dict[str, str]]:
    with MANIFEST.open(encoding='utf-8') as stream:
        require(
            next(stream, '').rstrip('\n').split('\t') == COLUMNS,
            '无脚本正文白名单表头不符',
        )
        rows = []
        for line in stream:
            rid, *fields = line.rstrip('\n').split('\t')
            rows.append(
                dict(zip(COLUMNS, [rid, *(json.loads(x) for x in fields)], strict=True))
            )
    require(
        len(rows) == len(IDS)
        and {row['rule'] for row in rows} == IDS
        and all(
            row.keys() == set(COLUMNS) and all(isinstance(v, str) for v in row.values())
            for row in rows
        ),
        '无脚本正文批准 ID 或清单列不符',
    )
    return rows


def check_entry(
    e: dict[str, str], stock: Rows, base: Rows, old: Rows, donor: Rows, keys: set[str]
) -> None:
    rid = e['rule']
    a, b, c, z = (rows.get(rid, {}) for rows in (stock, base, old, donor))
    require(all((a, b, c, z)), f'{rid}：输入缺少批准规则')
    route = (e['trigger'], e['conditions'], '')
    require(
        not e['script']
        and all(
            (r['trigger'], r['conditions'], r['script']) == route for r in (a, b, c, z)
        )
        and a['text'] == b['text'] == c['text'] == e['stock'] != e['old'] == z['text'],
        f'{rid}：原文或无脚本路由漂移',
    )
    require(
        c['options'] == e['rc8_options']
        and a['options'] == e['stock_options']
        and b['options'] == e['merged_options']
        and f'rules.csv#{rid}$options' in keys
        and not check_options(c['options'], a['options'])
        and not check_options(a['options'], b['options']),
        f'{rid}：已批准选项、原版选项或回执漂移',
    )
    en, zh = e['stock'], e['old']
    if rid in BRACKETS:
        require(
            bool(LITERAL_BRACKET.search(en) or LITERAL_BRACKET.search(zh)),
            f'{rid}：方括号见证不符',
        )
        en, zh = map(strip_literal_brackets, (en, zh))
    require(not check_rule_text(en, zh), f'{rid}：变量或其他标记不符')


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    rows = read_manifest()
    approvals = [
        Approval(f'rules.csv#{r["rule"]}$text', r['rule'], r['stock'], r['old'])
        for r in rows
    ]

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        a, b = map(rule_rows, (raw_stock, raw_base))
        c, z = (
            rule_rows(read_rules_file(ROOT / d / RULES))
            for d in ('original', 'localization')
        )
        for entry in rows:
            check_entry(entry, a, b, c, z, keys)
        lines = [
            '\t'.join(
                base64.b64encode(value.encode('utf-8', 'surrogateescape')).decode(
                    'ascii'
                )
                for value in (e.rule_id, e.source, e.translation)
            )
            for e in approvals
        ]
        return {'native-witness.tsv': '\n'.join(lines) + '\n'}

    return write_layer(baseline, stock, output, approvals, guard)


if __name__ == '__main__':
    run_cli(__doc__, replay)
