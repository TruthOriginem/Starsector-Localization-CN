import unittest

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import ExportRejected
from para_tranz.temporary_scripts.export_rc9_rule_draft import (
    APOSTROPHE_BYTES,
    RECHECK,
    REVISIONS,
    check_disjoint,
    verify_review,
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
