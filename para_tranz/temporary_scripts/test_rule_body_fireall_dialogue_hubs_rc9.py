"""Fail-closed tests for the five exact option-only FireAll hubs."""

import unittest
from copy import deepcopy
from graphlib import TopologicalSorter

from . import rule_body_fireall_dialogue_hubs_rc9 as hubs
from .rule_body_academy import BUCKET_SIZE, FIELDS, PREFIX_COUNT
from .rule_data_guards import BORNANEW_OPTION_GATE, BORNANEW_TRIGGER


class FireAllDialogueHubsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.w = hubs.read_witness()
        self.approvals = hubs.read_approvals()
        order = TopologicalSorter({rid: set() for rid in self.w['fields']})
        for group_index in (
            self.w['buckets'],
            self.w['entries'],
            self.w['callers'],
            self.w['publishers'],
            self.w['refs'],
        ):
            for group in group_index.values():
                for earlier, later in zip(group, group[1:]):
                    order.add(later, earlier)
        self.stock: hubs.Rows = {
            rid: dict(zip(FIELDS, self.w['fields'][rid], strict=True), text='')
            for rid in order.static_order()
        }
        for rid, (literal, _) in hubs.read_bucket_witness()[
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
                (i for i, c in enumerate(terms) if BORNANEW_OPTION_GATE.fullmatch(c)),
                len(terms),
            )
            for row in native
            if (terms := hubs.predicates(row))
        )
        for i in range(BUCKET_SIZE - len(native)):
            prefix = '$local.fixture\n' if i < PREFIX_COUNT - prefixes else ''
            self.stock[f'mock{i}'] = dict.fromkeys((*FIELDS, 'text'), '') | {
                'trigger': BORNANEW_TRIGGER,
                'conditions': f'{prefix}$option == mock_{i}',
            }
        self.base = deepcopy(self.stock)

    def test_relabel_option_and_translate_unrelated_script_without_changing_route(
        self,
    ) -> None:
        self.base['BFFIpsaConHubOptA0']['options'] = (
            'bffi_psaConHubRespA1:先听听你的看法。'
        )
        self.base['mock100']['script'] = 'AddBarEvent fixture "已审核的上游脚本译文"'
        hubs.check_routes(self.stock, self.base, self.approvals, self.w)

    def test_route_commands_and_existing_option_controls_fail_closed(self) -> None:
        root, leaf = 'gaATGzalMissionHubA', 'BFFIpsaConHubOptA0'
        for rid, field, val in (
            (
                root,
                'script',
                self.base[root]['script'].replace('$didone', '$global.didone'),
            ),
            (leaf, 'script', 'AddCredits -1'),
            (leaf, 'options', 'bffi_psaConHubRespA2:改变操作'),
            (leaf, 'options', '0:bffi_psaConHubRespA1:改变优先级'),
            (leaf, 'options', 'bffi_psaConHubRespA1:改变变量为 $player.name'),
            (leaf, 'conditions', '$didStep1'),
        ):
            with self.subTest(rule=rid, field=field, replacement=val):
                self.assertNotEqual(val, self.base[rid][field])
                copy = self.base | {rid: self.base[rid] | {field: val}}
                with self.assertRaisesRegex(
                    hubs.ReviewRequired, '派发、发布条件或选项控制'
                ):
                    hubs.check_routes(self.stock, copy, self.approvals, self.w)

    def test_reject_frozen_interceptor_change_and_new_interceptor(self) -> None:
        r = hubs.INTERCEPT
        row = self.stock[r]
        turn = self.stock | {
            r: row
            | {
                'conditions': row['conditions'].replace(
                    'PopulateOptions', 'LKEchalcedonBarSedgeOpts'
                )
            }
        }
        with self.assertRaisesRegex(hubs.ReviewRequired, '原版派发或拦截'):
            hubs.check_routes(turn, turn, self.approvals, self.w)
        extra = self.base | {'extraInterceptor': row}
        with self.assertRaisesRegex(hubs.ReviewRequired, '原版拦截完整桶'):
            hubs.check_routes(self.stock, extra, self.approvals, self.w)

    def test_reject_new_competitor_even_when_both_layers_match(self) -> None:
        root = 'mock100'
        c = self.stock[root] | {'conditions': '$option == bffi_psaConHubRespA1'}
        both = self.stock | {root: c}
        with self.assertRaisesRegex(hubs.ReviewRequired, '入口候选整桶'):
            hubs.check_routes(both, both, self.approvals, self.w)

    def test_reject_unreviewed_publisher_in_unrelated_row(self) -> None:
        for gate in ('bffi_psaConHubRespA1', hubs.UNANCHORED):
            with self.subTest(gate=gate):
                row = self.base['mock100'] | {'options': f'{gate}:new binding'}
                with self.assertRaisesRegex(hubs.ReviewRequired, '无锚反例漂移'):
                    hubs.check_routes(
                        self.stock, self.base | {'mock100': row}, self.approvals, self.w
                    )
