"""Audit RC9 events/sd/* & SDR_CMD and export isolated Jar delta + stage:0 JSON."""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from para_tranz.config import MAX_STRING_KEY_LENGTH
from para_tranz.jar_loader import class_file, jar_file
from para_tranz.jar_loader.class_file import JavaClassFile
from para_tranz.jar_loader.constant_table import ConstantTable
from para_tranz.jar_loader.jar_file import JavaJarFile, _jar_contents_equal
from para_tranz.temporary_scripts.rc9_sd_event_terms.manifest import (
    ANH_FACTOR_CLASSES,
    DEV_TEST_CLASSES,
    NON_VISIBLE_ONLY_CLASSES,
    REUSABLE_ITEMS,
    REVIEW_HOLD_ITEMS,
    SD_PACKAGE_PREFIX,
    SDR_CMD_CLASS,
    VISIBLE_STRINGS_BY_CLASS,
    build_jar_map_item,
    classify_excluded_constant,
)
from para_tranz.utils.mapping import JarMapItem
from para_tranz.utils.util import DataFile, SetEncoder, String

REPO = Path(__file__).resolve().parents[3]
DEFAULT_CORE = Path('F:/Game/Starsector/0985-RC9/starsector-core')
DEFAULT_USE_POINTER_NAME = 'starsector-rc9-current-use-audit.txt'
FORMAL_POINTER_NAME = 'latest-formal-v3-replay.txt'


RC9_PREFIX = '版本：0.98.5a-RC9 词条格式：v2'


@contextmanager
def rc9_loader_context() -> Generator[None]:
    """Only in the isolated, single-threaded verifier. Keep version checks enabled."""
    _require(
        class_file.IGNORE_CONTEXT_PREFIX_MISMATCH_STRINGS
        and jar_file.IGNORE_CONTEXT_PREFIX_MISMATCH_STRINGS,
        'Jar 版本校验未启用',
    )
    with (
        patch.object(class_file, 'EXPORTED_STRING_CONTEXT_PREFIX', RC9_PREFIX + '\n'),
        patch.object(class_file, 'EXPORTED_STRING_CONTEXT_PREFIX_PREFIX', RC9_PREFIX),
        patch.object(jar_file, 'EXPORTED_STRING_CONTEXT_PREFIX_PREFIX', RC9_PREFIX),
    ):
        yield


class ExportRejected(ValueError):
    """Raised when source alignment, isolation, or round-trip checks fail."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ExportRejected(message)


def resolve_formal_dir(
    formal_arg: Path | None = None,
    temp_root: Path | None = None,
) -> Path:
    """Resolve formal isolation directory read-only from TEMP pointer chain."""
    if formal_arg is not None:
        formal_dir = formal_arg.resolve()
        _require(formal_dir.is_dir(), f'formal 目录不存在：{formal_dir}')
        return formal_dir

    base_temp = temp_root if temp_root is not None else Path(tempfile.gettempdir())
    use_pointer = base_temp / DEFAULT_USE_POINTER_NAME
    _require(use_pointer.is_file(), f'缺少指针文件：{use_pointer}')
    use_dir = Path(use_pointer.read_text(encoding='utf-8-sig').strip())
    _require(use_dir.is_dir(), f'指针目标目录不存在：{use_dir}')

    formal_pointer = use_dir / FORMAL_POINTER_NAME
    _require(formal_pointer.is_file(), f'缺少 formal 指针：{formal_pointer}')
    formal_dir = Path(formal_pointer.read_text(encoding='utf-8-sig').strip()).resolve()
    _require(formal_dir.is_dir(), f'formal 目标目录不存在：{formal_dir}')
    return formal_dir


def _validate_new_temp_output(output: Path, repo_root: Path = REPO) -> Path:
    resolved = output.resolve()
    temp_root = Path(os.environ.get('TEMP', tempfile.gettempdir())).resolve()
    _require(
        resolved.is_relative_to(temp_root) and resolved != temp_root,
        f'输出目录必须位于系统 TEMP 子目录下：{resolved}',
    )
    _require(
        not resolved.is_relative_to(repo_root.resolve()),
        f'禁止写入仓库目录：{resolved}',
    )
    _require(not resolved.exists(), f'输出目录已存在，拒绝覆盖：{resolved}')
    return resolved


def _is_target_class(path: str) -> bool:
    return (
        path.startswith(SD_PACKAGE_PREFIX) or path == SDR_CMD_CLASS
    ) and path.endswith('.class')


def _check_baseline_isolation(
    repo_root: Path,
    formal_dir: Path,
) -> dict[str, int]:
    """Verify RC8 jar, para_tranz_map, para_tranz/output, and formal have 0 hits."""
    rc8_jar = repo_root / 'original' / 'starfarer.api.jar'
    _require(rc8_jar.is_file(), f'缺少 RC8 原文 Jar：{rc8_jar}')
    with zipfile.ZipFile(rc8_jar) as zf:
        rc8_hits = [n for n in zf.namelist() if _is_target_class(n)]
    _require(not rc8_hits, f'RC8 original jar 意外包含目标类：{rc8_hits[:5]}')

    map_path = repo_root / 'para_tranz' / 'para_tranz_map.json'
    raw_map = json.loads(map_path.read_text(encoding='utf-8'))
    api_entry = next(
        (item for item in raw_map if item.get('path') == 'starfarer.api.jar'),
        None,
    )
    _require(api_entry is not None, 'para_tranz_map.json 缺少 starfarer.api.jar')
    assert api_entry is not None
    map_hits = [
        cf['path']
        for cf in api_entry.get('class_files', [])
        if _is_target_class(cf['path'])
    ]
    _require(not map_hits, f'para_tranz_map.json 已收录目标类：{map_hits[:5]}')

    out_api_path = repo_root / 'para_tranz' / 'output' / 'starfarer.api.json'
    out_api = json.loads(out_api_path.read_text(encoding='utf-8'))
    out_hits = [
        it['key']
        for it in out_api
        if SD_PACKAGE_PREFIX in it.get('key', '') or 'SDR_CMD' in it.get('key', '')
    ]
    _require(not out_hits, f'para_tranz/output 已包含目标词条：{out_hits[:5]}')

    # The ordinary table records intermediary names, not stock class names.
    shadow_to_stock: dict[str, str] = {}
    for line in (
        (formal_dir / 'starfarer.api.jar.tiny').read_text(encoding='utf-8').splitlines()
    ):
        if line.startswith('c\t'):
            _, stock, shadow = line.split('\t')
            _require(shadow not in shadow_to_stock, f'重复影子类：{shadow}')
            shadow_to_stock[shadow] = stock + '.class'
    forbidden = {
        shadow for shadow, stock in shadow_to_stock.items() if _is_target_class(stock)
    }
    formal_files = (
        'starfarer.api.jar.tsv',
        'starfarer.api.jar.held.tsv',
        'rc9-new-keys.tsv',
        'jar-all-dispositions.tsv',
    )
    formal_line_counts: dict[str, int] = {}
    for fname in formal_files:
        fpath = formal_dir / fname
        _require(fpath.is_file(), f'formal 缺少基线文件：{fpath}')
        lines = fpath.read_text(encoding='utf-8').splitlines()
        hits = [
            line
            for line in lines
            if SD_PACKAGE_PREFIX in line
            or 'SDR_CMD' in line
            or any(name in line for name in forbidden)
        ]
        _require(not hits, f'formal/{fname} 意外命中目标范围：{hits[:3]}')
        formal_line_counts[fname] = len(lines)

    # Verify reusable source entries exist verbatim in repo output / formal.
    output_cache: dict[str, dict[str, dict[str, object]]] = {}
    formal_api_tsv = {
        fields[0]: fields
        for line in (formal_dir / 'starfarer.api.jar.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
        if (fields := line.split('\t'))
    }
    with (formal_dir / 'jar-all-dispositions.tsv').open(
        encoding='utf-8', newline=''
    ) as f:
        dispositions = {r['old_key']: r for r in csv.DictReader(f, delimiter='\t')}
    for spec in REUSABLE_ITEMS:
        if spec.source_file not in output_cache:
            src_data = json.loads(
                (repo_root / spec.source_file).read_text(encoding='utf-8')
            )
            output_cache[spec.source_file] = {it['key']: it for it in src_data}
        entry = output_cache[spec.source_file].get(spec.source_key)
        _require(entry is not None, f'缺少复用源词条：{spec.source_key}')
        assert entry is not None
        _require(
            entry.get('stage') in (1, 3, 5, 9)
            and entry.get('original') == spec.original
            and entry.get('translation') == spec.existing_translation,
            f'复用源词条原文或译文不一致：{spec.source_key}',
        )
        if spec.formal_id:
            _require(
                spec.formal_id in formal_api_tsv,
                f'formal 缺少复用源 ID：{spec.formal_id}',
            )

            fields = formal_api_tsv[spec.formal_id]
            disp = dispositions[spec.formal_id]
            _require(
                len(fields) == 7
                and disp['disposition'] == 'ordinary'
                and json.loads(disp['row_details_json']) == fields[1:]
                and shadow_to_stock.get(fields[1])
                == spec.source_key.split(':', 1)[1].split('#', 1)[0]
                and [
                    base64.b64decode(v, validate=True).decode('utf-8')
                    for v in fields[-2:]
                ]
                == [spec.original, spec.existing_translation],
                f'formal 复用证据不一致：{spec.formal_id}',
            )
    return {
        'rc8_target_classes': 0,
        'map_target_classes': 0,
        'output_target_entries': 0,
        'formal_starfarer_api_rows': formal_line_counts['starfarer.api.jar.tsv'],
        'formal_held_rows': formal_line_counts['starfarer.api.jar.held.tsv'],
    }


def audit_rc9_sd_classes(
    rc9_jar: Path,
) -> tuple[list[str], list[dict[str, object]], Counter[str]]:
    """Audit all 83 target classes in RC9 starfarer.api.jar against manifest."""
    _require(rc9_jar.is_file(), f'缺少 RC9 Jar：{rc9_jar}')
    with zipfile.ZipFile(rc9_jar) as zf:
        jar_classes = sorted(n for n in zf.namelist() if _is_target_class(n))
        _require(
            len(jar_classes) == len(set(jar_classes)) == 83, '目标类重名或数量漂移'
        )
        expected_classes = (
            set(VISIBLE_STRINGS_BY_CLASS) | DEV_TEST_CLASSES | NON_VISIBLE_ONLY_CLASSES
        )
        missing = sorted(expected_classes - set(jar_classes))
        extra = sorted(set(jar_classes) - expected_classes)
        _require(not missing, f'RC9 Jar 缺少预期类：{missing}')
        _require(not extra, f'RC9 Jar 存在未核查类：{extra}')

        counts: Counter[str] = Counter()
        excluded_records: list[dict[str, object]] = []

        for cname in jar_classes:
            ct = ConstantTable(zf.read(cname))
            extra_refs = set(ct.get_utf8_constants_with_extra_ref())
            visible_set = set(VISIBLE_STRINGS_BY_CLASS.get(cname, ()))
            seen_visible: Counter[str] = Counter()

            for c in sorted(
                ct.get_utf8_constants_with_string_ref(),
                key=lambda item: item.constant_index,
            ):
                if c.string in visible_set:
                    _require(
                        c not in extra_refs,
                        f'{cname} #{c.constant_index} {c.string!r} '
                        '被非 String 属性引用，不可写入',
                    )
                    seen_visible[c.string] += 1
                    counts['visible'] += 1
                else:
                    reason = classify_excluded_constant(
                        cname, c.string, c in extra_refs
                    )
                    _require(
                        reason is not None,
                        f'未分类常量：{cname} #{c.constant_index} {c.string!r}',
                    )
                    assert reason is not None
                    counts[f'excluded:{reason}'] += 1
                    excluded_records.append(
                        {
                            'class_path': cname,
                            'constant_index': c.constant_index,
                            'original': c.string,
                            'reason': reason,
                            'is_extra_ref': c in extra_refs,
                        }
                    )

            missing_vis = sorted(visible_set - set(seen_visible))
            _require(not missing_vis, f'{cname} 缺少预期可见常量：{missing_vis}')
            dups = {k: v for k, v in seen_visible.items() if v != 1}
            _require(not dups, f'{cname} 存在重复同值可见常量：{dups}')

    _require(
        counts['visible'] == 212 and len(excluded_records) == 627, '目标常量数量漂移'
    )
    return jar_classes, excluded_records, counts


def _strip_context_translation(context: str) -> str:
    """Keep v2 context prefix & metadata while clearing trailing English quote."""
    marker = '\n译文数据：'
    idx = context.rfind(marker)
    _require(idx != -1, f'异常 Jar 词条上下文：\n{context}')
    return context[: idx + len(marker)] + '""'


def _extract_stage0_strings(rc9_jar: Path, jar_item: JarMapItem) -> list[String]:
    jar_file = JavaJarFile(
        jar_item.path,
        [asdict(cf) for cf in jar_item.class_files],
        no_auto_load=False,
        original_path=rc9_jar,
        translation_path=rc9_jar,
    )
    try:
        raw_strings = jar_file.get_strings()
    finally:
        jar_file.close_files()

    stage0_strings: list[String] = []
    seen_keys: set[str] = set()
    for item in raw_strings:
        _require(item.key not in seen_keys, f'重复词条 key：{item.key}')
        seen_keys.add(item.key)
        escaped_key = json.dumps(item.key)[1:-1]
        _require(
            len(escaped_key) <= MAX_STRING_KEY_LENGTH,
            f'词条 key 超长 ({len(escaped_key)}): {item.key}',
        )
        # Validate context stays directly consumable by JavaClassFile.
        parsed = JavaClassFile.parse_jar_string_context(item.context)
        _require(parsed.original == item.original, f'上下文原文不一致：{item.key}')
        stage0_strings.append(
            String(
                key=item.key,
                original=item.original,
                translation='',
                stage=0,
                context=_strip_context_translation(item.context),
            )
        )
    stage0_strings.sort(key=lambda s: s.key)
    return stage0_strings


def _split_reuse(items: list[String]) -> tuple[list[String], list[String]]:
    (spec,) = (r for r in REUSABLE_ITEMS if r.reuse_kind == 'safe_standalone')
    key = f'starfarer.api.jar:{spec.class_path}#{json.dumps(spec.original)}'
    held = [s for s in items if s.key != key]
    (standalone,) = (s for s in items if s.key == key)
    _require(
        '\n常量号：0279\n' in standalone.context
        and standalone.original == spec.original,
        '独立动作常量位置漂移',
    )
    reuse = replace(
        standalone,
        translation=spec.existing_translation,
        stage=1,
        context=standalone.context.removesuffix('""')
        + json.dumps(spec.existing_translation, ensure_ascii=False),
    )
    return held, [reuse]


def _check_reuse(
    rc9_jar: Path, jar_item: JarMapItem, combined: Path, tmp_dir: Path
) -> None:
    rebuilt = tmp_dir / 'combined.jar'
    _require(
        JavaJarFile.rebuild_jar(
            jar_item, original=rc9_jar, target=rebuilt, translations=combined
        )
        == 'updated',
        '复用写入失败',
    )
    (spec,) = (r for r in REUSABLE_ITEMS if r.reuse_kind == 'safe_standalone')
    with zipfile.ZipFile(rc9_jar) as stock, zipfile.ZipFile(rebuilt) as result:
        _require(
            sorted(stock.namelist()) == sorted(result.namelist()), '复用归档项变化'
        )
        _require(
            [n for n in stock.namelist() if stock.read(n) != result.read(n)]
            == [spec.class_path],
            '复用变更范围错误',
        )
        before, after = (
            {
                c.constant_index: c.string
                for c in ConstantTable(
                    z.read(spec.class_path)
                ).get_utf8_constants_with_string_ref()
            }
            for z in (stock, result)
        )
        _require(
            before[279] == spec.original
            and after == before | {279: spec.existing_translation},
            '独立动作常量回读错误',
        )
    wrong_version = tmp_dir / 'wrong-version.json'
    rows = DataFile.read_json_strings(combined)
    (reuse,) = (s for s in rows if s.stage)
    DataFile.write_json_strings(
        wrong_version,
        [
            replace(
                reuse,
                context=reuse.context.replace(
                    RC9_PREFIX, '版本：0.98-RC8 词条格式：v2', 1
                ),
            )
        ],
    )
    negative = tmp_dir / 'wrong-version.jar'
    shutil.copyfile(rc9_jar, negative)
    _require(
        JavaJarFile.rebuild_jar(
            jar_item, original=rc9_jar, target=negative, translations=wrong_version
        )
        == 'unchanged'
        and _jar_contents_equal(rc9_jar, negative),
        '错误版本未拒绝',
    )


def verify_roundtrip_and_consumability(
    rc9_jar: Path,
    jar_item: JarMapItem,
    stage0_json_path: Path,
    combined_path: Path,
    core_dir: Path | None = None,
) -> dict[str, object]:
    """Verify stage:0 unchanged roundtrip and synthetic write/readback."""
    with tempfile.TemporaryDirectory(prefix='rc9-sd-verify-') as tmp:
        tmp_dir = Path(tmp)
        rebuilt_stage0 = tmp_dir / 'stage0.starfarer.api.jar'
        shutil.copyfile(rc9_jar, rebuilt_stage0)

        # 1. Stage:0 empty-translation import must keep jar byte-equivalent.
        status_stage0 = JavaJarFile.rebuild_jar(
            jar_item,
            original=rc9_jar,
            target=rebuilt_stage0,
            translations=stage0_json_path,
        )
        _require(
            status_stage0 == 'unchanged',
            f'stage:0 空译导入预期 unchanged，实际：{status_stage0}',
        )
        _require(
            _jar_contents_equal(rc9_jar, rebuilt_stage0),
            'stage:0 导入后 Jar 条目内容发生变化',
        )

        # 2. Synthetic consumability check (never emitted outside scratch tmp_dir).
        _check_reuse(rc9_jar, jar_item, combined_path, tmp_dir)
        combined_items = DataFile.read_json_strings(combined_path)
        _require(
            all(s.context.startswith(RC9_PREFIX + '\n') for s in combined_items),
            '上下文版本不符',
        )
        synthetic_items = [
            String(
                key=s.key,
                original=s.original,
                translation=f'[TEST#{idx:03d}] {s.original}',
                stage=1,
                context=s.context,
            )
            for idx, s in enumerate(combined_items)
        ]
        synthetic_json = tmp_dir / 'synthetic.json'
        DataFile.write_json_strings(synthetic_json, synthetic_items)

        rebuilt_syn = tmp_dir / 'synthetic.starfarer.api.jar'
        status_syn = JavaJarFile.rebuild_jar(
            jar_item,
            original=rc9_jar,
            target=rebuilt_syn,
            translations=synthetic_json,
        )
        _require(status_syn == 'updated', f'合成回写预期 updated，实际：{status_syn}')

        # Verify readback matches all 212 entries and leaves excluded constants intact.
        verify_jar = JavaJarFile(
            jar_item.path,
            [asdict(cf) for cf in jar_item.class_files],
            no_auto_load=False,
            original_path=rc9_jar,
            translation_path=rebuilt_syn,
        )
        try:
            readback = {s.key: s for s in verify_jar.get_strings()}
        finally:
            verify_jar.close_files()

        _require(
            len(readback) == len(synthetic_items),
            f'回读条目数不一致：{len(readback)} != {len(synthetic_items)}',
        )
        for expected in synthetic_items:
            actual = readback.get(expected.key)
            _require(actual is not None, f'回读缺少 key：{expected.key}')
            assert actual is not None
            _require(
                actual.translation == expected.translation,
                f'回读译文不一致：{expected.key}',
            )

        with zipfile.ZipFile(rc9_jar) as z_orig, zipfile.ZipFile(rebuilt_syn) as z_syn:
            orig_names = set(z_orig.namelist())
            syn_names = set(z_syn.namelist())
            _require(orig_names == syn_names, '合成重建后归档条目集合不一致')
            changed_entries = sorted(
                name for name in orig_names if z_orig.read(name) != z_syn.read(name)
            )
            expected_changed = sorted(cf.path for cf in jar_item.class_files)
            _require(
                changed_entries == expected_changed,
                f'预期仅改动 {len(expected_changed)} 个类，'
                f'实际改动 {len(changed_entries)}',
            )
            # Check excluded constants in rebuilt classes remain unchanged.
            for cname in expected_changed:
                ct_orig = ConstantTable(z_orig.read(cname))
                ct_syn = ConstantTable(z_syn.read(cname))
                vis = set(VISIBLE_STRINGS_BY_CLASS[cname])
                vis_indices = {
                    c.constant_index
                    for c in ct_orig.get_utf8_constants_with_string_ref()
                    if c.string in vis
                }
                orig_excl = {
                    c.constant_index: c.string
                    for c in ct_orig.get_utf8_constants_with_string_ref()
                    if c.constant_index not in vis_indices
                }
                syn_excl = {
                    c.constant_index: c.string
                    for c in ct_syn.get_utf8_constants_with_string_ref()
                    if c.constant_index not in vis_indices
                }
                _require(orig_excl == syn_excl, f'{cname} 排除常量发生漂移')

        javap_verified = False
        if core_dir is not None:
            javap_exe = core_dir.parent / 'jre' / 'bin' / 'javap.exe'
            if javap_exe.is_file():
                class_names = [
                    cf.path.removesuffix('.class').replace('/', '.')
                    for cf in jar_item.class_files
                ]
                proc = subprocess.run(
                    [
                        str(javap_exe),
                        '-J-Dfile.encoding=UTF-8',
                        '-c',
                        '-p',
                        '-cp',
                        str(rebuilt_syn),
                        *class_names,
                    ],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                )
                _require(
                    proc.returncode == 0,
                    f'javap 校验合成类失败：{proc.stderr}',
                )
                javap_verified = True

    return {
        'stage0_rebuild_status': status_stage0,
        'reuse_readback_count': 1,
        'wrong_version_rejected': True,
        'synthetic_rebuild_status': status_syn,
        'synthetic_readback_count': len(readback),
        'changed_class_count': len(changed_entries),
        'javap_verified': javap_verified,
    }


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, cls=SetEncoder) + '\n',
        encoding='utf-8',
    )


def _write_tsv(
    path: Path, fieldnames: list[str], rows: list[dict[str, object]]
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)


def run_export(
    *,
    core_dir: Path,
    output_dir: Path,
    formal_dir: Path | None = None,
    repo_root: Path = REPO,
    skip_verify: bool = False,
) -> dict[str, object]:
    """Run full audit and write isolated mapping delta + stage:0 JSON to TEMP."""
    out = _validate_new_temp_output(output_dir, repo_root=repo_root)
    resolved_formal = resolve_formal_dir(formal_dir)
    rc9_jar = core_dir / 'starfarer.api.jar'

    for protected in (core_dir, resolved_formal, resolved_formal.parent):
        _require(not out.is_relative_to(protected.resolve()), '禁止写入游戏或基线目录')
    baseline = _check_baseline_isolation(repo_root, resolved_formal)
    jar_classes, excluded_records, counts = audit_rc9_sd_classes(rc9_jar)
    jar_item = build_jar_map_item()
    with (
        zipfile.ZipFile(rc9_jar) as stock,
        zipfile.ZipFile(resolved_formal / 'reviewed' / jar_item.path) as reviewed,
    ):
        _require(
            sorted(n for n in reviewed.namelist() if _is_target_class(n)) == jar_classes
            and all(stock.read(n) == reviewed.read(n) for n in jar_classes),
            'formal 目标类与原版不一致',
        )
    with rc9_loader_context():
        all_strings = _extract_stage0_strings(rc9_jar, jar_item)
    stage0_strings, reuse = _split_reuse(all_strings)

    _require(
        len(all_strings) == counts['visible'],
        f'导出词条数与可见常量数不一致：{len(all_strings)} != {counts["visible"]}',
    )

    map_delta_path = out / 'para_tranz_map_delta.json'
    stage0_json_path = out / 'stage0' / 'starfarer.api.json'
    combined_path = out / 'combined' / 'starfarer.api.json'
    out.mkdir(parents=True, exist_ok=False)
    _write_json(map_delta_path, [asdict(jar_item)])
    DataFile.write_json_strings(stage0_json_path, stage0_strings)

    DataFile.write_json_strings(out / 'reuse' / 'starfarer.api.json', reuse)
    DataFile.write_json_strings(
        combined_path, sorted(stage0_strings + reuse, key=lambda s: s.key)
    )
    # Checklists
    checklists_dir = out / 'checklists'
    _write_json(checklists_dir / 'excluded_items.json', excluded_records)
    _write_tsv(
        checklists_dir / 'excluded_items.tsv',
        ['class_path', 'constant_index', 'original', 'reason', 'is_extra_ref'],
        excluded_records,
    )

    reusable_rows = [asdict(item) for item in REUSABLE_ITEMS]
    _write_json(checklists_dir / 'reusable_items.json', reusable_rows)
    _write_tsv(
        checklists_dir / 'reusable_items.tsv',
        [
            'class_path',
            'original',
            'reuse_kind',
            'source_file',
            'source_key',
            'existing_translation',
            'formal_id',
            'notes',
        ],
        reusable_rows,
    )

    review_rows = [asdict(item) for item in REVIEW_HOLD_ITEMS]
    _write_json(checklists_dir / 'review_hold_items.json', review_rows)
    _write_tsv(
        checklists_dir / 'review_hold_items.tsv',
        ['class_path', 'original', 'category', 'notes'],
        review_rows,
    )

    roundtrip_report: dict[str, object] = {}
    if not skip_verify:
        with rc9_loader_context():
            roundtrip_report = verify_roundtrip_and_consumability(
                rc9_jar, jar_item, stage0_json_path, combined_path, core_dir=core_dir
            )

    anh_count = sum(
        len(VISIBLE_STRINGS_BY_CLASS.get(c, ())) for c in ANH_FACTOR_CLASSES
    )
    summary = {
        'core_dir': str(core_dir),
        'formal_dir': str(resolved_formal),
        'output_dir': str(out),
        'scope_class_count': len(jar_classes),
        'mapped_class_count': len(jar_item.class_files),
        'dev_test_class_count': len(DEV_TEST_CLASSES),
        'non_visible_only_class_count': len(NON_VISIBLE_ONLY_CLASSES),
        'total_string_ref_constants': sum(counts.values()),
        'visible_exported_count': len(all_strings),
        'stage0_count': len(stage0_strings),
        'stage1_count': len(reuse),
        'context_prefix': RC9_PREFIX,
        'anh_factor_visible_count': anh_count,
        'reusable_count': len(reusable_rows),
        'review_hold_count': len(review_rows),
        'constant_counts': dict(sorted(counts.items())),
        'baseline_isolation': baseline,
        'roundtrip_verification': roundtrip_report,
    }
    _write_json(out / 'summary.json', summary)
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=(
            '核实 RC9 events/sd 与 SDR_CMD 并导出隔离 Jar 映射增量及 stage:0 JSON'
        )
    )
    parser.add_argument(
        '--core', type=Path, default=DEFAULT_CORE, help='RC9 starsector-core 目录'
    )
    parser.add_argument(
        '--formal',
        type=Path,
        default=None,
        help='formal 隔离目录（默认从 TEMP 指针只读解析）',
    )
    parser.add_argument('--output', type=Path, required=True, help='新建 TEMP 输出目录')
    args = parser.parse_args(argv)
    summary = run_export(
        core_dir=args.core,
        output_dir=args.output,
        formal_dir=args.formal,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
