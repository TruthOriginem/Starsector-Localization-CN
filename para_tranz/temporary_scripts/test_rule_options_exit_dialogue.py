import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.temporary_scripts.rule_options_exit_dialogue import MANIFEST, read_batch
from para_tranz.temporary_scripts.rule_options_same_source import Batch, verify_controls


def fixture(batch: Batch) -> dict[str, dict[str, str]]:
    rows = {
        rid: {
            'trigger': w.trigger,
            'conditions': w.conditions,
            'script': w.script,
            'options': '\n'.join(f'{selector}:Menu label' for selector in w.selectors),
        }
        for rid, w in batch.controls.items()
    }
    for a in batch.approvals:
        rows[a.rule_id]['options'] = a.source
    for rid, cell in batch.held.items():
        rows[rid] = {'conditions': '', 'options': cell}
    return rows


class ExitDialogueTests(unittest.TestCase):
    def test_exact_scope_and_replay(self):
        batch = read_batch()
        rows = fixture(batch)
        self.assertEqual(len(batch.approvals), 12)
        self.assertEqual(sum(a.source.count('\n') + 1 for a in batch.approvals), 13)
        self.assertTrue(
            {'sdBarRaidEnd', 'sdBarRaidLeave', 'contactConvEnd'}
            <= batch.controls.keys()
        )
        self.assertTrue(
            {'sdBarRaidEnd', 'sdBarRaidLeave'}.isdisjoint(
                a.rule_id for a in batch.approvals
            )
        )
        verify_controls(rows, batch, stock=True)
        for a in batch.approvals:
            rows[a.rule_id]['options'] = a.translation
        verify_controls(rows, batch, stock=False)
        with self.assertRaisesRegex(ReviewRequired, '不符原版'):
            verify_controls(rows, batch, stock=True)

    def test_no_delta_if_a_witnessed_boundary_changes(self):
        batch = read_batch()
        for rid, field, value, message in (
            (
                'gaVIPWorkingForKanta2',
                'script',
                'MakeOtherFleetGoAway true',
                '脚本变化',
            ),
            ('PLArmadaCynicalYes', 'conditions', '$option == other', '条件'),
            ('contactConvEnd', 'script', 'EndConversation', '脚本变化'),
            ('sdBarRaidEnd', 'options', '100:sdbr_end2:Leave', '优先级'),
            ('sdBarRaidLeave', 'script', 'RemoveCommodity credits 100', '脚本变化'),
            ('lptOfferTextBarRich', 'options', 'contact_acceptBar:接受', '#66'),
        ):
            with self.subTest(rid=rid):
                rows = fixture(batch)
                rows[rid][field] = value
                with self.assertRaisesRegex(ReviewRequired, message):
                    verify_controls(rows, batch, stock=False)
        rows = fixture(batch)
        rows['competingHub'] = rows['contactConvEnd'].copy()
        with self.assertRaisesRegex(ReviewRequired, '派发候选或顺序'):
            verify_controls(rows, batch, stock=False)

    def test_manifest_rejects_variable_loss_and_option_swap(self):
        manifest = MANIFEST.read_text(encoding='utf-8')
        with TemporaryDirectory() as name:
            dest = Path(name) / 'altered.tsv'
            for anchor, replacement, message in (
                ('$playerName。', '$personName。', '变量'),
                ('goToGA_barEvent1a:', 'unknown1a:', '动作'),
            ):
                with self.subTest(anchor=anchor):
                    self.assertIn(anchor, manifest)
                    dest.write_text(
                        manifest.replace(anchor, replacement), encoding='utf-8'
                    )
                    with self.assertRaisesRegex(ReviewRequired, message):
                        read_batch(dest)


if __name__ == '__main__':
    unittest.main()
