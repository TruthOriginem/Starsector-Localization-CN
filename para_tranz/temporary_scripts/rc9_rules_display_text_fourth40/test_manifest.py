"""Validate the fourth-slice evidence and its special raw encoding witness."""

import csv
import tempfile
import unittest
from pathlib import Path

from .guards import verify_fourth40_overlay
from .manifest import EVIDENCE_TSV, load_fourth40_manifest


class Fourth40ManifestTests(unittest.TestCase):
    def test_partition_and_preceding_batches(self):
        manifest = load_fourth40_manifest()
        self.assertEqual(len(manifest.exact_approved), 6)
        self.assertEqual(len(manifest.case_repaired), 9)
        self.assertEqual(len(manifest.held), 25)
        self.assertFalse(manifest.approved_keys & manifest.held_keys)
        item = next(item for item in manifest.approved if item.index == 4935)
        self.assertNotIn('\udc92', item.rc9_target)
        self.assertIn("don't want visitors", item.rc9_target)

    def test_audit_guard_rejects_partial_held_and_bad_raw_witness(self):
        manifest = load_fourth40_manifest()
        special = next(item for item in manifest.approved if item.index == 4935)
        self.assertEqual(special.rc9_target.count("'"), 3)
        raw = special.rc9_target.replace("don't", 'don\udc92t').replace(
            "what's", 'what\udc92s'
        )
        stock = {special.rule_id: {'text': raw}}
        verify_fourth40_overlay({}, {}, {}, set())
        with self.assertRaisesRegex(ValueError, '留审'):
            verify_fourth40_overlay({}, {}, {}, {manifest.held[0].canonical_key})
        with self.assertRaisesRegex(ValueError, '不完整'):
            verify_fourth40_overlay({}, stock, {}, {special.canonical_key})
        stock[special.rule_id]['text'] = raw.replace('\udc92', "'", 1)
        with self.assertRaisesRegex(ValueError, '4935'):
            verify_fourth40_overlay({}, stock, {}, {special.canonical_key})

    def test_rejects_missing_raw_byte_witness(self):
        with EVIDENCE_TSV.open(encoding='utf-8', newline='') as source:
            reader = csv.DictReader(source, delimiter='\t')
            rows = list(reader)
            fields = reader.fieldnames
            assert fields is not None
        row = next(row for row in rows if row['canonical_index_zero_based'] == '4935')
        row['rc9_text_json'] = row['rc9_text_json'].replace('\\udc92', "'")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'evidence.tsv'
            with path.open('w', encoding='utf-8', newline='') as target:
                writer = csv.DictWriter(target, fieldnames=fields, delimiter='\t')
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, '4935'):
                load_fourth40_manifest(path)


if __name__ == '__main__':
    unittest.main()
