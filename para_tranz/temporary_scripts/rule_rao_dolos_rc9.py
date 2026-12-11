"""Relocate the seven RC8 Rao/Dolos captions to RC9's two-stage menu."""

import argparse
import csv
import json
import shutil
import subprocess
from dataclasses import dataclass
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

WITNESS = Path(__file__).with_suffix('.json')
MOVED = {
    **{f'RaoAskDiktatDolosOpts{k}': f'RaoAskDolosOpts{k}' for k in 'ABCDEF'},
    'RaoAskDiktatDolosOptsEsel': 'RaoAskDolosOptsEsel1',
}
CONTROLS = ('id', 'trigger', 'conditions', 'script')


@dataclass(frozen=True)
class Move:
    old: str
    new: str
    old_id: str
    new_id: str
    english: str
    chinese: str


def option_key(row: str) -> str:
    return f'rules.csv#{row}$options'


def patch_rules(
    stock: str, baseline: str, old_raw: str, donor_raw: str, receipts: set[str]
) -> tuple[str, list[Move]]:
    witness = json.loads(WITNESS.read_text(encoding='utf-8'))
    moves = [Move(**item) for item in witness['moves']]
    require([(m.old, m.new) for m in moves] == list(MOVED.items()), 'Rao 迁位见证漂移')
    holds = cast('list[dict[str, str]]', witness['held'])
    require(len(holds) == 4, 'Rao 暂挂正文见证漂移')
    upstream, current, old, donor = map(
        rule_rows, (stock, baseline, old_raw, donor_raw)
    )
    require(list(upstream) == list(current), 'RC9 规则 ID、顺序或数量漂移')
    old_frozen, new_frozen = (
        cast('Rows', witness['rc8_rows']),
        cast('Rows', witness['rc9_rows']),
    )
    require(all(old.get(k) == v for k, v in old_frozen.items()), 'RC8 路由见证漂移')
    require(
        all(upstream.get(k) == v for k, v in new_frozen.items()), 'RC9 路由见证漂移'
    )
    require(
        all(
            all(current[k][f] == v[f] for f in CONTROLS) for k, v in new_frozen.items()
        ),
        'RC9 基底路由控制漂移',
    )

    def publishers(rows: Rows, trigger: str) -> list[str]:
        return [k for k, row in rows.items() if row['trigger'] == trigger]

    require(
        publishers(old, 'RaoAskDiktatDolosOpts') == [m.old for m in moves[:6]]
        and publishers(upstream, 'RaoAskDiktatDolosOpts1') == [m.new for m in moves[:6]]
        and publishers(upstream, 'RaoAskDiktatDolosOpts2')
        == publishers(new_frozen, 'RaoAskDiktatDolosOpts2')
        and len(publishers(upstream, 'RaoAskDiktatDolosOpts2')) == 7,
        'Rao 首层或次层发布者变化',
    )
    for h in holds:
        a, z = h['old'], h['new']
        require(
            old[a]['text'] == h['old_english'] != h['new_english']
            and donor[a]['text'] == h['old_chinese']
            and upstream[z]['text'] == current[z]['text'] == h['new_english']
            and not {f'rules.csv#{a}$text', f'rules.csv#{z}$text'} & receipts,
            f'{a}：人审正文漂移',
        )
    by_held = {h['old']: h['old_chinese'] for h in holds}
    loc = csv_sites(baseline, RULES, CsvMapItem('csv', RULES, 'id', ['options']))
    edits = []
    expected = {}
    for m in moves:
        k, old_key = option_key(m.new), option_key(m.old)
        require(
            m.old not in upstream
            and k not in receipts
            and old_key not in receipts
            and k in loc,
            f'{m.old}：旧 ID 仍加载、回执已存在或目标缺失',
        )
        a = m.old_id + ':' + m.english
        z = m.new_id + ':' + m.english
        zh = m.new_id + ':' + m.chinese
        old_zh = old[m.old] | {'options': m.old_id + ':' + m.chinese}
        if m.old in by_held:
            old_zh['text'] = by_held[m.old]
        require(
            old[m.old]['options'] == a and donor[m.old] == old_zh,
            f'{m.old}：RC8 旧译或非显示字段漂移',
        )
        require(
            upstream[m.new]['options'] == current[m.new]['options'] == z
            and z != zh
            and check_options(z, zh) is None,
            f'{m.new}：RC9 选项超出纯显示迁位',
        )
        require(
            sum(
                r['conditions'].splitlines().count('$option == ' + m.new_id)
                for r in upstream.values()
                if r['trigger'] == 'DialogOptionSelected'
            )
            == 1,
            f'{m.new_id}：目标选项未唯一锚定',
        )
        site = loc[k]
        require(normalize(site.value) == z, f'{m.new}：物理字段原文漂移')
        edits.append(
            (site, rule_csv_token(baseline[site.start : site.end], site.value, zh))
        )
        expected[m.new] = current[m.new] | {'options': zh}
    result = splice(baseline, edits)
    after = rule_rows(result)
    require(
        list(after) == list(current)
        and all(row == expected.get(k, current[k]) for k, row in after.items()),
        '除批准选项外的规则有变化',
    )
    return result, moves


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        p.resolve() for p in (baseline, stock, structured, out)
    )
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版 rules.csv')
    require(
        out != temp
        and out.is_relative_to(temp)
        and out.parent.is_dir()
        and not out.exists()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, structured)),
        '输出须为仓库和输入之外的全新 TEMP 目录，父目录须存在',
    )
    tree = baseline / 'overlay'
    files = files_in(tree)
    prior = read_ledger(baseline, files, set())
    require(len(prior) >= 13990, '须使用含 Kanta DEV 迁位的已核对隔离层')
    patched, moves = patch_rules(
        read_rules_file(stock),
        read_rules_file(tree / RULES),
        read_rules_file(ROOT / 'original' / RULES),
        read_rules_file(ROOT / 'localization' / RULES),
        {key for kind, path, key, _ in prior if (kind, path) == ('csv', RULES)},
    )
    with TemporaryDirectory(prefix='rao-dolos-stage-', dir=out.parent) as temp_stage:
        stage = Path(temp_stage) / 'layer'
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
        added = [['csv', RULES, option_key(m.new), 'verified_write'] for m in moves]
        write_json(stage / 'result.json', added)
        write_json(stage / 'verified-mapped.json', [*prior, *added])
        fields = stage / 'approved-fields.tsv'
        fields.write_text(
            ''.join(f'{m.new}\toptions\n' for m in moves),
            encoding='utf-8',
            newline='\n',
        )
        readback = verify_readback(
            core, tree / RULES, overlay / RULES, fields, structured
        )
        (stage / 'native-readback.log').write_text(
            readback, encoding='utf-8', newline='\n'
        )
        trace = verify_display_dispatch(
            core, tree / RULES, overlay / RULES, structured, WITNESS, 'VerifyRaoDolos'
        )
        (stage / 'native-dispatch.log').write_text(
            trace, encoding='utf-8', newline='\n'
        )
        stage.rename(out)
    return len(prior), len(moves)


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
    print(f'PASS {before} + {count} = {before + count}; exact Rao/Dolos menu captions')


if __name__ == '__main__':
    main()
