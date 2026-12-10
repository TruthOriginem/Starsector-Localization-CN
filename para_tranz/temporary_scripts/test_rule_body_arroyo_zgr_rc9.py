import json
import unittest

from para_tranz.temporary_scripts import rule_body_arroyo_zgr_rc9 as z
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class ArroyoZgrTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.w: z.Witness = json.loads(z.ROUTES.read_text(encoding='utf-8'))
        cls.stock = cls.w['controls']

    def test_manifest_uses_two_exact_old_bodies_for_three_new_targets(self) -> None:
        old, donor = (
            z.read(z.ROOT / folder / z.RULES)
            for folder in ('game data', 'localization')
        )
        rel = z.approvals(self.stock, old, donor)
        self.assertEqual(
            [src for src, _ in rel], ['ArroyoAskAboutZGR4'] * 2 + ['ZGRstartPitch10z']
        )
        self.assertEqual({a.rule_id for _, a in rel}, z.TARGETS)
        z.check_manifest(rel)
        target = 'ZGRstartPitch10mercs'
        different = self.stock | {target: self.stock[target] | {'text': 'Another.'}}
        with self.assertRaisesRegex(ReviewRequired, target):
            z.approvals(different, old, donor)

    def test_removed_omki_exclusion_and_rewired_pitch_refused(self) -> None:
        for rid, col, value in (
            ('ArroyoAskAboutZGR4noOMKI', 'conditions', z.ARROYO + '\n' + z.HINT),
            (
                'ZGRstartPitch9b',
                'script',
                '$option = zgr_makePitch11 0\nFireBest DialogOptionSelected',
            ),
        ):
            with self.subTest(rid=rid):
                changed = self.stock | {rid: self.stock[rid] | {col: value}}
                with self.assertRaisesRegex(ReviewRequired, rid):
                    z.check_fields(self.stock, changed, set())

    def test_normal_text_and_both_prior_options_require_exact_payload_and_receipts(
        self,
    ) -> None:
        current = {rid: row.copy() for rid, row in self.stock.items()}
        keys = {z.key(z.NORMAL)}
        normal = '已写入的普通邀约正文'
        current[z.NORMAL]['text'] = normal
        for a in z.pitch.read_batch().batch.approvals:
            if a.rule_id in {'ZGRstartPitch10mercs', 'ZGRstartPitch10mercsAnother'}:
                current[a.rule_id]['options'] = a.translation
                keys.add(a.key)
        z.check_previous(current, keys, normal)
        target = 'ZGRstartPitch10mercsAnother'
        with self.assertRaisesRegex(ReviewRequired, target):
            z.check_previous(current, keys - {z.key(target, 'options')}, normal)
        current[z.NORMAL]['text'] = self.stock[z.NORMAL]['text']
        with self.assertRaisesRegex(ReviewRequired, 'normal pitch'):
            z.check_previous(current, keys, normal)

    def test_receipt_does_not_authorize_old_option_priority_change(self) -> None:
        rid = 'ZGRstartPitch10mercs'
        control = self.stock[rid]
        changed = self.stock | {rid: control | {'options': '3:' + control['options']}}
        with self.assertRaisesRegex(ReviewRequired, rid):
            z.check_fields(self.stock, changed, {z.key(rid, 'options')})
