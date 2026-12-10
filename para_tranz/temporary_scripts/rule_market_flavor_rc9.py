"""Replay the RC8 flavor paragraphs in RC9's trade-panel dispatch bucket."""

import argparse
import csv
import json
import re
import shutil
from collections import Counter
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

TRIGGER = 'TradePanelFlavorText'
MANIFEST = Path(__file__).with_name('rule_market_flavor_rc9.json')
DISPLAY = re.compile(
    r'(?P<command>[ \t]*AddText[ \t]+")(?P<label>[^"\\\r\n]+)'
    r'(?P<color>"[ \t]+(?:marketFlavorTextColor|textGrayColor)[ \t]*)'
)
HELD = frozenset(
    {
        'flavorTextMarketDiktatHector',
        'flavorTextMarketDiktatAchilles',
        'flavorTextMarketDiktatVolturnHector',
        'flavorTextMarketDiktatVolturnAchilles',
    }
)


def display_lines(before: str, after: str) -> int:
    left, right = before.split('\n'), after.split('\n')
    require(len(left) == len(right), 'AddText 脚本行数变化')
    count = 0
    for src, dst in zip(left, right, strict=True):
        if src == dst and not src.strip():
            continue
        a, b = DISPLAY.fullmatch(src), DISPLAY.fullmatch(dst)
        require(a is not None and b is not None, '仅允许字面 AddText 和原版颜色')
        assert a is not None and b is not None
        require(
            (a['command'], a['color']) == (b['command'], b['color']),
            'AddText 的命令、缩进或颜色变化',
        )
        label, translation = a['label'], b['label']
        require(
            bool(label.strip() and translation.strip())
            and '$' not in label + translation
            and not check_display_markup(label, translation),
            'AddText 含空白、变量或未批准格式控制符',
        )
        count += label != translation
    return count


def verify_bucket(
    rows: dict[str, dict[str, str]],
    witness: dict[str, list[str | None]],
    *,
    allow_translated: bool,
) -> None:
    require(
        [rid for rid, row in rows.items() if row['trigger'] == TRIGGER]
        == list(witness),
        '市场说明派发桶成员或顺序变化',
    )
    for rid, (conditions, source, approved) in witness.items():
        row = rows[rid]
        require(
            not (row['text'] or row['options'] or row['notes'])
            and row['conditions'] == conditions
            and (
                row['script'] == source
                or (allow_translated and row['script'] == approved)
            ),
            f'{rid}：派发条件、正文、选项或完整脚本不符',
        )


def replay(
    old: Path, localized: Path, stock: Path, layer: Path, output: Path
) -> tuple[int, int, int]:
    old, localized, stock, layer, output = (
        p.resolve() for p in (old, localized, stock, layer, output)
    )
    require(
        output.is_relative_to(Path(gettempdir()).resolve())
        and not output.exists()
        and not any(
            output.is_relative_to(p) for p in (layer, stock.parent, old, localized)
        ),
        '输出须是尚不存在的独立 TEMP 目录',
    )
    witness = json.loads(MANIFEST.read_text(encoding='utf-8'))
    require(
        len(witness) == 27 and {k for k, v in witness.items() if v[2] is None} == HELD,
        '市场说明完整派发桶或 RC9 新分支清单不符',
    )
    tree = layer / 'overlay'
    stock_text, base_text = map(read_rules_file, (stock, tree / RULES))
    original, old_zh = (rule_rows(read_rules_file(p / RULES)) for p in (old, localized))
    stock_rows, base_rows = map(rule_rows, (stock_text, base_text))
    verify_bucket(stock_rows, witness, allow_translated=False)
    verify_bucket(base_rows, witness, allow_translated=True)
    ledger, _ = read_base(layer, expected_counts=None)
    receipts = {(kind, path, key) for kind, path, key, _ in ledger}
    verify_rule_receipts(stock_rows, base_rows, receipts)
    item = CsvMapItem('csv', RULES, 'id', ['script'])
    sites = csv_sites(base_text, RULES, item)
    edits, new, expected = [], [], {}
    total = 0
    colors: Counter[str] = Counter()
    for rid, (_, source, approved) in witness.items():
        if approved is None:
            continue
        require(
            original[rid] == stock_rows[rid]
            and {**original[rid], 'script': approved} == old_zh[rid],
            f'{rid}：RC8 原文／译文与审批证据不符',
        )
        changed = display_lines(source, approved)
        require(changed > 0, f'{rid}：没有显示内容变化')
        total += changed
        for line in approved.splitlines():
            if line.strip():
                colors[line.rsplit(maxsplit=1)[-1]] += 1
        key = rule_key(rid, 'script')
        site = sites[key[2]]
        require(
            normalize(site.value) == base_rows[rid]['script'], f'{rid}：脚本落点漂移'
        )
        if base_rows[rid]['script'] == approved:
            require(key in receipts, f'{rid}：已有译文缺回执')
            continue
        require(key not in receipts, f'{rid}：原文与已有回执冲突')
        token = base_text[site.start : site.end]
        edits.append((site, rule_csv_token(token, site.value, approved)))
        new.append([*key, 'verified_write'])
        expected[rid] = approved
    require(
        total == 30 and colors == {'marketFlavorTextColor': 28, 'textGrayColor': 2},
        '市场说明台账的段落或配色数量变化',
    )
    patched = verify_overlay(base_text, edits, expected)
    verify_rule_receipts(
        stock_rows,
        rule_rows(patched),
        receipts | {(kind, path, key) for kind, path, key, _ in new},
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
    return len(new), total, len(ledger) + len(new)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'localization', 'stock', 'baseline', 'output'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    try:
        written, paragraphs, total = replay(
            args.original, args.localization, args.stock, args.baseline, args.output
        )
    except (OSError, ValueError, csv.Error, KeyError) as exc:
        parser.error(str(exc))
    print(f'新增 {written} 个脚本字段；核对 {paragraphs} 段；完整台账 {total:,} 条。')


if __name__ == '__main__':
    main()
