"""Replay the verified RC8 body for the Galatia provost's declined offer."""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    ReviewRequired,
    normalize,
)
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    snapshot_anchors,
)
from para_tranz.temporary_scripts.rule_data_guards import check_rule_text, rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    apply_batch,
    read_rules_file,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPTS = HERE.parent
INDEX = 4997
RID = 'gaMeetingDecline'
KEY = f'rules.csv#{RID}$text'
RECEIPT = ('csv', RULES, KEY)


def require(ok, message):
    if not ok:
        raise ReviewRequired(message)


def load_approval():
    evidence = ROOT / 'docs/paratranz/data_migration_rule_text_fifth40_evidence.tsv'
    with evidence.open(encoding='utf-8', newline='') as stream:
        items = [
            row
            for row in csv.DictReader(stream, delimiter='\t')
            if row['old_key'] == KEY
        ]
    require(
        len(items) == 1 and int(items[0]['canonical_index_zero_based']) == INDEX,
        f'{KEY}: 证据索引不符',
    )
    item = items[0]
    source = json.loads(item['live_text_json'])
    mapped = json.loads(item['rc8_source_json'])
    translation = json.loads(item['rc8_translation_json'])
    require(
        source.count('\udc92') == 1
        and normalize(source.replace('\udc92', "'")) == mapped
        and json.loads(item['rc9_target_json']) == mapped
        and not check_rule_text(mapped, translation),
        f'{KEY}: 0x92、原文或旧译守卫不符',
    )
    return Approval(KEY, RID, source, translation), mapped


def verify_overlay(inventory, stock, overlay, receipts):
    if RECEIPT not in receipts:
        return
    approval, mapped = load_approval()
    row = inventory.get(RECEIPT)
    require(
        row is not None
        and row.status == 'same_key_same_source_candidate'
        and row.source == row.target == mapped
        and row.translation == approval.translation,
        f'{KEY}: canonical 盘点与批准的旧原文/旧译不符',
    )
    old, new = stock[RID], overlay[RID]
    require(
        old['text'] == approval.source
        and new['text'] == approval.translation
        and all(
            old[field] == new[field] for field in ('trigger', 'conditions', 'script')
        ),
        f'{KEY}: 实际字段或派发控制不符',
    )


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, payload):
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )


def replay(base, stock_path, out):
    approval, _ = load_approval()
    receipts = read_json(base / 'verified-mapped.json')
    keys = [tuple(r[:3]) for r in receipts]
    require(
        len(keys) == len(set(keys)) and RECEIPT not in keys, f'{KEY}: 基线存在重叠回执'
    )
    stock, baseline = map(read_rules_file, (stock_path, base / 'overlay' / RULES))
    patched, edits, skipped = apply_batch(baseline, stock, [approval], column='text')
    require(len(edits) == 1 and not skipped, f'{KEY}: 基线并非待迁移的单格原文')
    again, edits, skipped = apply_batch(patched, stock, [approval], column='text')
    require(again == patched and not edits and skipped == [KEY], f'{KEY}: 重放非幂等')
    candidate = out / 'candidate'
    shutil.copytree(base / 'overlay', candidate / 'overlay')
    (candidate / 'overlay' / RULES).write_bytes(
        patched.encode('utf-8', 'surrogateescape')
    )
    shutil.copyfile(base / 'changes.json', candidate / 'changes.json')
    added = [[*RECEIPT, 'verified_write']]
    write_json(candidate / 'verified-mapped.json', receipts + added)
    write_json(candidate / 'result.json', added)
    return candidate


def native(stock, base, candidate, formal, out):
    core = stock.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    reviewed = formal / 'reviewed'
    jars = [reviewed / name for name in REVIEWED_JARS]
    jars.extend(p for p in core.glob('*.jar') if p.name not in REVIEWED_JARS)
    classes = out / 'classes'
    classes.mkdir()
    cp = os.pathsep.join(str(p) for p in jars)

    def run(name, args, required=None):
        result = subprocess.run(
            list(map(str, args)),
            cwd=out,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace',
            check=False,
        )
        log = out / f'{name}.log'
        log.write_text(result.stdout, encoding='utf-8')
        require(
            result.returncode == 0 and (required is None or required in result.stdout),
            f'{name} 失败，见 {log}',
        )
        return result.stdout

    run(
        'compile',
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            cp,
            '-d',
            classes,
            HERE / 'VerifyGaDeclineRc9.java',
            SCRIPTS / 'VerifyAddTextSmall.java',
            SCRIPTS / 'VerifyRc9DisplayBodyReadback.java',
        ],
    )
    logger = SCRIPTS / 'rc9_kanta_options/log4j.properties'
    prefix = [
        java,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        '-Dlog4j.configuration=' + logger.as_uri(),
        '-cp',
        str(classes) + os.pathsep + cp,
    ]
    base_csv = base / 'overlay' / RULES
    candidate_csv = candidate / 'overlay' / RULES
    sites = out / 'sites.tsv'
    sites.write_text(f'{RID}\ttext\n', encoding='utf-8')
    run(
        'native-readback',
        [
            *prefix,
            'VerifyRc9DisplayBodyReadback',
            base_csv,
            candidate_csv,
            sites,
            reviewed / 'starfarer_obf.jar',
            out / 'readback-scratch',
        ],
        '10627 rule IDs; exactly 1 text changes.',
    )
    traces, warnings = [], []
    approval, _ = load_approval()
    for mode, rules_path in [
        ('stock', stock),
        ('baseline', base_csv),
        ('candidate', candidate_csv),
    ]:
        row = rule_rows(read_rules_file(rules_path))[RID]
        want = out / f'{mode}-expected.json'
        oracle = (
            approval.translation
            if mode == 'candidate'
            else approval.source.replace('\udc92', "'")
        )
        prefix_option, label = row['options'].split(':', 1)
        require(prefix_option == 'gaMeetingEnd', f'{mode}: 出口选项 ID 不符')
        write_json(want, {'text': oracle, 'option': label})
        marker = 'PASS gaMeetingDecline '
        maybe = run(
            mode,
            [
                *prefix,
                'VerifyGaDeclineRc9',
                rules_path.parents[2],
                want,
                reviewed / 'starfarer_obf.jar',
                reviewed / 'starfarer.api.jar',
            ],
            marker,
        )
        lines = maybe.splitlines()
        warnings.append(
            [line for line in lines if line.startswith('WARNING: variable')]
        )
        result = json.loads(
            next(line[len(marker) :] for line in lines if line.startswith(marker))
        )
        traces.append(
            [
                {k: v for k, v in scene.items() if k not in {'paragraph', 'option'}}
                for scene in result
            ]
        )
    require(
        traces[0] == traces[1] == traces[2]
        and len(warnings[0]) == 502
        and warnings[0] == warnings[1] == warnings[2],
        '派发轨迹或先前加载告警漂移',
    )
    require(
        rule_rows(read_rules_file(base_csv))[RID]['options']
        == rule_rows(read_rules_file(candidate_csv))[RID]['options'],
        '原有退出标签变化',
    )
    return {
        'traces': traces[0],
        'warnings': len(warnings[0]),
        'native_loaded_rules': 10627,
        'full_client': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    temp = Path(tempfile.gettempdir()).resolve()
    out = args.output.resolve()
    require(
        out.parent == temp and not out.exists(), '输出必须是 TEMP 下不存在的直属新目录'
    )
    pointers = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    start = snapshot_anchors(pointers, use_ptr)
    base, audit, use, formal = (
        Path(start[key]).resolve() for key in ('data', 'audit', 'use', 'formal')
    )
    stock = Path(read_json(base / 'changes.json')['stock']).resolve(strict=True)
    require(
        all(
            base_path != out and not base_path.is_relative_to(out)
            for base_path in (base, audit, use, formal, stock)
        ),
        '输出与锚点重叠',
    )
    before = read_json(audit / 'mapped-dispositions.json')
    require(
        len(before) == 17847
        and before[INDEX]['key'] == KEY
        and before[INDEX]['resolution']['status'] == 'pending',
        'live 第 4997 条非待审',
    )
    out.mkdir()
    candidate = replay(base, stock, out)
    audit_out = out / 'audit'
    inventory = use / 'data-inventory-checked/data-audit.json'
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
            str(audit_out),
        ],
        cwd=ROOT,
        check=True,
    )
    after = read_json(audit_out / 'mapped-dispositions.json')
    require(
        [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
        == [INDEX]
        and after[INDEX]['resolution']['status'] == 'verified_write',
        '整表审计差异超出 #4997',
    )
    report = native(stock, base, candidate, formal, out)
    require(snapshot_anchors(pointers, use_ptr) == start, '重放期间锚点变化')
    write_json(
        out / 'evidence.json',
        {
            'anchors': start,
            'native': report,
            'summary': read_json(audit_out / 'summary.json'),
        },
    )
    print(f'PASS {KEY}: {out}')


if __name__ == '__main__':
    main()
