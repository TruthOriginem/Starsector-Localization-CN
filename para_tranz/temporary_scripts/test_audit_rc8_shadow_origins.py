"""Adversarial cases for the read-only RC8 shadow crosswalk."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts import audit_rc8_shadow_origins as trace

JAR = 'starfarer_obf.jar'


class ShadowOriginsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.dict(trace.JARS, {JAR: 2}))
        self.rows = []
        self.entries: list[dict] = []
        sites = {}
        lines = []
        for i in (1, 2):
            number = f'{i:06d}'
            key = f'{JAR}#{number}'
            old = f'{JAR}:a/B.class#", ":{i}'
            self.rows.append(dict(oldKey=old, newKey=key, status=trace.STATUS))
            sites[number] = dict(
                owner='s/B',
                method='m',
                descriptor='(Ls/B;)V',
                expectedOriginal=', ',
                sameBaselineOrdinal=3 * i,
                write='ldc',
            )
            lines.append(f'{key}\ts/B\tm\t(Ls/B;)V\t{3 * i}\tLCA=\t77yM\n')
            load = dict(
                instruction=3 * i,
                method='f',
                descriptor='(La/B;)V',
                equivalentMethod=True,
                utf8Index=i + 15,
            )
            self.entries.append(
                {
                    'class': 'a/B.class',
                    'status': 'candidate',
                    'oldKey': old,
                    'original': ', ',
                    'translation': '，',
                    'legacyUtf8Index': i + 15,
                    'loads': [load],
                }
            )
        self.report = dict(jar=JAR, schema=1, total=2, entries=self.entries)
        self.catalog = dict(
            schema=1,
            jar=JAR,
            target='0.98a-RC8',
            platform='windows',
            status=trace.STATUS,
            nextEntryId=3,
            sites=sites,
        )
        (self.root / f'{JAR}.tiny').write_text(
            'tiny\t2\t0\tobf\tintermediary\nc\ta/B\ts/B\n\tm\t(La/B;)V\tf\tm\n',
            encoding='utf-8',
        )
        (self.root / f'{JAR}.draft-writes.tsv').write_text(
            ''.join(lines), encoding='utf-8'
        )

    def verify(self):
        (self.root / f'{JAR}.sites.json').write_text(
            json.dumps(self.catalog), encoding='utf-8'
        )
        return trace.verify_jar(self.root, self.report, JAR, trace.crosswalk(self.rows))

    def test_same_text_swapping_loads_is_not_equivalent(self):
        self.rows.reverse()
        self.assertEqual(self.verify()[JAR + '#000001']['legacyUtf8Index'], 16)
        a, b = self.rows
        a['oldKey'], b['oldKey'] = b['oldKey'], a['oldKey']
        with self.assertRaisesRegex(ValueError, 'load or draft drift'):
            self.verify()

    def test_reject_foreign_jar_duplicate_or_missing_load(self):
        for replacement in (
            self.rows[0],
            self.rows[1] | {'oldKey': self.rows[0]['oldKey']},
            self.rows[1] | {'newKey': 'starfarer.api.jar#000002'},
        ):
            with self.assertRaises(ValueError):
                trace.crosswalk([self.rows[0], replacement])
        self.entries[0]['loads'] = []
        with self.assertRaisesRegex(ValueError, 'no unique'):
            self.verify()

    def test_reject_ambiguous_reverse_mapping_but_allow_overloads(self):
        tiny = self.root / f'{JAR}.tiny'
        prefix = tiny.read_text(encoding='utf-8')
        tiny.write_text(prefix + '\tm\t(I)V\tg\tm\n', encoding='utf-8')
        self.assertEqual(len(self.verify()), 2)
        tiny.write_text(prefix + '\tm\t(La/B;)V\tg\tm\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Ambiguous intermediary method'):
            self.verify()

    def test_reject_counter_rollback_or_foreign_baseline(self):
        for change in (dict(nextEntryId=2), dict(target='0.98.5a-RC9')):
            with (
                patch.dict(self.catalog, change),
                self.assertRaisesRegex(ValueError, 'Incomplete RC8'),
            ):
                self.verify()

    def test_reject_non_equivalence_or_constant_substitution(self):
        for change in (dict(equivalentMethod=False), dict(utf8Index=17)):
            with (
                patch.dict(self.entries[0]['loads'][0], change),
                self.assertRaisesRegex(ValueError, 'load or draft drift'),
            ):
                self.verify()

    def test_unused_comma_slot_is_not_a_load(self):
        rows = [
            {
                'class': 'com/fs/starfarer/ui/impl/StandardTooltipV2$3.class',
                'original': ', ',
                'occurrence': n,
                'oldKey': str(n),
                'legacyUtf8Index': 585 + n,
                'loads': [dict(method='createImpl', descriptor='(Z)V', instruction=n)],
            }
            for n in range(11)
        ]
        rows[0].update(loads=[], reason='no_legacy_ldc_for_exact_utf8')
        report = dict(entries=rows[::-1])
        resolved = {f'{JAR}#{n:06d}': rows[n] for n in range(1, 11)}
        self.assertEqual(len(trace.skill_commas(report, resolved)), 10)
        rows[0]['loads'] = rows[1]['loads']
        with self.assertRaisesRegex(ValueError, 'Retired comma'):
            trace.skill_commas(report, resolved)
