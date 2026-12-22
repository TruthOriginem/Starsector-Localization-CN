"""Negative controls for the read-only Windows migration audit."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from para_tranz.jar_loader.v3_snapshot import _Site
from para_tranz.temporary_scripts.audit_rc9_jar_transition import (
    check_ids,
    commodity_drafts,
    ledger,
    verify_closed,
    verify_details,
)

JAR = 'starfarer.api.jar'
A, B, C = (f'{JAR}#{n:06d}' for n in (1, 2, 3))


class TransitionAuditTest(unittest.TestCase):
    def test_retired_slot_remains_reserved_even_after_leaving_the_live_set(self):
        # A and B existed, then A was retired. A later catalog that omits A
        # still cannot fill its hole; its counter has not moved backwards.
        check_ids(JAR, {A, B}, 3, {A: 'retired_use', B: 'ordinary'}, set(), {B})
        check_ids(JAR, {B}, 3, {B: 'ordinary'}, {C}, {B, C})
        with self.assertRaisesRegex(ValueError, 'Reused historical ID'):
            check_ids(JAR, {B}, 3, {B: 'ordinary'}, {A}, {A, B})

    def test_jar_ownership_and_counter(self):
        other = 'starfarer_obf.jar#000003'
        check_ids('starfarer_obf.jar', set(), 3, {}, {other}, {other})
        for bad in (other, JAR + '#３０００００', JAR + '#3', JAR + '#000000'):
            with self.subTest(key=bad), self.assertRaises(ValueError):
                check_ids(JAR, {B}, 3, {B: 'ordinary'}, {bad}, {B, bad})
        with self.assertRaisesRegex(ValueError, 'Invalid historical ID'):
            check_ids(JAR, {B}, 2, {B: 'ordinary'}, set(), {B})

    def test_pending_retired_and_unaccounted_sites_never_bind(self):
        for status in ('retired_save', 'pending_locations', 'asm', 'merged', 'unknown'):
            with self.subTest(status=status), self.assertRaises(ValueError):
                check_ids(JAR, {A}, 2, {A: status}, set(), {A})
        with self.assertRaisesRegex(ValueError, 'History missing'):
            check_ids(JAR, {A}, 2, {}, set(), set())
        with self.assertRaisesRegex(ValueError, 'Unaccounted'):
            check_ids(JAR, {A}, 2, {A: 'ordinary'}, set(), {A, B})

    def test_ledger_rejects_unroutable_or_duplicate_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ledger.tsv'
            header = 'key\tdisposition\trow_details_json\n'
            row = f'{A}\tordinary\t[]\n'
            for extra in (
                row,
                'unknown.jar#000001\tordinary\t[]\n',
                f'{JAR}\tordinary\t[]\n',
            ):
                path.write_text(header + row + extra, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'Invalid ledger row'):
                    ledger(path, 'key')

    def test_commodity_evidence_only_covers_the_exact_old_draft(self):
        corrections = commodity_drafts()
        key = JAR + '#002271'
        old, new = corrections[key]
        site = _Site(key, 'c', 'm', '()V', 145, 'Text', new)

        def details(text):
            return json.dumps(site.render_write(text).rstrip('\n').split('\t')[1:])

        self.assertFalse(verify_details(site, details(new), corrections))
        self.assertTrue(verify_details(site, details(old), corrections))
        for bad in (
            replace(site, ordinal=144),
            replace(site, draft=new + ' '),
            replace(site, key=B),
        ):
            with self.assertRaisesRegex(ValueError, 'Unexplained ledger drift'):
                verify_details(bad, details(old), corrections)
        with self.assertRaisesRegex(ValueError, 'Unexplained ledger drift'):
            verify_details(site, details(old + ' '), corrections)

    def test_closure_status_and_evidence_are_not_interchangeable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'closed.tsv'
            path.write_text(
                f'old_key\tdisposition\tevidence\n{A}\tasm\tlabel only\n',
                encoding='utf-8',
            )
            verify_closed({A: ('asm', 'label only')}, path)
            verify_closed({A: ('asm', '["label only"]')}, path)
            for wrong in (
                {A: ('retired_use', 'label only')},
                {A: ('asm', '["other"]')},
                {},
            ):
                with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                    verify_closed(wrong, path)
