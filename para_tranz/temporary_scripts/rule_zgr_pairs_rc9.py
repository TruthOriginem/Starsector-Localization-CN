"""Build an isolated RC9 ZGR layer with both reviewed text/highlight pairs."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.utils.mapping import CsvMapItem

from . import rule_body_arroyo_zgr_rc9 as guard
from .migrate_data_batch import csv_sites, normalize, splice
from .migrate_nonrule_followup import read_base
from .rule_body_display_overlay_rc9 import verify_readback, write_json
from .rule_options_first_batch import read_rules_file, rule_csv_token


def build(baseline: Path, stock: Path, reviewed: Path, output: Path) -> None:
    baseline, stock, reviewed, output = map(
        Path.resolve, (baseline, stock, reviewed, output)
    )
    core = stock.parents[2]
    guard.require(
        stock == core / guard.RULES
        and stock.is_file()
        and output.is_relative_to(Path(gettempdir()).resolve())
        and output != Path(gettempdir()).resolve()
        and not output.exists()
        and not any(
            output.is_relative_to(p) for p in (baseline, guard.ROOT, core, reviewed)
        ),
        '须提供原版规则及输入目录之外的新 TEMP 输出',
    )
    files = {
        p.relative_to(baseline / 'overlay')
        for p in (baseline / 'overlay').rglob('*')
        if p.is_file()
    }
    guard.require(len(files) == 674, '输入文件数不符')
    firstpass = baseline / 'changes.json'
    guard.require(firstpass.is_file(), '缺少首遍历史见证')
    ledger, _ = read_base(baseline, expected_counts=None)
    keys = {r[2] for r in ledger if r[0] == 'csv' and r[1] == guard.RULES}
    raw_stock = read_rules_file(stock)
    raw = read_rules_file(baseline / 'overlay' / guard.RULES)
    original, current = map(guard.rule_rows, (raw_stock, raw))
    old, donor = (
        guard.read(guard.ROOT / p / guard.RULES) for p in ('game data', 'localization')
    )
    witness = json.loads(guard.ROUTES.read_text(encoding='utf-8'))
    guard.validate(original, current, witness, keys, donor[guard.NORMAL]['text'])
    pairs = guard.pair_data()
    edits = []
    delta = []
    for rid, fields in pairs.items():
        for field, payload in fields.items():
            k = guard.key(rid, field)
            guard.require(
                k not in keys
                and original[rid][field]
                == current[rid][field]
                == old[rid][field]
                == payload['source']
                and donor[rid][field] == payload['translation'],
                '源、译文或回执不符 ' + k,
            )
            site = csv_sites(
                raw, guard.RULES, CsvMapItem('csv', guard.RULES, 'id', [field])
            )[k]
            guard.require(
                normalize(site.value) == payload['source'], '原始字段不符 ' + k
            )
            edits.append(
                (
                    site,
                    rule_csv_token(
                        raw[site.start : site.end], site.value, payload['translation']
                    ),
                )
            )
            delta.append(['csv', guard.RULES, k, 'verified_write'])
    guard.require(len(delta) == 4, '写入范围不符')
    patched = splice(raw, edits)
    after = guard.rule_rows(patched)
    guard.validate(
        original,
        after,
        witness,
        keys | {r[2] for r in delta},
        donor[guard.NORMAL]['text'],
    )
    changed = {
        (rid, f)
        for rid in current
        for f in current[rid]
        if current[rid][f] != after[rid][f]
    }
    guard.require(
        changed == {(rid, field) for rid, fields in pairs.items() for field in fields},
        '规则差异不符',
    )
    with TemporaryDirectory(prefix='rc9-zgr-readback-') as tmp:
        scratch = Path(tmp)
        patched_path = scratch / 'rules.csv'
        patched_path.write_bytes(patched.encode('utf-8', 'surrogateescape'))
        manifest = scratch / 'fields.tsv'
        manifest.write_text(
            ''.join(f'{rid}\t{field}\n' for rid, field in sorted(changed)),
            encoding='utf-8',
        )
        native = verify_readback(
            core, baseline / 'overlay' / guard.RULES, patched_path, manifest, reviewed
        )
    output.mkdir(parents=True)
    shutil.copytree(baseline / 'overlay', output / 'overlay')
    (output / 'overlay' / guard.RULES).write_bytes(
        patched.encode('utf-8', 'surrogateescape')
    )
    shutil.copyfile(firstpass, output / 'changes.json')
    write_json(output / 'verified-mapped.json', ledger + delta)
    write_json(output / 'result.json', delta)
    (output / 'native-readback.log').write_text(native, encoding='utf-8')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'reviewed', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    build(args.baseline, args.stock, args.reviewed, args.output)
    print(f'PASS isolated ZGR pairs: {args.output}')


if __name__ == '__main__':
    main()
