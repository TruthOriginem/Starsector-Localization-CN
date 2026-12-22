"""Tests for direct-exit seed and competition guards."""

import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts import rule_direct_exit_rc9 as target


class DirectExitTests(unittest.TestCase):
    def test_seed_manifest_rejects_an_extra_or_changed_rule(self) -> None:
        self.assertEqual(len(target.read_seeds(target.DEFAULT_SEEDS)), 4)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'seeds.tsv'
            content = target.DEFAULT_SEEDS.read_text(encoding='utf-8')
            path.write_text(
                content.replace('EndConversation NO_CONTINUE', 'EndConversation', 1),
                encoding='utf-8',
            )
            with self.assertRaises(ValueError):
                target.read_seeds(path)

    def test_competing_bucket_requires_complete_rules(self) -> None:
        with self.assertRaises(ValueError):
            target.check_full_buckets_and_dos({}, {})


if __name__ == '__main__':
    unittest.main()
