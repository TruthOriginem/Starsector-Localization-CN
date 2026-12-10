"""Shared only by the two fixed display approvals; publish after RC9 native readback."""

import argparse
import json
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, read_ledger
from .rule_body_greetings_rc9 import require
from .rule_options_first_batch import RULES, Approval, apply_batch, read_rules_file

HERE = Path(__file__).resolve().parent


def write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=True, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )


def verify_native(core: Path, before: Path, patched: str, ids: list[str]) -> str:
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), 'RC9 随附 JRE 缺失')
    with TemporaryDirectory(prefix='starsector-rc9-display-native-') as directory:
        scratch = Path(directory)
        after = scratch / 'rules.csv'
        after.write_bytes(patched.encode('utf-8', 'surrogateescape'))
        manifest = scratch / 'approved-rule-ids.txt'
        manifest.write_text('\n'.join(ids) + '\n', encoding='utf-8', newline='\n')
        subprocess.run(
            [
                'javac',
                '-J-Dfile.encoding=UTF-8',
                '-encoding',
                'UTF-8',
                '--release',
                '17',
                '-d',
                str(scratch),
                '-cp',
                str(core / '*'),
                str(HERE / 'VerifyAddTextSmall.java'),
                str(HERE / 'VerifyRc9DisplayBodyReadback.java'),
            ],
            cwd=scratch,
            check=True,
        )
        result = subprocess.run(
            [
                str(java),
                '-Dfile.encoding=UTF-8',
                f'-Djava.library.path={core / "native/windows"}',
                '--enable-preview',
                '-noverify',
                '-Xmx600m',
                '-cp',
                f'{scratch};{core / "*"}',
                'VerifyRc9DisplayBodyReadback',
                str(before),
                str(after),
                str(manifest),
            ],
            cwd=scratch,
            check=True,
            stdout=subprocess.PIPE,
            encoding='utf-8',
        )
    return result.stdout


def write_layer(
    baseline: Path,
    stock: Path,
    output: Path,
    approvals: list[Approval],
    guard: Callable[[str, str, set[str]], dict[str, object]],
) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    temp = Path(gettempdir()).resolve()
    core = stock.parents[2]
    require(
        output != temp
        and output.is_relative_to(temp)
        and not output.exists()
        and not any(output.is_relative_to(p) for p in (baseline, ROOT, core)),
        '输出须为输入和仓库之外的全新 TEMP 目录',
    )
    require(
        stock == core / RULES and stock.is_file(), '须指定原版核心目录内的 rules.csv'
    )
    tree = baseline / 'overlay'
    files = files_in(tree)
    prior = read_ledger(baseline, files, {a.key for a in approvals})
    keys = {r[2] for r in prior if r[0] == 'csv' and r[1] == RULES}
    before = tree / RULES
    raw_stock, raw_before = map(read_rules_file, (stock, before))
    evidence = guard(raw_stock, raw_before, keys)
    patched, changes, already = apply_batch(
        raw_before, raw_stock, approvals, column='text'
    )
    require(not already and len(changes) == len(approvals), '并非全新的精确正文写入')
    native_log = verify_native(core, before, patched, [a.rule_id for a in approvals])
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    (target / RULES).write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    require(
        files.keys() == after.keys()
        and {k for k, p in files.items() if p.read_bytes() != after[k].read_bytes()}
        == {RULES},
        '输出文件集改变，或有非 rules.csv 字节差异',
    )
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    for name, obj in (
        ('result', delta),
        (
            'changes',
            dict(
                baseline=str(baseline),
                stock=str(stock),
                writes=[asdict(c) for c in changes],
            ),
        ),
        ('verified-mapped', prior + delta),
    ):
        write_json(output / (name + '.json'), obj)
    # Auxiliary arguments for the already reviewed, optional semantic probes.
    for name, payload in evidence.items():
        path = output / name
        if isinstance(payload, str):
            path.write_text(payload, encoding='utf-8', newline='\n')
        else:
            write_json(path, payload)
    (output / 'native-readback.log').write_text(native_log, encoding='utf-8')
    print(native_log.strip())
    return len(changes), len(prior) + len(changes)


def run_cli(
    description: str | None, writer: Callable[[Path, Path, Path], tuple[int, int]]
) -> None:
    parser = argparse.ArgumentParser(description=description)
    for name in ('baseline', 'stock', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    count, total = writer(args.baseline, args.stock, args.output)
    print(f'PASS {total - count:,} + {count} = {total:,}; 673 identical data files')
