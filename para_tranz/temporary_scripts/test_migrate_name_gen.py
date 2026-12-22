import unittest

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.migrate_name_gen import materialize

HEADER = 'name,secondary,tags,parents,frequency,reusable\r\n'


class NameMigrationTest(unittest.TestCase):
    def test_only_name_is_spliced_and_quoted(self):
        original = (
            HEADER + '"$parent $L Ring",,"ring, accretion",Diyu,1.2,false\r\n\r\n'
        )
        localized = original.replace(
            '$parent $L Ring', '$parent $L 的环,"甲"'.replace('"', '""')
        )
        written, witnesses = materialize(original, localized, original)
        self.assertEqual(written, localized)
        self.assertEqual(
            witnesses,
            [
                (
                    'line:2$name',
                    '2',
                    '$parent $L Ring',
                    '$parent $L 的环,"甲"',
                    '$parent $L 的环,"甲"',
                )
            ],
        )

    def test_changed_rc9_or_columns_are_held(self):
        original = HEADER + 'Ring,,ring,Diyu,1.2,false\r\n'
        with self.assertRaises(ReviewRequired):
            materialize(original, original, original.replace('Diyu', 'Yama'))
        with self.assertRaises(ReviewRequired):
            materialize(original, original.replace('Diyu', 'Yama'), original)

    def test_protected_names_and_variables_are_held(self):
        original = HEADER + 'Diyu,,star,,,\r\n$parent $L Ring,,ring,Diyu,,\r\n'
        with self.assertRaises(ReviewRequired):
            materialize(
                original, original.replace('Diyu,,star', '地狱,,star'), original
            )
        for value in ('  #注释', '$L $parent 圆环', '$parent $unknown 圆环', ''):
            with self.subTest(value=value), self.assertRaises(ReviewRequired):
                materialize(
                    original, original.replace('$parent $L Ring', value), original
                )

    def test_collision_across_tags_is_held(self):
        original = HEADER + 'Wheel,,ring,,,\r\nBelt,,asteroid_belt,,,\r\n'
        translated = original.replace('Wheel', '圆环').replace('Belt,,', '圆环,,')
        with self.assertRaisesRegex(ReviewRequired, '名称冲突'):
            materialize(original, translated, original)

    def test_preserve_belt_field_distinction(self):
        original = (
            HEADER + 'Asteroid Belt,,asteroid_belt,,,true\r\n'
            'Asteroid Field,,asteroid_field,,,\r\n'
        )
        localized = original.replace('Asteroid Belt', '小行星带').replace(
            'Asteroid Field', '小行星带'
        )
        output, witnesses = materialize(original, localized, original)
        self.assertEqual(
            output,
            localized.replace('小行星带,,asteroid_field', '小行星群,,asteroid_field'),
        )
        self.assertEqual(witnesses[1][-2:], ('小行星带', '小行星群'))
