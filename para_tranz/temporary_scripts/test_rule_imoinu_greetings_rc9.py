"""Regression checks for the independent Imoinu greeting gates."""

import unittest

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import RELOCATED, rule_key
from para_tranz.temporary_scripts.rule_imoinu_greetings_rc9 import (
    RELOCATED as GREETINGS,
)
from para_tranz.temporary_scripts.rule_imoinu_greetings_rc9 import (
    check_dispatch_log,
    read_entries,
)


class ImoinuGreetingTest(unittest.TestCase):
    def test_manifest_matches_ledger_relocations(self):
        entries = read_entries()
        self.assertEqual(len(entries), 2)
        for entry in entries:
            old = rule_key(entry.old_id, 'text')
            self.assertEqual(
                RELOCATED[old], (rule_key(GREETINGS[entry.old_id], 'text'),)
            )

    def test_runtime_diagnostics_and_load_drift_rejected(self):
        load = 'WARNING: variable [$x] only used once; rule id: [x]\n' * 502
        ok = load + 'RUNTIME_BEGIN\nPASS stock: done\n'
        self.assertEqual(sum(check_dispatch_log('stock', ok, '').values()), 502)
        for invalid in (
            ok.replace('RUNTIME_BEGIN', 'WARNING: unexpected\nRUNTIME_BEGIN'),
            ok.replace('PASS stock:', 'WARN runtime\nPASS stock:'),
            ok.replace('RUNTIME_BEGIN', 'RUNTIME_BEGIN\nException: failure'),
            ok.replace('RUNTIME_BEGIN', ''),
            ok.replace(load, load.splitlines(keepends=True)[0] * 501),
        ):
            with self.assertRaises(ValueError):
                check_dispatch_log('stock', invalid, '')
        with self.assertRaises(ValueError):
            check_dispatch_log('stock', ok, 'java.lang.Exception: failure')


if __name__ == '__main__':
    unittest.main()
