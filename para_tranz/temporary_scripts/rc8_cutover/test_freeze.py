"""A freeze candidate describes evidence; classification never grants permission."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from para_tranz.jar_loader.v3_snapshot import _Site
from para_tranz.temporary_scripts.rc8_cutover import freeze
from para_tranz.temporary_scripts.rc8_cutover.rehearse import API, OBF


class FreezeTest(unittest.TestCase):
    def test_precedence(self):
        for disposition, reasons, action in [
            ('ordinary', set(), 'inheritance_candidate'),
            ('ordinary', {'draft_changed'}, 'translation_review'),
            ('ordinary', {'unknown'}, 'use_review'),
            ('ordinary', {'return', 'competition'}, 'identity_review'),
            ('ordinary', {'identity', 'possible_control'}, 'control_review'),
            ('ordinary', {'held', 'identity'}, 'format_hold'),
            ('ordinary', {'quarantine', 'string_predicate'}, 'keep_original'),
            ('pending_locations', {'location'}, 'location_review'),
            ('asm', {'location'}, 'display_patch'),
            ('retired_use', set(), 'retire'),
            ('merged', set(), 'merged'),
        ]:
            with self.subTest(action=action):
                self.assertEqual(freeze.route(disposition, reasons), action)
        with self.assertRaises(ValueError):
            freeze.route('unknown', set())

    def test_same_ordinal_is_not_identity_and_sample_is_jar_local(self):
        def decision(jar, **change):
            key = jar + '#000450'
            site = _Site(key, 'A', 'm', '()V', 5, 'Title', '标题')
            data = dict(
                entries={
                    key: dict(flags=[], decision='strict_unique', strictProof='context')
                },
                windows={'entries': {}},
                review={'entries': {}},
                risk={'entries': {}, 'sample': []},
            )
            return freeze._decision(
                key,
                site,
                replace(site, **change),
                'ordinary',
                data,
                None,
                {},
                set(),
                None,
            )

        self.assertEqual(decision(API)['action'], 'inheritance_candidate')
        self.assertEqual(decision(OBF)['action'], 'translation_review')
        self.assertEqual(decision(API, draft='新标题')['action'], 'translation_review')
        for change in (
            dict(original='Body'),
            dict(method='n'),
            dict(descriptor='(I)V'),
            dict(owner='B'),
            dict(ordinal=8),
        ):
            self.assertEqual(decision(API, **change)['action'], 'identity_review')

    def test_wrong_or_partial_withdrawals(self):
        catalog = {f'{API}#{i:06}': i for i in range(1, 29)}
        removed = sorted(catalog)[:-1]
        survivor = max(catalog)
        report: dict = dict(
            previous_stages=dict.fromkeys(removed, 3),
            candidate_writes=1,
            original_writes=28,
            previous_holds=0,
            candidate_holds=27,
        )

        def check(value=28, keys=removed, groups=None):
            return freeze._withdrawals(
                API,
                catalog,
                {},
                {survivor: value},
                report,
                {'withdrawn': keys},
                groups or {},
            )

        self.assertEqual(check(), set(removed))
        with self.assertRaisesRegex(ValueError, 'Split review group'):
            check(groups={removed[0]: {'members': [removed[0], survivor]}})
        with self.assertRaisesRegex(ValueError, 'Quarantine drift'):
            check(value=1)
        with self.assertRaisesRegex(ValueError, 'Quarantine drift'):
            check(keys=removed[1:] + [survivor])
        report['previous_stages'][removed[0]] = True
        with self.assertRaisesRegex(ValueError, 'Quarantine drift'):
            check()

    def test_invalid_advisory_and_missing_origin(self):
        with self.assertRaisesRegex(ValueError, 'Bad advisory'):
            freeze._notes(
                {'advisoryNotes': {'window_tie': {'x': {'authorizeWrite': True}}}}
            )
        with self.assertRaisesRegex(ValueError, 'Lost or extra'):
            freeze._check_origins(API, {})

    def test_snapshot_is_exactly_stage_only_and_restorable(self):
        before = [dict(key='a', stage=3, translation='甲'), dict(key='b', stage=1)]
        after = [before[0] | {'stage': 0}, before[1]]

        def verify(rows, stage=3):
            freeze._snapshots(before, rows, {'a': stage}, {'a': None, 'b': None})

        verify(after)
        with self.assertRaisesRegex(ValueError, 'rollback stage'):
            verify(after, 1)
        for rows in (
            before,
            after[::-1],
            after[:1],
            [after[0], after[0]],
            [after[0] | {'stage': False}, after[1]],
            [after[0] | {'translation': '乙'}, after[1]],
            [after[0], after[1] | {'stage': 3}],
        ):
            with self.assertRaisesRegex(ValueError, 'Snapshot'):
                verify(rows)

    def test_substituted_competitor_aborts_before_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            src, out = root / 'inputs', root / 'output'
            (src / 'formal').mkdir(parents=True)
            bulk = src / 'report.json'
            bulk.write_bytes(
                freeze._encode({'competitors': [{'observed': '伪造', 'edges': []}]})
            )

            def replay(*args, **kwargs):
                self.assertEqual(kwargs['reference'], bulk)
                self.assertEqual(kwargs['risk_candidate'], src)
                self.assertEqual(kwargs['risk_stock'], src)
                self.assertEqual(len(kwargs['notes']), 11)
                raise ValueError('Bulk evidence drift')

            with (
                patch.object(freeze, 'read_json', side_effect=[[], {API: {}, OBF: {}}]),
                patch.object(freeze.review_packets, 'ledger', return_value={}),
                patch.object(freeze.site_bulk, 'replay', side_effect=replay),
                patch.object(freeze.rehearse, 'rehearse') as recovery,
                self.assertRaisesRegex(ValueError, 'Bulk evidence drift'),
            ):
                freeze.build(
                    shadow=src,
                    snapshot=src,
                    proof=src,
                    pre=src,
                    bulk=bulk,
                    patched=src,
                    pairs=src,
                    stock=src,
                    probe_classpath='cp',
                    formal=src / 'formal',
                    candidate=src,
                    output=out,
                )
            recovery.assert_not_called()
            self.assertEqual(list(root.iterdir()), [src])
