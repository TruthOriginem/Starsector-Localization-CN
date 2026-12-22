"""Fixtures for the isolated 31 contextual options migration."""

import csv
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_context31 import read_context_manifest
from para_tranz.temporary_scripts.rule_options_first_batch import (
    COLUMNS,
    read_manifest,
    write_batch,
)
from para_tranz.temporary_scripts.test_rule_options_first_batch import make_rules


class ContextOptionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.approvals = read_context_manifest()
        self.targets = {a.rule_id: a for a in self.approvals}

    def test_exact_scope_disjoint_from_neutral(self) -> None:
        self.assertEqual(len(self.targets), 31)
        self.assertEqual(sum(len(a.source.split('\n')) for a in self.approvals), 54)
        self.assertTrue(
            self.targets.keys().isdisjoint(a.rule_id for a in read_manifest())
        )
        self.assertTrue(
            self.targets['lppHesperusExcubitorWait2'].translation.endswith('... ')
        )

    def test_multiline_write_preserves_bytes_and_is_idempotent(self) -> None:
        target = self.targets['raoAskDiktatMerc3']
        first = read_manifest()[0]

        def mixed_lines(group: str) -> str:
            a, b, c, d = group.split('\n')
            return f'{a}\r\n{b}\n{c}\r{d}'

        options = {
            target.rule_id: mixed_lines(target.source),
            first.rule_id: first.translation,
            'Unapproved': target.source,
        }
        script = 'SetTooltip rao_askDiktatMerc4c "已译提示"\r\nOtherCommand'
        baseline = make_rules(options, script=script)
        expected = make_rules(
            options | {target.rule_id: mixed_lines(target.translation)}, script=script
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base, stock = root / 'base.csv', root / 'stock.csv'
            out, again = root / 'once', root / 'again'
            base.write_bytes(baseline.encode('utf-8', 'surrogateescape'))
            stock.write_bytes(
                make_rules(options | {first.rule_id: first.source}).encode(
                    'utf-8', 'surrogateescape'
                )
            )
            approvals = [target]
            self.assertEqual(write_batch(base, stock, out, approvals=approvals), (1, 0))
            patched = out / 'overlay' / RULES
            expected_bytes = expected.encode('utf-8', 'surrogateescape')
            self.assertEqual(patched.read_bytes(), expected_bytes)
            self.assertEqual(
                base.read_bytes(), baseline.encode('utf-8', 'surrogateescape')
            )
            self.assertEqual(
                json.loads((out / 'result.json').read_text(encoding='utf-8')),
                [['csv', RULES, target.key, 'verified_write']],
            )
            self.assertEqual(
                write_batch(out, stock, again, approvals=approvals), (0, 1)
            )
            self.assertEqual((again / 'overlay' / RULES).read_bytes(), expected_bytes)

    def test_reject_group_control_drift(self) -> None:
        target = self.targets['raoFastOneB']
        first, second = target.translation.split('\n')
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / 'changed.tsv'
            for source, translation, error in (
                (target.source, f'{second}\n{first}', '动作 ID'),
                (target.source, f'1:{target.translation}', '优先级'),
                (f'0:{target.source}', f'0:{target.translation}', '显式优先级'),
                (target.source, target.translation + ':flag', '字段结构'),
                (target.source, target.translation + ' $other', '变量'),
                (target.source, target.translation.replace('(佯装无辜)', ''), '标记'),
                (target.source + '\n# keep', target.translation + '\n# drift', '注释'),
            ):
                with self.subTest(translation=translation):
                    changed = replace(target, source=source, translation=translation)
                    with manifest.open('w', newline='', encoding='utf-8') as stream:
                        writer = csv.writer(stream, delimiter='\t')
                        writer.writerow(COLUMNS)
                        for original in self.approvals:
                            approval = changed if original == target else original
                            writer.writerow(
                                [
                                    approval.key,
                                    json.dumps(approval.source),
                                    json.dumps(approval.translation),
                                ]
                            )
                    with self.assertRaisesRegex(ReviewRequired, error):
                        read_context_manifest(manifest)


if __name__ == '__main__':
    unittest.main()
