import unittest

from para_tranz.temporary_scripts import rule_text_exact_rc9 as replay


class ExactTextTests(unittest.TestCase):
    def setUp(self):
        self.record = replay.read(replay.MANIFEST)[str(replay.NUMBER)]
        self.mapped = dict(zip(replay.FIELDS, self.record, strict=True))
        self.mapped['resolution'] = {
            'status': 'pending',
            'target': None,
            'additional_targets': [],
        }
        self.old = replay.CONTROL | {'text': self.record[4]}
        self.donor = replay.CONTROL | {'text': self.record[5]}
        self.stock = replay.CONTROL | {'text': self.record[6]}

    def test_exact_row_is_approved(self):
        result = replay.validate(
            self.record, self.mapped, self.old, self.donor, self.stock, self.stock
        )
        self.assertEqual(
            (result.key, result.source, result.translation),
            (replay.KEY, self.record[6], self.record[5]),
        )

    def test_rejects_changed_script_or_source(self):
        for changed in (
            self.stock | {'script': 'FireBest Other'},
            self.stock | {'text': 'changed'},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                replay.validate(
                    self.record, self.mapped, self.old, self.donor, self.stock, changed
                )

    def test_rejects_changed_disposition(self):
        self.mapped['resolution']['status'] = 'verified_write'
        with self.assertRaises(ValueError):
            replay.validate(
                self.record, self.mapped, self.old, self.donor, self.stock, self.stock
            )


if __name__ == '__main__':
    unittest.main()
