"""Offline ownership, highlight and whole-file import controls for the RC8 tutorials."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover import tutorial_review as tr


class TutorialReviewTest(unittest.TestCase):
    def test_legacy_steps_and_plugin_classes_are_disjoint(self):
        rows = {}
        for name, numbers in (tr._LEGACY | tr._PLUGINS).items():
            for n in numbers:
                owner = name + 'B' if name.endswith('/') else name
                if n == 4217:
                    owner += '$1'
                rows[tr._key(n)] = {'class': tr._ROOT + owner + '.class'}
        groups = tr._groups(rows)
        self.assertEqual(sum(map(len, groups.values())), 199)
        self.assertIn(tr._key(4217), groups['void'])
        for owner in ('oOOO/B', 'Void', 'voidHelper'):
            with (
                patch.dict(rows[tr._key(4217)], {'class': tr._ROOT + owner + '.class'}),
                self.assertRaisesRegex(ValueError, 'ownership'),
            ):
                tr._groups(rows)

    def test_tags_must_be_single_nonempty_exact_pairs(self):
        pair = '<highlight>甲</highlight>'
        self.assertEqual(
            tr._parts(4082, '前\n' + pair + '后', True), ('前\n', '甲', '后')
        )
        for bad in (
            pair * 2,
            pair.upper(),
            pair.replace('甲', ' '),
            pair[:-1],
            pair.replace('甲', pair),
            '</highlight>' + pair,
        ):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'interval'):
                tr._parts(4082, bad, True)

    def test_binding_position_and_literal_braces(self):
        row = dict(
            original='%s %s <highlight>%s</highlight>',
            translation='{%s} {%s} <highlight>{%s}</highlight>',
        )
        cases = tr._samples(4091, row)
        self.assertEqual(
            cases['4091:translation:distinct']['text'], '{Ctrl+M} {Alt+A} {Space}'
        )
        self.assertEqual(cases['4091:translation:unbound']['highlight'], '{null}')
        self.assertEqual(cases['4091:original:same']['highlight'], 'TAB')
        for bad in (
            '{%s} <highlight>{%s} {%s}</highlight>',
            row['original'],
            row['translation'] + '％',
            row['translation'] + '%d',
            row['translation'].replace('%s', '%S'),
        ):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'binding'):
                tr._parts(4091, bad, True)

    def test_partial_import_and_full_hold(self):
        legacy, rows, lines = {}, {}, []
        for n in (*range(4060, 4095), 4159):
            k = tr._key(n)
            source = '<highlight>Text</highlight>' if n in tr._TAGS else 'Text'
            site = tr.v3_snapshot._Site(
                k, 'example/Step', 'show', '()V', n, source, '译文'
            )
            lines.append(site.render_write(site.draft))
            legacy[k] = dict(key=k, stage=5, original=source, translation='译文')
            rows[k] = {
                'oldKey': k,
                'class': 'example/Step.class',
                'loads': [dict(method='show', descriptor='()V', instruction=n)],
            }
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            manifest = work / 'manifest.tsv'
            manifest.write_bytes(''.join(lines).encode())
            trial = tr._trial(manifest, work, legacy, rows)
            self.assertEqual(len(trial['blocked']), 12)
            self.assertEqual(len(trial['unguardedSiblings']), 23)
            self.assertEqual(trial['pluginControl'], tr._key(4159))
            self.assertNotIn(trial['pluginControl'], trial['retained'])
            self.assertEqual((work / 'trial.tsv').read_bytes(), b'')
            with (
                patch.dict(legacy[tr._key(4082)], stage=0),
                self.assertRaisesRegex(ValueError, 'history'),
            ):
                tr._trial(manifest, work, legacy, rows)


@unittest.skipUnless(
    os.getenv('RC8_PROBE_TUTORIAL') == '1'
    and all(
        os.getenv('RC8_' + s)
        for s in ('SHADOW', 'PATCHED', 'OBF_REPORT', 'PROBE_CLASSPATH')
    ),
    'requires trusted Windows RC8 jars and compiled tutorial probes',
)
class SealedTutorialReviewTest(unittest.TestCase):
    def test_deterministic_evidence_and_no_partial_publication(self):
        shadow, patched, report = (
            Path(os.environ['RC8_' + s]) for s in ('SHADOW', 'PATCHED', 'OBF_REPORT')
        )
        cp = os.environ['RC8_PROBE_CLASSPATH']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proofs = []
            for output in (root / 'one', root / 'two'):
                audit = tr.replay(shadow, patched, report, output, cp)
                path = output / 'tutorial.json'
                self.assertEqual(list(output.iterdir()), [path])
                self.assertEqual(audit, tr.read_json(path))
                self.assertEqual(len(audit['sites']), 201)
                self.assertEqual(len(audit['samples']), 40)
                self.assertEqual(len(audit['trial']['retained']), 35)
                self.assertFalse(
                    audit['writes']
                    or audit['releaseReady']
                    or audit['platformVerified']
                )
                proofs.append(path.read_bytes())
            self.assertEqual(*proofs)
            with (
                patch.dict(tr._TAGS, {4090: ('o0OO', 6, 18)}),
                self.assertRaisesRegex(ValueError, 'unexpected tutorial use'),
            ):
                tr.replay(shadow, patched, report, root / 'bad', cp)
            self.assertEqual(sorted(p.name for p in root.iterdir()), ['one', 'two'])
