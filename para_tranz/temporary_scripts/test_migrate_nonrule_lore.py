import os
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.migrate_nonrule_followup import (
    read_base,
    verify_format,
)
from para_tranz.temporary_scripts.migrate_nonrule_lore import (
    DESCRIPTIONS,
    LEDGER,
    LORE_NUMBERS,
    PARAMETER_NUMBERS,
    REPO,
    SPECIAL_ITEMS,
    read_revisions,
    replay,
    verify_weapon_params,
)


class LoreRevisionsTest(unittest.TestCase):
    def test_approved_display_revisions_preserve_format(self):
        entries = read_revisions()
        self.assertEqual(set(entries), LORE_NUMBERS)
        self.assertEqual(
            Counter(e.path for e in entries.values()),
            {SPECIAL_ITEMS: 1, DESCRIPTIONS: 6},
        )
        for e in entries.values():
            with self.subTest(e=e.key):
                verify_format(e)
        self.assertIn('20 枚', entries[39].translation)
        self.assertIn('玛雅苏拉海军', entries[45].translation)

    def test_unknown_number_duplicate_and_paragraph_loss_refused(self):
        lines = LEDGER.read_text(encoding='utf-8').splitlines(keepends=True)
        with TemporaryDirectory() as directory:
            token = Path(directory) / 'lore.tsv'
            for invalid in (
                ''.join(lines).replace('3\t', '50\t', 1),
                ''.join([*lines, lines[1]]),
                ''.join(lines).replace(r'\n\n', '', 1),
            ):
                token.write_text(invalid, encoding='utf-8')
                with self.assertRaises(ReviewRequired):
                    read_revisions(token)

    def test_combat_parameter_slots_and_weapon_highlights(self):
        entries = read_revisions(parameter_notes=True)
        self.assertEqual(set(entries), PARAMETER_NUMBERS)
        self.assertEqual(
            {i: e.translation.count(' %s ') for i, e in entries.items()},
            {9: 2, 13: 2, 14: 3, 15: 4, 17: 1, 19: 3, 21: 7, 24: 2, 25: 4, 54: 0},
        )
        for e in entries.values():
            with self.subTest(e=e.key):
                verify_format(e)
        base = 'id,customPrimaryHL\ndisintegrator,1000 | 10\n'
        verify_weapon_params(base, base, base)
        with self.assertRaisesRegex(ReviewRequired, '高亮参数发生变化'):
            verify_weapon_params(base, base, base.replace('1000 | 10', '10 | 1000'))

    @unittest.skipUnless(os.getenv('STARSECTOR_LORE_BASE'), '需要隔离 RC9 合并层')
    def test_rc9_parameters_keep_rules_and_other_data(self):
        base = Path(os.environ['STARSECTOR_LORE_BASE'])
        core = Path(os.environ['STARSECTOR_LORE_CORE'])
        rows, old_keys = read_base(base, expected_counts=None)
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'merged'
            self.assertEqual(
                replay(
                    REPO / 'original',
                    REPO / 'localization',
                    core,
                    base,
                    output,
                    parameter_notes=True,
                ),
                len(rows) + len(PARAMETER_NUMBERS),
            )
            before = base / 'overlay'
            after = output / 'overlay'
            files = {p.relative_to(before) for p in before.rglob('*') if p.is_file()}
            self.assertEqual(
                files, {p.relative_to(after) for p in after.rglob('*') if p.is_file()}
            )
            entries = read_revisions(parameter_notes=True)
            self.assertEqual(
                {
                    p.as_posix()
                    for p in files
                    if (before / p).read_bytes() != (after / p).read_bytes()
                },
                {e.path for e in entries.values()},
            )
            final, keys = read_base(output, expected_counts=None)
            self.assertEqual(final[: len(rows)], rows)
            self.assertEqual(keys - old_keys, {e.identity for e in entries.values()})

    @unittest.skipUnless(os.getenv('STARSECTOR_LORE_BASE'), '需要隔离 RC9 合并层')
    def test_rc9_composition_changes_only_the_two_expected_files(self):
        base = Path(os.environ['STARSECTOR_LORE_BASE'])
        core = Path(os.environ['STARSECTOR_LORE_CORE'])
        rows, old_keys = read_base(base, expected_counts=None)
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'merged'
            args = (REPO / 'original', REPO / 'localization', core)
            self.assertEqual(replay(*args, base, output), len(rows) + 7)
            incoming = base / 'overlay'
            outgoing = output / 'overlay'

            def files(root: Path) -> set[Path]:
                return {p.relative_to(root) for p in root.rglob('*') if p.is_file()}

            self.assertEqual(files(incoming), files(outgoing))
            self.assertEqual(
                {
                    p.as_posix()
                    for p in files(incoming)
                    if (incoming / p).read_bytes() != (outgoing / p).read_bytes()
                },
                {SPECIAL_ITEMS, DESCRIPTIONS},
            )
            final, keys = read_base(output, expected_counts=None)
            self.assertEqual(final[: len(rows)], rows)
            self.assertEqual(
                keys - old_keys, {e.identity for e in read_revisions().values()}
            )
            retry = Path(directory) / 'retry'
            with self.assertRaisesRegex(ReviewRequired, '已覆盖本批旧键'):
                replay(*args, output, retry)
            self.assertFalse(retry.exists())


if __name__ == '__main__':
    unittest.main()
