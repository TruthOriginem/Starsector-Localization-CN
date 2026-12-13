"""The offline RC8 bridge must neither seed from drafts nor publish partial pairs."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.jar_loader import v3_sites
from para_tranz.temporary_scripts.rc8_cutover import site_pairs as sp


class SitePairTest(unittest.TestCase):
    def test_second_scan_failure_leaves_no_partial_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'input'
            source.mkdir()
            output = root / 'output'
            with (
                patch.object(sp, '_bootstrap', return_value={}),
                patch.object(sp, '_rescan', side_effect=ValueError('bad scan')),
                self.assertRaisesRegex(ValueError, 'bad scan'),
            ):
                sp.replay(
                    source,
                    output,
                    str(source),
                    shadow=source,
                    api_report=source / 'a',
                    obf_report=source / 'b',
                )
            self.assertEqual(list(root.iterdir()), [source])
            with self.assertRaisesRegex(ValueError, 'Rescan takes only'):
                sp.replay(source, output, str(source), pairs=source, shadow=source)

    def test_no_partial_snapshot_for_multiple_sites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            anchor = v3_sites.Anchor((), (176,), ('176:0:false',))
            loads = tuple(
                v3_sites.Load(('A', name, '()Ljava/lang/String;'), 0, 'text', anchor)
                for name in ('show', 'other')
            )
            with self.assertRaisesRegex(ValueError, 'single-site bridge'):
                sp._round_trip(
                    root, sp.API, {sp.API + '#000001': v3_sites.Result('unique', loads)}
                )
            self.assertEqual(list(root.iterdir()), [])

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_SITE_PAIRS') == '1',
        'requires sealed RC8 inputs and TargetSiteEvidence',
    )
    def test_offline_pairs_without_legacy_and_with_translated_negative(self):
        shadow, patched, api, obf = (
            Path(os.environ['RC8_' + name])
            for name in ('SHADOW', 'PATCHED', 'API_REPORT', 'OBF_REPORT')
        )
        cp = os.environ['RC8_PROBE_CLASSPATH']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            output = root / 'first'
            first = sp.replay(
                patched, output, cp, shadow=shadow, api_report=api, obf_report=obf
            )
            pairs = output / 'mappings' / '0.98a-RC8' / 'windows'
            self.assertEqual(
                {p.name for p in pairs.iterdir()},
                {
                    jar + suffix
                    for jar in (sp.API, sp.OBF)
                    for suffix in ('.tiny', '.sites.json')
                },
            )
            with patch.object(sp, '_bootstrap', side_effect=AssertionError):
                again = sp.replay(patched, root / 'again', cp, pairs=pairs)
                negative = sp.replay(
                    shadow / 'result', root / 'negative', cp, pairs=pairs
                )
            self.assertEqual(first, again)
            self.assertFalse(
                first['releaseReady'] or first['writes'] or negative['writes']
            )
            for jar, scanned, unique, shape, same, unused, proofs in (
                (
                    sp.API,
                    13470,
                    6296,
                    757,
                    397,
                    18,
                    dict(
                        context=5936,
                        flow=36,
                        enum=19,
                        argument=18,
                        branch=56,
                        field=92,
                        stage=127,
                        event=12,
                    ),
                ),
                (
                    sp.OBF,
                    8789,
                    3804,
                    907,
                    295,
                    44,
                    dict(context=3674, flow=17, enum=111, argument=2),
                ),
            ):
                positive = first['jars'][jar]
                self.assertEqual(positive['uniqueBy'], proofs)
                self.assertEqual(positive['scanned'], scanned)
                self.assertEqual(positive['stageZeroChecked'], unique)
                self.assertEqual(
                    positive['counts'],
                    dict(
                        unique=unique,
                        ambiguous_shape=shape,
                        ambiguous_same_text=same,
                        no_consumer=unused,
                    ),
                )
                rejected = negative['jars'][jar]
                self.assertEqual(rejected['stageZeroChecked'], 0)
                for key, row in positive['entries'].items():
                    if row['status'] == 'unique':
                        self.assertEqual(
                            rejected['entries'][key]['status'], 'changed_source', key
                        )
            api_entries = first['jars'][sp.API]['entries']
            for n, index, proof in (
                ('000201', 171, 'argument'),
                ('000283', 219, 'field'),
                ('000315', 458, 'field'),
                ('000330', 659, 'field'),
                ('006965', 152, 'field'),
                ('007005', 232, 'field'),
                ('007369', 76, 'field'),
                ('000456', 158, 'branch'),
                ('000466', 209, 'branch'),
                ('005115', 16, 'branch'),
                ('005125', 67, 'branch'),
            ):
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}'],
                    dict(status='unique', ordinals=[index], proof=proof),
                )
            for n, index in (('000011', 84), ('000012', 92)):
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}'],
                    dict(status='unique', ordinals=[index], proof='enum'),
                )
            sites = sp.read_json(pairs / f'{sp.API}.sites.json')['entries']
            for stage, locations in (
                ('SLIPSTREAM_NAVIGATION', [(3518, 36), (3528, 74)]),
                ('HYPERFIELD_OPTIMIZATION', [(3519, 65), (3533, 134)]),
                (
                    'REVERSE_POLARITY',
                    [(3520, 88), (3521, 96), (3529, 102), (3530, 109)],
                ),
                (
                    'GENERATE_SLIPSURGE',
                    [(3522, 105), (3523, 113), (3531, 118), (3532, 125)],
                ),
            ):
                for number, index in locations:
                    number_key = f'{number:06}'
                    self.assertEqual(
                        sites[number_key]['sites'][0]['anchor']['eventStage'], stage
                    )
                    self.assertEqual(
                        api_entries[f'{sp.API}#{number_key}'],
                        dict(status='unique', ordinals=[index], proof='event'),
                    )
            # A multi-element highlight array is deliberately outside this proof.
            self.assertNotIn('eventStage', sites['003527']['sites'][0]['anchor'])
            for n, index, stage in (
                ('004328', 17, 'WAITING'),
                ('004333', 90, 'PAYING'),
                ('004546', 15, 'TALK_TO_YARIBAY'),
                ('004549', 44, 'TALK_TO_HEGEMON'),
                ('004787', 101, 'GO_TO_LOCATION'),
                ('004788', 111, 'ARRAY_THEN_ABYSS'),
                ('004789', 121, 'ABYSS_NO_ELEK'),
                ('004807', 91, 'ARRAY_THEN_ABYSS'),
                ('004808', 103, 'ABYSS_NO_ELEK'),
            ):
                self.assertEqual(sites[n]['sites'][0]['anchor']['missionStage'], stage)
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}'],
                    dict(status='unique', ordinals=[index], proof='stage'),
                )
            # Shared Yaribay body and nested gathering conditions lack stage proof.
            for n in ('004568', '005171', '005172'):
                self.assertNotIn('missionStage', sites[n]['sites'][0]['anchor'])
            for n in ('004810', '005171', '005172'):
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}']['status'], 'ambiguous_shape'
                )
            for n in ('004806', '004813', '004811', '004815', '004812', '004816'):
                expected = (
                    'GO_TO_LOCATION' if n in ('004806', '004813') else 'RETURN_TO_ELEK'
                )
                self.assertEqual(
                    sites[n]['sites'][0]['anchor']['missionStage'], expected
                )
                self.assertEqual(
                    api_entries[f'{sp.API}#{n}']['status'], 'ambiguous_same_text'
                )
            # Both AGGRO_DEFAULT options already differ by context.
            for n in ('000278', '000281'):
                self.assertEqual(
                    sites[n]['sites'][0]['anchor']['field'], 'field_000042'
                )
                self.assertEqual(api_entries[f'{sp.API}#{n}']['proof'], 'context')
            # OFFICERS_NONE and AI_CORES_NONE both hold "none" but are different fields.
            self.assertNotEqual(
                sites['000313']['sites'][0]['anchor']['field'],
                sites['000320']['sites'][0]['anchor']['field'],
            )
            self.assertEqual(api_entries[sp.API + '#006958']['ordinals'], [5])
            obf_entries = first['jars'][sp.OBF]['entries']
            self.assertEqual(
                obf_entries[sp.OBF + '#003881'],
                dict(status='unique', ordinals=[202], proof='enum'),
            )
            for n, index in ((6, 8), (7, 13), (8, 24), (4217, 60), (4887, 340)):
                self.assertEqual(obf_entries[f'{sp.OBF}#{n:06}']['ordinals'], [index])
