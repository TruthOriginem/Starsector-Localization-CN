import json
import unittest

from para_tranz.temporary_scripts import rule_body_kanta_audience_rc9 as k
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class KantaAudienceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.old = k.read_table(k.ROOT / 'game data' / k.RULES)
        cls.w: k.Witness = json.loads(k.ROUTES.read_text(encoding='utf-8'))
        cls.control = {
            rid: dict(zip(k.FIELDS, fields, strict=True), text='Original body')
            for rid, fields in cls.w['rc9']['fields'].items()
        }

    def test_rc8_old_bucket_and_nested_dispatch(self) -> None:
        k.check_legacy(self.old, self.w['rc8'])
        rid = 'kdKantaFirstIntroRouteToKP'
        changed = self.old | {
            rid: self.old[rid] | {'script': '$option = kpAudience1 0'}
        }
        with self.assertRaisesRegex(ReviewRequired, 'RC8'):
            k.check_legacy(changed, self.w['rc8'])

    def test_rc9_protection_scope_token_priority_and_intercept_rejected(self) -> None:
        for rid, field, replacement in (
            (
                'kdKantaAudienceInProtLost',
                'conditions',
                '$player.everHadKantaProtection',
            ),
            (
                'kdKantaAudienceInGAATG',
                'conditions',
                '$market.gaATG_talkToKanta score:999'
                '\n$global.kd_usedNasyanToken\n!$didNashyanToken',
            ),
            (
                'gaATGkantasDenHostileOverride1',
                'conditions',
                '$fireAllTrigger == kdKantaAudienceHubOpts',
            ),
        ):
            with self.subTest(rid=rid):
                changed = self.control | {rid: self.control[rid] | {field: replacement}}
                with self.assertRaisesRegex(ReviewRequired, rid):
                    k.check_fields(
                        self.control, changed, set(self.control), {k.key(rid)}
                    )

    def test_preexisting_approved_menu_label_not_its_option_id(self) -> None:
        rid = 'kdKantaAudienceHubA'
        fields = self.control[rid]
        translated = self.control | {
            rid: fields | {'options': 'kpAudienceStart:"我寻求坎塔军阀的庇护。"'}
        }
        ids = set(self.control)
        with self.assertRaisesRegex(ReviewRequired, rid):
            k.check_fields(self.control, translated, ids, set())
        k.check_fields(self.control, translated, ids, {k.key(rid, 'options')})
        translated[rid]['options'] = translated[rid]['options'].replace(
            'kpAudienceStart', 'kpAudienceOther'
        )
        with self.assertRaisesRegex(ReviewRequired, rid):
            k.check_fields(self.control, translated, ids, {k.key(rid, 'options')})

    def test_manifest_bounds_three_distinct_old_and_new_keys(self) -> None:
        fake_stock = {}
        for src, (rid, _) in k.RELOCATED.items():
            fake_stock[rid] = self.control[rid] | {'text': self.old[src]['text']}
        donor = k.read_table(k.ROOT / 'localization' / k.RULES)
        ans = k.approvals(fake_stock, self.old, donor)
        self.assertEqual({a.key for a in ans}, set(k.mapped().values()))
        self.assertEqual(len(ans), 3)
        bad = fake_stock | {
            'kdKantaAudienceInProt': fake_stock['kdKantaAudienceInProt']
            | {'text': 'changed'}
        }
        with self.assertRaisesRegex(ReviewRequired, 'kdKantaAudienceInProt'):
            k.approvals(bad, self.old, donor)
