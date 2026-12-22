import unittest

from ss_tool import installer_settings as settings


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


class SettingsInspectionTest(unittest.TestCase):
    def test_bom_crlf_comments_and_nested_keys(self):
        self.assertEqual(
            settings.design_type_lines(b'\xef\xbb\xbf' + fixture('\r\n')), []
        )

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
                settings.design_type_lines(player)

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
                settings.design_type_lines(player)
