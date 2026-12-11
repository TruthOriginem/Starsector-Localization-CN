"""Dynamic-anchor replay, audit, and 3-way Jar readback for the 74-row display batch."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS, anchors
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import verify_canonical_binding, verify_live_candidate_row
from .manifest import BatchManifest, load_manifest, require
from .patcher import apply_display_batch

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / 'para_tranz/temporary_scripts'
REVIEWED_JARS = (
    'starfarer_obf.jar',
    'starfarer.api.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)
HISTORICAL_FIRSTPASS_COUNT = 2039
CANONICAL_COUNT = 17847
OVERLAY_FILE_COUNT = 674
EXPECTED_RULE_COUNT = 10627


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def _write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )


def _files_in(path: Path) -> dict[str, Path]:
    return {p.relative_to(path).as_posix(): p for p in path.rglob('*') if p.is_file()}


def _git_head() -> str:
    return subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True
    ).strip()


def _snapshot_anchors(ptr: Path, use_ptr: Path) -> dict[str, str]:
    layer, audit, use, jars = anchors(ptr, use_ptr)
    return {
        'head': _git_head(),
        'data': str(layer),
        'audit': str(audit),
        'use': str(use),
        'formal': str(jars.parent),
    }


def _verify_firstpass_writes(
    changes: dict,
    base_table: dict[str, dict[str, str]],
    patched_table: dict[str, dict[str, str]],
    approved_keys: set[str],
) -> int:
    writes = changes['writes']
    require(
        len(writes) == HISTORICAL_FIRSTPASS_COUNT
        and len({w['key'] for w in writes}) == HISTORICAL_FIRSTPASS_COUNT
        and not (approved_keys & {w['key'] for w in writes}),
        '2039 首遍写入记录数量或与本批键冲突',
    )
    for witness in writes:
        value = next(csv.reader(io.StringIO(witness['after'], newline=''), strict=True))
        require(len(value) == 1, '首遍记录格式异常')
        expected = value[0].replace('\r\n', '\n').replace('\r', '\n')
        for table in (base_table, patched_table):
            require(
                table[witness['id']][witness['field']] == expected,
                f'首遍写入未保留：{witness["key"]}',
            )
    return len(writes)


def _run_logged(
    command: list[object], cwd: Path, log_path: Path, env: dict[str, str] | None = None
) -> str:
    with log_path.open('w', encoding='utf-8') as log:
        subprocess.run(
            [str(part) for part in command],
            cwd=cwd,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    return log_path.read_text(encoding='utf-8')


def _stock_to_base_sites(
    stock_rows: dict[str, dict[str, str]], base_rows: dict[str, dict[str, str]]
) -> list[tuple[str, str]]:
    require(list(stock_rows) == list(base_rows), 'stock 与 baseline 规则 ID/顺序不一致')
    sites: list[tuple[str, str]] = []
    for rid, s_row in stock_rows.items():
        b_row = base_rows[rid]
        require(s_row.keys() == b_row.keys(), f'{rid}: 列集合不一致')
        for field, s_val in s_row.items():
            if s_val != b_row[field]:
                require(
                    field in ('text', 'options', 'script'),
                    f'{rid}: stock 到 baseline 存在非显示字段变更 {field}',
                )
                sites.append((rid, field))
    require(bool(sites), 'stock 与 baseline 差异为空')
    return sites


def _write_sites_tsv(
    path: Path, sites: list[tuple[str, str]] | tuple[tuple[str, str], ...]
) -> None:
    lines = ''.join(f'{rid}\t{field}\n' for rid, field in sites)
    path.write_text(lines, encoding='utf-8')


def _verify_jar_readback(
    out: Path,
    java: Path,
    core: Path,
    jars: Path,
    stock_path: Path,
    baseline_path: Path,
    candidate_path: Path,
    stock_rows: dict[str, dict[str, str]],
    base_rows: dict[str, dict[str, str]],
    batch_sites: tuple[tuple[str, str], ...],
) -> dict[str, object]:
    cls = out / 'classes'
    cls.mkdir()
    reviewed = [jars / name for name in REVIEWED_JARS]
    cp = os.pathsep.join(
        str(p)
        for p in [
            *reviewed,
            *(p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS),
        ]
    )
    _run_logged(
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
            cls,
            SCRIPTS_DIR / 'VerifyAddTextSmall.java',
            SCRIPTS_DIR / 'VerifyRc9DisplayBodyReadback.java',
        ],
        out,
        out / 'compile.log',
    )
    (out / 'log4j.properties').write_text(
        'log4j.rootLogger=WARN, console\n'
        'log4j.appender.console=org.apache.log4j.ConsoleAppender\n'
        'log4j.appender.console.layout=org.apache.log4j.PatternLayout\n'
        'log4j.appender.console.layout.ConversionPattern=%p %m%n',
        encoding='utf-8',
    )

    def invoke_readback(
        before_csv: Path,
        after_csv: Path,
        sites_tsv: Path,
        scratch_name: str,
        log_name: str,
        expected_line: str,
    ) -> str:
        log_text = _run_logged(
            [
                java,
                '-noverify',
                '-Dfile.encoding=UTF-8',
                '-Dlog4j.configuration=' + (out / 'log4j.properties').as_uri(),
                '-cp',
                str(cls) + os.pathsep + cp,
                'VerifyRc9DisplayBodyReadback',
                before_csv,
                after_csv,
                sites_tsv,
                jars / 'starfarer_obf.jar',
                out / scratch_name,
            ],
            out,
            out / log_name,
        )
        require(
            not re.search(r'(?i)\bWARN\b|exception|\bERROR\b', log_text)
            and expected_line in log_text,
            f'{log_name} 原生 Jar 合并回读异常：{log_text.strip()}',
        )
        return log_text.strip()

    stock_base_sites = _stock_to_base_sites(stock_rows, base_rows)
    _write_sites_tsv(out / 'stock-to-baseline-sites.tsv', stock_base_sites)
    _write_sites_tsv(out / 'sites.tsv', batch_sites)

    stock_base_msg = invoke_readback(
        stock_path,
        baseline_path,
        out / 'stock-to-baseline-sites.tsv',
        'scratch-stock-base',
        'native-readback-stock-base.log',
        f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(stock_base_sites)} display field changes.',
    )
    base_cand_msg = invoke_readback(
        baseline_path,
        candidate_path,
        out / 'sites.tsv',
        'scratch-base-cand',
        'native-readback-base-cand.log',
        f'{EXPECTED_RULE_COUNT} rule IDs; exactly 74 display field changes.',
    )
    return {
        'stock_to_baseline': stock_base_msg,
        'baseline_to_candidate': base_cand_msg,
        'stock_to_baseline_changes': len(stock_base_sites),
        'baseline_to_candidate_changes': len(batch_sites),
    }


def _verify_formal_audit(
    out: Path,
    inventory_path: Path,
    candidate_dir: Path,
    stock_path: Path,
    baseline_mapped: list[dict],
    canonical: list[list],
    manifest: BatchManifest,
) -> dict[str, object]:
    env = os.environ.copy()
    env['PYTHONPATH'] = str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    _run_logged(
        [
            sys.executable,
            '-X',
            'utf8',
            '-m',
            'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
            '--inventory',
            inventory_path,
            '--layer',
            candidate_dir,
            '--stock',
            stock_path,
            '--output',
            out / 'audit-verified',
        ],
        ROOT,
        out / 'audit.log',
        env=env,
    )
    verified = _read_json(out / 'audit-verified/mapped-dispositions.json')
    require(
        isinstance(verified, list)
        and len(verified) == len(baseline_mapped) == CANONICAL_COUNT,
        '候选对账行数异常',
    )
    assert isinstance(verified, list)

    by_index = {item.index: item for item in manifest.approved_items}
    changed_indexes: list[int] = []
    for idx, (before, after, orig) in enumerate(
        zip(baseline_mapped, verified, canonical, strict=True)
    ):
        require(
            [before.get(k) for k in FIELDS] == [after.get(k) for k in FIELDS] == orig,
            f'#{idx}: canonical 七字段漂移',
        )
        item = by_index.get(idx)
        if item is not None:
            require(
                before['resolution']['status'] == 'pending',
                f'#{idx}: 候选写入前基线状态非 pending',
            )
            expected_row = dict(before) | {
                'resolution': {
                    'status': 'verified_write',
                    'target': ['csv', RULES, item.key],
                    'additional_targets': [],
                }
            }
            require(after == expected_row, f'#{idx}: 正式对账结果偏离预期')
            changed_indexes.append(idx)
        else:
            require(after == before, f'#{idx}: 非本批条目状态意外变化')

    require(
        set(changed_indexes) == set(by_index),
        '正式对账转 verified 的条目集合不等于固定 74 条',
    )
    summary = _read_json(out / 'audit-verified/summary.json')
    assert isinstance(summary, dict)
    return summary


def run_replay(output: Path) -> Path:
    out = output.resolve()
    temp = Path(os.environ['TEMP']).resolve()
    require(
        out != temp and out.is_relative_to(temp) and not out.exists(),
        '输出必须是 TEMP 下尚不存在的新目录',
    )
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = _snapshot_anchors(ptr, use_ptr)

    layer = Path(start['data'])
    audit = Path(start['audit'])
    use = Path(start['use'])
    jars = Path(start['formal']) / 'reviewed'

    inventory_path = use / 'data-inventory-checked/data-audit.json'
    mapped_path = audit / 'mapped-dispositions.json'
    changes_path = layer / 'changes.json'

    canonical = _read_json(inventory_path)
    mapped = _read_json(mapped_path)
    changes = _read_json(changes_path)
    assert (
        isinstance(canonical, list)
        and isinstance(mapped, list)
        and isinstance(changes, dict)
    )
    require(len(canonical) == len(mapped) == CANONICAL_COUNT, '完整台账行数漂移')

    stock_path = Path(changes['stock']).resolve(strict=True)
    core = stock_path.parents[2]
    java = (core.parent / 'jre/bin/java.exe').resolve(strict=True)
    baseline_rules_path = layer / 'overlay' / RULES
    old_path = ROOT / 'original' / RULES
    donor_path = ROOT / 'localization' / RULES
    game_path = ROOT / 'game data' / RULES
    overlay_files = _files_in(layer / 'overlay')
    require(len(overlay_files) == OVERLAY_FILE_COUNT, '基线 overlay 文件数不是 674')

    guarded_files = [
        ptr / 'checked-data-layer-pointer.txt',
        ptr / 'checked-data-audit-pointer.txt',
        use_ptr,
        use / 'latest-formal-v3-replay.txt',
        inventory_path,
        mapped_path,
        layer / 'verified-mapped.json',
        changes_path,
        stock_path,
        old_path,
        donor_path,
        game_path,
        SCRIPTS_DIR / 'VerifyAddTextSmall.java',
        SCRIPTS_DIR / 'VerifyRc9DisplayBodyReadback.java',
        *(jars / name for name in REVIEWED_JARS),
        *core.glob('*.jar'),
        *overlay_files.values(),
        *(
            p
            for module in tuple(sys.modules.values())
            if (name := getattr(module, '__file__', None)) is not None
            and (p := Path(name)).is_relative_to(ROOT)
            and p.is_file()
        ),
    ]
    fingerprints = {p: hashlib.sha256(p.read_bytes()).digest() for p in guarded_files}
    core_jars = set(core.glob('*.jar'))

    manifest = load_manifest()
    old_raw, donor_raw, stock_raw, base_raw, game_raw = (
        read_rules_file(p)
        for p in (old_path, donor_path, stock_path, baseline_rules_path, game_path)
    )
    old_rows, donor_rows, stock_rows, base_rows, game_rows = map(
        rule_rows, (old_raw, donor_raw, stock_raw, base_raw, game_raw)
    )
    require(old_rows == game_rows, 'RC8 original 与 game data/rules.csv 不一致')

    for item in manifest.approved_items:
        verify_canonical_binding(item, canonical[item.index], mapped[item.index])
        verify_live_candidate_row(
            item,
            stock_rows[item.rule_id],
            base_rows[item.rule_id],
            old_rows[item.rule_id],
            donor_rows[item.rule_id],
        )

    for hold in manifest.held_items:
        require(
            mapped[hold.index]['key'] == hold.key
            and mapped[hold.index]['resolution']['status'] == 'pending',
            f'留审行 #{hold.index} {hold.key} 状态异常',
        )

    patch_result = apply_display_batch(base_raw, stock_raw, manifest)
    patched_rows = rule_rows(patch_result.patched_csv)

    # Confirm 49 held rows, #4551, and Volturn #1736/#1737/#1738 stay untouched.
    untouched_keys = {
        *(h.key for h in manifest.held_items),
        'rules.csv#CMSNTextSuitedPart1_persean$text',
        'rules.csv#lppVolturnShrineOption$options',
        'rules.csv#lppVolturnShrineOptionAgain$options',
        'rules.csv#lppVolturnShrineOptionPostLPP$options',
    }
    for key in untouched_keys:
        rid_part, field_part = key.removeprefix('rules.csv#').rsplit('$', 1)
        if rid_part in base_rows:
            require(
                patched_rows[rid_part][field_part] == base_rows[rid_part][field_part],
                f'非本批条目 {key} 在候选中被修改',
            )
        else:
            require(
                rid_part not in patched_rows,
                f'非本批缺失条目 {key} 被意外写入候选',
            )

    prior_ledger, prior_keys = read_base(layer, expected_counts=None)
    added_key_pairs = {(RULES, item.key) for item in manifest.approved_items}
    require(not (prior_keys & added_key_pairs), '基线台账已包含本批写入键')
    firstpass_count = _verify_firstpass_writes(
        changes,
        base_rows,
        patched_rows,
        {item.key for item in manifest.approved_items},
    )

    out.mkdir(parents=False, exist_ok=False)
    candidate = out / 'candidate'
    shutil.copytree(layer / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patch_result.patched_csv.encode('utf-8', 'surrogateescape')
    )

    copied_files = _files_in(candidate / 'overlay')
    require(
        len(copied_files) == OVERLAY_FILE_COUNT
        and copied_files.keys() == overlay_files.keys(),
        '候选 overlay 文件集合偏离 674',
    )
    changed_files = [
        k
        for k in copied_files
        if copied_files[k].read_bytes() != overlay_files[k].read_bytes()
    ]
    require(changed_files == [RULES], f'文件差分不止 rules.csv：{changed_files}')

    _write_json(
        candidate / 'verified-mapped.json',
        prior_ledger + list(patch_result.added_receipts),
    )
    _write_json(candidate / 'result.json', list(patch_result.added_receipts))
    shutil.copyfile(changes_path, candidate / 'changes.json')
    require(
        (candidate / 'changes.json').read_bytes() == changes_path.read_bytes(),
        'changes.json 未保持字节一致',
    )

    jar_summary = _verify_jar_readback(
        out,
        java,
        core,
        jars,
        stock_path,
        baseline_rules_path,
        candidate / 'overlay' / RULES,
        stock_rows,
        base_rows,
        patch_result.sites_tsv_rows,
    )
    audit_summary = _verify_formal_audit(
        out, inventory_path, candidate, stock_path, mapped, canonical, manifest
    )

    end = _snapshot_anchors(ptr, use_ptr)
    require(end == start, f'起止锚点漂移：{start} != {end}')
    require(
        _files_in(layer / 'overlay').keys() == overlay_files.keys()
        and set(core.glob('*.jar')) == core_jars
        and all(
            hashlib.sha256(p.read_bytes()).digest() == h
            for p, h in fingerprints.items()
        ),
        '运行期间输入文件指纹发生漂移',
    )

    _write_json(
        out / 'evidence.json',
        {
            'anchors_start': start,
            'anchors_end': end,
            'anchors_unchanged': True,
            'stock': str(stock_path),
            'overlay_files': len(copied_files),
            'firstpass_writes': firstpass_count,
            'canonical_rows': len(canonical),
            'batch_counts': {
                'options_approved': len(manifest.approved_options),
                'options_held': len(manifest.held_options),
                'text_approved': len(manifest.approved_text),
                'text_held': len(manifest.held_text),
                'total_written': len(manifest.approved_items),
            },
            'jar_readback': jar_summary,
            'audit_summary': audit_summary,
        },
    )
    (out / 'SUCCESS').write_text(
        'All 74-row display batch gates passed.\n', encoding='utf-8'
    )
    print(
        f'PASS 74 display fields (42 text + 32 options), 674 files, '
        f'17847 audit rows, 2039 firstpass writes: {out}'
    )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--output', required=True, type=Path, help='TEMP 下新的输出目录'
    )
    args = parser.parse_args()
    try:
        run_replay(args.output)
    except (OSError, ValueError, csv.Error, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
