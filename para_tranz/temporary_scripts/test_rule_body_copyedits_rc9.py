"""Keep copy-edited text separate from the rules that lead to and from it."""

import csv
import io
import unittest

from . import rule_body_copyedits_rc9 as batch
from .rule_options_first_batch import Approval, ReviewRequired


def row(rid: str, **fields: str) -> dict[str, str]:
    return {
        'id': rid,
        'trigger': 'DialogOptionSelected',
        'conditions': '$option == entry',
        'script': '',
        'text': '',
        'options': '',
        **fields,
    }


def csv_source(*rows: dict[str, str]) -> str:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


class CopyEditTest(unittest.TestCase):
    def setUp(self) -> None:
        self.key = 'rules.csv#story$text'
        self.item = batch.CopyEdit(
            Approval(self.key, 'story', 'Has $ship.', '拥有 $ship。'),
            'entry',
            ['next'],
            'Has $ship',
            '有 $ship。',
        )
        self.stock = row('story', text='Has $ship.', options='next:Continue')
        self.old = row('story', text='Has $ship', options='next:Continue')
        self.localized = row('story', text='有 $ship。', options='next:继续')
        self.base = row('story', text='Has $ship.', options='next:继续')

    def test_manifest_pairs_distinct_sources_and_stable_markers(self) -> None:
        items = batch.read_manifest()
        self.assertEqual(len({x.gate for x in items}), 24)
        self.assertTrue(any(x.donor != x.approval.translation for x in items))

    def test_byte_reversal_and_repeat_receipts(self) -> None:
        stock = csv_source(self.stock)
        raw = csv_source(self.base)
        args = {'story': self.old}, {'story': self.localized}, [self.item]
        patched, changes, already = batch.patch_rules(stock, raw, *args, set())
        self.assertEqual(already, 0)
        self.assertEqual(len(changes), 1)
        self.assertEqual(patched, raw.replace('Has $ship.', '拥有 $ship。'))
        self.assertEqual(
            batch.patch_rules(stock, patched, *args, {self.key}), (patched, [], 1)
        )
        with self.assertRaisesRegex(ReviewRequired, '台账'):
            batch.patch_rules(stock, patched, *args, set())

    def test_changed_text_or_controls_are_rejected(self) -> None:
        old, donor = {'story': self.old}, {'story': self.localized}
        stock = csv_source(self.stock)
        for fields in (
            {'script': 'FireAll Unexpected'},
            {'options': 'other:继续'},
            {'conditions': '$option == entry\n$flag'},
            {'text': 'other $ship'},
        ):
            with self.subTest(fields=fields), self.assertRaises(ReviewRequired):
                batch.patch_rules(
                    stock,
                    csv_source(self.base | fields),
                    old,
                    donor,
                    [self.item],
                    set(),
                )

    def test_competing_prefix_handler_is_rejected(self) -> None:
        collision = row('second', conditions='$option == entry-extra', text='Other')
        with self.assertRaisesRegex(ReviewRequired, '唯一入口'):
            batch.patch_rules(
                csv_source(self.stock),
                csv_source(self.base, collision),
                {'story': self.old},
                {'story': self.localized},
                [self.item],
                set(),
            )
