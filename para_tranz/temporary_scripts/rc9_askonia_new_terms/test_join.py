"""Askonia 独立表合流的边界与可选真数据回归。"""

from __future__ import annotations

import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from para_tranz.utils.util import String

from .join import (
    NOTICE_EN,
    NOTICE_ZH,
    SIYAVONG_DONORS,
    _index,
    _notice,
    _promote_notices,
    _transfer,
    build,
    check_partition,
)


class TestJoin(unittest.TestCase):
    def test_notice_control_and_receipts(self) -> None:
        before = 'AdjustRepActivePerson 1\n' + NOTICE_EN + '\nFireAll PopulateOptions'
        self.assertEqual(_notice(before), before.replace(NOTICE_EN, NOTICE_ZH))
        for changed in (
            '#' + before.splitlines()[1],
            before + '\n' + NOTICE_EN,
            'FireAll X',
        ):
            with self.assertRaises(ValueError):
                _notice(changed)
        stock = {(rid,): {'script': before} for rid in SIYAVONG_DONORS}
        self.assertEqual(_promote_notices({}, [], stock, stock, None, {}, {}), 0)
        key = 'rules.csv#' + SIYAVONG_DONORS[0] + '$script'
        receipts = [['csv', 'data/campaign/rules.csv', key, 'verified_write']]
        with self.assertRaises(ValueError):
            _promote_notices({}, receipts, stock, stock, None, {}, {})

    def test_partition(self) -> None:
        draft = String('a', 'New', '', 0, '版本：0.98.5a-RC9 词条格式：v2\n')
        hold = replace(draft, key='A')
        write = replace(draft, key='b', stage=1, translation='继续')
        expected = {'a': 'New', 'A': 'New', 'b': 'New'}
        check_partition(expected, [draft], [write], [hold])
        for invalid in (
            [],
            [draft],
            [hold, hold],
            [replace(hold, stage=1)],
            [replace(hold, original='Changed')],
            [replace(hold, translation='旧译')],
            [replace(hold, context='版本：0.98-RC8 词条格式：v2\n')],
        ):
            with self.assertRaises(ValueError):
                check_partition(expected, [draft], [write], invalid)
        with self.assertRaises(ValueError):
            _index([{'target_key': 'a'}] * 2)

    def test_tripad_handler_and_label(self) -> None:
        source = String(
            'rules.csv#gaDHOhookStart$options',
            'gaDHO_hook0:"Patch it through to my TriPad."',
            'gaDHO_hook0:"帮我转到我的 TriPad 上。"',
            1,
        )
        row = {
            'trigger': 'MarketPostDock',
            'text': 'message for you',
            'options': 'sdsw_joveContact2-1:"Patch it through to my TriPad."',
        }
        handlers = {'sdsw_joveContact2-1'}
        self.assertEqual(
            _transfer(source, row, handlers),
            'sdsw_joveContact2-1:"帮我转到我的 TriPad 上。"',
        )
        with self.assertRaises(ValueError):
            _transfer(source, row, set())
        for changed in (
            {'trigger': 'DEV'},
            {'text': 'Unrelated'},
            {'options': row['options'] + '!'},
        ):
            with self.assertRaises(ValueError):
                _transfer(source, row | changed, handlers)

    def test_donor_only_contributes_the_exact_line(self) -> None:
        source = String(
            'rules.csv#GAPZArroyoKelise3$options',
            'other:Leave\ncutCommLink:Cut the comms',
            'other:离开\ncutCommLink:切断通讯',
            1,
        )
        row = {
            'trigger': 'DialogOptionSelected',
            'options': 'cutCommLink:Cut the comms',
        }
        self.assertEqual(_transfer(source, row, set()), 'cutCommLink:切断通讯')
        with self.assertRaises(ValueError):
            _transfer(source, row | {'options': 'other:Cut the comms'}, set())
        with self.assertRaises(ValueError):
            _transfer(replace(source, translation='cutCommLink:切断通讯'), row, set())

    @unittest.skipUnless(
        all(
            os.environ.get('RC9_ASKONIA_' + key) for key in ('CORE', 'LAYER', 'FORMAL')
        ),
        '未指定独立表集成输入',
    )
    def test_joined_native(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            args = [
                Path(os.environ['RC9_ASKONIA_' + key])
                for key in ('CORE', 'LAYER', 'FORMAL')
            ]
            report = build(*args, output=Path(d) / 'joined')
            n = report['comm_notices']
            self.assertIn(n, (0, 3))
            self.assertEqual(
                report['fields'], {'options': 729, 'text': 4, 'script': 2 + n}
            )
            self.assertEqual(report['diff_count'], 735 + n)
            self.assertEqual(report['visible'], 7160)
            self.assertEqual(report['review'], 15 - n)
            self.assertEqual(report['reverse_restore_diff_count'], 0)
