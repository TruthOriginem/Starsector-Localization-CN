"""Checks for the LKEvirens migration manifest and runtime gate."""

import unittest

from para_tranz.temporary_scripts.rule_lkevirens_rc9 import (
    check_dispatch_log,
    check_options_allow_hyphen,
    read_manifest,
)


class LKEvirensTest(unittest.TestCase):
    def test_manifest_and_hyphen_ids(self):
        items = read_manifest()
        self.assertEqual(sum(x.action == 'migrate' for x in items), 35)
        self.assertIsNone(check_options_allow_hyphen('abc-def:Hello', 'abc-def:你好'))
        self.assertIsNotNone(check_options_allow_hyphen('abc-def:Hello', 'abc:你好'))

    def test_gate_rejects_unexpected_diagnostics(self):
        loading = 'WARNING: variable [$x] only used once; rule id: [x]\n' * 502
        dispatches = 'PHASE EXECUTION SCENARIO test\n' * 78
        good = (
            'PHASE LOADING BEGIN\n'
            + loading
            + 'PHASE LOADING END\n'
            + 'PHASE EXECUTION BEGIN\n'
            + dispatches
            + 'PHASE EXECUTION END warnings=0\n'
        )
        self.assertEqual(sum(check_dispatch_log('stock', good).values()), 502)
        for bad in (
            good.replace(loading, loading + 'WARNING: unexpected\n'),
            good.replace(dispatches, dispatches + 'LOG4J WARN test\n'),
            good.replace(dispatches, dispatches + 'Exception: failure\n'),
            good.replace('warnings=0', 'warnings=1'),
            good.replace('PHASE EXECUTION SCENARIO test\n', '', 1),
        ):
            with self.assertRaises(ValueError):
                check_dispatch_log('stock', bad)


if __name__ == '__main__':
    unittest.main()
