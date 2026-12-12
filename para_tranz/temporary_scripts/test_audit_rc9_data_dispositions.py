"""Old-key reconciliation rejects invented, duplicated, or stale write receipts."""

import unittest

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    COMMENT_ONLY_UNLOADED_OPTIONS,
    COMMENTED_SCRIPT_TRANSLATIONS,
    EXTENDED,
    LIAR_POINT_CALLER,
    LIAR_POINT_IDS,
    LIAR_POINT_TRIGGER,
    RELOCATED,
    VOLTURN_SHRINE_CONTROLS,
    VOLTURN_SHRINE_POST_LPP_RULE,
    VOLTURN_SHRINE_STOCK_OPTION,
    VOLTURN_SHRINE_ZH_OPTION,
    YARIBAY_FOLLOWUP_NAG_CONTROLS,
    YARIBAY_FOLLOWUP_RETIRED_RULE,
    YARIBAY_FOLLOWUP_SHARED_EXITS,
    YARIBAY_FOLLOWUP_SUCCESSOR_RULE,
    Closure,
    Resolution,
    known_closures,
    reconcile,
    rule_key,
    verify_caden_retirement,
    verify_comment_only_options_retirement,
    verify_commented_script_translations,
    verify_officer_retired_publishers,
    verify_retired_liar_points,
    verify_rule_receipts,
    verify_stonewall_retirement,
    verify_volturn_shrine_options,
    verify_yaribay_followup_not_done_retirement,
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


class RetiredLiarPointsTest(unittest.TestCase):
    def test_only_retire_disabled_dispatch_and_two_commented_bodies(self) -> None:
        keys = [rule_key(rid, 'text') for rid in LIAR_POINT_IDS]
        old = {
            k: Candidate(*k, 'missing_key', src, '旧译', None)
            for k, src in zip(keys, ('First', 'Macario? Hyder?'), strict=True)
        }
        raw = (
            'id,trigger,text\n'
            f'#{LIAR_POINT_IDS[0]},{LIAR_POINT_TRIGGER},First\n'
            f'#{LIAR_POINT_IDS[1]},{LIAR_POINT_TRIGGER},Macario? Caden?\n'
        )
        caller = dict(
            trigger='DialogOptionSelected',
            conditions='$option == sdPunEx_sdComOptSubmitLie',
            script=f'#FireBest {LIAR_POINT_TRIGGER}',
        )
        active = {LIAR_POINT_CALLER: caller}
        verify_retired_liar_points(old, raw, active, set())
        for key in keys:
            self.assertEqual(
                known_closures()[key], Closure('not_loaded', 'missing_key')
            )
            with self.assertRaises(ValueError):
                verify_retired_liar_points(old, raw, active, {key})
        for drift in (
            raw.replace('#', '', 1),
            raw.replace('Caden', 'Hyder'),
            raw + raw,
        ):
            with self.assertRaises(ValueError):
                verify_retired_liar_points(old, drift, active, set())
        for drift_row in (
            dict(script=f'FireBest {LIAR_POINT_TRIGGER}'),
            dict(trigger=LIAR_POINT_TRIGGER),
            dict(text='venal farce'),
            dict(conditions='$player.liedToSDpunEx'),
        ):
            with self.assertRaises(ValueError):
                verify_retired_liar_points(
                    old, raw, active | {'other': drift_row}, set()
                )
        with self.assertRaises(ValueError):
            verify_retired_liar_points(
                old, raw, {LIAR_POINT_CALLER: caller | {'script': ''}}, set()
            )


class CommentedScriptTranslationsTest(unittest.TestCase):
    def test_only_comment_changes_without_receipts_are_retired(self) -> None:
        inventory, rows = {}, {}
        closures = known_closures()
        status = 'review_rule_action_or_markup'
        for rid, (src, zh) in COMMENTED_SCRIPT_TRANSLATIONS.items():
            key = rule_key(rid, 'script')
            inventory[key] = Candidate(*key, status, src, zh, src)
            rows[rid] = dict(id=rid, trigger='Trigger', conditions='', script=src)
            self.assertEqual(closures[key], Closure('not_loaded', status))
        verify_commented_script_translations(inventory, rows, rows, set())
        for rid, (src, zh) in COMMENTED_SCRIPT_TRANSLATIONS.items():
            key = rule_key(rid, 'script')
            for drift in (src.replace('#', '', 1), zh, '', src + '\nFireAll Other'):
                changed = rows | {rid: rows[rid] | {'script': drift}}
                with self.subTest(rid=rid, drift=drift), self.assertRaises(ValueError):
                    verify_commented_script_translations(
                        inventory, rows, changed, set()
                    )
                with self.assertRaises(ValueError):
                    verify_commented_script_translations(
                        inventory, changed, changed, set()
                    )
            with self.assertRaises(ValueError):
                verify_commented_script_translations(inventory, rows, rows, {key})
            bad = Candidate(*key, status, src, zh.replace('#', '', 1), src)
            with self.assertRaises(ValueError):
                verify_commented_script_translations(
                    inventory | {key: bad}, rows, rows, set()
                )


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


class YaribayFollowupNotDoneRetirementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stock = {
            YARIBAY_FOLLOWUP_SUCCESSOR_RULE: dict(YARIBAY_FOLLOWUP_NAG_CONTROLS)
            | {'text': 'Stock nag text', 'options': ''},
            'HorusGreetingDefault': {
                'id': 'HorusGreetingDefault',
                'trigger': 'PickGreeting',
                'conditions': '$id == horus_yaribay score:1000\nFireBest SetPLtitle',
                'script': (
                    '$contact_printedFirstReturnGreeting = true 0\n'
                    'ShowPersonVisual\n'
                    'FireAll PopulateOptions'
                ),
                'text': 'Stock greeting',
                'options': '',
                'notes': '',
            },
        }
        self.overlay = {
            YARIBAY_FOLLOWUP_SUCCESSOR_RULE: dict(
                self.stock[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]
            ),
            'HorusGreetingDefault': dict(self.stock['HorusGreetingDefault']),
        }
        for rid, spec in YARIBAY_FOLLOWUP_SHARED_EXITS.items():
            base = {
                'id': spec['id'],
                'trigger': spec['trigger'],
                'conditions': spec['conditions'],
                'script': spec['script'],
                'text': spec['text'],
                'notes': spec['notes'],
            }
            self.stock[rid] = base | {'options': spec['stock_options']}
            self.overlay[rid] = base | {'options': spec['overlay_options']}
        self.receipts = {
            rule_key('convOptionLeave', 'options'),
            rule_key('convOptionLeavePolite', 'options'),
        }
        self.retired_key = rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'options')
        self.nag_opt_key = rule_key(YARIBAY_FOLLOWUP_SUCCESSOR_RULE, 'options')

    def test_closure_registered_and_allows_unrelated_active_edits(self) -> None:
        closures = known_closures()
        self.assertEqual(
            closures[self.retired_key], Closure('not_loaded', 'missing_key')
        )
        self.assertNotIn(self.retired_key, RELOCATED)
        self.assertNotIn(self.nag_opt_key, closures)
        verify_yaribay_followup_not_done_retirement(
            self.stock, self.overlay, self.receipts, closures=closures
        )

        # Unrelated active rule edits (e.g. HorusGreetingDefault$text or future
        # receipted #9805 HorusPostGAATGnoDealNag$text) must not be over-frozen.
        localized_unrelated = {k: dict(v) for k, v in self.overlay.items()}
        localized_unrelated['HorusGreetingDefault']['text'] = 'Localized greeting'
        localized_unrelated[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['text'] = (
            'Localized nag text'
        )
        verify_yaribay_followup_not_done_retirement(
            self.stock,
            localized_unrelated,
            self.receipts | {rule_key(YARIBAY_FOLLOWUP_SUCCESSOR_RULE, 'text')},
            closures=closures,
        )

        # Reconcile resolves #9806 to not_loaded and leaves #9805 pending.
        nag_text_old = rule_key(YARIBAY_FOLLOWUP_RETIRED_RULE, 'text')
        inv = {
            self.retired_key: Candidate(
                *self.retired_key,
                'missing_key',
                'cutCommLink:Cut the comm link',
                'cutCommLink:切断通讯链接',
                None,
            ),
            nag_text_old: Candidate(
                *nag_text_old,
                'missing_key',
                'Old nag text',
                '旧提醒',
                None,
            ),
            rule_key('convOptionLeave', 'options'): Candidate(
                *rule_key('convOptionLeave', 'options'),
                'review_rule_action_or_markup',
                '100:cutCommLink:Cut the comm link',
                '100:cutCommLink:切断通讯链接',
                '100:cutCommLink:Cut the comm link',
            ),
            rule_key('convOptionLeavePolite', 'options'): Candidate(
                *rule_key('convOptionLeavePolite', 'options'),
                'review_rule_action_or_markup',
                '100:cutCommLinkPolite:Cut the comm link',
                '100:cutCommLinkPolite:切断通讯链接',
                '100:cutCommLinkPolite:Cut the comm link',
            ),
        }
        res = reconcile(
            inv,
            self.receipts,
            {},
            {self.retired_key: closures[self.retired_key]},
        )
        self.assertEqual(res[self.retired_key], Resolution('not_loaded'))
        self.assertEqual(res[nag_text_old], Resolution('pending'))

    def test_rejects_invented_receipts_and_old_rule_regression(self) -> None:
        with self.assertRaisesRegex(ValueError, '不得写入回执'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, self.overlay, self.receipts | {self.retired_key}
            )
        with self.assertRaisesRegex(ValueError, '必须保持空新格且无回执'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, self.overlay, self.receipts | {self.nag_opt_key}
            )
        for bad_target in ('stock', 'overlay'):
            with self.subTest(bad_target=bad_target):
                s = {k: dict(v) for k, v in self.stock.items()}
                o = {k: dict(v) for k, v in self.overlay.items()}
                target = s if bad_target == 'stock' else o
                target[YARIBAY_FOLLOWUP_RETIRED_RULE] = {
                    'id': YARIBAY_FOLLOWUP_RETIRED_RULE,
                    'trigger': 'PickGreeting',
                    'conditions': '$id == horus_yaribay',
                    'script': 'ShowPersonVisual',
                    'text': 'restored',
                    'options': 'cutCommLink:Cut the comm link',
                    'notes': '',
                }
                with self.assertRaisesRegex(ValueError, '旧 Yaribay 规则仍加载'):
                    verify_yaribay_followup_not_done_retirement(s, o, self.receipts)

        active_ref = {k: dict(v) for k, v in self.overlay.items()}
        active_ref['HorusGreetingDefault']['script'] += (
            '\nFireBest yaribayfollowupnotdone'
        )
        with self.assertRaisesRegex(ValueError, '引用已停用旧规则'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, active_ref, self.receipts
            )

    def test_rejects_nag_local_exit_or_control_drift(self) -> None:
        bad_opt = {k: dict(v) for k, v in self.overlay.items()}
        bad_opt[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['options'] = 'cutCommLink:切断通讯链接'
        with self.assertRaisesRegex(ValueError, '不得生出局部退出'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, bad_opt, self.receipts
            )

        bad_cond = {k: dict(v) for k, v in self.overlay.items()}
        bad_cond[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['conditions'] = '$id == horus_yaribay'
        with self.assertRaisesRegex(ValueError, '控制字段偏离'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, bad_cond, self.receipts
            )

        bad_script = {k: dict(v) for k, v in self.overlay.items()}
        bad_script[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['script'] = ''
        with self.assertRaisesRegex(ValueError, '控制字段偏离'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, bad_script, self.receipts
            )

        bad_unreceipted_text = {k: dict(v) for k, v in self.overlay.items()}
        bad_unreceipted_text[YARIBAY_FOLLOWUP_SUCCESSOR_RULE]['text'] = '未回执改字'
        with self.assertRaisesRegex(ValueError, '未持回执的改动'):
            verify_yaribay_followup_not_done_retirement(
                self.stock, bad_unreceipted_text, self.receipts
            )

    def test_rejects_generic_leave_drift_or_missing_receipt(self) -> None:
        for rid in YARIBAY_FOLLOWUP_SHARED_EXITS:
            with self.subTest(rid=rid):
                missing_receipt = self.receipts - {rule_key(rid, 'options')}
                with self.assertRaisesRegex(ValueError, '缺少回执'):
                    verify_yaribay_followup_not_done_retirement(
                        self.stock, self.overlay, missing_receipt
                    )

                bad_label = {k: dict(v) for k, v in self.overlay.items()}
                bad_label[rid]['options'] = bad_label[rid]['options'].replace(
                    '切断通讯链接', '离开'
                )
                with self.assertRaisesRegex(ValueError, '译文或选项结构偏离预期'):
                    verify_yaribay_followup_not_done_retirement(
                        self.stock, bad_label, self.receipts
                    )

                bad_ctrl = {k: dict(v) for k, v in self.overlay.items()}
                bad_ctrl[rid]['script'] = ''
                with self.assertRaisesRegex(ValueError, '发生漂移'):
                    verify_yaribay_followup_not_done_retirement(
                        self.stock, bad_ctrl, self.receipts
                    )


class ReynardJoinNoRelocationTest(unittest.TestCase):
    def test_reconcile_resolves_reynard_join_no_option_relocations(self) -> None:
        old_no = rule_key('plReynardHannanJoinSelNo', 'options')
        old_dev = rule_key('plReynardHannanJoinSelNoDev', 'options')
        new_no_more = rule_key('plReynardHannanJoinSelNoMore', 'options')
        new_no_more_dev = rule_key('plReynardHannanJoinSelNoMoreDEV', 'options')
        self.assertEqual(RELOCATED[old_no], (new_no_more,))
        self.assertEqual(RELOCATED[old_dev], (new_no_more_dev,))

        inventory = {
            old_no: Candidate(
                'csv',
                'data/campaign/rules.csv',
                old_no[2],
                'changed_source',
                'cutCommLinkNoText2:Slam the comms off\n'
                'cutCommLinkNoText:Cut the comm link',
                'cutCommLinkNoText2:猛然切断通讯\ncutCommLinkNoText:切断通讯链接',
                'rh_joinLeagueNoMore:Continue',
            ),
            old_dev: Candidate(
                'csv',
                'data/campaign/rules.csv',
                old_dev[2],
                'missing_key',
                'devReynardUseBrainWave:'
                'DEV Use mind powers to make him let you into the League\n'
                'cutCommLinkNoText2:Slam the comms off\n'
                'cutCommLinkNoText:Cut the comm link',
                'devReynardUseBrainWave:DEV 使用灵能操纵他允许你加入联盟\n'
                'cutCommLinkNoText2:猛然切断通讯\ncutCommLinkNoText:切断通讯链接',
                None,
            ),
        }
        subset_relocated = {
            old_no: RELOCATED[old_no],
            old_dev: RELOCATED[old_dev],
        }
        res = reconcile(inventory, {new_no_more, new_no_more_dev}, subset_relocated, {})
        self.assertEqual(res[old_no], Resolution('verified_write', new_no_more))
        self.assertEqual(res[old_dev], Resolution('verified_write', new_no_more_dev))

        with self.assertRaisesRegex(ValueError, '重复写入'):
            reconcile(
                inventory, {old_no, new_no_more, new_no_more_dev}, subset_relocated, {}
            )


class Mk1InterruptExtendedTest(unittest.TestCase):
    def test_reconcile_attaches_interrupt_d_options_without_double_count(self) -> None:
        c_opt = rule_key('gaDHO_mk1explore8interruptC', 'options')
        d_opt = rule_key('gaDHO_mk1explore8interruptD', 'options')
        self.assertEqual(EXTENDED[c_opt], (d_opt,))

        inventory = {
            c_opt: Candidate(
                'csv',
                'data/campaign/rules.csv',
                c_opt[2],
                'review_rule_action_or_markup',
                'gaDHO_mk1continue8interruptOutB:Continue',
                'gaDHO_mk1continue8interruptOutB:继续',
                'gaDHO_mk1continue8interruptOutB:Continue',
            )
        }
        res = reconcile(inventory, {c_opt, d_opt}, {}, {}, {c_opt: EXTENDED[c_opt]})
        self.assertEqual(res[c_opt], Resolution('verified_write', c_opt, (d_opt,)))
        with self.assertRaisesRegex(ValueError, '缺少原键回执'):
            reconcile(inventory, {d_opt}, {}, {}, {c_opt: EXTENDED[c_opt]})
