"""Static controls for the fixed 27 approved menu handoffs."""

import json
import unittest
from unittest.mock import patch

from para_tranz.temporary_scripts import rule_body_firebest_tail_menu_rc9 as batch
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class TailMenuGuards(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = batch.read_approvals()
        self.w: batch.Witness = json.loads(
            (batch.HERE / (batch.NAME + '_routes.json')).read_text(encoding='utf-8')
        )
        self.index = self.w['roots'] | self.w['middle']
        ordered = dict.fromkeys(
            [
                *(rid for ids in self.w['hubs'].values() for rid in ids),
                *self.w['fields'],
            ]
        )
        self.stock = {
            rid: dict(zip(batch.FIELDS, self.w['fields'][rid], strict=True))
            | {'id': rid, 'text': ''}
            for rid in ordered
        }

    def check_routes(self, original: batch.Rows, merged: batch.Rows) -> None:
        # Isolate the frozen per-row checks from the full-table indexes, which the
        # CLI reruns on both real tables. The complete FireAll bucket is not mocked.
        with (
            patch.object(batch, 'full_bucket', return_value=self.index),
            patch.object(
                batch,
                'scan_bindings',
                return_value=(self.w['publishers'], self.w['refs']),
            ),
        ):
            batch.check_routes(original, merged, self.w, set())

    def test_route_witness_and_intercept(self) -> None:
        ids = {a.rule_id for a in self.approvals}
        batch.shape(self.w, ids)
        self.check_routes(self.stock, self.stock)
        self.w['fields'][batch.INTERCEPT][1] += '\n$unexpected'
        with self.assertRaisesRegex(ReviewRequired, '拦截条件'):
            batch.shape(self.w, ids)

    def test_local_assignment_cannot_be_replaced_with_global_write(self) -> None:
        rid = self.approvals[0].rule_id
        script = '$global.unexpected = true\n' + self.stock[rid]['script']
        changed = self.stock | {rid: self.stock[rid] | {'script': script}}
        with self.assertRaisesRegex(ReviewRequired, '脚本漂移'):
            self.check_routes(changed, changed)

    def test_extra_option_leaf_cannot_enter_original_or_merge(self) -> None:
        tid = next(t for t in self.w['hubs'] if t != batch.INTERCEPT_TRIGGER)
        rid = self.w['hubs'][tid][0]
        extra = self.stock | {'extra': self.stock[rid] | {'id': 'extra'}}
        with self.assertRaisesRegex(ReviewRequired, '后继/拦截桶'):
            self.check_routes(extra, extra)

    def test_preexisting_middle_text_needs_a_receipt(self) -> None:
        rid = next(iter(batch.group_rows(self.w['middle'])))
        stock = self.stock | {rid: self.stock[rid] | {'text': 'English'}}
        merged = stock | {rid: stock[rid] | {'text': '译文'}}
        with self.assertRaisesRegex(ReviewRequired, '无回执'):
            self.check_routes(stock, merged)


if __name__ == '__main__':
    unittest.main()
