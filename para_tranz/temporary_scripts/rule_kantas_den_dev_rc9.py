"""Migrate six old Kanta's Den DEV fields to the RC9 submenu, preserving controls."""

import argparse
import csv
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from typing import cast

from ..utils.mapping import CsvMapItem
from .migrate_data_batch import csv_sites, normalize, splice
from .rule_body_display_overlay_rc9 import verify_readback, write_json
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows, read_ledger
from .rule_body_greetings_rc9 import require
from .rule_data_guards import check_options, check_script_display
from .rule_options_first_batch import RULES, read_rules_file, rule_csv_token, rule_rows

WITNESS = Path(__file__).with_suffix('.json')
MOVED = {
    ('kdDevSetKilledLoke1', 'options'): ('DEVkantasDenOptsD', 'options'),
    ('kdDevSetBluffedKanta1', 'options'): ('DEVkantasDenOptsE', 'options'),
    ('kdDevSetHadKantaProtection', 'options'): ('DEVkantasDenOptsF', 'options'),
    ('kdDevToggleKantaProtection', 'options'): ('DEVkantasDenOptsG', 'options'),
    ('kdDevToggleKantaProtectionOn', 'script'): ('DEVkantasDenSelGb', 'script'),
    ('kdDevToggleKantaProtectionOff', 'script'): ('DEVkantasDenSelG', 'script'),
}
OLD_REF = re.compile(r'\bkdDev\w*', re.IGNORECASE)
NEW_REF = re.compile(r'\bDEV_?kantasDen\w*', re.IGNORECASE)
CONTROLS = ('id', 'trigger', 'conditions', 'script', 'options')


@dataclass(frozen=True)
class Move:
    old: str
    new: str
    field: str
    rc8_translation: str
    target_translation: str

    def key(self, rid: str) -> str:
        return f'rules.csv#{rid}${self.field}'


def read_witness() -> tuple[list[Move], Rows, Rows]:
    data = json.loads(WITNESS.read_text(encoding='utf-8'))
    moves = [Move(**item) for item in data['moves']]
    require(
        len(moves) == len(MOVED)
        and {(m.old, m.field): (m.new, m.field) for m in moves} == MOVED,
        'Kanta DEV 逐键映射漂移',
    )
    old, new = cast('Rows', data['rc8_routes']), cast('Rows', data['rc9_routes'])
    require(len(old) == 9 and len(new) == 19, 'Kanta DEV 路由见证漂移')
    return moves, old, new


def closure(rows: Rows, pattern: re.Pattern[str]) -> Rows:
    return {
        rid: {f: text for f, text in row.items() if f != 'id'}
        for rid, row in rows.items()
        if any(pattern.search(row[f]) for f in CONTROLS)
    }


def check_closure(
    rows: Rows, pattern: re.Pattern[str], expected: Rows, label: str
) -> None:
    actual = closure(rows, pattern)
    require(
        actual == expected and list(actual) == list(expected),
        f'{label}：Kanta DEV 路由漂移',
    )


def patch_rules(
    stock: str, baseline: str, old_raw: str, donor_raw: str, receipts: set[str]
) -> tuple[str, list[Move]]:
    moves, old_routes, new_routes = read_witness()
    upstream, current, old, donor = map(
        rule_rows, (stock, baseline, old_raw, donor_raw)
    )
    check_closure(old, OLD_REF, old_routes, 'RC8')
    for label, rows in (('RC9 原版', upstream), ('RC9 输入层', current)):
        require(not closure(rows, OLD_REF), f'{label}：旧 DEV 路由未完全迁离')
        check_closure(rows, NEW_REF, new_routes, label)
    require(list(upstream) == list(current), 'RC9 规则 ID、顺序或数量漂移')
    locations = csv_sites(
        baseline, RULES, CsvMapItem('csv', RULES, 'id', ['options', 'script'])
    )
    edits = []
    expected = {m.new: current[m.new].copy() for m in moves}
    for move in moves:
        key = move.key(move.new)
        old_row = old[move.old]
        new_row = upstream[move.new]
        field = move.field
        original, approved = new_row[field], move.target_translation
        require(
            donor[move.old] == old_row | {field: move.rc8_translation}
            and old_row[field] != move.rc8_translation,
            f'{move.old}：旧译或旧控制流漂移',
        )
        check_display = check_options if field == 'options' else check_script_display
        require(
            approved != original and check_display(original, approved) is None,
            f'{key}：必须仅改 RC9 显示参数',
        )
        require(
            key not in receipts
            and move.key(move.old) not in receipts
            and key in locations,
            f'{key}：已存在回执或缺少新字段',
        )
        site = locations[key]
        require(normalize(site.value) == original, f'{key}：物理 CSV 原文漂移')
        token = baseline[site.start : site.end]
        edits.append((site, rule_csv_token(token, site.value, approved)))
        expected[move.new][field] = approved
    result = splice(baseline, edits)
    after = rule_rows(result)
    require(
        list(after) == list(current)
        and all(row == expected.get(rid, current[rid]) for rid, row in after.items()),
        '写入改变了已批准字段以外的规则或顺序',
    )
    return result, moves


def prepare_layer(baseline: Path, stock: Path, stage: Path) -> tuple[list[Move], int]:
    tree = baseline / 'overlay'
    files = files_in(tree)
    prior = read_ledger(baseline, files, set())
    require(len(prior) >= 13984, '输入须为通过对账的 13,984 或后续兼容层')
    rules_before = read_rules_file(tree / RULES)
    patched, moves = patch_rules(
        read_rules_file(stock),
        rules_before,
        read_rules_file(ROOT / 'original' / RULES),
        read_rules_file(ROOT / 'localization' / RULES),
        {key for kind, path, key, _ in prior if (kind, path) == ('csv', RULES)},
    )
    target = stage / 'overlay'
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    require(
        after.keys() == files.keys()
        and {
            rel
            for rel, path in files.items()
            if path.read_bytes() != after[rel].read_bytes()
        }
        == {RULES},
        '完整叠加层仅允许 rules.csv 改动',
    )
    added = [['csv', RULES, move.key(move.new), 'verified_write'] for move in moves]
    write_json(stage / 'result.json', added)
    write_json(stage / 'verified-mapped.json', [*prior, *added])
    return moves, len(prior)


def verify_dispatch(core: Path, baseline: Path, overlay: Path, jars: Path) -> str:
    java = core.parent / 'jre/bin/java.exe'
    names = (
        'starfarer_obf.jar',
        'starfarer.api.jar',
        'fs.common_obf.jar',
        'fs.sound_obf.jar',
    )
    reviewed = [jars / name for name in names]
    require(
        java.is_file() and all(p.is_file() for p in reviewed),
        '需要 RC9 JRE 和四个正式试写 Jar',
    )
    sources = WITNESS.parent
    with TemporaryDirectory(prefix='rc9-kanta-native-') as path:
        scratch = Path(path)
        log = scratch / 'log4j.properties'
        log.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
        subprocess.run(
            [
                'javac',
                '-J-Dfile.encoding=UTF-8',
                '-encoding',
                'UTF-8',
                '--release',
                '17',
                '-cp',
                str(core / '*'),
                '-d',
                str(scratch),
                str(sources / 'VerifyAddTextSmall.java'),
                str(sources / 'VerifyKantasDenDev.java'),
            ],
            cwd=scratch,
            check=True,
        )
        logs = []
        for mode, csv_path in (
            ('stock', core / RULES),
            ('baseline', baseline),
            ('overlay', overlay),
        ):
            inputs = scratch / mode
            (inputs / RULES).parent.mkdir(parents=True)
            shutil.copyfile(csv_path, inputs / RULES)
            active_jars = [] if mode == 'stock' else reviewed
            jar = core / names[0] if mode == 'stock' else reviewed[0]
            result = subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={log.as_uri()}',
                    f'-Djava.library.path={core / "native/windows"}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    ';'.join(map(str, [scratch, *active_jars, core / '*'])),
                    'VerifyKantasDenDev',
                    mode,
                    str(inputs),
                    str(WITNESS),
                    str(scratch),
                    str(jar),
                ],
                cwd=scratch,
                check=True,
                stdout=subprocess.PIPE,
                encoding='utf-8',
            )
            logs.append(result.stdout)
        modes = ('stock', 'baseline', 'overlay')
        a, b, c = [(scratch / f'trace-{m}.json').read_bytes() for m in modes]
        x, y, z = [(scratch / f'displays-{m}.json').read_bytes() for m in modes]
        require(a == b == c and x == y != z, 'DEV 派发控制事件或显示回归不符')
        return ''.join(logs)


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        p.resolve() for p in (baseline, stock, structured, out)
    )
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(stock == core / RULES and stock.is_file(), '须指定 RC9 原版的 rules.csv')
    require(
        out != temp
        and out.parent.is_dir()
        and out.is_relative_to(temp)
        and not out.exists()
        and not any(out.is_relative_to(p) for p in (baseline, core, ROOT, structured)),
        '输出须为仓库和输入之外的全新 TEMP 目录，父目录须存在',
    )
    with TemporaryDirectory(prefix='kanta-dev-stage-', dir=out.parent) as scratch:
        stage = Path(scratch) / 'layer'
        stage.mkdir()
        moves, prior = prepare_layer(baseline, stock, stage)
        manifest = stage / 'approved-fields.tsv'
        manifest.write_text(
            ''.join(f'{m.new}\t{m.field}\n' for m in moves),
            encoding='utf-8',
            newline='\n',
        )
        readback = verify_readback(
            core,
            baseline / 'overlay' / RULES,
            stage / 'overlay' / RULES,
            manifest,
            structured,
        )
        (stage / 'native-readback.log').write_text(
            readback, encoding='utf-8', newline='\n'
        )
        dispatch = verify_dispatch(
            core, baseline / 'overlay' / RULES, stage / 'overlay' / RULES, structured
        )
        (stage / 'native-dispatch.log').write_text(
            dispatch, encoding='utf-8', newline='\n'
        )
        stage.rename(out)
    return prior, len(moves)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        prior, added = replay(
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
    print(f'PASS {prior} + {added} = {prior + added}; exact RC9 DEV display fields')


if __name__ == '__main__':
    main()
