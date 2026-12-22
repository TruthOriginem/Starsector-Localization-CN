"""Replay reviewed RC8 rule paragraphs without changing other RC9 fields."""

import argparse
import base64
import csv
import json
import re
import shutil
from collections.abc import Callable, Iterable
from pathlib import Path
from tempfile import gettempdir

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    rule_key,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, csv_sites, normalize
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base, require
from para_tranz.temporary_scripts.rule_data_guards import (
    check_display_markup,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    read_rules_file,
    rule_csv_token,
)
from para_tranz.temporary_scripts.rule_options_same_source import files_in
from para_tranz.temporary_scripts.rule_tooltip_batch import verify_overlay
from para_tranz.utils.mapping import CsvMapItem

MANIFEST = Path(__file__).with_name('rule_literal_paragraphs_rc9.tsv')
DISPLAY = re.compile(
    r'(?P<lead>[ \t]*(?:AddText|AddTextSmall)[ \t]+")'
    r'(?P<label>(?:[^"\\\x00-\x1f\ud800-\udfff]|\\["n])+)'  # RC9 rule escapes
    r'(?P<tail>"(?:[ \t]+highlight)?[ \t]*)'
)
PASS_THROUGH = re.compile(
    r'[ \t]*(?:ShowDefaultVisual|PrintDescription[ \t]+\d+|FireAll[ \t]+\w+)[ \t]*'
)
ESCAPE = re.compile(r'\\["n]')
type Row = dict[str, str]

type CommandReview = Callable[[str, str], Iterable[tuple[str, ...]]]
type SourceReview = Callable[[Row, Row, Row], bool]

INDENT = re.compile(r'^[ \t]*(?:[-*] +)?')


def commands(before: str, after: str) -> list[tuple[str, str, str]]:
    left, right = before.split('\n'), after.split('\n')
    require(len(left) == len(right), '脚本行数变化')
    result = []
    for old, new in zip(left, right, strict=True):
        if old == new and (not old.strip() or PASS_THROUGH.fullmatch(old)):
            continue
        a, b = DISPLAY.fullmatch(old), DISPLAY.fullmatch(new)
        require(a is not None and b is not None, '含未批准的命令或字面量')
        assert a is not None and b is not None
        require((a['lead'], a['tail']) == (b['lead'], b['tail']), '显示命令或配色变化')
        labels = (a['label'], b['label'])
        require(
            all(
                label.strip()
                and not check_display_markup('', ESCAPE.sub('', label))
                and '\\nOR\\n' not in label
                for label in labels
            )
            and ESCAPE.findall(labels[0]) == ESCAPE.findall(labels[1]),
            '变量、控制标记、转义或非单一正文',
        )
        # Preserve indentation and bullets of each escaped display line.
        require(
            [INDENT.findall(v) for v in labels[0].split(r'\n')]
            == [INDENT.findall(v) for v in labels[1].split(r'\n')],
            '正文缩进或项目符号变化',
        )
        if old != new:
            label = ESCAPE.sub(
                lambda part: '\n' if part[0] == r'\n' else '"', labels[1]
            )
            result.append((old, new, label))
    require(bool(result), '没有已核对的显示变化')
    return result


def same_source(before: Row, after: Row, _: Row) -> bool:
    return before == after


def replay(
    old: Path,
    localized: Path,
    stock: Path,
    layer: Path,
    output: Path,
    *,
    manifest_path: Path = MANIFEST,
    review: CommandReview = commands,
    review_source: SourceReview = same_source,
) -> int:
    old, localized, stock, layer, output = (
        p.resolve() for p in (old, localized, stock, layer, output)
    )
    require(
        output.is_relative_to(Path(gettempdir()).resolve())
        and output != Path(gettempdir()).resolve()
        and not output.exists()
        and not any(
            output.is_relative_to(p) for p in (layer, stock.parent, old, localized)
        ),
        '输出须是尚不存在的独立 TEMP 目录',
    )
    with manifest_path.open(encoding='utf-8', newline='') as file:
        manifest = list(csv.DictReader(file, delimiter='\t'))
    ids = {row['id'] for row in manifest}
    require(len(ids) == len(manifest) > 0, '批准清单为空或有重复 ID')
    tree = layer / 'overlay'
    stock_text, base_text = map(read_rules_file, (stock, tree / RULES))
    original, translated = (
        rule_rows(read_rules_file(p / RULES)) for p in (old, localized)
    )
    stock_rows, base_rows = map(rule_rows, (stock_text, base_text))
    ledger, _ = read_base(layer, expected_counts=None)
    receipts = {(kind, path, key) for kind, path, key, _ in ledger}
    verify_rule_receipts(stock_rows, base_rows, receipts)
    sites = csv_sites(base_text, RULES, CsvMapItem('csv', RULES, 'id', ['script']))
    edits, new, expected, witness = [], [], {}, []
    for row in manifest:
        rid = row['id']
        source, approval = stock_rows[rid], translated[rid]['script']
        require(
            source['trigger'] == row['trigger']
            and review_source(original[rid], source, row),
            f'{rid}：原始行或派发触发器变化',
        )
        revisions = list(review(source['script'], approval))
        require(len(revisions) == int(row['paragraphs']), f'{rid}：显示命令数量变化')
        witness.extend((rid, *change) for change in revisions)
        key = rule_key(rid, 'script')
        field = base_rows[rid]['script']
        site = sites[key[2]]
        require(normalize(site.value) == field, f'{rid}：脚本落点漂移')
        if field == approval:
            require(key in receipts, f'{rid}：已有译文缺回执')
            continue
        require(
            field == source['script'] and key not in receipts, f'{rid}：脚本与回执冲突'
        )
        token = base_text[site.start : site.end]
        edits.append((site, rule_csv_token(token, site.value, approval)))
        new.append([*key, 'verified_write'])
        expected[rid] = approval
    patched = verify_overlay(base_text, edits, expected)
    verify_rule_receipts(
        stock_rows, rule_rows(patched), receipts | {tuple(row[:3]) for row in new}
    )
    result = output / 'overlay'
    shutil.copytree(tree, result)
    (result / RULES).write_bytes(patched.encode('utf-8', errors='surrogateescape'))
    paths = files_in(tree)
    require(
        paths == files_in(result)
        and {p for p in paths if (tree / p).read_bytes() != (result / p).read_bytes()}
        == ({RULES} if new else set()),
        '完整合并层有未批准的文件变化',
    )
    for name, value in (('result.json', new), ('verified-mapped.json', ledger + new)):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
    (output / 'display-commands.tsv').write_text(
        ''.join(
            '\t'.join(
                base64.b64encode(val.encode('utf-8')).decode('ascii') for val in row
            )
            + '\n'
            for row in witness
        ),
        encoding='utf-8',
    )
    return len(new)


def main(
    *,
    description: str | None = __doc__,
    manifest_path: Path = MANIFEST,
    review: CommandReview = commands,
    review_source: SourceReview = same_source,
) -> None:
    parser = argparse.ArgumentParser(description=description)
    for name in ('original', 'localization', 'stock', 'baseline', 'output'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    try:
        written = replay(
            args.original,
            args.localization,
            args.stock,
            args.baseline,
            args.output,
            manifest_path=manifest_path,
            review=review,
            review_source=review_source,
        )
        print(f'新增 {written} 个脚本字段。')
    except (OSError, ValueError, csv.Error, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
