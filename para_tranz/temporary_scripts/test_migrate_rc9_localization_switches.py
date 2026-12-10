"""Check exact switch writes without changing unrelated settings or comments."""

import unittest

from .migrate_data_batch import ReviewRequired
from .migrate_rc9_localization_switches import materialize

OLD = (
    '{\r\n'
    '\t"cjkMode":false, # line wrap\r\n'
    '\t"showCNTranslationCredits":false,\r\n'
    '\t#"cnTranslationCreditsStringOverride":"",\r\n'
    '\t"designTypeColors":{"High Tech":[35, 40, 50, 255]},\r\n'
    '\t"thirdParty":false,\r\n}\r\n'
)
DONOR = OLD.replace('false', 'true', 2)
BASE = OLD.replace('{"High Tech"', '{"高科技":[35, 40, 50, 255], "High Tech"')


class SwitchTests(unittest.TestCase):
    def test_precise_edit_preserves_newlines_comments_and_palette(self) -> None:
        out, count = materialize(OLD, DONOR, OLD, BASE)
        self.assertEqual(out, BASE.replace('false', 'true', 2))
        self.assertEqual(count, 2)
        self.assertEqual(materialize(OLD, DONOR, OLD, out), (out, 0))

    def test_rejects_partial_or_non_boolean_flags(self) -> None:
        for broken in (
            BASE.replace('false', 'true', 1),
            BASE.replace('false', '"false"', 1),
        ):
            with self.subTest(broken=broken), self.assertRaises(ReviewRequired):
                materialize(OLD, DONOR, OLD, broken)

    def test_rejects_duplicate_flag_even_if_value_is_same(self) -> None:
        duplicate = BASE.replace('\t"cjkMode"', '\t"cjkMode":false,\r\n\t"cjkMode"')
        with self.assertRaises(ReviewRequired):
            materialize(OLD, DONOR, OLD, duplicate)

    def test_rejects_stock_drift_or_missing_aliases(self) -> None:
        with self.assertRaises(ReviewRequired):
            materialize(OLD, OLD, OLD, BASE)
        with self.assertRaises(ReviewRequired):
            materialize(OLD, DONOR, OLD, OLD)
        with self.assertRaises(ReviewRequired):
            materialize(
                OLD, DONOR, OLD, BASE.replace('"thirdParty":false', '"thirdParty":true')
            )
