import json
import unittest

from para_tranz.temporary_scripts.rc8_cutover.percent_audit import classify_percent


class PercentAuditTest(unittest.TestCase):
    def test_basics_and_json(self):
        cases = [
            ('hello', '你好', 'none', [], []),
            (
                '%s %d %% %f',
                '%s %d %% %f',
                'placeholder_match',
                ['%s', '%d', '%%', '%f'],
                ['%s', '%d', '%%', '%f'],
            ),
            ('%s %d', '%d %s', 'placeholder_mismatch', ['%s', '%d'], ['%d', '%s']),
            (
                '10-20% and +5%',
                '10-20% 和 +5%',
                'literal_percent',
                ['10-20%', '+5%'],
                ['10-20%', '+5%'],
            ),
            ('10%', '11%', 'literal_percent_mismatch', ['10%'], ['11%']),
            ('%', '%', 'runtime_suffix', ['%'], ['%']),
            ('%', '', 'runtime_suffix_mismatch', ['%'], []),
            ('%s at 10%', '%s 在 10%', 'mixed', ['%s', '10%'], ['%s', '10%']),
            ('%02d', '%02d', 'suspicious', ['%02d'], ['%02d']),
            ('50％', '50%', 'suspicious', ['％'], ['50%']),
        ]
        for original, target, kind, src, dst in cases:
            with self.subTest(original=original, target=target):
                result = classify_percent(original, target)
                self.assertEqual(
                    (result['kind'], result['source_tokens'], result['target_tokens']),
                    (kind, src, dst),
                )
                self.assertEqual(len(result['flags']), len(set(result['flags'])))
                json.dumps(result, ensure_ascii=False)

    def test_masked_changes(self):
        result = classify_percent('without', '有 {%s}')
        self.assertIn('target_control_marker', result['flags'])
        self.assertIn('placeholder_mismatch', result['flags'])
        result = classify_percent('{%s}', '无')
        self.assertIn('source_control_marker', result['flags'])
        self.assertIn('placeholder_mismatch', result['flags'])
        self.assertIn(
            'unsupported_tokens_mismatch', classify_percent('%02d', '%03d')['flags']
        )
        result = classify_percent('{10%}*', '20%')
        self.assertIn('display_tokens_mismatch', result['flags'])
        self.assertIn('display_footnote_mismatch', result['flags'])
        self.assertIn('display_check_unavailable', result['flags'])

    def test_writer_display_and_default_guards(self):
        self.assertIn('default_guard_pass', classify_percent('%s', '%s')['flags'])
        self.assertIn('display_check_pass', classify_percent('50%*', '50%*')['flags'])
        self.assertIn(
            'display_footnote_mismatch', classify_percent('50%*', '50%')['flags']
        )
        self.assertIn(
            'default_guard_unsupported_percent_sequence_in_original',
            classify_percent('50%', '50%')['flags'],
        )
        self.assertIn(
            'default_guard_ordered_percent_placeholders_differ',
            classify_percent('%s', '%d')['flags'],
        )


if __name__ == '__main__':
    unittest.main()
