import unittest
from copy import deepcopy

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    FLEET_DISPATCH,
    FLEET_ENTRIES,
    OPENINGS,
    RELATIONSHIP,
    SUPPORT,
    SUPPORT_FLEET_OPTIONS,
    SUPPORT_FLEET_TOOLTIPS,
    SURVEY,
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
        for rid, (trigger, fields) in FLEET_ENTRIES.items():
            self.stock[rid] = dict(
                trigger=trigger,
                conditions='',
                text='Fleet display body' if 'text' in fields else '',
                options='\n'.join(
                    f'{option}:Label' for option in SUPPORT_FLEET_OPTIONS.get(rid, ())
                ),
                script='',
            )
        for rid, option in SUPPORT_FLEET_TOOLTIPS.items():
            self.stock[rid]['script'] = (
                f'SetEnabled {option} false\nSetTooltip {option} "Visible reason"'
            )
        for rid, commands in FLEET_DISPATCH.items():
            self.stock.setdefault(
                rid, dict(trigger='DialogOptionSelected', conditions='')
            )
            self.stock[rid]['script'] = '\n'.join(commands)
        self.stock[SURVEY] = dict(
            trigger='CheckNoColonization',
            conditions='$tag:noColonization',
            script='RemoveOption surveyPerform',
            text='A colony cannot be established here.',
        )
        self.stock['surveyAddOptionPerformedAlready'] = dict(
            trigger='PopulateOptions',
            conditions='$market.isSurveyed',
            script='FireBest CheckNoColonization',
        )
        self.current = deepcopy(self.stock)

    def test_only_approved_fields(self) -> None:
        keys = verify_keys({}, self.stock, self.current, set())
        self.assertEqual(40, len(keys))
        self.assertEqual(22, sum(k.endswith('$text') for k in keys))
        self.assertEqual(8, sum(k.endswith('$script') for k in keys))
        self.assertEqual(10, sum(k.endswith('$options') for k in keys))
        self.assertNotIn(f'rules.csv#{RELATIONSHIP[0]}$script', keys)
        self.assertNotIn('rules.csv#CallSupportFleetPickSize1$script', keys)
        self.assertNotIn('rules.csv#csf_supplyFleetSel$script', keys)
        self.assertIn('rules.csv#cob_disableSupport$script', keys)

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

    def test_fleet_route_and_option_identity(self) -> None:
        self.stock['cob_supportSel']['script'] = 'FireBest OtherBucket'
        with self.assertRaisesRegex(ExportRejected, '舰队支援派发路由'):
            verify_keys({}, self.stock, self.current, set())
        self.stock = deepcopy(self.current)
        self.stock['CallSupportFleetPickSize1']['options'] = 'csf_wrong:Wrong'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '舰队支援选项 ID'):
            verify_keys({}, self.stock, self.current, set())

    def test_survey_text_requires_dispatch(self) -> None:
        self.stock['surveyAddOptionPerformedAlready']['script'] = 'FireBest OtherBucket'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '已勘探行星菜单'):
            verify_keys({}, self.stock, self.current, set())

    def test_fleet_tooltip_rejects_added_action(self) -> None:
        self.stock['cob_disableSupport']['script'] += '\nFireAll OtherBucket'
        self.current = deepcopy(self.stock)
        with self.assertRaisesRegex(ExportRejected, '禁用与显示提示'):
            verify_keys({}, self.stock, self.current, set())

    def test_fleet_legacy_display_with_other_key_is_not_new(self) -> None:
        for field, value in (
            ('text', ' Fleet  display body '),
            ('options', 'oldOption:Label'),
            ('script', 'SetTooltip oldOption "Visible reason"'),
        ):
            with self.subTest(field=field):
                row = dict(text='', options='', script='')
                row[field] = value
                with self.assertRaisesRegex(ExportRejected, 'RC8 同源文本'):
                    verify_keys({'oldRule': row}, self.stock, self.current, set())


if __name__ == '__main__':
    unittest.main()
