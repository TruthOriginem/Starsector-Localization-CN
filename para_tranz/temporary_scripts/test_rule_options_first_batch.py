"""Local fixtures for the exact first-pass rule option whitelist."""

import csv
import io
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import (
    MANIFEST,
    apply_batch,
    read_manifest,
    write_batch,
)


def make_rules(options: dict[str, str], *, script: str = 'Official script') -> str:
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\r\n')
    writer.writerow(
        ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    )
    writer.writerow(['# comment', '', '', '', '', '', 'literal \udc93'])
    for rid, value in options.items():
        writer.writerow(
            [rid, 'DialogOptionSelected', '$seen', script, '正文\r\n接续', value, '']
        )
    return stream.getvalue()


class FirstBatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.approved = read_manifest()
        self.cells = {entry.rule_id: entry.source for entry in self.approved}
        # Deliberately use an identical option from a non-whitelisted rule.
        self.cells['Unapproved'] = self.approved[0].source
        self.stock = make_rules(self.cells)
        self.baseline = make_rules(
            self.cells, script='Existing localized "script"\r\n第二行'
        )

    def test_manifest_counts_and_control_examples(self) -> None:
        self.assertEqual(len(self.approved), 63)
        self.assertEqual(
            Counter(a.source.partition(':')[2] for a in self.approved),
            {'Continue': 53, '"Go on..."': 2, 'Leave': 7, 'Cut the comm link': 1},
        )
        indexed = {a.rule_id: a for a in self.approved}
        for rid in (
            'defaultJaspisGreeting',
            'gateHaulerStart4',
            'sdtuPatrolAgainDidWarrantOpen',
            'sdtuUmbraTrickVIPending1',
        ):
            self.assertNotIn(rid, indexed)
        self.assertEqual(
            indexed['plReynardHannanJoinSelYesDev'].translation,
            'rh_joinLeague2:"继续..."',
        )

    def test_exact_63_fields_and_preserve_existing_scripts_and_bytes(self) -> None:
        patched, changes, already = apply_batch(
            self.baseline, self.stock, self.approved
        )
        expect = self.cells | {a.rule_id: a.translation for a in self.approved}
        self.assertEqual(
            patched, make_rules(expect, script='Existing localized "script"\r\n第二行')
        )
        self.assertEqual(len(changes), 63)
        self.assertFalse(already)
        self.assertEqual(patched.count('\r\n'), self.baseline.count('\r\n'))
        self.assertIn(b'\x93', patched.encode('utf-8', 'surrogateescape'))
        self.assertIn('"rh_joinLeague2:""继续..."""', patched)
        self.assertEqual(
            rule_rows(patched)['Unapproved'], rule_rows(self.baseline)['Unapproved']
        )

    def test_mixed_and_already_applied_input(self) -> None:
        first, last = self.approved[0], self.approved[-1]
        mixed = self.cells | {a.rule_id: a.translation for a in (first, last)}
        patched, changes, already = apply_batch(
            make_rules(mixed), self.stock, self.approved
        )
        self.assertEqual(len(changes), 61)
        self.assertEqual(already, [first.key, last.key])
        replay, changes, already = apply_batch(patched, self.stock, self.approved)
        self.assertEqual(replay, patched)
        self.assertFalse(changes)
        self.assertEqual(already, [a.key for a in self.approved])

    def test_unknown_source_or_translation_drift_is_not_overwritten(self) -> None:
        target = self.approved[0]
        for bad in (
            'someOtherAction:Continue',
            'someOtherAction:继续',
            target.source.replace('Continue', 'Go ahead'),
            target.translation.replace('继续', '往下说'),
            '0:' + target.source,
            target.source + '\nnext:Continue',
        ):
            with (
                self.subTest(bad=bad),
                self.assertRaisesRegex(ReviewRequired, '拒绝覆盖'),
            ):
                apply_batch(
                    make_rules(self.cells | {target.rule_id: bad}),
                    self.stock,
                    self.approved,
                )
        with self.assertRaisesRegex(ReviewRequired, 'RC9 原版选项'):
            apply_batch(
                self.baseline,
                make_rules(self.cells | {target.rule_id: target.translation}),
                self.approved,
            )

    def test_missing_duplicate_or_rerouted_rule_fail_closed(self) -> None:
        target = self.approved[0]
        missing = dict(self.cells)
        del missing[target.rule_id]
        with self.assertRaisesRegex(ReviewRequired, '缺少选项'):
            apply_batch(make_rules(missing), self.stock, self.approved)
        dup = make_rules({target.rule_id: target.source}).split('\r\n', 2)[2]
        with self.assertRaisesRegex(ValueError, 'ID 重复'):
            apply_batch(self.baseline + dup, self.stock, self.approved)
        for changed in (
            f'{target.rule_id},DifferentTrigger,$seen,',
            f'{target.rule_id},DialogOptionSelected,$unseen,',
        ):
            rerouted = self.baseline.replace(
                f'{target.rule_id},DialogOptionSelected,$seen,', changed
            )
            with self.assertRaisesRegex(ReviewRequired, '触发或条件'):
                apply_batch(rerouted, self.stock, self.approved)

    def test_manifest_rejects_incomplete_duplicate_and_non_options_keys(self) -> None:
        text = MANIFEST.read_text(encoding='utf-8')
        lines = text.splitlines()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'list.tsv'
            for bad in (
                lines[:-1],
                lines[:-1] + [lines[1]],
                [line.replace('$options', '$script') for line in lines],
                [line.replace('继续', '继续 $variable') for line in lines],
            ):
                path.write_text('\n'.join(bad) + '\n', encoding='utf-8')
                with self.assertRaises(ReviewRequired):
                    read_manifest(path)

    def test_receipts_and_fresh_output_from_explicit_layer_or_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'stock.csv'
            source.write_bytes(self.stock.encode('utf-8', 'surrogateescape'))
            base = root / 'latest' / 'overlay' / RULES
            base.parent.mkdir(parents=True)
            baseline_bytes = self.baseline.encode('utf-8', 'surrogateescape')
            base.write_bytes(baseline_bytes)
            sentinel = base.with_name('keep-me.csv')
            sentinel.write_bytes(b'not in the rule patch')
            out = root / 'out'
            self.assertEqual(write_batch(root / 'latest', source, out), (63, 0))
            self.assertEqual(base.read_bytes(), baseline_bytes)
            self.assertFalse(
                (out / 'overlay' / RULES).with_name(sentinel.name).exists()
            )
            ledger = json.loads((out / 'result.json').read_text(encoding='utf-8'))
            self.assertEqual(
                ledger, [['csv', RULES, a.key, 'verified_write'] for a in self.approved]
            )
            self.assertEqual(
                write_batch(out / 'overlay' / RULES, source, root / 'replay'), (0, 63)
            )
            self.assertEqual(
                (out / 'overlay' / RULES).read_bytes(),
                (root / 'replay' / 'overlay' / RULES).read_bytes(),
            )
            with self.assertRaisesRegex(ReviewRequired, '尚不存在'):
                write_batch(base, source, out)
            bad = root / 'drift.csv'
            last = self.approved[-1]
            bad.write_bytes(
                make_rules(self.cells | {last.rule_id: 'unexpected:Continue'}).encode(
                    'utf-8', 'surrogateescape'
                )
            )
            blocked = root / 'blocked'
            with self.assertRaisesRegex(ReviewRequired, '拒绝覆盖'):
                write_batch(bad, source, blocked)
            self.assertFalse(blocked.exists())


if __name__ == '__main__':
    unittest.main()
