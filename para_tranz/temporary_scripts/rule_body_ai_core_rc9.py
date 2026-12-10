"""Replay 13 reviewed AI-core turn-in lines in a new TEMP output."""

import argparse
import csv
import json
import re
from pathlib import Path
from typing import TypedDict

from .audit_rc9_data_dispositions import (
    rule_key,
    verify_rule_receipts,
)
from .rule_body_display_overlay_rc9 import write_layer
from .rule_body_firebest_handoff_rc9 import (
    ROOT,
    Rows,
    scan_bindings,
)
from .rule_body_greetings_rc9 import require
from .rule_data_guards import (
    VARIABLE,
    check_rule_text,
    rule_text_alternatives,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    read_rules_file,
    rule_rows,
)

WITNESS = Path(__file__).with_name('rule_body_ai_core_witness_rc9.json')
PREFIX = 'aiCores_'
ACTIONS = ('aiCores_startTurnIn', 'aiCores_selectCores', 'aiCores_neverMind')
TRIGGERS = (
    'DisableTurnInCoresOptionIfNeeded',
    'PopulateCoresTurnInOptions',
    'AICoresTurnedIn',
)
START = 'aiCores_turnInOption'
OPTIONS = ('aiCores_playerHasOption', 'aiCores_neverMindOption')
CASES = ('Generic', 'Luddic', 'Hegemony', 'Diktat', 'TriTachyon', 'PerseanNotKazeron')
AFTER = (
    'Default',
    'Hegemony',
    'LuddicChurch',
    'Diktat',
    'TriTachyon',
    'LeagueKazeron',
    'LeagueOther',
)
IDS = {
    *(f'{START}Sel{s}' for s in CASES),
    *(f'{PREFIX}turnInResponse{s}' for s in AFTER),
}
PREWRITTEN = {
    ('aiCores_turnInOptionSelPerseanKazeron', 'text'),
    ('aiCores_disableTurnInOption', 'script'),
    *((r, 'options') for r in OPTIONS),
}
PATH_IDS = ('aiCores_turnInOptionSelPath', 'aiCores_turnInResponsePath')
TRACK = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')


class Routes(TypedDict):
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    conditions: dict[str, list[str]]
    buckets: dict[str, list[str]]
    intercepts: list[list[str]]


class Witness(TypedDict):
    approved: dict[str, tuple[str, str]]
    stock: Rows
    preserved: Rows
    routes: Routes


def read_witness() -> Witness:
    return json.loads(WITNESS.read_text(encoding='utf-8'))


def family(rows: Rows) -> Rows:
    return {
        rid: {f: row[f] for f in TRACK}
        for rid, row in rows.items()
        if rid.startswith(PREFIX)
    }


def route_index(rows: Rows) -> Routes:
    pubs, refs = scan_bindings(rows, set(ACTIONS + TRIGGERS))
    # Check every literal action in predicates, including later conditions.
    conds = {
        a: [
            rid
            for rid, row in rows.items()
            if re.search(r'(?<![\w.])' + re.escape(a) + r'(?![\w.])', row['conditions'])
        ]
        for a in ACTIONS
    }
    return {
        'publishers': pubs,
        'refs': refs,
        'conditions': conds,
        'buckets': {
            t: [rid for rid, row in rows.items() if row['trigger'] == t]
            for t in TRIGGERS
        },
        'intercepts': [
            [rid, r['conditions']]
            for rid, r in rows.items()
            if r['trigger'] == 'FireAllIntercept'
        ],
    }


def guard_against(
    w: Witness, stock: Rows, base: Rows, old: Rows, donor: Rows, keys: set[str]
) -> list[Approval]:
    require(len(w['stock']) == 22 and set(w['approved']) == IDS, '批准集合变动')
    require(
        list(family(stock)) == list(w['stock']) and family(stock) == w['stock'],
        'RC9 原版完整分支或字段漂移',
    )
    for name, rows in [('原版', stock), ('基底', base)]:
        require(route_index(rows) == w['routes'], f'{name} 派发、发布或接收者漂移')
    require(list(family(base)) == list(w['stock']), '基底分支集合或顺序漂移')
    require(
        PREWRITTEN
        == {
            (rid, f)
            for rid in w['stock']
            for f in ('text', 'script', 'options')
            if rule_key(rid, f)[2] in keys
        },
        '局部基底回执与批准快照不符',
    )
    for rid, row in w['stock'].items():
        expected = {
            f: w['preserved'][rid][f] if (rid, f) in PREWRITTEN else row[f]
            for f in TRACK
        }
        require(
            all(base[rid][f] == v for f, v in expected.items()),
            f'{rid}: 基底非预期变化',
        )
        if rid in PATH_IDS:
            require(rid not in old and rid not in donor, f'{rid}: RC9 新行应留原文')
    for rid, field in PREWRITTEN:
        require(donor[rid][field] == base[rid][field], f'{rid}: 已写字段旧译漂移')
    require(
        stock[START]['conditions']
        == old[START]['conditions'] + '\n!$tag:dont_take_ai_cores',
        '入口新版 tag 门槛漂移',
    )
    require(
        donor[START]['conditions'] == old[START]['conditions'],
        '旧译入口谓词与旧原文不一致',
    )
    approvals = []
    for rid in w['approved']:
        row, original, translated = stock[rid], old[rid], donor[rid]
        require(
            all(
                original[f] == row[f] == translated[f]
                for f in ('trigger', 'conditions', 'script', 'options', 'notes')
            ),
            f'{rid}: RC8/RC9 非正文结构漂移',
        )
        source, target = w['approved'][rid]
        require(
            row['text'] == original['text'] == source
            and translated['text'] == target != source,
            f'{rid}: 原文或旧译漂移',
        )
        require(not check_rule_text(source, target), f'{rid}: 文本标记、格式或 OR 漂移')
        for a, b in zip(
            rule_text_alternatives(source), rule_text_alternatives(target), strict=True
        ):
            require(
                VARIABLE.findall(a) == VARIABLE.findall(b)
                and a.count('"') == b.count('"')
                and a.count('\n') == b.count('\n'),
                f'{rid}: 称谓顺序、引号或段落漂移',
            )
        approvals.append(Approval(rule_key(rid, 'text')[2], rid, source, target))
    verify_rule_receipts(stock, base, {('csv', RULES, key) for key in keys})
    return approvals


def replay(
    baseline: Path, stock: Path, output: Path, structured_jars: Path
) -> tuple[int, int]:
    w = read_witness()
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    approvals = [
        Approval(rule_key(rid, 'text')[2], rid, *values)
        for rid, values in w['approved'].items()
    ]

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        require(
            guard_against(
                w, rule_rows(raw_stock), rule_rows(raw_base), old, donor, keys
            )
            == approvals,
            '批准清单不符',
        )
        return {}

    return write_layer(
        baseline, stock, output, approvals, guard, structured_jars=structured_jars
    )


def native_fixtures(paths: tuple[Path, Path, Path], output: Path) -> None:
    output.mkdir(exist_ok=False)
    for label, path in zip(('stock', 'baseline', 'overlay'), paths, strict=True):
        with (output / f'{label}.csv').open('w', encoding='utf-8', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=TRACK, lineterminator='\n')
            writer.writeheader()
            writer.writerows(family(rule_rows(read_rules_file(path))).values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output', 'structured-jars'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument(
        '--native-fixtures',
        type=Path,
        help='optionally write the native 22-rule fixtures under the new TEMP output',
    )
    args = parser.parse_args()
    fixtures = args.native_fixtures
    if fixtures is not None:
        require(
            fixtures.resolve() == args.output.resolve() / 'native-fixtures',
            'native fixture path must be the new output/native-fixtures',
        )
    try:
        n, total = replay(args.baseline, args.stock, args.output, args.structured_jars)
    except (OSError, KeyError, ValueError) as error:
        parser.error(str(error))
    if fixtures is not None:
        native_fixtures(
            (
                args.stock,
                args.baseline / 'overlay' / RULES,
                args.output / 'overlay' / RULES,
            ),
            fixtures,
        )
    print(f'PASS {total - n} + {n} = {total}; 673 other data files byte-identical')


if __name__ == '__main__':
    main()
