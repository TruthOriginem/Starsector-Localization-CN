"""Isolated CsvFile writeback, idempotency, and native RC9 joint-load readback."""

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

from .audit import (
    ASKONIA_REL,
    DEFAULT_RC8_JSON,
    DEFAULT_RC8_LOC,
    DEFAULT_RC8_ORIG,
    RULE_FIELDS,
    RULES_REL,
    export_navigation_audit,
    require,
)


def _apply_candidates_isolated(
    *,
    stock: Path,
    main_rules: Path,
    settings: Path,
    candidate_entries: list[String],
    isolated_core: Path,
) -> Path:
    """Copy stock core subset into isolated_core and apply candidates via CsvFile."""
    isolated_settings = isolated_core / 'data/config/settings.json'
    isolated_main = isolated_core / RULES_REL
    isolated_askonia = isolated_core / ASKONIA_REL

    isolated_settings.parent.mkdir(parents=True, exist_ok=True)
    isolated_askonia.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(settings, isolated_settings)
    shutil.copyfile(main_rules, isolated_main)
    shutil.copyfile(stock, isolated_askonia)

    # Stamp RC8-compatible context prefix in memory so CsvFile.update_strings()
    # accepts the candidate entries when IGNORE_CONTEXT_PREFIX_MISMATCH_STRINGS=True.
    applicable = [
        String(
            key=e.key,
            original=e.original,
            translation=e.translation,
            stage=e.stage,
            context=f'{EXPORTED_STRING_CONTEXT_PREFIX}文件：askoniaCrisis2.csv',
        )
        for e in candidate_entries
    ]

    loader = CsvFile(
        Path(ASKONIA_REL),
        'id',
        set(RULE_FIELDS),
        original_path=stock,
        translation_path=isolated_askonia,
    )
    loader.update_strings(applicable)
    loader.save_file()
    first_bytes = isolated_askonia.read_bytes()

    # Verify idempotent re-application.
    loader_again = CsvFile(
        Path(ASKONIA_REL),
        'id',
        set(RULE_FIELDS),
        original_path=stock,
        translation_path=isolated_askonia,
    )
    loader_again.update_strings(applicable)
    loader_again.save_file()
    second_bytes = isolated_askonia.read_bytes()
    require(first_bytes == second_bytes, '隔离写入不满足幂等性')

    # Verify Python CsvFile readback matches expected 624 translations and 0 drift.
    readback_loader = CsvFile(
        Path(ASKONIA_REL),
        'id',
        set(RULE_FIELDS),
        original_path=stock,
        translation_path=isolated_askonia,
    )
    expected_by_id = {
        e.key.split('#', 1)[1].split('$', 1)[0]: e.translation
        for e in candidate_entries
    }
    require(
        len(readback_loader.translation_id_data)
        == len(readback_loader.original_id_data),
        '隔离写入后有效规则总数发生变化',
    )
    changed_cells = 0
    for (rid,), orig_row in readback_loader.original_id_data.items():
        loc_row = readback_loader.translation_id_data[(rid,)]
        for col in ('trigger', 'conditions', 'script', 'text', 'options'):
            if col == 'options' and rid in expected_by_id:
                require(
                    loc_row[col] == expected_by_id[rid],
                    f'{rid}$options CsvFile 回读不匹配',
                )
                changed_cells += 1
            else:
                require(
                    loc_row[col] == orig_row[col],
                    f'{rid}${col} 在隔离写入中发生意外变动',
                )
    require(
        changed_cells == len(expected_by_id),
        f'隔离写入变动格数异常: {changed_cells} vs {len(expected_by_id)}',
    )
    return isolated_askonia


def verify_native(
    *,
    stock: Path,
    output: Path,
    rc8_json: Path = DEFAULT_RC8_JSON,
    rc8_orig: Path | None = DEFAULT_RC8_ORIG,
    rc8_loc: Path | None = DEFAULT_RC8_LOC,
    reusable_checklist: Path | None = None,
    main_rules: Path | None = None,
    settings: Path | None = None,
) -> Path:
    """Export candidates, write isolated CSV, and run VerifyAskoniaNavNative."""
    stock = stock.resolve(strict=True)
    core = stock.parents[3]
    if main_rules is None:
        main_rules = core / RULES_REL
    if settings is None:
        settings = core / 'data/config/settings.json'
    main_rules = main_rules.resolve(strict=True)
    settings = settings.resolve(strict=True)

    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), f'找不到 RC9 随附 JRE: {java}')

    candidate_json, report, entries = export_navigation_audit(
        stock=stock,
        output=output,
        rc8_json=rc8_json,
        rc8_orig=rc8_orig,
        rc8_loc=rc8_loc,
        reusable_checklist=reusable_checklist,
        main_rules=main_rules,
        settings=settings,
    )
    out_root = candidate_json.parents[4]
    isolated_core = out_root / 'isolated_core'
    isolated_askonia = _apply_candidates_isolated(
        stock=stock,
        main_rules=main_rules,
        settings=settings,
        candidate_entries=entries,
        isolated_core=isolated_core,
    )

    verify_dir = out_root / 'native_verify'
    verify_dir.mkdir(parents=True)
    classes = verify_dir / 'classes'
    classes.mkdir()

    jars = [str(p) for p in core.glob('*.jar')]
    require(bool(jars), f'找不到 RC9 核心 Jar: {core}')
    cp = os.pathsep.join(jars)
    java_src = Path(__file__).with_name('VerifyAskoniaNavNative.java')
    log4j = Path(__file__).with_name('log4j.properties')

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
        f'VerifyAskoniaNavNative 编译失败，详见 {verify_dir / "compile.log"}',
    )

    reusable_json = out_root / 'checklists/reusable_candidates.json'
    review_json = out_root / 'checklists/review_items.json'
    run_proc = subprocess.run(
        [
            str(java),
            '-noverify',
            '-Dfile.encoding=UTF-8',
            f'-Djava.library.path={core / "native" / "windows"}',
            '-Dlog4j.configuration=' + log4j.as_uri(),
            '-cp',
            f'{classes}{os.pathsep}{cp}',
            'VerifyAskoniaNavNative',
            str(core),
            str(isolated_core),
            str(reusable_json),
            str(review_json),
        ],
        cwd=verify_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace',
    )
    (verify_dir / 'native.log').write_text(run_proc.stdout, encoding='utf-8')
    marker = (
        f'PASS VerifyAskoniaNavNative: settings=2 files; combined=16141; '
        f'askonia=5514; reusable={len(report.reusable_items)}; '
        f'review={len(report.review_items)}; readback=OK'
    )
    require(
        run_proc.returncode == 0 and marker in run_proc.stdout,
        f'VerifyAskoniaNavNative 运行失败，详见 {verify_dir / "native.log"}',
    )
    (verify_dir / 'result.json').write_text(
        json.dumps(
            {
                'candidate_json': str(candidate_json),
                'isolated_askonia_csv': str(isolated_askonia),
                'total_tier2_count': report.total_tier2_count,
                'reusable_count': len(report.reusable_items),
                'review_count': len(report.review_items),
                'control_char_item_count': len(report.control_char_items),
                'marker': marker,
            },
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
    )
    return out_root


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--stock', type=Path, required=True, help='RC9 原版 askoniaCrisis2.csv'
    )
    parser.add_argument(
        '--rc8-json',
        type=Path,
        default=DEFAULT_RC8_JSON,
        help='RC8 ParaTranz rules.json',
    )
    parser.add_argument(
        '--rc8-orig', type=Path, default=DEFAULT_RC8_ORIG, help='RC8 original/rules.csv'
    )
    parser.add_argument(
        '--rc8-loc',
        type=Path,
        default=DEFAULT_RC8_LOC,
        help='RC8 localization/rules.csv',
    )
    parser.add_argument(
        '--reusable-checklist',
        type=Path,
        default=None,
        help='rc9_askonia_new_terms 产出的 reusable_items.json',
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
        rc8_json=args.rc8_json,
        rc8_orig=args.rc8_orig,
        rc8_loc=args.rc8_loc,
        reusable_checklist=args.reusable_checklist,
        main_rules=args.main_rules,
        settings=args.settings,
    )
    print(f'隔离写入与原生联合加载回读验证通过：{out}')


if __name__ == '__main__':
    main()
