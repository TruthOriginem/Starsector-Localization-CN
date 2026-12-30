"""Jar 显示文字的例外只适用于已核实的键和标记变化。"""

import unittest
import warnings

from para_tranz.jar_loader.v3_snapshot import (
    _Site,
    _validate_translations,
    _warn_display,
)

_EXPLORING = 'While exploring $aOrAn $nameInText, your crews found '


class DisplayWarningsTest(unittest.TestCase):
    def test_localized_display_labels(self) -> None:
        for number, original, translation in (
            (3828, '<none>', '<未指定>'),
            (3829, '<press a key>', '<按一个键来指定按键>'),
            (4869, ' [off]', ' [关闭]'),
            (4870, ' [on]', ' [开启]'),
            (4871, ' [on]', ' [开启]'),
            (4872, ' [off]', ' [关闭]'),
            (5056, '<empty slot>', '<空槽位>'),
        ):
            key = f'starfarer_obf.jar#{number:06}'
            with self.subTest(key=key), warnings.catch_warnings():
                warnings.simplefilter('error')
                _warn_display(key, original, translation)
                with self.assertWarnsRegex(UserWarning, '变量或标签'):
                    _warn_display(key, original, translation.strip(' <>[]'))

    def test_character_shortcut_requires_both_states_and_initial_title(self):
        base, plus, normal = (f'starfarer_obf.jar#{n:06}' for n in (4994, 5042, 5043))
        labels = {base: '角色技能', plus: '角色技能 [C] +', normal: '角色技能 [C]'}
        sites = {
            key: _Site(key, 'owner', 'method', '()V', 0, original, '')
            for key, original in (
                (base, 'Character'),
                (plus, 'Character +'),
                (normal, 'Character'),
            )
        }
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            _validate_translations(sites, labels)
        for edits in ({base: '人物'}, {plus: '角色技能 [K] +'}, {normal: '角色技能'}):
            with (
                self.subTest(edits=edits),
                self.assertWarnsRegex(UserWarning, '变量或标签'),
            ):
                _validate_translations(sites, labels | edits)
        with self.assertWarnsRegex(UserWarning, '变量或标签'):
            _validate_translations(sites, {normal: labels[normal]})

    def test_unreviewed_label_changes_warn(self) -> None:
        for key, original, translation in (
            ('starfarer.api.jar#003828', '<none>', '<未指定>'),
            ('starfarer_obf.jar#003828', '<b>', '<未指定>'),
            ('starfarer_obf.jar#004869', ' [on]', ' [开启]'),
            ('starfarer_obf.jar#004870', ' [on]', ' [关闭]'),
            ('starfarer_obf.jar#005056', '<empty slot>', '<空槽位>$extra'),
            ('starfarer_obf.jar#005042', 'Character +', '角色技能 [C] +'),
            ('starfarer_obf.jar#005043', 'Character', '角色技能 [C]'),
        ):
            with (
                self.subTest(key=key),
                self.assertWarnsRegex(UserWarning, '变量或标签'),
            ):
                _warn_display(key, original, translation)

    def test_only_salvage_article_can_be_omitted(self) -> None:
        for number in (5880, 5926, 5999):
            key = f'starfarer.api.jar#{number:06}'
            with self.subTest(key=key), warnings.catch_warnings():
                warnings.simplefilter('error')
                _warn_display(key, _EXPLORING, '在探索一处$nameInText时')

        key = 'starfarer.api.jar#005880'
        for site, original, translation in (
            ('starfarer.api.jar#005881', _EXPLORING, '$nameInText'),
            ('starfarer_obf.jar#005880', _EXPLORING, '$nameInText'),
            (key, '$aOrAn $other', '$other'),
            (key, '$nameInText and $aOrAn', '$nameInText'),
            (key, _EXPLORING, '在探索时'),
            (key, _EXPLORING, '$nameInText$extra'),
            (key, _EXPLORING, '$nameInText$nameInText'),
            (key, _EXPLORING + '$aOrAn', '$nameInText'),
            (key, _EXPLORING + '$other', '$nameInText'),
            (key, _EXPLORING + '<b>[C]</b>', '$nameInText'),
        ):
            with (
                self.subTest(site=site, original=original, translation=translation),
                self.assertWarnsRegex(UserWarning, '变量或标签'),
            ):
                _warn_display(site, original, translation)

    def test_omitting_article_does_not_hide_special_characters(self) -> None:
        with self.assertWarnsRegex(UserWarning, '含特殊字符'):
            _warn_display('starfarer.api.jar#005880', _EXPLORING, '$nameInText\u200b')
