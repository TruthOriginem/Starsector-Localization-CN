"""Fail-closed unit tests for the gaDHOvisitElek* RC9 isolated migration."""

import csv
import io
import unittest
from dataclasses import replace

from para_tranz.temporary_scripts import rule_gadho_visit_elek_rc9 as target


def make_csv(rows: dict[str, dict[str, str]]) -> str:
    with io.StringIO(newline='') as buf:
        writer = csv.DictWriter(
            buf,
            fieldnames=[
                'id',
                'trigger',
                'conditions',
                'script',
                'text',
                'options',
                'notes',
            ],
        )
        writer.writeheader()
        writer.writerows({'id': rid, **row} for rid, row in rows.items())
        return buf.getvalue()


class GaDhoVisitElekTests(unittest.TestCase):
    def setUp(self) -> None:
        (
            self.route,
            self.text_approvals,
            self.script_approvals,
            self.baseline_display,
        ) = target.witness()

    def test_witness_and_holds_partition_all_47_keys(self) -> None:
        self.assertEqual(len(self.route), 143)
        self.assertEqual(len(self.text_approvals), 29)
        self.assertEqual(len(self.script_approvals), 2)
        self.assertEqual(len(target.EXPECTED_HOLD_KEYS), 16)
        write_keys = {a.key for a in (*self.text_approvals, *self.script_approvals)}
        self.assertEqual(len(write_keys), 31)
        self.assertFalse(write_keys & target.EXPECTED_HOLD_KEYS)
        self.assertEqual(len(write_keys | target.EXPECTED_HOLD_KEYS), 47)
        for key in write_keys | target.EXPECTED_HOLD_KEYS:
            self.assertTrue(key.startswith('rules.csv#gaDHOvisitElek'))
        for rid in self.route:
            self.assertFalse(rid.startswith('gaDHOending'))

    def test_check_script_accept_guards_non_display_commands(self) -> None:
        for approval in self.script_approvals:
            target.check_script_accept(
                approval.rule_id, approval.source, approval.translation
            )
            with self.subTest(rid=approval.rule_id, case='color'):
                with self.assertRaisesRegex(ValueError, 'Accept 脚本'):
                    target.check_script_accept(
                        approval.rule_id,
                        approval.source,
                        approval.translation.replace(' highlight', ' bad'),
                    )
            with self.subTest(rid=approval.rule_id, case='call'):
                with self.assertRaisesRegex(ValueError, 'Accept 脚本'):
                    target.check_script_accept(
                        approval.rule_id,
                        approval.source,
                        approval.translation.replace('updateStage', 'endFailure'),
                    )
            with self.subTest(rid=approval.rule_id, case='markup'):
                with self.assertRaisesRegex(ValueError, 'Accept 脚本'):
                    target.check_script_accept(
                        approval.rule_id,
                        approval.source,
                        approval.translation.replace('套件', '套件}'),
                    )

    def test_apply_script_approvals_only_changes_two_scripts(self) -> None:
        rows = {
            rid: {'id': rid, **fields, 'notes': ''}
            for rid, fields in self.route.items()
        }
        raw_stock = make_csv(rows)
        patched, changes = target.apply_script_approvals(
            raw_stock, raw_stock, self.script_approvals
        )
        self.assertEqual(
            {c.key for c in changes},
            {a.key for a in self.script_approvals},
        )
        after = target.rule_rows(patched)
        expected = {a.rule_id: a.translation for a in self.script_approvals}
        for rid, row in rows.items():
            want = row | ({'script': expected[rid]} if rid in expected else {})
            self.assertEqual(after[rid], want)

    def test_guard_rejects_hold_receipt_stray_brace_and_var_mismatch(self) -> None:
        stock_rows = {
            rid: {'id': rid, **fields, 'notes': ''}
            for rid, fields in self.route.items()
        }
        # Populate minimal synthetic bucket counts matching BUCKETS.
        for trig, count in target.BUCKETS.items():
            have = sum(1 for r in stock_rows.values() if r['trigger'] == trig)
            for idx in range(count - have):
                rid = f'synth_{trig}_{idx}'
                stock_rows[rid] = {
                    'id': rid,
                    'trigger': trig,
                    'conditions': '',
                    'script': '',
                    'text': '',
                    'options': '',
                    'notes': '',
                }
        for idx in range(10627 - len(stock_rows)):
            rid = f'synth_pad_{idx}'
            stock_rows[rid] = {
                'id': rid,
                'trigger': 'OtherTrigger',
                'conditions': '',
                'script': '',
                'text': '',
                'options': '',
                'notes': '',
            }
        old_rows = {rid: row.copy() for rid, row in stock_rows.items()}
        old_rows['gaDHOvisitElekHubSelA2']['options'] = (
            'gaDHO_visitElekHubSelA2b:"Are you sure? Sounds low for a trip '
            'to the Fringe, much less the Abyss."\n'
            'gaDHO_visitElekHubSelA2a:"Uh, thank you. That seems... sufficient."\n'
            'gaDHO_visitElekHubSelA2c:"That\'s absurdly, even insultingly low."'
        )
        base_rows = {rid: row.copy() for rid, row in stock_rows.items()}
        donor_rows = {rid: row.copy() for rid, row in old_rows.items()}
        keys: set[str] = set()
        for rid, disp in self.baseline_display.items():
            for field, val in disp.items():
                base_rows[rid][field] = val
                keys.add(target.rule_key(rid, field)[2])
        for a in self.text_approvals:
            donor_rows[a.rule_id]['text'] = a.translation
        for a in self.script_approvals:
            donor_rows[a.rule_id]['script'] = a.translation
        expected_exc = (
            target.read_witness().other_scripts | target.EXTRA_OPEN_DISPLAY_SCRIPTS
        )
        missing_exc = []
        for rid, (en_s, zh_s) in expected_exc.items():
            if rid in stock_rows and stock_rows[rid]['trigger'] in target.BUCKETS:
                stock_rows[rid]['script'] = en_s
                base_rows[rid]['script'] = zh_s
                old_rows[rid]['script'] = en_s
                keys.add(target.rule_key(rid, 'script')[2])
            else:
                missing_exc.append(rid)
        # Map external script exceptions onto synthetic OpenInteractionDialog slots.
        synth_open = [
            rid for rid in stock_rows if rid.startswith('synth_OpenInteractionDialog_')
        ]
        for idx, rid in enumerate(missing_exc):
            en_s, zh_s = expected_exc[rid]
            old_rid = synth_open[idx]
            for table in (stock_rows, base_rows, old_rows, donor_rows):
                row = table.pop(old_rid)
                row['id'] = rid
                table[rid] = row
            stock_rows[rid]['script'] = en_s
            base_rows[rid]['script'] = zh_s
            old_rows[rid]['script'] = en_s
            keys.add(target.rule_key(rid, 'script')[2])

        target.guard(
            stock_rows,
            base_rows,
            old_rows,
            donor_rows,
            keys,
            self.route,
            self.text_approvals,
            self.script_approvals,
            self.baseline_display,
        )

        # The later first-visit relocation is valid only with its exact receipt.
        rid = target.ELEK_FIRST_RID
        option_key = target.rule_key(rid, 'options')[2]
        translated = {key: row.copy() for key, row in base_rows.items()}
        translated[rid]['options'] = target.ELEK_FIRST_ZH
        args = (
            stock_rows,
            translated,
            old_rows,
            donor_rows,
            keys | {option_key},
            self.route,
            self.text_approvals,
            self.script_approvals,
            self.baseline_display,
        )
        target.guard(*args)
        with self.assertRaises(ValueError):
            target.guard(*args[:4], keys, *args[5:])
        with self.assertRaises(ValueError):
            target.guard(
                stock_rows,
                base_rows,
                old_rows,
                donor_rows,
                keys | {option_key},
                *args[5:],
            )
        for field in ('options', 'conditions', 'script'):
            bad = {key: row.copy() for key, row in translated.items()}
            bad[rid][field] += ' changed'
            with self.subTest(field=field), self.assertRaises(ValueError):
                target.guard(stock_rows, bad, *args[2:])

        # 1. Hold key present in baseline receipts must fail
        hold_key = next(iter(target.EXPECTED_HOLD_KEYS))
        with self.assertRaisesRegex(ValueError, '暂挂键'):
            target.guard(
                stock_rows,
                base_rows,
                old_rows,
                donor_rows,
                keys | {hold_key},
                self.route,
                self.text_approvals,
                self.script_approvals,
                self.baseline_display,
            )

        # 2. Stray '}' in translation must fail
        bad_text_approvals = [
            replace(a, translation=a.translation + '}')
            if a.rule_id == 'gaDHOvisitElek'
            else a
            for a in self.text_approvals
        ]
        bad_donor = {rid: row.copy() for rid, row in donor_rows.items()}
        bad_donor['gaDHOvisitElek']['text'] += '}'
        with self.assertRaisesRegex(ValueError, '校验未通过'):
            target.guard(
                stock_rows,
                base_rows,
                old_rows,
                bad_donor,
                keys,
                self.route,
                bad_text_approvals,
                self.script_approvals,
                self.baseline_display,
            )

        # 3. Dropped $shipOrFleet token must fail
        bad_var_approvals = [
            replace(a, translation=a.translation.replace('$shipOrFleet', '舰队'))
            if a.rule_id == 'gaDHOvisitElekAccept'
            else a
            for a in self.text_approvals
        ]
        bad_donor_var = {rid: row.copy() for rid, row in donor_rows.items()}
        bad_donor_var['gaDHOvisitElekAccept']['text'] = bad_donor_var[
            'gaDHOvisitElekAccept'
        ]['text'].replace('$shipOrFleet', '舰队')
        with self.assertRaisesRegex(ValueError, '变量次数不符'):
            target.guard(
                stock_rows,
                base_rows,
                old_rows,
                bad_donor_var,
                keys,
                self.route,
                bad_var_approvals,
                self.script_approvals,
                self.baseline_display,
            )


if __name__ == '__main__':
    unittest.main()
