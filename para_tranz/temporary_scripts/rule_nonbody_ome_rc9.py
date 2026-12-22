"""Migrate the 6 pure-display RC9 non-body ome_* keys and hold 2 pending scripts."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import shutil
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.utils.mapping import CsvMapItem

from .audit_rc9_data_dispositions import (
    OFFICER_LEGACY_DENY_TEXTS,
    rule_key,
    verify_officer_retired_publishers,
    verify_rule_receipts,
)
from .migrate_data_batch import (
    RULES,
    ReviewRequired,
    csv_sites,
    normalize,
    splice,
)
from .migrate_nonrule_followup import read_base, require
from .rule_body_display_overlay_rc9 import verify_native, write_json
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_ome_rc9 import (
    ManifestData as BodyManifest,
)
from .rule_body_ome_rc9 import (
    Witness as BodyWitness,
)
from .rule_body_ome_rc9 import (
    _check_closure_and_buckets,
    check_retired_publishers,
)
from .rule_body_ome_rc9 import (
    read_manifest as read_body_manifest,
)
from .rule_body_ome_rc9 import (
    read_witness as read_body_witness,
)
from .rule_bornanew_buyer_rc9 import JARS
from .rule_data_guards import (
    VARIABLE,
    check_display_markup,
    check_options,
    rule_rows,
)
from .rule_options_first_batch import (
    Change,
    read_rules_file,
    rule_csv_token,
)

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / 'rule_nonbody_ome_rc9.tsv'
HOLDS = HERE / 'rule_nonbody_ome_rc9_holds.tsv'

TARGET_8_KEYS = {
    'rules.csv#ome_askHire$options',
    'rules.csv#ome_askSkillsSel$script',
    'rules.csv#ome_askSkillsSelNoSkillAdmin$script',
    'rules.csv#ome_askHireSel$script',
    'rules.csv#ome_askHireSelMerc$script',
    'rules.csv#ome_askHireSelAdmin$script',
    'rules.csv#ome_hireOptionsNormalMerc$script',
    'rules.csv#ome_hireYesSel$script',
}

ADD_TEXT_LINE = re.compile(
    r'^(?P<lead>AddText ")(?P<label>(?:[^"\\]|\\["n])+)(?P<tail>")$'
)
STORY_OPTION_LINE = re.compile(
    r'^(?P<lead>SetStoryOption ome_hireYes 1 hireMerc '
    r'ui_char_spent_story_point_leadership ")'
    r'(?P<label>[^"\\]+)(?P<tail>")$'
)
INDENT = re.compile(r'^[ \t]*(?:[-*] +)?')
MIN_BASELINE_RECEIPTS = 14066


@dataclass(frozen=True)
class ApprovedMigration:
    key: str
    rule_id: str
    field: str
    rc9_stock: str
    candidate: str
    rationale: str


@dataclass(frozen=True)
class HeldKey:
    key: str
    rule_id: str
    field: str
    status: str
    reason: str
    rc9_stock: str
    rc8_orig: str
    rc8_zh: str


def read_manifest(path: Path = MANIFEST) -> list[ApprovedMigration]:
    rows: list[ApprovedMigration] = []
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        for r in reader:
            rows.append(
                ApprovedMigration(
                    key=r['old_key'],
                    rule_id=r['rule_id'],
                    field=r['field'],
                    rc9_stock=json.loads(r['rc9_stock_json']),
                    candidate=json.loads(r['candidate_json']),
                    rationale=r['rationale'],
                )
            )
    require(len(rows) == 6, f'Expected 6 approved keys, got {len(rows)}')
    return rows


def read_holds(path: Path = HOLDS) -> list[HeldKey]:
    rows: list[HeldKey] = []
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE, strict=True)
        for r in reader:
            rows.append(
                HeldKey(
                    key=r['key'],
                    rule_id=r['rule_id'],
                    field=r['field'],
                    status=r['status'],
                    reason=r['reason'],
                    rc9_stock=json.loads(r['rc9_stock_json']),
                    rc8_orig=json.loads(r['rc8_orig_json']),
                    rc8_zh=json.loads(r['rc8_zh_json']),
                )
            )
    require(len(rows) == 2, f'Expected 2 held keys, got {len(rows)}')
    return rows


def verify_display_script_migration(rid: str, stock: str, candidate: str) -> None:
    s_lines = stock.split('\n')
    c_lines = candidate.split('\n')
    require(len(s_lines) == len(c_lines), f'{rid}: script line count changed')
    changed = 0
    for idx, (s, c) in enumerate(zip(s_lines, c_lines, strict=True)):
        if s == c:
            continue
        changed += 1
        if m_s := ADD_TEXT_LINE.fullmatch(s):
            m_c = ADD_TEXT_LINE.fullmatch(c)
            require(
                m_c is not None, f'{rid}[{idx}]: candidate is not a clean AddText line'
            )
            assert m_c is not None
            require(
                (m_s['lead'], m_s['tail']) == (m_c['lead'], m_c['tail']),
                f'{rid}[{idx}]: AddText outer delimiter changed',
            )
            s_lbl, c_lbl = m_s['label'], m_c['label']
            require(
                s_lbl.startswith(r'\"') == c_lbl.startswith(r'\"')
                and s_lbl.endswith(r'\"') == c_lbl.endswith(r'\"'),
                f'{rid}[{idx}]: escaped quote boundary mismatch',
            )
            s_clean = s_lbl.replace(r'\"', '').replace(r'\n', '\n')
            c_clean = c_lbl.replace(r'\"', '').replace(r'\n', '\n')
            err = check_display_markup(s_clean, c_clean)
            require(err is None, f'{rid}[{idx}]: display markup/var error: {err}')
            require(
                [INDENT.findall(p) for p in s_lbl.split(r'\n')]
                == [INDENT.findall(p) for p in c_lbl.split(r'\n')],
                f'{rid}[{idx}]: paragraph indentation changed',
            )
        elif m_s := STORY_OPTION_LINE.fullmatch(s):
            m_c = STORY_OPTION_LINE.fullmatch(c)
            require(
                m_c is not None,
                f'{rid}[{idx}]: candidate is not a clean SetStoryOption line',
            )
            assert m_c is not None
            require(
                (m_s['lead'], m_s['tail']) == (m_c['lead'], m_c['tail']),
                f'{rid}[{idx}]: SetStoryOption semantic parameters changed',
            )
            err = check_display_markup(m_s['label'], m_c['label'])
            require(
                err is None, f'{rid}[{idx}]: SetStoryOption logText markup error: {err}'
            )
        else:
            raise ReviewRequired(
                f'{rid}[{idx}]: unapproved command line modified: {s!r} -> {c!r}'
            )
    require(changed > 0, f'{rid}: expected at least one changed display line')


def guard_baseline(
    stock_rows: Rows,
    base_rows: Rows,
    rc8_rows: Rows,
    donor_rows: Rows,
    prior_rule_keys: set[str],
    receipts: set[tuple[str, str, str]],
    approvals: list[ApprovedMigration],
    holds: list[HeldKey],
    body_witness: BodyWitness,
    body_manifest: BodyManifest,
) -> dict[str, list[str]]:
    require(
        len(stock_rows) == 10627 and list(stock_rows) == list(base_rows),
        '全表规则 ID 或顺序漂移',
    )
    runtime_buckets = _check_closure_and_buckets(
        stock_rows, base_rows, body_manifest.routes, body_witness
    )
    check_retired_publishers(stock_rows, body_witness)
    check_retired_publishers(base_rows, body_witness)
    verify_officer_retired_publishers(stock_rows)
    verify_officer_retired_publishers(base_rows)
    verify_rule_receipts(stock_rows, base_rows, receipts)

    active_ome_stock = {rid for rid in stock_rows if rid.startswith('ome_')}
    require(active_ome_stock == body_manifest.routes.keys(), '在役 ome_* 规则集漂移')

    # Accept the 7 Batch 1 body writes in baseline without relaxing any other controls.
    body_zh = {a.rule_id: a.translation for a in body_manifest.approvals}
    preexisting = body_witness['preexisting_ome_writes']
    for rid in body_manifest.routes:
        s_row, b_row = stock_rows[rid], base_rows[rid]
        for field in ('id', 'trigger', 'conditions', 'notes'):
            require(
                s_row[field] == b_row[field],
                f'{rid}.{field}: 军官招募控制或元数据字段漂移',
            )
        expected_text = (
            body_zh[rid]
            if rid in body_zh
            else preexisting.get(rid, {}).get('text', s_row['text'])
        )
        if rid in body_zh:
            require(
                rule_key(rid, 'text')[2] in prior_rule_keys,
                f'{rid}.text: 缺少第一批正文写入回执',
            )
        require(
            b_row['text'] == expected_text, f'{rid}.text: 基底正文与已批准或原版不符'
        )
        require(b_row['script'] == s_row['script'], f'{rid}.script: 基底脚本意外变化')
        expected_opts = preexisting.get(rid, {}).get('options', s_row['options'])
        require(b_row['options'] == expected_opts, f'{rid}.options: 基底选项意外变化')

    for rid, pre in preexisting.items():
        for field in pre:
            require(
                rule_key(rid, field)[2] in prior_rule_keys,
                f'{rid}.{field}: 缺少既有 ome_* 回执',
            )

    for h in holds:
        require(
            h.key not in prior_rule_keys
            and stock_rows[h.rule_id][h.field]
            == h.rc9_stock
            == base_rows[h.rule_id][h.field],
            f'{h.key}: stock/baseline drift',
        )
        require(rc8_rows[h.rule_id][h.field] == h.rc8_orig, f'{h.key}: rc8 orig drift')
        require(donor_rows[h.rule_id][h.field] == h.rc8_zh, f'{h.key}: rc8 zh drift')
        if h.rule_id == 'ome_askSkillsSelNoSkillAdmin':
            require(
                Counter(VARIABLE.findall(h.rc9_stock))
                != Counter(VARIABLE.findall(h.rc8_zh)),
                'Expected variable count mismatch on ome_askSkillsSelNoSkillAdmin',
            )
            require(
                '管理者' in h.rc8_zh and '管理员' not in h.rc8_zh,
                'Expected term mismatch',
            )
        elif h.rule_id == 'ome_askHireSelMerc':
            require(
                ' credit ' in h.rc8_zh,
                "Expected untranslated 'credit' in ome_askHireSelMerc",
            )
            require(
                r'\n\n ' in h.rc8_zh,
                'Expected leading space after \\n\\n in ome_askHireSelMerc',
            )

    for a in approvals:
        require(
            a.key not in prior_rule_keys
            and stock_rows[a.rule_id][a.field]
            == a.rc9_stock
            == base_rows[a.rule_id][a.field],
            f'{a.key}: stock/baseline mismatch',
        )
        if a.field == 'options':
            err = check_options(a.rc9_stock, a.candidate)
            require(err is None, f'{a.key}: check_options failed: {err}')
            require(
                donor_rows[a.rule_id][a.field] == a.candidate,
                f'{a.key}: donor mismatch',
            )
        else:
            verify_display_script_migration(a.rule_id, a.rc9_stock, a.candidate)
            if a.rule_id != 'ome_askHireSel':
                require(
                    donor_rows[a.rule_id][a.field] == a.candidate,
                    f'{a.key}: donor mismatch',
                )
            else:
                d_lines = donor_rows[a.rule_id][a.field].split('\n')
                c_lines = a.candidate.split('\n')
                require(
                    c_lines[0] == d_lines[0]
                    and c_lines[4] == d_lines[3]
                    and c_lines[3] == 'CallEvent $ome_eventRef printActive',
                    'ome_askHireSel splice mismatch vs RC8 donor + RC9 printActive',
                )
    return runtime_buckets


def _write_rc8_hire_bucket_csv(rc8_raw: str, dest: Path) -> None:
    reader = csv.reader(io.StringIO(rc8_raw))
    header = next(reader)
    selected = [
        row for row in reader if len(row) > 1 and row[1] == 'PopulateOptionsHire'
    ]
    require(
        len(selected) == 7,
        f'RC8 PopulateOptionsHire 须有 7 行，实得 {len(selected)}',
    )
    with dest.open('w', encoding='utf-8', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(selected)


def _build_retired_manifest(
    rc8_rows: Rows,
    stock_rows: Rows,
    patched_rows: Rows,
    runtime_buckets: Mapping[str, list[str]],
) -> dict[str, object]:
    old_hire = [
        rid for rid, r in rc8_rows.items() if r['trigger'] == 'PopulateOptionsHire'
    ]
    require(
        len(old_hire) == 7,
        f'RC8 PopulateOptionsHire 须有 7 个规则，实得 {len(old_hire)}',
    )
    active_hire = runtime_buckets['PopulateOptionsHire']
    return {
        'legacy_option_text': OFFICER_LEGACY_DENY_TEXTS[0],
        'old_buckets': {'PopulateOptionsHire': old_hire},
        'buckets': {
            'PopulateOptionsHire': active_hire,
            'FireAllIntercept': runtime_buckets['FireAllIntercept'],
            'DialogOptionSelected': runtime_buckets['DialogOptionSelected'],
        },
        'rc8': {rid: {'options': rc8_rows[rid]['options']} for rid in old_hire},
        'stock': {rid: {'options': stock_rows[rid]['options']} for rid in active_hire},
        'baseline': {
            rid: {'options': patched_rows[rid]['options']} for rid in active_hire
        },
    }


def replay(
    baseline: Path,
    stock_csv: Path,
    structured_jars: Path,
    output: Path,
    *,
    force: bool = False,
) -> dict[str, object]:
    baseline, stock_csv, structured_jars, output = (
        p.resolve() for p in (baseline, stock_csv, structured_jars, output)
    )
    temp_root = Path(gettempdir()).resolve()
    core = stock_csv.parents[2]
    require(
        output != temp_root
        and output.is_relative_to(temp_root)
        and output.parent.is_dir()
        and not any(
            output.is_relative_to(p) for p in (ROOT, baseline, core, structured_jars)
        ),
        'Output must be inside a new TEMP dir outside repo/baseline/core/jars',
    )
    require(
        stock_csv == core / RULES
        and stock_csv.is_file()
        and all((structured_jars / jar).is_file() for jar in JARS),
        'Missing RC9 stock rules.csv or formal 4 jars',
    )

    approvals = read_manifest()
    holds = read_holds()
    require(
        {a.key for a in approvals} | {h.key for h in holds} == TARGET_8_KEYS
        and not ({a.key for a in approvals} & {h.key for h in holds}),
        '8-key partition mismatch',
    )
    body_witness = read_body_witness()
    body_manifest = read_body_manifest(witness=body_witness)

    tree = baseline / 'overlay'
    files = files_in(tree)
    require(len(files) == 674, f'Expected 674 overlay files, got {len(files)}')

    prior_ledger, prior_keys = read_base(baseline, expected_counts=None)
    require(
        len(prior_ledger) >= MIN_BASELINE_RECEIPTS,
        f'Expected >={MIN_BASELINE_RECEIPTS} receipts, got {len(prior_ledger)}',
    )
    for k in TARGET_8_KEYS:
        require((RULES, k) not in prior_keys, f'{k} already present in baseline ledger')

    rc8_csv = ROOT / 'original' / RULES
    stock_raw = read_rules_file(stock_csv)
    base_raw = read_rules_file(tree / RULES)
    rc8_raw = read_rules_file(rc8_csv)
    donor_raw = read_rules_file(ROOT / 'localization' / RULES)

    stock_rows = rule_rows(stock_raw)
    base_rows = rule_rows(base_raw)
    rc8_rows = rule_rows(rc8_raw)
    donor_rows = rule_rows(donor_raw)

    receipts = {(k, p, r) for k, p, r, _ in prior_ledger}
    prior_rule_keys = {r for k, p, r in receipts if k == 'csv' and p == RULES}

    runtime_buckets = guard_baseline(
        stock_rows,
        base_rows,
        rc8_rows,
        donor_rows,
        prior_rule_keys,
        receipts,
        approvals,
        holds,
        body_witness,
        body_manifest,
    )

    sites = csv_sites(
        base_raw, RULES, CsvMapItem('csv', RULES, 'id', ['options', 'script'])
    )
    edits = []
    changes: list[Change] = []
    new_receipts: list[list[str]] = []
    expected_rows = {rid: dict(row) for rid, row in base_rows.items()}

    for a in approvals:
        site = sites[a.key]
        require(
            normalize(site.value) == a.rc9_stock,
            f'{a.key}: physical CSV cell mismatch',
        )
        token = base_raw[site.start : site.end]
        replacement = rule_csv_token(token, site.value, a.candidate)
        edits.append((site, replacement))
        changes.append(Change(a.key, token, replacement))
        new_receipts.append(['csv', RULES, a.key, 'verified_write'])
        expected_rows[a.rule_id][a.field] = a.candidate

    patched_raw = splice(base_raw, edits)
    patched_rows = rule_rows(patched_raw)
    require(
        list(patched_rows) == list(expected_rows) and patched_rows == expected_rows,
        'Patched rules.csv deviates from expected 6-field delta',
    )

    patched_sites = csv_sites(
        patched_raw, RULES, CsvMapItem('csv', RULES, 'id', ['options', 'script'])
    )
    reverse = [(patched_sites[c.key], c.before) for c in changes]
    require(splice(patched_raw, reverse) == base_raw, 'Reverse splice failed')

    combined_ledger = prior_ledger + new_receipts
    combined_receipts = {(k, p, r) for k, p, r, _ in combined_ledger}
    verify_rule_receipts(stock_rows, patched_rows, combined_receipts)
    verify_officer_retired_publishers(patched_rows)

    native_log = verify_native(
        core,
        tree / RULES,
        patched_raw,
        [f'{a.rule_id}\t{a.field}' for a in approvals],
        structured_jars,
    )
    print(native_log.strip())

    if force and output.exists():
        shutil.rmtree(output)
    require(not output.exists(), f'Output already exists: {output}')

    with TemporaryDirectory(prefix='ome-nonbody-stage-', dir=output.parent) as tmp:
        stage = Path(tmp) / 'layer'
        overlay = stage / 'overlay'
        shutil.copytree(tree, overlay)
        (overlay / RULES).write_bytes(
            patched_raw.encode('utf-8', errors='surrogateescape')
        )

        after_files = files_in(overlay)
        changed_files = {
            name
            for name, p in files.items()
            if p.read_bytes() != after_files[name].read_bytes()
        }
        require(
            files.keys() == after_files.keys() and changed_files == {RULES},
            f'Unexpected changed files: {changed_files}',
        )

        write_json(stage / 'result.json', new_receipts)
        write_json(stage / 'verified-mapped.json', combined_ledger)
        write_json(
            stage / 'changes.json',
            {
                'baseline': str(baseline),
                'stock': str(stock_csv),
                'structured_jars': str(structured_jars),
                'approved_count': len(approvals),
                'held_count': len(holds),
                'writes': [asdict(c) for c in changes],
            },
        )
        shutil.copy2(HOLDS, stage / 'holds.tsv')
        (stage / 'native-readback.log').write_text(native_log, encoding='utf-8')
        _write_rc8_hire_bucket_csv(rc8_raw, stage / 'rc8-hire-bucket.csv')
        write_json(
            stage / 'reused-retired-manifest.json',
            _build_retired_manifest(
                rc8_rows, stock_rows, patched_rows, runtime_buckets
            ),
        )
        write_json(
            stage / 'witness.json',
            {
                'baseline': str(baseline),
                'stock': str(stock_csv),
                'structured_jars': str(structured_jars),
                'prior_ledger_count': len(prior_ledger),
                'new_ledger_count': len(combined_ledger),
                'approved': [asdict(a) for a in approvals],
                'held': [asdict(h) for h in holds],
            },
        )
        stage.rename(output)

    return {
        'output': str(output),
        'prior_ledger': len(prior_ledger),
        'new_ledger': len(combined_ledger),
        'written': len(new_receipts),
        'held': len(holds),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--stock', type=Path, required=True)
    parser.add_argument(
        '--structured-jars',
        '--reviewed-jars',
        dest='structured_jars',
        type=Path,
        required=True,
    )
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    try:
        summary = replay(
            args.baseline,
            args.stock,
            args.structured_jars,
            args.output,
            force=args.force,
        )
    except (OSError, ValueError, KeyError, IndexError, csv.Error) as exc:
        parser.error(str(exc))
    print(
        f'PASS {summary["prior_ledger"]} + {summary["written"]} = '
        f'{summary["new_ledger"]}; '
        f'{summary["held"]} holds preserved; 673 unchanged data files'
    )


if __name__ == '__main__':
    main()
