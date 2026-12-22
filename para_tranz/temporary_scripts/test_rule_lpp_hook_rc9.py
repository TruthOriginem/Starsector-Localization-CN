import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.temporary_scripts import rule_lpp_hook_rc9 as lpp
from para_tranz.temporary_scripts.rule_options_first_batch import ReviewRequired


class LppHookDialogueTest(unittest.TestCase):
    def test_witness_covers_28_targets_105_routes_and_9_holds(self) -> None:
        route, base_display, approvals, holds = lpp.load_witness()
        self.assertEqual(len(route), 105)
        self.assertEqual(len(approvals), 28)
        self.assertEqual(len(holds), 9)
        self.assertTrue(
            {a.rule_id for a in approvals}.isdisjoint(holds.keys()),
        )
        self.assertIn('lppHookProAI', holds)
        self.assertIn('lppHookCurateSegueNot', holds)
        self.assertNotIn('lppHookProAI', {a.rule_id for a in approvals})
        self.assertNotIn('lppHookCurateSegueNot', {a.rule_id for a in approvals})
        self.assertGreater(len(base_display), 0)

    def test_guard_rejects_hold_receipt_and_text_drift(self) -> None:
        route, base_display, approvals, holds = lpp.load_witness()
        stock = {rid: {'id': rid, **row} for rid, row in route.items()}
        stock |= {
            f'stub_{idx}': {
                'id': f'stub_{idx}',
                'trigger': '__OTHER__',
                'conditions': '',
                'script': '',
                'text': '',
                'options': '',
                'notes': '',
            }
            for idx in range(10627 - len(stock))
        }
        existing = {
            t: sum(1 for r in stock.values() if r['trigger'] == t) for t in lpp.BUCKETS
        }
        stubs = iter([k for k in stock if k.startswith('stub_')])
        for trig, want in lpp.BUCKETS.items():
            for _ in range(want - existing[trig]):
                stock[next(stubs)]['trigger'] = trig

        base = {
            rid: (row | base_display[rid] if rid in base_display else dict(row))
            for rid, row in stock.items()
        }
        old = {k: dict(v) for k, v in stock.items()}
        donor = {k: dict(v) for k, v in stock.items()}
        for rid, h in holds.items():
            rc8_text = h['rc8_text']
            if rc8_text is None:
                old.pop(rid, None)
            else:
                assert isinstance(rc8_text, str)
                old[rid]['text'] = rc8_text
        for a in approvals:
            donor[a.rule_id]['text'] = a.translation
            donor[a.rule_id]['options'] = base[a.rule_id]['options']

        base_keys = {
            f'rules.csv#{rid}${field}'
            for rid, patch in base_display.items()
            for field in patch
        }
        lpp.guard(
            stock,
            base,
            old,
            donor,
            base_keys,
            route,
            base_display,
            approvals,
            holds,
        )

        with self.assertRaisesRegex(ReviewRequired, 'lppHookStartAgain2'):
            lpp.guard(
                stock,
                base,
                old,
                donor,
                base_keys | {'rules.csv#lppHookStartAgain2$text'},
                route,
                base_display,
                approvals,
                holds,
            )

        with tempfile.TemporaryDirectory() as tmp:
            with lpp.MANIFEST.open(encoding='utf-8', newline='') as f:
                rows = list(csv.reader(f, delimiter='\t'))
            for r in rows[1:]:
                if r[1] == 'lppHookCurateUpload2':
                    r[4] = json.dumps('谢谢。', ensure_ascii=False)
            bad_manifest = Path(tmp) / 'bad.tsv'
            with bad_manifest.open('w', encoding='utf-8', newline='') as f:
                csv.writer(f, delimiter='\t').writerows(rows)
            _, _, bad_approvals, _ = lpp.load_witness(manifest=bad_manifest)
            bad_donor = {k: dict(v) for k, v in donor.items()}
            bad_donor['lppHookCurateUpload2']['text'] = '谢谢。'
            with self.assertRaisesRegex(ReviewRequired, 'lppHookCurateUpload2'):
                lpp.guard(
                    stock,
                    base,
                    old,
                    bad_donor,
                    base_keys,
                    route,
                    base_display,
                    bad_approvals,
                    holds,
                )


if __name__ == '__main__':
    unittest.main()
