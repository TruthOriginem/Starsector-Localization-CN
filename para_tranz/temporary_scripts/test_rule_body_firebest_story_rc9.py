"""Checks for the fixed four-body story batch; no game install required."""

import unittest
from copy import deepcopy

from . import rule_body_firebest_story_rc9 as story
from .rule_body_academy import BUCKET_SIZE


class StoryRoutesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.batch = story.read_approvals()
        self.w = story.read_witness()
        self.stock = {
            rid: dict(zip(story.FIELDS, shape, strict=True), text='')
            for rid, shape in self.w['fields'].items()
        }

        def option_rule(gate: str, prefix: str = '') -> dict[str, str]:
            return dict.fromkeys((*story.FIELDS, 'text'), '') | {
                'trigger': story.BORNANEW_TRIGGER,
                'conditions': f'{prefix}$option == {gate}',
            }

        for rid, (spelling, _) in story.read_bucket_witness()[
            'native_gate_exceptions'
        ].items():
            self.stock[rid] = option_rule(spelling)
        native_count = sum(
            row['trigger'] == story.BORNANEW_TRIGGER for row in self.stock.values()
        )
        # Two fallbacks and the loan pre-gate account for four prefixes.
        for i in range(BUCKET_SIZE - native_count):
            prefix = '$local.fixture\n' if i < 56 else ''
            self.stock[f'filler{i}'] = option_rule(f'filler_{i}', prefix)
        for rid, text in self.w['stock_bodies'].items():
            self.stock[rid]['text'] = text
        self.base = deepcopy(self.stock)
        for rid, text in self.w['base_bodies'].items():
            self.base[rid]['text'] = text

    def test_accepts_reviewed_routes_with_localized_option_labels(self) -> None:
        leaf = self.base['gaDHOvisitElekIntro2x']
        en = "I don't know anything about that. I just found the array."
        self.assertIn(en, leaf['options'])
        leaf['options'] = leaf['options'].replace(en, '我不清楚。我只是找到了阵列。')
        story.check_routes(self.stock, self.base, self.batch, self.w)

    def test_stock_and_merged_drift_fail_closed(self) -> None:
        root = 'lppHesperusExcubitorRisk'
        elder = 'gaDHOabyssEndElekAltIntro3'
        leaf = 'gaDHOvisitElekAltIntro3'
        for rid, field, value, reason in (
            (
                root,
                'script',
                self.stock[root]['script'].replace('$option', '$entity.option'),
                '局部转接',
            ),
            (story.BRIBE, 'script', 'FireBest DialogOptionSelected', '原版路由'),
            (
                elder,
                'conditions',
                self.stock[elder]['conditions'].replace('RETURN_TO_ELEK', 'WRONG'),
                '原版路由',
            ),
            (leaf, 'script', 'Highlight "array"', '原版路由'),
            (
                'filler0',
                'conditions',
                '$local.fixture\n$option == gaDHO_visitElekAltIntro3',
                '完整选项桶',
            ),
        ):
            with (
                self.subTest(rid=rid),
                self.assertRaisesRegex(story.ReviewRequired, reason),
            ):
                story.check_routes(
                    self.stock | {rid: self.stock[rid] | {field: value}},
                    self.base | {rid: self.base[rid] | {field: value}},
                    self.batch,
                    self.w,
                )

    def test_rejects_merged_payment_option_change(self) -> None:
        leaf = self.base['gaDHOvisitElekAltIntro3']
        leaf['options'] = leaf['options'].replace(
            'gaDHO_visitElekAltIntroPayment', 'other'
        )
        with self.assertRaisesRegex(story.ReviewRequired, '合并层路由'):
            story.check_routes(self.stock, self.base, self.batch, self.w)
