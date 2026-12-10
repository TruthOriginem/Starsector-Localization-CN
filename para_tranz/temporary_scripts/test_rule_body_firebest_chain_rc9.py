"""Reject changes to the fixed nine-body chain without a local game install."""

import unittest
from copy import deepcopy

from . import rule_body_firebest_chain_rc9 as batch


class FireBestChainTest(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = batch.read_approvals()
        self.w = batch.read_witness()
        self.stock: batch.Rows = {
            rid: dict(zip(batch.FIELDS, shape, strict=True), text='')
            for rid, shape in self.w['fields'].items()
        }
        for rid, (literal, _) in batch.read_bucket_witness()[
            'native_gate_exceptions'
        ].items():
            self.stock[rid] = dict.fromkeys((*batch.FIELDS, 'text'), '') | {
                'trigger': batch.BORNANEW_TRIGGER,
                'conditions': f'$option == {literal}',
            }
        native_count = sum(
            row['trigger'] == batch.BORNANEW_TRIGGER for row in self.stock.values()
        )
        # The fixed cohort witnesses carry 3 pure fallback and one loan prefix.
        for i in range(6546 - native_count):
            prefix = '$local.fixture\n' if i < 56 else ''
            self.stock[f'filler{i}'] = dict.fromkeys((*batch.FIELDS, 'text'), '') | {
                'trigger': batch.BORNANEW_TRIGGER,
                'conditions': f'{prefix}$option == filler_{i}',
            }
        for rid, text in self.w['stock_bodies'].items():
            self.stock[rid]['text'] = text
        self.base = deepcopy(self.stock)
        for rid, text in self.w['base_bodies'].items():
            self.base[rid]['text'] = text

    def test_frozen_routes_allow_existing_localized_option_labels(self) -> None:
        leaf = self.base['lppKillaOssuaryOutDone']
        leaf['options'] = leaf['options'].replace('Stay a while', '待一会儿')
        batch.check_routes(self.stock, self.base, self.approvals, self.w)

    def test_scope_new_competitor_and_fallback_drift_fail_closed(self) -> None:
        entry = 'LKEvirensRaidJethro2a'
        fallback = 'GAFCSiyavongStonewall1'
        for rid, field, value, reason in (
            (
                entry,
                'script',
                self.stock[entry]['script'].replace('$option', '$entity.option'),
                '原版路由',
            ),
            (
                'filler0',
                'conditions',
                self.stock['filler0']['conditions'].replace(
                    'filler_0', 'lke_virensRaidJethro2a'
                ),
                '完整入口',
            ),
            (
                fallback,
                'conditions',
                self.stock[fallback]['conditions'].replace(
                    '$siyavongStonewall', '$wrong'
                ),
                '原版路由',
            ),
            ('lppKillaOssuaryOutDone', 'script', 'Highlight "text"', '原版路由'),
        ):
            with (
                self.subTest(rule=rid),
                self.assertRaisesRegex(batch.ReviewRequired, reason),
            ):
                batch.check_routes(
                    self.stock | {rid: self.stock[rid] | {field: value}},
                    self.base | {rid: self.base[rid] | {field: value}},
                    self.approvals,
                    self.w,
                )

    def test_caller_side_effect_and_existing_body_must_remain(self) -> None:
        caller, routed = 'lppKillaWillRememberC', 'BFFIulmusPrestartLoadout2a'
        fields = (
            (
                caller,
                'script',
                self.base[caller]['script'].rsplit('\n', 1)[0],
                '合并路由',
            ),
            (routed, 'text', self.stock[routed]['text'], '后继'),
        )
        for rid, field, value, reason in fields:
            with (
                self.subTest(rule=rid),
                self.assertRaisesRegex(batch.ReviewRequired, reason),
            ):
                batch.check_routes(
                    self.stock,
                    self.base | {rid: self.base[rid] | {field: value}},
                    self.approvals,
                    self.w,
                )
