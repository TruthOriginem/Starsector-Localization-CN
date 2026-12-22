"""Replay eight approved RC9 bodies reached via a second option dispatch."""

import argparse
import csv
import json
import shutil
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
from .rule_body_fireall_dialogue_hubs_rc9 import (
    BOOL,
    FLAG_AND_HUB,
    INTERCEPT,
    INTERCEPT_TRIGGER,
)
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import (
    Rows,
    check_sources,
    read_ledger,
    scan_bindings,
)
from .rule_data_guards import (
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
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_suffix('.tsv')
WITNESS_PATH = Path(__file__).with_suffix('.json')
INNER_HUBS = {
    'rao_metNeriene3': 'raoNerieneOpts',
    'BFFI_meetMenesBornanew5': 'BFFImeetMenesBornanewOpts',
    'bffi_menesPPinsideJob3': 'BFFImenesPPpondOpts',
    'bffi_menesPPinsideJob3b': 'BFFImenesPPpondOpts',
    'gaDHO_visitElekAltWhatIsIt3': 'gaDHOvisitElekAltAskHub',
}
HANDOFFS = {
    'rao_metNeriene2': 'rao_metNeriene3',
    'BFFI_meetMenesBornanew4a': 'BFFI_meetMenesBornanew5',
    'BFFI_meetMenesBornanew4b': 'BFFI_meetMenesBornanew5',
    'bffi_menesPPinsideJob2c': 'bffi_menesPPinsideJob3',
    'bffi_menesPPinsideJob2a': 'bffi_menesPPinsideJob3b',
    'bffi_menesPPinsideJob2b': 'bffi_menesPPinsideJob3b',
    'gaDHO_visitElekAltWhatIsIt2': 'gaDHO_visitElekAltWhatIsIt3',
}
SIZE = 8


class Witness(TypedDict):
    buckets: dict[str, list[str]]
    entries: dict[str, list[str]]
    publishers: dict[str, list[str]]
    refs: dict[str, list[str]]
    fields: dict[str, list[str]]


def target_ids(w: Witness) -> set[str]:
    return {rid for inner in INNER_HUBS for rid in w['entries'][inner]}


def read_witness(path: Path = WITNESS_PATH) -> Witness:
    w: Witness = json.loads(path.read_text(encoding='utf-8'))
    buckets, entries = w['buckets'], w['entries']
    watched = INNER_HUBS.keys() | HANDOFFS.keys() | set(INNER_HUBS.values())
    if (
        entries.keys() != INNER_HUBS.keys() | HANDOFFS.keys()
        or w['publishers'].keys() != watched
        or w['refs'].keys() != watched
        or any(len(entries[gate]) != 1 for gate in HANDOFFS)
        or any(not entries[gate] for gate in INNER_HUBS)
        or sum(len(entries[gate]) for gate in INNER_HUBS) != SIZE
        or len(target_ids(w)) != SIZE
        or buckets.keys() != {*INNER_HUBS.values(), INTERCEPT_TRIGGER}
        or sum(len(buckets[hub]) for hub in set(INNER_HUBS.values())) != 31
        or buckets[INTERCEPT_TRIGGER] != [INTERCEPT]
    ):
        raise ReviewRequired('嵌套批次的入口、菜单或拦截见证结构不符')
    scope = (
        FALLBACKS
        | {LOAN}
        | {
            rid
            for index in (buckets, entries, w['publishers'], w['refs'])
            for group in index.values()
            for rid in group
        }
    )
    if (
        len(scope) != 57
        or scope != w['fields'].keys()
        or any(len(value) != len(FIELDS) for value in w['fields'].values())
    ):
        raise ReviewRequired('嵌套批次的 57 个控制行见证不完整')
    return w


def read_approvals(w: Witness, path: Path = MANIFEST) -> list[Approval]:
    out: list[Approval] = []
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('嵌套正文白名单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('嵌套正文白名单列数不符')
            key, source, translation = row
            match = KEY.fullmatch(key)
            en, zh = json.loads(source), json.loads(translation)
            if (
                not match
                or not isinstance(en, str)
                or not isinstance(zh, str)
                or en == zh
                or not (bornanew_literal_text(en) and bornanew_literal_text(zh))
                or check_rule_text(en, zh)
            ):
                raise ReviewRequired(f'{key}：须使用经批准的字面正文')
            out.append(Approval(key, match[1], en, zh))
    if len(out) != SIZE or {a.rule_id for a in out} != target_ids(w):
        raise ReviewRequired('须使用恰好八条已批准的嵌套正文')
    return out


def check_routes(stock: Rows, base: Rows, w: Witness) -> None:
    index = full_bucket(stock, base, read_bucket_witness())
    if {gate: index.get(gate, []) for gate in w['entries']} != w['entries']:
        raise ReviewRequired('外层及嵌套入口的完整候选桶漂移')

    hubs = set(INNER_HUBS.values())
    watched = w['entries'].keys() | hubs

    # Rao publishes from PopulateOptions; keep the original ordering and
    # predicates of this bucket too, without pinning unrelated label text.
    def populate(rows: Rows) -> list[tuple[str, str]]:
        return [
            (rid, row['conditions'])
            for rid, row in rows.items()
            if row['trigger'] == 'PopulateOptions'
        ]

    if populate(stock) != populate(base):
        raise ReviewRequired('原版与合并层的 PopulateOptions 发布桶不一致')

    for rows, original in ((stock, True), (base, False)):
        dispatch: dict[str, list[str]] = {hub: [] for hub in w['buckets']}
        for rid, row in rows.items():
            if row['trigger'] in dispatch:
                dispatch[row['trigger']].append(rid)
        if dispatch != w['buckets']:
            raise ReviewRequired('完整菜单后继或 FireAllIntercept 拦截桶漂移')
        if scan_bindings(rows, watched) != (w['publishers'], w['refs']):
            raise ReviewRequired('外层选项发布者或脚本引用漂移')

        for rid, expected in w['fields'].items():
            if rid not in rows:
                raise ReviewRequired(f'{rid}：缺少已核对的控制行')
            actual = [rows[rid][field] for field in FIELDS]
            if (original and actual != expected) or (
                not original
                and (
                    actual[:-1] != expected[:-1]
                    or (
                        actual[-1] != expected[-1]
                        and check_options(expected[-1], actual[-1]) is not None
                    )
                )
            ):
                raise ReviewRequired(f'{rid}：原版派发或合并层选项控制漂移')

        for outer, inner in HANDOFFS.items():
            (rid,) = index[outer]
            row = rows[rid]
            prefix = (
                '$didExplanation = true\n'
                if rid == 'gaDHOvisitElekAltWhatIsIt2'
                else ''
            )
            if (
                predicates(row) != [f'$option == {outer}']
                or row['options'].strip()
                or row['script']
                != f'{prefix}$option = {inner} 0\nFireBest {BORNANEW_TRIGGER}'
            ):
                raise ReviewRequired(f'{rid}：非批准的外层转接')
        for inner, hub in INNER_HUBS.items():
            for rid in index[inner]:
                row = rows[rid]
                conds = predicates(row)
                if (
                    conds[:1] != [f'$option == {inner}']
                    or not all(BOOL.fullmatch(c) for c in conds[1:])
                    or row['options'].strip()
                    or row['script'] != f'FireAll {hub}'
                ):
                    raise ReviewRequired(f'{rid}：非批准的内层正文后继')
        for hub in hubs:
            for rid in dispatch[hub]:
                row = rows[rid]
                if (
                    row['text'].strip()
                    or row['script'].strip()
                    or not fire_all_option_layout(row['options'])
                    or not all(BOOL.fullmatch(c) for c in predicates(row))
                ):
                    raise ReviewRequired(f'{rid}：后继不再只发布选项')
            for rid in w['refs'][hub]:
                match = FLAG_AND_HUB.fullmatch(rows[rid]['script'])
                if not match or match[1] != hub:
                    raise ReviewRequired(f'{rid}：不受支持的菜单调用者')


def patch_rules(
    original: str, current: str, approvals: list[Approval], w: Witness
) -> tuple[str, list[Change]]:
    stock = rule_rows(original)
    check_routes(stock, rule_rows(current), w)
    patched, changes, already = apply_batch(current, original, approvals, column='text')
    if (
        already
        or {c.key for c in changes}
        != {f'rules.csv#{rid}$text' for rid in target_ids(w)}
        or len(changes) != SIZE
    ):
        raise ReviewRequired(f'须恰好新写 {SIZE} 条已批准的正文')
    check_routes(stock, rule_rows(patched), w)
    return patched, changes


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
    w = read_witness()
    approvals = read_approvals(w)
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, {a.key for a in approvals})
    original = read_rules_file(stock)
    check_sources(
        rule_rows(original),
        rule_rows(read_rules_file(ROOT / 'original' / RULES)),
        rule_rows(read_rules_file(ROOT / 'localization' / RULES)),
        approvals,
    )
    patched, changes = patch_rules(
        original, read_rules_file(tree / RULES), approvals, w
    )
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
    p.add_argument(
        '--baseline', required=True, type=Path, help='含完整台账的合并层目录'
    )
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
