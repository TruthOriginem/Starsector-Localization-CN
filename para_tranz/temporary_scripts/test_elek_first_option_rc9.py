"""Receipt and control checks for the reviewed Elek option relocation."""

import unittest
from dataclasses import replace

from para_tranz.temporary_scripts import elek_first_option_rc9 as elek
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    Resolution,
    reconcile,
    rule_key,
    verify_elek_first_relocation,
    verify_rule_receipts,
)
from para_tranz.temporary_scripts.migrate_data_batch import Candidate


class ElekFirstOptionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old = rule_key(elek.OLD_ID, 'options')
        self.new = rule_key(elek.RID, 'options')
        self.entry = Candidate(*self.old, 'missing_key', elek.EN, elek.ZH, None)
        self.inventory = {self.old: self.entry}
        self.stock = {rid: dict(row) for rid, (row, _) in elek.route_witness().items()}
        self.overlay = {
            rid: row | display for rid, (row, display) in elek.route_witness().items()
        }
        self.overlay[elek.RID]['options'] = elek.ZH
        self.receipts = {
            rule_key(rid, field)
            for rid, (_, display) in elek.route_witness().items()
            for field in display
        } | {self.new}

    def test_relocation_requires_exact_receipt_and_payload(self) -> None:
        mapping = {self.old: RELOCATED[self.old]}
        self.assertEqual(mapping[self.old], (self.new,))
        self.assertEqual(
            reconcile(self.inventory, set(), mapping, {})[self.old],
            Resolution('pending'),
        )
        self.assertEqual(
            reconcile(self.inventory, {self.new}, mapping, {})[self.old],
            Resolution('verified_write', self.new),
        )
        with self.assertRaises(ValueError):
            reconcile(self.inventory, {self.old}, mapping, {})
        verify_rule_receipts(self.stock, self.overlay, self.receipts)
        verify_elek_first_relocation(
            self.inventory, self.stock, self.overlay, self.receipts
        )
        with self.assertRaises(ValueError):
            verify_rule_receipts(self.stock, self.overlay, self.receipts - {self.new})
        for bad in (
            replace(self.entry, source='wrong'),
            replace(self.entry, translation='wrong'),
        ):
            with self.assertRaises(ValueError):
                verify_elek_first_relocation(
                    {self.old: bad}, self.stock, self.overlay, self.receipts
                )

    def test_rejects_third_payload_and_changed_routes(self) -> None:
        for value in (
            elek.EN,
            elek.ZH.replace('我是', '我叫'),
            elek.ZH.replace('Intro2y', 'Intro2z'),
            elek.ZH.replace('$playerName', '$name'),
        ):
            with self.subTest(value=value):
                bad = {rid: dict(row) for rid, row in self.overlay.items()}
                bad[elek.RID]['options'] = value
                with self.assertRaises(ValueError):
                    verify_elek_first_relocation(
                        self.inventory, self.stock, bad, self.receipts
                    )
        for rid in elek.ROUTES:
            for field in ('trigger', 'conditions', 'script', 'options'):
                with self.subTest(rid=rid, field=field):
                    bad = {key: dict(row) for key, row in self.overlay.items()}
                    bad[rid][field] += ' changed'
                    with self.assertRaises(ValueError):
                        verify_elek_first_relocation(
                            self.inventory, self.stock, bad, self.receipts
                        )
                    bad_stock = {key: dict(row) for key, row in self.stock.items()}
                    bad_stock[rid][field] += ' changed'
                    with self.assertRaises(ValueError):
                        verify_elek_first_relocation(
                            self.inventory, bad_stock, self.overlay, self.receipts
                        )
