import csv
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_cavin_jangala import (
    CAVIN_BUCKET,
    CAVIN_FIRST,
    CAVIN_KNOWN,
    JANGALA,
    MANIFEST,
    OLD_CAVIN,
    CavinJangalaBatch,
    read_batch,
    verify_no_old_receipt,
    verify_routes,
)
from para_tranz.temporary_scripts.rule_options_first_batch import apply_batch

FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def fixture(plan: CavinJangalaBatch) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict(
            id=rid,
            trigger=w.trigger,
            conditions=w.conditions,
            script=w.script,
            options='\n'.join(f'{sel}:Existing label' for sel in w.selectors),
            text='已有正文译文',
            notes='keep',
        )
        for rid, w in plan.batch.controls.items()
    }
    for rid in plan.cavin_bucket:
        if rid not in rows:
            rows[rid] = dict.fromkeys(FIELDS, '') | {'id': rid, 'trigger': CAVIN_BUCKET}
    for a in plan.batch.approvals:
        rows[a.rule_id]['options'] = a.source
    for rid, text in plan.batch.held.items():
        rows[rid] = dict.fromkeys(FIELDS, '') | {'id': rid, 'options': text}
    rows[CAVIN_KNOWN]['options'] = plan.cavin_known_options
    rows[JANGALA]['text'] = 'before visiting the interior shrine'
    return rows


def encode(rows: dict[str, dict[str, str]]) -> str:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(rows.values())
    return stream.getvalue()


class CavinJangalaTests(unittest.TestCase):
    def test_exact_delta_and_replay(self):
        plan = read_batch()
        rows = fixture(plan)
        verify_routes(rows, plan, stock=True)
        stock = encode(rows)
        rows[JANGALA]['text'] = 'Pascal 的正文必须保持原样。'
        before = encode(rows)
        after, delta, skipped = apply_batch(before, stock, plan.batch.approvals)
        self.assertEqual(
            {r.key for r in delta},
            {f'rules.csv#{rid}$options' for rid in (CAVIN_FIRST, JANGALA)},
        )
        self.assertFalse(skipped)
        for a in plan.batch.approvals:
            rows[a.rule_id]['options'] = a.translation
        self.assertEqual(after, encode(rows))
        verify_routes(rule_rows(after), plan, stock=False)
        self.assertEqual(
            apply_batch(after, stock, plan.batch.approvals),
            (after, [], [a.key for a in plan.batch.approvals]),
        )

    def test_moved_anchor_and_other_publisher_fail_closed(self):
        plan = read_batch()
        for rid, source, message in (
            (OLD_CAVIN, CAVIN_FIRST, '旧发布者'),
            ('another', 'gaFCCavinInterruptOptions2', '触发桶'),
            ('other-menu', CAVIN_FIRST, '发布者'),
        ):
            with self.subTest(rid=rid):
                rows = fixture(plan)
                rows[rid] = rows[source] | {'id': rid}
                if rid == 'other-menu':
                    rows[rid]['trigger'] = 'OtherMenu'
                with self.assertRaisesRegex(ReviewRequired, message):
                    verify_routes(rows, plan, stock=False)
        with self.assertRaisesRegex(ReviewRequired, '旧锚'):
            verify_no_old_receipt(
                [['csv', RULES, f'rules.csv#{OLD_CAVIN}$options', 'verified_write']]
            )

    def test_condition_and_tail_changes_fail_closed(self):
        plan = read_batch()
        for rid, field, value, message in (
            (
                CAVIN_KNOWN,
                'options',
                '10:gaFC_fikenhildSiyavongInterruptA:已经认识',
                '另有台词',
            ),
            (CAVIN_FIRST, 'conditions', '$global.gaFC_knowFinlaysName', '条件'),
            (
                'gaFCFikenhildSiyavongInterruptEnd',
                'script',
                'MovePersonToMarket siyavong elsewhere true',
                '脚本',
            ),
            (
                'lppJangalaattendantVisitOutsideC',
                'conditions',
                '$option == lpp_jangalaattendantVisitOutside',
                '条件',
            ),
            (
                'lppJangalaattendantVisitOutside',
                'script',
                'FireBest WrongBucket',
                '脚本',
            ),
            ('lppJangalaShrineLeaveNoHook', 'script', 'ShowDefaultVisual', '脚本'),
        ):
            with self.subTest(rid=rid):
                rows = fixture(plan)
                rows[rid][field] = value
                with self.assertRaisesRegex(ReviewRequired, message):
                    verify_routes(rows, plan, stock=False)

    def test_manifest_cannot_swap_priority_or_action(self):
        content = MANIFEST.read_text(encoding='utf-8')
        with TemporaryDirectory() as directory:
            manifest = Path(directory) / 'options.tsv'
            for before, after in (
                (
                    '10:gaFC_fikenhildSiyavongInterruptA',
                    '11:gaFC_fikenhildSiyavongInterruptA',
                ),
                ('lpp_jangalaShrineLeaveNoHook', 'lpp_jangalaShrineLeave'),
            ):
                with self.subTest(before=before):
                    self.assertIn(before, content)
                    manifest.write_text(
                        content.replace(before, after), encoding='utf-8'
                    )
                    with self.assertRaises(ReviewRequired):
                        read_batch(manifest)


if __name__ == '__main__':
    unittest.main()
