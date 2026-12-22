"""Replay 35 approved RC9 FireAll bodies that lead to option-only dialogue hubs."""

import argparse
import csv
import json
import re
import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from tempfile import gettempdir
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
from .rule_body_academy import read_witness as read_bucket_witness
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import (
    Rows,
    check_sources,
    read_ledger,
    scan_bindings,
)
from .rule_data_guards import (
    BORNANEW_OPTION_GATE,
    BORNANEW_TRIGGER,
    bornanew_literal_text,
    check_options,
    check_rule_text,
    fire_all_option_layout,
    rule_rows,
)
from .rule_options_first_batch import (
    RULES,
    Approval,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS = Path(__file__).with_name('rule_body_fireall_dialogue_hubs_routes_rc9.json')
SIZE = 35
ROOT_COUNTS = {
    'BFFIpsaConsultHubOpts': 13,
    'GAATGzalMissionStartHub': 5,
    'HEGtalkInspectDaudVictoryOpts': 4,
    'ImoinuKantoUmbraOpts': 5,
    'LKEchalcedonBarSedgeOpts': 8,
}
LEAF_COUNTS = {
    'BFFIpsaConsultHubOpts': 6,
    'GAATGzalMissionStartHub': 5,
    'HEGtalkInspectDaudVictoryOpts': 6,
    'ImoinuKantoUmbraOpts': 9,
    'LKEchalcedonBarSedgeOpts': 15,
}
INTERCEPT = 'gaATGkantasDenHostileOverride1'
INTERCEPT_TRIGGER = 'FireAllIntercept'
FLAG_AND_HUB = re.compile(
    r'(?:\$(?!option\b|fireAllTrigger\b)[A-Za-z_]\w* = true(?: 0)?\n)*'
    r'FireAll ([A-Za-z_]\w*)'
)
LITERAL_GATE = re.compile(r'\$option == ([A-Za-z_]\w*)')
BOOL = re.compile(r'!?\$[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?')
BAD_BOY = '$global.bornanewBadBoy > 2'
UNANCHORED = 'lke_chalcedonBarSedgeRespB2'


class Entry(TypedDict):
    gate: str
    target: str


class Witness(TypedDict):
    buckets: dict[str, list[str]]
    entries: dict[str, list[str]]
    roots: dict[str, Entry]
    callers: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    fields: dict[str, list[str]]


def read_approvals(path: Path = MANIFEST) -> list[Approval]:
    approvals = []
    with path.open(encoding='utf-8', newline='') as file:
        rows = csv.reader(file, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('选项菜单正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('选项菜单正文白名单列数不符')
            key, source, localized = row
            en, zh = json.loads(source), json.loads(localized)
            match = KEY.fullmatch(key)
            if (
                not match
                or not isinstance(en, str)
                or not isinstance(zh, str)
                or en == zh
                or not (bornanew_literal_text(en) and bornanew_literal_text(zh))
                or check_rule_text(en, zh)
            ):
                raise ReviewRequired(f'{key}：非批准格式的字面正文')
            approvals.append(Approval(key, match[1], en, zh))
    if len(approvals) != SIZE or len({a.rule_id for a in approvals}) != SIZE:
        raise ReviewRequired(f'白名单须恰含 {SIZE} 个不同的正文键')
    return approvals


def read_witness(path: Path = WITNESS) -> Witness:
    return json.loads(path.read_text(encoding='utf-8'))


def check_shape(approvals: list[Approval], w: Witness) -> None:
    gates = {entry['gate'] for entry in w['roots'].values()}
    frozen = (
        FALLBACKS
        | {LOAN}
        | {
            rid
            for groups in (
                w['buckets'],
                w['entries'],
                w['callers'],
                w['publishers'],
                w['refs'],
            )
            for group in groups.values()
            for rid in group
        }
    )
    if (
        len(approvals) != SIZE
        or {a.rule_id for a in approvals} != w['roots'].keys()
        or Counter(r['target'] for r in w['roots'].values()) != ROOT_COUNTS
        or len(gates) != 31
        or gates != w['entries'].keys()
        or gates != w['publishers'].keys()
        or gates != w['refs'].keys()
        or any(not (w['publishers'][g] or w['refs'][g]) for g in gates)
        or w['callers'].keys() != ROOT_COUNTS.keys()
        or w['buckets'].keys() != {*ROOT_COUNTS, INTERCEPT_TRIGGER}
        or any(len(w['buckets'][hub]) != count for hub, count in LEAF_COUNTS.items())
        or w['buckets'][INTERCEPT_TRIGGER] != [INTERCEPT]
        or len(frozen) != 129
        or frozen != w['fields'].keys()
        or any(len(v) != len(FIELDS) for v in w['fields'].values())
    ):
        raise ReviewRequired('固定的入口、菜单桶、发布者或拦截见证不全')


def check_routes(
    stock: Rows, current: Rows, approvals: list[Approval], w: Witness
) -> None:
    check_shape(approvals, w)
    # Includes the original loan pre-gate command and both nongated fallbacks.
    index = full_bucket(stock, current, read_bucket_witness())
    for gate, items in w['entries'].items():
        if not items or items != index.get(gate):
            raise ReviewRequired(f'{gate}：入口候选整桶漂移')
        for rid in items:
            terms = predicates(stock[rid])
            if [m[1] for c in terms if (m := BORNANEW_OPTION_GATE.fullmatch(c))] != [
                gate
            ] or not all(
                LITERAL_GATE.fullmatch(c) or BOOL.fullmatch(c) or c == BAD_BOY
                for c in terms
            ):
                raise ReviewRequired(f'{rid}：出现额外匹配插件或门槛变化')

    for rid, fields in w['fields'].items():
        s, b = stock.get(rid, {}), current.get(rid, {})
        if [s.get(k) for k in FIELDS] != fields:
            raise ReviewRequired(f'{rid}：原版派发或拦截证据漂移')
        options = b.get('options')
        if (
            [b.get(k) for k in FIELDS[:-1]] != fields[:-1]
            or options is None
            or (options != fields[-1] and check_options(fields[-1], options))
        ):
            raise ReviewRequired(f'{rid}：合并派发、发布条件或选项控制漂移')

    if predicates(stock[INTERCEPT])[:3] != [
        '$fireAllTrigger == PopulateOptions',
        '$menuState == main',
        '$market.id == kantas_den',
    ]:
        raise ReviewRequired('FireAll 原版拦截前置条件或顺序变化')
    for rid, spec in w['roots'].items():
        s = stock[rid]
        gate, target = spec['gate'], spec['target']
        code = FLAG_AND_HUB.fullmatch(s['script'])
        if (
            s['trigger'] != BORNANEW_TRIGGER
            or rid not in w['entries'][gate]
            or predicates(s)[0] != f'$option == {gate}'
            or s['options'].strip()
            or target == 'PopulateOptions'
            or not code
            or code[1] != target
        ):
            raise ReviewRequired(f'{rid}：非白名单本地标记加字面 FireAll')

    gates = set(w['entries'])
    hubs = set(ROOT_COUNTS)
    for rows in (stock, current):
        buckets: dict[str, list[str]] = {t: [] for t in w['buckets']}
        for rid, row in rows.items():
            if (t := row['trigger']) in buckets:
                buckets[t].append(rid)
        if buckets != w['buckets']:
            raise ReviewRequired('选项后继或原版拦截完整桶漂移')
        pub, refs = scan_bindings(rows, gates | hubs | {UNANCHORED})
        if (
            {g: pub[g] for g in gates} != w['publishers']
            or {g: refs[g] for g in gates} != w['refs']
            or {t: refs[t] for t in hubs} != w['callers']
            or pub[UNANCHORED]
            or refs[UNANCHORED]
        ):
            raise ReviewRequired('选项发布者、脚本调用者或无锚反例漂移')
        for hub in hubs:
            for rid in buckets[hub]:
                row = rows[rid]
                if (
                    row['text'].strip()
                    or row['script'].strip()
                    or not fire_all_option_layout(row['options'])
                    or not all(BOOL.fullmatch(c) for c in predicates(row))
                ):
                    raise ReviewRequired(f'{rid}：后继不再只按原条件发布选项')


def write_layer(baseline: Path, stock: Path, output: Path) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, ROOT, stock.parent))
    ):
        raise ReviewRequired('输出须是仓库和输入树外尚不存在的 TEMP 目录')
    approvals, w = read_approvals(), read_witness()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, {a.key for a in approvals})
    original, current = read_rules_file(stock), read_rules_file(tree / RULES)
    s, b = rule_rows(original), rule_rows(current)
    check_routes(s, b, approvals, w)
    check_sources(
        s,
        rule_rows(read_rules_file(ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(ROOT / 'localization' / RULES)),
        approvals,
    )
    patched, changes, already = apply_batch(current, original, approvals, column='text')
    if already or len(changes) != SIZE:
        raise ReviewRequired(f'本批须恰写 {SIZE} 条字面正文')
    delta = [['csv', RULES, change.key, 'verified_write'] for change in changes]
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    if files.keys() != after.keys() or {
        name
        for name, path in files.items()
        if path.read_bytes() != after[name].read_bytes()
    } != {RULES}:
        raise ReviewRequired('输出文件集变化，或写入溢出 rules.csv')
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger + delta),
        (
            'changes.json',
            dict(
                baseline=str(baseline),
                stock=str(stock),
                writes=[asdict(change) for change in changes],
            ),
        ),
    ):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), len(ledger) + len(delta)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True, type=Path, help='完整合并层目录')
    p.add_argument('--stock', required=True, type=Path, help='RC9 原版 rules.csv')
    p.add_argument('--output', required=True, type=Path, help='全新 TEMP 输出目录')
    opts = p.parse_args()
    try:
        delta, total = write_layer(opts.baseline, opts.stock, opts.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        p.error(str(error))
    print(f'仅写入 rules.csv $text：{delta} 条；合并台账：{total:,} 条')
    print(opts.output.resolve())


if __name__ == '__main__':
    main()
