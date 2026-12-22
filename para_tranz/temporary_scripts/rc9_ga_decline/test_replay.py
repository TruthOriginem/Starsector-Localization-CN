import unittest

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)

from .replay import KEY, RECEIPT, RID, load_approval, verify_overlay


class GaDeclineGuardTest(unittest.TestCase):
    def test_exact_scope(self):
        approval, source = load_approval()
        inventory = {
            RECEIPT: Candidate(
                'csv',
                RULES,
                KEY,
                'same_key_same_source_candidate',
                source,
                approval.translation,
                source,
            )
        }
        stock = {
            RID: dict(
                text=approval.source,
                trigger='DialogOptionSelected',
                conditions='$option == gaMeetingDecline',
                script='BeginMission gaTTS',
            )
        }
        overlay = {RID: {**stock[RID], 'text': approval.translation}}
        verify_overlay(inventory, stock, stock, set())
        verify_overlay(inventory, stock, overlay, {RECEIPT})
        with self.assertRaises(ReviewRequired):
            verify_overlay(inventory, stock, stock, {RECEIPT})
        with self.assertRaises(ReviewRequired):
            verify_overlay(
                inventory, {RID: {**stock[RID], 'text': source}}, overlay, {RECEIPT}
            )
        with self.assertRaises(ReviewRequired):
            verify_overlay(
                inventory,
                stock,
                {RID: {**overlay[RID], 'script': 'BeginMission another'}},
                {RECEIPT},
            )
        with self.assertRaises(ReviewRequired):
            verify_overlay(
                {},
                stock,
                overlay,
                {RECEIPT},
            )
