import copy
import unittest

from para_tranz.temporary_scripts.rule_econ_war_rc9 import (
    CONTROL,
    FIELDS,
    MANIFEST,
    read,
    validate,
)


class EconWarGuardTest(unittest.TestCase):
    def setUp(self):
        self.canonical = read(MANIFEST)
        self.mapped = dict(zip(FIELDS, self.canonical, strict=True)) | {
            'resolution': {
                'status': 'pending',
                'target': None,
                'additional_targets': [],
            }
        }
        self.rows = [CONTROL | {'text': self.canonical[i]} for i in (4, 5, 6, 6)]

    def check(self):
        return validate(self.canonical, self.mapped, *self.rows)

    def test_valid(self):
        self.assertEqual(self.check().translation, self.canonical[5])

    def test_reject_changed_controls(self):
        for field, value in [
            ('script', 'Highlight foo'),
            ('options', 'foo:bar'),
            ('conditions', '$option == other'),
        ]:
            with self.subTest(field=field):
                previous = self.rows[2][field]
                self.rows[2][field] = value
                with self.assertRaises(ValueError):
                    self.check()
                self.rows[2][field] = previous

    def test_reject_changed_source_or_translation(self):
        for index in range(4):
            with self.subTest(index=index):
                self.rows[index]['text'] += ' drift'
                with self.assertRaises(ValueError):
                    self.check()
                self.rows[index]['text'] = self.rows[index]['text'][:-6]

    def test_reject_prior_receipt_and_canonical_drift(self):
        self.mapped['resolution']['status'] = 'verified_write'
        with self.assertRaises(ValueError):
            self.check()
        self.mapped['resolution']['status'] = 'pending'
        self.canonical = copy.copy(self.canonical)
        self.canonical[6] += ' drift'
        with self.assertRaises(ValueError):
            self.check()


if __name__ == '__main__':
    unittest.main()
