import unittest

from para_tranz.temporary_scripts.rule_bar_events_rc9 import commands, review_source


class BarEventTests(unittest.TestCase):
    def test_preserves_option_id_color_and_empty_blurb(self):
        en = 'AddBarEvent findCaptain "Find the captain" "" highlight'
        zh = 'AddBarEvent findCaptain "找船长" "" highlight'
        self.assertEqual(
            commands(en + '\nBarCMD showOptions', zh + '\nBarCMD showOptions'),
            [(en, zh, 'findCaptain', 'highlight', '找船长', '')],
        )
        for changed in (
            zh.replace('findCaptain', 'otherId'),
            zh.replace('highlight', 'bad'),
            zh.removesuffix(' highlight'),
            zh.replace('""', '"说明"'),
            zh.replace('找船长', '$name'),
            zh.replace('找船长', '{找船长}'),
            zh + '\nBarCMD showOptions',
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                commands(en, changed)

    def test_requires_exact_approved_condition_drift(self):
        old = {'conditions': 'old', 'script': 'literal'}
        stock = {'conditions': 'new', 'script': 'literal'}
        permit = {'rc8_conditions_json': '"old"', 'rc9_conditions_json': '"new"'}
        self.assertTrue(review_source(old, stock, permit))
        self.assertFalse(review_source(old, {**stock, 'script': 'other'}, permit))
        self.assertFalse(review_source(old, {**stock, 'conditions': 'newer'}, permit))
        self.assertFalse(review_source(old, stock, dict.fromkeys(permit, '-')))
