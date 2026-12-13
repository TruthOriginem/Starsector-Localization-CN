"""Windows must match without literal, ordinal or selected-site shortcuts."""

import os
import tempfile
import unittest
from base64 import b64encode
from pathlib import Path

from para_tranz.temporary_scripts.rc8_cutover import site_bulk, site_windows


class WindowTest(unittest.TestCase):
    def setUp(self):
        self.a = ('A', 'm', '()V', 2)
        self.b = ('A', 'm', '()V', 6)
        self.en = {self.a: ('Confirm', 'X'), self.b: ('Confirm', 'Y')}
        self.zh = {self.a: ('确认回收', 'X'), self.b: ('Confirm', 'Y')}
        self.rows = {
            'k': {
                'class': 'A.class',
                'original': 'Confirm',
                'translation': '确认回收',
                'loads': [dict(method='m', descriptor='()V', instruction=2)],
            }
        }
        self.entry = dict(strict='ambiguous_same_text', decision='no_anchor', flags=[])

    def outcome(self):
        result = site_windows._summarize(self.en, self.zh, self.rows, {'k': self.entry})
        return result['entries']['k']['outcome']

    def test_unmanaged_and_different_text_compete_in_same_method(self):
        self.assertEqual(self.outcome(), 'window_candidate')
        self.zh[self.b] = self.en[self.b] = ('different', 'X')
        self.assertEqual(self.outcome(), 'window_tie')
        self.zh[self.b] = self.en[self.b] = ('Confirm', 'X')
        self.assertEqual(self.outcome(), 'window_tie')
        for data in (self.en, self.zh):
            data['A', 'm', '(I)V', 2] = data.pop(self.b)
        self.assertEqual(self.outcome(), 'window_candidate')

    def test_moved_arms_unrelated_edits_and_duplicate_claim(self):
        for modified in (
            {self.a: ('确认回收', 'Y'), self.b: ('Confirm', 'X')},
            {self.a: ('Confirm', 'X'), self.b: ('确认回收', 'Y')},
            {self.a: ('确认回收', 'X'), self.b: ('确认执行', 'Y')},
            {self.a: ('确认回收', 'X')},
            {**self.zh, ('A', 'm', '()V', 1): ('added', 'Z')},
        ):
            with self.subTest(modified=modified), self.assertRaises(ValueError):
                site_windows._summarize(self.en, modified, self.rows, {'k': self.entry})
        with self.assertRaisesRegex(ValueError, 'Wrong shadow site'):
            site_windows._summarize(
                self.en,
                self.zh,
                dict(self.rows, other=self.rows['k']),
                {'k': self.entry, 'other': self.entry},
            )

    def test_no_double_count_or_fallback_on_missing_flow(self):
        for flag in ('unknown', 'merged', 'no_terminal'):
            self.entry['flags'] = [flag]
            self.assertEqual(self.outcome(), 'flow_review')
        self.entry.update(strict='no_consumer', flags=[])
        self.assertEqual(self.outcome(), 'no_consumer_review')
        self.entry.update(strict='ambiguous_shape', decision='same_build_candidate')
        self.assertEqual(self.outcome(), 'already_candidate')

    def test_invalid_encoding_duplicate_and_truncation(self):
        prefix = 'A\tm\t()V\t2\tWA==\t'
        row = prefix + b64encode(b'rc8-window-v1;B0;A0;').decode('ascii') + '\n'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'scan.tsv'
            for text in (
                row + row,
                '',
                row.replace('\t2\t', '\t02\t'),
                prefix + '?',
                prefix + 'WA==',
            ):
                path.write_text(text, encoding='utf-8')
                with self.subTest(text=text), self.assertRaises(ValueError):
                    site_windows._read(path, 1)
            path.write_text(row, encoding='utf-8')
            self.assertEqual(site_windows._read(path, 1)[self.a][0], 'X')

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_WINDOWS') == '1', 'sealed Windows RC8 inputs'
    )
    def test_real_windows_and_legacy_compatibility(self):
        patched, shadow, pairs, api, obf = [
            Path(os.environ['RC8_' + key])
            for key in ('PATCHED', 'SHADOW', 'PAIRS', 'API_REPORT', 'OBF_REPORT')
        ]
        cp = os.environ['RC8_PROBE_CLASSPATH']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            prior = site_bulk.replay(
                patched, shadow, pairs, api, obf, root / 'prior', cp
            )
            report = site_bulk.replay(
                patched, shadow, pairs, api, obf, root / 'new', cp, window_evidence=True
            )
            for jar, new, tie, flow, unknown, existing in (
                (site_bulk.API, 160, 68, 95, 18, 557),
                (site_bulk.OBF, 80, 107, 54, 44, 889),
            ):
                windows = report['jars'][jar].pop('windows')
                self.assertEqual(
                    windows['counts'],
                    dict(
                        window_candidate=new,
                        window_tie=tie,
                        flow_review=flow,
                        no_consumer_review=unknown,
                        already_candidate=existing,
                    ),
                )
            self.assertEqual(report, prior)


if __name__ == '__main__':
    unittest.main()
