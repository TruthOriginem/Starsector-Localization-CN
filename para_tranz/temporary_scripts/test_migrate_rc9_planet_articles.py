import json
import unittest

from para_tranz.temporary_scripts.migrate_rc9_planet_articles import IDS, materialize


class TestPlanetArticles(unittest.TestCase):
    def setUp(self) -> None:
        self.source = (
            '  {\r\n'
            + ',\r\n'.join(
                f'    "{key}": {{"name": "an", "aOrAn": "an"}}' for key in IDS
            )
            + '\r\n}\r\n'
        )
        self.old_translation = self.source.replace('"aOrAn": "an"', '"aOrAn": "一颗"')

    def test_preserves_names_and_line_endings(self) -> None:
        base = self.source.replace('"name": "an"', '"name": "已有中文"')
        self.assertEqual(
            materialize(self.source, self.old_translation, self.source, base),
            base.replace('"aOrAn": "an"', '"aOrAn": "一颗"'),
        )

    def test_refuses_unrelated_explicit_article(self) -> None:
        stock = json.loads(self.source)
        stock['terran'] = {'aOrAn': 'an'}
        with self.assertRaisesRegex(ValueError, '键集'):
            materialize(
                self.source, self.old_translation, json.dumps(stock), self.source
            )

    def test_refuses_overwriting_migrated_or_other_translation(self) -> None:
        for translated, baseline in (
            (self.source, self.source),
            (self.old_translation, self.old_translation),
        ):
            with (
                self.subTest(translated=translated),
                self.assertRaisesRegex(ValueError, '漂移'),
            ):
                materialize(self.source, translated, self.source, baseline)
