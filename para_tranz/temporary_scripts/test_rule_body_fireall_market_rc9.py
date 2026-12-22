import csv
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts import rule_body_fireall_market_rc9 as market
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class FireAllMarketTest(unittest.TestCase):
    def test_review_is_only_for_literal_approved_texts(self):
        witness = market.read_witness()
        graph = market.read_graph()
        keys = {a.rule_id for a in market.read_approvals()}
        self.assertEqual(
            keys, {rid for f in witness['families'].values() for rid in f['ids']}
        )
        self.assertEqual(
            graph['roots'].keys() - keys,
            {'LKEvirensKillSedgeBrute2B-A', 'LKEvirensKillSedgeBrute2B-B'},
        )

    def test_reject_duplicate_body_keys_and_template(self):
        with TemporaryDirectory() as temp:
            manifest = Path(temp) / 'batch.tsv'
            original = market.MANIFEST.read_text(encoding='utf-8').splitlines(
                keepends=True
            )
            sample = io.StringIO(newline='')
            csv.writer(sample, delimiter='\t', lineterminator='\n').writerow(
                ['rules.csv#example$text', '"Old"', '"$market"']
            )
            for rows in (
                original[:-1] + [original[1]],
                original[:-1] + [sample.getvalue()],
            ):
                manifest.write_text(''.join(rows), encoding='utf-8')
                with self.assertRaises(ReviewRequired):
                    market.read_approvals(manifest)

    def check_path(self, *, add_unverified=False, escape_cycle=False):
        rows = {
            'root': {'conditions': '$option == choose', 'script': 'FireAll safe'},
            'parent': {'conditions': '$market.id == mazalot', 'script': ''},
            'otherwise': {'conditions': '$option == other', 'script': ''},
        }
        proof: market.Root = {
            'market': 'mazalot',
            'target': 'safe',
            'anchors': ['parent'],
        }
        graph = {'root': ['otherwise', 'parent'], 'otherwise': ['parent'], 'parent': []}
        publishers = {'choose': ['parent'], 'other': ['parent']}
        references = {'choose': ['otherwise']}
        if add_unverified:
            references['choose'].append('external')
        if escape_cycle:
            graph['otherwise'] = ['otherwise']
            publishers['other'] = ['otherwise']
        return market.check_market_path(
            rows, 'root', proof, graph, publishers, references, {}
        )

    def test_closed_market_path(self):
        self.assertEqual(self.check_path(), {'root', 'otherwise', 'parent'})

    def test_extra_option_publisher_rejected(self):
        with self.assertRaisesRegex(ReviewRequired, '完整上游路径漂移'):
            self.check_path(add_unverified=True)

    def test_branch_cycle_without_market_parent_rejected(self):
        with self.assertRaisesRegex(ReviewRequired, '无法追溯'):
            self.check_path(escape_cycle=True)
