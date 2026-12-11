"""Isolated replay and native RC9 readback for the 19 P1 skill/skin keys."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.guards import (
    build_independent_ledger,
    file_sha256_map,
    resolve_live_anchors,
    verify_not_in_main_ledgers,
    verify_semantic_and_nontarget_diff,
    verify_venture_p_and_rc9_structures,
    write_independent_ledger,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.manifest import (
    RECONCILIATION_COMMIT,
    TARGETS,
    held_targets,
    targets_by_file,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.patcher import (
    locate_field_sites,
    patch_file_text,
    reverse_patch_file_text,
)

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
NATIVE_JAVA = DIR / 'VerifySkillSkin19Native.java'
REVIEWED_JARS = (
    'starfarer_obf.jar',
    'starfarer.api.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)
EXPECTED_BASELINE_OVERLAY_COUNT = 674
EXPECTED_CANDIDATE_OVERLAY_COUNT = 685  # 674 + 11 approved .skill files


def _files_in(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file()}


def _git_head() -> str:
    return subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True
    ).strip()


def _validate_output_dir(output_dir: Path) -> Path:
    resolved = output_dir.resolve()
    temp_root = Path(os.environ['TEMP']).resolve(strict=True)
    if resolved == ROOT.resolve() or resolved.is_relative_to(ROOT.resolve()):
        raise ValueError(f'--output 不得位于仓库内：{resolved}')
    if not resolved.is_relative_to(temp_root):
        raise ValueError(f'--output 必须位于 TEMP 下：{resolved}')
    if resolved.exists():
        raise FileExistsError(f'--output 目录已存在，拒绝覆盖：{resolved}')
    return resolved


def _build_java_classpath(formal_reviewed: Path, stock_core: Path) -> str:
    reviewed_paths = [formal_reviewed / jar for jar in REVIEWED_JARS]
    stock_jars = [
        p for p in sorted(stock_core.glob('*.jar')) if p.name not in REVIEWED_JARS
    ]
    return ';'.join(str(p) for p in [*reviewed_paths, *stock_jars])


def _run_native_probe(
    *,
    output_dir: Path,
    stock_core: Path,
    stock_java: Path,
    formal_reviewed: Path,
    baseline_overlay: Path,
    candidate_overlay: Path,
    manifest_json: Path,
) -> str:
    classes_dir = output_dir / 'native-classes'
    classes_dir.mkdir(parents=True, exist_ok=True)
    empty_mods = output_dir / 'empty-mods'
    empty_mods.mkdir(parents=True, exist_ok=True)
    compile_cp = _build_java_classpath(formal_reviewed, stock_core)
    compile_proc = subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            compile_cp,
            '-d',
            str(classes_dir),
            str(NATIVE_JAVA),
        ],
        cwd=ROOT,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
    )
    if compile_proc.returncode != 0:
        raise RuntimeError(
            f'javac 编译失败 (exit={compile_proc.returncode}):\n{compile_proc.stdout}'
        )
    run_cp = f'{classes_dir};{compile_cp}'
    proc = subprocess.run(
        [
            str(stock_java),
            '-Dfile.encoding=UTF-8',
            '-Dlog4j.defaultInitOverride=true',
            f'-Dcom.fs.starfarer.settings.paths.mods={empty_mods}',
            f'-Djava.library.path={stock_core / "native/windows"}',
            '--enable-preview',
            '-noverify',
            '-cp',
            run_cp,
            'VerifySkillSkin19Native',
            str(stock_core),
            str(baseline_overlay),
            str(candidate_overlay),
            str(manifest_json),
        ],
        cwd=ROOT,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
    )
    log_path = output_dir / 'native-verify.log'
    log_path.write_text(proc.stdout, encoding='utf-8')
    if proc.returncode != 0:
        raise RuntimeError(
            f'RC9 原生验证失败 (exit={proc.returncode})，详情见 {log_path}:\n'
            f'{proc.stdout}'
        )
    return proc.stdout


def run_replay(output_dir: Path, *, temp_root: Path | None = None) -> dict[str, Any]:
    """Execute full isolated verification and materialization to ``output_dir``."""
    out = _validate_output_dir(output_dir)
    live = resolve_live_anchors(temp_root)
    head = _git_head()

    base_overlay = live.data_dir / 'overlay'
    orig_root = ROOT / 'original'
    loc_root = ROOT / 'localization'

    verified_mapped_path = live.data_dir / 'verified-mapped.json'
    mapped_disp_path = live.audit_dir / 'mapped-dispositions.json'
    jar_disp_path = live.formal_dir / 'jar-all-dispositions.tsv'

    base_files = _files_in(base_overlay)
    if len(base_files) != EXPECTED_BASELINE_OVERLAY_COUNT:
        raise ValueError(
            f'基线 DATA/overlay 文件数偏离预期：{len(base_files)} '
            f'!= {EXPECTED_BASELINE_OVERLAY_COUNT}'
        )

    guarded_inputs = [
        verified_mapped_path,
        mapped_disp_path,
        live.audit_dir / 'summary.json',
        live.data_dir / 'changes.json',
        jar_disp_path,
        NATIVE_JAVA,
        *(live.formal_reviewed / jar for jar in REVIEWED_JARS),
        *live.stock_core.glob('*.jar'),
        *(orig_root / t.rel_path for t in TARGETS),
        *(loc_root / t.rel_path for t in TARGETS),
        *(live.stock_core / t.rel_path for t in TARGETS),
        *base_files.values(),
        *(
            p
            for module in tuple(sys.modules.values())
            if (name := getattr(module, '__file__', None)) is not None
            and (p := Path(name)).is_relative_to(ROOT)
            and p.is_file()
        ),
    ]
    # Deduplicate preserving order
    guarded_unique = list(dict.fromkeys(guarded_inputs))
    before_hashes = file_sha256_map(guarded_unique)

    verified_mapped = json.loads(verified_mapped_path.read_text(encoding='utf-8'))
    mapped_disp = json.loads(mapped_disp_path.read_text(encoding='utf-8'))
    jar_keys = {
        line.split('\t', 1)[0]
        for line in jar_disp_path.read_text(encoding='utf-8').splitlines()[1:]
        if line.strip()
    }
    ledger_check = verify_not_in_main_ledgers(
        verified_mapped=verified_mapped,
        mapped_dispositions=mapped_disp,
        jar_disposition_keys=jar_keys,
    )
    verify_venture_p_and_rc9_structures(
        stock_root=live.stock_core,
        base_overlay_root=base_overlay,
        loc_root=loc_root,
    )

    # Confirm all 12 .skill files are absent from base_overlay, and 5 .skin files present.  # noqa: E501
    for target in TARGETS:
        in_base = (base_overlay / target.rel_path).is_file()
        if target.expected_data_overlay is None and in_base:
            raise ValueError(f'预期未入库文件却存在于 DATA/overlay：{target.rel_path}')
        if target.expected_data_overlay is not None and not in_base:
            raise ValueError(f'预期已映射皮肤却缺失于 DATA/overlay：{target.rel_path}')

    # Held entries must also be anchored exactly, without importing the old translation.
    for held in held_targets():
        for root, expected in (
            (orig_root, held.rc8_original),
            (loc_root, held.rc8_localization),
            (live.stock_core, held.rc9_stock),
        ):
            source = (root / held.rel_path).read_text(encoding='utf-8')
            sites = locate_field_sites(source, held.rel_path, [held.field_name])
            if held.key not in sites or sites[held.key].value != expected:
                raise ValueError(f'{held.key}: 留审条目与 {root} 精确值不符')
    # Stage isolated overlay directory
    cand_overlay = out / 'overlay'
    shutil.copytree(base_overlay, cand_overlay)

    write_records_by_key: dict[str, dict[str, Any]] = {}
    file_diff_witnesses: list[dict[str, Any]] = []

    for rel_path, file_targets in targets_by_file(only_approved=True).items():
        orig_text = (orig_root / rel_path).read_text(encoding='utf-8')
        loc_text = (loc_root / rel_path).read_text(encoding='utf-8')
        stock_text = (live.stock_core / rel_path).read_bytes().decode('utf-8')
        base_file = base_overlay / rel_path
        base_text = (
            base_file.read_bytes().decode('utf-8')
            if base_file.is_file()
            else stock_text
        )

        patched_text, records, changed = patch_file_text(
            base_text=base_text,
            loc_text=loc_text,
            orig_text=orig_text,
            stock_text=stock_text,
            rel_path=rel_path,
            targets=file_targets,
        )
        if not changed or len(records) != len(file_targets):
            raise ValueError(f'{rel_path}: 试写条目数与预期不符')

        # 1. Semantic and non-target diff check
        diff_info = verify_semantic_and_nontarget_diff(
            rel_path=rel_path,
            base_text=base_text,
            candidate_text=patched_text,
            stock_text=stock_text,
            targets=file_targets,
        )
        # 2. Reverse patch byte-for-byte identity check
        restored_text = reverse_patch_file_text(
            patched_text=patched_text,
            stock_text=stock_text,
            rel_path=rel_path,
            targets=file_targets,
        )
        if restored_text != base_text:
            raise ValueError(f'{rel_path}: 逆向还原后未逐字节等于基线')
        # 3. Idempotency check
        idem_text, idem_records, idem_changed = patch_file_text(
            base_text=patched_text,
            loc_text=loc_text,
            orig_text=orig_text,
            stock_text=stock_text,
            rel_path=rel_path,
            targets=file_targets,
        )
        if idem_changed or idem_records or idem_text != patched_text:
            raise ValueError(f'{rel_path}: 幂等重放产生了额外改写')

        dest = cand_overlay / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        # RC9 merges skill JSON arrays across resource roots. A full copy duplicates
        # effectGroups, so overlay only the changed scalars; stock supplies all else.
        if rel_path.endswith('.skill'):
            patched_text = (
                json.dumps(
                    {
                        target.field_name: target.candidate_value
                        for target in file_targets
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + '\n'
            )
        dest.write_bytes(patched_text.encode('utf-8'))

        for rec in records:
            write_records_by_key[rec['key']] = rec
        file_diff_witnesses.append(diff_info)

    # Confirm held files remain absent from candidate overlay
    for held in held_targets():
        if (cand_overlay / held.rel_path).exists():
            raise ValueError(f'留审文件意外写入了候选 overlay：{held.rel_path}')

    # Confirm all other 669 files in candidate overlay are byte-identical to DATA/overlay  # noqa: E501
    cand_files = _files_in(cand_overlay)
    if len(cand_files) != EXPECTED_CANDIDATE_OVERLAY_COUNT:
        raise ValueError(
            f'候选 overlay 文件数异常：{len(cand_files)} '
            f'!= {EXPECTED_CANDIDATE_OVERLAY_COUNT}'
        )
    approved_rels = set(targets_by_file(only_approved=True))
    for rel_path, base_p in base_files.items():
        if rel_path in approved_rels:
            continue
        cand_p = cand_files.get(rel_path)
        if cand_p is None or cand_p.read_bytes() != base_p.read_bytes():
            raise ValueError(f'非目标 overlay 文件发生变动：{rel_path}')

    summary, entries = build_independent_ledger(
        write_records_by_key=write_records_by_key,
        main_ledger_check=ledger_check,
    )
    write_independent_ledger(out, summary, entries)

    native_stdout = _run_native_probe(
        output_dir=out,
        stock_core=live.stock_core,
        stock_java=live.stock_java,
        formal_reviewed=live.formal_reviewed,
        baseline_overlay=base_overlay,
        candidate_overlay=cand_overlay,
        manifest_json=out / 'unmapped-skill-skin19-dispositions.json',
    )

    if resolve_live_anchors(temp_root) != live or _git_head() != head:
        raise RuntimeError('重放期间 live 锚点或 Git HEAD 已变化，请重新验证')

    result = {
        'reconciliation_commit': RECONCILIATION_COMMIT,
        'git_head': head,
        'anchors': {
            'data': str(live.data_dir),
            'audit': str(live.audit_dir),
            'use': str(live.use_dir),
            'formal': str(live.formal_dir),
            'stock_core': str(live.stock_core),
            'stock_java': str(live.stock_java),
        },
        'overlay_counts': {
            'baseline': len(base_files),
            'candidate': len(cand_files),
            'added_skill_files': 11,
            'updated_skin_files': 5,
            'held_skill_files': 1,
            'untouched_baseline_files': len(base_files) - 5,
        },
        'summary': summary,
        'file_diff_witnesses': file_diff_witnesses,
        'writes': list(write_records_by_key.values()),
        'native_verify_lines': native_stdout.strip().splitlines(),
    }
    # Verify zero read-only inputs were modified.
    after_hashes = file_sha256_map(guarded_unique)
    if after_hashes != before_hashes:
        changed_paths = [
            str(p) for p in guarded_unique if before_hashes[p] != after_hashes[p]
        ]
        raise RuntimeError(f'只读输入指纹发生变化：{changed_paths}')

    (out / 'result.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description='隔离试写与 RC9 原生验证 19 项 P1 未映射 skill/skin 键'
    )
    parser.add_argument(
        '--output',
        type=Path,
        required=True,
        help='TEMP 下尚不存在的输出目录',
    )
    args = parser.parse_args(argv)
    result = run_replay(args.output)
    print(
        f'DONE {args.output}: total={result["summary"]["total"]}, '
        f'approved={result["summary"]["approved_isolated_write"]}, '
        f'held={result["summary"]["held_for_review"]}, '
        f'overlay_files={result["overlay_counts"]["candidate"]}'
    )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
