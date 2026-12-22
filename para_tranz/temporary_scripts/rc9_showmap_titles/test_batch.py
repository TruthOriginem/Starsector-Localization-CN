"""Unit tests for Call <ref> showMap title-only guards and isolated replay."""

from __future__ import annotations

import copy
import csv
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    reconcile,
    rule_key,
)
from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)

from .guards import (
    EXCLUDED_MIXED_ITEMS,
    HELD_ITEMS,
    check_showmap_arg,
    check_showmap_script,
    is_other_team_key,
    load_specs,
    verify_legacy_sources,
    verify_overlay,
)
from .replay import replay


def _make_stock_rows() -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    for spec in load_specs():
        rows[spec.rule_id] = {
            'id': spec.rule_id,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == test_opt',
            'script': spec.source,
            'text': 'English body',
            'options': 'test_opt:Continue',
            'notes': '',
        }
    for held in HELD_ITEMS:
        rows[held.rule_id] = {
            'id': held.rule_id,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == ddro_opt',
            'script': held.source,
            'text': 'English ddro body',
            'options': 'ddro_opt:Accept',
            'notes': '',
        }
    for _, rid, _, _ in EXCLUDED_MIXED_ITEMS:
        rows[rid] = {
            'id': rid,
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == excl_opt',
            'script': 'SetTooltip excl_opt "English"',
            'text': '',
            'options': '',
            'notes': '',
        }
    return rows


def _make_rules_csv(rows: dict[str, dict[str, str]]) -> str:
    buf = io.StringIO(newline='')
    writer = csv.writer(buf, lineterminator='\r\n')
    cols = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']
    writer.writerow(cols)
    for row in rows.values():
        writer.writerow([row[c] for c in cols])
    return buf.getvalue()


def _make_inventory() -> dict[tuple[str, str, str], Candidate]:
    ordered: dict[tuple[str, str, str], Candidate] = {}
    specs_by_idx = {spec.index: spec for spec in load_specs()}
    held_by_idx = {held.index: held for held in HELD_ITEMS}
    max_idx = max([*specs_by_idx, *held_by_idx])
    for idx in range(max_idx + 1):
        if idx in specs_by_idx:
            spec = specs_by_idx[idx]
            ordered[spec.key] = Candidate(
                *spec.key,
                'review_rule_action_or_markup',
                spec.source,
                spec.translation,
                spec.source,
            )
        elif idx in held_by_idx:
            held = held_by_idx[idx]
            ordered[held.key] = Candidate(
                *held.key,
                'review_rule_action_or_markup',
                held.source,
                held.translation,
                held.source,
            )
        else:
            dummy = rule_key(f'dummy_{idx}', 'text')
            ordered[dummy] = Candidate(
                *dummy, 'same_key_same_source_candidate', 'A', '甲', 'A'
            )
    return ordered


class ShowMapGuardUnitTest(unittest.TestCase):
    def test_manifest_count_and_filters(self) -> None:
        specs = load_specs()
        self.assertEqual(len(specs), 56)
        self.assertTrue(all(not is_other_team_key(s.key_str) for s in specs))
        indices = {s.index for s in specs}
        self.assertNotIn(9339, indices)
        self.assertTrue(indices.isdisjoint({7221, 7233, 8407, 9062}))

    def test_showmap_arg_positive_and_negative(self) -> None:
        self.assertIsNone(
            check_showmap_arg('Target: $gaData_planetName', '目标：$gaData_planetName ')
        )
        self.assertIsNone(
            check_showmap_arg(
                'Target: $gaProbe_systemName', '目标：$gaProbe_systemName'
            )
        )
        self.assertIsNone(
            check_showmap_arg(
                'Destination: $ddro_systemName', '目的地：$ddro_systemName '
            )
        )
        # Held #9339: Destination translated as 目标：
        err = check_showmap_arg(
            'Destination: $ddro_systemName', '目标：$ddro_systemName '
        )
        self.assertIsNotNone(err)
        self.assertIn('标签前缀不准确', err or '')

        # Variable boundary / spelling / order violations
        self.assertIsNotNone(
            check_showmap_arg('Target: $gaData_planetName', '目标：$gaData_planetNameX')
        )
        self.assertIsNotNone(
            check_showmap_arg(
                'Target: $gaData_planetName', '目标：$gaData_planetName.foo'
            )
        )
        self.assertIsNotNone(
            check_showmap_arg('Target: $gaData_planetName', '目标：$gaData_planetname')
        )
        self.assertIsNotNone(
            check_showmap_arg('Target: $gaData_planetName', '目标：某星球')
        )
        self.assertIsNotNone(
            check_showmap_arg('Target: $gaData_planetName', '目标：$$gaData_planetName')
        )
        self.assertIsNotNone(
            check_showmap_arg(
                'Target: $gaData_planetName', '目标：$gaData_planetName $extra'
            )
        )

        # Markup, colon and empty rejections
        self.assertIsNotNone(
            check_showmap_arg(
                'Target: $gaData_planetName', '目标：{$gaData_planetName}'
            )
        )
        self.assertIsNotNone(
            check_showmap_arg('Target: $gaData_planetName', '目标: $gaData_planetName')
        )
        self.assertIsNotNone(check_showmap_arg('Target: $gaData_planetName', '   '))

    def test_showmap_script_trailing_spaces_outside_quotes_and_rejects(self) -> None:
        # Allowed: Rules.java trims trailing spaces outside closing quote.
        self.assertIsNone(
            check_showmap_script(
                '$missionId = psb\n'
                'Call $psb_ref showMap "Target: $psb_systemNameShort"' + (' ' * 24),
                '$missionId = psb\nCall $psb_ref showMap "目标：$psb_systemNameShort "',
            )
        )
        # Rejected: extra token after closing quote, changed $ref, changed line, CR.
        self.assertIsNotNone(
            check_showmap_script(
                'Call $psb_ref showMap "Target: $psb_systemNameShort"',
                'Call $psb_ref showMap "目标：$psb_systemNameShort" extra',
            )
        )
        self.assertIsNotNone(
            check_showmap_script(
                'Call $psb_ref showMap "Target: $psb_systemNameShort"',
                'Call $other_ref showMap "目标：$psb_systemNameShort"',
            )
        )
        self.assertIsNotNone(
            check_showmap_script(
                '$missionId = psb\n'
                'Call $psb_ref showMap "Target: $psb_systemNameShort"',
                '$missionId = x\nCall $psb_ref showMap "目标：$psb_systemNameShort"',
            )
        )
        self.assertIsNotNone(
            check_showmap_script(
                'Call $psb_ref showMap "Target: $psb_systemNameShort"\n',
                'Call $psb_ref showMap "Target: $psb_systemNameShort"\n',
            )
        )
        self.assertIsNotNone(
            check_showmap_script(
                'Call $psb_ref showMap "Target: $psb_systemNameShort"\r\n',
                'Call $psb_ref showMap "目标：$psb_systemNameShort"\r\n',
            )
        )

    def test_verify_legacy_sources(self) -> None:
        stock = _make_stock_rows()
        original = copy.deepcopy(stock)
        localization = copy.deepcopy(stock)
        for spec in load_specs():
            localization[spec.rule_id]['script'] = spec.translation
        for held in HELD_ITEMS:
            localization[held.rule_id]['script'] = held.translation

        verify_legacy_sources(original, localization, stock)

        bad_orig = copy.deepcopy(original)
        bad_orig['gaDataMissionTextBasicOrPirates']['conditions'] = '$changed'
        with self.assertRaises(ReviewRequired):
            verify_legacy_sources(bad_orig, localization, stock)

    def test_verify_overlay_atomicity_and_holds(self) -> None:
        specs = load_specs()
        inventory = _make_inventory()
        stock = _make_stock_rows()

        # Pre-replay (0 receipts) passes even with existing text/options writes.
        overlay_pre = copy.deepcopy(stock)
        overlay_pre['gaDataMissionTextBasicOrPirates']['text'] = '已译正文'
        receipts_pre = {rule_key('gaDataMissionTextBasicOrPirates', 'text')}
        verify_overlay(inventory, stock, overlay_pre, receipts_pre, specs=specs)

        # Partial receipt rejected.
        with self.assertRaises(ReviewRequired):
            verify_overlay(
                inventory,
                stock,
                overlay_pre,
                receipts_pre | {specs[0].key},
                specs=specs,
            )

        # Post-replay (all 56 receipts) passes.
        overlay_post = copy.deepcopy(overlay_pre)
        for spec in specs:
            overlay_post[spec.rule_id]['script'] = spec.translation
        receipts_post = receipts_pre | {spec.key for spec in specs}
        verify_overlay(inventory, stock, overlay_post, receipts_post, specs=specs)

        # Writing held #9339 fails even without receipt or with receipt.
        held_written = copy.deepcopy(overlay_post)
        held_written[HELD_ITEMS[0].rule_id]['script'] = HELD_ITEMS[0].translation
        with self.assertRaises(ReviewRequired):
            verify_overlay(inventory, stock, held_written, receipts_post, specs=specs)
        with self.assertRaises(ReviewRequired):
            verify_overlay(
                inventory,
                stock,
                held_written,
                receipts_post | {HELD_ITEMS[0].key},
                specs=specs,
            )


class ShowMapReplayIntegrationTest(unittest.TestCase):
    def test_isolated_replay_roundtrip_and_reconcile(self) -> None:
        specs = load_specs()
        stock_rows = _make_stock_rows()
        stock_csv = _make_rules_csv(stock_rows)
        inventory = _make_inventory()

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig_rows = copy.deepcopy(stock_rows)
            loc_rows = copy.deepcopy(stock_rows)
            for spec in specs:
                loc_rows[spec.rule_id]['script'] = spec.translation
            for held in HELD_ITEMS:
                loc_rows[held.rule_id]['script'] = held.translation

            (root / 'original' / 'data' / 'campaign').mkdir(parents=True)
            (root / 'localization' / 'data' / 'campaign').mkdir(parents=True)
            (root / 'original' / RULES).write_bytes(
                _make_rules_csv(orig_rows).encode('utf-8')
            )
            (root / 'localization' / RULES).write_bytes(
                _make_rules_csv(loc_rows).encode('utf-8')
            )

            base_dir = root / 'base'
            (base_dir / 'overlay' / 'data' / 'campaign').mkdir(parents=True)
            (base_dir / 'overlay' / RULES).write_bytes(stock_csv.encode('utf-8'))
            (base_dir / 'overlay' / 'data' / 'config' / 'keep.txt').parent.mkdir(
                parents=True
            )
            (base_dir / 'overlay' / 'data' / 'config' / 'keep.txt').write_text(
                'keep', encoding='utf-8'
            )
            (base_dir / 'changes.json').write_text('[]\n', encoding='utf-8')
            (base_dir / 'verified-mapped.json').write_text('[]\n', encoding='utf-8')

            stock_path = root / 'stock' / 'rules.csv'
            stock_path.parent.mkdir(parents=True)
            stock_path.write_bytes(stock_csv.encode('utf-8'))

            inv_path = root / 'data-audit.json'
            inv_path.write_text(
                json.dumps(
                    [
                        [
                            cand.kind,
                            cand.path,
                            cand.key,
                            cand.status,
                            cand.source,
                            cand.translation,
                            cand.target,
                        ]
                        for cand in inventory.values()
                    ],
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding='utf-8',
            )

            out_dir = Path(tempfile.gettempdir()) / f'rc9-showmap-test-{root.name}'
            try:
                with (
                    mock.patch(
                        'para_tranz.temporary_scripts.rc9_showmap_titles.replay.REPO',
                        root,
                    ),
                    mock.patch(
                        'para_tranz.temporary_scripts.rc9_showmap_titles.replay.known_closures',
                        return_value={},
                    ),
                    mock.patch(
                        'para_tranz.temporary_scripts.rc9_showmap_titles.replay.RELOCATED',
                        {},
                    ),
                    mock.patch(
                        'para_tranz.temporary_scripts.rc9_showmap_titles.replay.EXTENDED',
                        {},
                    ),
                ):
                    cand_dir = replay(
                        base_dir,
                        stock_path,
                        out_dir,
                        inventory_path=inv_path,
                    )
                    result = json.loads(
                        (cand_dir / 'result.json').read_text(encoding='utf-8')
                    )
                    self.assertEqual(len(result), 56)
                    ledger = json.loads(
                        (cand_dir / 'verified-mapped.json').read_text(encoding='utf-8')
                    )
                    self.assertEqual(len(ledger), 56)
                    res = reconcile(
                        inventory,
                        {(r[0], r[1], r[2]) for r in ledger},
                        {},
                        {},
                        {},
                    )
                    for spec in specs:
                        self.assertEqual(res[spec.key].status, 'verified_write')
                        self.assertEqual(res[spec.key].target, spec.key)
                    self.assertEqual(res[HELD_ITEMS[0].key].status, 'pending')

                    with self.assertRaisesRegex(ReviewRequired, '已包含目标回执'):
                        replay(
                            cand_dir,
                            stock_path,
                            Path(tempfile.gettempdir())
                            / f'rc9-showmap-test2-{root.name}',
                            inventory_path=inv_path,
                        )
            finally:
                if out_dir.exists():
                    shutil.rmtree(out_dir)


if __name__ == '__main__':
    unittest.main()
