"""Regression checks for the RC9 review-only handoff."""

import unittest
from collections import Counter

from para_tranz.temporary_scripts import audit_rc9_rule_handoff as handoff
from para_tranz.temporary_scripts import rc9_dialogue_review as dialogue
from para_tranz.temporary_scripts.export_rc9_rule_draft import (
    DISPLAY_RECHECK,
    RECHECK,
    REVISIONS,
    ExportRejected,
    verify_display_review,
    verify_league_routes,
)


class HandoffTest(unittest.TestCase):
    def setUp(self) -> None:
        self.stock: handoff.Rows = {}
        self.buckets: dict[str, set[str]] = {}
        for suffix, route, targets in handoff.MISSING.values():
            field = suffix.split('$')[1]
            for rid in targets:
                self.stock.setdefault(rid, {})[field] = 'RC9'
                self.buckets.setdefault(route, set()).add(f'rules.csv#{rid}${field}')

    def test_missing_targets_are_deduplicated_by_field(self) -> None:
        self.assertEqual(len(handoff.MISSING), 48)
        routes = handoff.check_routes(self.stock, self.buckets)
        self.assertEqual(
            Counter(routes.values()),
            dict(draft=39, receipt=4, nav=3, dev=3, excluded=2),
        )
        self.assertEqual(routes['rules.csv#HyderGreetDefaultHostile$options'], 'nav')
        self.assertEqual(routes['rules.csv#HyderGreetDefaultHostile$text'], 'draft')
        for index in (10343, 11648, 11650):
            self.assertEqual(handoff.MISSING[index][1], 'nav')

    def test_double_count_and_missing_split_rejected(self) -> None:
        for route, key in [
            ('receipt', 'rules.csv#ReynardLeavePLconfirmSelA$options'),
            ('recheck', 'rules.csv#ImoinuGreetDefaultNice$text'),
            ('draft', 'rules.csv#DEVhorusSetUnhidden$text'),
        ]:
            with self.subTest(key=key), self.assertRaises(ExportRejected):
                handoff.check_routes(
                    self.stock,
                    self.buckets | {route: self.buckets.get(route, set()) | {key}},
                )
        self.buckets['draft'].remove('rules.csv#SiyavongGreetingFirst$text')
        with self.assertRaisesRegex(ExportRejected, '5605'):
            handoff.check_routes(self.stock, self.buckets)

    def test_reactivated_or_empty_target_rejected(self) -> None:
        for rid in ('lppVolturnShrineOptionPostLPP', 'lppVolturnShrineOptionAgain'):
            with self.subTest(rid=rid), self.assertRaisesRegex(ExportRejected, '1738'):
                handoff.check_routes(
                    self.stock | {rid: {'options': '\n\n'}}, self.buckets
                )

    def test_script_holds_are_exact_and_disjoint(self) -> None:
        same = {
            i: f'rules.csv#{rid}$script'
            for group in handoff.SCRIPT_HOLDS.values()
            for i, rid in group.items()
        }
        self.assertEqual(len(same), 28)
        self.assertTrue(same.keys().isdisjoint(RECHECK | REVISIONS))
        reasons = handoff.check_script_holds(
            same | {8987: 'rules.csv#LOCRLoffloadToPathMarket$text'}
        )
        self.assertEqual(reasons['Elek 金额无落点'], [13107, 13110, 13134])
        self.assertIn(8761, reasons['停用、开发或仅见注释入口'])
        for bad in (
            same | {13107: same[13110], 13110: same[13107]},
            same | {2695: 'rules.csv#lkeMazBarAgentRespSiyavong4$script'},
            {i: key for i, key in same.items() if i != 8761},
        ):
            with self.assertRaisesRegex(ExportRejected, '脚本留审范围'):
                handoff.check_script_holds(bad)

    def test_menu_and_control_holds(self) -> None:
        stock = {
            s.split('$')[0]: {s.split('$')[1]: '\n\n' if i == 9017 else ''}
            for i, s in handoff.EMPTY.items()
        }
        pitch = (
            'FireAll ASEBscholarshipCredCheck\n'
            'Highlight "100,000" "$player.creditsStrC"'
        )
        stock.update(
            {
                'RHannanMessageHubDEV': dict(conditions='$global.isDevMode'),
                'bqfsAskForSuppliesOptionDEV': dict(conditions='$global.isDevMode'),
                'sdOpenDevOptions': dict(
                    conditions='$global.isDevMode', options='180:sd_openDevOptions1:dev'
                ),
                'sdOpenDevOptions1': dict(
                    conditions='$option == sd_openDevOptions1',
                    script='FireAll SDdevOptionHub',
                ),
                'sdDevOptionHubC': dict(trigger='SDdevOptionHub'),
                'asebScholarshipPitch': dict(
                    script='$gotFirstScholarshipPitch = true\n' + pitch
                ),
                'asebScholarshipPitchAgainSel': dict(script=pitch),
                'imoinuUmbraOfferHelp': dict(
                    script='FireAll ImoinuOfferAcknowledge\n'
                    'FireAll ImoinuKatoOfferCheck'
                ),
                'sdtuHyderTalk1DServeHeg': dict(
                    conditions='$option == sdtu_hyderTalk1ServeHeg'
                ),
            }
        )
        for row in stock.values():
            row.setdefault('options', '')
            row.setdefault('script', '')
        handoff.check_controls(stock)
        for rid, change in [
            ('locrlfOfferTextBar2', dict(options='a:Back')),
            ('sdOpenDevOptions', dict(conditions='')),
            ('asebScholarshipPitchAgainSel', dict(script=pitch + ' credits')),
            ('sdDevOptionHubC', dict(options='sdtu_hyderTalk1ServeHeg:Go')),
        ]:
            with self.subTest(rid=rid), self.assertRaises(ExportRejected):
                handoff.check_controls(stock | {rid: stock[rid] | change})

    def test_league_option_and_speech_are_not_interchangeable(self) -> None:
        action = 'bffi_mpBuyerHub3OptDemarch'
        member = dict(
            trigger='BFFImpBuyerHub3Opts',
            conditions='!$madeArgDemarch\n$player.isLeagueMember',
            options=action + ':"Surely my status as a fellow demarchon '
            'of the League means something."',
        )
        rows = {
            'BFFImpBuyerHub3OptB': member,
            'BFFImpBuyerHub3OptBv2': member
            | dict(
                conditions='!$madeArgDemarch\n!$player.isLeagueMember\n'
                '$player.numColonies > 0',
                options=action + ':Colony',
            ),
            'BFFImpBuyerHub3OptDemarch': dict(
                trigger='DialogOptionSelected',
                conditions='$option == ' + action,
                script='FireAll BFFImpBuyerHub3Opts',
            ),
            'cmsn_meetsCriteria': dict(
                trigger='DialogOptionSelected',
                conditions='$option == cmsn_askCommission\n'
                'Commission playerMeetsCriteria',
                script='FireBest CMSNTextSuitedPart1',
            ),
            'CMSNTextSuitedPart1_persean': dict(
                trigger='CMSNTextSuitedPart1',
                conditions='$faction.id == persean',
                script='',
                text='"A"\n\n"B"\n\n"C"',
            ),
        }
        verify_league_routes(rows)
        for rid, change in [
            ('BFFImpBuyerHub3OptB', dict(options=action + ':Colony')),
            ('BFFImpBuyerHub3OptBv2', dict(conditions=member['conditions'])),
            ('CMSNTextSuitedPart1_persean', dict(text='"A\n\nB\n\nC"')),
            ('CMSNTextSuitedPart1_persean', dict(text='"A"\n\n"[B]"\n\n"C"')),
        ]:
            with self.subTest(rid=rid), self.assertRaises(ExportRejected):
                verify_league_routes(rows | {rid: rows[rid] | change})

    def test_display_evidence(self) -> None:
        self.assertEqual(len(DISPLAY_RECHECK), 13)
        self.assertTrue(DISPLAY_RECHECK.items() <= RECHECK.items())
        self.assertTrue(DISPLAY_RECHECK.keys().isdisjoint(REVISIONS))
        for index, source, old, row, change in [
            (
                5193,
                '$ranks eyes widen',
                '$rank',
                dict(
                    trigger='DialogOptionSelected',
                    conditions='$option == gaKA_patrolRefuse',
                ),
                dict(conditions=''),
            ),
            (
                1073,
                '[TARGET FRIENDLY]\nOR\nB',
                'A\nOR\nB',
                dict(
                    trigger='OpenCommLink',
                    conditions='$faction.id == remnant score:1000\n'
                    '$faction.friendlyToPlayer',
                ),
                dict(trigger='Other'),
            ),
            (
                8712,
                '$bcb_dist $bcb_reward $bcb_days',
                '[x]',
                dict(
                    trigger='CBRemnantStationOfferDesc',
                    conditions='$personFaction.id == hegemony',
                    script='Highlight $bcb_dist $bcb_reward $bcb_days',
                ),
                dict(script='Highlight $bcb_reward'),
            ),
            (
                9421,
                '[' * 6,
                '[' * 5,
                dict(
                    trigger='OpenCommLink',
                    conditions='$entity.fwt_aggressive\n$entity.fwt_payment > 0',
                    script='Highlight $entity.fwt_payment',
                ),
                dict(script='Highlight $fwt_payment'),
            ),
        ]:
            verify_display_review(index, source, old, row)
            with self.subTest(index=index), self.assertRaises(ExportRejected):
                verify_display_review(index, source, old, row | change)

    def test_recheck_requires_exact_scope_and_context(self) -> None:
        prefix = '版本：0.98.5a-RC9 词条格式：v2\n文件：rules.csv\n行：00042\n'
        notes = {
            'rules.csv#' + suffix: prefix + hint for suffix, _, hint in RECHECK.values()
        }
        notes.update(
            {
                'rules.csv#' + suffix: prefix + hint
                for suffix, hint in handoff.REVIEW_NOTES.values()
                if suffix.endswith('$text')
            }
        )
        self.assertEqual(len(notes), 404)
        rows = {key[10:].split('$')[0]: 42 for key in notes}
        handoff.check_recheck(notes, rows)
        key = 'rules.csv#gaDHOhook3$script'
        for bad in [
            notes | {key: 'missing hint'},
            notes | {key: notes[key].replace('00042', '00043')},
            notes | {key: notes[key].replace('rules.csv', 'other.csv')},
            notes | {'rules.csv#LOCRMaskPayment$text': 'held'},
            {k: v for k, v in notes.items() if k != key},
        ]:
            with self.assertRaises(ExportRejected):
                handoff.check_recheck(bad, rows)

    def test_dialogue_review_scope(self) -> None:
        self.assertEqual(len(dialogue.SPECS), 89)
        self.assertTrue(dialogue.SPECS.items() <= RECHECK.items())
        self.assertEqual(
            sum(k.endswith('$script') for k, _, _ in dialogue.SPECS.values()), 11
        )
        self.assertEqual(set(dialogue.NILE_SCRIPTS) - dialogue.SPECS.keys(), {2695})
        self.assertIn(2695, RECHECK)
        for i, script in dialogue.PAIRS.items():
            suffix = RECHECK[i][0].removesuffix('$script')
            self.assertEqual(RECHECK[i + 1][0], suffix + '$text')
            row = dict(script=script, text=RECHECK[i + 1][1])
            dialogue.verify_evidence(i, row, '')
            for change in [dict(script=script.rsplit(' ', 1)[0]), dict(text='')]:
                with self.subTest(index=i), self.assertRaises(ExportRejected):
                    dialogue.verify_evidence(i, row | change, '')
        for i in (
            1392,
            3163,
            4645,
            5038,
            7364,
            8761,
            8762,
            8987,
            9048,
            9840,
            11155,
            11160,
            11346,
            12789,
            13107,
        ):
            self.assertNotIn(i, RECHECK)

    def test_dialogue_evidence(self) -> None:
        tooltip = (
            'SetTooltip lcDealConfirm "' + dialogue.CHURCH + '"\n'
            'SetTooltipHighlights lcDealConfirm "Knights of Ludd" "Luddic '
            'Majority" "Luddic Majority"\n'
            'SetTooltipHighlightColors lcDealConfirm  luddic_church\n'
            'AddTextSmall "Removes benefits of Luddic Majority on your '
            'colonies" highlight'
        )
        for i, source, old, script, bad in [
            (
                1580,
                '',
                '，10 单位',
                'SetTextHighlights 10',
                dict(script='SetTextHighlights 100'),
            ),
            (
                3781,
                '',
                ' 10000 星币',
                'SetTextHighlights 10,000',
                dict(script='SetTextHighlights 10000'),
            ),
            (
                5373,
                '"$PlayerSirOrMadam.',
                '"$playerSirOrMadam。',
                '',
                dict(text='"$playerSirOrMadam.'),
            ),
            (11541, '$post\nOR\n$post', '$Post\nOR\n$Post', '', dict(text='$post')),
            (
                2558,
                '',
                'AddTextSmall "获得了突袭 Nile Virens 藏身处的方案" highlight',
                dialogue.NILE,
                dict(script=dialogue.NILE + '\n' + dialogue.NILE),
            ),
            (11823, '', '将失去 卢德信众', tooltip, dict(options='other:Confirm')),
            (
                11853,
                '',
                '将失去 卢德信众',
                '$player.wasOfferedChurchImmigrationDeal = true\n' + tooltip,
                dict(script=tooltip),
            ),
        ]:
            row = dict(script=script, text=source, options='lcDealConfirm:Confirm')
            dialogue.verify_evidence(i, row, old)
            with self.subTest(index=i), self.assertRaises(ExportRejected):
                dialogue.verify_evidence(i, row | bad, old)
