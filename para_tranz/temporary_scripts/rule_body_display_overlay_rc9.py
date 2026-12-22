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


def verify_readback(
    core: Path,
    before: Path,
    after: Path,
    manifest: Path,
    structured_jars: Path | None = None,
) -> str:
    core, before, after, manifest = (
        p.resolve() for p in (core, before, after, manifest)
    )
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), 'RC9 随附 JRE 缺失')
    jars = []
    if structured_jars is not None:
        jars = [
            structured_jars.resolve() / name
            for name in (
                'starfarer_obf.jar',
                'starfarer.api.jar',
                'fs.common_obf.jar',
                'fs.sound_obf.jar',
            )
        ]
        require(all(p.is_file() for p in jars), '重建目录须包含四个 RC9 Jar')
    with TemporaryDirectory(prefix='starsector-rc9-display-native-') as directory:
        scratch = Path(directory)
        logging = scratch / 'readback-log4j.properties'
        logging.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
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
                f'-Dlog4j.configuration={logging.as_uri()}',
                f'-Djava.library.path={core / "native/windows"}',
                '--enable-preview',
                '-noverify',
                '-Xmx600m',
                '-cp',
                ';'.join(map(str, [scratch, *jars, core / '*'])),
                'VerifyRc9DisplayBodyReadback',
                str(before),
                str(after),
                str(manifest),
                *([str(jars[0]), str(scratch)] if jars else []),
            ],
            cwd=scratch,
            check=True,
            stdout=subprocess.PIPE,
            encoding='utf-8',
        )
    return result.stdout


def verify_display_dispatch(
    core: Path,
    baseline: Path,
    overlay: Path,
    jars: Path,
    witness: Path,
    probe: str,
    *,
    same_stock_and_baseline_displays: bool = True,
) -> str:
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
    sources = witness.parent
    with TemporaryDirectory(prefix='rc9-display-dispatch-') as path:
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
                str(sources / f'{probe}.java'),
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
                    probe,
                    mode,
                    str(inputs),
                    str(witness),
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
        require(a == b == c and y != z, '原生派发控制事件或显示回归不符')
        if same_stock_and_baseline_displays:
            require(x == y, '原版与基底的正文或标签不同')
        return ''.join(logs)


def verify_native(
    core: Path,
    before: Path,
    patched: str,
    ids: list[str],
    structured_jars: Path | None = None,
) -> str:
    with TemporaryDirectory(prefix='starsector-rc9-display-input-') as directory:
        scratch = Path(directory)
        after = scratch / 'rules.csv'
        after.write_bytes(patched.encode('utf-8', 'surrogateescape'))
        manifest = scratch / 'approved-rule-ids.txt'
        manifest.write_text('\n'.join(ids) + '\n', encoding='utf-8', newline='\n')
        return verify_readback(core, before, after, manifest, structured_jars)


def write_layer(
    baseline: Path,
    stock: Path,
    output: Path,
    approvals: list[Approval],
    guard: Callable[[str, str, set[str]], dict[str, object]],
    *,
    structured_jars: Path | None = None,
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
    native_log = verify_native(
        core, before, patched, [a.rule_id for a in approvals], structured_jars
    )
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='逐字段验证 RC9 战役规则层与批准的正文差异。'
    )
    for name in ('core', 'before', 'after', 'manifest'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--structured-jars', type=Path)
    args = parser.parse_args()
    print(
        verify_readback(
            args.core, args.before, args.after, args.manifest, args.structured_jars
        ),
        end='',
    )
