import unittest

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import ExportRejected
from para_tranz.temporary_scripts.export_rc9_rule_draft import (
    APOSTROPHE_BYTES,
    RECHECK,
    REVIEW_NOTES,
    REVISIONS,
    check_disjoint,
    normalized_cell,
    verify_review,
    verify_review_note,
)
from para_tranz.utils.util import String


class TestRuleDraft(unittest.TestCase):
    def test_duplicate_receipt_and_nonempty_rejected(self) -> None:
        item = String(
            key='rules.csv#example$text',
            original='Sample',
            translation='',
            stage=0,
            context='版本：0.98.5a-RC9 词条格式：v2',
        )
        check_disjoint([item], set())
        with self.assertRaises(ExportRejected):
            check_disjoint([item, item], set())
        with self.assertRaises(ExportRejected):
            check_disjoint([item], {item.key})
        item.translation = '已有内容'
        with self.assertRaises(ExportRejected):
            check_disjoint([item], set())

    def test_review_requires_pending_history_and_unmodified_target(self) -> None:
        for index, (suffix, target, note) in (REVISIONS | RECHECK).items():
            key = 'rules.csv#' + suffix
            changed = index in REVISIONS
            source = 'Previous wording' if changed else target
            prior = dict(
                key=key,
                original=source,
                translation='旧译',
                stage=5 if index in (7717, 8476) else 1,
            )
            row = dict(
                key=key,
                kind='csv',
                path='data/campaign/rules.csv',
                source=source,
                translation='旧译',
                target=target,
                resolution={'status': 'pending'},
                status='changed_source'
                if changed
                else 'review_rule_action_or_markup'
                if suffix.endswith('$script')
                else 'same_key_same_source_candidate',
            )
            if index in APOSTROPHE_BYTES:
                prior['original'] = row['target'] = row['source'] = (
                    target + "'" * APOSTROPHE_BYTES[index]
                )
                source = target = target + '\udc92' * APOSTROPHE_BYTES[index]
            args = prior, source, '旧译', target, target
            with self.subTest(index=index):
                self.assertEqual(verify_review(row, *args, index=index), (key, note))
                for bad in (
                    dict(status='missing_key'),
                    dict(target='drift'),
                    dict(translation='drift'),
                    dict(resolution={'status': 'verified_write'}),
                    dict(source='drift'),
                ):
                    with self.assertRaises(ExportRejected):
                        verify_review(row | bad, *args, index=index)

    def test_review_note_guards_and_boundaries(self) -> None:
        self.assertEqual(normalized_cell('\udc93sample\udc94'), '"sample"')
        self.assertEqual(len(REVIEW_NOTES), 98)
        self.assertEqual(len({suffix for suffix, _ in REVIEW_NOTES.values()}), 98)
        self.assertTrue(REVIEW_NOTES.keys().isdisjoint(REVISIONS | RECHECK))
        for index, (suffix, note) in REVIEW_NOTES.items():
            with self.subTest(index=index):
                rid, field = suffix.split('$')
                key = 'rules.csv#' + suffix
                changed = field != 'text'
                target = 'Revised' if changed else 'Same'
                previous = dict(
                    key=key,
                    original='Same',
                    translation='旧译',
                    stage=5 if index == 809 else 1,
                )
                row = dict(
                    key=key,
                    kind='csv',
                    path='data/campaign/rules.csv',
                    source='Same',
                    translation='旧译',
                    target=target,
                    status='changed_source'
                    if changed
                    else 'same_key_same_source_candidate',
                    resolution=dict(
                        status='pending', target=None, additional_targets=[]
                    ),
                )
                stock = {
                    'id': rid,
                    field: target,
                    'trigger': 'PickGreeting',
                    'conditions': '',
                }
                args = index, row, previous, {field: 'Same'}, {field: '旧译'}, stock
                self.assertEqual(verify_review_note(*args, stock), (key, note))
                with self.assertRaises(ExportRejected):
                    verify_review_note(
                        index,
                        row,
                        previous | {'stage': 1 if index == 809 else 5},
                        *args[3:],
                        stock,
                    )
                if index in (4937, 7466):
                    quoted = row | dict(source='Same"', target='Same"')
                    prior = previous | dict(original='Same"')
                    source = {field: 'Same\udc94'}
                    target_row = stock | source
                    params = index, quoted, prior, source, args[4]
                    self.assertEqual(
                        verify_review_note(*params, target_row, target_row), (key, note)
                    )
                    with self.assertRaises(ExportRejected):
                        verify_review_note(*params, stock, stock)
                for drift in (
                    {field: 'Changed'},
                    {'trigger': 'Other'},
                    {'conditions': '$global.isDevMode'},
                ):
                    with self.assertRaises(ExportRejected):
                        verify_review_note(*args, stock | drift)
                for drift in (
                    dict(translation='串改'),
                    dict(source='Other'),
                    dict(resolution=dict(status='verified_write')),
                ):
                    with self.assertRaises(ExportRejected):
                        verify_review_note(index, row | drift, *args[2:], stock)
