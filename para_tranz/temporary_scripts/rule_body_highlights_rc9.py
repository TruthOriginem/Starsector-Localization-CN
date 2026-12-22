"""Replay checked standalone rule highlights without changing their commands."""

import argparse
import csv
import json
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import gettempdir

from .rule_body_academy import KEY
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import Rows, read_ledger
from .rule_data_guards import (
    VARIABLE,
    check_options,
    check_rule_text,
    rule_rows,
    rule_text_alternatives,
)
from .rule_options_changed_source import published_actions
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
COLUMNS = [
    'old_key',
    'original_json',
    'translation_json',
    'trigger',
    'conditions_json',
    'script_json',
    'options_json',
    'highlights_json',
]
COMMAND = re.compile(r'(?:Highlight|SetTextHighlights)(?=[ \t])')
TOKEN = re.compile(rf'[ \t]+(?:"([^"\\\n\r$]+)"|({VARIABLE.pattern}))')


@dataclass(frozen=True)
class Entry:
    approval: Approval
    trigger: str
    conditions: str
    script: str
    options: str
    args: list[str]


def highlight_arguments(script: str) -> list[str]:
    head = COMMAND.match(script)
    if not head:
        raise ReviewRequired('须为一条独立的正文高亮命令')
    position = head.end()
    args = []
    while token := TOKEN.match(script, position):
        args.append(token[1] or token[2])
        position = token.end()
    if position != len(script) or not args or len(args) != len(set(args)):
        raise ReviewRequired('须使用有序且不重复的字面词或变量')
    return args


def check_highlight_text(original: str, localized: str, args: list[str]) -> None:
    if (
        original == localized
        or check_rule_text(original, localized)
        or any(len(rule_text_alternatives(s)) != 1 for s in (original, localized))
    ):
        raise ReviewRequired('正文变量、控制标记或备选变化')
    for word in args:
        spans = [
            [
                VARIABLE.findall(p).count(word)
                if word.startswith('$')
                else p.count(word)
                for p in s.split('\n\n')
            ]
            for s in (original, localized)
        ]
        count = sum(spans[0])
        if not count or count != sum(spans[1]) or (count > 1 and spans[0] != spans[1]):
            raise ReviewRequired(f'高亮目标的出现次数或重复目标的段落变化：{word}')


def read_manifest(path: Path = MANIFEST) -> list[Entry]:
    entries = []
    keys: set[str] = set()
    with path.open(encoding='utf-8', newline='') as source:
        rows = csv.reader(source, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        if next(rows, []) != COLUMNS:
            raise ReviewRequired('正文高亮清单表头不符')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ReviewRequired('正文高亮清单列数不符')
            key, en, zh, trigger, conditions, script, options, args = row
            match = KEY.fullmatch(key)
            en, zh, conditions, script, options, args = map(
                json.loads, (en, zh, conditions, script, options, args)
            )
            if (
                not match
                or key in keys
                or not all(
                    isinstance(s, str) for s in (en, zh, conditions, script, options)
                )
                or not trigger
                or args != highlight_arguments(script)
            ):
                raise ReviewRequired(f'{key}：单次高亮命令、正文或锚点无效')
            check_highlight_text(en, zh, args)
            keys.add(key)
            entries.append(
                Entry(
                    Approval(key, match[1], en, zh),
                    trigger,
                    conditions,
                    script,
                    options,
                    args,
                )
            )
    if len(entries) != 31:
        raise ReviewRequired('白名单须恰含 31 个已核验高亮正文')
    return entries


def check_controls(
    stock: Rows,
    current: Rows,
    old: Rows,
    donor: Rows,
    items: list[Entry],
    ledger: set[str],
) -> None:
    for item in items:
        a = item.approval
        rid = a.rule_id
        p, q, r, localized = (
            rows.get(rid, {}) for rows in (old, stock, current, donor)
        )
        if (
            p != q
            or q.get('text') != a.source
            or localized.get('text') != a.translation
            or localized.get('script') != item.script
            or any(
                (row.get('trigger'), row.get('conditions'), row.get('script'))
                != (item.trigger, item.conditions, item.script)
                for row in (q, r)
            )
            or q.get('options') != item.options
            or (
                r.get('options') != item.options
                and (
                    f'rules.csv#{rid}$options' not in ledger
                    or check_options(item.options, r['options'])
                )
            )
        ):
            raise ReviewRequired(f'{a.key}：双版原文、高亮命令、条件或选项漂移')


def patch_rules(
    stock: str,
    current: str,
    old: Rows,
    donor: Rows,
    items: list[Entry],
    ledger: set[str],
) -> tuple[str, list[Change], int]:
    check_controls(rule_rows(stock), rule_rows(current), old, donor, items, ledger)
    approvals = [x.approval for x in items]
    patched, changes, already = apply_batch(current, stock, approvals, column='text')
    if set(already) != (ledger & {a.key for a in approvals}) or (already and changes):
        raise ReviewRequired('高亮正文和写入回执不一致，或输入层只完成部分写入')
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
    keys = {row[2] for row in ledger if row[:2] == ['csv', RULES]}
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    patched, changes, already = patch_rules(
        read_rules_file(stock), read_rules_file(tree / RULES), old, donor, items, keys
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
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    for file, data in (
        ('result.json', delta),
        ('verified-mapped.json', ledger + delta),
        (
            'changes.json',
            dict(
                baseline=str(baseline),
                stock=str(stock),
                writes=[asdict(c) for c in changes],
            ),
        ),
        (
            'highlight-fixture.json',
            [
                dict(
                    id=x.approval.rule_id,
                    trigger=x.trigger,
                    args=x.args,
                    optionIds=list(published_actions(x.options)),
                )
                for x in items
            ],
        ),
    ):
        (output / file).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(delta), already, len(ledger) + len(delta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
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
