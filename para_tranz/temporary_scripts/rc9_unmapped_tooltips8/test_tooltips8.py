"""Isolated unit tests for rc9_unmapped_tooltips8 replay, guards, and manifest."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.temporary_scripts.rc9_unmapped_tooltips8 import guards, manifest, replay


def _build_fixture_tooltips(*, translated_3level: bool, rc9_buy: bool) -> str:
    buy = (
        '"购买%s需花费 %s 星币。"'
        if translated_3level
        else (
            '"Buy this %s for %s credits."'
            if rc9_buy
            else '"Buy this %s for %d credits."'
        )
    )
    sell = (
        '"出售%s可获得 %s 星币。"'
        if translated_3level
        else (
            '"Sell this %s for %s credits."'
            if rc9_buy
            else '"Sell this %s for %d credits."'
        )
    )
    pause_title = '"暂停"' if translated_3level else '"Pause"'
    pause_body = '"暂停游戏。"' if translated_3level else '"Pauses the game."'
    lines = [
        '{',
        '\t"warroom":{',
        '\t\t#"fleetPoints":{',
        '\t\t#\t"title":"Deployment points",',
        '\t\t#},',
        '\t\t"pause":{',
        f'\t\t\t"title":{pause_title},',
        f'\t\t\t"body":{pause_body},',
        '\t\t},',
        (
            '\t\t"combatTime":"Time elapsed with both fleets in contact with '
            'each other.'
            '\\n\\nThe peak performance time of reinforcements is reduced by half of '
            'the combat time.",'
        ),
        '\t},',
        '\t"fleetScreen":{',
        '\t\t"tooltipBuy":{',
        '\t\t\t"title":"Buy",' if not translated_3level else '\t\t\t"title":"购买",',
        f'\t\t\t"body":{buy},',
        '\t\t},',
        '\t\t"tooltipSell":{',
        '\t\t\t"title":"Sell",' if not translated_3level else '\t\t\t"title":"出售",',
        f'\t\t\t"body":{sell},',
        '\t\t},',
        '\t},',
        '\t"logistics":{',
        '\t\t"marines":"Number of marines in the fleet.",',
        (
            '\t\t"crew":"Number of crew in the fleet, and the number needed to meet '
            'the minimum requirements on all ships in the fleet.",'
        ),
        '\t\t"supplies":"Available supplies and supply use per day.",',
        '\t\t"credits":"Available credits.",',
        '\t},',
        '\t"misc":{',
        (
            '\t\t"jumpPointNormal":"Jump points can be used to transit between '
            'hyperspace and normal space. Some jump points also lead to other '
            'destinations.",'
        ),
        (
            '\t\t"jumpPointStar":"The gravity well of a star is deep enough to '
            'provide a one-way exit from hyperspace. Using one is, however, '
            'extremely difficult and dangerous.",'
        ),
        (
            '\t\t"jumpPointGasGiant":"The gravity well of a gas giant is often deep '
            'enough to provide a one-way exit from hyperspace.",'
        ),
        '\t},',
        '}',
        '',
    ]
    return '\r\n'.join(lines)


class UnmappedTooltips8Tests(unittest.TestCase):
    def test_no_hardcoded_user_temp_paths(self) -> None:
        pkg_dir = Path(replay.__file__).resolve().parent
        this_file = Path(__file__).resolve()
        for path in pkg_dir.iterdir():
            if (
                path.is_file()
                and path.resolve() != this_file
                and path.suffix in ('.py', '.java')
            ):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('AppData\\Local\\Temp', text)
                self.assertNotIn('AppData/Local/Temp', text)
                self.assertNotIn('C:\\Users\\', text)

    def test_manifest_and_mapping_exclude_eight(self) -> None:
        manifest.verify_manifest_invariants()
        res = manifest.verify_mapping_excludes_eight()
        self.assertEqual(res['text_paths'][:2], ['$.*.*.title', '$.*.*.body'])
        self.assertEqual(res['mapped_count'], 51)
        self.assertEqual(res['overlap_with_8'], 0)
        self.assertEqual(len(res['added_safe_paths']), 5)
        self.assertEqual(res['held_paths_excluded'], 3)
        old_rows = manifest.JsonFile(
            manifest.TARGET_PATH, list(manifest.EXPECTED_MAPPING_PATHS)
        ).get_strings()
        new_rows = manifest.JsonFile(
            manifest.TARGET_PATH, res['text_paths']
        ).get_strings()
        old = {row.key: (row.original, row.translation) for row in old_rows}
        new = {row.key: (row.original, row.translation) for row in new_rows}
        self.assertEqual({key: new[key] for key in old}, old)
        self.assertEqual(
            set(new) - set(old), {item.full_key for item in manifest.WRITE_ITEMS}
        )

    def test_materialize_minimal_writes_and_idempotence(self) -> None:
        rc8_loc = (replay.ROOT / 'localization' / manifest.TARGET_PATH).read_text(
            encoding='utf-8'
        )
        stock = _build_fixture_tooltips(translated_3level=False, rc9_buy=True)
        # Note: fixture has 3 three-level keys instead of 51; test materialize directly
        # via a patched count or real repo files when testing full 51 count.
        with patch.object(guards, 'EXPECTED_MAPPED_TOOLTIPS_COUNT', 6):
            data_overlay = _build_fixture_tooltips(translated_3level=True, rc9_buy=True)
            res = guards.materialize_tooltips8(data_overlay, rc8_loc, stock)
            self.assertEqual(res.edit_count, 5)
            self.assertEqual(len(res.held_keys), 3)
            self.assertIn('\r\n\t\t#"fleetPoints":{\r\n', res.output_text)
            self.assertIn('"拥有的星币。"', res.output_text)
            self.assertIn('"当前船员总数/最低船员需求。"', res.output_text)
            self.assertIn('"当前陆战队员总数。"', res.output_text)
            self.assertIn(
                '"用于往返超空间与正常空间的通道。有些跳跃点可能会通往其他地方。"',
                res.output_text,
            )
            self.assertIn(
                '"恒星的重力足以维持离开超空间的一个单向出口，如果使用此出口将会带来一定的风险。"',
                res.output_text,
            )
            # Held items stay RC9 stock English
            self.assertIn(
                '"Available supplies and supply use per day."', res.output_text
            )
            self.assertIn(
                '"The gravity well of a gas giant is often deep enough to provide a '
                'one-way exit from hyperspace."',
                res.output_text,
            )
            self.assertIn('"Time elapsed with both fleets', res.output_text)
            # Non-target 3-level entries remain translated
            self.assertIn('"购买%s需花费 %s 星币。"', res.output_text)

            again = guards.materialize_tooltips8(res.output_text, rc8_loc, stock)
            self.assertEqual(again.edit_count, 0)
            self.assertEqual(again.output_text, res.output_text)

    def test_rejects_hold_drift_and_unsafe_output_dir(self) -> None:
        rc8_loc = (replay.ROOT / 'localization' / manifest.TARGET_PATH).read_text(
            encoding='utf-8'
        )
        stock = _build_fixture_tooltips(translated_3level=False, rc9_buy=True)
        bad_base = stock.replace(
            '"Available supplies and supply use per day."',
            '"可用的补给以及每天使用的补给。"',
        )
        with patch.object(guards, 'EXPECTED_MAPPED_TOOLTIPS_COUNT', 6):
            with self.assertRaises(ValueError):
                guards.materialize_tooltips8(bad_base, rc8_loc, stock)

        with self.assertRaises(ValueError):
            replay._ensure_safe_output_dir(replay.ROOT / 'tmp_bad', (replay.ROOT,))
        with self.assertRaises(ValueError):
            replay._ensure_safe_output_dir(Path(tempfile.gettempdir()), (replay.ROOT,))

    def test_committed_unmapped_ledger_matches_manifest(self) -> None:
        ledger_tsv = (
            replay.ROOT / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
        )
        with ledger_tsv.open(encoding='utf-8', newline='') as fh:
            rows = list(csv.DictReader(fh, delimiter='\t', strict=True))
        self.assertEqual(len(rows), 354)
        by_key = {row['stable_key_or_path']: row for row in rows}
        for item in manifest.ITEMS:
            self.assertEqual(
                by_key[item.full_key]['current_disposition'],
                '隔离已验证' if not item.hold_reason else '人工留审',
            )


if __name__ == '__main__':
    unittest.main()
