"""Old-key reconciliation rejects invented, duplicated, or stale write receipts."""

import unittest

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    Closure,
    Resolution,
    reconcile,
    rule_key,
    verify_caden_retirement,
    verify_officer_retired_publishers,
    verify_rule_receipts,
    verify_stonewall_retirement,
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
