import csv
import io
import json
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_options_first_batch import (
    Approval,
    read_rules_file,
)
from para_tranz.temporary_scripts.rule_options_same_source import (
    MANIFEST,
    Batch,
    read_batch,
    write_layer,
)
from para_tranz.temporary_scripts.rule_options_transaction import (
    Witness,
    read_freighter_approval,
)


class SameSourceOptionsTests(unittest.TestCase):
    @staticmethod
    def fixture_rows():
        def row(rid, trigger, conditions='', script='', text='', options=''):
            return dict(
                id=rid,
                trigger=trigger,
                conditions=conditions,
                script=script,
                text=text,
                options=options,
            )

        freighter = read_freighter_approval()
        stock = {
            r['id']: r
            for r in (
                row(
                    'leave',
                    'PopulateOptions',
                    '$canLeave',
                    'SetShortcut end ESCAPE',
                    options='100:end:Leave',
                ),
                row('listen', 'PopulateOptions', options='ask:"Ask $playerName"'),
                row('end', 'DialogOptionSelected', '$option == end', 'DismissDialog'),
                row(
                    'endToMenu',
                    'DialogOptionSelected',
                    '$option == end score:100\n$leaveGoesToMenu',
                    'unset $leaveGoesToMenu\nFireAll PopulateOptions',
                ),
                row(
                    'answer',
                    'DialogOptionSelected',
                    '$option == ask',
                    text='Already translated separately',
                    options='2:next:Continue',
                ),
                row('lptOfferTextBarRich', 'PopulateOptions', options='offer:Accept'),
                row(freighter.rule_id, 'PopulateOptions', options=freighter.source),
            )
        }
        baseline = {
            **stock,
            'answer': {
                **stock['answer'],
                'text': '前批正文',
                'options': '2:next:前批选项',
            },
            freighter.rule_id: {
                **stock[freighter.rule_id],
                'options': freighter.translation,
            },
        }
        approved = [
            Approval(
                'rules.csv#leave$options', 'leave', '100:end:Leave', '100:end:离开'
            ),
            Approval(
                'rules.csv#listen$options',
                'listen',
                'ask:"Ask $playerName"',
                'ask:"询问 $playerName"',
            ),
        ]
        controls = {
            rid: Witness(
                stock[rid]['trigger'],
                stock[rid]['conditions'],
                stock[rid]['script'],
                selectors,
            )
            for rid, selectors in (
                ('leave', ['100:end']),
                ('listen', ['ask']),
                ('end', []),
                ('endToMenu', []),
                ('answer', ['2:next']),
            )
        }
        batch = Batch(
            approved,
            controls,
            {'end': ['end', 'endToMenu'], 'ask': ['answer']},
            {'lptOfferTextBarRich': 'offer:Accept'},
        )
        prior = [
            ['csv', RULES, freighter.key, 'verified_write'],
            ['csv', RULES, 'rules.csv#answer$text', 'verified_write'],
            ['csv', RULES, 'rules.csv#answer$options', 'verified_write'],
            ['txt', 'data/other.txt', 'other.txt#text', 'verified_write'],
        ]
        return stock, baseline, batch, prior

    @staticmethod
    def csv_bytes(rows):
        with io.StringIO(newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=next(iter(rows.values())).keys())
            writer.writeheader()
            writer.writerows(rows.values())
            writer.writerow({'id': '#comment', 'script': 'leave this CSV record alone'})
            return stream.getvalue().encode('utf-8')

    @contextmanager
    def layer(self):
        stock_rows, base_rows, batch, prior = self.fixture_rows()
        with TemporaryDirectory() as name:
            root = Path(name)
            stock = root / 'stock' / 'rules.csv'
            stock.parent.mkdir()
            stock.write_bytes(self.csv_bytes(stock_rows))
            base = root / 'base'
            rules = base / 'overlay' / RULES
            rules.parent.mkdir(parents=True)
            rules.write_bytes(self.csv_bytes(base_rows))
            (base / 'overlay' / 'data/other.txt').write_bytes(b'\xff untouched \r\n')
            (base / 'verified-mapped.json').write_text(
                json.dumps(prior), encoding='utf-8'
            )
            yield root, stock, base, rules, base_rows, batch, prior

    @staticmethod
    def write(base, stock, out, batch):
        return write_layer(
            base, stock, out, batch, base_size=4, base_rules={'options': 2, 'text': 1}
        )

    def test_real_manifest_pins_twenty_options_and_fixed_witness(self):
        batch = read_batch()
        self.assertEqual(
            (len(batch.approvals), len(batch.routes), len(batch.controls)), (20, 17, 40)
        )
        self.assertNotIn('lptOfferTextBarRich', {a.rule_id for a in batch.approvals})
        manifest = MANIFEST.read_text(encoding='utf-8')
        with TemporaryDirectory() as name:
            altered = Path(name) / 'manifest.tsv'
            changes = (
                ('$playerName。', '$otherName。', '变量'),
                ('2:ome_convEnd:结束谈话', '3:ome_convEnd:结束谈话', '优先级'),
            )
            for source, replacement, message in changes:
                with self.subTest(source=source):
                    self.assertIn(source, manifest)
                    altered.write_text(
                        manifest.replace(source, replacement), encoding='utf-8'
                    )
                    with self.assertRaisesRegex(ReviewRequired, message):
                        read_batch(altered)

    def test_exact_csv_and_whole_layer_replay(self):
        with self.layer() as (root, stock, base, rules, rows, batch, prior):
            out, again = root / 'out', root / 'again'
            self.assertEqual(self.write(base, stock, out, batch), (2, 0, 6))
            self.assertEqual(self.write(out, stock, again, batch), (0, 2, 6))
            expected = {rid: row.copy() for rid, row in rows.items()}
            for a in batch.approvals:
                expected[a.rule_id]['options'] = a.translation
            self.assertEqual(
                (out / 'overlay' / RULES).read_bytes(), self.csv_bytes(expected)
            )
            self.assertEqual(rules.read_bytes(), self.csv_bytes(rows))
            delta = [['csv', RULES, a.key, 'verified_write'] for a in batch.approvals]
            self.assertEqual(
                json.loads((out / 'result.json').read_text(encoding='utf-8')), delta
            )
            self.assertEqual(
                json.loads((again / 'result.json').read_text(encoding='utf-8')), []
            )
            ledger = 'verified-mapped.json'
            self.assertEqual(
                json.loads((out / ledger).read_text(encoding='utf-8')), prior + delta
            )
            self.assertEqual((out / ledger).read_bytes(), (again / ledger).read_bytes())
            paths = {'data/other.txt', RULES}
            for tree in (out / 'overlay', again / 'overlay'):
                self.assertEqual(
                    {
                        p.relative_to(tree).as_posix()
                        for p in tree.rglob('*')
                        if p.is_file()
                    },
                    paths,
                )
                self.assertEqual(
                    (tree / 'data/other.txt').read_bytes(), b'\xff untouched \r\n'
                )
                self.assertEqual((tree / RULES).read_bytes(), self.csv_bytes(expected))

    def test_control_drift_fails_closed_before_creating_output(self):
        cases = (
            ('leave', 'options', '100:end:Wrong original', '不符原版', True),
            ('leave', 'options', '100:other:Leave', '动作', False),
            ('leave', 'options', '99:end:Leave', '优先级', False),
            ('leave', 'conditions', '$otherCondition', '触发、条件或脚本', False),
            ('end', 'script', 'RemoveCommodity credits 100', '触发、条件或脚本', False),
            ('answer', 'options', '3:next:前批选项', '优先级', False),
            ('lptOfferTextBarRich', 'options', 'offer:接受', '#66 暂挂', False),
            ('leave', 'conditions', '$option != end', '派发候选或顺序', False),
        )
        for rid, field, value, message, use_stock in cases:
            with (
                self.subTest(value=value),
                self.layer() as (
                    root,
                    stock,
                    base,
                    rules,
                    rows,
                    batch,
                    _prior,
                ),
            ):
                if use_stock:
                    original = read_rules_file(stock)
                    stock.write_bytes(
                        original.replace('100:end:Leave', value).encode('utf-8')
                    )
                else:
                    rows[rid] = {**rows[rid], field: value}
                    rules.write_bytes(self.csv_bytes(rows))
                with self.assertRaisesRegex(ReviewRequired, message):
                    self.write(base, stock, root / 'out', batch)
                self.assertFalse((root / 'out').exists())

    def test_competing_receiver_order_and_partial_ledger(self):
        with self.layer() as (root, stock, base, rules, rows, batch, prior):
            extra = {**rows['end'], 'id': 'competitor'}
            for changed in (
                {**rows, 'competitor': extra},
                {'endToMenu': rows['endToMenu'], **rows},
            ):
                rules.write_bytes(self.csv_bytes(changed))
                with self.assertRaisesRegex(ReviewRequired, '派发候选或顺序'):
                    self.write(base, stock, root / 'out', batch)
            rules.write_bytes(self.csv_bytes(rows))
            bad = [['csv', RULES, batch.approvals[0].key, 'verified_write']]
            (base / 'verified-mapped.json').write_text(
                json.dumps(prior + bad), encoding='utf-8'
            )
            with self.assertRaisesRegex(ReviewRequired, '台账与实际选项不符'):
                self.write(base, stock, root / 'out', batch)
            self.assertFalse((root / 'out').exists())

    def test_layer_missing_prior_file_fails_closed(self):
        with self.layer() as (root, stock, base, _rules, _rows, batch, _prior):
            (base / 'overlay' / 'data/other.txt').unlink()
            with self.assertRaisesRegex(ReviewRequired, '输入层台账不完整'):
                self.write(base, stock, root / 'out', batch)
            self.assertFalse((root / 'out').exists())


if __name__ == '__main__':
    unittest.main()
