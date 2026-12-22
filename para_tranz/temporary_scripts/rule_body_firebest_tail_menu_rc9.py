"""Migrate exactly 27 RC9 dialogue bodies on frozen two-stage menu handoffs."""

import csv
import json
import re
import zipfile
from pathlib import Path
from typing import TypedDict

from .rule_body_academy import (
    COLUMNS,
    FALLBACKS,
    FIELDS,
    KEY,
    LOAN,
    full_bucket,
    predicates,
    read_witness,
)
from .rule_body_display_overlay_rc9 import HERE, run_cli, write_layer
from .rule_body_fireall_dialogue_hubs_rc9 import (
    BOOL,
    FLAG_AND_HUB,
    INTERCEPT,
    INTERCEPT_TRIGGER,
)
from .rule_body_fireall_dialogue_hubs_rc9 import (
    read_witness as intercept_witness,
)
from .rule_body_firebest_handoff_rc9 import (
    HANDOFF,
    ROOT,
    Rows,
    check_sources,
    scan_bindings,
)
from .rule_body_greetings_rc9 import require
from .rule_data_guards import (
    check_options,
    check_rule_text,
    fire_all_option_layout,
    rule_rows,
    rule_text_alternatives,
)
from .rule_options_first_batch import RULES, Approval, ReviewRequired, read_rules_file

NAME = 'rule_body_firebest_tail_menu_rc9'
SIZE = 27
ASSIGN = re.compile(r'(\$[A-Za-z_]\w*) = true(?: 0)?')


class Witness(TypedDict):
    entries: dict[str, tuple[str, str]]
    roots: dict[str, list[str]]
    middle: dict[str, list[str]]
    hubs: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    fields: dict[str, list[str]]


def read_approvals() -> list[Approval]:
    result: list[Approval] = []
    with (HERE / (NAME + '.tsv')).open(encoding='utf-8', newline='') as file:
        rows = csv.reader(file, delimiter='\t', strict=True)
        require(next(rows, []) == COLUMNS, '转接正文白名单表头不符')
        for key, source, translation in rows:
            match = KEY.fullmatch(key)
            en, zh = json.loads(source), json.loads(translation)
            if not match or not isinstance(en, str) or not isinstance(zh, str):
                raise ReviewRequired(f'{key}：应为规则正文键及两个字符串')
            require(
                en != zh
                and not check_rule_text(en, zh)
                and len(rule_text_alternatives(en)) == 1,
                f'{key}：正文变量、布局或变体漂移',
            )
            result.append(Approval(key, match[1], en, zh))
    require(len(result) == len({a.key for a in result}) == SIZE, '白名单须恰含 27 条')
    return result


def group_rows(groups: dict[str, list[str]]) -> set[str]:
    return {rid for ids in groups.values() for rid in ids}


def shape(w: Witness, ids: set[str]) -> None:
    entries, root, mid, hub = w['entries'], w['roots'], w['middle'], w['hubs']
    ends = hub.keys() - {INTERCEPT_TRIGGER}
    leaves_by_hub = {t: hub[t] for t in ends}
    roots, mids, leaves = map(group_rows, (root, mid, leaves_by_hub))
    fields = (
        roots
        | mids
        | leaves
        | {INTERCEPT, LOAN}
        | FALLBACKS
        | group_rows(w['publishers'])
        | group_rows(w['refs'])
    )
    require(
        ids == entries.keys() == roots
        and len(ids) == SIZE
        and len(root) == 25
        and len(mid) == 14
        and len(mids) == 18
        and len(ends) == 13
        and len(leaves) == 80
        and not (root.keys() & mid.keys() or ends & (root.keys() | mid.keys()))
        and not (roots & mids or roots & leaves or mids & leaves)
        and len(fields) == 210
        and w['fields'].keys() == fields
        and all(len(row) == len(FIELDS) for row in w['fields'].values()),
        '核准入口、两级后继桶或完整行见证漂移',
    )
    require(
        {g for g, _ in entries.values()} == root.keys()
        and {d for _, d in entries.values()} == mid.keys()
        and hub.get(INTERCEPT_TRIGGER) == [INTERCEPT]
        and w['fields'][INTERCEPT] == intercept_witness()['fields'][INTERCEPT]
        and root.keys() | mid.keys() | ends
        == w['publishers'].keys()
        == w['refs'].keys(),
        '固定门槛、发布/调用集合或原版拦截条件漂移',
    )


def check_routes(stock: Rows, base: Rows, w: Witness, keys: set[str]) -> None:
    entries, roots, middle, hubs = w['entries'], w['roots'], w['middle'], w['hubs']
    ends = hubs.keys() - {INTERCEPT_TRIGGER}
    index = full_bucket(stock, base, read_witness())
    require(
        all(
            index.get(g) == ids
            for groups in (roots, middle)
            for g, ids in groups.items()
        ),
        '完整选项门槛或竞争顺序漂移',
    )
    scope = roots.keys() | middle.keys() | ends
    for original, rows in ((True, stock), (False, base)):
        pub, ref = scan_bindings(rows, scope)
        require((pub, ref) == (w['publishers'], w['refs']), '发布者或引用集合漂移')
        buckets: dict[str, list[str]] = {trigger: [] for trigger in hubs}
        for rid, row in rows.items():
            if (trigger := row['trigger']) in buckets:
                buckets[trigger].append(rid)
        require(buckets == hubs, '完整 FireAll 后继/拦截桶漂移')
        for rid, frozen in w['fields'].items():
            row = rows.get(rid, {})
            current = [row.get(field, '') for field in FIELDS]
            require(
                rid in rows and current[:-1] == frozen[:-1],
                f'{rid}：触发、条件或脚本漂移',
            )
            require(
                current[-1] == frozen[-1]
                or (
                    not original
                    and f'rules.csv#{rid}$options' in keys
                    and not check_options(frozen[-1], current[-1])
                ),
                f'{rid}：选项形态或回执漂移',
            )
        for rid, (gate, target) in entries.items():
            row = rows[rid]
            cond = predicates(row)
            command = HANDOFF.fullmatch(row['script'])
            require(
                rid in roots[gate]
                and cond[:1] == [f'$option == {gate}']
                and all(BOOL.fullmatch(c) for c in cond[1:])
                and bool(pub[gate])
                and command is not None
                and command[1] == target
                and not row['options'],
                f'{rid}：转接已不是经核准的局部赋值和派发',
            )
        for gate, ids in middle.items():
            for rid in ids:
                row = rows[rid]
                cond = predicates(row)
                command = FLAG_AND_HUB.fullmatch(row['script'])
                require(
                    cond[:1] == [f'$option == {gate}']
                    and all(BOOL.fullmatch(c) for c in cond[1:])
                    and command is not None
                    and command[1] in ends
                    and not row['options']
                    and len(rule_text_alternatives(row['text'])) == 1
                    and bool(row['text']) == bool(stock[rid]['text']),
                    f'{rid}：中转不再是固定正文和纯菜单派发',
                )
                require(
                    row['text'] == stock[rid]['text']
                    or f'rules.csv#{rid}$text' in keys,
                    f'{rid}：中转正文有无回执修改',
                )
        for t in ends:
            require(bool(hubs[t]) and not pub[t] and bool(ref[t]), f'{t}：后继调用漂移')
            for rid in hubs[t]:
                row = rows[rid]
                require(
                    not row['script']
                    and not row['text']
                    and bool(fire_all_option_layout(row['options']))
                    and all(BOOL.fullmatch(c) for c in predicates(row)),
                    f'{rid}：末端已不是纯菜单',
                )


def check_jar_literals(core: Path, w: Witness) -> None:
    markers = {}
    for name in w['publishers'].keys() | w['entries'].keys():
        encoded = name.encode('ascii')
        markers[b'\x01' + len(encoded).to_bytes(2, 'big') + encoded] = name
    jars = sorted(core.glob('starfarer*.jar'))
    require(
        {'starfarer_obf.jar', 'starfarer.api.jar'} <= {jar.name for jar in jars},
        '缺少原版核心 Jar，无法核对派发字面量',
    )
    for jar in jars:
        with zipfile.ZipFile(jar) as archive:
            for entry in archive.namelist():
                if entry.endswith('.class'):
                    content = archive.read(entry)
                    hits = [
                        name for marker, name in markers.items() if marker in content
                    ]
                    require(
                        not hits, f'{jar.name}:{entry}：未审核的原版直接引用 {hits}'
                    )


def native(stock: Rows, base: Rows, a: list[Approval], w: Witness) -> dict[str, object]:
    def body(row: dict[str, str]) -> list[str]:
        return rule_text_alternatives(row['text']) if row['text'] else []

    def flags(row: dict[str, str]) -> list[str]:
        return [m[1] for s in row['script'].splitlines() if (m := ASSIGN.fullmatch(s))]

    def hub(row: dict[str, str]) -> str:
        cmd = FLAG_AND_HUB.fullmatch(row['script'])
        if cmd is None:
            raise ReviewRequired('原版末端目标未知')
        return cmd[1]

    return dict(
        roots=w['roots'],
        middle=w['middle'],
        hubs=w['hubs'],
        entries={
            x.rule_id: dict(
                zip(('gate', 'target'), w['entries'][x.rule_id], strict=True),
                cond=predicates(stock[x.rule_id])[1:],
                flags=flags(stock[x.rule_id]),
                en=body(stock[x.rule_id]),
                zh=rule_text_alternatives(x.translation),
            )
            for x in a
        },
        mids={
            rid: dict(
                cond=predicates(stock[rid])[1:],
                target=hub(stock[rid]),
                flags=flags(stock[rid]),
                en=body(stock[rid]),
                base=body(base[rid]),
            )
            for rid in sorted(group_rows(w['middle']))
        },
        leaves={
            rid: predicates(stock[rid])
            for rid in sorted(group_rows(w['hubs']) - {INTERCEPT})
        },
    )


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    approvals = read_approvals()
    w: Witness = json.loads(
        (HERE / (NAME + '_routes.json')).read_text(encoding='utf-8')
    )
    shape(w, {x.rule_id for x in approvals})

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        orig, current = map(rule_rows, (raw_stock, raw_base))
        old, zh = (
            rule_rows(read_rules_file(ROOT / d / RULES))
            for d in ('original', 'localization')
        )
        check_sources(orig, old, zh, approvals)
        check_routes(orig, current, w, keys)
        check_jar_literals(stock.resolve().parents[2], w)
        return {'native.json': native(orig, current, approvals, w)}

    return write_layer(baseline, stock, output, approvals, guard)


if __name__ == '__main__':
    run_cli(__doc__, replay)
