"""Fail-closed tests for the eight nested RC9 bodies and their exact routes."""

import csv
import io
import unittest
from copy import deepcopy
from graphlib import TopologicalSorter

from . import rule_body_nested_option_rc9 as batch
from .rule_body_academy import BUCKET_SIZE, FIELDS, PREFIX_COUNT
from .rule_data_guards import BORNANEW_OPTION_GATE, BORNANEW_TRIGGER, rule_rows


def render_csv(rows: batch.Rows) -> str:
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(('id', *FIELDS, 'text', 'notes'))
    for rid, row in rows.items():
        writer.writerow((rid, *(row[key] for key in FIELDS), row['text'], ''))
    return out.getvalue()


class NestedOptionBodiesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.w = batch.read_witness()
        self.approvals = batch.read_approvals(self.w)
        order = TopologicalSorter({rid: set() for rid in self.w['fields']})
        for index in ('buckets', 'entries', 'publishers', 'refs'):
            for group in self.w[index].values():
                for before, after in zip(group, group[1:]):
                    order.add(after, before)
        self.stock: batch.Rows = {
            rid: dict(zip(FIELDS, self.w['fields'][rid], strict=True), text='')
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

    def test_localized_publisher_and_leaf_preserve_exact_route_and_write_scope(
        self,
    ) -> None:
        p = 'BFFImeetMenesBornanew3'
        self.base[p]['options'] = self.base[p]['options'].replace(
            "Relax, $global.jethroName. We're just making you more exciting for Menes.",
            '放松点，$global.jethroName。我们只是想让梅内斯更重视你。',
        )
        self.assertNotEqual(self.base[p]['options'], self.stock[p]['options'])
        leaf = 'raoNerieneOptsLeftD'
        ident = self.base[leaf]['options'].split(':', 1)[0]
        self.base[leaf]['options'] = f'{ident}:沿用已审定的选项标签'
        self.base['mock100']['script'] = 'AddBarEvent fixture "上游的脚本译文"'
        original, current = map(render_csv, (self.stock, self.base))
        out, changes = batch.patch_rules(original, current, self.approvals, self.w)
        expected = deepcopy(self.base)
        for approval in self.approvals:
            expected[approval.rule_id]['text'] = approval.translation
        self.assertEqual(rule_rows(out), rule_rows(render_csv(expected)))
        self.assertEqual([c.key for c in changes], [a.key for a in self.approvals])
        with self.assertRaisesRegex(batch.ReviewRequired, '恰好新写'):
            batch.patch_rules(original, out, self.approvals, self.w)

    def test_reject_changed_nested_assignment_branch_and_leaf_side_effect(self) -> None:
        for rid, field, value in (
            (
                'raoMetNeriene2',
                'script',
                '$option = rao_metNeriene3Lost 0\nFireBest DialogOptionSelected',
            ),
            (
                'gaDHOvisitElekAltWhatIsIt3b',
                'conditions',
                '$option == gaDHO_visitElekAltWhatIsIt3\n$gaDHO_transferredData',
            ),
            ('gaDHOvisitElekAltAskHubOptC', 'script', 'AddCredits -1'),
            ('gaDHOvisitElekAltAskHubOptC', 'text', '意外追加正文'),
        ):
            with self.subTest(rule=rid, field=field):
                self.assertNotEqual(value, self.base[rid][field])
                modified = self.base | {rid: self.base[rid] | {field: value}}
                with self.assertRaises(batch.ReviewRequired):
                    batch.check_routes(self.stock, modified, self.w)

    def test_reject_publisher_id_priority_and_dynamic_token(self) -> None:
        publisher = 'BFFImeetMenesBornanew3'
        row = self.base[publisher]
        original = row['options']
        for val in (
            original.replace('BFFI_meetMenesBornanew4a', 'other_option'),
            f'0:{original}',
            original.replace('$global.jethroName', '$player.name'),
        ):
            with self.subTest(options=val):
                with self.assertRaisesRegex(batch.ReviewRequired, '发布者|选项控制'):
                    batch.check_routes(
                        self.stock,
                        self.base | {publisher: row | {'options': val}},
                        self.w,
                    )
        with self.assertRaisesRegex(batch.ReviewRequired, '发布者'):
            batch.check_routes(
                self.stock,
                self.base
                | {
                    'mock100': self.base['mock100']
                    | {'options': 'rao_metNeriene3:意外的直接入口'}
                },
                self.w,
            )

    def test_reject_competitor_and_interceptor_even_in_both_layers(self) -> None:
        mock = 'mock100'
        together = self.stock | {
            mock: self.stock[mock] | {'conditions': '$option == rao_metNeriene3'}
        }
        with self.assertRaisesRegex(batch.ReviewRequired, '完整候选桶'):
            batch.check_routes(together, together, self.w)
        intercept = batch.INTERCEPT
        row = self.stock[intercept]
        malformed = self.stock | {
            intercept: row
            | {
                'conditions': row['conditions'].replace(
                    'PopulateOptions', 'raoNerieneOpts'
                )
            }
        }
        self.assertNotEqual(malformed[intercept], row)
        with self.assertRaisesRegex(batch.ReviewRequired, '选项控制漂移'):
            batch.check_routes(malformed, malformed, self.w)
        with self.assertRaisesRegex(batch.ReviewRequired, '拦截桶'):
            batch.check_routes(self.stock, self.base | {'extraIntercept': row}, self.w)
