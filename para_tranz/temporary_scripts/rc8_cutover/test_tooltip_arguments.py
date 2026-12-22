"""Check the narrow addPara gate and rejection of inconsistent argument evidence."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from para_tranz.temporary_scripts.rc8_cutover import format_uses as uses
from para_tranz.temporary_scripts.rc8_cutover import tooltip_arguments as args

ONE = (
    'com/fs/starfarer/api/ui/TooltipMakerAPI#addPara#(Ljava/lang/String;F'
    'Ljava/awt/Color;[Ljava/lang/String;)Lcom/fs/starfarer/api/ui/LabelAPI;'
)
TWO = ONE.replace('[Ljava/lang/String;', 'Ljava/awt/Color;[Ljava/lang/String;')
HEADER = 'key\tldc\tcall\tcolors\tstatus\tarray\tlength\tstores\tformat\n'
ROW = 'a\t1\t15\t1\tinline\t6\t2\t10,14\twrapped_in_order\n'


class TooltipTest(unittest.TestCase):
    def test_requires_exclusive_direct_format_operand_and_exact_overload(self):
        def end(name=ONE, operand=1):
            return dict(consumer=name, operand=operand, instruction=15)

        def evidence(*terminals, **extras):
            return {'flags': [], 'terminals': list(terminals), **extras}

        cases = [
            evidence(end()),
            evidence(end(TWO)),
            evidence(end(operand=2)),
            evidence(end(ONE.replace('TooltipMakerAPI', 'Other'))),
            evidence(end(), flags=['merged']),
            evidence(end(), end(TWO)),
            evidence(end(), sharedOperandWith=['other']),
            evidence(end()),
        ]
        reviews = {
            str(i): dict(ldc=i, queue='wrapped_placeholders') for i in range(len(cases))
        }
        reviews['7']['queue'] = 'brace_structure'
        self.assertEqual(
            args.select(reviews, {str(i): e for i, e in enumerate(cases)}),
            {'0': (0, 15, 1), '1': (1, 15, 2)},
        )

    def test_distinguish_unproven_array_from_zero_and_check_slot_positions(self):
        targets = {'a': (1, 15, 1)}
        checked = args.parse_arguments(HEADER + ROW, targets)['a']
        self.assertEqual(
            checked,
            dict(
                call=15,
                colors=1,
                status='inline',
                array=6,
                length=2,
                stores=[10, 14],
                sample='wrapped_in_order',
            ),
        )
        empty = 'a\t1\t15\t1\tinline\t14\t0\t\tempty_array\n'
        self.assertEqual(
            args.parse_arguments(HEADER + empty, targets)['a']['length'], 0
        )
        for status in (
            'indirect_template',
            'indirect_array',
            'unknown_length',
            'unproven_stores',
        ):
            data = HEADER + f'a\t1\t15\t1\t{status}\t\t\t\t\n'
            self.assertNotIn('length', args.parse_arguments(data, targets)['a'])
        for bad in (
            '',
            HEADER,
            HEADER + ROW * 2,
            HEADER + empty.replace('empty_array', 'wrapped_in_order'),
            HEADER + empty.replace('14', '13'),
            HEADER + ROW.replace('wrapped_in_order', 'empty_array'),
            HEADER + ROW.replace('10,14', '9,14'),
            HEADER + ROW.replace('10,14', '11,14'),
            HEADER + ROW.replace('6\t2\t10,14', '5\t2\t9,13'),
            HEADER
            + ROW.replace('wrapped_in_order', 'literal_highlight_candidate:12:QQ=='),
            HEADER
            + ROW.replace('wrapped_in_order', 'literal_highlight_candidate:14:QQ=='),
            HEADER + ROW.replace('wrapped_in_order', 'literal_highlight_candidate:13:'),
            HEADER + ROW.replace('wrapped_in_order', 'wrapped_in_order:13:QQ=='),
            HEADER
            + ROW.replace(
                '2\t10,14\twrapped_in_order', '1\t14\tliteral_highlight_candidate'
            ),
            ROW,
            *(
                HEADER + ROW.replace(old, new)
                for old, new in (
                    ('a\t', 'b\t'),
                    ('\t15\t', '\t14\t'),
                    ('\t1\tinline', '\t2\tinline'),
                    ('10,14', '10,10'),
                    ('10,14', '14,10'),
                    ('10,14', '10,15'),
                    ('10,14', '06,14'),
                    ('10,14', '10'),
                    ('inline', 'indirect_array'),
                    ('wrapped_in_order', 'approved'),
                )
            ),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                args.parse_arguments(bad, targets)

    def test_no_partial_results_when_second_probe_fails(self):
        reviews = {
            'a': dict(
                owner='C',
                method='f',
                descriptor='()V',
                ldc=1,
                queue='wrapped_placeholders',
            )
        }
        edges = uses._HEADER + f'\na\t1\t1\t15\t1\t{ONE}\t\tfalse\n'
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(uses, '_probe', side_effect=[edges, HEADER]),
        ):
            with self.assertRaisesRegex(ValueError, 'Missing tooltip evidence'):
                uses.trace(
                    'cp',
                    Path('test.jar'),
                    Path(tmp),
                    reviews,
                    {'a': {'translation': '{%s}'}},
                )
        self.assertNotIn('uses', reviews['a'])

    @unittest.skipUnless(
        os.getenv('RC8_PROBE_CLASSPATH'), 'requires compiled RC8 probe'
    )
    def test_jdk_array_from_real_interface_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            fixture = work / 'Fixture.java'
            fixture.write_text(
                """package com.fs.starfarer.api.ui;
                interface LabelAPI {}
                interface TooltipMakerAPI {
                    LabelAPI addPara(String text, float pad, java.awt.Color color,
                                     String... args);
                }
                public class Fixture {
                    public static void show(TooltipMakerAPI tip) {
                        tip.addPara("{%s} 一半 ", 0f, null, "20", "一半");
                    }
                }""",
                encoding='utf-8',
            )
            subprocess.run(
                [
                    'javac',
                    '-encoding',
                    'UTF-8',
                    '--release',
                    '17',
                    '-d',
                    tmp,
                    str(fixture),
                ],
                check=True,
            )
            jar = work / 'test.jar'
            owner = 'com/fs/starfarer/api/ui/Fixture'
            with ZipFile(jar, 'w') as zipfile:
                zipfile.write(work / (owner + '.class'), owner + '.class')
            key = 'test.jar#000001'
            review: dict = dict(
                owner=owner,
                method='show',
                descriptor='(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;)V',
                ldc=1,
                queue='wrapped_placeholders',
            )
            result = uses.trace(
                os.environ['RC8_PROBE_CLASSPATH'],
                jar,
                work,
                {key: review},
                {key: dict(translation='{%s} 一半 ')},
            )
            self.assertEqual(
                result['tooltipArguments'], {'literal_highlight_candidate': 1}
            )
            self.assertEqual(review['uses']['tooltipArguments']['length'], 2)
            self.assertEqual(review['uses']['tooltipArguments']['literal'], '一半')
