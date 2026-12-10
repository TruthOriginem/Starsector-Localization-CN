"""个人悬赏正文回放的派发、选项和回执拒绝条件。"""

import csv
import io
import unittest

from .rule_body_custom_bounty_rc9 import (
    CALLERS,
    check_controls,
    patch_rules,
    read_batch,
)
from .rule_body_firebest_handoff_rc9 import Rows
from .rule_options_first_batch import ReviewRequired


def csv_rules(rows: Rows) -> str:
    with io.StringIO(newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(next(iter(rows.values()))))
        writer.writeheader()
        writer.writerows(rows.values())
        return stream.getvalue()


class BountyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals, self.witness = read_batch()
        self.stock = self.witness['rows']
        self.current = {rid: row.copy() for rid, row in self.stock.items()}
        self.ledger: set[str] = set()

    def check_current(self) -> None:
        check_controls(
            self.stock, self.current, self.approvals, self.witness, self.ledger
        )

    def test_competing_branch_and_extra_publisher_are_protected(self) -> None:
        self.check_current()
        self.current['CBPirateAristo']['conditions'] = '$voice == soldier'
        with self.assertRaisesRegex(ReviewRequired, 'CBPirateAristo'):
            self.check_current()
        self.current['CBPirateAristo'] = self.stock['CBPirateAristo'].copy()
        self.current['unapproved'] = self.current['MCBShowBounty'].copy()
        with self.assertRaisesRegex(ReviewRequired, '发布者'):
            self.check_current()

    def test_localized_publisher_label_requires_receipt_and_same_id(self) -> None:
        for rid in CALLERS:
            with self.subTest(rid=rid):
                current = self.current[rid]
                current['options'] = (
                    current['options'].removesuffix(':Continue') + ':继续'
                )
                with self.assertRaisesRegex(ReviewRequired, rid):
                    self.check_current()
                self.ledger.add(f'rules.csv#{rid}$options')
                self.check_current()
                current['options'] = 'unexpected:继续'
                with self.assertRaisesRegex(ReviewRequired, rid):
                    self.check_current()
                current.update(self.stock[rid])
                self.ledger.clear()

    def test_complete_replay_and_partial_apply_rejected(self) -> None:
        donor = {rid: row.copy() for rid, row in self.stock.items()}
        for entry in self.approvals:
            donor[entry.rule_id]['text'] = entry.translation
        stock = csv_rules(self.stock)

        def apply(current: str, receipts: set[str]):
            return patch_rules(
                stock,
                current,
                self.stock,
                donor,
                self.approvals,
                self.witness,
                receipts,
            )

        entry = self.approvals[0]
        self.current[entry.rule_id]['text'] = entry.translation
        with self.assertRaisesRegex(ReviewRequired, '部分条目'):
            apply(csv_rules(self.current), {entry.key})
        patched, changes, already = apply(stock, set())
        self.assertEqual(patched, csv_rules(donor))
        self.assertEqual((len(changes), already), (10, 0))
        self.assertEqual(apply(patched, {c.key for c in changes}), (patched, [], 10))
