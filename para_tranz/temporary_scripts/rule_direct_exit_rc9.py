"""Read-only audit and TEMP isolated candidate generator for the 4 direct-exit seeds."""

from __future__ import annotations

import argparse
import csv
import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_nonrule_followup import read_base
from para_tranz.temporary_scripts.rule_body_display_overlay_rc9 import write_layer
from para_tranz.temporary_scripts.rule_body_greetings_rc9 import require
from para_tranz.temporary_scripts.rule_bornanew_buyer_rc9 import JARS, options_shape
from para_tranz.temporary_scripts.rule_data_guards import (
    MARKUP,
    VARIABLE,
    check_rule_text,
    rule_text_alternatives,
)
from para_tranz.temporary_scripts.rule_options_first_batch import (
    RULES,
    Approval,
    apply_batch,
    read_rules_file,
    rule_rows,
)

REPO = Path(__file__).resolve().parents[2]
DEFAULT_SEEDS = Path(__file__).with_name('direct_exit_seeds_rc9.tsv')

EXPECTED_SEEDS = (
    (
        'rules.csv#bairdIntro_outro2$text',
        '$option == bairdIntro_outro2',
        'EndConversation NO_CONTINUE',
    ),
    (
        'rules.csv#gaMeetingEnd$text',
        '$option == gaMeetingEnd',
        'EndConversation NO_CONTINUE',
    ),
    ('rules.csv#npcCommsDecline$text', '$option == declineNPCComm', 'EndConversation'),
    (
        'rules.csv#sdtuMercSeeRao$text',
        '$option == sdtu_mercSeeRao',
        'EndConversation NO_CONTINUE',
    ),
)

BUCKETS = {
    'DialogOptionSelected': 6546,
    'MarketPostOpen': 22,
    'ConfirmNPCWantsToTalk': 2,
    'PopulateOptions': 371,
    'GAPostOpen': 3,
    'GARequestMeeting5extras': 3,
    'BairdIntroCheckOutro': 3,
    'BeginFleetEncounter': 61,
    'OpenCommLink': 185,
}

# The old procurement publisher remains a review hold for saves and mods.
HELD_IDS = {
    'npcCommsDecline': {
        'decision': 'hold_pending_human_review',
        'reason': 'vanilla_disabled_procurement_mission_creator',
        'detail': (
            'checkNPCWantingToTalk requires an NPC contact reason. The only '
            'stock caller is ProcurementMissionIntel; its creator is not '
            'registered in CoreLifecyclePluginImpl. Old saves or mods may '
            'still publish the option.'
        ),
    }
}

APPROVED_IDS = ('bairdIntro_outro2', 'gaMeetingEnd', 'sdtuMercSeeRao')


def read_seeds(path: Path) -> list[tuple[str, ...]]:
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.reader(f, delimiter='\t', strict=True)
        header = next(reader, [])
        require(
            header == ['legacy_key', 'conditions', 'stable_script'],
            f'seeds header mismatch: {header}',
        )
        rows = [tuple(r) for r in reader]
    require(tuple(rows) == EXPECTED_SEEDS, f'seeds mismatch: {rows}')
    return rows


def check_jar_procurement_status(jars_dir: Path) -> dict[str, object]:
    hits = {}
    terms = (
        b'incrWantsToContactReasons',
        b'ProcurementMissionCreator',
        b'ProcurementMissionIntel',
    )
    for jar_name in JARS:
        jar_path = jars_dir / jar_name
        require(jar_path.is_file(), f'missing jar: {jar_path}')
        with zipfile.ZipFile(jar_path) as zf:
            for name in zf.namelist():
                if not name.endswith('.class'):
                    continue
                data = zf.read(name)
                found = [t.decode() for t in terms if t in data]
                if found:
                    hits[f'{jar_name}:{name}'] = found
    expected_classes = {
        'starfarer.api.jar:com/fs/starfarer/api/characters/PersonAPI.class',
        'starfarer.api.jar:com/fs/starfarer/api/impl/campaign/CoreLifecyclePluginImpl.class',
        'starfarer.api.jar:com/fs/starfarer/api/impl/campaign/intel/ProcurementMissionCreator.class',
        'starfarer.api.jar:com/fs/starfarer/api/impl/campaign/intel/ProcurementMissionIntel.class',
        'starfarer_obf.jar:com/fs/starfarer/rpg/Person.class',
    }
    require(
        set(hits) == expected_classes, f'unexpected procurement callers in Jars: {hits}'
    )
    return hits


def check_full_buckets_and_dos(
    stock: dict[str, dict[str, str]], base: dict[str, dict[str, str]]
) -> dict[str, list[str]]:
    require(
        len(stock) == 10627 and list(stock) == list(base),
        'full rules.csv id list or order drift',
    )
    buckets: dict[str, list[str]] = {}
    for trig, expected_len in BUCKETS.items():
        s_ids = [rid for rid, r in stock.items() if r['trigger'] == trig]
        b_ids = [rid for rid, r in base.items() if r['trigger'] == trig]
        require(
            len(s_ids) == expected_len and s_ids == b_ids,
            f'bucket {trig} drift: {len(s_ids)} vs {expected_len}',
        )
        require(
            [
                (rid, stock[rid]['conditions'], options_shape(stock[rid]['options']))
                for rid in s_ids
            ]
            == [
                (rid, base[rid]['conditions'], options_shape(base[rid]['options']))
                for rid in b_ids
            ],
            f'bucket {trig} conditions or option shape drift',
        )
        buckets[trig] = s_ids

    # Check DialogOptionSelected competition across all 6,546 rules
    no_opt_eq = []
    target_opts = {
        'bairdIntro_outro2',
        'gaMeetingEnd',
        'declineNPCComm',
        'sdtu_mercSeeRao',
    }
    opt_matches = {opt: [] for opt in target_opts}
    for rid in buckets['DialogOptionSelected']:
        conds = [
            c.strip()
            for c in stock[rid]['conditions'].splitlines()
            if c.strip() and not c.strip().startswith('#')
        ]
        eqs = [
            c.split('==', 1)[1].strip().split()[0] for c in conds if '$option ==' in c
        ]
        if not eqs:
            no_opt_eq.append((rid, conds))
        for val in eqs:
            if val in opt_matches:
                opt_matches[val].append(rid)
    require(
        no_opt_eq
        == [
            (
                'GAFCSiyavongStonewall1mem',
                ['$siyavongStonewall', '$player.isLeagueMember'],
            ),
            ('GAFCSiyavongStonewall1', ['$siyavongStonewall']),
        ],
        f'unexpected DialogOptionSelected rules without $option ==: {no_opt_eq}',
    )
    require(
        opt_matches
        == {
            'bairdIntro_outro2': ['bairdIntro_outro2'],
            'gaMeetingEnd': ['gaMeetingEnd'],
            'declineNPCComm': ['npcCommsDecline'],
            'sdtu_mercSeeRao': ['sdtuMercSeeRao'],
        },
        f'unexpected DialogOptionSelected competition: {opt_matches}',
    )
    return buckets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=Path, default=DEFAULT_SEEDS)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--baseline-audit', type=Path, required=True)
    parser.add_argument('--structured-jars', type=Path, required=True)
    parser.add_argument('--out-root', type=Path, required=True)
    args = parser.parse_args()

    out_root = args.out_root.resolve()
    temp = Path(gettempdir()).resolve()
    require(
        out_root != temp
        and out_root.is_relative_to(temp)
        and not any(
            out_root.is_relative_to(p)
            for p in (
                REPO,
                args.core.resolve(),
                args.baseline.resolve(),
                args.structured_jars.resolve(),
            )
        ),
        'out-root must be under TEMP and outside repo/inputs',
    )

    candidate_dir = out_root / 'candidate'
    audit_out = out_root / 'audit-14103'
    require(
        not candidate_dir.exists() and not audit_out.exists(),
        'candidate or audit-14103 already exists; pass fresh --out-root or clean first',
    )

    seeds = read_seeds(args.seeds)
    jar_hits = check_jar_procurement_status(args.structured_jars)

    stock_path = args.core / RULES
    raw_stock = read_rules_file(stock_path)
    raw_base = read_rules_file(args.baseline / 'overlay' / RULES)
    raw_old = read_rules_file(REPO / 'original' / RULES)
    raw_donor = read_rules_file(REPO / 'localization' / RULES)
    stock = rule_rows(raw_stock)
    base = rule_rows(raw_base)
    old = rule_rows(raw_old)
    donor = rule_rows(raw_donor)

    buckets = check_full_buckets_and_dos(stock, base)
    base_audit = json.loads(
        (args.baseline_audit / 'mapped-dispositions.json').read_text(encoding='utf-8')
    )
    base_audit_by_key = {}
    for key, _, _ in seeds:
        matches = [row for row in base_audit if row['key'] == key]
        require(len(matches) == 1, f'expected one audit row for {key}')
        base_audit_by_key[key] = matches[0]

    approvals: list[Approval] = []
    evidence_records = []
    holds_rows = []
    for key, expected_cond, expected_script in seeds:
        rid = key.removeprefix('rules.csv#').removesuffix('$text')
        s, b, a, z = stock[rid], base[rid], old[rid], donor[rid]
        require(
            s['trigger'] == 'DialogOptionSelected'
            and s['conditions'] == expected_cond
            and s['script'] == expected_script
            and s['options'] == ''
            and a == s
            and b == s
            and z == (s | {'text': z['text']}),
            f'{rid}: seed invariant failed',
        )
        audit_row = base_audit_by_key[key]
        require(
            audit_row['status'] == 'same_key_same_source_candidate'
            and audit_row['resolution']['status'] == 'pending',
            f'{rid}: unexpected baseline audit status: {audit_row}',
        )
        guard_err = check_rule_text(s['text'], z['text'])
        require(guard_err is None, f'{rid}: text guard failed: {guard_err}')
        alts_en = rule_text_alternatives(s['text'])
        alts_zh = rule_text_alternatives(z['text'])
        require(
            len(alts_en) == 1 and len(alts_zh) == 1,
            f'{rid}: expected single alternative',
        )
        en, zh = alts_en[0], alts_zh[0]
        evars = VARIABLE.findall(en)
        zvars = VARIABLE.findall(zh)
        require(
            evars == [] and zvars == [],
            f'{rid}: unexpected variables {evars} / {zvars}',
        )
        require(not MARKUP.search(en + zh), f'{rid}: unexpected markup/special quotes')
        require(
            en.count('\n\n') == zh.count('\n\n') and en.count('\n') == zh.count('\n'),
            f'{rid}: paragraph/newline count mismatch',
        )

        rec = {
            'key': key,
            'rule_id': rid,
            'conditions': s['conditions'],
            'script': s['script'],
            'paragraphs': len(en.split('\n\n')),
            'double_newlines': en.count('\n\n'),
            'newlines': en.count('\n'),
            'variables': evars,
            'en': en,
            'zh': zh,
            'baseline_audit_status': audit_row['resolution']['status'],
        }
        if rid in HELD_IDS:
            rec.update(HELD_IDS[rid])
            holds_rows.append(rec)
        else:
            require(rid in APPROVED_IDS, f'unexpected id {rid}')
            rec['decision'] = 'approved_temp_candidate'
            approvals.append(Approval(key, rid, s['text'], z['text']))
        evidence_records.append(rec)

    require(
        tuple(a.rule_id for a in approvals) == APPROVED_IDS, 'approved ids mismatch'
    )

    def guard(s_raw: str, b_raw: str, keys: set[str]) -> dict[str, object]:
        require(
            (s_raw, b_raw) == (raw_stock, raw_base),
            'stock or baseline changed during write',
        )
        for a in approvals:
            require(a.key not in keys, f'{a.key} already in baseline receipts')
        verify_rule_receipts(stock, base, {('csv', RULES, k) for k in keys})
        return {
            'native-witness.json': {
                'buckets': buckets,
                'approved_ids': list(APPROVED_IDS),
                'held_ids': list(HELD_IDS),
                'expected_texts': {
                    'stock': {
                        rid: stock[rid]['text'] for rid in (*APPROVED_IDS, *HELD_IDS)
                    },
                    'baseline': {
                        rid: base[rid]['text'] for rid in (*APPROVED_IDS, *HELD_IDS)
                    },
                    'candidate': {
                        **{a.rule_id: a.translation for a in approvals},
                        **{rid: stock[rid]['text'] for rid in HELD_IDS},
                    },
                },
                'jar_procurement_hits': jar_hits,
            }
        }

    with TemporaryDirectory(prefix='direct-exit-stage-', dir=out_root) as scratch:
        stage = Path(scratch) / 'candidate'
        count, total = write_layer(
            args.baseline,
            stock_path,
            stage,
            approvals,
            guard,
            structured_jars=args.structured_jars,
        )
        prior, _ = read_base(args.baseline, expected_counts=None)
        require(
            count == 3 and total == len(prior) + 3,
            f'unexpected write count: {count}, {total}',
        )
        raw_after = read_rules_file(stage / 'overlay' / RULES)
        again, changes, already = apply_batch(
            raw_after, raw_stock, approvals, column='text'
        )
        require(
            again == raw_after and not changes and len(already) == 3,
            'idempotency check failed',
        )
        after = rule_rows(raw_after)
        approved_map = {a.rule_id: a.translation for a in approvals}
        require(
            list(after) == list(base)
            and all(
                after[rid]
                == (row | {'text': approved_map[rid]} if rid in approved_map else row)
                for rid, row in base.items()
            ),
            'non-approved cells modified',
        )
        stage.rename(candidate_dir)

    # Write human-review hold TSV & per-key evidence JSON
    with (out_root / 'holds-evidence.tsv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['key', 'rule_id', 'decision', 'reason', 'detail', 'en', 'zh'])
        for h in holds_rows:
            w.writerow(
                [
                    h['key'],
                    h['rule_id'],
                    h['decision'],
                    h['reason'],
                    h['detail'],
                    h['en'],
                    h['zh'],
                ]
            )
    (out_root / 'per-key-evidence.json').write_text(
        json.dumps(evidence_records, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
    )

    print(f'PASS candidate={candidate_dir} receipts={total} (+{count})')


if __name__ == '__main__':
    main()
