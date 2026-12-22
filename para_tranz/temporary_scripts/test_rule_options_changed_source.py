import csv
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import RULES, ReviewRequired
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_changed_source import (
    MANIFEST,
    ChangedSourceBatch,
    read_batch,
    verify_no_old_receipts,
    verify_routes,
)
from para_tranz.temporary_scripts.rule_options_first_batch import apply_batch

FIELDS = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def fixture(plan: ChangedSourceBatch) -> dict[str, dict[str, str]]:
    rows = {
        rid: dict(
            id=rid,
            trigger=w.trigger,
            conditions=w.conditions,
            script=w.script,
            options='\n'.join(f'{v}:Label' for v in w.selectors),
            text='',
            notes='',
        )
        for rid, w in plan.batch.controls.items()
    }
    for a in plan.batch.approvals:
        rows[a.rule_id]['options'] = a.source
    for rid, cell in plan.batch.held.items():
        rows[rid] = dict.fromkeys(FIELDS, '') | {'id': rid, 'options': cell}
    return rows


def encode(rows: dict[str, dict[str, str]]) -> str:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\r\n')
    writer.writeheader()
    writer.writerows(rows.values())
    return stream.getvalue()


class ChangedSourceTests(unittest.TestCase):
    def test_only_ten_targets_and_replay(self):
        plan = read_batch()
        rows = fixture(plan)
        verify_routes(rows, plan, stock=True)
        stock = encode(rows)
        rows['ZGRfirstVisitIntro5']['text'] = '已有正文译文\n包含后续段落。'
        rows['stellarShadeDialog']['text'] = '已有根规则正文译文。'
        before = encode(rows)
        after, writes, unchanged = apply_batch(before, stock, plan.batch.approvals)
        self.assertEqual(len(writes), 10)
        self.assertEqual(unchanged, [])
        loaded = rule_rows(after)
        verify_routes(loaded, plan, stock=False)
        for rid, row in rows.items():
            self.assertEqual(loaded[rid]['text'], row['text'])
        for rid in ('stellarMirrorOpenDialog', 'stellarShadeDialog'):
            self.assertEqual(loaded[rid]['options'], '')
            self.assertNotIn(f'rules.csv#{rid}$options', {w.key for w in writes})
        self.assertEqual(
            apply_batch(after, stock, plan.batch.approvals),
            (after, [], [a.key for a in plan.batch.approvals]),
        )

    def test_control_drift_fails_closed(self):
        plan = read_batch()
        for rid, field, value, message in (
            ('stellarMirrorOpenDialog', 'options', 'stellarMirrorLeave:离开', '动作'),
            ('stellarShadeDialog', 'script', 'FireAll OtherOptions', '脚本变化'),
            (
                'stellarMirrorLeaveOpt',
                'script',
                'SetShortcut stellarMirrorLeave X',
                '脚本变化',
            ),
            ('stellarShadeLeave', 'script', 'EndConversation', '脚本变化'),
            (
                'ZGRfirstVisitIntro3b',
                'script',
                'RemoveOption ZGR_firstVisitIntro3b',
                '脚本变化',
            ),
            ('ZGRfirstVisitIntro4', 'options', 'wrong_action:Continue', '动作'),
            ('ZGRfirstVisitIntro6stand', 'script', '$standing = false 0', '脚本变化'),
            ('raoWarHero', 'options', '6:rao_warHero1:Label', '优先级'),
            ('lptOfferTextBarRich', 'options', 'contact_acceptBar:接受', '#66'),
        ):
            with self.subTest(rid=rid):
                rows = fixture(plan)
                rows[rid][field] = value
                with self.assertRaisesRegex(ReviewRequired, message):
                    verify_routes(rows, plan, stock=False)

    def test_second_publisher_receiver_or_receipt_rejected(self):
        plan = read_batch()
        rows = fixture(plan)
        rows['duplicate'] = rows['stellarMirrorLeaveOpt'] | {'options': ''}
        with self.assertRaisesRegex(ReviewRequired, '触发桶'):
            verify_routes(rows, plan, stock=False)
        rows['duplicate'] |= {
            'trigger': 'OtherMenu',
            'options': '1:stellarMirrorLeave:second:label',
        }
        with self.assertRaisesRegex(ReviewRequired, '独占发布'):
            verify_routes(rows, plan, stock=False)
        rows['duplicate'] = rows['ZGRfirstVisitIntro3b'].copy()
        with self.assertRaisesRegex(ReviewRequired, '派发候选'):
            verify_routes(rows, plan, stock=False)
        with self.assertRaisesRegex(ReviewRequired, '源/目标双写'):
            verify_no_old_receipts(
                [
                    [
                        'csv',
                        RULES,
                        'rules.csv#stellarShadeDialog$options',
                        'verified_write',
                    ],
                ]
            )

    def test_manifest_cannot_change_token_or_rao_priority(self):
        original = MANIFEST.read_text(encoding='utf-8')
        with TemporaryDirectory() as folder:
            dest = Path(folder) / 'rule-options.tsv'
            for anchor, value, message in (
                ('$post，我是', '$person，我是', '变量'),
                ('5:rao_warHero1', '6:rao_warHero1', '优先级'),
            ):
                with self.subTest(anchor=anchor):
                    self.assertIn(anchor, original)
                    dest.write_text(original.replace(anchor, value), encoding='utf-8')
                    with self.assertRaisesRegex(ReviewRequired, message):
                        read_batch(dest)


if __name__ == '__main__':
    unittest.main()
