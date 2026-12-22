"""Fail-closed tests for the four isolated single-action labels."""

import csv
import io
import unittest
from dataclasses import replace

from .rule_data_guards import rule_rows
from .rule_options_display_rc9 import check_routes
from .rule_options_first_batch import ReviewRequired, apply_batch
from .rule_options_single_display_rc9 import check_approval, read_batch


def rules_csv(rows: dict[str, dict[str, str]]) -> str:
    stream = io.StringIO(newline='')
    fields = ['trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer = csv.writer(stream, lineterminator='\r\n')
    writer.writerow(['id', *fields])
    writer.writerow(['# Literal comment', '', '', '', '', '', ''])
    for rid, row in rows.items():
        writer.writerow([rid, *(row.get(f, '') for f in fields)])
    return stream.getvalue()


class SingleDisplayOptionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.batch, self.proof = read_batch()
        self.by_id = {a.rule_id: a for a in self.batch.approvals}
        self.rows = {
            rid: dict(
                trigger=w.trigger,
                conditions=w.conditions,
                script=w.script,
                options='\n'.join(f'{selector}:Label' for selector in w.selectors),
                text='A localized multiline body\r\n续行',
            )
            for rid, w in self.batch.controls.items()
        }
        for rid, options in self.batch.held.items():
            self.rows[rid] = dict(
                trigger='Other', conditions='', script='', options=options
            )
        for rid, a in self.by_id.items():
            self.rows[rid]['options'] = a.source
        # Keep the RC9 order of guarded buckets and route publishers.
        order = list(
            dict.fromkeys(
                rid
                for found in (self.proof['publishers'], self.proof['buckets'])
                for ids in found.values()
                for rid in ids
            )
        )
        self.rows = {rid: self.rows[rid] for rid in dict.fromkeys([*order, *self.rows])}
        check_routes(
            rule_rows(rules_csv(self.rows)), self.batch, self.proof, stock=True
        )

    def test_replay_changes_only_the_approved_fields(self) -> None:
        stock = rules_csv(self.rows)
        patched, changes, already = apply_batch(stock, stock, self.batch.approvals)
        self.assertEqual(
            {c.key for c in changes}, {a.key for a in self.batch.approvals}
        )
        self.assertEqual(len(changes), 4)
        self.assertFalse(already)
        expected = self.rows | {
            rid: self.rows[rid] | {'options': a.translation}
            for rid, a in self.by_id.items()
        }
        self.assertEqual(patched, rules_csv(expected))
        check_routes(rule_rows(patched), self.batch, self.proof, stock=False)
        again, changes, already = apply_batch(patched, stock, self.batch.approvals)
        self.assertEqual(again, patched)
        self.assertFalse(changes)
        self.assertEqual(len(already), 4)

    def test_rejects_trigger_branch_and_parallel_publisher_drift(self) -> None:
        for rid, field, value, error in (
            (
                'BFFIarrestOption',
                'conditions',
                '$market.bffi_arrestTheCurate',
                'BFFIarrestOption',
            ),
            (
                'RaoPitchOffer',
                'script',
                'FireBest DialogOptionSelected',
                'RaoPitchOffer',
            ),
            (
                'RaoPitchHubOptF',
                'script',
                'RemoveCommodity credits 1',
                'RaoPitchHubOptF',
            ),
            ('devSDTUhyderOptsA', 'options', 'otherAction:Other', 'devSDTUhyderOptsA'),
            ('lptOfferTextBarRich', 'options', 'dummy:Different', '#66'),
        ):
            with self.subTest(rid=rid), self.assertRaisesRegex(ReviewRequired, error):
                check_routes(
                    self.rows | {rid: self.rows[rid] | {field: value}},
                    self.batch,
                    self.proof,
                    stock=False,
                )

    def test_rejects_extra_prefix_and_publisher(self) -> None:
        source = self.rows['BFFIarrestCurate1']
        for field, value, error in (
            ('conditions', '$option == bffi_arrestCurate1-other', 'prefix_routes'),
            ('options', '2:bffi_arrestCurate1:Another label', 'publishers'),
        ):
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ReviewRequired, error),
            ):
                extra = source | {'conditions': '', 'options': '', field: value}
                check_routes(
                    self.rows | {'Extra': extra}, self.batch, self.proof, stock=True
                )

    def test_rejects_priority_token_label_and_unrelated_existing_translation(
        self,
    ) -> None:
        a = self.by_id['BFFIarrestOption']
        for value in (
            a.translation.replace('2:', '3:', 1),
            a.translation.replace('$global.jethroName', '杰思罗'),
            a.translation + ':应被拒绝',
        ):
            with self.subTest(value=value), self.assertRaises(ReviewRequired):
                check_approval(
                    replace(a, translation=value), self.batch.controls[a.rule_id]
                )
        changed = self.rows | {
            a.rule_id: self.rows[a.rule_id] | {'options': a.translation + '。'}
        }
        with self.assertRaisesRegex(ReviewRequired, '拒绝覆盖'):
            apply_batch(rules_csv(changed), rules_csv(self.rows), self.batch.approvals)
