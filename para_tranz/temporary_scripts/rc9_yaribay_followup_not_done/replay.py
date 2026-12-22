"""Dynamic-anchor replay, native verification, and audit candidate for #9806."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    YARIBAY_FOLLOWUP_RETIRED_RULE,
    YARIBAY_FOLLOWUP_SHARED_EXITS,
    YARIBAY_FOLLOWUP_SUCCESSOR_RULE,
    known_closures,
    reconcile,
    rule_key,
    verify_rule_receipts,
    verify_yaribay_followup_not_done_retirement,
)
from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
    load_manifest as load_review20_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import (
    load_text40_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_text_second40.manifest import (
    load_second40_manifest,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS, anchors
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
SCRIPTS_DIR = ROOT / 'para_tranz/temporary_scripts'
REVIEWED_JARS = (
    'starfarer_obf.jar',
    'starfarer.api.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)
CANONICAL_COUNT = 17847
OVERLAY_FILE_COUNT = 674
EXPECTED_RULE_COUNT = 10627
EXPECTED_STOCK_TO_CANDIDATE_CHANGES = 11333
TARGET_INDEX = 9806
TARGET_KEY = 'rules.csv#YaribayFollowupNotDone$options'
OTHER_8_MISSING_INDEXES = (5259, 9615, 9616, 9618, 9619, 9805, 9825, 9826)
EXPECTED_BASELINE_SUMMARY: dict[str, Any] = {
    'total': CANONICAL_COUNT,
    'write_receipts': 16421,
    'dispositions': {
        'verified_write': 16417,
        'pending': 1393,
        'not_loaded': 27,
        'covered_alias': 9,
        'retain_rc9': 1,
    },
    'pending_inventory_status': {
        'review_rule_action_or_markup': 443,
        'same_key_same_source_candidate': 649,
        'changed_source': 249,
        'missing_key': 52,
    },
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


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
        check=False,
    )
    log_path.write_text(proc.stdout, encoding='utf-8')
    if check and proc.returncode != 0:
        raise subprocess.CalledProcessError(
            proc.returncode, proc.args, output=proc.stdout
        )
    return proc.returncode, proc.stdout


def _derive_expected_summary(baseline_summary: dict[str, Any]) -> dict[str, Any]:
    disp = dict(baseline_summary['dispositions'])
    pend = dict(baseline_summary['pending_inventory_status'])
    disp['not_loaded'] += 1
    disp['pending'] -= 1
    pend['missing_key'] -= 1
    return {
        'total': baseline_summary['total'],
        'write_receipts': baseline_summary['write_receipts'],
        'dispositions': disp,
        'pending_inventory_status': pend,
    }


def _verify_baseline_state(
    baseline_summary: object,
    mapped: list[dict[str, Any]],
    canonical: list[list[Any]],
    prior_ledger: list[Any],
    prior_keys: set[tuple[str, str]],
    stock_rows: dict[str, dict[str, str]],
    base_rows: dict[str, dict[str, str]],
) -> dict[str, Any]:
    require(
        isinstance(baseline_summary, dict)
        and baseline_summary == EXPECTED_BASELINE_SUMMARY,
        f'基线 summary.json 偏离预期：'
        f'{baseline_summary!r} != {EXPECTED_BASELINE_SUMMARY!r}',
    )
    assert isinstance(baseline_summary, dict)
    require(
        len(prior_ledger) == baseline_summary['write_receipts'],
        f'基线物理回执 {len(prior_ledger)} 与 summary.json 不符',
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

    # Verify target #9806 in canonical inventory & baseline audit.
    canon_9806 = [
        normalize(v) if isinstance(v, str) else v for v in canonical[TARGET_INDEX]
    ]
    require(
        canon_9806
        == [
            'csv',
            RULES,
            TARGET_KEY,
            'missing_key',
            'cutCommLink:Cut the comm link',
            'cutCommLink:切断通讯链接',
            None,
        ],
        f'#{TARGET_INDEX} canonical 记录偏离预期：{canon_9806!r}',
    )
    mapped_9806 = mapped[TARGET_INDEX]
    require(
        mapped_9806['key'] == TARGET_KEY
        and mapped_9806['status'] == 'missing_key'
        and mapped_9806['resolution']
        == {'status': 'pending', 'target': None, 'additional_targets': []},
        f'#{TARGET_INDEX} 基线审计状态异常：{mapped_9806!r}',
    )
    require((RULES, TARGET_KEY) not in prior_keys, f'基线回执意外包含 {TARGET_KEY}')

    # Verify the other 8 keys from 309a7992 remain pending.
    for idx in OTHER_8_MISSING_INDEXES:
        require(
            mapped[idx]['status'] == 'missing_key'
            and mapped[idx]['resolution']['status'] == 'pending',
            f'非本批条目 #{idx} 基线状态异常：{mapped[idx]!r}',
        )

    # Verify text40 batch (9 writes + 31 holds) is preserved.
    text40 = load_text40_manifest()
    for item in text40.approved:
        require(
            (RULES, item.key) in prior_keys
            and base_rows[item.rule_id]['text'] == item.approved_value
            and mapped[item.index]['resolution']['status'] == 'verified_write',
            f'text40 已写条目 #{item.index} {item.key} 未保留',
        )
    for hold in text40.held:
        require(
            (RULES, hold.key) not in prior_keys
            and base_rows[hold.rule_id]['text'] == stock_rows[hold.rule_id]['text']
            and mapped[hold.index]['resolution']['status'] == 'pending',
            f'text40 暂挂条目 #{hold.index} {hold.key} 未保留',
        )

    # Verify recent review20 batch (8 writes + 3 closures + 9 holds) is preserved.
    review20 = load_review20_manifest()
    for item in review20.approved:
        require(
            (RULES, item.key) in prior_keys
            and base_rows[item.rule_id]['options'] == item.candidate_options
            and mapped[item.index]['resolution']['status'] == 'verified_write',
            f'review20 已写条目 #{item.index} {item.key} 未保留',
        )
    for retired in review20.retired:
        require(
            (RULES, retired.key) not in prior_keys
            and base_rows[retired.rule_id]['options'] == retired.expected_options
            and mapped[retired.index]['resolution']['status'] == 'not_loaded',
            f'review20 核销条目 #{retired.index} {retired.key} 未保留',
        )
    for hold in review20.held:
        require(
            (RULES, hold.key) not in prior_keys
            and base_rows[hold.rule_id]['options'] == hold.expected_options
            and mapped[hold.index]['resolution']['status'] == 'pending',
            f'review20 暂挂条目 #{hold.index} {hold.key} 未保留',
        )

    # Verify second40 batch (4 writes + 36 holds) is preserved.
    second40 = load_second40_manifest()
    for item in second40.approved:
        require(
            (RULES, item.key) in prior_keys
            and base_rows[item.rule_id]['text'] == item.approved_value
            and mapped[item.index]['resolution']['status'] == 'verified_write',
            f'second40 已写条目 #{item.index} {item.key} 未保留',
        )
    for hold in second40.held:
        require(
            (RULES, hold.key) not in prior_keys
            and base_rows[hold.rule_id]['text'] == hold.rc9_target
            and mapped[hold.index]['resolution']['status'] == 'pending',
            f'second40 暂挂条目 #{hold.index} {hold.key} 未保留',
        )

    # Verify #9805 successor body text is untouched in baseline.
    require(
        base_rows[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['text']
        == stock_rows[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['text'],
        f'{YARIBAY_FOLLOWUP_SUCCESSOR_RULE}.text 在基线中已被意外修改',
    )
    return baseline_summary


def _verify_cross_version_and_absence(
    old_rows: dict[str, dict[str, str]],
    game_rows: dict[str, dict[str, str]],
    loc_rows: dict[str, dict[str, str]],
    stock_rows: dict[str, dict[str, str]],
    base_rows: dict[str, dict[str, str]],
    overlay_files: dict[str, Path],
    core: Path,
    jars: Path,
) -> dict[str, object]:
    require(old_rows == game_rows, 'RC8 original 与 game data/rules.csv 不一致')
    rc8_row = old_rows.get(YARIBAY_FOLLOWUP_RETIRED_RULE)
    rc8_loc = loc_rows.get(YARIBAY_FOLLOWUP_RETIRED_RULE)
    require(
        rc8_row is not None
        and rc8_loc is not None
        and rc8_row['trigger'] == 'PickGreeting'
        and rc8_row['script'] == 'ShowPersonVisual'
        and rc8_row['options'] == 'cutCommLink:Cut the comm link'
        and rc8_loc['options'] == 'cutCommLink:切断通讯链接',
        'RC8 YaribayFollowupNotDone 原文/译文见证不符',
    )
    assert rc8_row is not None
    # Confirm RC9 stock and overlay do not contain YaribayFollowupNotDone anywhere,
    # and HorusPostGAATGnoDealNag has empty options (cross-version non-comparable slot).
    for name, path in overlay_files.items():
        require(
            b'YaribayFollowupNotDone' not in path.read_bytes(),
            f'overlay 文件仍含 YaribayFollowupNotDone：{name}',
        )
    jar_hits: list[str] = []
    for jar_dir in (core, jars):
        for jp in jar_dir.glob('*.jar'):
            with zipfile.ZipFile(jp, 'r') as zf:
                for entry in zf.namelist():
                    if b'YaribayFollowupNotDone' in zf.read(entry):
                        jar_hits.append(f'{jp.name}:{entry}')
    require(not jar_hits, f'Jar 中仍含 YaribayFollowupNotDone：{jar_hits}')

    nag_stock = stock_rows[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]
    nag_base = base_rows[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]
    require(
        nag_stock == nag_base and nag_stock['options'] == '',
        'HorusPostGAATGnoDealNag 在 RC9 原版/基线状态异常',
    )
    return {
        'rc8_trigger': rc8_row['trigger'],
        'rc8_script': rc8_row['script'],
        'rc8_options': rc8_row['options'],
        'rc9_successor_id': YARIBAY_FOLLOWUP_SUCCESSOR_RULE,
        'rc9_successor_trigger': nag_stock['trigger'],
        'rc9_successor_options': nag_stock['options'],
        'rc9_overlay_and_jar_hits': 0,
        'cross_version_non_comparable': (
            'RC8 YaribayFollowupNotDone is PickGreeting (ShowPersonVisual, '
            'no PopulateOptions) with local cutCommLink; RC9 deleted it, '
            'routes Horus greetings via FireAll PopulateOptions, uses '
            'empty-options HorusPostGAATGnoDealNag with 3-day cooldown, and '
            'delegates exits to shared convOptionLeave / convOptionLeavePolite.'
        ),
    }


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


def _verify_native_probes(
    out: Path,
    java: Path,
    core: Path,
    jars: Path,
    stock_path: Path,
    baseline_path: Path,
    candidate_path: Path,
    stock_rows: dict[str, dict[str, str]],
    cand_rows: dict[str, dict[str, str]],
) -> dict[str, object]:
    cls = out / 'classes'
    cls.mkdir()
    reviewed = [jars / name for name in REVIEWED_JARS]
    stock_cp = os.pathsep.join([str(cls), *(str(p) for p in core.glob('*.jar'))])
    reviewed_cp = os.pathsep.join(
        [
            str(cls),
            *(str(p) for p in reviewed),
            *(str(p) for p in core.glob('*.jar') if p.name not in REVIEWED_JARS),
        ]
    )
    javac_exe = shutil.which('javac') or 'javac'
    _run_logged(
        [
            javac_exe,
            '-J-Dfile.encoding=UTF-8',
            '--release',
            '17',
            '-encoding',
            'UTF-8',
            '-cp',
            stock_cp,
            '-d',
            cls,
            SCRIPTS_DIR / 'VerifyAddTextSmall.java',
            SCRIPTS_DIR / 'VerifyRc9DisplayBodyReadback.java',
            DIR / 'VerifyYaribayFollowupNotDoneNative.java',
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

    stock_cand_sites = _display_diff_sites(stock_rows, cand_rows)
    require(
        len(stock_cand_sites) == EXPECTED_STOCK_TO_CANDIDATE_CHANGES,
        f'stock->candidate 差分期望 {EXPECTED_STOCK_TO_CANDIDATE_CHANGES}，'
        f'实际 {len(stock_cand_sites)}',
    )
    sites_tsv = out / 'stock-to-candidate-sites.tsv'
    sites_tsv.write_text(
        ''.join(f'{rid}\t{field}\n' for rid, field in stock_cand_sites),
        encoding='utf-8',
    )
    _, readback_log = _run_logged(
        [
            java,
            '-noverify',
            '-Dfile.encoding=UTF-8',
            '-Dlog4j.configuration=' + log4j.as_uri(),
            '-cp',
            reviewed_cp,
            'VerifyRc9DisplayBodyReadback',
            stock_path,
            candidate_path,
            sites_tsv,
            jars / 'starfarer_obf.jar',
            out / 'scratch-readback',
        ],
        out,
        out / 'native-readback-stock-cand.log',
    )
    expected_readback = (
        f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(stock_cand_sites)} display field changes.'
    )
    require(
        not re.search(r'(?i)\bWARN\b|exception|\bERROR\b', readback_log)
        and expected_readback in readback_log,
        f'VerifyRc9DisplayBodyReadback 异常：{readback_log.strip()}',
    )

    captured: dict[str, dict[str, Any]] = {}
    warning_counts: dict[str, int] = {}
    for mode, csv_path, expected_jar, cp in (
        ('stock', stock_path, core / 'starfarer_obf.jar', stock_cp),
        ('baseline', baseline_path, jars / 'starfarer_obf.jar', reviewed_cp),
        ('candidate', candidate_path, jars / 'starfarer_obf.jar', reviewed_cp),
    ):
        probe_json = out / f'native-probe-{mode}.json'
        _, probe_log = _run_logged(
            [
                java,
                '-noverify',
                '-Dfile.encoding=UTF-8',
                '-Dlog4j.configuration=' + log4j.as_uri(),
                '-cp',
                cp,
                'VerifyYaribayFollowupNotDoneNative',
                mode,
                csv_path,
                expected_jar,
                probe_json,
                out / f'scratch-probe-{mode}',
            ],
            out,
            out / f'native-probe-{mode}.log',
        )
        warns = [line for line in probe_log.splitlines() if line.startswith('WARNING:')]
        var_warn_re = re.compile(
            r'WARNING: variable \[\$[^\]]+\] only used once; rule id: \[[^\]]+\]'
        )
        require(
            len(warns) == 502
            and all(var_warn_re.fullmatch(line) for line in warns)
            and not re.search(r'(?i)\bWARN\b|exception|\bERROR\b', probe_log)
            and f'PASS {mode}:' in probe_log,
            f'原生探针 {mode} 异常：{probe_log.strip()}',
        )
        warning_counts[mode] = len(warns)
        data = _read_json(probe_json)
        assert isinstance(data, dict)
        captured[mode] = data

    # Baseline and candidate probes must agree on every byte except the mode field.
    base_cmp = dict(captured['baseline']) | {'mode': 'cmp'}
    cand_cmp = dict(captured['candidate']) | {'mode': 'cmp'}
    require(base_cmp == cand_cmp, 'baseline 与 candidate 原生探针输出不一致')
    # Stock and candidate control traces must agree identically.
    for scene_name in (
        'horus-nag-standard-leave',
        'horus-nag-polite-leave',
        'horus-nag-standoff-suppressed',
    ):
        s_scene = captured['stock']['scenes'][scene_name]
        c_scene = captured['candidate']['scenes'][scene_name]
        require(
            s_scene['trace'] == c_scene['trace']
            and s_scene['matched_pop_runs'] == c_scene['matched_pop_runs']
            and s_scene['greeting_winner'] == c_scene['greeting_winner']
            and s_scene['end_rule'] == c_scene['end_rule'],
            f'stock 与 candidate 在 {scene_name} 控制轨迹不一致',
        )
    require(
        captured['stock']['nag_text']
        == captured['baseline']['nag_text']
        == captured['candidate']['nag_text'],
        'HorusPostGAATGnoDealNag 正文在 stock/baseline/candidate 间不一致',
    )
    require(
        captured['stock']['scenes']['horus-greeting-variants']
        == captured['candidate']['scenes']['horus-greeting-variants'],
        'HorusGreeting* 变体分流在 stock 与 candidate 不一致',
    )
    return {
        'stock_to_candidate_changes': len(stock_cand_sites),
        'readback': readback_log.strip(),
        'load_variable_warnings': warning_counts,
        'rule_count': captured['candidate']['rule_count'],
        'bucket_count': captured['candidate']['bucket_count'],
        'convOptionLeave_zh': captured['candidate']['convOptionLeave_parsed'],
        'convOptionLeavePolite_zh': captured['candidate'][
            'convOptionLeavePolite_parsed'
        ],
    }


def _verify_formal_audit(
    out: Path,
    inventory_path: Path,
    candidate_dir: Path,
    stock_path: Path,
    baseline_mapped: list[dict[str, Any]],
    canonical: list[list[Any]],
    expected_summary: dict[str, Any],
) -> dict[str, Any]:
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

    changed_indexes: list[int] = []
    for idx, (before, after, orig) in enumerate(
        zip(baseline_mapped, verified, canonical, strict=True)
    ):
        require(
            [before.get(k) for k in FIELDS] == [after.get(k) for k in FIELDS] == orig,
            f'#{idx}: canonical 七字段漂移',
        )
        if idx == TARGET_INDEX:
            expected_row = dict(before) | {
                'resolution': {
                    'status': 'not_loaded',
                    'target': None,
                    'additional_targets': [],
                }
            }
            require(after == expected_row, f'#{idx}: #9806 对账结果偏离预期')
            changed_indexes.append(idx)
        else:
            require(after == before, f'#{idx}: 非目标条目状态意外变化')
    require(
        changed_indexes == [TARGET_INDEX],
        f'对账变化集合不等于仅 #9806：{changed_indexes}',
    )
    summary = _read_json(out / 'audit-verified/summary.json')
    require(
        summary == expected_summary,
        f'对账汇总不均衡：{summary!r} != {expected_summary!r}',
    )
    assert isinstance(summary, dict)
    return summary


def _verify_targeted_controls(
    stock_rows: dict[str, dict[str, str]],
    cand_rows: dict[str, dict[str, str]],
    prior_receipts: set[tuple[str, str, str]],
) -> dict[str, int]:
    closures = known_closures()
    retired_key = rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'options')
    nag_opt_key = rule_key(YARIBAY_FOLLOWUP_SUCCESSOR_RULE, 'options')
    require(
        retired_key in closures and retired_key not in RELOCATED,
        '#9806 未登记在 known_closures',
    )

    # Negative 1: invented receipt rejected by reconcile & guard
    toy_inv = {
        retired_key: Candidate(
            'csv',
            RULES,
            TARGET_KEY,
            'missing_key',
            'cutCommLink:Cut the comm link',
            'cutCommLink:切断通讯链接',
            None,
        )
    }
    try:
        reconcile(toy_inv, {retired_key}, {}, {retired_key: closures[retired_key]})
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截 reconcile 对 #9806 写入回执')

    try:
        verify_yaribay_followup_not_done_retirement(
            stock_rows, cand_rows, prior_receipts | {retired_key}, closures=closures
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截守卫对 #9806 凭空回执')

    # Negative 2: invented receipt for HorusPostGAATGnoDealNag$options
    try:
        verify_yaribay_followup_not_done_retirement(
            stock_rows, cand_rows, prior_receipts | {nag_opt_key}, closures=closures
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截新 nag $options 凭空回执')

    # Negative 3: old rule regression
    revived = {k: dict(v) for k, v in cand_rows.items()}
    revived[YARIBAY_FOLLOWUP_RETIRED_RULE] = {
        'id': YARIBAY_FOLLOWUP_RETIRED_RULE,
        'trigger': 'PickGreeting',
        'conditions': '$id == horus_yaribay',
        'script': 'ShowPersonVisual',
        'text': 'old',
        'options': 'cutCommLink:Cut the comm link',
        'notes': '',
    }
    try:
        verify_yaribay_followup_not_done_retirement(
            stock_rows, revived, prior_receipts, closures=closures
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截旧行回归')

    # Negative 4: new nag grows local exit
    nag_local_exit = {k: dict(v) for k, v in cand_rows.items()}
    nag_local_exit[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['options'] = (
        'cutCommLink:切断通讯链接'
    )
    try:
        verify_yaribay_followup_not_done_retirement(
            stock_rows, nag_local_exit, prior_receipts, closures=closures
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截新 nag 生出局部退出')

    # Negative 5: generic leave altered & unreceipted nag text edit
    for rid in YARIBAY_FOLLOWUP_SHARED_EXITS:
        bad_exit = {k: dict(v) for k, v in cand_rows.items()}
        bad_exit[rid]['options'] = '100:cutCommLink:错误'
        try:
            verify_yaribay_followup_not_done_retirement(
                stock_rows, bad_exit, prior_receipts, closures=closures
            )
        except ValueError:
            pass
        else:
            raise ValueError(f'负控未拦截泛用退出改变：{rid}')

    bad_nag_text = {k: dict(v) for k, v in cand_rows.items()}
    bad_nag_text[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['text'] = '未经核准的新正文'
    for fn in (
        lambda: verify_yaribay_followup_not_done_retirement(
            stock_rows, bad_nag_text, prior_receipts, closures=closures
        ),
        lambda: verify_rule_receipts(stock_rows, bad_nag_text, prior_receipts),
    ):
        try:
            fn()
        except ValueError:
            pass
        else:
            raise ValueError('负控未拦截未回执改写新 nag 正文')

    # Positive: unrelated active HorusGreetingDefault$text edit with receipt allowed
    unrelated = {k: dict(v) for k, v in cand_rows.items()}
    unrelated['HorusGreetingDefault']['text'] = '已汉化测试问候'
    verify_yaribay_followup_not_done_retirement(
        stock_rows,
        unrelated,
        prior_receipts | {rule_key('HorusGreetingDefault', 'text')},
        closures=closures,
    )
    return {'positive_controls': 1, 'negative_controls': 8}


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
        DIR / 'VerifyYaribayFollowupNotDoneNative.java',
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

    old_raw, donor_raw, stock_raw, base_raw, game_raw = (
        read_rules_file(p)
        for p in (old_path, donor_path, stock_path, baseline_rules_path, game_path)
    )
    old_rows, donor_rows, stock_rows, base_rows, game_rows = map(
        rule_rows, (old_raw, donor_raw, stock_raw, base_raw, game_raw)
    )
    prior_ledger, prior_keys = read_base(layer, expected_counts=None)
    prior_receipts = {(kind, path, key) for kind, path, key, _ in prior_ledger}

    baseline_summary = _verify_baseline_state(
        baseline_summary_raw,
        mapped,
        canonical,
        prior_ledger,
        prior_keys,
        stock_rows,
        base_rows,
    )
    cross_info = _verify_cross_version_and_absence(
        old_rows,
        game_rows,
        donor_rows,
        stock_rows,
        base_rows,
        overlay_files,
        core,
        jars,
    )
    expected_summary = _derive_expected_summary(baseline_summary)

    # Assemble receipt-less isolated candidate: overlay and receipts stay identical.
    out.mkdir(parents=False, exist_ok=False)
    candidate = out / 'candidate'
    shutil.copytree(layer / 'overlay', candidate / 'overlay')
    cand_files = _files_in(candidate / 'overlay')
    require(
        len(cand_files) == OVERLAY_FILE_COUNT
        and cand_files.keys() == overlay_files.keys()
        and all(
            cand_files[k].read_bytes() == overlay_files[k].read_bytes()
            for k in cand_files
        ),
        '候选 overlay 未与基线 DATA 保持逐字节一致',
    )
    shutil.copyfile(layer / 'verified-mapped.json', candidate / 'verified-mapped.json')
    require(
        (candidate / 'verified-mapped.json').read_bytes()
        == (layer / 'verified-mapped.json').read_bytes(),
        '候选 verified-mapped.json 未与基线保持逐字节一致',
    )
    shutil.copyfile(changes_path, candidate / 'changes.json')
    require(
        (candidate / 'changes.json').read_bytes() == changes_path.read_bytes(),
        '候选 changes.json 未与基线保持逐字节一致',
    )
    _write_json(candidate / 'result.json', [])

    cand_rows = rule_rows(read_rules_file(candidate / 'overlay' / RULES))
    native_summary = _verify_native_probes(
        out,
        java,
        core,
        jars,
        stock_path,
        baseline_rules_path,
        candidate / 'overlay' / RULES,
        stock_rows,
        cand_rows,
    )
    audit_summary = _verify_formal_audit(
        out,
        inventory_path,
        candidate,
        stock_path,
        mapped,
        canonical,
        expected_summary,
    )
    controls_summary = _verify_targeted_controls(stock_rows, cand_rows, prior_receipts)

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
            'target_index': TARGET_INDEX,
            'target_key': TARGET_KEY,
            'anchors_start': start,
            'anchors_end': end,
            'anchors_unchanged': True,
            'stock': str(stock_path),
            'overlay_files': len(cand_files),
            'overlay_byte_identical': True,
            'receipts_byte_identical': True,
            'write_receipts': len(prior_ledger),
            'other_8_missing_indexes_pending': list(OTHER_8_MISSING_INDEXES),
            'cross_version': cross_info,
            'native': native_summary,
            'audit_summary': audit_summary,
            'controls': controls_summary,
        },
    )
    (out / 'SUCCESS').write_text(
        'PASS #9806 YaribayFollowupNotDone$options not_loaded candidate.\n',
        encoding='utf-8',
    )
    print(
        f'PASS #9806 not_loaded candidate: {len(cand_files)} overlay files '
        f'(byte-identical), {audit_summary["write_receipts"]} receipts '
        f'(byte-identical), '
        f'not_loaded={audit_summary["dispositions"]["not_loaded"]}, '
        f'pending={audit_summary["dispositions"]["pending"]} '
        f'(missing_key='
        f'{audit_summary["pending_inventory_status"]["missing_key"]}): {out}'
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
