"""Replay reviewed RC9 copy edits in script-free single-option rule bodies."""

import argparse
import csv
import json
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import gettempdir

from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import Rows, read_ledger
from .rule_data_guards import check_options, check_rule_text, rule_rows
from .rule_options_changed_source import published_actions
from .rule_options_display_rc9 import indexes
from .rule_options_first_batch import (
    RULES,
    Approval,
    Change,
    ReviewRequired,
    apply_batch,
    read_rules_file,
)
from .rule_options_transaction import option_selectors

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_suffix('.tsv')
IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
COLUMNS = [
    'id',
    'entry_option_json',
    'outgoing_selectors_json',
    'rc8_source_json',
    'rc9_source_json',
    'rc8_translation_json',
    'rc9_translation_json',
    'review',
]


@dataclass(frozen=True)
class CopyEdit:
    approval: Approval
    gate: str
    selectors: list[str]
    old_source: str
    donor: str


def read_manifest(path: Path = MANIFEST) -> list[CopyEdit]:
    result = []
    seen: set[str] = set()
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('改词正文清单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('改词正文清单列数不符')
            rid, *encoded, review = row
            gate, selectors, old, stock, donor, zh = map(json.loads, encoded)
            if (
                rid in seen
                or not IDENTIFIER.fullmatch(rid)
                or not all(
                    isinstance(x, str) and x.strip()
                    for x in (gate, old, stock, donor, zh, review)
                )
                or not IDENTIFIER.fullmatch(gate)
                or not isinstance(selectors, list)
                or not all(isinstance(x, str) and x for x in selectors)
                or old == stock
                or donor == old
                or zh == stock
                or check_rule_text(stock, zh)
            ):
                raise ReviewRequired(f'{rid}：改词正文、动作或控制标记无效')
            seen.add(rid)
            result.append(
                CopyEdit(
                    Approval(f'rules.csv#{rid}$text', rid, stock, zh),
                    gate,
                    selectors,
                    old,
                    donor,
                )
            )
    if len(result) != 24:
        raise ReviewRequired('清单须恰含 24 条已复核改词正文')
    return result


def check_controls(
    stock: Rows, current: Rows, old: Rows, donor: Rows, items: list[CopyEdit]
) -> None:
    previous, original, overlay = [indexes(rows) for rows in (old, stock, current)]
    for item in items:
        a, gate = item.approval, item.gate
        rid = a.rule_id
        p, q, r = (rows.get(rid, {}) for rows in (old, stock, current))
        actions = (gate, *published_actions(q.get('options', '')))
        if (
            p.get('text') != item.old_source
            or q.get('text') != a.source
            or donor.get(rid, {}).get('text') != item.donor
            or any(
                row.get('trigger') != 'DialogOptionSelected'
                or row.get('conditions') != f'$option == {gate}'
                or row.get('script') != ''
                or option_selectors(row.get('options', '')) != item.selectors
                for row in (p, q, r)
            )
            or check_options(q['options'], r['options'])
            or any(
                idx[kind].get(gate) != [rid]
                for kind in ('routes', 'prefix_routes')
                for idx in (previous, original, overlay)
            )
            or any(
                original[kind].get(action) != overlay[kind].get(action)
                for kind in ('routes', 'prefix_routes', 'publishers')
                for action in actions
            )
        ):
            raise ReviewRequired(f'{a.key}：旧译、双版原文或唯一入口及后继动作漂移')


def patch_rules(
    original: str,
    current: str,
    old: Rows,
    donor: Rows,
    items: list[CopyEdit],
    prior: set[str],
) -> tuple[str, list[Change], int]:
    stock_rows, base_rows = map(rule_rows, (original, current))
    check_controls(stock_rows, base_rows, old, donor, items)
    patched, changes, already = apply_batch(
        current, original, [item.approval for item in items], column='text'
    )
    if set(already) != prior or (already and changes):
        raise ReviewRequired('改词正文的原值与台账不符，或只完成了部分写入')
    return patched, changes, len(already)


def replay(baseline: Path, stock: Path, output: Path) -> tuple[int, int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    if (
        output == temp
        or output.exists()
        or not output.is_relative_to(temp)
        or any(output.is_relative_to(p) for p in (baseline, stock.parent, ROOT))
    ):
        raise ReviewRequired('输出须是仓库和输入目录之外的全新 TEMP 目录')
    items = read_manifest()
    tree = baseline / 'overlay'
    files = files_in(tree)
    ledger = read_ledger(baseline, files, set())
    keys = {item.approval.key for item in items}
    prior = {row[2] for row in ledger if row[:2] == ['csv', RULES] and row[2] in keys}
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    patched, changes, already = patch_rules(
        read_rules_file(stock), read_rules_file(tree / RULES), old, donor, items, prior
    )
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    if files.keys() != after.keys() or {
        name
        for name, path in files.items()
        if path.read_bytes() != after[name].read_bytes()
    } != ({RULES} if changes else set()):
        raise ReviewRequired('输出文件集变化或写入溢出 rules.csv')
    delta = [['csv', RULES, change.key, 'verified_write'] for change in changes]
    for name, value in (
        ('result.json', delta),
        ('verified-mapped.json', ledger + delta),
        (
            'changes.json',
            dict(
                baseline=str(baseline),
                stock=str(stock),
                writes=[asdict(x) for x in changes],
            ),
        ),
    ):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(changes), already, len(ledger) + len(changes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    try:
        written, already, total = replay(args.baseline, args.stock, args.output)
    except (OSError, csv.Error, ValueError, KeyError) as error:
        parser.error(str(error))
    print(
        f'仅写入 rules.csv $text：{written} 条；已应用：{already} 条；'
        f'合并台账：{total:,} 条'
    )


if __name__ == '__main__':
    main()
