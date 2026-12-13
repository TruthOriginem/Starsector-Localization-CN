import unittest

from para_tranz.temporary_scripts import rc9_brace_review as braces
from para_tranz.temporary_scripts.export_rc9_new_rule_terms import ExportRejected
from para_tranz.temporary_scripts.export_rc9_rule_draft import (
    APOSTROPHE_BYTES,
    RECHECK,
    REVIEW_NOTES,
    REVISIONS,
    check_disjoint,
    check_elek_scope,
    check_followup_scope,
    coverage,
    coverage_note,
    coverage_sites,
    normalized_cell,
    verify_new_cell,
    verify_review,
    verify_review_note,
)
from para_tranz.utils.util import String


class TestRuleDraft(unittest.TestCase):
    def test_coverage_partition_and_exact_id(self) -> None:
        groups = [
            coverage_sites(g)
            for g in (
                coverage.DRAFT,
                coverage.REUSE,
                coverage.HOLD,
                coverage.EXCLUDE,
                coverage.DEV,
            )
        ]
        self.assertEqual([len(g) for g in groups], [558, 118, 18, 56, 176])
        self.assertEqual(len(set().union(*groups)), 926)
        self.assertIn(('SD7SyaribayDiscussStartGive2 ', 'text'), groups[0])
        self.assertNotIn(('SD7SyaribayDiscussStartGive2', 'text'), groups[0])
        self.assertIn(('BeginRetirementCheckA', 'script'), groups[2])
        self.assertIn(('gaDHO_mk1explore8interruptCalt', 'text'), groups[3])
        self.assertIn(('DEVretirementTest', 'text'), groups[4])
        with self.assertRaises(ExportRejected):
            coverage_sites({'options': ['x', 'x']})

    def test_followup_review_only(self) -> None:
        keys = {
            f'rules.csv#{rid}$script'
            for rid in (
                'tOffPatrolOpenCommNotFirstTime',
                'gaDataPirateConvBeforeGotData',
                'gaDataPirateConvAfterGotData',
            )
        }
        check_followup_scope(set(), keys)
        for key in keys:
            with self.assertRaises(ExportRejected):
                check_followup_scope(set(), keys - {key})
            with self.assertRaises(ExportRejected):
                check_followup_scope({key}, keys)
        for rid in ('gaDataGiveCoordsSel', 'plArmadaComms'):
            with self.assertRaises(ExportRejected):
                check_followup_scope(set(), keys | {f'rules.csv#{rid}$script'})

    def test_elek_merged_scope(self) -> None:
        from para_tranz.temporary_scripts.rc9_elek_comms import guards as elek

        approved = set(elek.EXPORT_KEYS)
        check_elek_scope(approved | {'rules.csv#unrelated$text'})
        for key in approved:
            with self.assertRaises(ExportRejected):
                check_elek_scope(approved - {key})
        for rid in elek.UNREACHABLE_RULE_IDS:
            for field in ('text', 'options', 'script'):
                with self.assertRaises(ExportRejected):
                    check_elek_scope(approved | {f'rules.csv#{rid}${field}'})
        self.assertTrue(
            set(elek.UNREACHABLE_RULE_IDS).isdisjoint(coverage.DRAFT['options'])
        )

    def test_coverage_source_and_route(self) -> None:
        row = dict(
            id='Example',
            trigger='Open',
            conditions='$x',
            notes='',
            text='$a.\nOR\n$b.name.',
            script='Highlight "word"',
        )
        verify_new_cell(row, row, 'text', '', None)
        note = coverage_note(row, 'text')
        for word in ('2 个', 'OR', '$a、$b.name。', '高亮'):
            self.assertIn(word, note)
        for bad in ({'conditions': '$dev'}, {'trigger': 'Other'}, {'text': '已有译文'}):
            with self.assertRaises(ExportRejected):
                verify_new_cell(row, row | bad, 'text', '', None)
        for changed in (
            {'script': 'Highlight 100'},
            {'conditions': '$global.isDevMode'},
        ):
            with self.assertRaises(ExportRejected):
                verify_new_cell(row | changed, row | changed, 'script', '', None)
        with self.assertRaises(ExportRejected):
            verify_new_cell(row, row, 'text', 'old', None)
        for rid, cmd in coverage.CONTROL_TO_DISPLAY.items():
            updated = row | dict(id=rid, script=cmd + '\nFireAll X')
            prior = dict(stage=5, original='FireAll X', translation='FireAll X')
            verify_new_cell(updated, updated, 'script', 'FireAll X', prior)
            for wrong in (
                None,
                prior | {'stage': 1},
                prior | {'translation': 'changed'},
            ):
                with self.assertRaises(ExportRejected):
                    verify_new_cell(updated, updated, 'script', 'FireAll X', wrong)

    def test_titles_only_allow_exact_display_assignments(self) -> None:
        for rid, (condition, script) in coverage.TITLE_ASSIGNMENTS.items():
            row = dict(
                id=rid, trigger=rid[:-1], conditions=condition, notes='', script=script
            )
            verify_new_cell(row, row, 'script', '', None)
            self.assertIn('称谓', coverage_note(row, 'script'))
            for change in (
                {'conditions': 'other'},
                {'trigger': 'other'},
                {'script': script[:-1] + '1'},
                {'script': script.lower()},
                {'id': 'Unknown'},
            ):
                bad = row | change
                with self.assertRaises(ExportRejected):
                    verify_new_cell(bad, bad, 'script', '', None)

    def test_withdrawn_text_is_review_only(self) -> None:
        from para_tranz.temporary_scripts.export_rc9_rule_draft import WITHDRAWN_TEXT
        from para_tranz.temporary_scripts.rc9_highlight_withdraw.guards import SPECS

        self.assertEqual(
            {s.index: s.key_str for s in SPECS},
            {i: 'rules.csv#' + value[0] for i, value in WITHDRAWN_TEXT.items()},
        )
        for index, value in WITHDRAWN_TEXT.items():
            self.assertEqual(RECHECK[index], value)
            self.assertNotIn(index, REVISIONS)

    def test_duplicate_receipt_and_nonempty_rejected(self) -> None:
        item = String(
            key='rules.csv#example$text',
            original='Sample',
            translation='',
            stage=0,
            context='版本：0.98.5a-RC9 词条格式：v2',
        )
        check_disjoint([item], set())
        with self.assertRaises(ExportRejected):
            check_disjoint([item, item], set())
        with self.assertRaises(ExportRejected):
            check_disjoint([item], {item.key})
        for branch in ('C$text', 'D$text', 'Calt$text', 'Calt$options'):
            item.key = 'rules.csv#gaDHO_mk1explore8interrupt' + branch
            with self.assertRaisesRegex(ExportRejected, 'Mk.I'):
                check_disjoint([item], set())
        item.key = 'rules.csv#example$text'
        item.translation = '已有内容'
        with self.assertRaises(ExportRejected):
            check_disjoint([item], set())

    def test_review_requires_pending_history_and_unmodified_target(self) -> None:
        for index, (suffix, target, note) in (REVISIONS | RECHECK).items():
            key = 'rules.csv#' + suffix
            changed = index in REVISIONS
            source = 'Previous wording' if changed else target
            prior = dict(
                key=key,
                original=source,
                translation='旧译',
                stage=5
                if index
                in (
                    740,
                    782,
                    783,
                    804,
                    808,
                    1073,
                    1529,
                    2606,
                    4841,
                    5572,
                    7717,
                    8060,
                    8083,
                    8476,
                    9089,
                    9098,
                    9225,
                    9226,
                )
                else 1,
            )
            row = dict(
                key=key,
                kind='csv',
                path='data/campaign/rules.csv',
                source=source,
                translation='旧译',
                target=target,
                resolution={'status': 'pending'},
                status='changed_source'
                if changed
                else 'review_rule_action_or_markup'
                if suffix.endswith(('$script', '$options'))
                else 'same_key_same_source_candidate',
            )
            if index in APOSTROPHE_BYTES:
                prior['original'] = row['target'] = row['source'] = (
                    target + "'" * APOSTROPHE_BYTES[index]
                )
                source = target = target + '\udc92' * APOSTROPHE_BYTES[index]
            args = prior, source, '旧译', target, target
            with self.subTest(index=index):
                self.assertEqual(verify_review(row, *args, index=index), (key, note))
                for bad in (
                    dict(status='missing_key'),
                    dict(
                        status='changed_source'
                        if not changed
                        else 'same_key_same_source_candidate'
                    ),
                    dict(target='drift'),
                    dict(translation='drift'),
                    dict(resolution={'status': 'verified_write'}),
                    dict(source='drift'),
                ):
                    with self.assertRaises(ExportRejected):
                        verify_review(row | bad, *args, index=index)

    def test_brace_scope_and_sibling_exclusions(self) -> None:
        specs = braces.review_specs()
        self.assertEqual(len(specs), 137)
        self.assertEqual(len({suffix for suffix, _, _ in specs.values()}), 137)
        self.assertEqual(sum(s.endswith('$text') for s, _, _ in specs.values()), 88)
        self.assertTrue(specs.items() <= RECHECK.items())
        self.assertTrue(specs.keys().isdisjoint(REVISIONS | REVIEW_NOTES))
        for i in (1393, 1400, 1405, 3163, 4646, 5038, 7364, 8762, 8987, 12790):
            self.assertNotIn(i, specs)
        for i in (
            1392,
            1404,
            4645,
            5037,
            7363,
            8761,
            8986,
            12789,
            2654,
            7766,
            8620,
            9015,
            9022,
            9122,
            9125,
            9382,
        ):
            self.assertNotIn(i, specs)
        self.assertIn(9382, RECHECK)
        for i, (rid, _, paired) in braces.SITES.items():
            if paired:
                self.assertEqual(specs[i - 1][0], rid + '$script')
        self.assertIn('gaTJPlanetContact3', specs[8060][2])

    def test_brace_markers_and_targets(self) -> None:
        script = braces.SITES[4837][1]
        row = dict(text='10, 1, hypershunt tap', script=script)
        for previous in ('{旧译}', '旧译}', '{旧译'):
            braces.verify_body(4837, previous, row, row)
        with self.assertRaises(ExportRejected):
            braces.verify_body(4837, '旧译', row, row)
        for change in (
            dict(text='{10}, 1, hypershunt tap'),
            dict(text='10, 1'),
            dict(text='10, hypershunt tap'),
            dict(script=script + ' 1'),
            dict(script=script + '\nHighlight 1'),
        ):
            with self.subTest(change=change), self.assertRaises(ExportRejected):
                braces.verify_body(4837, '{旧译}', row | change, row | change)
        deciv = dict(
            text='$rdsm_planetName $rdsm_systemName $rdsm_dist',
            script=braces.SITES[9126][1],
        )
        braces.verify_body(9126, '旧译}', deciv, deciv)
        with self.assertRaises(ExportRejected):
            braces.verify_body(9123, '旧译}', deciv, deciv)
        with self.assertRaises(ExportRejected):
            braces.verify_body(
                9126, '旧译}', deciv | {'text': deciv['text'] + ' $rdsm_reward'}, deciv
            )

    def test_transverse_jump_cross_rule_highlight(self) -> None:
        parent, line, _ = braces.SITES[8059]
        child = dict(
            trigger='gaTJ_planetContact4response',
            conditions='$player.ability:fracture_jump',
            script=line,
            text='',
        )
        rows = {
            parent: dict(script=line + '\nFireBest gaTJ_planetContact4response'),
            braces.RESPONSE: child,
        }
        braces.verify_response(rows)
        for k in child:
            with self.subTest(field=k), self.assertRaises(ExportRejected):
                braces.verify_response(rows | {braces.RESPONSE: child | {k: 'changed'}})
        with self.assertRaises(ExportRejected):
            braces.verify_response(rows | {parent: dict(script=line)})

    def test_cross_review_coverage(self) -> None:
        from para_tranz.temporary_scripts.rc9_rule_options_review20.manifest import (
            HELD_INDEXES,
        )

        self.assertEqual(
            {i for i, (k, _, _) in RECHECK.items() if k.endswith('$options')},
            HELD_INDEXES,
        )
        for index in (10121, 11487, 12284, 12287, 12792):
            rule = RECHECK[index][0].removesuffix('$script')
            self.assertEqual(RECHECK[index + 1][0], rule + '$text')
        reviews = RECHECK | REVISIONS | REVIEW_NOTES
        for index in (740, 804, 808, 1529, 6586, 8063, 8650, 8659, 11750):
            rid = RECHECK[index][0].removesuffix('$script')
            self.assertEqual(reviews[index + 1][0], rid + '$text')
        self.assertTrue(RECHECK.keys().isdisjoint(REVISIONS))

    def test_review_note_guards_and_boundaries(self) -> None:
        self.assertEqual(normalized_cell('\udc93sample\udc94'), '"sample"')
        self.assertEqual(len(REVIEW_NOTES), 98)
        self.assertEqual(len({suffix for suffix, _ in REVIEW_NOTES.values()}), 98)
        self.assertTrue(REVIEW_NOTES.keys().isdisjoint(REVISIONS | RECHECK))
        for index, (suffix, note) in REVIEW_NOTES.items():
            with self.subTest(index=index):
                rid, field = suffix.split('$')
                key = 'rules.csv#' + suffix
                changed = field != 'text'
                target = 'Revised' if changed else 'Same'
                previous = dict(
                    key=key,
                    original='Same',
                    translation='旧译',
                    stage=5 if index == 809 else 1,
                )
                row = dict(
                    key=key,
                    kind='csv',
                    path='data/campaign/rules.csv',
                    source='Same',
                    translation='旧译',
                    target=target,
                    status='changed_source'
                    if changed
                    else 'same_key_same_source_candidate',
                    resolution=dict(
                        status='pending', target=None, additional_targets=[]
                    ),
                )
                stock = {
                    'id': rid,
                    field: target,
                    'trigger': 'PickGreeting',
                    'conditions': '',
                }
                args = index, row, previous, {field: 'Same'}, {field: '旧译'}, stock
                self.assertEqual(verify_review_note(*args, stock), (key, note))
                with self.assertRaises(ExportRejected):
                    verify_review_note(
                        index,
                        row,
                        previous | {'stage': 1 if index == 809 else 5},
                        *args[3:],
                        stock,
                    )
                if index in (4937, 7466):
                    quoted = row | dict(source='Same"', target='Same"')
                    prior = previous | dict(original='Same"')
                    source = {field: 'Same\udc94'}
                    target_row = stock | source
                    params = index, quoted, prior, source, args[4]
                    self.assertEqual(
                        verify_review_note(*params, target_row, target_row), (key, note)
                    )
                    with self.assertRaises(ExportRejected):
                        verify_review_note(*params, stock, stock)
                for drift in (
                    {field: 'Changed'},
                    {'trigger': 'Other'},
                    {'conditions': '$global.isDevMode'},
                ):
                    with self.assertRaises(ExportRejected):
                        verify_review_note(*args, stock | drift)
                for drift in (
                    dict(translation='串改'),
                    dict(source='Other'),
                    dict(resolution=dict(status='verified_write')),
                ):
                    with self.assertRaises(ExportRejected):
                        verify_review_note(index, row | drift, *args[2:], stock)
