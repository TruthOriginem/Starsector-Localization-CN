import csv
import io
import unittest
from dataclasses import replace

from para_tranz.temporary_scripts import rule_gadho_ending_rc9 as gadho
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import rule_key
from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


def _make_row(
    rid: str,
    *,
    trigger: str = 'DialogOptionSelected',
    conditions: str = '',
    script: str = '',
    text: str = '',
    options: str = '',
) -> dict[str, str]:
    return {
        'id': rid,
        'trigger': trigger,
        'conditions': conditions,
        'script': script,
        'text': text,
        'options': options,
        'notes': '',
    }


def _synthetic_state():
    approvals = gadho.read_manifest()
    stock = {}
    for a in approvals:
        row = stock.setdefault(a.rule_id, _make_row(a.rule_id))
        row[a.field] = a.rc9_stock

    for rid, amount in gadho.EXPECTED_ADD_CREDITS.items():
        row = stock.setdefault(rid, _make_row(rid))
        if not row['script']:
            row['script'] = f'AddCredits {amount}\nFireAll postOpts'
        else:
            row['script'] = f'AddCredits {amount}\n' + row['script']

    for rid in gadho.EXIT_RULES:
        row = stock.setdefault(rid, _make_row(rid))
        row['script'] = '\n'.join(
            [
                '$global.gaDHO_completed = true',
                'Call $global.gaDHO_ref updateStage',
                '$ignorePlayerCommRequests = true 7',
                '#FireBest gaDHOendingLastWord',
            ]
        )

    for rid in gadho.LAST_WORD_RULES:
        stock[rid] = _make_row(
            rid,
            trigger='gaDHOendingLastWord',
            text='Stock last word',
        )

    # Fill up to TOTAL_ENDING_RULES (83) gaDHOending* rules
    idx = 0
    while sum(1 for k in stock if k.startswith('gaDHOending')) < 83:
        rid = f'gaDHOendingStub{idx}'
        idx += 1
        stock[rid] = _make_row(rid, text=f'Stock stub {idx}')

    stock['gaDHOvisitElekStart'] = _make_row(
        'gaDHOvisitElekStart',
        conditions='$gaDHO_elek',
        text='Visit Elek',
    )
    stock['gaDHOabyssEndStart'] = _make_row(
        'gaDHOabyssEndStart',
        conditions='$gaDHO_abyss',
        text='Abyss end',
    )
    stock['ZGRpostGADHOconfrontOpt'] = _make_row(
        'ZGRpostGADHOconfrontOpt',
        trigger='PopulateOptions',
        conditions='$id == glamor_rotanev\n$global.gaDHO_elekRevealedZGRasPatron',
        options='ZGR_postGADHOconfront1:"Confront"',
    )

    while len(stock) < gadho.TOTAL_RULES:
        rid = f'stub_{len(stock)}'
        stock[rid] = _make_row(rid)

    target_keys = {a.key for a in approvals}
    base = {k: dict(v) for k, v in stock.items()}
    rc8 = {k: dict(v) for k, v in stock.items()}
    donor = {k: dict(v) for k, v in stock.items()}

    for a in approvals:
        donor[a.rule_id][a.field] = a.candidate
        if a.inventory_status == 'changed_source':
            rc8[a.rule_id][a.field] = a.rc9_stock + ' (old)'

    # Assign exactly 56 preexisting gaDHOending receipts outside target_keys
    # (leave EXPECTED_ADD_CREDITS / EXIT_RULES script fields at stock)
    preexisting_keys: set[str] = set()
    for rid, row in stock.items():
        if not rid.startswith('gaDHOending'):
            continue
        for fld in ('text', 'options'):
            if len(preexisting_keys) >= gadho.EXPECTED_ENDING_PREEXISTING_RECEIPTS:
                break
            k = rule_key(rid, fld)[2]
            if k in target_keys:
                continue
            if not row[fld]:
                stock[rid][fld] = f'Stock {rid} {fld}'
                rc8[rid][fld] = stock[rid][fld]
            base[rid][fld] = f'中文_{rid}_{fld}'
            donor[rid][fld] = base[rid][fld]
            preexisting_keys.add(k)

    receipts = {('csv', RULES, k) for k in preexisting_keys}
    return approvals, stock, base, rc8, donor, preexisting_keys, receipts


def _render_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=gadho.ALL_RULE_FIELDS,
        lineterminator='\n',
    )
    writer.writeheader()
    writer.writerows(rows.values())
    return buf.getvalue()


class GaDhoEndingTest(unittest.TestCase):
    def test_manifest_counts_and_partitions(self) -> None:
        approvals = gadho.read_manifest()
        self.assertEqual(len(approvals), 38)
        self.assertEqual(len({a.key for a in approvals}), 38)
        self.assertEqual(sum(1 for a in approvals if a.field == 'text'), 32)
        self.assertEqual(sum(1 for a in approvals if a.field == 'script'), 5)
        self.assertEqual(sum(1 for a in approvals if a.field == 'options'), 1)

    def test_guard_rejects_drift_and_lastword_and_unpaired_highlight(self) -> None:
        approvals, stock, base, rc8, donor, prior_keys, receipts = _synthetic_state()
        info = gadho.guard_baseline(
            stock, base, rc8, donor, prior_keys, receipts, approvals
        )
        self.assertEqual(info['ending_rules'], 83)
        self.assertEqual(info['preexisting_ending_receipts'], 56)

        bad_credits = {k: dict(v) for k, v in stock.items()}
        bad_credits_base = {k: dict(v) for k, v in base.items()}
        bad_credits['gaDHOendingAskReward20k']['script'] = 'AddCredits 99999'
        bad_credits_base['gaDHOendingAskReward20k']['script'] = 'AddCredits 99999'
        with self.assertRaisesRegex(ReviewRequired, 'AddCredits'):
            gadho.guard_baseline(
                bad_credits,
                bad_credits_base,
                rc8,
                donor,
                prior_keys,
                receipts,
                approvals,
            )

        bad_lastword = {k: dict(v) for k, v in stock.items()}
        bad_lastword_base = {k: dict(v) for k, v in base.items()}
        new_exit_script = bad_lastword['gaDHOendingWrapUp3b']['script'].replace(
            '#FireBest gaDHOendingLastWord', 'FireBest gaDHOendingLastWord'
        )
        bad_lastword['gaDHOendingWrapUp3b']['script'] = new_exit_script
        bad_lastword_base['gaDHOendingWrapUp3b']['script'] = new_exit_script
        with self.assertRaisesRegex(ReviewRequired, 'LastWord'):
            gadho.guard_baseline(
                bad_lastword,
                bad_lastword_base,
                rc8,
                donor,
                prior_keys,
                receipts,
                approvals,
            )

        bad_zgr = {k: dict(v) for k, v in base.items()}
        bad_zgr['ZGRpostGADHOconfrontOpt']['conditions'] = '$id == other'
        with self.assertRaisesRegex(ReviewRequired, 'ZGRpostGADHOconfrontOpt'):
            gadho.guard_baseline(
                stock, bad_zgr, rc8, donor, prior_keys, receipts, approvals
            )

        bad_elek = {k: dict(v) for k, v in base.items()}
        bad_elek['gaDHOvisitElekStart']['conditions'] = '$changed'
        with self.assertRaisesRegex(ReviewRequired, 'gaDHOvisitElekStart'):
            gadho.guard_baseline(
                stock, bad_elek, rc8, donor, prior_keys, receipts, approvals
            )

        unpaired = [
            replace(
                a, rule_id='gaDHOendingOther', key='rules.csv#gaDHOendingOther$text'
            )
            if a.key == 'rules.csv#gaDHOendingFoundFirst1$text'
            else a
            for a in approvals
        ]
        with self.assertRaisesRegex(ReviewRequired, '成组'):
            gadho.guard_baseline(
                stock, base, rc8, donor, prior_keys, receipts, unpaired
            )

    def test_apply_manifest_exact_38_changes_and_idempotent(self) -> None:
        approvals, stock, base, _, _, _, _ = _synthetic_state()
        base_raw = _render_csv(base)
        patched_raw, changes, already = gadho.apply_manifest(
            base_raw, stock, base, approvals
        )
        self.assertEqual(len(changes), 38)
        self.assertEqual(already, [])

        patched_rows = rule_rows(patched_raw)
        diffs = {
            (rid, fld)
            for rid, row in base.items()
            for fld in row
            if row[fld] != patched_rows[rid][fld]
        }
        self.assertEqual(diffs, {(a.rule_id, a.field) for a in approvals})

        again_raw, again_changes, again_already = gadho.apply_manifest(
            patched_raw, stock, patched_rows, approvals
        )
        self.assertEqual(again_raw, patched_raw)
        self.assertEqual(again_changes, [])
        self.assertEqual(len(again_already), 38)


if __name__ == '__main__':
    unittest.main()
