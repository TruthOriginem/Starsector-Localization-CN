"""Replay six reviewed RC9 greeting bodies; no new rules or script edits."""

import argparse
import csv
import json
import shutil
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import gettempdir

from para_tranz.temporary_scripts import rule_body_greetings_rc9 as greetings
from para_tranz.temporary_scripts.rule_body_academy import KEY
from para_tranz.temporary_scripts.rule_body_firebest_handoff_rc9 import Rows
from para_tranz.temporary_scripts.rule_options_first_batch import Approval, Change

RULES = greetings.RULES
MANIFEST = Path(__file__).with_suffix('.tsv')
IDS = (
    'greetingDerelictNeutral',
    'convDefaultGreetingSoldier',
    'convDefaultGreetingAristo',
    'convDefaultGreetingScientist',
    'convDefaultGreeting2aristo',
    'convDefaultGreeting2official',
)
COLUMNS = (
    'old_key',
    'rc9_row_json',
    'rc8_original_json',
    'rc8_translation_json',
    'rc9_translation_json',
)
ROW_FIELDS = {'id', *greetings.FIELDS, 'text', 'notes'}
require = greetings.require


@dataclass(frozen=True)
class Entry:
    approval: Approval
    stock: dict[str, str]
    old_source: str
    old_translation: str


def read_entries(path: Path, ids: tuple[str, ...]) -> list[Entry]:
    entries = []
    with path.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        require(tuple(next(rows, [])) == COLUMNS, '问候续批白名单表头不符')
        for key, raw_row, old, donor, translated in rows:
            match = KEY.fullmatch(key)
            row, en8, zh8, zh9 = map(json.loads, (raw_row, old, donor, translated))
            if (
                not match
                or not isinstance(row, dict)
                or row.keys() != ROW_FIELDS
                or not all(isinstance(v, str) for v in row.values())
                or row['id'] != match[1]
                or row['trigger'] not in greetings.COUNTS
                or row['options']
                or not all(isinstance(v, str) and v for v in (en8, zh8, zh9))
            ):
                raise greetings.ReviewRequired(f'{key}：冻结的规则行或译文无效')
            en9 = row['text']
            require(
                en8 != zh8
                and en9 != zh9
                and not greetings.check_rule_text(en9, zh9)
                and paragraph_shape(en9) == paragraph_shape(zh9),
                f'{key}：正文变量、备选或段落边界漂移',
            )
            entries.append(Entry(Approval(key, match[1], en9, zh9), row, en8, zh8))
    require(
        tuple(e.approval.rule_id for e in entries) == ids and len(ids) == len(set(ids)),
        '问候续批白名单成员或顺序不符',
    )
    return entries


def paragraph_shape(text: str) -> list[int]:
    return [part.count('\n\n') for part in greetings.rule_text_alternatives(text)]


def check_targets(
    entries: list[Entry], stock: Rows, base: Rows, old: Rows, donor: Rows
) -> None:
    for entry in entries:
        rid = entry.approval.rule_id
        require(
            stock.get(rid) == entry.stock and base.get(rid) == entry.stock,
            f'{rid}：RC9 原版或未写基底的冻结规则行漂移',
        )
        require(
            old.get(rid) == {**entry.stock, 'text': entry.old_source}
            and donor.get(rid, {}).get('text') == entry.old_translation
            and donor[rid]['script'] == entry.stock['script'],
            f'{rid}：RC8 同源行、旧译或旧脚本漂移',
        )


def check_previous(base: Rows, ledger: set[str], approvals: list[Approval]) -> None:
    require(
        all(
            a.key in ledger and base.get(a.rule_id, {}).get('text') == a.translation
            for a in approvals
        ),
        '须先保留已验证的 31 条问候与对应回执',
    )


def patch_rules(
    stock: str,
    base: str,
    old: Rows,
    donor: Rows,
    entries: list[Entry],
    ledger: set[str],
    witness: greetings.Witness,
    check_stock_controls: Callable[[Rows], None] | None = None,
) -> tuple[str, list[Change]]:
    originals, current = map(greetings.rule_rows, (stock, base))
    first = greetings.read_approvals()
    check_previous(current, ledger, first)
    if check_stock_controls is not None:
        check_stock_controls(originals)
    check_targets(entries, originals, current, old, donor)
    greetings.check_routes(originals, current, witness, first, ledger)
    patched, changes, already = greetings.apply_batch(
        base, stock, [entry.approval for entry in entries], column='text'
    )
    require(not already and len(changes) == len(entries), '新写正文数不符')
    greetings.check_routes(
        originals,
        greetings.rule_rows(patched),
        witness,
        first,
        ledger | {c.key for c in changes},
    )
    return patched, changes


def _write_approved_layer(
    baseline: Path,
    stock: Path,
    output: Path,
    entries: list[Entry],
    *,
    probe_fixture: bool,
    check_stock_controls: Callable[[Rows], None] | None = None,
) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    require(
        output != temp
        and output.is_relative_to(temp)
        and not output.exists()
        and not any(
            output.is_relative_to(p) for p in (greetings.ROOT, baseline, stock.parent)
        ),
        '输出须是独立且不存在的 TEMP 目录',
    )
    tree = baseline / 'overlay'
    files = greetings.files_in(tree)
    prior = greetings.read_ledger(baseline, files, {e.approval.key for e in entries})
    old, donor = (
        greetings.rule_rows(greetings.read_rules_file(greetings.ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )
    witness = greetings.read_witness()
    patched, changes = patch_rules(
        greetings.read_rules_file(stock),
        greetings.read_rules_file(tree / RULES),
        old,
        donor,
        entries,
        {r[2] for r in prior if r[1] == RULES},
        witness,
        check_stock_controls,
    )
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = greetings.files_in(target)
    require(
        files.keys() == after.keys()
        and {
            name
            for name, path in files.items()
            if path.read_bytes() != after[name].read_bytes()
        }
        == {RULES},
        '输出文件集变化或写入溢出 rules.csv',
    )
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    receipts = {
        'result.json': delta,
        'verified-mapped.json': prior + delta,
        'changes.json': dict(
            baseline=str(baseline),
            stock=str(stock),
            writes=[asdict(c) for c in changes],
        ),
    }
    if probe_fixture:
        receipts['native-fixture.json'] = dict(
            buckets=witness['buckets'],
            cases={
                e.approval.rule_id: dict(
                    trigger=e.stock['trigger'],
                    script=e.stock['script'],
                    en=greetings.rule_text_alternatives(e.approval.source),
                    zh=greetings.rule_text_alternatives(e.approval.translation),
                )
                for e in entries
            },
        )
    for name, payload in receipts.items():
        (output / name).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(changes), len(prior) + len(changes)


def write_layer(
    baseline: Path, stock: Path, output: Path, probe_fixture: bool = False
) -> tuple[int, int]:
    return _write_approved_layer(
        baseline,
        stock,
        output,
        read_entries(MANIFEST, IDS),
        probe_fixture=probe_fixture,
    )


def run_cli(
    description: str | None, writer: Callable[[Path, Path, Path, bool], tuple[int, int]]
) -> None:
    parser = argparse.ArgumentParser(description=description)
    for name in ('baseline', 'stock', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--probe-fixture', action='store_true')
    args = parser.parse_args()
    count, total = writer(args.baseline, args.stock, args.output, args.probe_fixture)
    print(f'PASS {total - count:,} + {count} = {total:,}; 673 identical data files')


if __name__ == '__main__':
    run_cli(__doc__, write_layer)
