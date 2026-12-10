"""Test the isolated RC9 follow-up without writing any game or repository inputs."""

import json
import os
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from para_tranz.temporary_scripts import migrate_nonrule_followup as followup
from para_tranz.temporary_scripts.migrate_data_batch import ReviewRequired
from para_tranz.utils.mapping import PARA_TRANZ_MAP, CsvMapItem


class NonruleFollowupTest(unittest.TestCase):
    def test_ledger_only_approved_entries_write(self):
        entries = followup.read_followup()
        self.assertEqual(set(entries), set(range(1, 65)))
        self.assertEqual(sum(bool(e.translation) for e in entries.values()), 42)
        for number in (50, 51, 55, 63, 64):
            self.assertNotIn(entries[number].status, followup.WRITE)
            self.assertFalse(entries[number].translation)

    def test_reject_v6_and_duplicate_key(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            path = base / 'overlay/data/sample.csv'
            path.parent.mkdir(parents=True)
            path.touch()
            row = ['csv', 'data/sample.csv', 'sample.csv#test$text', 'verified_write']
            ledger = base / 'verified-mapped.json'
            ledger.write_text(json.dumps([row]), encoding='utf-8')
            with self.assertRaisesRegex(ReviewRequired, '13,017'):
                followup.read_base(base)
            ledger.write_text(json.dumps([row, row]), encoding='utf-8')
            with self.assertRaisesRegex(ReviewRequired, '台账条目无效'):
                followup.read_base(base)

    def test_incomplete_prior_layer_is_rejected_before_starting_java(self):
        placeholder = Path('not-used')
        with patch.object(followup, 'compile_scanner') as scanner:
            with self.assertRaisesRegex(ReviewRequired, '缺上一批 32 条'):
                followup.verify_prior(
                    placeholder,
                    placeholder,
                    placeholder,
                    placeholder,
                    set(),
                    placeholder,
                )
            scanner.assert_not_called()

    def test_buy_sell_and_markup_guards(self):
        entries = followup.read_followup()
        for number, corrupt in (
            (33, '目标舰船受到的所有来源伤害均提高 {{30%}}}。'),
            (34, entries[34].translation.replace('600', '601')),
            (34, entries[34].translation.replace('单位/秒', '单位/分')),
            (59, '购买%s需花费 %d 星币。'),
            (60, '出售{%s}可获得 %s 星币。'),
            (10, '范围 {%s}，减速 {%s}。'),
        ):
            with self.subTest(number=number, corrupt=corrupt):
                followup.verify_format(entries[number])
                with self.assertRaises(ReviewRequired):
                    followup.verify_format(
                        replace(entries[number], translation=corrupt)
                    )

    def test_highlight_must_match_the_actual_body_once(self):
        prefix = '$.fleetInteractionDialog.'

        def screen(enemy: str, disengage: str) -> dict[str, str]:
            return {
                prefix + 'playerDisruptedEnemy': enemy,
                prefix + 'highlghtDisruptedEnemy': '脱离',
                prefix + 'playerTooLargeToDisengage': '规模太大，请脱离。',
                prefix + 'highlightTooLarge': '规模太大',
                prefix + 'highlightDisengage': disengage,
            }

        base = screen('You can leave.', '回收并脱离')
        final = screen('可以回收并脱离。', '脱离')
        followup.verify_highlights(base, base, final)
        for bad in (
            screen('可以回收并脱离。', '回收并脱离'),
            screen('脱离！脱离！', '脱离'),
        ):
            with self.assertRaisesRegex(ReviewRequired, '未唯一命中'):
                followup.verify_highlights(base, base, bad)

    def test_only_target_token_changes_and_drift_fails_closed(self):
        e = followup.read_followup()[1]
        (item,) = (
            m for m in PARA_TRANZ_MAP if isinstance(m, CsvMapItem) and m.path == e.path
        )
        header = ','.join(['id', *item.text_column_names]) + '\r\n'

        def example(name: str, secondary: str) -> str:
            # Build a small CSV using the same real map and field IDs as the batch.
            values = {'name': name}
            fields = [values.get(column, '') for column in item.text_column_names]
            other = [secondary if c == 'name' else '' for c in item.text_column_names]
            return (
                header
                + 'extreme_tectonic_activity,'
                + ','.join(fields)
                + '\r\n'
                + 'untouched,'
                + ','.join(other)
                + '\r\n'
            )

        old, zh, rc9 = (
            example(name, 'unchanged') for name in (e.old, e.localized, e.vanilla)
        )
        before = example(e.vanilla, '现有译文')
        result, changes = followup.edit_file(e.path, item, (old, zh, rc9, before), [e])
        self.assertEqual(result, example(e.translation, '现有译文'))
        self.assertEqual([c['key'] for c in changes], [e.key])
        with self.assertRaisesRegex(ReviewRequired, '目标字节'):
            drift = before.replace(e.vanilla, '"' + e.vanilla + '"')
            followup.edit_file(e.path, item, (old, zh, rc9, drift), [e])

    def test_static_witness_absent_or_reordered_is_rejected(self):
        followup.nearby('first\nsecond\nthird', 3, 'first', 'second', 'third')
        for mutated in ('first\nthird\nsecond', 'first\nsecond\nother'):
            with self.assertRaisesRegex(ReviewRequired, '调用点变动'):
                followup.nearby(mutated, 3, 'first', 'second', 'third')

    def test_replay_against_checked_layer(self):
        pointer = os.getenv('STARSECTOR_FOLLOWUP_POINTER')
        core = os.getenv('STARSECTOR_FOLLOWUP_RC9')
        if not pointer or not core:
            self.skipTest('设置 STARSECTOR_FOLLOWUP_POINTER 和 STARSECTOR_FOLLOWUP_RC9')
        base = Path(Path(pointer).read_text(encoding='utf-8').strip())
        root, rc9 = followup.REPO, Path(core)
        prior, _ = followup.read_base(base)
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'layer'
            self.assertEqual(
                followup.replay(
                    root / 'original', root / 'localization', rc9, Path(pointer), output
                ),
                (42, 13059),
            )

            def load(name: str):
                return json.loads((output / name).read_text(encoding='utf-8'))

            result = load('result.json')
            self.assertEqual(load('verified-mapped.json'), prior + result)
            self.assertEqual(Counter(r[0] for r in result), {'csv': 36, 'json': 6})
            self.assertEqual(len({(r[1], r[2]) for r in prior + result}), 13059)
            overlay = output / 'overlay'
            paths = {
                p.relative_to(overlay).as_posix()
                for p in overlay.rglob('*')
                if p.is_file()
            }
            self.assertEqual(len(paths), 12)
            self.assertEqual(paths, {r[1] for r in result})
            self.assertNotIn('data/campaign/rules.csv', paths)
            self.assertTrue(all(not p.endswith(('.java', '.variant')) for p in paths))
            evidence = load('evidence.json')
            self.assertEqual(evidence['preserved_prior_count'], 32)
            self.assertEqual(evidence['commerce_prices'], ['0', '1,234', '1,234,567'])
            self.assertEqual(evidence['retained_parameter']['value'], '2{x} | 5')
            self.assertEqual(evidence['inactive_gallery']['id'], '#coronal_tap')
            self.assertEqual(
                {e['variant_id'] for e in evidence['aliases']},
                {'kite_original_Stock', 'ziggurat_Experimental'},
            )
            self.assertEqual(len(load('changes.json')), 42)


if __name__ == '__main__':
    unittest.main()
