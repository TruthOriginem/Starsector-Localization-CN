"""Dynamic-anchor read-only replay, audit, and native probe for the second40 slice."""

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
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text, rule_rows
from para_tranz.temporary_scripts.rule_firstpass_rc9 import FIELDS
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file
from para_tranz.utils.mapping import CsvMapItem

from .guards import (
    verify_canonical_binding,
    verify_live_candidate_rows,
    verify_second40_text_overlay,
)
from .manifest import Second40Manifest, load_second40_manifest

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[2]
SCRIPTS_DIR = ROOT / 'para_tranz/temporary_scripts'
TEXT_ITEM = CsvMapItem('csv', RULES, 'id', ['text'])

EXPECTED_189C_RECEIPTS = 16417
EXPECTED_189C_PENDING = 1397
EXPECTED_189C_NOT_LOADED = 27
EXPECTED_LOAD_WARNINGS = 502


def _verify_baseline_summary(
    baseline_summary: object,
    mapped: list[dict[str, Any]],
    prior_receipt_count: int,
) -> tuple[dict[str, Any], bool]:
    require(
        isinstance(baseline_summary, dict)
        and baseline_summary.get('total') == CANONICAL_COUNT
        and baseline_summary.get('write_receipts') == prior_receipt_count,
        f'基线 summary.json 行数或物理回执数 ({prior_receipt_count}) 不符',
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
    require(
        disp_counts.get('not_loaded', 0) >= EXPECTED_189C_NOT_LOADED,
        f'基线尚未包含 review20 的 3 条 not_loaded'
        f'（当前 {disp_counts.get("not_loaded")}）',
    )
    reanchored = (
        prior_receipt_count != EXPECTED_189C_RECEIPTS
        or disp_counts.get('pending') != EXPECTED_189C_PENDING
    )
    return baseline_summary, reanchored


def _derive_expected_summary(
    baseline_summary: dict[str, Any], manifest: Second40Manifest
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
    base_rows: dict[str, dict[str, str]],
    patched_rows: dict[str, dict[str, str]],
    stock_rows: dict[str, dict[str, str]],
    manifest: Second40Manifest,
    text40_manifest: Text40Manifest,
    review20_manifest: Review20Manifest,
) -> None:
    second40_keys = {
        *(item.key for item in manifest.approved),
        *(hold.key for hold in manifest.held),
    }
    for t_item in text40_manifest.approved:
        require(
            t_item.key not in second40_keys
            and (RULES, t_item.key) in prior_keys
            and base_rows[t_item.rule_id]['text'] == t_item.approved_value
            and patched_rows[t_item.rule_id]['text'] == t_item.approved_value,
            f'text40 已写正文未保持实值：{t_item.key}',
        )
    for r_item in review20_manifest.approved:
        require(
            r_item.key not in second40_keys
            and (RULES, r_item.key) in prior_keys
            and base_rows[r_item.rule_id]['options'] == r_item.candidate_options
            and patched_rows[r_item.rule_id]['options'] == r_item.candidate_options,
            f'review20 已写选项未保持实值：{r_item.key}',
        )
    for r_retired in review20_manifest.retired:
        m_row = mapped[r_retired.index]
        require(
            r_retired.key not in second40_keys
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

    untouched_keys = {
        *(hold.key for hold in manifest.held),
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
            DIR / 'VerifyRc9Second40Probe.java',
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
        'stock->candidate 差分数量未精确等于 stock->baseline + 4',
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

    def invoke_probe(label: str, csv_path: Path) -> tuple[list[dict], list[str]]:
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
                'VerifyRc9Second40Probe',
                'main',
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
            'PASS VerifyRc9Second40Probe mode=main scenarios=12' in probe_log,
            f'probe-{label} 异常：{probe_log.strip()}',
        )
        data = read_json(probe_json)
        assert isinstance(data, list)
        return data, sorted(load_warnings)

    s_probe, s_warn = invoke_probe('stock', stock_path)
    b_probe, b_warn = invoke_probe('baseline', baseline_path)
    c_probe, c_warn = invoke_probe('candidate', candidate_path)
    require(
        s_warn == b_warn == c_warn and len(s_warn) == EXPECTED_LOAD_WARNINGS,
        f'装载期变量提示多重集变化：stock={len(s_warn)}, '
        f'base={len(b_warn)}, cand={len(c_warn)}',
    )
    require(
        len(s_probe) == len(b_probe) == len(c_probe) == 12,
        f'原生探针场景数异常：{len(s_probe)}',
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
        if scen.startswith(('1211_', '1212_')):
            amt = '1234' if 'afford=true' in scen else '500'
            require(
                f'hlRendered:[{amt}]' in cr['events']
                and sr['paragraphs'] == br['paragraphs']
                and br['paragraphs'] != cr['paragraphs'],
                f'{scen}: oO0o 高亮或段落差分异常',
            )
        elif scen.startswith(('1677_', '2132_')):
            require(
                len(sr['paragraphs'])
                == len(br['paragraphs'])
                == len(cr['paragraphs'])
                == 2
                and sr['paragraphs'][0] == br['paragraphs'][0]
                and br['paragraphs'][0] != cr['paragraphs'][0]
                and br['paragraphs'][1] == cr['paragraphs'][1],
                f'{scen}: 多跳或 affordability 段落差分异常',
            )

    return (
        {
            'stock_to_baseline': stock_base_msg,
            'baseline_to_candidate': base_cand_msg,
            'stock_to_candidate': stock_cand_msg,
            'stock_to_baseline_changes': len(stock_base_sites),
            'baseline_to_candidate_changes': len(batch_sites),
            'stock_to_candidate_changes': len(stock_cand_sites),
            'load_warnings': len(s_warn),
            'probe_scenarios': len(c_probe),
            'probe_negative_controls': 'oO0o_boundaries(#1580,#1582,#1416,#2353)',
        },
        full_cp,
    )


def _verify_temp_audit(
    out: Path,
    inventory_path: Path,
    candidate_dir: Path,
    stock_path: Path,
    baseline_mapped: list[dict],
    canonical: list[list],
    manifest: Second40Manifest,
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
    verified = read_json(out / 'audit-verified/mapped-dispositions.json')
    require(
        isinstance(verified, list)
        and len(verified) == len(baseline_mapped) == CANONICAL_COUNT,
        '候选对账行数异常',
    )
    assert isinstance(verified, list)
    by_index = {item.index: item for item in manifest.approved}
    changed: list[int] = []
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
            require(after == expected_row, f'#{idx}: TEMP 对账结果偏离预期')
            changed.append(idx)
        else:
            require(after == before, f'#{idx}: 非本批条目状态意外变化')
    require(set(changed) == set(by_index), 'TEMP 对账转 verified 的条目集合不等于 4 条')
    summary = read_json(out / 'audit-verified/summary.json')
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
    manifest: Second40Manifest,
    review20_manifest: Review20Manifest,
    canonical: list[list],
) -> dict[str, int]:
    """Run targeted positive and negative controls in TEMP without modifying live."""
    from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
        RELOCATED,
        known_closures,
        reconcile,
        verify_comment_only_options_retirement,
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

    # Negative 1: VerifyRc9DisplayBodyReadback rejects undeclared edit on held #1580.
    bad_1580_raw = patched_raw.replace(
        'an offering of 10 units of supplies',
        '捐赠 10 单位补给',
    )
    require(bad_1580_raw != patched_raw, '负控 #1580 替换模板未命中')
    bad_csv = ctrl_dir / 'bad-undeclared-1580.csv'
    bad_csv.write_bytes(bad_1580_raw.encode('utf-8', 'surrogateescape'))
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
                ctrl_dir / 'scratch-bad-1580',
            ],
            out,
            ctrl_dir / 'bad-1580.log',
        )
    except subprocess.CalledProcessError:
        pass
    else:
        raise ValueError('负控未拦截未声明的留审正文 #1580 篡改')

    # Negative 2: verify_second40_text_overlay rejects partial receipts, control drift,
    # non-exact translation, held receipt, and held $text edit.
    stock_rows = rule_rows(stock_raw)
    patched_rows = rule_rows(patched_raw)
    inventory = {(row[0], row[1], row[2]): Candidate(*row) for row in canonical}
    full_receipts = set(manifest.approved_keys)

    one = next(iter(full_receipts))
    try:
        verify_second40_text_overlay(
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

    bad_ctrl = {k: dict(v) for k, v in patched_rows.items()}
    bad_ctrl['lppHesperusBarEventSel']['script'] = 'EndConversation'
    try:
        verify_second40_text_overlay(
            inventory, stock_rows, bad_ctrl, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截控制字段篡改')

    bad_zh = {k: dict(v) for k, v in patched_rows.items()}
    bad_zh['customsInspectionResultToll']['text'] = bad_zh[
        'customsInspectionResultToll'
    ]['text'].replace(' $tollAmount ', '$tollAmount')
    try:
        verify_second40_text_overlay(
            inventory, stock_rows, bad_zh, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截破坏原译或空格边界的改写')

    bad_held_edit = {k: dict(v) for k, v in patched_rows.items()}
    bad_held_edit['lppJangalaProtestInfo']['text'] = '篡改省译留审正文'
    try:
        verify_second40_text_overlay(
            inventory, stock_rows, bad_held_edit, full_receipts, manifest=manifest
        )
    except ValueError:
        pass
    else:
        raise ValueError('负控未拦截修改 36 留审正文')

    # Negative 3: check_rule_text still rejects all 7 CN-omission held items.
    for cn_hold in manifest.cn_omission_held:
        require(
            check_rule_text(cn_hold.rc9_target, cn_hold.old_translation) is not None,
            f'负控：check_rule_text 对 {cn_hold.key} 意外放宽',
        )

    # Negative 4: review20 3 not_loaded keys remain unwriteable in reconcile & guard.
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

    return {
        'positive_controls': 2,
        'negative_controls': (
            5 + len(manifest.cn_omission_held) + len(review20_manifest.retired) * 2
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
        DIR / 'VerifyRc9Second40Probe.java',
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

    manifest = load_second40_manifest()
    text40_manifest = load_text40_manifest()
    review20_manifest = load_review20_manifest()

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
    baseline_summary, reanchored = _verify_baseline_summary(
        baseline_summary_raw, mapped, len(prior_ledger)
    )
    expected_summary = _derive_expected_summary(baseline_summary, manifest)

    _verify_prior_batches_preserved(
        mapped=mapped,
        prior_keys=prior_keys,
        base_rows=base_rows,
        patched_rows=patched_rows,
        stock_rows=stock_rows,
        manifest=manifest,
        text40_manifest=text40_manifest,
        review20_manifest=review20_manifest,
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
    )
    audit_summary = _verify_temp_audit(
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
        review20_manifest,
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
            'reanchored_from_189c384a': reanchored,
            'stock': str(stock_path),
            'overlay_files': len(copied_files),
            'prior_receipts': len(prior_ledger),
            'firstpass_writes': firstpass_count,
            'text40_preserved_writes': len(text40_manifest.approved),
            'review20_preserved_writes': len(review20_manifest.approved),
            'review20_preserved_not_loaded': len(review20_manifest.retired),
            'canonical_rows': len(canonical),
            'batch_counts': {
                'selected_total': 40,
                'approved_exact': len(manifest.approved),
                'held_overlap': sum(
                    1 for h in manifest.held if h.disposition == 'held_existing_overlap'
                ),
                'held_cn_omission': len(manifest.cn_omission_held),
                'held_other': sum(1 for h in manifest.held if h.disposition == 'held'),
            },
            'native_and_probe': native_summary,
            'audit_summary': audit_summary,
            'controls': controls_summary,
            'client_playtest_executed': False,
            'testing_boundary': (
                'Isolated TEMP replay, native Rules/oO0o probes, and audit guards '
                'only; not a full live Starsector client playthrough.'
            ),
        },
    )
    (out / 'SUCCESS').write_text(
        'All second40 4-write + 36-hold gates passed '
        '(isolated probes; not full client playthrough).\n',
        encoding='utf-8',
    )
    print(
        f'PASS second40 (4 exact $text writes + 36 held), '
        f'{len(copied_files)} files, {len(canonical)} audit rows, '
        f'{audit_summary["write_receipts"]} receipts, '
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
