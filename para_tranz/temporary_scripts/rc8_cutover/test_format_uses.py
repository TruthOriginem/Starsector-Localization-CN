import base64
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc8_cutover.format_uses import parse_uses, trace

HEADER = 'key\tldc\tfrom\tuse\toperand\tconsumer\tforward_to\tmerged'


def site(ldc=1, owner='Owner', method='method', descriptor='()V'):
    return dict(ldc=ldc, owner=owner, method=method, descriptor=descriptor)


def row(key='a', ldc=1, start=1, use=2, arg=0, consumer='sink', via='', join='false'):
    return '\t'.join(map(str, (key, ldc, start, use, arg, consumer, via, join)))


def evidence(*rows):
    return '\n'.join((HEADER, *rows)) + '\n'


class ParseUsesTest(unittest.TestCase):
    def test_paths_flags_and_sorted_terminals(self):
        result = parse_uses(
            evidence(
                row(use=4, consumer='java/lang/StringBuilder#append#', via=5),
                row(start=5, use=9, arg=1, consumer='z', join='true'),
                row(use=3, consumer='java/lang/String#format#'),
            ),
            {'a': site()},
        )['a']
        self.assertEqual(
            result['flags'],
            [
                'builder',
                'merged',
                'multiple_terminals',
                'string_format',
            ],
        )
        self.assertEqual(
            result['terminals'],
            [
                dict(instruction=3, operand=0, consumer='java/lang/String#format#'),
                dict(instruction=9, operand=1, consumer='z'),
            ],
        )

    def test_builder_order_is_not_proved_by_shared_allocation(self):
        read = 'java/lang/StringBuilder#toString#()Ljava/lang/String;'
        result = parse_uses(
            evidence(
                row(use=6, consumer='java/lang/StringBuilder#append#', via=0),
                row(start=0, use=3, consumer=read, via=3),
                row(start=0, use=7, consumer=read, via=7),
            ),
            {'a': site()},
        )
        self.assertIn('builder_multiple_reads', result['a']['flags'])

    def test_string_comparison(self):
        result = parse_uses(
            evidence(row(consumer='java/lang/String#equals#(Ljava/lang/Object;)Z')),
            {'a': site()},
        )
        self.assertEqual(result['a']['flags'], ['string_comparison'])

    def test_cycles_unknown_and_convergence(self):
        results = parse_uses(
            evidence(
                row(via=3),
                row(use=4, via=5),
                row(start=3, use=6, via=7),
                row(start=5, use=6, via=7, join='true'),
                row(start=7, use=8, via=3),
                row('b', 10, '', '', '', 'unknown', '', ''),
            ),
            {'a': site(), 'b': site(10)},
        )
        self.assertEqual(
            results['a'], dict(flags=['merged', 'no_terminal'], terminals=[])
        )
        self.assertEqual(
            results['b'], dict(flags=['no_terminal', 'unknown'], terminals=[])
        )

    def test_shared_operand_requires_same_method_and_operand(self):
        reviews = {
            'a': site(),
            'b': site(2),
            'c': site(3, method='other'),
            'd': site(4, owner='Other'),
            'e': site(5, descriptor='(I)V'),
            'f': site(6),
        }
        rows = [
            row(k, v['ldc'], v['ldc'], 20, int(k == 'f')) for k, v in reviews.items()
        ]
        results = parse_uses(evidence(*rows), reviews)
        self.assertEqual(results['a']['sharedOperandWith'], ['b'])
        self.assertEqual(results['b']['sharedOperandWith'], ['a'])
        for key in 'cdef':
            self.assertNotIn('sharedOperandWith', results[key])

    def test_rejects_invalid_evidence(self):
        invalid = [
            ('bad header\n', {'a': site()}),
            (evidence('too\tfew'), {'a': site()}),
            (evidence(row('b')), {'a': site()}),
            (evidence(row(ldc=2)), {'a': site()}),
            (evidence(row(ldc='01')), {'a': site()}),
            (evidence(row(start='-1')), {'a': site()}),
            (evidence(row(use='１')), {'a': site()}),
            (evidence(row(arg='00')), {'a': site()}),
            (evidence(row(via='-1')), {'a': site()}),
            (evidence(row(join='yes')), {'a': site()}),
            (evidence(row(consumer='')), {'a': site()}),
            (evidence(row(consumer='unknown')), {'a': site()}),
            (evidence(row(), row(consumer='other')), {'a': site()}),
            (evidence(row(start=9)), {'a': site()}),
            (evidence(), {'a': site()}),
            (
                evidence(row(), row('a', 1, '', '', '', 'unknown', '', '')),
                {'a': site()},
            ),
            (
                evidence(row('a', 1, '', '', '', 'unknown', '', ''), row()),
                {'a': site()},
            ),
        ]
        for text, reviews in invalid:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_uses(text, reviews)


class TraceTest(unittest.TestCase):
    def test_empty_reviews_skips_java(self):
        with patch('subprocess.run') as run:
            self.assertEqual(
                trace('cp', Path('jar'), Path('missing'), {}, {}), {'verifiedLoads': 0}
            )
            run.assert_not_called()

    def test_request_and_results(self):
        reviews = {'b': site(2), 'a': site()}
        resolved = {'a': {'translation': '中文\n译文'}, 'b': {'translation': 'ok'}}
        output = evidence(row('a'), row('b', 2, 2)).encode('utf-8')
        with tempfile.TemporaryDirectory() as temp, patch('subprocess.run') as run:
            work = Path(temp)
            run.return_value = subprocess.CompletedProcess([], 0, stdout=output)
            result = trace('classpath', Path('shadow.jar'), work, reviews, resolved)
            request = (
                (work / 'format-sites.tsv').read_text(encoding='utf-8').splitlines()
            )
            self.assertEqual([line.split('\t')[0] for line in request], ['a', 'b'])
            self.assertEqual(
                base64.b64decode(request[0].split('\t')[-1]).decode('utf-8'),
                '中文\n译文',
            )
            args, kwargs = run.call_args
            self.assertEqual(
                args[0][-2:], ['shadow.jar', str(work / 'format-sites.tsv')]
            )
            self.assertIn('-Dfile.encoding=UTF-8', args[0])
            self.assertEqual(
                kwargs, dict(stdout=subprocess.PIPE, check=True, timeout=180)
            )
        self.assertEqual(result, dict(verifiedLoads=2, flags={}, sharedOperand=2))
        self.assertEqual(reviews['a']['uses']['sharedOperandWith'], ['b'])
        self.assertEqual(reviews['b']['uses']['sharedOperandWith'], ['a'])

    def test_failures_do_not_attach_partial_results(self):
        reviews = {'a': site(), 'b': site(2)}
        resolved = {k: {'translation': 'text'} for k in reviews}
        with tempfile.TemporaryDirectory() as temp, patch('subprocess.run') as run:
            work = Path(temp)
            for output in (evidence(row()).encode(), b'\xff'):
                run.return_value = subprocess.CompletedProcess([], 0, stdout=output)
                with self.subTest(output=output), self.assertRaises(ValueError):
                    trace('cp', Path('jar'), work, reviews, resolved)
                self.assertTrue(all('uses' not in site for site in reviews.values()))
            run.side_effect = subprocess.CalledProcessError(1, 'java')
            with self.assertRaises(subprocess.CalledProcessError):
                trace('cp', Path('jar'), work, reviews, resolved)
            self.assertTrue(all('uses' not in site for site in reviews.values()))

    def test_invalid_request_rejected_before_java(self):
        with tempfile.TemporaryDirectory() as temp, patch('subprocess.run') as run:
            with self.assertRaises(ValueError):
                trace(
                    'cp',
                    Path('jar'),
                    Path(temp),
                    {'a\tb': site()},
                    {'a\tb': {'translation': 'x'}},
                )
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
