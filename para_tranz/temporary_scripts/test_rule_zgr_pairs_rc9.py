import copy
import unittest
from unittest.mock import patch

from para_tranz.temporary_scripts import rule_body_arroyo_zgr_rc9 as z
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class ZgrPairGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.pairs = z.pair_data()
        self.stock = {
            rid: {
                'trigger': 'trigger',
                'conditions': 'condition',
                'options': '',
                'script': f['script']['source'],
                'text': f['text']['source'],
            }
            for rid, f in self.pairs.items()
        }
        self.receipts = {z.key(r, f) for r in self.pairs for f in ('script', 'text')}
        self.current = copy.deepcopy(self.stock)
        for rid, fields in self.pairs.items():
            for field, payload in fields.items():
                self.current[rid][field] = payload['translation']

    def test_baseline_both_pairs_and_independent_pairs(self) -> None:
        z.check_pairs(self.stock, self.stock, set())
        z.check_pairs(self.stock, self.current, self.receipts)
        for rid in self.pairs:
            current = copy.deepcopy(self.stock)
            current[rid] = self.current[rid]
            z.check_pairs(
                self.stock, current, {z.key(rid, f) for f in ('script', 'text')}
            )

    def test_partial_payloads_and_receipts_rejected(self) -> None:
        for rid in self.pairs:
            for field in ('script', 'text'):
                with self.subTest(rid=rid, field=field):
                    current = copy.deepcopy(self.current)
                    current[rid][field] = self.stock[rid][field]
                    with self.assertRaises(ReviewRequired):
                        z.check_pairs(self.stock, current, self.receipts)
                    with self.assertRaises(ReviewRequired):
                        z.check_pairs(
                            self.stock,
                            self.current,
                            self.receipts - {z.key(rid, field)},
                        )
        with self.assertRaises(ReviewRequired):
            z.check_pairs(self.stock, self.current, set())
        with self.assertRaises(ReviewRequired):
            z.check_pairs(self.stock, self.stock, self.receipts)

    def test_payload_and_control_changes_rejected(self) -> None:
        for rid in self.pairs:
            for field in ('script', 'text', 'trigger', 'conditions', 'options'):
                with self.subTest(rid=rid, field=field):
                    current = copy.deepcopy(self.current)
                    current[rid][field] += ' changed'
                    with self.assertRaises(ReviewRequired):
                        z.check_pairs(self.stock, current, self.receipts)

    def test_held_options_require_exact_translation_and_receipt(self) -> None:
        plan = z.pitch.read_batch()
        old, donor = (
            z.read(z.ROOT / folder / z.RULES)
            for folder in ('game data', 'localization')
        )
        stock = {rid: {'options': value} for rid, value in plan.batch.held.items()}
        current = copy.deepcopy(stock)
        current[z.LPT]['options'] = z.LPT_TRANSLATION
        for rid in ('ArroyoAskAboutZGR4found', 'ArroyoAskAboutZGR4noOMKI'):
            current[rid]['options'] = donor['ArroyoAskAboutZGR4']['options']
            self.assertEqual(
                stock[rid]['options'], old['ArroyoAskAboutZGR4']['options']
            )
        keys = {z.key(r, 'options') for r in current}
        with patch.object(z.pitch, 'verify_routes'):
            z.verify_pitch_current(stock, current, plan, keys)
            for rid in current:
                with self.subTest(rid=rid):
                    with self.assertRaises(ReviewRequired):
                        z.verify_pitch_current(
                            stock, current, plan, keys - {z.key(rid, 'options')}
                        )
                    altered = copy.deepcopy(current)
                    altered[rid]['options'] += 'x'
                    with self.assertRaises(ReviewRequired):
                        z.verify_pitch_current(stock, altered, plan, keys)
            changed = copy.deepcopy(stock)
            changed[z.LPT]['options'] += 'x'
            with self.assertRaises(ReviewRequired):
                z.verify_pitch_current(changed, current, plan, keys)


if __name__ == '__main__':
    unittest.main()
