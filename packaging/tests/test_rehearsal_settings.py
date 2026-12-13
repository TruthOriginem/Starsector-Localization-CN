import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rehearsal_settings as settings  # noqa: E402


def fixture(newline='\n'):
    text = """{
    # "cjkMode":false,
    "cjkMode": false, # keep comment
    "showCNTranslationCredits":false,
    "custom": "a # { [ string",
    "designTypeColors":{
        "Common":[1,2,3,4], # original
    },
}
"""
    return text.replace('\n', newline).encode('utf-8')


def translated():
    palette = ''.join(
        f'        "{name}":[1,2,3,4],\n' for name in sorted(settings._PALETTE)
    )
    return fixture().replace(
        b'        "Common"', palette.encode('utf-8') + b'        "Common"'
    )


class SettingsPatchTest(unittest.TestCase):
    def test_minimal_preserving_patch_and_idempotence(self):
        player = fixture().replace(b'"custom":', b'"customFlag":false,\n    "custom":')
        source = translated()
        result = settings.patch_settings(player, source)
        expected = player.replace(b'"cjkMode": false', b'"cjkMode": true').replace(
            b'"showCNTranslationCredits":false', b'"showCNTranslationCredits":true'
        )
        inserted = result.replace(expected.split(b'"designTypeColors":{\n')[0], b'', 1)
        palette, remaining = inserted.split(b'        "Common"', 1)
        self.assertEqual(len(palette.splitlines()) - 1, 24)
        self.assertEqual(
            b'        "Common"' + remaining,
            expected.split(b'"designTypeColors":{\n')[1],
        )
        self.assertEqual(result, settings.patch_settings(result, source))

    def test_preserves_existing_custom_chinese_color(self):
        player = fixture().replace(
            b'        "Common"',
            '        "普通":[9,8,7,6], # player\n        "Common"'.encode(),
        )
        result = settings.patch_settings(player, translated())
        self.assertIn('"普通":[9,8,7,6], # player'.encode(), result)
        self.assertEqual(result.count('"普通"'.encode()), 1)

    def test_crlf_and_bom(self):
        player = b'\xef\xbb\xbf' + fixture('\r\n')
        result = settings.patch_settings(player, translated())
        self.assertTrue(result.startswith(b'\xef\xbb\xbf'))
        self.assertNotIn(b'\n', result.replace(b'\r\n', b''))
        self.assertEqual(result, settings.patch_settings(result, translated()))

    def test_rejects_ambiguous_or_unsupported_player(self):
        cases = [
            fixture().replace(
                b'"cjkMode": false,', b'"cjkMode": false,\n    "cjkMode":true,'
            ),
            fixture().replace(b'"cjkMode": false,', b'"cjkMode": 1,'),
            fixture().replace(
                b'"designTypeColors":{',
                b'"designTypeColors":{} ,\n    "designTypeColors":{',
            ),
            fixture().replace(
                b'"Common":[1,2,3,4],',
                b'"Common":[1,2,3,4],\n        "Common":[1,2,3,4],',
            ),
            fixture().replace(b'"Common":[1,2,3,4],', b'"Common":[1,2,3,999],'),
            fixture().replace(b'"Common":[1,2,3,4],', b'"Common":[1,2,3,4]'),
            fixture().replace(b'    },', b'    },\n    "nested":{'),
            fixture().replace(b'\n', b'\r\n', 1),
            fixture() + b'\xff',
        ]
        for player in cases:
            with self.subTest(player=player), self.assertRaises(ValueError):
                settings.patch_settings(player, translated())

    def test_rejects_hidden_and_duplicate_root_keys(self):
        cases = [
            fixture().replace(
                b'"custom": "a # { [ string",',
                b'"custom": "a # { [ string", "cjkMode": false,',
            ),
            fixture().replace(
                b'"custom": "a # { [ string",',
                b'"custom": {"inner": 1}, "cjkMode": false,',
            ),
            fixture().replace(
                b'"custom": "a # { [ string",',
                b'"custom": {\n        "inner": 1,\n    }, "cjkMode": false,',
            ),
            fixture().replace(
                b'"custom": "a # { [ string",',
                b'"custom": [\n        1,\n    ], "showCNTranslationCredits": false,',
            ),
            fixture().replace(
                b'"cjkMode": false,', b'"cjkMode": false,\n    "cjkMode": false,'
            ),
            fixture().replace(
                b'"showCNTranslationCredits":false,',
                b'"showCNTranslationCredits":false,\n'
                b'    "showCNTranslationCredits":true,',
            ),
        ]
        for player in cases:
            with self.subTest(player=player), self.assertRaises(ValueError):
                settings.patch_settings(player, translated())

    def test_ignores_keys_in_comments_strings_and_nested_values(self):
        player = fixture().replace(
            b'"custom": "a # { [ string",',
            b'"custom": {"cjkMode": false, "text": "colon: # \\"cjkMode\\": false"}, '
            b'# "cjkMode": false, "showCNTranslationCredits": false,',
        )
        result = settings.patch_settings(player, translated())
        self.assertIn(b'"cjkMode": true, # keep comment', result)
        self.assertIn(b'"custom": {"cjkMode": false', result)
        self.assertIn(b'# "cjkMode": false, "showCNTranslationCredits": false,', result)
        self.assertEqual(result, settings.patch_settings(result, translated()))

    def test_rejects_incomplete_or_duplicate_source(self):
        source = translated()
        name = sorted(settings._PALETTE)[0]
        entry = f'        "{name}":[1,2,3,4],\n'.encode()
        for invalid in (
            source.replace(entry, b''),
            source.replace(entry, entry + entry),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                settings.patch_settings(fixture(), invalid)


if __name__ == '__main__':
    unittest.main()
