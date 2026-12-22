"""Replay the fourth 40 slice into a fresh isolated TEMP directory."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rc9_rules_display_batch.patcher import (
    RULE_ITEM,
    format_rule_cell,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.manifest import require
from para_tranz.temporary_scripts.rc9_rules_display_text40.patcher import (
    apply_text40_subset,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    files_in,
    read_json,
    verify_firstpass_writes,
    write_json,
)
from para_tranz.temporary_scripts.rc9_rules_display_text_third40.guards import (
    verify_canonical_binding,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

from .manifest import load_fourth40_manifest

ROOT = Path(__file__).resolve().parents[3]


def run(output):
    temp = Path(os.environ['TEMP']).resolve()
    out = output.resolve()
    require(
        out.parent == temp and not out.exists(),
        '输出必须为 TEMP 下不存在的直属新目录',
    )
    anchor = temp / 'rc9-rules-text-third40-merge-9304dca8'
    layer = anchor / 'candidate'
    audit = anchor / 'audit-verified'
    inventory = (
        temp
        / 'starsector-rc9-use-audit-863c4949/data-inventory-checked/data-audit.json'
    )
    summary = read_json(audit / 'summary.json')
    assert isinstance(summary, dict)
    require(
        summary['total'] == 17847
        and summary['write_receipts'] == 16433
        and summary['dispositions']['verified_write'] == 16429
        and summary['dispositions']['pending'] == 1380
        and summary['dispositions']['not_loaded'] == 28,
        '第三组审计基线不符',
    )
    mapped, canonical = (
        read_json(audit / 'mapped-dispositions.json'),
        read_json(inventory),
    )
    assert isinstance(canonical, list) and isinstance(mapped, list)
    manifest = load_fourth40_manifest()
    verify_canonical_binding(cast(Any, manifest), canonical, mapped)
    ledger, keys = read_base(layer, expected_counts=None)
    require(
        len(ledger) == 16433
        and not (keys & {(RULES, i.key) for i in (*manifest.approved, *manifest.held)}),
        '基线回执异常',
    )
    changes = read_json(layer / 'changes.json')
    assert isinstance(changes, dict)
    stock = Path(changes['stock'])
    base_raw = read_rules_file(layer / 'overlay' / RULES)
    stock_raw = read_rules_file(stock)
    special = next(i for i in manifest.approved if i.index == 4935)
    site = csv_sites(base_raw, RULES, RULE_ITEM)[special.key]
    stock_site = csv_sites(stock_raw, RULES, RULE_ITEM)[special.key]
    require(
        site.value.count('\udc92') == stock_site.value.count('\udc92') == 2
        and site.value == stock_site.value
        and normalize(site.value.replace('\udc92', "'")) == special.rc9_target,
        '#4935 物理目标字段不符',
    )
    regular = SimpleNamespace(
        approved=tuple(i for i in manifest.approved if i.index != 4935)
    )
    result = apply_text40_subset(base_raw, stock_raw, regular)
    site2 = csv_sites(result.patched_csv, RULES, RULE_ITEM)[special.key]
    token = result.patched_csv[site2.start : site2.end]
    replacement = format_rule_cell(
        token, site2.value, special.approved_value, allow_line_count_change=True
    )
    patched = splice(result.patched_csv, [(site2, replacement)])
    before_rows, after_rows = rule_rows(base_raw), rule_rows(patched)
    require(list(before_rows) == list(after_rows), '规则顺序变化')
    expected = {i.rule_id: i.approved_value for i in manifest.approved}
    for rid, row in before_rows.items():
        wanted = dict(row)
        if rid in expected:
            wanted['text'] = expected[rid]
        require(after_rows[rid] == wanted, f'{rid}: 非预期字段变化')
    sites = csv_sites(patched, RULES, RULE_ITEM)
    undo = [(sites[c.key], c.before) for c in result.changes] + [
        (sites[special.key], base_raw[site.start : site.end])
    ]
    require(
        len(undo) == 15
        and splice(patched, undo).encode('utf-8', 'surrogateescape')
        == base_raw.encode('utf-8', 'surrogateescape'),
        '反写不相等',
    )
    verify_firstpass_writes(
        changes,
        before_rows,
        after_rows,
        {i.key for i in (*manifest.approved, *manifest.held)},
    )
    baseline_files = files_in(layer / 'overlay')
    require(len(baseline_files) == 674, '基线 overlay 文件数量不符')
    out.mkdir(parents=False)
    candidate = out / 'candidate'
    shutil.copytree(layer / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patched.encode('utf-8', 'surrogateescape')
    )
    copied = files_in(candidate / 'overlay')
    require(
        copied.keys() == baseline_files.keys()
        and [
            k
            for k in copied
            if copied[k].read_bytes() != baseline_files[k].read_bytes()
        ]
        == [RULES],
        'overlay 文件差异异常',
    )
    receipts = [['csv', RULES, i.key, 'verified_write'] for i in manifest.approved]
    write_json(candidate / 'verified-mapped.json', ledger + receipts)
    write_json(candidate / 'result.json', receipts)
    shutil.copyfile(layer / 'changes.json', candidate / 'changes.json')
    require(
        (candidate / 'changes.json').read_bytes()
        == (layer / 'changes.json').read_bytes(),
        'changes.json 变化',
    )
    subprocess.run(
        [
            sys.executable,
            '-X',
            'utf8',
            '-m',
            'para_tranz.temporary_scripts.audit_rc9_data_dispositions',
            '--inventory',
            str(inventory),
            '--layer',
            str(candidate),
            '--stock',
            str(stock),
            '--output',
            str(out / 'audit'),
        ],
        cwd=ROOT,
        check=True,
    )
    actual = read_json(out / 'audit/summary.json')
    assert isinstance(actual, dict)
    require(
        actual['total'] == 17847
        and actual['write_receipts'] == 16448
        and actual['dispositions']['verified_write'] == 16444
        and actual['dispositions']['pending'] == 1365
        and actual['dispositions']['not_loaded'] == 28,
        '候选审计计数不符',
    )
    updated = read_json(out / 'audit/mapped-dispositions.json')
    assert isinstance(updated, list)
    expected_indices = {i.index for i in manifest.approved}
    require(
        {idx for idx, (a, b) in enumerate(zip(mapped, updated, strict=True)) if a != b}
        == expected_indices,
        '审计台账差异不符',
    )
    for idx in expected_indices:
        a, b = dict(mapped[idx]), dict(updated[idx])
        require(
            a.pop('resolution')['status'] == 'pending'
            and b.pop('resolution')['status'] == 'verified_write'
            and a == b,
            f'#{idx} 审计项异常',
        )
    write_json(
        out / 'evidence.json',
        {
            'baseline': str(anchor),
            'approved': 15,
            'held': 25,
            'reverse_bytes_equal': True,
            'overlay_files': 674,
            'audit': actual,
            'native_readback': 'not_run',
            'scenario_probe': 'not_run',
            'client_playtest': 'not_run',
        },
    )
    print(f'PASS fourth40: {out}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args().output)
