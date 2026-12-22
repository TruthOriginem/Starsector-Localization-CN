import csv
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import apply_batch
from para_tranz.temporary_scripts.rule_options_shrine_dialogue import (
    BAIRD_RECEIVER,
    MANIFEST,
    ZGR_OTHER,
    ShrineDialogueBatch,
    read_batch,
    verify_routes,
)

FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def fixture(plan: ShrineDialogueBatch, *, stock: bool) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict(
            id=rid,
            trigger=w.trigger,
            conditions=w.conditions,
            script=w.script,
            options='\n'.join(f'{sel}:Existing label' for sel in w.selectors),
            text=plan.anchors.get(rid, '') if stock else '已有正文译文\n保留原样。',
            notes='keep',
        )
        for rid, w in (plan.batch.controls | {BAIRD_RECEIVER: plan.baird}).items()
    }
    # Preserve actual ordering of known receiver and trigger-bucket lists.
    for group in (*plan.batch.routes.values(), *plan.gilead_buckets.values()):
        for rid in group:
            rows[rid] = rows.pop(rid)
    if not stock:
        rows[BAIRD_RECEIVER]['script'] = plan.baird_layer_script
    rows[ZGR_OTHER]['options'] = (
        plan.zgr_stock_options if stock else plan.zgr_layer_options
    )
    for a in plan.batch.approvals:
        rows[a.rule_id]['options'] = a.source
    for rid, cell in plan.batch.held.items():
        rows[rid] = dict.fromkeys(FIELDS, '') | {'id': rid, 'options': cell}
    return rows


def csv_text(rows: dict[str, dict[str, str]]) -> str:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(rows.values())
    return stream.getvalue()


class ShrineDialogueTests(unittest.TestCase):
    def test_nine_fields_and_byte_exact_replay(self):
        plan = read_batch()
        stock, base = fixture(plan, stock=True), fixture(plan, stock=False)
        verify_routes(stock, plan, stock=True)
        verify_routes(base, plan, stock=False)
        before, original = csv_text(base), csv_text(stock)
        after, delta, skipped = apply_batch(before, original, plan.batch.approvals)
        self.assertEqual(len(delta), 9)
        self.assertEqual(skipped, [])
        expected = {a.rule_id: a.translation for a in plan.batch.approvals}
        for rid, translation in expected.items():
            base[rid]['options'] = translation
        self.assertEqual(after, csv_text(base))
        verify_routes(rule_rows(after), plan, stock=False)
        self.assertEqual(
            apply_batch(after, original, plan.batch.approvals),
            (after, [], [a.key for a in plan.batch.approvals]),
        )

    def test_control_and_protected_sibling_drift_fails_closed(self):
        plan = read_batch()
        for rid, field, value, message in (
            (
                'lppJangalaFirstVisit1',
                'script',
                '$market.didFirstShrineVisit = false',
                '脚本',
            ),
            (
                'lppJangalaVisitAgain',
                'conditions',
                '$option == lpp_jangalaVisitStart',
                '条件',
            ),
            (
                'lppGileadShrineVisitAgainEndB1',
                'script',
                'FireBest OtherBucket',
                '脚本',
            ),
            (
                'lppGileadPilgrimageEndOption',
                'options',
                '3:lpp_gileadShrineVisitStart:Label',
                '优先级',
            ),
            (
                BAIRD_RECEIVER,
                'script',
                plan.baird_layer_script + '\nAdjustRep -10',
                '脚本',
            ),
            (
                'bairdIntro7',
                'script',
                'SetTooltip bairdIntro_scylla "Scylla Coureuse"',
                '脚本',
            ),
            ('bairdIntro_archiveCheckOutro1', 'conditions', '', '条件'),
            (ZGR_OTHER, 'options', 'ZGR_postGADHOimply1:错写另一处', '另一条台词'),
            (ZGR_OTHER, 'conditions', '!$didGADHOtalk', '条件'),
            ('lptOfferTextBarRich', 'options', 'contact_acceptBar:接受', '#66'),
        ):
            with self.subTest(rid=rid, field=field):
                rows = fixture(plan, stock=False)
                rows[rid][field] = value
                with self.assertRaisesRegex(ReviewRequired, message):
                    verify_routes(rows, plan, stock=False)
        rows = fixture(plan, stock=True)
        rows['gaATGcontactYaribay1']['text'] = 'new premise'
        with self.assertRaisesRegex(ReviewRequired, 'RC9 正文'):
            verify_routes(rows, plan, stock=True)

    def test_unknown_publishers_receivers_and_bucket_members_rejected(self):
        plan = read_batch()
        for rid, delta, message in (
            ('lppGileadShrineVisitAgainEndB1', {}, '后继触发桶'),
            ('lppJangalaVisitAgain', {}, '派发候选'),
            (
                'lppJangalaVisitOptionCheckMission',
                {'trigger': 'AnotherMenu'},
                '发布规则集合',
            ),
        ):
            with self.subTest(rid=rid):
                rows = fixture(plan, stock=False)
                rows['duplicate'] = rows[rid] | delta | {'id': 'duplicate'}
                with self.assertRaisesRegex(ReviewRequired, message):
                    verify_routes(rows, plan, stock=False)

    def test_manifest_cannot_restore_old_priority_or_brace(self):
        original = MANIFEST.read_text(encoding='utf-8')
        with TemporaryDirectory() as folder:
            target = Path(folder) / 'options.tsv'
            for anchor, value in (
                ('21:lpp_gileadShrineVisitStart', '3:lpp_gileadShrineVisitStart'),
                ('Kallichore 的档案？', 'Kallichore 的档案}？'),
                ('gaATG_contactYaribay2a', 'different_action'),
            ):
                with self.subTest(anchor=anchor):
                    self.assertIn(anchor, original)
                    target.write_text(original.replace(anchor, value), encoding='utf-8')
                    with self.assertRaises(ReviewRequired):
                        read_batch(target)


if __name__ == '__main__':
    unittest.main()
