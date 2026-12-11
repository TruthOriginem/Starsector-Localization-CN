"""Dynamic-anchor read-only replay, audit, and native probe for the third40 slice."""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    csv_sites,
    splice,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
    Review20Manifest,
)
from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
    load_manifest as load_review20_manifest,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import (
    Text40Manifest,
    load_text40_manifest,
    require,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.patcher import (
    apply_text40_subset,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    CANONICAL_COUNT,
    EXPECTED_RULE_COUNT,
    OVERLAY_FILE_COUNT,
    REVIEWED_JARS,
    diff_sites,
    files_in,
    invoke_readback,
    read_json,
    run_logged,
    snapshot_anchors,
    verify_firstpass_writes,
    write_json,
    write_sites_tsv,
)
from para_tranz.temporary_scripts.rc9_rules_display_text_second40.manifest import (
    Second40Manifest,
    load_second40_manifest,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    check_rule_text,
    repair_person_token_case,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)
from para_tranz.utils.mapping import CsvMapItem

from .guards import (
    verify_canonical_binding,
    verify_live_candidate_rows,
    verify_third40_text_overlay,
)
from .manifest import Third40Manifest, load_third40_manifest

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
SCRIPTS_DIR = ROOT / 'para_tranz/temporary_scripts'
TEXT_ITEM = CsvMapItem('csv', RULES, 'id', ['text'])

EXPECTED_BASELINE_RECEIPTS = 16421
EXPECTED_BASELINE_SUMMARY = {
    'total': CANONICAL_COUNT,
    'write_receipts': EXPECTED_BASELINE_RECEIPTS,
    'dispositions': {
        'verified_write': 16417,
        'pending': 1392,
        'not_loaded': 28,
        'covered_alias': 9,
        'retain_rc9': 1,
    },
    'pending_inventory_status': {
        'review_rule_action_or_markup': 443,
        'same_key_same_source_candidate': 649,
        'changed_source': 249,
        'missing_key': 51,
    },
}
EXPECTED_LOAD_WARNINGS = 502


def _verify_baseline_summary(
    baseline_summary: object,
    mapped: list[dict[str, Any]],
    prior_receipt_count: int,
) -> dict[str, Any]:
    require(
        isinstance(baseline_summary, dict)
        and baseline_summary == EXPECTED_BASELINE_SUMMARY
        and prior_receipt_count == EXPECTED_BASELINE_RECEIPTS,
        f'基线 summary.json 或物理回执数 ({prior_receipt_count}) 偏离 dd99cbda 基线',
    )
    assert isinstance(baseline_summary, dict)
    disp_counts: dict[str, int] = {}
    pend_counts: dict[str, int] = {}
    for row in mapped:
        st = row['resolution']['status']
        disp_counts[st] = disp_counts.get(st, 0) + 1
        if st == 'pending':
            inv_st = row['status']
            pend_counts[inv_st] = pend_counts.get(inv_st, 0) + 1
    require(
        disp_counts == baseline_summary.get('dispositions')
        and pend_counts == baseline_summary.get('pending_inventory_status'),
        '基线 mapped-dispositions.json 计数与 summary.json 不一致',
    )
    return baseline_summary


def _derive_expected_summary(
    baseline_summary: dict[str, Any], manifest: Third40Manifest
) -> dict[str, Any]:
    written = len(manifest.approved)
    disp = dict(baseline_summary['dispositions'])
    pend = dict(baseline_summary['pending_inventory_status'])
    disp['verified_write'] += written
    disp['pending'] -= written
    pend['same_key_same_source_candidate'] -= written
    return {
        'total': baseline_summary['total'],
        'write_receipts': baseline_summary['write_receipts'] + written,
        'dispositions': disp,
        'pending_inventory_status': pend,
    }


def _verify_prior_batches_preserved(
    *,
    mapped: list[dict[str, Any]],
    prior_keys: set[tuple[str, str]],
    prior_receipts: set[tuple[str, str, str]],
    base_rows: dict[str, dict[str, str]],
    patched_rows: dict[str, dict[str, str]],
    stock_rows: dict[str, dict[str, str]],
    manifest: Third40Manifest,
    text40_manifest: Text40Manifest,
    review20_manifest: Review20Manifest,
    second40_manifest: Second40Manifest,
) -> None:
    from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
        YARIBAY_FOLLOWUP_RETIRED_RULE,
        known_closures,
        rule_key,
        verify_yaribay_followup_not_done_retirement,
    )

    third40_keys = {
        *(item.key for item in manifest.approved),
        *(hold.key for hold in manifest.held),
    }
    for t_item in text40_manifest.approved:
        require(
            t_item.key not in third40_keys
            and (RULES, t_item.key) in prior_keys
            and base_rows[t_item.rule_id]['text'] == t_item.approved_value
            and patched_rows[t_item.rule_id]['text'] == t_item.approved_value,
            f'text40 已写正文未保持实值：{t_item.key}',
        )
    for r_item in review20_manifest.approved:
        require(
            r_item.key not in third40_keys
            and (RULES, r_item.key) in prior_keys
            and base_rows[r_item.rule_id]['options'] == r_item.candidate_options
            and patched_rows[r_item.rule_id]['options'] == r_item.candidate_options,
            f'review20 已写选项未保持实值：{r_item.key}',
        )
    for r_retired in review20_manifest.retired:
        m_row = mapped[r_retired.index]
        require(
            r_retired.key not in third40_keys
            and (RULES, r_retired.key) not in prior_keys
            and m_row['key'] == r_retired.key
            and m_row['resolution']
            == {'status': 'not_loaded', 'target': None, 'additional_targets': []}
            and base_rows[r_retired.rule_id]['options']
            == patched_rows[r_retired.rule_id]['options']
            == stock_rows[r_retired.rule_id]['options']
            == r_retired.expected_options,
            f'review20 核销条目状态或注释格漂移：#{r_retired.index} {r_retired.key}',
        )
    for s_item in second40_manifest.approved:
        require(
            s_item.key not in third40_keys
            and (RULES, s_item.key) in prior_keys
            and base_rows[s_item.rule_id]['text'] == s_item.approved_value
            and patched_rows[s_item.rule_id]['text'] == s_item.approved_value,
            f'second40 已写正文未保持实值：{s_item.key}',
        )

    y_row = mapped[9806]
    y_key = f'rules.csv#{YARIBAY_FOLLOWUP_RETIRED_RULE}$options'
    require(
        y_key not in third40_keys
        and (RULES, y_key) not in prior_keys
        and y_row['key'] == y_key
        and y_row['status'] == 'missing_key'
        and y_row['resolution']
        == {'status': 'not_loaded', 'target': None, 'additional_targets': []}
        and YARIBAY_FOLLOWUP_RETIRED_RULE not in stock_rows
        and YARIBAY_FOLLOWUP_RETIRED_RULE not in base_rows
        and YARIBAY_FOLLOWUP_RETIRED_RULE not in patched_rows,
        f'#9806 Yaribay 核销条目状态或行存在性漂移：{y_row!r}',
    )
    verify_yaribay_followup_not_done_retirement(
        stock_rows,
        patched_rows,
        prior_receipts | set(manifest.approved_keys),
        closures=known_closures(),
    )
    require(
        rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'options') in known_closures(),
        '#9806 Yaribay 核销未登记在 known_closures',
    )

    untouched_keys = {
        *(hold.key for hold in manifest.held),
        *(hold.key for hold in second40_manifest.held),
        'rules.csv#abyssalLight_dwellerContSel$text',
        'rules.csv#TTmarketWeirdModsOutro2c$text',
        'rules.csv#CMSNTextSuitedPart1_persean$text',
        'rules.csv#gaDHOnamelessRock2$text',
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


def _verify_native_and_probe(
    out: Path,
    java: Path,
    core: Path,
    jars: Path,
    stock_path: Path,
    baseline_path: Path,
    candidate_path: Path,
    stock_rows: dict[str, dict[str, str]],
    base_rows: dict[str, dict[str, str]],
    patched_rows: dict[str, dict[str, str]],
    batch_sites: tuple[tuple[str, str], ...],
    followup_csv: Path,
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
    run_logged(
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
            DIR / 'VerifyRc9Third40Probe.java',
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

    stock_base_sites = diff_sites(stock_rows, base_rows)
    stock_cand_sites = diff_sites(stock_rows, patched_rows)
    require(
        len(stock_cand_sites) == len(stock_base_sites) + len(batch_sites),
        'stock->candidate 差分数量未精确等于 stock->baseline + 12',
    )
    write_sites_tsv(out / 'stock-to-baseline-sites.tsv', stock_base_sites)
    write_sites_tsv(out / 'sites.tsv', batch_sites)
    write_sites_tsv(out / 'stock-to-candidate-sites.tsv', stock_cand_sites)

    stock_base_msg = invoke_readback(
        out=out,
        java=java,
        full_cp=full_cp,
        jars=jars,
        before_csv=stock_path,
        after_csv=baseline_path,
        sites_tsv=out / 'stock-to-baseline-sites.tsv',
        scratch_name='scratch-stock-base',
        log_name='native-readback-stock-base.log',
        expected_line=f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(stock_base_sites)} display field changes.',
    )
    base_cand_msg = invoke_readback(
        out=out,
        java=java,
        full_cp=full_cp,
        jars=jars,
        before_csv=baseline_path,
        after_csv=candidate_path,
        sites_tsv=out / 'sites.tsv',
        scratch_name='scratch-base-cand',
        log_name='native-readback-base-cand.log',
        expected_line=f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(batch_sites)} text changes.',
    )
    stock_cand_msg = invoke_readback(
        out=out,
        java=java,
        full_cp=full_cp,
        jars=jars,
        before_csv=stock_path,
        after_csv=candidate_path,
        sites_tsv=out / 'stock-to-candidate-sites.tsv',
        scratch_name='scratch-stock-cand',
        log_name='native-readback-stock-cand.log',
        expected_line=f'{EXPECTED_RULE_COUNT} rule IDs; '
        f'exactly {len(stock_cand_sites)} display field changes.',
    )

    def invoke_probe(
        mode: str, label: str, csv_path: Path
    ) -> tuple[list[dict[str, Any]], list[str]]:
        probe_root = out / f'probe-root-{label}'
        probe_json = out / f'probe-{label}.json'
        probe_log = run_logged(
            [
                java,
                '-noverify',
                '-Dfile.encoding=UTF-8',
                '-Dlog4j.configuration=' + log4j.as_uri(),
                '-cp',
                full_cp,
                'VerifyRc9Third40Probe',
                mode,
                probe_root,
                csv_path,
                probe_json,
            ],
            out,
            out / f'probe-{label}.log',
        )
        load_warnings: list[str] = []
        for line in probe_log.splitlines():
            if line.startswith('OpenJDK 64-Bit Server VM warning:'):
                continue
            if line.startswith('WARNING: variable [') and 'only used once;' in line:
                load_warnings.append(line)
            elif re.search(r'(?i)\bWARN(?:ING)?\b|exception|\bERROR\b', line):
                raise ValueError(f'probe-{label} 运行期出现告警或异常：{line}')
        require(
            f'PASS VerifyRc9Third40Probe mode={mode}' in probe_log,
            f'probe-{label} 异常：{probe_log.strip()}',
        )
        data = read_json(probe_json)
        assert isinstance(data, list)
        return data, sorted(load_warnings)

    s_probe, s_warn = invoke_probe('main', 'stock', stock_path)
    b_probe, b_warn = invoke_probe('main', 'baseline', baseline_path)
    c_probe, c_warn = invoke_probe('main', 'candidate', candidate_path)
    require(
        s_warn == b_warn == c_warn and len(s_warn) == EXPECTED_LOAD_WARNINGS,
        f'装载期变量提示多重集变化：stock={len(s_warn)}, '
        f'base={len(b_warn)}, cand={len(c_warn)}',
    )
    require(
        len(s_probe) == len(b_probe) == len(c_probe) == 23,
        f'原生探针主场景数异常：{len(s_probe)}',
    )
    for sr, br, cr in zip(s_probe, b_probe, c_probe, strict=True):
        scen = sr['scenario']
        require(sr['scenario'] == br['scenario'] == cr['scenario'], '探针场景顺序漂移')
        for ctrl_key in ('events', 'memory', 'smallTexts', 'highlightCalls'):
            require(
                sr[ctrl_key] == br[ctrl_key] == cr[ctrl_key],
                f'{scen}: {ctrl_key} 在三端不一致',
            )
        require(
            [o.split(':', 1)[0] for o in sr['options']]
            == [o.split(':', 1)[0] for o in br['options']]
            == [o.split(':', 1)[0] for o in cr['options']]
            and br['options'] == cr['options'],
            f'{scen}: 选项 ID 在三端不一致或 baseline->candidate 选项标签变化',
        )
        if scen.startswith('3150_'):
            require(
                'hlRendered:[50,000, 50,000]' in cr['events'],
                f'{scen}: candidate 未命中双 50,000 高亮',
            )
        if scen.startswith(('3011_', '3249_', '3255_', '3431_')):
            require(
                len(sr['paragraphs'])
                == len(br['paragraphs'])
                == len(cr['paragraphs'])
                == 2
                and sr['paragraphs'][0] == br['paragraphs'][0]
                and br['paragraphs'][0] != cr['paragraphs'][0]
                and br['paragraphs'][1] == cr['paragraphs'][1],
                f'{scen}: 多跳段落差分异常',
            )
        else:
            require(
                len(sr['paragraphs'])
                == len(br['paragraphs'])
                == len(cr['paragraphs'])
                == 1
                and sr['paragraphs'] == br['paragraphs']
                and br['paragraphs'] != cr['paragraphs'],
                f'{scen}: 单段正文差分异常',
            )

    # Isolated followup_preview probe ONLY on a non-candidate preview CSV copy
    # for the 7 clean CN-omission held entries (they remain pending in candidate).
    sf_probe, sf_warn = invoke_probe('followup', 'followup-stock', stock_path)
    ff_probe, ff_warn = invoke_probe('followup', 'followup-preview', followup_csv)
    require(
        sf_warn == ff_warn == s_warn,
        f'followup 预览装载告警多重集变化：{len(ff_warn)}',
    )
    require(
        len(sf_probe) == len(ff_probe) == 14,
        f'followup 预览场景数异常：{len(sf_probe)}',
    )
    for sr, fr in zip(sf_probe, ff_probe, strict=True):
        scen = sr['scenario']
        require(sr['scenario'] == fr['scenario'], f'{scen}: followup 场景顺序不一致')
        for ctrl_key in ('events', 'memory', 'smallTexts', 'highlightCalls'):
            require(
                sr[ctrl_key] == fr[ctrl_key],
                f'{scen}: followup {ctrl_key} 不一致',
            )
        require(
            [o.split(':', 1)[0] for o in sr['options']]
            == [o.split(':', 1)[0] for o in fr['options']],
            f'{scen}: followup 选项 ID 不一致',
        )
        require(sr['paragraphs'] != fr['paragraphs'], f'{scen}: followup 段落未变化')

    return (
        {
            'stock_to_baseline': stock_base_msg,
            'baseline_to_candidate': base_cand_msg,
            'stock_to_candidate': stock_cand_msg,
            'stock_to_baseline_changes': len(stock_base_sites),
            'baseline_to_candidate_changes': len(batch_sites),
            'stock_to_candidate_changes': len(stock_cand_sites),
            'load_warnings': len(s_warn),
            'probe_main_scenarios': len(c_probe),
            'probe_followup_preview_scenarios': len(ff_probe),
            'probe_negative_controls': (
                'oO0o_and_token_case(#3781,#3168,#3163/#3164,#2570/#2696/#2703/#3197/#3213,#3669,#2889,$HeOrShe/$HisOrHer)'
            ),
        },
        full_cp,
    )


def _verify_temp_audit(
    out: Path,
    inventory_path: Path,
    layer_dir: Path,
    candidate_dir: Path,
    stock_path: Path,
    baseline_mapped: list[dict[str, Any]],
    canonical: list[list[Any]],
    manifest: Third40Manifest,
    expected_summary: dict[str, Any],
) -> dict[str, Any]:
    env = os.environ.copy()
    env['PYTHONPATH'] = str(ROOT) + os.pathsep + env.get('PYTHONPATH', '')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    run_logged(
        [
            sys.executable,
            '-X',
            'utf8',
            '-m',
            'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
            '--inventory',
            inventory_path,
            '--layer',
            layer_dir,
            '--stock',
            stock_path,
            '--output',
            out / 'audit-baseline-local',
        ],
        ROOT,
        out / 'audit-baseline-local.log',
        env=env,
    )
    run_logged(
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
    local_base = read_json(out / 'audit-baseline-local/mapped-dispositions.json')
    local_base_summary = read_json(out / 'audit-baseline-local/summary.json')
    verified = read_json(out / 'audit-verified/mapped-dispositions.json')
    require(
        isinstance(local_base, list)
        and isinstance(local_base_summary, dict)
        and isinstance(verified, list)
        and len(local_base) == len(verified) == len(baseline_mapped) == CANONICAL_COUNT,
        '候选对账行数异常',
    )
    assert isinstance(local_base, list) and isinstance(verified, list)
    assert isinstance(local_base_summary, dict)

    # Live baseline and local baseline must match identically
    # (no external compatibility drift).
    for idx, (live_row, loc_row) in enumerate(
        zip(baseline_mapped, local_base, strict=True)
    ):
        require(
            live_row == loc_row,
            f'#{idx}: live 基线与本地基线存在非预期审计差异',
        )
    require(
        local_base_summary == EXPECTED_BASELINE_SUMMARY,
        f'本地基线汇总偏离预期：{local_base_summary!r}',
    )

    by_index = {item.index: item for item in manifest.approved}
    changed: list[int] = []
    for idx, (before, after, orig) in enumerate(
        zip(local_base, verified, canonical, strict=True)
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
            require(after == expected_row, f'#{idx}: TEMP 对账结果偏离预期')
            changed.append(idx)
        else:
            require(after == before, f'#{idx}: 非本批条目状态意外变化')
    require(
        set(changed) == set(by_index), 'TEMP 对账转 verified 的条目集合不等于 12 条'
    )

    summary = read_json(out / 'audit-verified/summary.json')
    require(
        summary == _derive_expected_summary(local_base_summary, manifest)
        and summary == expected_summary,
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
    manifest: Third40Manifest,
    review20_manifest: Review20Manifest,
    prior_receipts: set[tuple[str, str, str]],
    canonical: list[list[Any]],
) -> dict[str, int]:
    """Run targeted positive and negative controls in TEMP without modifying live."""
    from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
        RELOCATED,
        YARIBAY_FOLLOWUP_RETIRED_RULE,
        YARIBAY_FOLLOWUP_SUCCESSOR_RULE,
        known_closures,
        reconcile,
        rule_key,
        verify_comment_only_options_retirement,
        verify_yaribay_followup_not_done_retirement,
    )

    ctrl_dir = out / 'controls'
    ctrl_dir.mkdir()

    # Positive 1: reverse slice patch in TEMP recovers baseline bytes identically.
    cand_sites = csv_sites(patched_raw, RULES, TEXT_ITEM)
    base_sites = csv_sites(base_raw, RULES, TEXT_ITEM)
    rev_edits = [
        (
            cand_sites[item.key],
            base_raw[base_sites[item.key].start : base_sites[item.key].end],
        )
        for item in manifest.approved
    ]
    rev_raw = splice(patched_raw, rev_edits)
    rev_path = ctrl_dir / 'reverse-recovered-rules.csv'
    rev_path.write_bytes(rev_raw.encode('utf-8', 'surrogateescape'))
    require(
        rev_path.read_bytes() == baseline_path.read_bytes(),
        'TEMP 逆向切片还原未达到逐字节一致',
    )

    # Positive 2: idempotent replay yields 0 changes; default rejects re-patching.
    idem_res = apply_text40_subset(
        patched_raw, stock_raw, manifest, allow_already_applied=True
    )
    require(
        idem_res.patched_csv == patched_raw and not idem_res.changes,
        '幂等重放校验失败',
    )
    try:
        apply_text40_subset(patched_raw, stock_raw, manifest)
    except ValueError:
        pass
    else:
        raise ValueError('默认重放未拦截重复写入')

    # Negative 1: VerifyRc9DisplayBodyReadback rejects undeclared edit on held #3781.
    bad_3781_raw = patched_raw.replace(
        "That'll be 10,000 credits.",
        '承惠 10000 星币。',
    )
    require(bad_3781_raw != patched_raw, '负控 #3781 替换模板未命中')
    bad_csv = ctrl_dir / 'bad-undeclared-3781.csv'
    bad_csv.write_bytes(bad_3781_raw.encode('utf-8', 'surrogateescape'))
    try:
        run_logged(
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
                out / 'sites.tsv',
                jars / 'starfarer_obf.jar',
                ctrl_dir / 'scratch-bad-3781',
            ],
            out,
            ctrl_dir / 'bad-3781.log',
        )
    except subprocess.CalledProcessError:
        pass
    else:
        raise ValueError('负控未拦截未声明的留审正文 #3781 篡改')

    # Negative 2: verify_third40_text_overlay rejects partial receipts, held receipt,
    # unrepaired person token case, broken space boundary, control drift, held edit.
    stock_rows = rule_rows(stock_raw)
    patched_rows = rule_rows(patched_raw)
    inventory = {(row[0], row[1], row[2]): Candidate(*row) for row in canonical}
    full_receipts = set(manifest.approved_keys)

    one = next(iter(full_receipts))
    try:
        verify_third40_text_overlay(
            inventory,
            stock_rows,
            patched_rows,
            full_receipts - {one},
            manifest=manifest,
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截不完整回执')

    try:
        verify_third40_text_overlay(
            inventory,
            stock_rows,
            patched_rows,
            full_receipts | {next(iter(manifest.held_keys))},
            manifest=manifest,
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截留审键写入回执')

    bad_case = {k: dict(v) for k, v in patched_rows.items()}
    bad_case['BFFIstationBuyer1']['text'] = bad_case['BFFIstationBuyer1'][
        'text'
    ].replace('$HisOrHer', '$hisOrHer')
    try:
        verify_third40_text_overlay(
            inventory, stock_rows, bad_case, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截称谓大小写回退')

    bad_hl = {k: dict(v) for k, v in patched_rows.items()}
    bad_hl['BFINstart5']['text'] = bad_hl['BFINstart5']['text'].replace(
        ' 50,000 ', '50,000'
    )
    try:
        verify_third40_text_overlay(
            inventory, stock_rows, bad_hl, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截破坏 #3150 高亮空格边界的改写')

    bad_ctrl = {k: dict(v) for k, v in patched_rows.items()}
    bad_ctrl['BFFIonBoardEndHostilePL2']['options'] = ''
    try:
        verify_third40_text_overlay(
            inventory, stock_rows, bad_ctrl, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截 #3255 选项控制字段篡改')

    bad_notes = {k: dict(v) for k, v in patched_rows.items()}
    bad_notes['BFFIstationBuyer1']['notes'] = '# edited'
    try:
        verify_third40_text_overlay(
            inventory, stock_rows, bad_notes, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截备注字段篡改')

    bad_held_edit = {k: dict(v) for k, v in patched_rows.items()}
    bad_held_edit['LKEpatherFleetAskCottonSay']['text'] = '篡改省译正文'
    try:
        verify_third40_text_overlay(
            inventory, stock_rows, bad_held_edit, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截修改 28 留审正文')

    # Negative 3: check_rule_text still rejects all 7 CN-omission held items.
    for cn_hold in manifest.cn_omission_held:
        require(
            check_rule_text(cn_hold.rc9_target, cn_hold.old_translation) is not None,
            f'负控：check_rule_text 对 {cn_hold.key} 意外放宽',
        )

    # Negative 4: mixed-case & #2889 held items fail both check_rule_text & repair.
    for mixed_hold in manifest.mixed_case_held:
        require(
            check_rule_text(mixed_hold.rc9_target, mixed_hold.old_translation)
            is not None
            and repair_person_token_case(
                mixed_hold.rc9_target, mixed_hold.old_translation, ''
            )
            is None,
            f'负控：混用变量大小写条目 {mixed_hold.key} 未被拦截',
        )

    # Negative 5: review20 3 not_loaded keys remain unwriteable in reconcile & guard.
    closures = known_closures()
    for retired in review20_manifest.retired:
        require(
            retired.canonical_key in closures
            and retired.canonical_key not in RELOCATED,
            f'{retired.key}: review20 核销未登记',
        )
        try:
            verify_comment_only_options_retirement(
                stock_rows, patched_rows, {retired.canonical_key}
            )
        except ValueError:
            pass
        else:
            raise ValueError(f'负控未拦截 review20 核销键写入回执：{retired.key}')
        try:
            reconcile(
                {retired.canonical_key: inventory[retired.canonical_key]},
                {retired.canonical_key},
                {},
                {retired.canonical_key: closures[retired.canonical_key]},
            )
        except ValueError:
            pass
        else:
            raise ValueError(f'reconcile 未拦截 review20 核销键：{retired.key}')

    # Negative 6: Yaribay #9806 not_loaded key & HorusPostGAATGnoDealNag$options
    # remain unwriteable.
    retired_9806 = rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'options')
    all_receipts = prior_receipts | full_receipts
    require(
        retired_9806 in closures and retired_9806 not in RELOCATED,
        '#9806 Yaribay 核销未登记',
    )
    try:
        verify_yaribay_followup_not_done_retirement(
            stock_rows,
            patched_rows,
            all_receipts | {retired_9806},
            closures=closures,
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截 #9806 Yaribay 核销键写入回执')
    try:
        reconcile(
            {retired_9806: inventory[retired_9806]},
            {retired_9806},
            {},
            {retired_9806: closures[retired_9806]},
        )
    except ValueError:
        pass
    else:
        raise ValueError('reconcile 未拦截 #9806 Yaribay 核销键')
    bad_nag = {k: dict(v) for k, v in patched_rows.items()}
    bad_nag[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['options'] = 'cutCommLink:切断通讯链接'
    try:
        verify_yaribay_followup_not_done_retirement(
            stock_rows, bad_nag, all_receipts, closures=closures
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截 HorusPostGAATGnoDealNag$options 长出局部退出项')

    return {
        'positive_controls': 2,
        'negative_controls': (
            8
            + len(manifest.cn_omission_held)
            + len(manifest.mixed_case_held)
            + len(review20_manifest.retired) * 2
            + 3
        ),
    }


def run_replay(output: Path) -> Path:
    out = output.resolve()
    temp = Path(os.environ['TEMP']).resolve()
    require(
        out != temp and out.is_relative_to(temp) and not out.exists(),
        '输出必须是 TEMP 下尚不存在的新目录',
    )
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = snapshot_anchors(ptr, use_ptr)

    layer = Path(start['data'])
    audit = Path(start['audit'])
    use = Path(start['use'])
    jars = Path(start['formal']) / 'reviewed'

    inventory_path = use / 'data-inventory-checked/data-audit.json'
    mapped_path = audit / 'mapped-dispositions.json'
    baseline_summary_path = audit / 'summary.json'
    changes_path = layer / 'changes.json'

    canonical = read_json(inventory_path)
    mapped = read_json(mapped_path)
    baseline_summary_raw = read_json(baseline_summary_path)
    changes = read_json(changes_path)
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
    overlay_files = files_in(layer / 'overlay')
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
        DIR / 'VerifyRc9Third40Probe.java',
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

    manifest = load_third40_manifest()
    text40_manifest = load_text40_manifest()
    review20_manifest = load_review20_manifest()
    second40_manifest = load_second40_manifest()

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

    patch_result = apply_text40_subset(base_raw, stock_raw, manifest)
    patched_rows = rule_rows(patch_result.patched_csv)

    prior_ledger, prior_keys = read_base(layer, expected_counts=None)
    prior_receipts = {(kind, path, key) for kind, path, key, _ in prior_ledger}
    baseline_summary = _verify_baseline_summary(
        baseline_summary_raw, mapped, len(prior_ledger)
    )
    expected_summary = _derive_expected_summary(baseline_summary, manifest)

    _verify_prior_batches_preserved(
        mapped=mapped,
        prior_keys=prior_keys,
        prior_receipts=prior_receipts,
        base_rows=base_rows,
        patched_rows=patched_rows,
        stock_rows=stock_rows,
        manifest=manifest,
        text40_manifest=text40_manifest,
        review20_manifest=review20_manifest,
        second40_manifest=second40_manifest,
    )

    added_key_pairs = {(RULES, item.key) for item in manifest.approved}
    require(not (prior_keys & added_key_pairs), '基线台账已包含本批写入键')
    held_key_pairs = {(RULES, hold.key) for hold in manifest.held}
    require(not (prior_keys & held_key_pairs), '基线台账已包含留审键')

    firstpass_count = verify_firstpass_writes(
        changes,
        base_rows,
        patched_rows,
        {item.key for item in manifest.approved} | {h.key for h in manifest.held},
    )

    out.mkdir(parents=False, exist_ok=False)
    candidate = out / 'candidate'
    shutil.copytree(layer / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patch_result.patched_csv.encode('utf-8', 'surrogateescape')
    )

    copied_files = files_in(candidate / 'overlay')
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

    write_json(
        candidate / 'verified-mapped.json',
        prior_ledger + list(patch_result.added_receipts),
    )
    write_json(candidate / 'result.json', list(patch_result.added_receipts))
    shutil.copyfile(changes_path, candidate / 'changes.json')
    require(
        (candidate / 'changes.json').read_bytes() == changes_path.read_bytes(),
        'changes.json 未保持字节一致',
    )

    # Construct isolated followup_preview CSV (never part of candidate overlay).
    followup_approvals = [
        Approval(cn.key, cn.rule_id, cn.rc9_target, cn.old_translation)
        for cn in manifest.cn_omission_held
    ]
    followup_text, f_edits, f_already = apply_batch(
        base_raw, stock_raw, followup_approvals, column='text'
    )
    require(
        len(f_edits) == len(manifest.cn_omission_held) and not f_already,
        'followup 预览临时 CSV 构造异常',
    )
    followup_csv = out / 'followup-preview-rules.csv'
    followup_csv.write_bytes(followup_text.encode('utf-8', 'surrogateescape'))

    native_summary, full_cp = _verify_native_and_probe(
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
        followup_csv,
    )
    audit_summary = _verify_temp_audit(
        out,
        inventory_path,
        layer,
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
        review20_manifest,
        prior_receipts,
        canonical,
    )

    end = snapshot_anchors(ptr, use_ptr)
    require(end == start, f'起止锚点漂移：{start} != {end}')
    require(
        files_in(layer / 'overlay').keys() == overlay_files.keys()
        and set(core.glob('*.jar')) == core_jars
        and all(
            hashlib.sha256(p.read_bytes()).digest() == h
            for p, h in fingerprints.items()
        ),
        '运行期间输入文件指纹发生漂移',
    )

    write_json(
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
            'review20_preserved_writes': len(review20_manifest.approved),
            'review20_preserved_not_loaded': len(review20_manifest.retired),
            'second40_preserved_writes': len(second40_manifest.approved),
            'yaribay_9806_preserved_not_loaded': True,
            'canonical_rows': len(canonical),
            'batch_counts': {
                'selected_total': 40,
                'approved_exact': len(manifest.exact_approved),
                'approved_case_repaired': len(manifest.case_repaired),
                'held_overlap': sum(
                    1 for h in manifest.held if h.disposition == 'held_existing_overlap'
                ),
                'held_cn_omission': len(manifest.cn_omission_held),
                'held_other': sum(1 for h in manifest.held if h.disposition == 'held'),
            },
            'baseline_summary': baseline_summary,
            'native_and_probe': native_summary,
            'audit_summary': audit_summary,
            'controls': controls_summary,
            'client_playtest_executed': False,
            'testing_boundary': (
                'Isolated TEMP replay, native Rules/oO0o probes (plus isolated '
                'followup preview copy), and audit guards only; not a full live '
                'Starsector client playthrough.'
            ),
        },
    )
    (out / 'SUCCESS').write_text(
        'All third40 12-write (8 exact + 4 case_repaired) + 28-hold gates passed '
        '(isolated probes; not full client playthrough).\n',
        encoding='utf-8',
    )
    print(
        f'PASS third40 (12 $text writes: 8 exact + 4 case_repaired; 28 held), '
        f'{len(copied_files)} files, {len(canonical)} audit rows, '
        f'{audit_summary["write_receipts"]} receipts, '
        f'verified_write={audit_summary["dispositions"]["verified_write"]}, '
        f'pending={audit_summary["dispositions"]["pending"]}, '
        f'not_loaded={audit_summary["dispositions"]["not_loaded"]}: {out}'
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
