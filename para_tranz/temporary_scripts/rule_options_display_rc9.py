"""Replay sixteen reviewed RC9 option fields without changing their dispatch."""

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import TypedDict

from .rule_body_firebest_handoff_rc9 import Rows
from .rule_data_guards import check_options, rule_rows
from .rule_options_changed_source import published_actions
from .rule_options_first_batch import (
    RULES,
    ReviewRequired,
    read_option_manifest,
    read_rules_file,
)
from .rule_options_same_source import Batch, verify_controls, write_layer
from .rule_options_transaction import Witness, option_selectors

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS_PATH = Path(__file__).with_suffix('.json')
FULL = re.compile(r'^\s*\$option\s*(?:==|!=)\s*([\w-]+)(?:\s|$)')
# The native parser may treat the suffix after a hyphen as a separate token.
PREFIX = re.compile(r'^\s*\$option\s*(?:==|!=)\s*([A-Za-z0-9_]+)(?=\s|-|$)')
BASE_RULES = {'options': 5_170, 'text': 3_195, 'script': 180}
ULMUS = 'BFFIulmusTalkPcGood1b'


class RouteProof(TypedDict):
    rows: dict[str, tuple[str, str, str, list[str]]]
    layer_scripts: dict[str, str]
    routes: dict[str, list[str]]
    prefix_routes: dict[str, list[str]]
    publishers: dict[str, list[str]]
    buckets: dict[str, list[str]]
    held: dict[str, str]


def indexes(rows: Rows) -> dict[str, dict[str, list[str]]]:
    result: dict[str, dict[str, list[str]]] = {
        kind: defaultdict(list)
        for kind in ('routes', 'prefix_routes', 'publishers', 'buckets')
    }
    for rid, row in rows.items():
        result['buckets'][row['trigger']].append(rid)
        for kind, matcher in (('routes', FULL), ('prefix_routes', PREFIX)):
            for token in dict.fromkeys(
                m[1]
                for line in row['conditions'].split('\n')
                if (m := matcher.match(line))
            ):
                result[kind][token].append(rid)
        for token in published_actions(row['options']):
            result['publishers'][token].append(rid)
    return result


def read_batch() -> tuple[Batch, RouteProof]:
    approvals = read_option_manifest(MANIFEST)
    proof: RouteProof = json.loads(WITNESS_PATH.read_text(encoding='utf-8'))
    batch = Batch(
        approvals,
        {rid: Witness(*row) for rid, row in proof['rows'].items()},
        {},
        proof['held'],
    )
    actions = [action for a in approvals for action in published_actions(a.source)]
    active = set(actions)
    frozen_rows = {
        rid
        for kind in (proof['routes'], proof['prefix_routes'], proof['buckets'])
        for members in kind.values()
        for rid in members
    }
    if (
        len(approvals) != 16
        or len(actions) != 18
        or proof['layer_scripts']
        or set(proof['routes']) != set(proof['prefix_routes'])
        or active - set(proof['routes'])
        or active - {'defaultLeave'} != proof['publishers'].keys()
        or not frozen_rows | {a.rule_id for a in approvals} <= batch.controls.keys()
    ):
        raise ReviewRequired('白名单或选项派发见证不完整')
    for a in approvals:
        if (
            check_options(a.source, a.translation)
            or option_selectors(a.source) != batch.controls[a.rule_id].selectors
            or any(
                before != after
                if not before.strip() or before.lstrip().startswith('#')
                else before == after or before.count('"') != after.count('"')
                for before, after in zip(
                    a.source.split('\n'), a.translation.split('\n'), strict=True
                )
            )
        ):
            raise ReviewRequired(f'{a.key}：动作、优先级、空行、注释或标签标记漂移')
    return batch, proof


def check_routes(rows: Rows, batch: Batch, proof: RouteProof, *, stock: bool) -> None:
    verify_controls(rows, batch, stock=stock)
    actual = indexes(rows)
    for kind in ('routes', 'prefix_routes', 'publishers', 'buckets'):
        for identifier, expected in proof[kind].items():
            if actual[kind].get(identifier, []) != expected:
                raise ReviewRequired(f'{kind}/{identifier}：成员或派发顺序漂移')


def check_donors(stock: Rows, old: Rows, chinese: Rows, batch: Batch) -> None:
    old_routes, new_routes = [indexes(r)['routes'] for r in (old, stock)]
    for a in batch.approvals:
        rid = a.rule_id
        donor = chinese[rid]['options']
        if rid == ULMUS:
            lines, source = donor.split('\n'), a.source.split('\n')
            if (
                len(lines) != 3
                or len(source) != 3
                or not (lines[2].startswith('#') and source[2].startswith('#'))
            ):
                raise ReviewRequired(f'{a.key}：Ulmus 第三项不再是注释')
            donor = '\n'.join([*lines[:2], source[2]])
        if (
            stock[rid]['trigger'] != old[rid]['trigger']
            or stock[rid]['options'] != old[rid]['options']
            or old[rid]['options'] != a.source
            or donor != a.translation
            or any(
                not new_routes.get(g) or new_routes[g] != old_routes.get(g)
                for g in published_actions(a.source)
            )
        ):
            raise ReviewRequired(f'{a.key}：双版原文、旧译或动作接收者漂移')


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    batch, proof = read_batch()
    original = rule_rows(read_rules_file(stock))
    current = rule_rows(read_rules_file(baseline / 'overlay' / RULES))
    check_routes(original, batch, proof, stock=True)
    check_routes(current, batch, proof, stock=False)
    check_donors(
        original,
        rule_rows(read_rules_file(ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(ROOT / 'localization' / RULES)),
        batch,
    )
    result = write_layer(
        baseline, stock, output, batch, base_size=13_633, base_rules=BASE_RULES
    )
    check_routes(
        rule_rows(read_rules_file(output / 'overlay' / RULES)),
        batch,
        proof,
        stock=False,
    )
    return result


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output'):
        cli.add_argument(f'--{name}', type=Path, required=True)
    args = cli.parse_args()
    try:
        written, already, total = replay(args.baseline, args.stock, args.output)
    except (OSError, ValueError, csv.Error, KeyError) as error:
        cli.error(str(error))
    print(
        f'仅写入 rules.csv $options：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )


if __name__ == '__main__':
    main()
