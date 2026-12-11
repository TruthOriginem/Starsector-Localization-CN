"""Relocate Arroyo's three follow-up options to both RC9 routes."""

import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from typing import cast

from ..utils.mapping import CsvMapItem
from .migrate_data_batch import csv_sites, normalize, splice
from .rule_body_display_overlay_rc9 import (
    verify_display_dispatch,
    verify_readback,
    write_json,
)
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, read_ledger
from .rule_body_greetings_rc9 import require
from .rule_data_guards import check_options
from .rule_options_first_batch import RULES, read_rules_file, rule_csv_token, rule_rows

OLD = 'ArroyoAskAboutZGR4'
TARGETS = ('ArroyoAskAboutZGR4found', 'ArroyoAskAboutZGR4noOMKI')
ALT = 'ArroyoAskAboutZGR4b'
WITNESS = Path(__file__).with_suffix('.json')


def option_key(rule: str) -> str:
    return f'rules.csv#{rule}$options'


def patch_rules(stock: str, physical: str, old_raw: str, donor_raw: str) -> str:
    witness = json.loads(WITNESS.read_text(encoding='utf-8'))
    upstream, base, old, donor = map(rule_rows, (stock, physical, old_raw, donor_raw))
    route = cast('Rows', witness['rc9_rows'])
    require(
        len(upstream) == 10627
        and list(upstream) == list(base)
        and OLD not in upstream
        and all(old.get(r) == row for r, row in witness['rc8_rows'].items())
        and all(upstream.get(r) == row for r, row in route.items()),
        'RC8／RC9 路由、顺序或规则数量漂移',
    )
    require(
        witness['source'] == ['csv', RULES, option_key(OLD)]
        and witness['targets'] == [['csv', RULES, option_key(r)] for r in TARGETS],
        'Arroyo 迁位见证漂移',
    )
    for trigger, ids in witness['buckets'].items():
        require(
            [r for r, row in upstream.items() if row['trigger'] == trigger] == ids
            and [r for r, row in base.items() if row['trigger'] == trigger] == ids,
            f'{trigger}：完整触发桶成员或顺序漂移',
        )
    controls = ('id', 'trigger', 'conditions', 'script')
    require(
        all(all(base[r][f] == row[f] for f in controls) for r, row in route.items()),
        'Arroyo 基底路由控制漂移',
    )
    en, zh = old[OLD]['options'], donor[OLD]['options']
    require(
        en == witness['upstream']
        and zh == witness['candidate']
        and not check_options(en, zh)
        and witness['source_alignment']
        == {
            r: {'old_english': old[r]['options'], 'old_chinese': donor[r]['options']}
            for r in (OLD, ALT)
        },
        'Arroyo 旧译选项或 ID 序列漂移',
    )
    require(
        all(
            tuple(
                r for r, row in upstream.items() if line in row['options'].splitlines()
            )
            == TARGETS
            for line in en.splitlines()
        ),
        '同文选项发布者漂移',
    )
    require(
        all(
            upstream[r]['text'] == witness['bodies'][r]['stock']
            and base[r]['text']
            == witness['bodies'][r]['baseline']
            == witness['bodies'][r]['overlay']
            and upstream[r]['options'] == witness['captions'][r]['stock']
            and base[r]['options'] == witness['captions'][r]['baseline']
            and (zh if r in TARGETS else base[r]['options'])
            == witness['captions'][r]['overlay']
            for r in (*TARGETS, ALT)
        )
        and base[ALT]['options'] == donor[ALT]['options'],
        'Arroyo 正文或菜单对照漂移',
    )
    sites = csv_sites(physical, RULES, CsvMapItem('csv', RULES, 'id', ['options']))
    edits = []
    for rule in TARGETS:
        k = option_key(rule)
        site = sites[k]
        require(normalize(site.value) == en, f'{k}：目标已写或锚点漂移')
        edits.append(
            (site, rule_csv_token(physical[site.start : site.end], site.value, zh))
        )
    patched = splice(physical, edits)
    after = rule_rows(patched)
    require(
        list(after) == list(base)
        and all(
            after[r] == (row | {'options': zh} if r in TARGETS else row)
            for r, row in base.items()
        ),
        'Arroyo 试写改变非批准单元格',
    )
    return patched


def replay(baseline: Path, stock: Path, jars: Path, out: Path) -> tuple[int, int]:
    from .audit_rc9_data_dispositions import verify_rule_receipts

    baseline, stock, jars, out = (p.resolve() for p in (baseline, stock, jars, out))
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版 rules.csv')
    require(
        out != temp
        and out.is_relative_to(temp)
        and out.parent.is_dir()
        and not out.exists()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, jars)),
        '输出须为仓库和输入之外的全新 TEMP 目录，父目录须存在',
    )
    tree = baseline / 'overlay'
    files = files_in(tree)
    prior = read_ledger(baseline, files, {option_key(r) for r in (OLD, *TARGETS)})
    source, physical = read_rules_file(stock), read_rules_file(tree / RULES)
    stock_rows = rule_rows(source)
    indexed = {(k, p, r) for k, p, r, _ in prior}
    predecessor = {('csv', RULES, f'rules.csv#{r}$text') for r in (*TARGETS, ALT)} | {
        ('csv', RULES, option_key(ALT))
    }
    require(predecessor <= indexed, '缺 Arroyo 正文及佣兵菜单的前置回执')
    verify_rule_receipts(stock_rows, rule_rows(physical), indexed)
    patched = patch_rules(
        source,
        physical,
        read_rules_file(ROOT / 'original' / RULES),
        read_rules_file(ROOT / 'localization' / RULES),
    )
    added = [['csv', RULES, option_key(r), 'verified_write'] for r in TARGETS]
    verify_rule_receipts(
        stock_rows, rule_rows(patched), indexed | {(k, p, r) for k, p, r, _ in added}
    )
    with TemporaryDirectory(prefix='arroyo-options-stage-', dir=out.parent) as tmp:
        stage = Path(tmp) / 'layer'
        overlay = stage / 'overlay'
        shutil.copytree(tree, overlay)
        (overlay / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
        after = files_in(overlay)
        require(
            files.keys() == after.keys()
            and {k for k in files if files[k].read_bytes() != after[k].read_bytes()}
            == {RULES},
            '完整隔离层只允许 rules.csv 变化',
        )
        fields = stage / 'approved-fields.tsv'
        fields.write_text(
            ''.join(f'{r}\toptions\n' for r in TARGETS), encoding='utf-8', newline='\n'
        )
        readback = verify_readback(core, tree / RULES, overlay / RULES, fields, jars)
        trace = verify_display_dispatch(
            core,
            tree / RULES,
            overlay / RULES,
            jars,
            WITNESS,
            'VerifyArroyoZgrOptions',
            same_stock_and_baseline_displays=False,
        )
        (stage / 'native-readback.log').write_text(
            readback, encoding='utf-8', newline='\n'
        )
        (stage / 'native-dispatch.log').write_text(
            trace, encoding='utf-8', newline='\n'
        )
        write_json(stage / 'result.json', added)
        write_json(stage / 'verified-mapped.json', [*prior, *added])
        stage.rename(out)
    return len(prior), len(added)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        before, count = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (
        OSError,
        ValueError,
        IndexError,
        KeyError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(f'PASS {before} + {count} = {before + count}; both Arroyo follow-up menus')


if __name__ == '__main__':
    main()
