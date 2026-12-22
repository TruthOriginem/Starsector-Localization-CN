"""Pinned routing and byte-splice tests for approved RC9 greetings."""

import csv
import io
import unittest
from copy import deepcopy
from graphlib import TopologicalSorter

from . import rule_body_greetings_rc9 as batch


def render(rows: batch.Rows) -> str:
    out = io.StringIO(newline='')
    fields = ('text', *batch.FIELDS, 'notes')
    writer = csv.writer(out)
    writer.writerow(('id', *fields))
    for rid, row in rows.items():
        writer.writerow((rid, *(row.get(f, '') for f in fields)))
    return out.getvalue()


class TestGreetings(unittest.TestCase):
    def setUp(self) -> None:
        self.w = batch.read_witness()
        self.approvals = batch.read_approvals()
        self.stock: batch.Rows = {}
        for bucket, ids in self.w['buckets'].items():
            for rid in ids:
                self.stock[rid] = dict(
                    trigger=bucket,
                    conditions='',
                    script='',
                    options='',
                    text='',
                    notes='',
                )
        controls = self.w['controls'] | {
            batch.INTERCEPT: batch.read_shared_witness()['fields'][batch.INTERCEPT]
        }
        for rid, fields in controls.items():
            self.stock.setdefault(rid, {}).update(
                zip(batch.FIELDS, fields, strict=True)
            )
        for a in self.approvals:
            self.stock[a.rule_id]['text'] = a.source
        ordering: TopologicalSorter[str] = TopologicalSorter()
        for sequence in [*self.w['buckets'].values(), *self.w['refs'].values()]:
            ordering.add(sequence[0])
            for prior, current in zip(sequence, sequence[1:]):
                ordering.add(current, prior)
        order = [*ordering.static_order()]
        self.stock = {rid: self.stock[rid] for rid in order} | self.stock
        self.base = deepcopy(self.stock)
        self.ledger: set[str] = set()
        for rid, (en, zh) in self.w['preexisting_scripts'].items():
            self.stock[rid]['script'] = en
            self.base[rid]['script'] = zh
            self.ledger.add(f'rules.csv#{rid}$script')
        self.control = next(
            rid
            for rid, row in self.stock.items()
            if row['trigger'] == 'PopulateOptions' and not row['options']
        )
        key = f'rules.csv#{self.control}'
        self.stock[self.control].update(
            text='Existing $personName', options='0:fixture:Open'
        )
        self.base[self.control].update(
            text='已有 $personName', options='0:fixture:打开'
        )
        self.ledger.update((f'{key}$text', f'{key}$options'))

    def check(self, stock: batch.Rows, baseline: batch.Rows, ledger: set[str]) -> None:
        batch.check_routes(stock, baseline, self.w, self.approvals, ledger)

    def test_write_exactly_31_texts_and_refuse_repatch(self) -> None:
        before = render(self.base)
        stock = render(self.stock)
        after, changes = batch.patch_rules(
            stock, before, self.w, self.approvals, self.ledger
        )
        expected = deepcopy(self.base)
        for a in self.approvals:
            expected[a.rule_id]['text'] = a.translation
        self.assertEqual(batch.rule_rows(after), batch.rule_rows(render(expected)))
        self.assertEqual([c.key for c in changes], [a.key for a in self.approvals])
        with self.assertRaisesRegex(batch.ReviewRequired, '须恰好新写'):
            batch.patch_rules(
                stock,
                after,
                self.w,
                self.approvals,
                self.ledger | {a.key for a in self.approvals},
            )

    def edit(self, rid: str, field: str, value: str, error: str) -> None:
        self.assertNotEqual(self.base[rid][field], value)
        modified = self.base | {rid: self.base[rid] | {field: value}}
        with self.assertRaisesRegex(batch.ReviewRequired, error):
            self.check(self.stock, modified, self.ledger)

    def test_reject_first_contact_flag_and_interceptor_scope(self) -> None:
        self.edit(
            'convDefaultGreeting',
            'conditions',
            '$contact_printedFirstReturnGreeting',
            '根、调用者或拦截控制',
        )
        ir = self.base[batch.INTERCEPT]['conditions'].replace(
            'PopulateOptions', 'WrongHub'
        )
        self.edit(batch.INTERCEPT, 'conditions', ir, '根、调用者或拦截控制')

    def test_reject_new_caller_or_jointly_changed_bucket(self) -> None:
        caller = {
            'trigger': 'Outside',
            'script': 'FireBest PickGreeting',
            'options': '',
        }
        with self.assertRaisesRegex(batch.ReviewRequired, '调用者或选项发布'):
            self.check(self.stock, self.base | {'fixture': caller}, self.ledger)
        trigger = {
            'trigger': 'PickGreeting',
            'script': '',
            'options': '',
            'conditions': '',
        }
        with self.assertRaisesRegex(batch.ReviewRequired, '完整有序桶'):
            self.check(
                self.stock | {'fixture': trigger},
                self.base | {'fixture': trigger},
                self.ledger,
            )

    def test_reject_side_effect_or_unapproved_script_literal(self) -> None:
        rid = 'ZGRomkiScanOfferOptCheck'
        script = self.base[rid]['script']
        self.edit(rid, 'script', script.replace('false', 'true'), '已审核显示脚本漂移')
        self.edit(
            rid, 'script', batch.SET_TOOLTIP + '"未验收新文字"', '已审核显示脚本漂移'
        )
        self.edit(
            'greetingDefaultNeutral', 'script', 'AddCredits -1', '根、调用者或拦截控制'
        )

    def test_reject_option_controls_and_missing_prior_receipt(self) -> None:
        self.edit(self.control, 'options', '0:unapproved:打开', '选项控制漂移')
        with self.assertRaisesRegex(batch.ReviewRequired, '既有正文缺少台账'):
            self.check(
                self.stock, self.base, self.ledger - {f'rules.csv#{self.control}$text'}
            )
