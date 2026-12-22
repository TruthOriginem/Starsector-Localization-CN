"""Migrate the 38 pending gaDHOending* RC9 keys (32 text, 5 script, 1 options)."""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
import shutil
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.utils.mapping import CsvMapItem

from .audit_rc9_data_dispositions import (
    rule_key,
    verify_rule_receipts,
)
from .migrate_data_batch import (
    RULES,
    csv_sites,
    normalize,
    splice,
)
from .migrate_nonrule_followup import read_base, require
from .rule_body_display_overlay_rc9 import (
    verify_native,
    write_json,
)
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_data_guards import (
    check_options,
    check_rule_text,
    rule_rows,
)
from .rule_options_first_batch import (
    Change,
    read_rules_file,
    rule_csv_token,
)

WORK = Path(__file__).resolve().parent
MANIFEST = WORK / 'gaDHOending_rc9_manifest.tsv'
MIN_BASELINE_RECEIPTS = 14072
TOTAL_RULES = 10627
TOTAL_ENDING_RULES = 83
EXPECTED_ENDING_PREEXISTING_RECEIPTS = 56
EXPECTED_PENDING_COUNT = 38

CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'notes')
ALL_RULE_FIELDS = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')

EXIT_RULES = (
    'gaDHOendingHeBelievesOut',
    'gaDHOendingHeBelievesOutAbyss',
    'gaDHOendingWrapUp3b',
    'gaDHOendingWrapUp3bAbyss',
)
LAST_WORD_RULES = tuple(f'gaDHOendingLastWord{c}' for c in 'ABCDE')
EXPECTED_ADD_CREDITS = {
    'gaDHOendingAskRewardDefault': 50000,
    'gaDHOendingAskReward20k': 20000,
    'gaDHOendingAskReward50k': 50000,
    'gaDHOendingAskReward100k': 100000,
    'gaDHOendingAskReward200k': 200000,
    'gaDHOendingHeBelievesPay20k': 20000,
    'gaDHOendingHeBelievesPay50k': 50000,
    'gaDHOendingHeBelievesPay100k': 100000,
    'gaDHOendingHeBelievesPay200k': 200000,
    'gaDHOendingPayDefault': 50000,
    'gaDHOendingHazardArrayFirst': 25000,
    'gaDHOendingHazard20k': 5000,
    'gaDHOendingHazard50k': 12500,
    'gaDHOendingHazard100k': 25000,
    'gaDHOendingHazard200k': 50000,
    'gaDHOendingHazardDefault': 12500,
}


@dataclass(frozen=True)
class ApprovedMigration:
    key: str
    rule_id: str
    field: str
    group: str
    inventory_status: str
    rc9_stock: str
    candidate: str
    rationale: str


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
                    group=r['group'],
                    inventory_status=r['inventory_status'],
                    rc9_stock=json.loads(r['rc9_stock_json']),
                    candidate=json.loads(r['candidate_json']),
                    rationale=r['rationale'],
                )
            )
    require(
        len(rows) == EXPECTED_PENDING_COUNT,
        f'Expected {EXPECTED_PENDING_COUNT} approvals, got {len(rows)}',
    )
    require(
        len({r.key for r in rows}) == EXPECTED_PENDING_COUNT,
        'Duplicate key in manifest',
    )
    require(
        Counter(r.field for r in rows) == {'text': 32, 'script': 5, 'options': 1},
        'Field count drift',
    )
    require(
        Counter(r.inventory_status for r in rows)
        == {
            'same_key_same_source_candidate': 30,
            'review_rule_action_or_markup': 6,
            'changed_source': 2,
        },
        'Inventory status count drift',
    )
    return rows


def verify_script_migration(rid: str, stock: str, candidate: str) -> None:
    s_lines = stock.split('\n')
    c_lines = candidate.split('\n')
    require(len(s_lines) == len(c_lines), f'{rid}: script line count changed')
    diffs = [
        (i, s, c)
        for i, (s, c) in enumerate(zip(s_lines, c_lines, strict=True))
        if s != c
    ]
    require(
        len(diffs) == 1,
        f'{rid}: expected exactly 1 modified script line, got {len(diffs)}',
    )
    idx, s_line, c_line = diffs[0]
    if rid == 'gaDHOendingFoundFirst1':
        require(
            idx == 0
            and s_line == 'Highlight "Threat"'
            and c_line == 'Highlight "威胁"',
            f'{rid}: unexpected Highlight diff {s_line!r} -> {c_line!r}',
        )
    else:
        expected_add = (
            'AddTextSmall "Transmitted exploration data to Academician Elek" highlight'
        )
        require(
            s_line == expected_add
            and c_line == 'AddTextSmall "已向 Elek 院士传输勘探数据" highlight',
            f'{rid}: unexpected AddTextSmall diff {s_line!r} -> {c_line!r}',
        )


def guard_baseline(
    stock_rows: Rows,
    base_rows: Rows,
    rc8_rows: Rows,
    donor_rows: Rows,
    prior_rule_keys: set[str],
    receipts: set[tuple[str, str, str]],
    approvals: list[ApprovedMigration],
) -> dict[str, object]:
    require(
        len(stock_rows) == TOTAL_RULES and list(stock_rows) == list(base_rows),
        '全表规则 ID 或数量/顺序漂移',
    )
    verify_rule_receipts(stock_rows, base_rows, receipts)

    ending_ids = [rid for rid in stock_rows if rid.startswith('gaDHOending')]
    require(
        len(ending_ids) == TOTAL_ENDING_RULES,
        f'Expected {TOTAL_ENDING_RULES} gaDHOending* rules, got {len(ending_ids)}',
    )

    target_by_key = {a.key: a for a in approvals}
    preexisting_ending_keys = {
        k for k in prior_rule_keys if k.startswith('rules.csv#gaDHOending')
    }
    require(
        len(preexisting_ending_keys) == EXPECTED_ENDING_PREEXISTING_RECEIPTS,
        (
            f'Expected {EXPECTED_ENDING_PREEXISTING_RECEIPTS} preexisting '
            f'gaDHOending receipts, got {len(preexisting_ending_keys)}'
        ),
    )
    require(
        not (preexisting_ending_keys & target_by_key.keys()),
        'Target keys already present in baseline receipts',
    )

    for rid in ending_ids:
        s_row, b_row = stock_rows[rid], base_rows[rid]
        for f in CONTROL_FIELDS:
            require(s_row[f] == b_row[f], f'{rid}.{f}: 控制或元数据字段在基底漂移')
        for f in ('script', 'text', 'options'):
            k = rule_key(rid, f)[2]
            if k in target_by_key:
                require(b_row[f] == s_row[f], f'{k}: 待迁移键在基底不为原版值')
            elif k in preexisting_ending_keys:
                require(
                    b_row[f] != s_row[f] or b_row[f] == donor_rows[rid][f],
                    f'{k}: 既有回执异常',
                )
            else:
                require(
                    b_row[f] == s_row[f], f'{k}: 非目标未登记键在基底发生未记录变化'
                )

    # Verify FoundFirst1 body+Highlight pairing and ZGR unlock rule control fields
    require(
        ('rules.csv#gaDHOendingFoundFirst1$text' in target_by_key)
        and ('rules.csv#gaDHOendingFoundFirst1$script' in target_by_key),
        'gaDHOendingFoundFirst1$text 与 $script Highlight 必须成组迁移',
    )
    if 'ZGRpostGADHOconfrontOpt' in stock_rows:
        for f in CONTROL_FIELDS:
            require(
                stock_rows['ZGRpostGADHOconfrontOpt'][f]
                == base_rows['ZGRpostGADHOconfrontOpt'][f],
                f'ZGRpostGADHOconfrontOpt.{f}: ZGR 解锁规则控制字段漂移',
            )

    # Verify adjacent gaDHOvisitElek* & gaDHOabyssEnd* untouched by target list
    for rid in stock_rows:
        if rid.startswith('gaDHOvisitElek') or rid.startswith('gaDHOabyssEnd'):
            for f in CONTROL_FIELDS:
                require(
                    stock_rows[rid][f] == base_rows[rid][f],
                    f'{rid}.{f}: 相邻规则控制字段漂移',
                )

    # Verify reward AddCredits exact args in gaDHOending*
    found_credits: dict[str, int] = {}
    for rid in ending_ids:
        m = re.findall(
            r'^AddCredits\s+(\d+)\s*$', stock_rows[rid]['script'], re.MULTILINE
        )
        if m:
            require(len(m) == 1, f'{rid}: multiple AddCredits')
            found_credits[rid] = int(m[0])
    require(
        found_credits == EXPECTED_ADD_CREDITS, f'AddCredits map drift: {found_credits}'
    )

    # Verify exit rules & LastWord unreachability
    for rid in EXIT_RULES:
        script_lines = stock_rows[rid]['script'].splitlines()
        require(
            '$global.gaDHO_completed = true' in script_lines
            and 'Call $global.gaDHO_ref updateStage' in script_lines
            and '$ignorePlayerCommRequests = true 7' in script_lines
            and '#FireBest gaDHOendingLastWord' in script_lines,
            f'{rid}: 退出控制或注释掉的 LastWord 行漂移',
        )
    non_comment_lastword = [
        rid
        for rid, row in stock_rows.items()
        if any(
            'gaDHOendingLastWord' in line and not line.lstrip().startswith('#')
            for line in row['script'].splitlines()
        )
    ]
    require(
        not non_comment_lastword,
        f'gaDHOendingLastWord unexpectedly triggered by {non_comment_lastword}',
    )
    for rid in LAST_WORD_RULES:
        require(
            stock_rows[rid]['trigger'] == 'gaDHOendingLastWord',
            f'{rid}: LastWord trigger drift',
        )

    # Validate each approval against stock/rc8/donor
    for a in approvals:
        require(
            stock_rows[a.rule_id][a.field] == a.rc9_stock, f'{a.key}: stock mismatch'
        )
        require(
            donor_rows[a.rule_id][a.field] == a.candidate, f'{a.key}: donor mismatch'
        )
        if a.inventory_status != 'changed_source':
            require(
                rc8_rows[a.rule_id][a.field] == a.rc9_stock,
                f'{a.key}: expected rc8 == stock',
            )
        if a.field == 'text':
            err = check_rule_text(a.rc9_stock, a.candidate)
            require(err is None, f'{a.key}: check_rule_text failed: {err}')
            if a.rule_id == 'gaDHOendingFoundFirst1':
                require(
                    '威胁' in a.candidate,
                    'gaDHOendingFoundFirst1$text missing 威胁 for Highlight',
                )
        elif a.field == 'options':
            require(
                '25%' in a.rc9_stock and '25%' in a.candidate,
                f'{a.key}: expected literal 25% preserved',
            )
            err = check_options(
                a.rc9_stock.replace('25%', '25'),
                a.candidate.replace('25%', '25'),
            )
            require(err is None, f'{a.key}: check_options failed: {err}')
        elif a.field == 'script':
            verify_script_migration(a.rule_id, a.rc9_stock, a.candidate)
        else:
            raise AssertionError(a.field)

    return {
        'total_rules': len(stock_rows),
        'ending_rules': len(ending_ids),
        'preexisting_ending_receipts': len(preexisting_ending_keys),
        'add_credits': found_credits,
        'unreachable_lastword_rules': list(LAST_WORD_RULES),
        'exit_rules_commented_lastword': list(EXIT_RULES),
    }


def apply_manifest(
    base_raw: str,
    stock_rows: Rows,
    base_rows: Rows,
    approvals: list[ApprovedMigration],
) -> tuple[str, list[Change], list[str]]:
    item = CsvMapItem('csv', RULES, 'id', ['text', 'script', 'options'])
    sites = csv_sites(base_raw, RULES, item)
    edits = []
    changes: list[Change] = []
    already_applied: list[str] = []
    expected_rows = {rid: dict(row) for rid, row in base_rows.items()}

    for a in approvals:
        site = sites[a.key]
        current = normalize(site.value)
        require(
            current == base_rows[a.rule_id][a.field],
            f'{a.key}: CSV cell vs parsed row mismatch',
        )
        if current == a.candidate:
            already_applied.append(a.key)
            continue
        require(
            current == a.rc9_stock == stock_rows[a.rule_id][a.field],
            f'{a.key}: unexpected baseline cell',
        )
        token = base_raw[site.start : site.end]
        replacement = rule_csv_token(token, site.value, a.candidate)
        edits.append((site, replacement))
        changes.append(Change(a.key, token, replacement))
        expected_rows[a.rule_id][a.field] = a.candidate

    patched_raw = splice(base_raw, edits)
    patched_rows = rule_rows(patched_raw)
    require(
        list(patched_rows) == list(expected_rows) and patched_rows == expected_rows,
        'Patched CSV deviates from expected 38-key delta',
    )
    if changes:
        patched_sites = csv_sites(patched_raw, RULES, item)
        reverse = [(patched_sites[c.key], c.before) for c in changes]
        require(
            splice(patched_raw, reverse) == base_raw, 'Reverse splice roundtrip failed'
        )
    return patched_raw, changes, already_applied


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
        'Output must be inside a TEMP dir outside repo/baseline/core/jars',
    )
    require(
        stock_csv == core / RULES and stock_csv.is_file(), 'Missing RC9 stock rules.csv'
    )

    approvals = read_manifest()
    tree = baseline / 'overlay'
    files = files_in(tree)
    require(len(files) == 674, f'Expected 674 overlay files, got {len(files)}')

    prior_ledger, prior_keys = read_base(baseline, expected_counts=None)
    require(
        len(prior_ledger) >= MIN_BASELINE_RECEIPTS,
        f'Expected >={MIN_BASELINE_RECEIPTS} receipts, got {len(prior_ledger)}',
    )
    for a in approvals:
        require((RULES, a.key) not in prior_keys, f'{a.key} already in baseline ledger')

    stock_raw = read_rules_file(stock_csv)
    base_raw = read_rules_file(tree / RULES)
    rc8_raw = read_rules_file(ROOT / 'original' / RULES)
    donor_raw = read_rules_file(ROOT / 'localization' / RULES)

    stock_rows = rule_rows(stock_raw)
    base_rows = rule_rows(base_raw)
    rc8_rows = rule_rows(rc8_raw)
    donor_rows = rule_rows(donor_raw)

    receipts = {(k, p, r) for k, p, r, _ in prior_ledger}
    prior_rule_keys = {r for k, p, r in receipts if k == 'csv' and p == RULES}

    witness_info = guard_baseline(
        stock_rows,
        base_rows,
        rc8_rows,
        donor_rows,
        prior_rule_keys,
        receipts,
        approvals,
    )

    patched_raw, changes, already = apply_manifest(
        base_raw, stock_rows, base_rows, approvals
    )
    require(
        not already and len(changes) == EXPECTED_PENDING_COUNT,
        'Expected exact 38 new writes',
    )

    # Verify idempotency: second pass changes nothing
    patched_rows = rule_rows(patched_raw)
    again_raw, again_changes, again_already = apply_manifest(
        patched_raw, stock_rows, patched_rows, approvals
    )
    require(
        again_raw == patched_raw
        and not again_changes
        and len(again_already) == EXPECTED_PENDING_COUNT,
        'Idempotency check failed',
    )

    # Verify full receipt integrity
    new_receipts = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    combined_ledger = prior_ledger + new_receipts
    combined_receipts = {(k, p, r) for k, p, r, _ in combined_ledger}
    verify_rule_receipts(stock_rows, patched_rows, combined_receipts)

    # Verify gaDHOvisitElek* untouched
    for rid in stock_rows:
        if rid.startswith('gaDHOvisitElek'):
            require(
                patched_rows[rid] == base_rows[rid], f'{rid}: gaDHOvisitElek* modified'
            )

    # Native RC9 readback + patched merger verification
    native_sites = [f'{a.rule_id}\t{a.field}' for a in approvals]
    native_log = verify_native(
        core, tree / RULES, patched_raw, native_sites, structured_jars
    )
    print(native_log.strip())

    # Unified patch diff
    patch_text = ''.join(
        difflib.unified_diff(
            base_raw.splitlines(keepends=True),
            patched_raw.splitlines(keepends=True),
            fromfile='a/data/campaign/rules.csv',
            tofile='b/data/campaign/rules.csv',
            n=1,
        )
    )

    if force and output.exists():
        shutil.rmtree(output)
    require(not output.exists(), f'Output already exists: {output}')

    with TemporaryDirectory(prefix='gadho-ending-stage-', dir=output.parent) as tmp:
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
                'writes': [asdict(c) for c in changes],
            },
        )
        write_json(
            stage / 'witness.json',
            {
                'baseline': str(baseline),
                'stock': str(stock_csv),
                'structured_jars': str(structured_jars),
                'prior_ledger_count': len(prior_ledger),
                'new_ledger_count': len(combined_ledger),
                'control_witness': witness_info,
                'approvals': [asdict(a) for a in approvals],
            },
        )
        shutil.copy2(MANIFEST, stage / MANIFEST.name)
        (stage / 'rules.csv.patch').write_text(
            patch_text, encoding='utf-8', newline='\n'
        )
        (stage / 'native-readback.log').write_text(native_log, encoding='utf-8')
        stage.rename(output)

    return {
        'output': str(output),
        'prior_ledger': len(prior_ledger),
        'new_ledger': len(combined_ledger),
        'written': len(new_receipts),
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
    summary = replay(
        args.baseline, args.stock, args.structured_jars, args.output, force=args.force
    )
    print(
        f'PASS {summary["prior_ledger"]} + {summary["written"]} = '
        f'{summary["new_ledger"]}; 673 unchanged data files'
    )


if __name__ == '__main__':
    main()
