"""Native RC9 loader, parser, and CsvFile roundtrip verification."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from para_tranz.config import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String, configure_logging

from .classifier import ASKONIA_REL, RULE_FIELDS, require
from .export import export_askonia_new_terms


def _prepare_roundtrip_csv(stock: Path, draft_json: Path, work_dir: Path) -> Path:
    """Apply one temporary translated ^n sample via CsvFile for roundtrip check."""
    rt_csv = work_dir / 'roundtrip_askoniaCrisis2.csv'
    shutil.copyfile(stock, rt_csv)
    loader = CsvFile(
        Path(ASKONIA_REL),
        'id',
        set(RULE_FIELDS),
        original_path=stock,
        translation_path=rt_csv,
    )
    entries = loader.read_json_strings(draft_json)
    target_key = 'askoniaCrisis2.csv#SD7SstartHubC$script'
    sample = next((e for e in entries if e.key == target_key), None)
    require(sample is not None, f'导出草稿缺少 {target_key}')
    assert sample is not None
    require('^n^n' in sample.original, f'{target_key} 缺少 ^n 占位')
    patched = String(
        key=sample.key,
        original=sample.original,
        translation=sample.original.replace(
            'Do you hold the igniter in these files?',
            '你手中握着这些文件中的导火索吗？',
        ),
        stage=1,
        context=f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：askoniaCrisis2.csv\n行：00001',
    )
    loader.update_strings([patched])
    loader.save_file()
    return rt_csv


def verify_native(
    *,
    stock: Path,
    output: Path,
    main_rules: Path | None = None,
    settings: Path | None = None,
) -> Path:
    """Export into a new TEMP dir, roundtrip CsvFile, and run VerifyAskoniaNative."""
    stock = stock.resolve(strict=True)
    core = stock.parents[3]
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到 RC9 随附 JRE: {java}')

    draft_json, report, entries = export_askonia_new_terms(
        stock=stock,
        output=output,
        main_rules=main_rules,
        settings=settings,
    )
    output = draft_json.parents[3]
    verify_dir = output / 'native_verify'
    verify_dir.mkdir(parents=True)
    classes = verify_dir / 'classes'
    classes.mkdir()

    rt_csv = _prepare_roundtrip_csv(stock, draft_json, verify_dir)

    jars = [str(p) for p in core.glob('*.jar')]
    require(bool(jars), f'找不到 RC9 核心 Jar: {core}')
    cp = os.pathsep.join(jars)
    java_src = Path(__file__).with_name('VerifyAskoniaNative.java')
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
        f'VerifyAskoniaNative 编译失败，详见 {verify_dir / "compile.log"}',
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
            'VerifyAskoniaNative',
            str(core),
            str(draft_json),
            str(rt_csv),
            str(len(entries)),
        ],
        cwd=verify_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
    )
    (verify_dir / 'native.log').write_text(run_proc.stdout, encoding='utf-8')
    marker = (
        f'PASS VerifyAskoniaNative: settings=2 files; combined=16141; '
        f'askonia=5514; exported={len(entries)}; roundtrip=OK'
    )
    require(
        run_proc.returncode == 0 and marker in run_proc.stdout,
        f'VerifyAskoniaNative 运行失败，详见 {verify_dir / "native.log"}',
    )
    (verify_dir / 'result.json').write_text(
        json.dumps(
            {
                'draft_json': str(draft_json),
                'exported_count': len(entries),
                'marker': marker,
                'reusable_count': len(report.reusable_items),
                'mixed_count': len(report.mixed_items),
                'hard_display_count': len(report.hard_display_items),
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
        '--output', type=Path, required=True, help='TEMP 下尚不存在的输出目录'
    )
    args = parser.parse_args()
    out = verify_native(
        stock=args.stock,
        output=args.output,
        main_rules=args.main_rules,
        settings=args.settings,
    )
    print(f'原生装载与导出回读验证通过：{out}')


if __name__ == '__main__':
    main()
