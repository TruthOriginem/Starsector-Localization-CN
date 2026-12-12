"""Run isolated replay and RC9 native combined-rules readback verification."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

from para_tranz.utils.util import configure_logging

from .audit import DEFAULT_RC8_JSON, DEFAULT_RC8_LOC, DEFAULT_RC8_ORIG, require
from .replay import replay_askonia_exact


def verify_native(
    *,
    stock: Path,
    output: Path,
    main_rules: Path | None = None,
    settings: Path | None = None,
    rc8_orig: Path = DEFAULT_RC8_ORIG,
    rc8_loc: Path = DEFAULT_RC8_LOC,
    rc8_json: Path = DEFAULT_RC8_JSON,
    reusable_json: Path | None = None,
) -> Path:
    """Replay isolated write-back into TEMP and run VerifyAskoniaExactNative."""
    stock = stock.resolve(strict=True)
    core = stock.parents[3]
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到 RC9 随附 JRE: {java}')

    output, report, _ = replay_askonia_exact(
        stock=stock,
        output=output,
        main_rules=main_rules,
        settings=settings,
        rc8_orig=rc8_orig,
        rc8_loc=rc8_loc,
        rc8_json=rc8_json,
        reusable_json=reusable_json,
    )

    return run_native(core, output, len(report.mergeable_items), len(report.hold_items))


def run_native(
    core: Path,
    output: Path,
    writes: int,
    holds: int,
    *,
    main_root: Path | None = None,
    formal: Path | None = None,
) -> Path:
    java = core.parent / 'jre/bin/java.exe'
    overlay_root = output / 'overlay'
    mergeable_json = output / 'checklists/mergeable_manifest.json'
    hold_json = output / 'checklists/hold_manifest.json'

    verify_dir = output / 'native_verify'
    verify_dir.mkdir(parents=True)
    classes = verify_dir / 'classes'
    classes.mkdir()

    paths = {p.name: p for p in core.glob('*.jar')}
    if formal is not None:
        for name in (
            'starfarer.api.jar',
            'starfarer_obf.jar',
            'fs.common_obf.jar',
            'fs.sound_obf.jar',
        ):
            paths[name] = (formal / 'reviewed' / name).resolve(strict=True)
    jars = [str(p) for p in paths.values()]
    require(bool(jars), f'找不到 RC9 核心 Jar: {core}')
    cp = os.pathsep.join(jars)
    java_src = Path(__file__).with_name('VerifyAskoniaExactNative.java')
    log4j = Path(__file__).resolve().parents[1] / 'rc9_kanta_options/log4j.properties'

    compile_proc = subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '--release',
            '17',
            '-encoding',
            'UTF-8',
            '-cp',
            cp,
            '-d',
            str(classes),
            str(java_src),
        ],
        cwd=verify_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
    )
    (verify_dir / 'compile.log').write_text(compile_proc.stdout, encoding='utf-8')
    require(
        compile_proc.returncode == 0,
        f'VerifyAskoniaExactNative 编译失败，详见 {verify_dir / "compile.log"}',
    )

    run_proc = subprocess.run(
        [
            str(java),
            '-noverify',
            '-Dfile.encoding=UTF-8',
            f'-Djava.library.path={core / "native" / "windows"}',
            '-Dlog4j.configuration=' + log4j.as_uri(),
            '-cp',
            f'{classes}{os.pathsep}{cp}',
            'VerifyAskoniaExactNative',
            str(core),
            str(overlay_root),
            str(mergeable_json),
            str(hold_json),
            str(main_root or core),
        ],
        cwd=verify_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
    )
    (verify_dir / 'native.log').write_text(run_proc.stdout, encoding='utf-8')

    warnings = [
        line for line in run_proc.stdout.splitlines() if line.startswith('WARNING:')
    ]
    require(
        len(warnings) == 1356 and Counter(warnings[:678]) == Counter(warnings[678:]),
        '主表和独立表联合加载告警变化',
    )
    marker = (
        f'PASS VerifyAskoniaExactNative: settings=2 files; combined=16141; '
        f'askonia=5514; mergeable={writes}; '
        f'hold={holds}; diff={writes}; probes=OK'
    )
    require(
        run_proc.returncode == 0 and marker in run_proc.stdout,
        f'VerifyAskoniaExactNative 运行失败，详见 {verify_dir / "native.log"}',
    )
    (verify_dir / 'result.json').write_text(
        json.dumps(
            {
                'overlay_root': str(overlay_root),
                'mergeable_json': str(mergeable_json),
                'hold_json': str(hold_json),
                'marker': marker,
                'audited_total': writes + holds,
                'mergeable_count': writes,
                'hold_count': holds,
            },
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )
    return output


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--stock', type=Path, required=True, help='RC9 原版 askoniaCrisis2.csv'
    )
    parser.add_argument(
        '--main-rules', type=Path, default=None, help='RC9 原版 rules.csv'
    )
    parser.add_argument(
        '--settings', type=Path, default=None, help='RC9 原版 settings.json'
    )
    parser.add_argument(
        '--reusable-json',
        type=Path,
        default=None,
        help='可选：对照核验的 reusable_items.json 路径',
    )
    parser.add_argument(
        '--output', type=Path, required=True, help='TEMP 下尚不存在的输出目录'
    )
    args = parser.parse_args()
    out = verify_native(
        stock=args.stock,
        output=args.output,
        main_rules=args.main_rules,
        settings=args.settings,
        reusable_json=args.reusable_json,
    )
    print(f'隔离回写与原生联合回读验证通过：{out}')


if __name__ == '__main__':
    main()
