"""Small, isolated examples for translation transfer decisions."""

import unittest

from para_tranz.temporary_scripts.rc9_id_lifecycle.transfer import decide

KEY = 'starfarer.api.jar#000001'
OTHER_KEY = 'starfarer.api.jar#000002'
OTHER_JAR = 'starfarer_obf.jar#000001'
SOURCE = {'key': KEY, 'original': 'Hello', 'translation': '你好', 'stage': 3}


class TransferTest(unittest.TestCase):
    def decide(
        self,
        source=SOURCE,
        key=KEY,
        original='Hello',
        *,
        relation='same_use',
        safe=True,
    ):
        return decide(source, key, original, relation=relation, safe=safe)

    def test_inherit_all_valid_stages_and_empty_translation(self):
        for stage in (-1, 0, 1, 2, 3, 5, 9):
            for translation in ('', '你好'):
                with self.subTest(stage=stage, translation=translation):
                    source = SOURCE | {'stage': stage, 'translation': translation}
                    self.assertEqual(
                        self.decide(source),
                        {
                            'key': KEY,
                            'original': 'Hello',
                            'translation': translation,
                            'stage': stage,
                            'decision': 'inherit',
                        },
                    )
                    self.assertEqual(source['translation'], translation)

    def test_changed_source_and_hold(self):
        for safe in (True, False):
            with self.subTest(safe=safe):
                result = self.decide(original='Hello!', safe=safe)
                self.assertEqual(
                    (result['decision'], result['translation'], result['stage']),
                    ('changed_source', '', 0),
                )
        for args in (
            {'safe': False},
            {'relation': 'unresolved'},
            {'relation': 'unresolved', 'original': 'Hello!'},
        ):
            with self.subTest(args=args):
                result = self.decide(**args)
                self.assertEqual(
                    (result['decision'], result['translation'], result['stage']),
                    ('hold', '', 0),
                )

    def test_fresh_relations(self):
        for source, key, relation in (
            (SOURCE, OTHER_KEY, 'changed_use'),
            (SOURCE, OTHER_JAR, 'cross_jar'),
            (None, KEY, 'new'),
        ):
            for safe in (False, True):
                with self.subTest(relation=relation, safe=safe):
                    result = self.decide(source, key, relation=relation, safe=safe)
                    self.assertEqual(
                        result,
                        {
                            'key': key,
                            'original': 'Hello',
                            'translation': '',
                            'stage': 0,
                            'decision': 'fresh',
                        },
                    )

    def test_rejects_false_relationships(self):
        cases = (
            (SOURCE, OTHER_KEY, 'same_use'),
            (SOURCE, OTHER_JAR, 'same_use'),
            (SOURCE, OTHER_KEY, 'unresolved'),
            (SOURCE, KEY, 'changed_use'),
            (SOURCE, OTHER_JAR, 'changed_use'),
            (SOURCE, KEY, 'cross_jar'),
            (SOURCE, OTHER_KEY, 'cross_jar'),
            (SOURCE, KEY, 'new'),
            (None, KEY, 'same_use'),
            (None, KEY, 'unresolved'),
            (None, KEY, 'changed_use'),
            (None, KEY, 'cross_jar'),
        )
        for source, key, relation in cases:
            with self.subTest(source=source, key=key, relation=relation):
                with self.assertRaises(ValueError):
                    self.decide(source, key, relation=relation)

    def test_invalid_inputs(self):
        for key in (
            'x.jar#1',
            'x.jar#１２３４５６',
            '../x.jar#000001',
            'x.jar#000001\n',
            'x.jar#000001#000002',
            '\ud800.jar#000001',
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.decide(key=key)
        for value in (True, False, -2, 4, 8, 10, '1', None):
            with self.subTest(stage=value), self.assertRaises(ValueError):
                self.decide(SOURCE | {'stage': value})
        for source in (
            SOURCE | {'key': 'bad'},
            SOURCE | {'translation': '\ud800'},
            SOURCE | {'original': '\ud800'},
            {},
            [],
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.decide(source)
        for kwargs in (
            {'original': '\ud800'},
            {'relation': 'unknown'},
            {'relation': None},
            {'safe': 1},
            {'safe': None},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.decide(**kwargs)


if __name__ == '__main__':
    unittest.main()
