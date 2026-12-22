"""Migrate 33 approved gaPZ keys into the isolated Windows RC9 layer."""

from __future__ import annotations

import argparse
import base64
import csv
import difflib
import json
import re
import shutil
import subprocess
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    csv_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base, require
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import (
    verify_native,
    write_json,
)
from para_tranz.temporary_scripts.rule_body_firebest50 import files_in
from para_tranz.temporary_scripts.rule_body_firebest_handoff_rc9 import ROOT, Rows
from para_tranz.temporary_scripts.rule_data_guards import (
    ADD_TEXT_SMALL,
    check_display_markup,
    check_rule_text,
    rule_rows,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Change,
    read_rules_file,
    rule_csv_token,
)
from para_tranz.utils.mapping import CsvMapItem

WORK = Path(__file__).resolve().parent
DISPOSITIONS_58 = WORK / 'gapz_58_dispositions.tsv'
MANIFEST_33 = WORK / 'gapz_approved_33_manifest.tsv'
MIN_BASELINE_RECEIPTS = 14100
TOTAL_RULES = 10627
EXPECTED_PENDING_GAPZ_TOTAL = 58
EXPECTED_APPROVED_COUNT = 33
EXPECTED_HOLD_COUNT = 25

CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'notes')
PROTECTED_PREFIXES = ('GAKARayanArroyo', 'gaFC', 'gaDHO', 'GAPZ')
HIGHLIGHT_RULES = {
    'gaPZ_adminAstraia3a': '$gaPZ_culannBribe',
    'gaPZ_rkFollowPath': '$gaPZ_rkTithe',
    'gaPZ_ttHubAccept': '$entity.ttZigLowBuyPrice',
}
ADD_TEXT_LINE = re.compile(r'^AddText "(?P<label>(?:[^"\\]|\\["\\])*)"\Z')


@dataclass(frozen=True)
class ApprovedMigration:
    key: str
    rule_id: str
    field: str
    cluster: str
    inventory_status: str
    rc9_stock: str
    candidate: str
    rationale: str


@dataclass(frozen=True)
class DispositionRecord:
    key: str
    rule_id: str
    field: str
    cluster: str
    inventory_status: str
    disposition: str
    reason_code: str
    publisher_chain: str
    reason_detail: str
    rc9_stock: str
    rc8_orig: str
    rc8_zh: str
    candidate: str | None


def read_dispositions(path: Path = DISPOSITIONS_58) -> list[DispositionRecord]:
    rows: list[DispositionRecord] = []
    with path.open(encoding='utf-8', newline='') as fh:
        reader = csv.DictReader(fh, delimiter='\t', strict=True)
        for r in reader:
            rows.append(
                DispositionRecord(
                    key=r['old_key'],
                    rule_id=r['rule_id'],
                    field=r['field'],
                    cluster=r['cluster'],
                    inventory_status=r['inventory_status'],
                    disposition=r['disposition'],
                    reason_code=r['reason_code'],
                    publisher_chain=r['publisher_chain'],
                    reason_detail=r['reason_detail'],
                    rc9_stock=json.loads(r['rc9_stock_json']),
                    rc8_orig=json.loads(r['rc8_orig_json']),
                    rc8_zh=json.loads(r['rc8_zh_json']),
                    candidate=json.loads(r['candidate_json']),
                )
            )
    require(
        len(rows) == EXPECTED_PENDING_GAPZ_TOTAL,
        f'Expected 58 dispositions, got {len(rows)}',
    )
    require(
        len({r.key for r in rows}) == EXPECTED_PENDING_GAPZ_TOTAL,
        'Duplicate key in 58 dispositions',
    )
    require(
        all(r.key.startswith('rules.csv#gaPZ') for r in rows),
        'Out-of-scope key in 58 dispositions',
    )
    require(
        Counter(r.inventory_status for r in rows)
        == {
            'same_key_same_source_candidate': 55,
            'review_rule_action_or_markup': 2,
            'changed_source': 1,
        },
        'Inventory status drift in 58 dispositions',
    )
    require(
        Counter(r.disposition for r in rows)
        == {
            'approved_write': EXPECTED_APPROVED_COUNT,
            'hold_review': EXPECTED_HOLD_COUNT,
        },
        'Disposition split drift',
    )
    return rows


def read_manifest(path: Path = MANIFEST_33) -> list[ApprovedMigration]:
    rows: list[ApprovedMigration] = []
    with path.open(encoding='utf-8', newline='') as fh:
        reader = csv.DictReader(fh, delimiter='\t', strict=True)
        for r in reader:
            cand = json.loads(r['candidate_json'])
            require(
                isinstance(cand, str) and bool(cand), f'{r["old_key"]}: empty candidate'
            )
            rows.append(
                ApprovedMigration(
                    key=r['old_key'],
                    rule_id=r['rule_id'],
                    field=r['field'],
                    cluster=r['cluster'],
                    inventory_status=r['inventory_status'],
                    rc9_stock=json.loads(r['rc9_stock_json']),
                    candidate=cand,
                    rationale=r['reason_detail'],
                )
            )
    require(
        len(rows) == EXPECTED_APPROVED_COUNT,
        f'Expected {EXPECTED_APPROVED_COUNT} approvals, got {len(rows)}',
    )
    require(
        len({r.key for r in rows}) == EXPECTED_APPROVED_COUNT,
        'Duplicate key in manifest',
    )
    require(
        Counter(r.field for r in rows) == {'text': 31, 'script': 2}, 'Field count drift'
    )
    require(
        Counter(r.inventory_status for r in rows)
        == {'same_key_same_source_candidate': 31, 'review_rule_action_or_markup': 2},
        'Unexpected inventory status in approved manifest',
    )
    return rows


def verify_script_display(rule_id: str, stock_script: str, cand_script: str) -> str:
    """Validate script migration strictly affects only the display string literal."""
    stock_lines = stock_script.split('\n')
    cand_lines = cand_script.split('\n')
    require(
        len(stock_lines) == len(cand_lines), f'{rule_id}: script line count changed'
    )
    if rule_id == 'gaPZ_cotton':
        require(len(stock_lines) == 5, f'{rule_id}: expected 5 lines')
        require(stock_lines[:4] == cand_lines[:4], f'{rule_id}: control lines changed')
        require(
            stock_lines[:4]
            == [
                'unset $global.gaPZ_brotherCottonEncounter',
                'FireBest BarShuttleDownPrintDesc',
                'FireBest BarPrintDesc',
                'BarCMD playAmbience',
            ],
            f'{rule_id}: unexpected stock control lines',
        )
        m_src = ADD_TEXT_LINE.fullmatch(stock_lines[4])
        m_dst = ADD_TEXT_LINE.fullmatch(cand_lines[4])
        require(
            m_src is not None and m_dst is not None, f'{rule_id}: invalid AddText line'
        )
        assert m_src is not None and m_dst is not None
        src_unesc = m_src['label'].replace('\\"', '"').replace('\\\\', '\\')
        dst_unesc = m_dst['label'].replace('\\"', '"').replace('\\\\', '\\')
        require(
            '$' not in src_unesc and '$' not in dst_unesc,
            f'{rule_id}: unexpected variable in AddText',
        )
        return dst_unesc
    if rule_id == 'gaPZ_cottonLight':
        require(len(stock_lines) == 3, f'{rule_id}: expected 3 lines')
        require(
            stock_lines[0] == cand_lines[0] == '$player.gotBookOfLuddFromCotton = true'
            and stock_lines[2] == cand_lines[2] == 'FireBest GAPZCottonSelCont4',
            f'{rule_id}: control lines changed',
        )
        m_src = ADD_TEXT_SMALL.fullmatch(stock_lines[1])
        m_dst = ADD_TEXT_SMALL.fullmatch(cand_lines[1])
        require(m_src is not None and m_dst is not None, f'{rule_id}: invalid markup')
        assert m_src is not None and m_dst is not None
        require(
            m_src['prefix'] == m_dst['prefix']
            and m_src['suffix'] == m_dst['suffix'] == '" highlight',
            f'{rule_id}: AddTextSmall wrapper/color changed',
        )
        err = check_display_markup(m_src['label'], m_dst['label'])
        require(err is None, f'{rule_id}: AddTextSmall markup error: {err}')
        return m_dst['label']
    raise ValueError(f'Unsupported script migration rule: {rule_id}')


def guard_baseline(
    stock_rows: Rows,
    base_rows: Rows,
    rc8_rows: Rows,
    donor_rows: Rows,
    prior_rule_keys: set[str],
    approvals: list[ApprovedMigration],
    dispositions: list[DispositionRecord],
) -> dict[str, object]:
    require(
        len(stock_rows) == TOTAL_RULES,
        f'Expected {TOTAL_RULES} RC9 rules, got {len(stock_rows)}',
    )
    require(
        list(base_rows) == list(stock_rows),
        'Baseline rule ID order diverges from stock',
    )

    # Control fields in baseline must equal stock for every rule in rules.csv
    for rid, s_row in stock_rows.items():
        b_row = base_rows[rid]
        for f in CONTROL_FIELDS:
            require(
                b_row[f] == s_row[f],
                f'{rid}.{f}: baseline control field drift vs stock',
            )

    # All 58 entries must still be absent from the baseline receipts.
    for d in dispositions:
        require(d.key not in prior_rule_keys, f'{d.key}: already in baseline receipts')
        require(
            base_rows[d.rule_id][d.field]
            == d.rc9_stock
            == stock_rows[d.rule_id][d.field],
            f'{d.key}: baseline/stock mismatch',
        )
        require(
            rc8_rows[d.rule_id][d.field] == d.rc8_orig,
            f'{d.key}: RC8 original mismatch',
        )
        require(
            donor_rows[d.rule_id][d.field] == d.rc8_zh, f'{d.key}: RC8 donor mismatch'
        )

    # Validate the 33 approved items
    for a in approvals:
        require(
            stock_rows[a.rule_id][a.field] == a.rc9_stock, f'{a.key}: stock mismatch'
        )
        require(
            donor_rows[a.rule_id][a.field] == a.candidate, f'{a.key}: donor mismatch'
        )
        require(
            rc8_rows[a.rule_id][a.field] == a.rc9_stock,
            f'{a.key}: expected RC8 == RC9 stock',
        )
        if a.field == 'text':
            err = check_rule_text(a.rc9_stock, a.candidate)
            require(err is None, f'{a.key}: check_rule_text failed: {err}')
            if a.rule_id in HIGHLIGHT_RULES:
                tok = HIGHLIGHT_RULES[a.rule_id]
                require(tok in a.candidate, f'{a.key}: missing Highlight token {tok}')
                require(
                    f'Highlight {tok}' in stock_rows[a.rule_id]['script'],
                    f'{a.key}: stock script missing Highlight',
                )
        elif a.field == 'script':
            verify_script_display(a.rule_id, a.rc9_stock, a.candidate)
        else:
            raise AssertionError(a.field)

    return {
        'total_rules': len(stock_rows),
        'pending_gapz_58': len(dispositions),
        'approved_33': len(approvals),
        'held_25': len(dispositions) - len(approvals),
        'highlight_tokens': HIGHLIGHT_RULES,
    }


def apply_manifest(
    base_raw: str,
    stock_rows: Rows,
    base_rows: Rows,
    approvals: list[ApprovedMigration],
) -> tuple[str, list[Change], list[str]]:
    item = CsvMapItem('csv', RULES, 'id', ['text', 'script'])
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
        'Patched CSV deviates from expected 33-key delta',
    )
    if changes:
        patched_sites = csv_sites(patched_raw, RULES, item)
        reverse = [(patched_sites[c.key], c.before) for c in changes]
        require(
            splice(patched_raw, reverse) == base_raw, 'Reverse splice roundtrip failed'
        )
    return patched_raw, changes, already_applied


def verify_add_text_commands(core: Path, approvals: list[ApprovedMigration]) -> str:
    java = core.parent / 'jre/bin/java.exe'
    require(java.is_file(), 'RC9 bundled JRE missing')
    script_approvals = [a for a in approvals if a.field == 'script']
    require(len(script_approvals) == 2, 'Expected 2 script approvals')
    lines = []
    for a in script_approvals:
        expected_text = verify_script_display(a.rule_id, a.rc9_stock, a.candidate)
        if a.rule_id == 'gaPZ_cotton':
            src_cmd = a.rc9_stock.split('\n')[4]
            dst_cmd = a.candidate.split('\n')[4]
        else:
            src_cmd = a.rc9_stock.split('\n')[1]
            dst_cmd = a.candidate.split('\n')[1]
        encoded = '\t'.join(
            base64.b64encode(s.encode('utf-8')).decode('ascii')
            for s in (a.rule_id, src_cmd, dst_cmd, expected_text)
        )
        lines.append(encoded)
    with TemporaryDirectory(prefix='gapz-addtext-') as tmp:
        scratch = Path(tmp)
        logging = scratch / 'log4j.properties'
        logging.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
        witness = scratch / 'add-text.tsv'
        witness.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
        subprocess.run(
            [
                'javac',
                '-J-Dfile.encoding=UTF-8',
                '-encoding',
                'UTF-8',
                '--release',
                '17',
                '-d',
                str(scratch),
                '-cp',
                str(core / '*'),
                str(ROOT / 'para_tranz/temporary_scripts/VerifyAddTextSmall.java'),
            ],
            cwd=scratch,
            check=True,
        )
        res = subprocess.run(
            [
                str(java),
                '-Dfile.encoding=UTF-8',
                f'-Dlog4j.configuration={logging.as_uri()}',
                f'-Djava.library.path={core / "native/windows"}',
                '--enable-preview',
                '-noverify',
                '-Xmx512m',
                '-cp',
                f'{scratch};{core / "*"}',
                'VerifyAddTextSmall',
                str(witness),
            ],
            cwd=scratch,
            check=True,
            stdout=subprocess.PIPE,
            encoding='utf-8',
        )
    return res.stdout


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

    dispositions = read_dispositions()
    approvals = read_manifest()
    held_records = [d for d in dispositions if d.disposition == 'hold_review']

    tree = baseline / 'overlay'
    files = files_in(tree)
    require(len(files) == 674, f'Expected 674 overlay files, got {len(files)}')

    prior_ledger, _ = read_base(baseline, expected_counts=None)
    require(
        len(prior_ledger) >= MIN_BASELINE_RECEIPTS,
        f'Expected >={MIN_BASELINE_RECEIPTS} receipts, got {len(prior_ledger)}',
    )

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
        approvals,
        dispositions,
    )

    patched_raw, changes, already = apply_manifest(
        base_raw, stock_rows, base_rows, approvals
    )
    require(
        not already and len(changes) == EXPECTED_APPROVED_COUNT,
        'Expected exact 33 new writes',
    )

    patched_rows = rule_rows(patched_raw)
    again_raw, again_changes, again_already = apply_manifest(
        patched_raw, stock_rows, patched_rows, approvals
    )
    require(
        again_raw == patched_raw
        and not again_changes
        and len(again_already) == EXPECTED_APPROVED_COUNT,
        'Idempotency check failed',
    )

    # Preserve held keys, prior gaPZ keys and protected prefixes.
    approved_pairs = {(a.rule_id, a.field) for a in approvals}
    for d in held_records:
        require(
            patched_rows[d.rule_id][d.field] == base_rows[d.rule_id][d.field],
            f'{d.key}: held key mutated',
        )
    for rid, b_row in base_rows.items():
        p_row = patched_rows[rid]
        if rid.startswith(PROTECTED_PREFIXES):
            require(p_row == b_row, f'{rid}: protected prefix modified')
        for f, val in b_row.items():
            if (rid, f) not in approved_pairs:
                require(p_row[f] == val, f'{rid}.{f}: non-target field modified')

    new_receipts = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    combined_ledger = prior_ledger + new_receipts
    combined_receipts = {(k, p, r) for k, p, r, _ in combined_ledger}
    verify_rule_receipts(stock_rows, patched_rows, combined_receipts)

    native_sites = [f'{a.rule_id}\t{a.field}' for a in approvals]
    native_log = verify_native(
        core, tree / RULES, patched_raw, native_sites, structured_jars
    )
    addtext_log = verify_add_text_commands(core, approvals)
    print(native_log.strip())
    print(addtext_log.strip())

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

    with TemporaryDirectory(prefix='gapz-stage-', dir=output.parent) as tmp:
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
        shutil.copy2(DISPOSITIONS_58, stage / DISPOSITIONS_58.name)
        shutil.copy2(MANIFEST_33, stage / MANIFEST_33.name)
        (stage / 'gaPZ_rules_csv.patch').write_text(
            patch_text, encoding='utf-8', newline='\n'
        )
        (stage / 'native-readback.log').write_text(
            native_log + addtext_log, encoding='utf-8'
        )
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
        f'{summary["new_ledger"]}; '
        '673 unchanged data files; candidate NOT promoted'
    )


if __name__ == '__main__':
    main()
