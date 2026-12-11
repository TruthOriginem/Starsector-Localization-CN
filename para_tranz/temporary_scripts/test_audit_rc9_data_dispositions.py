"""Old-key reconciliation rejects invented, duplicated, or stale write receipts."""

import unittest

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    COMMENT_ONLY_UNLOADED_OPTIONS,
    RELOCATED,
    VOLTURN_SHRINE_CONTROLS,
    VOLTURN_SHRINE_POST_LPP_RULE,
    VOLTURN_SHRINE_STOCK_OPTION,
    VOLTURN_SHRINE_ZH_OPTION,
    Closure,
    Resolution,
    known_closures,
    reconcile,
    rule_key,
    verify_caden_retirement,
    verify_comment_only_options_retirement,
    verify_officer_retired_publishers,
    verify_rule_receipts,
    verify_stonewall_retirement,
    verify_volturn_shrine_options,
)
from para_tranz.temporary_scripts.migrate_data_batch import Candidate

OLD = rule_key('old_rule', 'options')
NEW = rule_key('new_rule', 'options')
SIBLING = rule_key('new_rule_variant', 'options')
PLAIN = rule_key('next_rule', 'text')
HELD = rule_key('pending_rule', 'text')
RETIRED = ('csv', 'data/sample.csv', 'sample.csv#removed$text')
ALIAS = ('json', 'data/old.variant', 'data/old.variant$.displayName')
CANONICAL = ('json', 'data/new.variant', 'data/new.variant$.displayName')


class CadenRetirementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = (
            '#defaultCadenGreetPostSDTUWeakPlayer,OpenCommLink\n'
            '#defaultCadenGreetPreSDTUWeak,OpenCommLink\n'
        )
        new = {'script': 'FireAll PopulateOptions', 'options': '', 'text': 'stock'}
        self.stock = {
            'defaultCadenGreeting': dict(new),
            'defaultCadenGreetPostSDTUcom': dict(new),
            'convOptionLeave': {'options': '100:cutCommLink:Cut the comm link'},
        }
        self.overlay = {k: dict(v) for k, v in self.stock.items()}
        self.overlay['convOptionLeave']['options'] = '100:cutCommLink:切断通讯链接'

    def test_retirement_guard_rejects_revived_rules_and_menu_drift(self) -> None:
        verify_caden_retirement(self.stock, self.overlay, self.raw)
        with self.assertRaises(ValueError):
            verify_caden_retirement(
                self.stock | {'defaultCadenGreetPreSDTUWeakPlayer': {}},
                self.overlay,
                self.raw,
            )
        modified = {k: dict(v) for k, v in self.overlay.items()}
        modified['defaultCadenGreeting']['script'] = 'EndConversation'
        with self.assertRaises(ValueError):
            verify_caden_retirement(self.stock, modified, self.raw)
        with self.assertRaises(ValueError):
            verify_caden_retirement(self.stock, self.overlay, '')


class OfficerRetiredPublishersTest(unittest.TestCase):
    def setUp(self) -> None:
        def row(
            trigger: str, conditions: str, script: str, options: str
        ) -> dict[str, str]:
            return {
                'trigger': trigger,
                'conditions': conditions,
                'script': script,
                'text': '',
                'options': options,
            }

        self.rows = {
            'ome_askSkills': row(
                'PopulateOptionsHire',
                '$ome_hireable score:100\n!$askedSkills',
                '',
                '0:ome_askSkills:"Depends. What can you do?"',
            ),
            'ome_askHire': row(
                'PopulateOptionsHire',
                '$ome_hireable score:100\n!$isMercenary\n'
                '#!CallEvent $ome_eventRef atLimit $id',
                '',
                '1:ome_askHire:Offer to hire $himOrHer',
            ),
            'ome_askHireMerc': row(
                'PopulateOptionsHire',
                '$ome_hireable score:100\n$isMercenary',
                'SetStoryColor ome_askHire',
                '1:ome_askHire:Ask $himOrHer about the contract terms',
            ),
            'ome_cantHireAdmin': row(
                'PopulateOptionsHire',
                '$ome_hireable score:100\nCallEvent $ome_eventRef atLimit $id\n'
                '$ome_isAdmin',
                '',
                '0:ome_convEnd:"目前我无法聘用更多的管理员了。"',
            ),
            'ome_wontHire': row(
                'PopulateOptionsHire',
                '$ome_hireable score:100\n#!CallEvent $ome_eventRef atLimit $id',
                'SetShortcut ome_convEnd "ESCAPE"',
                '2:ome_convEnd:结束谈话',
            ),
        }

    def test_retired_publishers_removed_and_active_flow_intact(self) -> None:
        self.rows['ome_wontHire']['script'] += '\n# ome_cantHire'
        verify_officer_retired_publishers(self.rows)

    def test_reactivated_publisher_or_active_reference_rejected(self) -> None:
        for retired in ('ome_cantHire', 'ome_wontHireMerc'):
            with self.assertRaises(ValueError):
                verify_officer_retired_publishers(
                    self.rows
                    | {
                        retired: {
                            'trigger': 'PopulateOptionsHire',
                            'conditions': '',
                            'script': '',
                            'text': '',
                            'options': '0:ome_convEnd:Leave',
                        }
                    }
                )
        bad_ref = {k: dict(v) for k, v in self.rows.items()}
        bad_ref['ome_askHire']['script'] = 'FireAll ome_cantHire'
        with self.assertRaises(ValueError):
            verify_officer_retired_publishers(bad_ref)
        bad_text = {k: dict(v) for k, v in self.rows.items()}
        bad_text['ome_askHire']['options'] = (
            '0:ome_convEnd:"I can\'t hire on any more officers at the moment."'
        )
        with self.assertRaises(ValueError):
            verify_officer_retired_publishers(bad_text)

    def test_commented_negated_or_duplicated_guards_rejected(self) -> None:
        bad_admin = {k: dict(v) for k, v in self.rows.items()}
        bad_admin['ome_cantHireAdmin']['conditions'] = (
            '$ome_hireable score:100\n'
            '#!CallEvent $ome_eventRef atLimit $id\n'
            '$ome_isAdmin'
        )
        with self.assertRaises(ValueError):
            verify_officer_retired_publishers(bad_admin)

        bad_ask = {k: dict(v) for k, v in self.rows.items()}
        bad_ask['ome_askHire']['conditions'] += '\n!CallEvent $ome_eventRef atLimit $id'
        with self.assertRaises(ValueError):
            verify_officer_retired_publishers(bad_ask)

        bad_wont = {k: dict(v) for k, v in self.rows.items()}
        bad_wont['ome_wontHire']['conditions'] += (
            '\nCallEvent $ome_eventRef atLimit $id'
        )
        with self.assertRaises(ValueError):
            verify_officer_retired_publishers(bad_wont)

        dup_opt = {k: dict(v) for k, v in self.rows.items()}
        dup_opt['ome_wontHire']['options'] = (
            '2:ome_convEnd:结束谈话\n0:ome_convEnd:重复'
        )
        with self.assertRaises(ValueError):
            verify_officer_retired_publishers(dup_opt)


class StonewallRetirementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.later = {
            'trigger': 'GAFCSiyavongStonewall',
            'conditions': '',
            'script': '',
            'options': 'cutCommLink:Cut the comm link',
        }
        self.rows = {'GAFCSiyavongStonewallOption6': self.later}

    def test_dedicated_opening_publisher_removed_but_later_exit_alive(self) -> None:
        self.later['script'] = '  # FireAll GAFCSiyavongStonewallGreetOptions'
        verify_stonewall_retirement(self.rows)
        self.later['options'] = 'otherAction:Leave'
        with self.assertRaises(ValueError):
            verify_stonewall_retirement(self.rows)

    def test_active_legacy_lookup_or_publisher_rejected(self) -> None:
        with self.assertRaises(ValueError):
            verify_stonewall_retirement(
                self.rows | {'GAFCsiyStonewallGreetOption2': self.later}
            )
        self.later['script'] = 'FireAll gafcsiyavongstonewallgreetoptions'
        with self.assertRaises(ValueError):
            verify_stonewall_retirement(self.rows)


class DispositionTest(unittest.TestCase):
    def setUp(self) -> None:
        stock = {
            OLD: ('missing_key', None),
            PLAIN: ('same_key_same_source_candidate', 'Leave'),
            HELD: ('changed_source', 'Dismiss'),
            RETIRED: ('missing_key', None),
            ALIAS: ('missing_file', None),
            CANONICAL: ('same_key_same_source_candidate', 'Leave'),
        }
        self.inventory = {
            key: Candidate(*key, status, 'Leave', '离开', target)
            for key, (status, target) in stock.items()
        }
        self.closures = {
            ALIAS: Closure('covered_alias', 'missing_file', CANONICAL),
            RETIRED: Closure('not_loaded', 'missing_key'),
        }

    def test_relocation_resolves_old_key_once(self) -> None:
        receipts = {NEW, PLAIN, CANONICAL}
        reconciled = reconcile(self.inventory, receipts, {OLD: (NEW,)}, self.closures)
        self.assertEqual(set(self.inventory), set(reconciled))
        self.assertNotIn(NEW, reconciled)
        self.assertEqual(reconciled[OLD], Resolution('verified_write', NEW))
        self.assertEqual(reconciled[ALIAS], Resolution('covered_alias', CANONICAL))
        self.assertEqual(reconciled[HELD], Resolution('pending'))
        self.assertEqual(reconciled[RETIRED], Resolution('not_loaded'))

    def test_split_counts_one_old_key_and_records_both_writes(self) -> None:
        split = {OLD: (NEW, SIBLING)}
        receipts = {NEW, SIBLING, CANONICAL}
        reconciled = reconcile(self.inventory, receipts, split, self.closures)
        self.assertEqual(set(self.inventory), set(reconciled))
        self.assertEqual(reconciled[OLD], Resolution('verified_write', NEW, (SIBLING,)))
        for missing in (NEW, SIBLING):
            with self.assertRaisesRegex(ValueError, '拆分目标回执不完整'):
                reconcile(self.inventory, receipts - {missing}, split, self.closures)
        with self.assertRaisesRegex(ValueError, '重复写入'):
            reconcile(self.inventory, receipts | {OLD}, split, self.closures)
        with self.assertRaisesRegex(ValueError, '撞到另一旧键'):
            reconcile(self.inventory, receipts, {OLD: (NEW, NEW)}, self.closures)

    def test_approved_arroyo_split_and_zgr_relocation_in_canonical_ledger(self) -> None:
        self.assertEqual(
            RELOCATED[rule_key('ArroyoAskAboutZGR4', 'text')],
            (
                rule_key('ArroyoAskAboutZGR4found', 'text'),
                rule_key('ArroyoAskAboutZGR4noOMKI', 'text'),
            ),
        )
        self.assertEqual(
            RELOCATED[rule_key('ZGRstartPitch10z', 'text')],
            (rule_key('ZGRstartPitch10mercs', 'text'),),
        )
        self.assertEqual(
            RELOCATED[rule_key('greetingStandfastDiktat', 'text')],
            (rule_key('greetingStandfastSDcom', 'text'),),
        )
        self.assertEqual(
            RELOCATED[rule_key('greetingStandfastDiktat', 'options')],
            (rule_key('greetingStandfastSDcom', 'options'),),
        )

    def test_due_relocation_is_pending_without_new_receipt(self) -> None:
        reconciled = reconcile(
            self.inventory, {CANONICAL}, {OLD: (NEW,)}, self.closures
        )
        self.assertEqual(reconciled[OLD], Resolution('pending'))

    def test_reject_old_anchor_receipt_for_relocated_key(self) -> None:
        with self.assertRaisesRegex(ValueError, '重复写入'):
            reconcile(
                self.inventory, {OLD, NEW, CANONICAL}, {OLD: (NEW,)}, self.closures
            )

    def test_reject_unattributed_receipt(self) -> None:
        with self.assertRaisesRegex(ValueError, '无法对应旧译文'):
            reconcile(self.inventory, {NEW, CANONICAL}, {}, self.closures)

    def test_reject_relocation_into_already_owned_slot(self) -> None:
        with self.assertRaisesRegex(ValueError, '撞到另一旧键'):
            reconcile(
                self.inventory, {PLAIN, CANONICAL}, {OLD: (PLAIN,)}, self.closures
            )

    def test_reject_alias_without_underlying_write(self) -> None:
        with self.assertRaisesRegex(ValueError, '别名缺少同译文回执'):
            reconcile(self.inventory, {NEW}, {OLD: (NEW,)}, self.closures)

    def test_relocated_alias_only_covered_after_full_canonical_write(self) -> None:
        split = {OLD: (NEW, SIBLING)}
        closures = self.closures | {
            ALIAS: Closure('covered_alias', 'missing_file', OLD)
        }
        initial = reconcile(self.inventory, set(), split, closures)
        self.assertEqual(initial[ALIAS], Resolution('pending'))
        with self.assertRaisesRegex(ValueError, '拆分目标回执不完整'):
            reconcile(self.inventory, {NEW}, split, closures)
        complete = reconcile(self.inventory, {NEW, SIBLING}, split, closures)
        self.assertEqual(complete[ALIAS], Resolution('covered_alias', NEW, (SIBLING,)))
        self.assertEqual(complete[OLD], Resolution('verified_write', NEW, (SIBLING,)))
        with self.assertRaisesRegex(ValueError, '已核销'):
            reconcile(self.inventory, {NEW, SIBLING, ALIAS}, split, closures)

    def test_relocated_alias_rejects_drift_and_chaining(self) -> None:
        split = {OLD: (NEW,)}
        closures = self.closures | {
            ALIAS: Closure('covered_alias', 'missing_file', OLD)
        }
        for en, zh in (('Back', '离开'), ('Leave', '返回')):
            inventory = self.inventory | {
                ALIAS: Candidate(*ALIAS, 'missing_file', en, zh, None)
            }
            with self.assertRaisesRegex(ValueError, '原文或译文不一致'):
                reconcile(inventory, {NEW}, split, closures)
        chaining = closures | {HELD: Closure('covered_alias', 'changed_source', ALIAS)}
        with self.assertRaisesRegex(ValueError, '须直接指向有效旧译'):
            reconcile(self.inventory, {NEW}, split, chaining)

    def test_reject_retired_entry_written_again(self) -> None:
        with self.assertRaisesRegex(ValueError, '已核销'):
            reconcile(
                self.inventory, {RETIRED, CANONICAL}, {OLD: (NEW,)}, self.closures
            )

    def test_rule_diff_must_match_receipts(self) -> None:
        stock = {'new_rule': {'trigger': 'Options', 'options': 'leave:Leave'}}
        actual = {'new_rule': {'trigger': 'Options', 'options': 'leave:离开'}}
        verify_rule_receipts(stock, actual, {NEW, CANONICAL})
        with self.assertRaisesRegex(ValueError, '缺回执'):
            verify_rule_receipts(stock, actual, set())
        with self.assertRaisesRegex(ValueError, '缺写入'):
            verify_rule_receipts(stock, stock, {NEW})
        actual['new_rule']['trigger'] = 'Other'
        with self.assertRaisesRegex(ValueError, '非显示字段'):
            verify_rule_receipts(stock, actual, {NEW})


class VolturnShrineOptionsGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stock = {
            rid: dict(controls) | {'options': VOLTURN_SHRINE_STOCK_OPTION}
            for rid, controls in VOLTURN_SHRINE_CONTROLS.items()
        }
        self.translated = {
            rid: dict(controls) | {'options': VOLTURN_SHRINE_ZH_OPTION}
            for rid, controls in VOLTURN_SHRINE_CONTROLS.items()
        }
        self.keys = {rule_key(rid, 'options') for rid in VOLTURN_SHRINE_CONTROLS}
        self.post_key = rule_key(VOLTURN_SHRINE_POST_LPP_RULE, 'options')

    def test_existing_unreceipted_and_receipted_layers_pass(self) -> None:
        verify_rule_receipts(self.stock, self.stock, set())
        verify_volturn_shrine_options(
            self.stock, self.stock, set(), closures=known_closures()
        )
        verify_rule_receipts(self.stock, self.translated, self.keys)
        verify_volturn_shrine_options(
            self.stock, self.translated, self.keys, closures=known_closures()
        )
        self.assertNotIn(self.post_key, RELOCATED)
        self.assertNotIn(self.post_key, known_closures())

    def test_rejects_removed_receipt_with_kept_translation(self) -> None:
        with self.assertRaisesRegex(ValueError, '试写结果与回执状态不符'):
            verify_volturn_shrine_options(self.stock, self.translated, set())
        with self.assertRaisesRegex(ValueError, '缺回执'):
            verify_rule_receipts(self.stock, self.translated, set())
        one_key = {rule_key('lppVolturnShrineOption', 'options')}
        with self.assertRaisesRegex(ValueError, '回执须成对存在或同时留空'):
            verify_volturn_shrine_options(self.stock, self.translated, one_key)

    def test_rejects_wrong_control_fields_and_wrong_labels(self) -> None:
        for field, bad_value in (
            ('trigger', 'OpenCommLink'),
            ('conditions', '$market.id == gilead'),
            ('script', 'FireAll Other'),
            ('text', 'unexpected body'),
            ('notes', '# altered'),
        ):
            with self.subTest(field=field):
                bad_overlay = {k: dict(v) for k, v in self.translated.items()}
                bad_overlay['lppVolturnShrineOption'][field] = bad_value
                with self.assertRaisesRegex(ValueError, '控制字段与 RC9 原版见证不符'):
                    verify_volturn_shrine_options(self.stock, bad_overlay, self.keys)

        for bad_option in (
            '3:lpp_volturnVisitStart:乘坐穿梭机前去拜访卢德圣地',
            '21:otherAction:乘坐穿梭机前去拜访卢德圣地',
            '21:lpp_volturnVisitStart:错误标签',
            VOLTURN_SHRINE_STOCK_OPTION,
        ):
            with self.subTest(bad_option=bad_option):
                bad_overlay = {k: dict(v) for k, v in self.translated.items()}
                bad_overlay['lppVolturnShrineOptionAgain']['options'] = bad_option
                with self.assertRaisesRegex(ValueError, '试写结果与回执状态不符'):
                    verify_volturn_shrine_options(self.stock, bad_overlay, self.keys)

    def test_rejects_post_lpp_1738_presence_receipt_or_registration(self) -> None:
        extra_row = {
            'id': VOLTURN_SHRINE_POST_LPP_RULE,
            'trigger': 'PopulateOptions',
            'conditions': '',
            'script': '',
            'text': '',
            'options': VOLTURN_SHRINE_ZH_OPTION,
            'notes': '',
        }
        with self.assertRaisesRegex(ValueError, 'PostLPP 旧键必须保持未登记、未写入'):
            verify_volturn_shrine_options(
                self.stock,
                self.translated | {VOLTURN_SHRINE_POST_LPP_RULE: extra_row},
                self.keys,
            )
        with self.assertRaisesRegex(ValueError, 'PostLPP 旧键必须保持未登记、未写入'):
            verify_volturn_shrine_options(
                self.stock, self.translated, self.keys | {self.post_key}
            )
        with self.assertRaisesRegex(ValueError, 'PostLPP 旧键必须保持未登记、未写入'):
            verify_volturn_shrine_options(
                self.stock,
                self.translated,
                self.keys,
                closures={self.post_key: Closure('not_loaded', 'missing_key')},
            )
        inventory = {
            key: Candidate(
                *key,
                'changed_source',
                '3:lpp_volturnVisitStart:Take a shuttle to visit the Luddic shrine',
                '3:lpp_volturnVisitStart:乘坐穿梭机前去拜访卢德圣地',
                VOLTURN_SHRINE_STOCK_OPTION,
            )
            for key in self.keys
        } | {
            self.post_key: Candidate(
                *self.post_key,
                'missing_key',
                '3:lpp_volturnVisitStart:Take a shuttle to visit the Luddic shrine',
                '3:lpp_volturnVisitStart:乘坐穿梭机前去拜访卢德圣地',
                None,
            )
        }
        reconciled = reconcile(inventory, self.keys, {}, {})
        self.assertEqual(
            reconciled[rule_key('lppVolturnShrineOption', 'options')],
            Resolution('verified_write', rule_key('lppVolturnShrineOption', 'options')),
        )
        self.assertEqual(
            reconciled[rule_key('lppVolturnShrineOptionAgain', 'options')],
            Resolution(
                'verified_write', rule_key('lppVolturnShrineOptionAgain', 'options')
            ),
        )
        self.assertEqual(reconciled[self.post_key], Resolution('pending'))


class CommentOnlyOptionsRetirementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rows = {
            rid: {
                'id': rid,
                'trigger': 'DialogOptionSelected',
                'conditions': f'$option == {rid}',
                'script': '',
                'text': 'localized',
                'options': opt,
                'notes': '',
            }
            for rid, opt in COMMENT_ONLY_UNLOADED_OPTIONS.items()
        }

    def test_closures_registered_and_active_rules_accepted(self) -> None:
        closures = known_closures()
        for rid in COMMENT_ONLY_UNLOADED_OPTIONS:
            self.assertEqual(
                closures[rule_key(rid, 'options')],
                Closure('not_loaded', 'review_rule_action_or_markup'),
            )
        verify_comment_only_options_retirement(self.rows, self.rows, set())

    def test_rejects_active_options_empty_write_removed_rule_or_receipt(self) -> None:
        for rid in COMMENT_ONLY_UNLOADED_OPTIONS:
            with self.subTest(rid=rid):
                # 1. Active option inserted into overlay
                bad_active = {k: dict(v) for k, v in self.rows.items()}
                bad_active[rid]['options'] += '\nfakeOpt:Injected'
                with self.assertRaisesRegex(ValueError, '填入活跃选项'):
                    verify_comment_only_options_retirement(self.rows, bad_active, set())

                # 2. Active option uncommented in stock
                bad_stock = {k: dict(v) for k, v in self.rows.items()}
                bad_stock[rid]['options'] = 'activeOpt:Uncommented'
                with self.assertRaisesRegex(ValueError, '填入活跃选项'):
                    verify_comment_only_options_retirement(bad_stock, self.rows, set())

                # 3. Empty string written
                bad_empty = {k: dict(v) for k, v in self.rows.items()}
                bad_empty[rid]['options'] = ''
                with self.assertRaisesRegex(ValueError, '写空新文'):
                    verify_comment_only_options_retirement(self.rows, bad_empty, set())

                # 4. Write receipt added
                with self.assertRaisesRegex(ValueError, '不得写入回执'):
                    verify_comment_only_options_retirement(
                        self.rows, self.rows, {rule_key(rid, 'options')}
                    )

                # 5. Rule removed (no longer active)
                missing = {k: dict(v) for k, v in self.rows.items() if k != rid}
                with self.assertRaisesRegex(ValueError, '存在且活跃'):
                    verify_comment_only_options_retirement(missing, self.rows, set())
