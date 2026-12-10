"""Offline route and byte guards for the 30-body FireBest local handoff batch."""

import csv
import io
import json
import unittest
from copy import deepcopy
from graphlib import TopologicalSorter
from pathlib import Path
from tempfile import TemporaryDirectory

from . import rule_body_firebest_handoff_rc9 as handoff
from .rule_body_academy import BUCKET_SIZE, FIELDS, LOAN, PREFIX_COUNT
from .rule_data_guards import BORNANEW_TRIGGER


class FireBestHandoffTest(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = handoff.read_approvals()
        self.w = handoff.read_witness()
        order = TopologicalSorter({rid: set() for rid in self.w['fields']})
        for index in (self.w['buckets'], self.w['publishers'], self.w['refs']):
            for group in index.values():
                for first, second in zip(group, group[1:]):
                    order.add(second, first)
        self.stock: handoff.Rows = {
            rid: dict(
                zip(FIELDS, self.w['fields'][rid], strict=True), text='Fixture display'
            )
            for rid in order.static_order()
        }
        for rid, (literal, _) in handoff.read_bucket_witness()[
            'native_gate_exceptions'
        ].items():
            self.stock[rid] = dict.fromkeys((*FIELDS, 'text'), '') | {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'$option == {literal}',
            }
        native = [
            row for row in self.stock.values() if row['trigger'] == BORNANEW_TRIGGER
        ]
        witnessed_prefixes = sum(
            next(
                (i for i, cond in enumerate(lines) if cond.startswith('$option == ')),
                len(lines),
            )
            for row in native
            if (lines := handoff.predicates(row))
        )
        for i in range(BUCKET_SIZE - len(native)):
            prefix = '$local.fixture\n' if i < PREFIX_COUNT - witnessed_prefixes else ''
            self.stock[f'filler{i}'] = dict.fromkeys((*FIELDS, 'text'), '') | {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'{prefix}$option == filler_{i}',
            }
        for item in self.approvals:
            self.stock[item.rule_id]['text'] = item.source
        self.base = deepcopy(self.stock)

    def test_existing_label_translation_keeps_id_priority_and_name_token(self) -> None:
        row = self.base['BFFIpondNoSedgeOutro2opts']
        row['options'] = row['options'].replace('Say nothing.', '什么也不说。')
        handoff.check_routes(self.stock, self.base, self.approvals, self.w)

    def test_reject_write_scope_effectful_leaf_changed_token_and_loan(self) -> None:
        root, leaf = 'BFFImeetMenesBornanew2a', 'BFFIpondNoSedgeOutro2opts'
        for rid, field, value, message in (
            (
                root,
                'script',
                self.base[root]['script'].replace('$option =', '$player.option ='),
                '合并层派发',
            ),
            (leaf, 'script', 'AddCredits -1', '合并层派发'),
            (
                leaf,
                'options',
                self.base[leaf]['options'].replace(handoff.JETHRO, 'Jethro'),
                '优先级/标记漂移',
            ),
            (
                LOAN,
                'conditions',
                '$option == ttli_continue2',
                '完整 DialogOptionSelected',
            ),
        ):
            with self.subTest(rule=rid, field=field):
                bad = self.base | {rid: self.base[rid] | {field: value}}
                self.assertNotEqual(self.base[rid][field], value)
                with self.assertRaisesRegex(handoff.ReviewRequired, message):
                    handoff.check_routes(self.stock, bad, self.approvals, self.w)

    def test_reject_new_competitor_even_when_stock_and_overlay_agree(self) -> None:
        rid = 'filler0'
        row = self.stock[rid]
        foreign = row | {
            'conditions': row['conditions'].replace(
                'filler_0', 'bffi_pondNoSedgeOutro2'
            )
        }
        with self.assertRaisesRegex(handoff.ReviewRequired, '完整入口/后继桶'):
            handoff.check_routes(
                self.stock | {rid: foreign},
                self.base | {rid: foreign},
                self.approvals,
                self.w,
            )

    def test_reject_new_publisher_outside_witnessed_rows(self) -> None:
        rid = 'filler100'
        extra = self.base[rid] | {'options': 'lpp_jaspisWrapUp3care:unexpected'}
        with self.assertRaisesRegex(handoff.ReviewRequired, '选项发布者/转发者'):
            handoff.check_routes(
                self.stock, self.base | {rid: extra}, self.approvals, self.w
            )

    def test_apply_batch_changes_only_approved_text_preserving_other_csv_bytes(
        self,
    ) -> None:
        handoff.check_routes(self.stock, self.base, self.approvals, self.w)
        entries = {a.rule_id for a in self.approvals}
        rows = {r: self.base[r] for r in [*sorted(entries), 'filler100']}
        rows['filler100'] = rows['filler100'] | {'script': 'AddText "已写入，上游译文"'}
        text = io.StringIO(newline='')
        writer = csv.writer(text, lineterminator='\r\n')
        header = ('id', *FIELDS, 'text')
        writer.writerow(header)
        for rid, row in rows.items():
            writer.writerow([rid, *(row[k] for k in header[1:])])
        before = text.getvalue()
        after, delta, already = handoff.apply_batch(
            before, before, self.approvals, column='text'
        )
        after_rows = handoff.rule_rows(after)
        self.assertFalse(already)
        self.assertEqual({c.key for c in delta}, {a.key for a in self.approvals})
        self.assertEqual(
            [line for line in before.splitlines(keepends=True) if 'filler100' in line],
            [line for line in after.splitlines(keepends=True) if 'filler100' in line],
        )
        for a in self.approvals:
            self.assertEqual(
                after_rows[a.rule_id],
                rows[a.rule_id] | {'id': a.rule_id, 'text': a.translation},
            )

    def test_ledger_rejects_already_verified_target_and_duplicate_record(self) -> None:
        with TemporaryDirectory() as root:
            baseline = Path(root)
            files = {
                handoff.RULES: baseline,
                **{f'other{i}': baseline for i in range(673)},
            }
            path = baseline / 'verified-mapped.json'
            key = self.approvals[0].key
            row = ['csv', handoff.RULES, key, 'verified_write']
            other = [
                'csv',
                handoff.RULES,
                'rules.csv#filler100$script',
                'verified_write',
            ]
            path.write_text(json.dumps([other]), encoding='utf-8')
            self.assertEqual(handoff.read_ledger(baseline, files, {key}), [other])
            for bad in ([other, row], [other, other]):
                path.write_text(json.dumps(bad), encoding='utf-8')
                with self.assertRaisesRegex(
                    handoff.ReviewRequired, '已写入或台账键重复'
                ):
                    handoff.read_ledger(baseline, files, {key})
