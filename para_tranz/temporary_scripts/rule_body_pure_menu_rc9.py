"""61 fixed RC9 bodies whose FireAll successors only publish menu options."""

import csv
import json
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
)
from .rule_body_academy import (
    read_witness as read_academy_witness,
)
from .rule_body_display_overlay_rc9 import HERE, run_cli, write_layer
from .rule_body_fireall_dialogue_hubs_rc9 import (
    BOOL,
    FLAG_AND_HUB,
    INTERCEPT,
    INTERCEPT_TRIGGER,
)
from .rule_body_fireall_dialogue_hubs_rc9 import (
    read_witness as read_hub_witness,
)
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, check_sources, scan_bindings
from .rule_body_greetings_rc9 import require
from .rule_data_guards import (
    check_options,
    check_rule_text,
    fire_all_option_layout,
    rule_rows,
    rule_text_alternatives,
)
from .rule_options_first_batch import RULES, Approval, ReviewRequired, read_rules_file

MANIFEST = HERE / 'rule_body_pure_menu_rc9.tsv'
ROUTES = HERE / 'rule_body_pure_menu_rc9_routes.json'
YARIBAY = 'gaATGcontactYaribay5'
YARIBAY_ZH = (
    'AddTextSmall "获得了要交给 Daud 的 Yaribay 氏族通讯代码" highlight\n'
    'FireAll GAATGcontactYaribayHub'
)


class Entry(TypedDict):
    gate: str
    target: str
    publishers: list[str]


class Witness(TypedDict):
    roots: dict[str, Entry]
    buckets: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    fields: dict[str, list[str]]


def read_manifest() -> list[Approval]:
    result: list[Approval] = []
    with MANIFEST.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        require(next(rows, []) == COLUMNS, '纯菜单正文白名单表头不符')
        for key, original, translation in rows:
            match = KEY.fullmatch(key)
            en, zh = json.loads(original), json.loads(translation)
            if not match or not isinstance(en, str) or not isinstance(zh, str):
                raise ReviewRequired(f'{key}：必须是规则正文键及两条字符串')
            alts = rule_text_alternatives(en)
            require(
                en != zh
                and len(alts) == 1
                and not check_rule_text(en, zh)
                and [p.count('\n\n') for p in alts]
                == [p.count('\n\n') for p in rule_text_alternatives(zh)],
                f'{key}：正文变量、分段或变体变化',
            )
            result.append(Approval(key, match[1], en, zh))
    require(len(result) == len({a.key for a in result}) == 61, '须恰含 61 条')
    return result


def read_routes(ids: set[str]) -> Witness:
    w: Witness = json.loads(ROUTES.read_text(encoding='utf-8'))
    gates = {r['gate'] for r in w['roots'].values()}
    targets = {r['target'] for r in w['roots'].values()}
    require(
        ids == w['roots'].keys()
        and len(gates) == 61
        and len(targets) == 40
        and not gates & targets
        and w['buckets'].keys() == targets | {INTERCEPT_TRIGGER}
        and w['publishers'].keys() == w['refs'].keys() == gates | targets
        and sum(len(w['buckets'][t]) for t in targets) == 228
        and w['buckets'][INTERCEPT_TRIGGER] == [INTERCEPT]
        and w['fields'].keys()
        == ids
        | FALLBACKS
        | {LOAN}
        | {
            rid
            for groups in (w['buckets'], w['publishers'], w['refs'])
            for group in groups.values()
            for rid in group
        }
        and all(len(f) == len(FIELDS) for f in w['fields'].values()),
        '纯菜单根、完整后继桶或调用见证不全',
    )
    return w


def check_routes(stock: Rows, base: Rows, w: Witness, keys: set[str]) -> None:
    buckets, fields = w['buckets'], w['fields']
    require(
        fields[INTERCEPT] == read_hub_witness()['fields'][INTERCEPT], '原版拦截条目漂移'
    )
    index = full_bucket(stock, base, read_academy_witness())
    for is_stock, rows in ((True, stock), (False, base)):
        pub, ref = scan_bindings(rows, set(w['publishers']))
        require((pub, ref) == (w['publishers'], w['refs']), '发布者或引用集合漂移')
        actual = {trigger: [] for trigger in buckets}
        for rid, row in rows.items():
            if row['trigger'] in actual:
                actual[row['trigger']].append(rid)
        require(actual == buckets, '完整后继桶或拦截桶漂移')
        for rid, frozen in fields.items():
            row = rows.get(rid, {})
            for field, exact in zip(FIELDS, frozen, strict=True):
                value = row.get(field)
                if (
                    (rid, field) == (YARIBAY, 'script')
                    and not is_stock
                    and (f'rules.csv#{rid}$script' in keys)
                ):
                    exact = YARIBAY_ZH
                require(
                    value == exact
                    or (
                        not is_stock
                        and field == 'options'
                        and value is not None
                        and f'rules.csv#{rid}$options' in keys
                        and not check_options(exact, value)
                    ),
                    f'{rid}：固定 {field} 漂移',
                )
        for trigger, leaves in buckets.items():
            if trigger == INTERCEPT_TRIGGER:
                continue
            require(
                not pub[trigger] and bool(ref[trigger]), f'{trigger}：菜单调用者漂移'
            )
            for rid in leaves:
                row = rows[rid]
                require(
                    not row['text'].strip()
                    and not row['script'].strip()
                    and bool(fire_all_option_layout(row['options']))
                    and all(BOOL.fullmatch(p) for p in predicates(row)),
                    f'{rid}：后继不再仅发布带布尔条件的选项',
                )
        for rid, entry in w['roots'].items():
            row = rows[rid]
            gate = entry['gate']
            command = FLAG_AND_HUB.fullmatch(row['script'])
            require(
                index.get(gate) == [rid]
                and predicates(row) == [f'$option == {gate}']
                and not row['options'].strip()
                and bool(pub[gate])
                and pub[gate] == entry['publishers']
                and not ref[gate]
                and command is not None
                and command[1] == entry['target'],
                f'{rid}：唯一选择入口或布尔写入/派发形态漂移',
            )


def check_direct_literals(core: Path, w: Witness) -> None:
    # Complements the CSV graph, not a general proof about computed Java strings.
    markers = {}
    for name in w['publishers'].keys() | w['roots'].keys():
        encoded = name.encode('ascii')
        markers[b'\x01' + len(encoded).to_bytes(2, 'big') + encoded] = name
    jars = sorted(core.glob('*.jar'))
    require(
        {'starfarer_obf.jar', 'starfarer.api.jar'} <= {p.name for p in jars},
        '扫原版调用必须提供 RC9 核心 Jar',
    )
    for jar in jars:
        with zipfile.ZipFile(jar) as archive:
            for path in archive.namelist():
                if path.endswith('.class'):
                    contents = archive.read(path)
                    hits = [
                        name for marker, name in markers.items() if marker in contents
                    ]
                    require(
                        not hits, f'{jar.name}:{path}：未审核的 Java 直接引用 {hits}'
                    )


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    approvals = read_manifest()
    w = read_routes({a.rule_id for a in approvals})

    def guard(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        stock_rows, base_rows = map(rule_rows, (raw_stock, raw_base))
        old, donor = (
            rule_rows(read_rules_file(ROOT / d / RULES))
            for d in ('original', 'localization')
        )
        check_sources(stock_rows, old, donor, approvals)
        check_routes(stock_rows, base_rows, w, keys)
        check_direct_literals(stock.resolve().parents[2], w)
        return {
            'native.json': dict(
                cases={
                    a.rule_id: dict(w['roots'][a.rule_id])
                    | {
                        'en': rule_text_alternatives(a.source),
                        'zh': rule_text_alternatives(a.translation),
                    }
                    for a in approvals
                },
                buckets=w['buckets'],
                root_conditions={
                    rid: predicates(stock_rows[rid]) for rid in w['roots']
                },
                leaves={
                    t: {rid: predicates(stock_rows[rid]) for rid in leaves}
                    for t, leaves in w['buckets'].items()
                    if t != INTERCEPT_TRIGGER
                },
            )
        }

    return write_layer(baseline, stock, output, approvals, guard)


if __name__ == '__main__':
    run_cli(__doc__, replay)
