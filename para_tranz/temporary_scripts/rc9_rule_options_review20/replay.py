"""Dynamic-anchor replay, audit, native probes, and 8-group controls for review20."""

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
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import (
    load_text40_manifest,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS, anchors
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .guards import verify_canonical_binding, verify_live_candidate_rows
from .manifest import (
    Review20Manifest,
    load_manifest,
    require,
    verify_cleaned_option_skeleton,
)
from .patcher import apply_options_batch

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
SCRIPTS_DIR = ROOT / 'para_tranz/temporary_scripts'
REVIEWED_JARS = (
    'starfarer_obf.jar',
    'starfarer.api.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)
HISTORICAL_FIRSTPASS_COUNT = 2039
BASELINE_RECEIPT_COUNT = 16409
CANONICAL_COUNT = 17847
OVERLAY_FILE_COUNT = 674
EXPECTED_RULE_COUNT = 10627
EXPECTED_STOCK_TO_BASE_CHANGES = 11321
EXPECTED_BASELINE_SUMMARY: dict[str, Any] = {
    'total': CANONICAL_COUNT,
    'write_receipts': BASELINE_RECEIPT_COUNT,
    'dispositions': {
        'verified_write': 16405,
        'pending': 1408,
        'not_loaded': 24,
        'covered_alias': 9,
        'retain_rc9': 1,
    },
    'pending_inventory_status': {
        'review_rule_action_or_markup': 454,
        'same_key_same_source_candidate': 653,
        'changed_source': 249,
        'missing_key': 52,
    },
}


def _derive_expected_summary(
    baseline_summary: dict[str, Any], manifest: Review20Manifest
) -> dict[str, Any]:
    written = len(manifest.approved)
    retired = len(manifest.retired)
    disp = dict(baseline_summary['dispositions'])
    pend = dict(baseline_summary['pending_inventory_status'])
    disp['verified_write'] += written
    disp['not_loaded'] += retired
    disp['pending'] -= written + retired
    pend['review_rule_action_or_markup'] -= written + retired
    return {
        'total': baseline_summary['total'],
        'write_receipts': baseline_summary['write_receipts'] + written,
        'dispositions': disp,
        'pending_inventory_status': pend,
    }


def _verify_baseline_summary(
    baseline_summary: object,
    mapped: list[dict[str, Any]],
    prior_receipt_count: int,
) -> dict[str, Any]:
    require(
        isinstance(baseline_summary, dict)
        and baseline_summary == EXPECTED_BASELINE_SUMMARY,
        f'基线 summary.json 偏离预期：'
        f'{baseline_summary!r} != {EXPECTED_BASELINE_SUMMARY!r}',
    )
    assert isinstance(baseline_summary, dict)
    require(
        prior_receipt_count == baseline_summary['write_receipts'],
        f'基线物理回执 {prior_receipt_count} 与 summary.json 不符',
    )
    disp_counts: dict[str, int] = {}
    pend_counts: dict[str, int] = {}
    for row in mapped:
        st = row['resolution']['status']
        disp_counts[st] = disp_counts.get(st, 0) + 1
        if st == 'pending':
            inv_st = row['status']
            pend_counts[inv_st] = pend_counts.get(inv_st, 0) + 1
    require(
        disp_counts == baseline_summary['dispositions']
        and pend_counts == baseline_summary['pending_inventory_status'],
        '基线 mapped-dispositions.json 计数与 summary.json 不一致',
    )
    return baseline_summary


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


def _run_logged(
    command: list[object],
    cwd: Path,
    log_path: Path,
    env: dict[str, str] | None = None,
    *,
    check: bool = True,
) -> tuple[int, str]:
    proc = subprocess.run(
        [str(part) for part in command],
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        check=check,
    )
    log_path.write_text(proc.stdout, encoding='utf-8')
    return proc.returncode, proc.stdout


def _verify_firstpass_writes(
    changes: dict,
    base_table: dict[str, dict[str, str]],
    patched_table: dict[str, dict[str, str]],
    batch_keys: set[str],
) -> int:
    writes = changes['writes']
    require(
        len(writes) == HISTORICAL_FIRSTPASS_COUNT
        and len({w['key'] for w in writes}) == HISTORICAL_FIRSTPASS_COUNT
        and not (batch_keys & {w['key'] for w in writes}),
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


def _display_diff_sites(
    before_rows: dict[str, dict[str, str]], after_rows: dict[str, dict[str, str]]
) -> list[tuple[str, str]]:
    require(list(before_rows) == list(after_rows), '规则 ID/顺序不一致')
    sites: list[tuple[str, str]] = []
    for rid, b_row in before_rows.items():
        a_row = after_rows[rid]
        require(b_row.keys() == a_row.keys(), f'{rid}: 列集合不一致')
        for field, b_val in b_row.items():
            if b_val != a_row[field]:
                require(
                    field in ('text', 'options', 'script'),
                    f'{rid}: 存在非显示字段变更 {field}',
                )
                sites.append((rid, field))
    require(bool(sites), '规则差异为空')
    return sites


def _write_sites_tsv(
    path: Path, sites: list[tuple[str, str]] | tuple[tuple[str, str], ...]
) -> None:
    path.write_text(
        ''.join(f'{rid}\t{field}\n' for rid, field in sites), encoding='utf-8'
    )


def _verify_native_probes(
    out: Path,
    java: Path,
    core: Path,
    jars: Path,
    stock_path: Path,
    baseline_path: Path,
    candidate_path: Path,
    stock_rows: dict[str, dict[str, str]],
    base_rows: dict[str, dict[str, str]],
    cand_rows: dict[str, dict[str, str]],
    batch_sites: tuple[tuple[str, str], ...],
) -> tuple[dict[str, object], str]:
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
            DIR / 'Verify20OptionsNative.java',
        ],
        out,
        out / 'compile.log',
    )
    log4j = out / 'log4j.properties'
    log4j.write_text(
        'log4j.rootLogger=WARN, console\n'
        'log4j.appender.console=org.apache.log4j.ConsoleAppender\n'
        'log4j.appender.console.layout=org.apache.log4j.PatternLayout\n'
        'log4j.appender.console.layout.ConversionPattern=%p %m%n',
        encoding='utf-8',
    )
    full_cp = str(cls) + os.pathsep + cp

    def invoke_readback(
        before_csv: Path,
        after_csv: Path,
        sites_tsv: Path,
        scratch_name: str,
        log_name: str,
        expected_line: str,
    ) -> str:
        _, log_text = _run_logged(
            [
                java,
                '-noverify',
                '-Dfile.encoding=UTF-8',
                '-Dlog4j.configuration=' + log4j.as_uri(),
                '-cp',
                full_cp,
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

    stock_base_sites = _display_diff_sites(stock_rows, base_rows)
    stock_cand_sites = _display_diff_sites(stock_rows, cand_rows)
    require(
        len(stock_base_sites) == EXPECTED_STOCK_TO_BASE_CHANGES,
        f'stock->baseline 差分期望 {EXPECTED_STOCK_TO_BASE_CHANGES}，'
        f'实际 {len(stock_base_sites)}',
    )
    require(
        len(stock_cand_sites) == len(stock_base_sites) + len(batch_sites),
        'stock->candidate 差分数量未精确等于 stock->baseline + 8',
    )
    _write_sites_tsv(out / 'stock-to-baseline-sites.tsv', stock_base_sites)
    _write_sites_tsv(out / 'sites8.tsv', batch_sites)
    _write_sites_tsv(out / 'stock-to-candidate-sites.tsv', stock_cand_sites)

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
        out / 'sites8.tsv',
        'scratch-base-cand',
        'native-readback-base-cand.log',
        f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(batch_sites)} display field changes.',
    )
    stock_cand_msg = invoke_readback(
        stock_path,
        candidate_path,
        out / 'stock-to-candidate-sites.tsv',
        'scratch-stock-cand',
        'native-readback-stock-cand.log',
        f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(stock_cand_sites)} display field changes.',
    )

    _, native_log = _run_logged(
        [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            '-Dlog4j.configuration=' + log4j.as_uri(),
            '-cp',
            full_cp,
            'Verify20OptionsNative',
            stock_path,
            candidate_path,
            out / 'scratch-native-20',
        ],
        out,
        out / 'native-20-probes.log',
    )
    warning_lines = [
        line for line in native_log.splitlines() if line.startswith('WARNING:')
    ]
    require(
        len(warning_lines) == 502
        and all(
            re.fullmatch(
                r'WARNING: variable \[\$[^\]]+\] only used once; rule id: \[[^\]]+\]',
                line,
            )
            for line in warning_lines
        )
        and not re.search(r'(?i)\bWARN\b|exception|\bERROR\b', native_log)
        and 'ALL NATIVE PROBES PASSED' in native_log,
        f'Verify20OptionsNative 失败或出现未预期告警：{native_log.strip()}',
    )

    return (
        {
            'stock_to_baseline': stock_base_msg,
            'baseline_to_candidate': base_cand_msg,
            'stock_to_candidate': stock_cand_msg,
            'stock_to_baseline_changes': len(stock_base_sites),
            'baseline_to_candidate_changes': len(batch_sites),
            'stock_to_candidate_changes': len(stock_cand_sites),
            'verify20_native_probes': 'ALL NATIVE PROBES PASSED',
        },
        full_cp,
    )


def _verify_formal_audit(
    out: Path,
    inventory_path: Path,
    candidate_dir: Path,
    stock_path: Path,
    baseline_mapped: list[dict],
    canonical: list[list],
    manifest: Review20Manifest,
    expected_summary: dict[str, Any],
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

    approved_by_idx = {item.index: item for item in manifest.approved}
    retired_by_idx = {item.index: item for item in manifest.retired}
    changed_approved: list[int] = []
    changed_retired: list[int] = []
    for idx, (before, after, orig) in enumerate(
        zip(baseline_mapped, verified, canonical, strict=True)
    ):
        require(
            [before.get(k) for k in FIELDS] == [after.get(k) for k in FIELDS] == orig,
            f'#{idx}: canonical 七字段漂移',
        )
        if idx in approved_by_idx:
            item = approved_by_idx[idx]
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
            changed_approved.append(idx)
        elif idx in retired_by_idx:
            require(
                before['resolution']['status'] == 'pending',
                f'#{idx}: 核销前基线状态非 pending',
            )
            expected_row = dict(before) | {
                'resolution': {
                    'status': 'not_loaded',
                    'target': None,
                    'additional_targets': [],
                }
            }
            require(after == expected_row, f'#{idx}: 核销对账结果偏离预期')
            changed_retired.append(idx)
        else:
            require(after == before, f'#{idx}: 非本批条目状态意外变化')

    require(
        set(changed_approved) == set(approved_by_idx)
        and set(changed_retired) == set(retired_by_idx),
        '正式对账变化集合不等于 8 写入 + 3 核销',
    )
    summary = _read_json(out / 'audit-verified/summary.json')
    require(
        summary == expected_summary,
        f'对账汇总不均衡：{summary!r} != {expected_summary!r}',
    )
    assert isinstance(summary, dict)
    return summary


def _verify_targeted_controls(
    out: Path,
    java: Path,
    jars: Path,
    full_cp: str,
    baseline_path: Path,
    patched_raw: str,
    base_raw: str,
    stock_raw: str,
    manifest: Review20Manifest,
) -> dict[str, int]:
    """Run 8 targeted positive/negative control groups in TEMP without touching live."""
    from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
        RELOCATED,
        known_closures,
        reconcile,
        rule_key,
        verify_comment_only_options_retirement,
        verify_rule_receipts,
    )
    from para_tranz.temporary_scripts.migrate_data_batch import Candidate

    ctrl_dir = out / 'controls'
    ctrl_dir.mkdir()

    # Positive 1: reverse apply in TEMP recovers baseline bytes identically.
    rev_target = ctrl_dir / 'reverse-recovered-rules.csv'
    patched_rows = rule_rows(patched_raw)
    base_rows = rule_rows(base_raw)
    stock_rows = rule_rows(stock_raw)
    from para_tranz.temporary_scripts.migrate_data_batch import csv_sites, splice
    from para_tranz.temporary_scripts.rule_options_first_batch import rule_csv_token

    from .patcher import OPTION_ITEM

    cand_sites = csv_sites(patched_raw, RULES, OPTION_ITEM)
    base_sites = csv_sites(base_raw, RULES, OPTION_ITEM)
    rev_edits = [
        (
            cand_sites[item.key],
            base_raw[base_sites[item.key].start : base_sites[item.key].end],
        )
        for item in manifest.approved
    ]
    rev_raw = splice(patched_raw, rev_edits)
    rev_target.write_bytes(rev_raw.encode('utf-8', 'surrogateescape'))
    require(
        rev_target.read_bytes() == baseline_path.read_bytes(),
        'TEMP 逆向切片还原未达到逐字节一致',
    )

    # Positive 2: idempotent replay yields 0 changes.
    replay_result = apply_options_batch(
        patched_raw, stock_raw, manifest, allow_already_applied=True
    )
    require(
        replay_result.patched_csv == patched_raw
        and not replay_result.changes
        and len(replay_result.already_applied) == 8,
        '重放幂等校验失败',
    )

    # Negative groups:
    by_idx = {item.index: item for item in manifest.approved}
    negatives: list[tuple[str, str, str]] = [
        (
            'comment_translated_1358',
            by_idx[1358].expected_options,
            '#0:tOff_notFirstTimeCont:继续\ncutCommLinkNoText:继续',
        ),
        (
            'comment_translated_2089',
            by_idx[2089].expected_options,
            by_idx[2089].candidate_options.replace(
                'With my fleet, how can you stop me?', '你要怎样阻止我和我的舰队？'
            ),
        ),
        (
            'stray_left_brace_2634',
            by_idx[2634].expected_options,
            by_idx[2634].candidate_options.replace('3,000', '{3,000'),
        ),
        (
            'stray_right_brace_13112',
            by_idx[13112].expected_options,
            by_idx[13112].candidate_options.replace('100,000，', '100,000}，'),
        ),
        (
            'drop_trailing_newline_8062',
            by_idx[8062].expected_options,
            by_idx[8062].candidate_options.rstrip('\n'),
        ),
        (
            'mutate_option_id_2645',
            by_idx[2645].expected_options,
            'lke_mazBarBribe6kOffer:"6,000 星币，然后呢？"',
        ),
        (
            'noop_identical_source',
            by_idx[2645].expected_options,
            by_idx[2645].expected_options,
        ),
    ]
    for name, src, bad_dst in negatives:
        try:
            verify_cleaned_option_skeleton(src, bad_dst, context=name)
        except ValueError:
            continue
        raise ValueError(f'负控未拦截：{name}')

    # Negative: VerifyRc9DisplayBodyReadback rejects undeclared edit (#4713).
    bad_raw = patched_raw.replace(
        '(dev)RACA_override:Remove the AI core [dev mode only]',
        '(dev)RACA_override:移除 AI 核心 [仅限开发者模式]',
    )
    require(bad_raw != patched_raw, '负控 #4713 替换模板未命中')
    bad_csv = ctrl_dir / 'bad-undeclared-4713.csv'
    bad_csv.write_bytes(bad_raw.encode('utf-8', 'surrogateescape'))
    rc, _ = _run_logged(
        [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            '-Dlog4j.configuration=' + (out / 'log4j.properties').as_uri(),
            '-cp',
            full_cp,
            'VerifyRc9DisplayBodyReadback',
            baseline_path,
            bad_csv,
            out / 'sites8.tsv',
            jars / 'starfarer_obf.jar',
            ctrl_dir / 'scratch-bad-4713',
        ],
        out,
        ctrl_dir / 'bad-4713.log',
        check=False,
    )
    require(rc != 0, '负控未拦截未声明的 #4713 篡改')

    # Negative: 3 comment-only active rules cannot be uncommented/emptied/receipted.
    for retired in manifest.retired:
        bad_active = {k: dict(v) for k, v in patched_rows.items()}
        bad_active[retired.rule_id]['options'] += '\nfake_opt:Injected'
        try:
            verify_comment_only_options_retirement(stock_rows, bad_active, set())
        except ValueError:
            pass
        else:
            raise ValueError(f'负控未拦截活跃区填入选项：{retired.rule_id}')

        bad_empty = {k: dict(v) for k, v in patched_rows.items()}
        bad_empty[retired.rule_id]['options'] = ''
        try:
            verify_comment_only_options_retirement(stock_rows, bad_empty, set())
        except ValueError:
            pass
        else:
            raise ValueError(f'负控未拦截写空新文：{retired.rule_id}')

        try:
            verify_comment_only_options_retirement(
                stock_rows, patched_rows, {retired.canonical_key}
            )
        except ValueError:
            pass
        else:
            raise ValueError(f'负控未拦截核销条目写入回执：{retired.rule_id}')

        # Also check verify_rule_receipts & token splicing invariants.
        _ = rule_csv_token(
            base_raw[
                base_sites[by_idx[8062].key].start : base_sites[by_idx[8062].key].end
            ],
            base_sites[by_idx[8062].key].value,
            by_idx[8062].candidate_options,
        )

    # Check reconcile rejects writing to any of the 3 not_loaded closures.
    closures = known_closures()
    for retired in manifest.retired:
        require(
            retired.canonical_key in closures
            and retired.canonical_key not in RELOCATED,
            f'{retired.key}: 未正确登记为 not_loaded 核销',
        )
        toy_inv = {
            retired.canonical_key: Candidate(
                'csv',
                RULES,
                retired.key,
                'review_rule_action_or_markup',
                retired.expected_options,
                retired.old_translation,
                retired.expected_options,
            )
        }
        try:
            reconcile(
                toy_inv,
                {retired.canonical_key},
                {},
                {retired.canonical_key: closures[retired.canonical_key]},
            )
        except ValueError:
            continue
        raise ValueError(f'reconcile 未拦截对已核销键写入回执：{retired.key}')

    # Confirm verify_rule_receipts catches tampered #13112 script or held row edit.
    bad_13112 = {k: dict(v) for k, v in patched_rows.items()}
    bad_13112['gaDHOvisitElekAltIntroBusiness100k']['script'] = 'Highlight "100,000"'
    try:
        verify_rule_receipts(
            base_rows,
            bad_13112,
            {item.canonical_key for item in manifest.approved},
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截 #13112 Highlight 脚本篡改')

    # Check #1738 stays untouched and absent.
    require(
        rule_key('lppVolturnShrineOptionPostLPP', 'options') not in closures
        and 'lppVolturnShrineOptionPostLPP' not in patched_rows,
        '#1738 Volturn PostLPP 状态异常',
    )

    return {'positive_controls': 2, 'negative_controls': len(negatives) + 1 + 9 + 1}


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
    baseline_summary_path = audit / 'summary.json'
    changes_path = layer / 'changes.json'

    canonical = _read_json(inventory_path)
    mapped = _read_json(mapped_path)
    baseline_summary_raw = _read_json(baseline_summary_path)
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
        baseline_summary_path,
        layer / 'verified-mapped.json',
        changes_path,
        stock_path,
        old_path,
        donor_path,
        game_path,
        SCRIPTS_DIR / 'VerifyAddTextSmall.java',
        SCRIPTS_DIR / 'VerifyRc9DisplayBodyReadback.java',
        DIR / 'Verify20OptionsNative.java',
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

    verify_canonical_binding(manifest, canonical, mapped)
    verify_live_candidate_rows(manifest, stock_rows, base_rows, old_rows, donor_rows)

    patch_result = apply_options_batch(base_raw, stock_raw, manifest)
    patched_rows = rule_rows(patch_result.patched_csv)

    # Confirm 9 held, 3 retired, Volturn #1736-#1738, #4551, and #13089 stay untouched.
    untouched_keys = {
        *(h.key for h in manifest.held),
        *(r.key for r in manifest.retired),
        'rules.csv#CMSNTextSuitedPart1_persean$text',
        'rules.csv#lppVolturnShrineOption$options',
        'rules.csv#lppVolturnShrineOptionAgain$options',
        'rules.csv#lppVolturnShrineOptionPostLPP$options',
        'rules.csv#gaDHOvisitElekIntroz$options',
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
    baseline_summary = _verify_baseline_summary(
        baseline_summary_raw, mapped, len(prior_ledger)
    )
    expected_summary = _derive_expected_summary(baseline_summary, manifest)

    # Preserve text40 9 real writes and 31 holds alongside Volturn/Elek/ZGR/firstpass.
    text40_manifest = load_text40_manifest()
    review20_keys = {
        *(item.key for item in manifest.approved),
        *(item.key for item in manifest.retired),
        *(item.key for item in manifest.held),
    }
    for t_item in text40_manifest.approved:
        require(
            t_item.key not in review20_keys
            and (RULES, t_item.key) in prior_keys
            and base_rows[t_item.rule_id]['text'] == t_item.approved_value
            and patched_rows[t_item.rule_id]['text'] == t_item.approved_value,
            f'text40 已写正文未保持实值：{t_item.key}',
        )
    for t_hold in text40_manifest.held:
        require(
            t_hold.key not in review20_keys
            and (RULES, t_hold.key) not in prior_keys
            and base_rows[t_hold.rule_id]['text']
            == patched_rows[t_hold.rule_id]['text']
            == stock_rows[t_hold.rule_id]['text'],
            f'text40 留审条目被意外修改：{t_hold.key}',
        )

    added_key_pairs = {(RULES, item.key) for item in manifest.approved}
    require(not (prior_keys & added_key_pairs), '基线台账已包含本批写入键')
    retired_key_pairs = {(RULES, r.key) for r in manifest.retired}
    require(not (prior_keys & retired_key_pairs), '基线台账已包含核销键')
    firstpass_count = _verify_firstpass_writes(
        changes,
        base_rows,
        patched_rows,
        {item.key for item in (*manifest.approved, *manifest.retired, *manifest.held)},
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

    jar_summary, full_cp = _verify_native_probes(
        out,
        java,
        core,
        jars,
        stock_path,
        baseline_rules_path,
        candidate / 'overlay' / RULES,
        stock_rows,
        base_rows,
        patched_rows,
        patch_result.sites_tsv_rows,
    )
    audit_summary = _verify_formal_audit(
        out,
        inventory_path,
        candidate,
        stock_path,
        mapped,
        canonical,
        manifest,
        expected_summary,
    )
    controls_summary = _verify_targeted_controls(
        out,
        java,
        jars,
        full_cp,
        baseline_rules_path,
        patch_result.patched_csv,
        base_raw,
        stock_raw,
        manifest,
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
            'prior_receipts': len(prior_ledger),
            'firstpass_writes': firstpass_count,
            'text40_preserved_writes': len(text40_manifest.approved),
            'canonical_rows': len(canonical),
            'batch_counts': {
                'written': len(manifest.approved),
                'retired_not_loaded': len(manifest.retired),
                'held_pending': len(manifest.held),
            },
            'jar_readback': jar_summary,
            'audit_summary': audit_summary,
            'controls': controls_summary,
        },
    )
    (out / 'SUCCESS').write_text(
        'All review20 8-write + 3-retirement + 9-hold gates passed.\n',
        encoding='utf-8',
    )
    print(
        f'PASS review20 (8 write + 3 not_loaded + 9 pending), '
        f'{len(copied_files)} files, '
        f'{len(canonical)} audit rows, {audit_summary["write_receipts"]} receipts, '
        f'{firstpass_count} firstpass writes: {out}'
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
