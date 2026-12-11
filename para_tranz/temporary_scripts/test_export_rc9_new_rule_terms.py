import unittest
from copy import deepcopy

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    OPENINGS,
    RELATIONSHIP,
    SUPPORT,
    TURN_IN,
    ExportRejected,
    verify_keys,
)


class TestExportRc9NewRuleTerms(unittest.TestCase):
    def setUp(self) -> None:
        self.stock: dict[str, dict[str, str]] = {}
        for names, trigger, conditions in (
            (RELATIONSHIP, 'RelationshipLevelDesc', '$faction.id == diktat_achilles'),
            (SUPPORT, 'RelLevelMoreDescription', '$global.sdse_achillesWon'),
            (TURN_IN, 'AiCoreResponse', '$faction.id == luddic_path'),
        ):
            for rid in names:
                self.stock[rid] = {
                    'trigger': TURN_IN.get(rid, trigger),
                    'conditions': conditions,
                    'text': 'Draft body',
                    'script': 'FireAll Internal',
                    'options': '5:unapproved:Do not export',
                }
        for rid, option in OPENINGS.items():
            self.stock[rid] = {
                'trigger': 'AddNewGameChoices',
                'conditions': '$extendedMode',
                'script': f'SetTooltip {option} "Visible tooltip"',
                'options': f'5:{option}:Visible label',
                'text': 'Do not export',
            }
        self.current = deepcopy(self.stock)

    def test_only_approved_fields(self) -> None:
        keys = verify_keys({}, self.stock, self.current, set())
        self.assertEqual(21, len(keys))
        self.assertEqual(13, sum(k.endswith('$text') for k in keys))
        self.assertEqual(4, sum(k.endswith('$script') for k in keys))
        self.assertEqual(4, sum(k.endswith('$options') for k in keys))
        self.assertNotIn(f'rules.csv#{RELATIONSHIP[0]}$script', keys)

    def test_refuses_legacy_or_existing_key(self) -> None:
        rid = RELATIONSHIP[0]
        with self.assertRaisesRegex(ExportRejected, 'RC8 已存在'):
            verify_keys({rid: self.stock[rid]}, self.stock, self.current, set())
        with self.assertRaisesRegex(ExportRejected, '已在项目词条中'):
            verify_keys({}, self.stock, self.current, {f'rules.csv#{rid}$text'})

    def test_drift_in_current_or_added_command_is_rejected(self) -> None:
        rid = next(iter(OPENINGS))
        self.current[rid]['options'] += ' (changed)'
        with self.assertRaisesRegex(ExportRejected, '现行隔离层'):
            verify_keys({}, self.stock, self.current, set())
        self.stock[rid]['script'] += '\nFireAll Internal'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '显示脚本不匹配'):
            verify_keys({}, self.stock, self.current, set())


if __name__ == '__main__':
    unittest.main()
