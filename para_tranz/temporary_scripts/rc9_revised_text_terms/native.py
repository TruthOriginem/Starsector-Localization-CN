"""Run native RC9 Rules, CsvFile roundtrip, and positive/negative control probes."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

from .export import (
    DEFAULT_CLASSIFIED_TSV,
    DEFAULT_CORE,
    DEFAULT_DISPLAY_DIR,
    DEFAULT_RC8_LOC,
    DEFAULT_RC8_ORIG,
    RULES_REL,
    export_revised_text_terms,
    require,
    verify_csv_roundtrip,
)


def run_native_verification(
    *,
    core: Path = DEFAULT_CORE,
    display_dir: Path = DEFAULT_DISPLAY_DIR,
    classified_tsv: Path = DEFAULT_CLASSIFIED_TSV,
    rc8_orig: Path = DEFAULT_RC8_ORIG,
    rc8_loc: Path = DEFAULT_RC8_LOC,
    output: Path,
) -> Path:
    """Export to a fresh TEMP directory, roundtrip CsvFile, and run JVM checks."""
    res = export_revised_text_terms(
        core=core,
        display_dir=display_dir,
        classified_tsv=classified_tsv,
        rc8_orig=rc8_orig,
        rc8_loc=rc8_loc,
        output=output,
    )

    core_res = core.resolve(strict=True)
    java = core_res.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到 RC9 随附 JRE: {java}')
    jars = [str(p) for p in core_res.glob('*.jar')]
    require(bool(jars), f'找不到 RC9 核心 Jar: {core_res}')
    cp = os.pathsep.join(jars)

    verify_dir = res.output_dir / 'native_verify'
    classes = verify_dir / 'classes'
    classes.mkdir(parents=True, exist_ok=False)

    stock_csv = core_res / RULES_REL
    overlay_csv = display_dir.resolve(strict=True) / 'candidate/overlay' / RULES_REL
    rt_csv = verify_csv_roundtrip(
        stock_csv=stock_csv,
        base_overlay_csv=overlay_csv,
        draft_json=res.draft_json,
        work_dir=verify_dir,
    )

    java_src = Path(__file__).with_name('VerifyRevisedTextNative.java')
    log4j = Path(__file__).resolve().parents[1] / 'rc9_kanta_options/log4j.properties'
    require(log4j.is_file(), f'找不到 log4j 配置: {log4j}')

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
        f'VerifyRevisedTextNative 编译失败，详见 {verify_dir / "compile.log"}',
    )

    run_proc = subprocess.run(
        [
            str(java),
            '-noverify',
            '-Dfile.encoding=UTF-8',
            f'-Djava.library.path={core_res / "native" / "windows"}',
            f'-Dlog4j.configuration={log4j.as_uri()}',
            '-cp',
            f'{classes}{os.pathsep}{cp}',
            'VerifyRevisedTextNative',
            str(stock_csv),
            str(overlay_csv),
            str(rt_csv),
            str(res.draft_json),
            str(res.reusable_json),
            str(res.excluded_json),
            str(verify_dir),
        ],
        cwd=verify_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
    )
    (verify_dir / 'native.log').write_text(run_proc.stdout, encoding='utf-8')
    require(
        run_proc.returncode == 0
        and 'PASS VerifyRevisedTextNative:' in run_proc.stdout
        and 'Problem with command' not in run_proc.stdout
        and 'Exception:' not in run_proc.stdout,
        f'VerifyRevisedTextNative 运行失败，详见 {verify_dir / "native.log"}',
    )
    return res.output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, default=DEFAULT_CORE)
    parser.add_argument('--display-dir', type=Path, default=DEFAULT_DISPLAY_DIR)
    parser.add_argument('--classified-tsv', type=Path, default=DEFAULT_CLASSIFIED_TSV)
    parser.add_argument('--rc8-orig', type=Path, default=DEFAULT_RC8_ORIG)
    parser.add_argument('--rc8-loc', type=Path, default=DEFAULT_RC8_LOC)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = run_native_verification(**vars(args))
    native_log = (out / 'native_verify/native.log').read_text(encoding='utf-8').strip()
    print(f'原生实测与负控通过：{out}\n{native_log}')


if __name__ == '__main__':
    main()
