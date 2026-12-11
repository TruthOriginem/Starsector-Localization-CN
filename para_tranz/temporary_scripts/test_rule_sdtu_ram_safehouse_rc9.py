import unittest
from dataclasses import replace

from para_tranz.temporary_scripts import rule_sdtu_ram_safehouse_rc9 as srs
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


def _synthetic_tables():
    items = srs.read_manifest()
    stock = {item.rule_id: dict(item.stock_row) for item in items}
    for oid, pubs in srs.EXPECTED_PUBLISHERS.items():
        for pub in pubs:
            if pub not in stock:
                stock[pub] = {
                    'id': pub,
                    'trigger': '__PUB__',
                    'conditions': '',
                    'script': '',
                    'text': '',
                    'options': f'{oid}:Stub',
                    'notes': '',
                }
            elif f'{oid}:' not in stock[pub]['options']:
                existing_opts = stock[pub]['options']
                stock[pub]['options'] = (
                    f'{existing_opts}\n{oid}:Stub' if existing_opts else f'{oid}:Stub'
                )
    for idx in range(10627 - len(stock)):
        rid = f'stub_{idx}'
        stock[rid] = {
            'id': rid,
            'trigger': '__OTHER__',
            'conditions': '',
            'script': '',
            'text': '',
            'options': '',
            'notes': '',
        }
    existing = {
        t: sum(1 for r in stock.values() if r['trigger'] == t) for t in srs.BUCKETS
    }
    stubs = iter([k for k in stock if k.startswith('stub_')])
    for trig, want in srs.BUCKETS.items():
        for _ in range(want - existing[trig]):
            stock[next(stubs)]['trigger'] = trig

    base = {k: dict(v) for k, v in stock.items()}
    old = {k: dict(v) for k, v in stock.items()}
    donor = {k: dict(v) for k, v in stock.items()}
    for item in items:
        old[item.rule_id][item.field] = item.rc8_source
        donor[item.rule_id][item.field] = item.rc8_translation
    return items, stock, base, old, donor


class SdtuRamSafehouseTest(unittest.TestCase):
    def test_manifest_counts_and_hold_item(self) -> None:
        items = srs.read_manifest()
        migrates = [i for i in items if i.action == 'migrate']
        holds = [i for i in items if i.action == 'hold']
        self.assertEqual(len(items), 32)
        self.assertEqual(len(migrates), 31)
        self.assertEqual(sum(1 for i in migrates if i.field == 'text'), 30)
        self.assertEqual(sum(1 for i in migrates if i.field == 'options'), 1)
        self.assertEqual([h.key for h in holds], ['rules.csv#sdtuRamSafehouse5$text'])
        self.assertIsNone(holds[0].candidate_zh)
        self.assertIn('Horacio Caden}', holds[0].rc8_translation)
        self.assertIn(
            'SetTextHighlights "Oxana Hyder"',
            next(i for i in migrates if i.rule_id == 'sdtuRamSafehouse4').stock_row[
                'script'
            ],
        )

    def test_guard_passes_and_rejects_hold_and_drift(self) -> None:
        items, stock, base, old, donor = _synthetic_tables()
        approvals, holds = srs.guard(stock, base, old, donor, set(), items)
        self.assertEqual(len(approvals), 31)
        self.assertEqual(len(holds), 1)

        with self.assertRaisesRegex(ReviewRequired, 'sdtuRamSafehouse5'):
            srs.guard(
                stock,
                base,
                old,
                donor,
                {'rules.csv#sdtuRamSafehouse5$text'},
                items,
            )

        bad_items = [
            replace(
                i,
                candidate_zh=i.candidate_zh.replace('Oxana Hyder', '某人')
                if i.candidate_zh is not None
                else None,
            )
            if i.rule_id == 'sdtuRamSafehouse4'
            else i
            for i in items
        ]
        with self.assertRaisesRegex(ReviewRequired, 'Oxana Hyder'):
            srs.guard(stock, base, old, donor, set(), bad_items)

        bad_opt_items = [
            replace(
                i,
                candidate_zh='sdtu_ramSafehouse10-9:坐下\nsdtu_ramSafehouse10-3:站起',
            )
            if i.key == 'rules.csv#sdtuRamSafehouse10$options'
            else i
            for i in items
        ]
        with self.assertRaisesRegex(ReviewRequired, '连字符选项'):
            srs.guard(stock, base, old, donor, set(), bad_opt_items)


if __name__ == '__main__':
    unittest.main()
