"""Scope and byte-splice tests for the five further option-only hubs."""

import csv
import io
import unittest
from copy import deepcopy
from graphlib import TopologicalSorter

from . import rule_body_fireall_followup_rc9 as batch
from .rule_body_academy import BUCKET_SIZE, FIELDS, PREFIX_COUNT
from .rule_data_guards import BORNANEW_OPTION_GATE, BORNANEW_TRIGGER, rule_rows


def render_csv(rows: batch.Rows) -> str:
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(('id', *FIELDS, 'text', 'notes'))
    for rid, row in rows.items():
        writer.writerow((rid, *(row[k] for k in FIELDS), row['text'], ''))
    return out.getvalue()


class FireAllFollowupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.w = batch.read_witness()
        self.approvals = batch.read_approvals(self.w)
        shared = batch.read_shared_witness()['fields']
        controls = self.w['fields'] | {rid: shared[rid] for rid in batch.SHARED}
        order = TopologicalSorter({rid: set() for rid in controls})
        for groups in (self.w['buckets'], self.w['publishers'], self.w['refs']):
            for group in groups.values():
                for before, after in zip(group, group[1:]):
                    order.add(after, before)
        self.stock: batch.Rows = {
            rid: dict(zip(FIELDS, controls[rid], strict=True), text='')
            for rid in order.static_order()
        }
        for approval in self.approvals:
            self.stock[approval.rule_id]['text'] = approval.source
        for rid, (literal, _) in batch.read_bucket_witness()[
            'native_gate_exceptions'
        ].items():
            self.stock[rid] = dict.fromkeys((*FIELDS, 'text'), '') | {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'$option == {literal}',
            }
        native = [
            row for row in self.stock.values() if row['trigger'] == BORNANEW_TRIGGER
        ]
        prefixes = sum(
            next(
                (
                    i
                    for i, term in enumerate(terms)
                    if BORNANEW_OPTION_GATE.fullmatch(term)
                ),
                len(terms),
            )
            for row in native
            if (terms := batch.predicates(row))
        )
        for i in range(BUCKET_SIZE - len(native)):
            prefix = '$local.fixture\n' if i < PREFIX_COUNT - prefixes else ''
            self.stock[f'mock{i}'] = dict.fromkeys((*FIELDS, 'text'), '') | {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'{prefix}$option == mock_{i}',
            }
        self.base = deepcopy(self.stock)

    def test_relabel_and_splice_only_approved_bodies(self) -> None:
        leaf = 'PZIntroHub1c'
        parts = self.base[leaf]['options'].split(':')
        self.base[leaf]['options'] = ':'.join([*parts[:-1], '保留动作和优先级'])
        self.base['mock100']['script'] = 'AddBarEvent fixture "已经审核的其他脚本文本"'
        original, current = map(render_csv, (self.stock, self.base))
        after, changes = batch.patch_rules(original, current, self.approvals, self.w)
        expected = deepcopy(self.base)
        for approval in self.approvals:
            expected[approval.rule_id]['text'] = approval.translation
        self.assertEqual(rule_rows(after), rule_rows(render_csv(expected)))
        self.assertEqual([c.key for c in changes], [a.key for a in self.approvals])
        with self.assertRaisesRegex(batch.ReviewRequired, '恰好新写'):
            batch.patch_rules(original, after, self.approvals, self.w)

    def test_reject_modified_publisher_label_controls_and_leaf_behavior(self) -> None:
        p = 'PKHackStoryOptOmega2b'
        leaf = 'PZIntroHub1c'
        for rid, field, replacement in (
            (
                p,
                'options',
                self.base[p]['options'].replace(
                    'pk_hackStoryYouAreAlpha', 'pk_hackStoryYouAreOmega'
                ),
            ),
            (leaf, 'options', '1:' + self.base[leaf]['options']),
            (leaf, 'options', self.base[leaf]['options'] + ' $player.name'),
            (leaf, 'script', 'AddCredits -1'),
            (leaf, 'text', '未批准的附加正文'),
        ):
            with self.subTest(rule=rid, field=field):
                self.assertNotEqual(self.base[rid][field], replacement)
                modified = self.base | {rid: self.base[rid] | {field: replacement}}
                with self.assertRaises(batch.ReviewRequired):
                    batch.check_routes(self.stock, modified, self.w)

    def test_reject_competitor_or_wrong_intercept_even_when_stock_also_drifts(
        self,
    ) -> None:
        mock = 'mock100'
        together = self.stock | {
            mock: self.stock[mock]
            | {'conditions': '$option == pk_hackStoryYouAreAlpha'}
        }
        with self.assertRaisesRegex(batch.ReviewRequired, '入口候选整桶'):
            batch.check_routes(together, together, self.w)
        rid = batch.INTERCEPT
        row = self.stock[rid]
        together = self.stock | {
            rid: row
            | {
                'conditions': row['conditions'].replace(
                    'PopulateOptions', 'PZIntroHub1'
                )
            }
        }
        with self.assertRaisesRegex(batch.ReviewRequired, '选项控制漂移'):
            batch.check_routes(together, together, self.w)
        with self.assertRaisesRegex(batch.ReviewRequired, '拦截桶'):
            batch.check_routes(self.stock, self.base | {'extraIntercept': row}, self.w)
