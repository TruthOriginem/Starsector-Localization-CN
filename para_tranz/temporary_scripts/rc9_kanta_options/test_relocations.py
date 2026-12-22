"""Guard the two reviewed old-to-new option receipt relationships."""

import unittest

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    RELOCATED,
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.migrate_data_batch import Candidate


class KantaRelocationTest(unittest.TestCase):
    def test_receipts_resolve_only_their_old_entry(self):
        for source, target in (
            ('kdKantaFirstIntroRouteToGAATG', 'kdKantaAudienceInGAATG'),
            ('kpAudience1Bluffs', 'kdKantaAudience1Bluffs'),
        ):
            with self.subTest(source=source):
                old = rule_key(source, 'options')
                new = rule_key(target, 'options')
                self.assertEqual(RELOCATED[old], (new,))
                entry = Candidate(*old, 'missing_key', 'Continue', '继续', None)
                inventory = {old: entry}
                mapping = {old: RELOCATED[old]}
                self.assertEqual(
                    reconcile(inventory, set(), mapping, {})[old].status, 'pending'
                )
                result = reconcile(inventory, {new}, mapping, {})[old]
                self.assertEqual(
                    (result.status, result.target), ('verified_write', new)
                )
                with self.assertRaises(ValueError):
                    reconcile(inventory, {old}, mapping, {})


if __name__ == '__main__':
    unittest.main()
