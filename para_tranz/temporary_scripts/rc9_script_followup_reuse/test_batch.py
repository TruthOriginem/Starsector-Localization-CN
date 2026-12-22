"""Isolated unit tests for rc9_script_followup_reuse guards and replay."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
import uuid
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import (
    RULES,
    Candidate,
    ReviewRequired,
)
from para_tranz.temporary_scripts.rule_data_guards import rule_rows

from .guards import (
    ALL_KEYS,
    APPROVED_SPECS,
    EXPECTED_SITES,
    HELD_KEYS,
    HELD_SPECS,
    SPECS,
    TARGET_KEYS,
    approvals,
    audit_incremental,
    check_reused_script,
    verify_audit_overlay,
    verify_legacy_sources,
    verify_overlay,
    verify_terms_disjoint,
)
from .replay import _apply_script_batch, replay

CSV_HEADER = 'id,trigger,conditions,script,text,options,notes\n'


def _csv_escape(value: str) -> str:
    if any(c in value for c in ',"\r\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def _build_fixture(
    tmp_path: Path,
    *,
    mutate_sibling_fields: bool = False,
    add_extra_overlay_file: bool = False,
) -> tuple[Path, Path, Path, Path, Path, Path]:
    """Build synthetic stock, original, localization, base, inventory, and terms."""
    stock_rows: list[str] = [CSV_HEADER]
    base_rows: list[str] = [CSV_HEADER]
    orig_rows: list[str] = [CSV_HEADER]
    loc_rows: list[str] = [CSV_HEADER]
    inv_entries: list[list[object]] = []
    extra_inv_entries: list[list[object]] = []
    extra_receipts: list[list[str]] = [
        ['csv', RULES, 'rules.csv#unrelatedRule$text', 'verified_write'],
        ['csv', RULES, 'rules.csv#unrelatedRule$options', 'verified_write'],
    ]

    max_idx = max(s.index for s in SPECS)
    by_idx = {s.index: s for s in SPECS}

    for idx in range(max_idx + 1):
        if idx in by_idx:
            s = by_idx[idx]
            rid = s.rule_id
            key = s.key_str
            base_text = (
                '已写回旁列中文'
                if (mutate_sibling_fields and s.same_row_text_state == 'pending')
                else f'Stock text for {rid}'
            )
            base_opt = (
                'opt:已写回选项' if mutate_sibling_fields else f'opt:Option for {rid}'
            )
            if mutate_sibling_fields and s.same_row_text_state == 'pending':
                extra_receipts.append(
                    ['csv', RULES, f'rules.csv#{rid}$text', 'verified_write']
                )
                extra_inv_entries.append(
                    [
                        'csv',
                        RULES,
                        f'rules.csv#{rid}$text',
                        'same_key_same_source_candidate',
                        f'Stock text for {rid}',
                        '已写回旁列中文',
                        f'Stock text for {rid}',
                    ]
                )
            if mutate_sibling_fields:
                extra_receipts.append(
                    ['csv', RULES, f'rules.csv#{rid}$options', 'verified_write']
                )
                extra_inv_entries.append(
                    [
                        'csv',
                        RULES,
                        f'rules.csv#{rid}$options',
                        'same_key_same_source_candidate',
                        f'opt:Option for {rid}',
                        'opt:已写回选项',
                        f'opt:Option for {rid}',
                    ]
                )
            stock_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        s.trigger,
                        s.conditions,
                        s.rc9_stock_script,
                        f'Stock text for {rid}',
                        f'opt:Option for {rid}',
                        s.notes,
                    )
                )
                + '\n'
            )
            base_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        s.trigger,
                        s.conditions,
                        s.rc9_stock_script,
                        base_text,
                        base_opt,
                        s.notes,
                    )
                )
                + '\n'
            )
            orig_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        s.trigger,
                        s.conditions,
                        s.rc8_source_script,
                        f'Stock text for {rid}',
                        f'opt:Option for {rid}',
                        s.notes,
                    )
                )
                + '\n'
            )
            loc_rows.append(
                ','.join(
                    _csv_escape(v)
                    for v in (
                        rid,
                        s.trigger,
                        s.conditions,
                        s.rc8_translation_script,
                        f'旧译正文 {rid}',
                        f'opt:旧译选项 {rid}',
                        s.notes,
                    )
                )
                + '\n'
            )
            inv_entries.append(
                [
                    'csv',
                    RULES,
                    key,
                    'review_rule_action_or_markup',
                    s.rc8_source_script,
                    s.rc8_translation_script,
                    s.rc9_stock_script,
                ]
            )
        else:
            inv_entries.append(
                [
                    'csv',
                    RULES,
                    f'rules.csv#pad_{idx}$text',
                    'same_key_same_source_candidate',
                    f'pad {idx}',
                    f'填充 {idx}',
                    f'pad {idx}',
                ]
            )

    inv_entries.extend(extra_inv_entries)
    inv_entries.extend(
        [
            [
                'csv',
                RULES,
                'rules.csv#unrelatedRule$text',
                'same_key_same_source_candidate',
                'Hello',
                '你好',
                'Hello',
            ],
            [
                'csv',
                RULES,
                'rules.csv#unrelatedRule$options',
                'same_key_same_source_candidate',
                'opt:Leave',
                'opt:离开',
                'opt:Leave',
            ],
        ]
    )

    stock_rows.append(
        'unrelatedRule,PopulateOptions,true,AddText "hi",Hello,opt:Leave,\n'
    )
    base_rows.append('unrelatedRule,PopulateOptions,true,AddText "hi",你好,opt:离开,\n')
    orig_rows.append(
        'unrelatedRule,PopulateOptions,true,AddText "hi",Hello,opt:Leave,\n'
    )
    loc_rows.append('unrelatedRule,PopulateOptions,true,AddText "hi",你好,opt:离开,\n')

    stock_csv = tmp_path / 'stock' / RULES
    orig_csv = tmp_path / 'orig' / RULES
    loc_csv = tmp_path / 'loc' / RULES
    base_dir = tmp_path / 'base'
    inv_path = tmp_path / 'data-audit.json'
    terms_dir = tmp_path / 'terms'

    for path, content in (
        (stock_csv, ''.join(stock_rows)),
        (orig_csv, ''.join(orig_rows)),
        (loc_csv, ''.join(loc_rows)),
        (base_dir / 'overlay' / RULES, ''.join(base_rows)),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode('utf-8'))

    if add_extra_overlay_file:
        extra = base_dir / 'overlay' / 'data' / 'strings' / 'extra.json'
        extra.parent.mkdir(parents=True, exist_ok=True)
        extra.write_text('{"extra": true}\n', encoding='utf-8')

    (base_dir / 'verified-mapped.json').write_text(
        json.dumps(extra_receipts),
        encoding='utf-8',
    )
    (base_dir / 'changes.json').write_text('[]\n', encoding='utf-8')
    inv_path.write_text(json.dumps(inv_entries, ensure_ascii=False), encoding='utf-8')

    for sub in ('draft', 'recheck'):
        p = terms_dir / sub / 'data' / 'campaign' / 'rules.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = (
            [
                {
                    'key': 'rules.csv#anhDiktatPatrolGreeting$text',
                    'original': 'x',
                    'translation': '',
                    'stage': 0,
                }
            ]
            if sub == 'draft'
            else []
        )
        p.write_text(json.dumps(payload), encoding='utf-8')

    return stock_csv, orig_csv, loc_csv, base_dir, inv_path, terms_dir


class TestRc9ScriptFollowupReuse(unittest.TestCase):
    def test_specs_invariants_and_approvals(self) -> None:
        self.assertEqual(len(SPECS), 19)
        self.assertEqual(len(APPROVED_SPECS), 15)
        self.assertEqual(len(HELD_SPECS), 4)
        self.assertEqual(len(TARGET_KEYS), 15)
        self.assertEqual(len(HELD_KEYS), 4)
        self.assertEqual(len(ALL_KEYS), 19)
        self.assertEqual(len(EXPECTED_SITES), 15)
        self.assertEqual(
            {s.rule_id for s in HELD_SPECS},
            {
                'tOffPatrolOpenCommNotFirstTime',
                'gaDataPirateConvBeforeGotData',
                'gaDataPirateConvAfterGotData',
                'gaDataGiveCoordsSel',
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            stock_csv, orig_csv, loc_csv, _, _, terms_dir = _build_fixture(Path(tmp))
            stock_tbl = rule_rows(stock_csv.read_text(encoding='utf-8'))
            orig_tbl = rule_rows(orig_csv.read_text(encoding='utf-8'))
            loc_tbl = rule_rows(loc_csv.read_text(encoding='utf-8'))
            verify_legacy_sources(orig_tbl, loc_tbl, stock_tbl, terms_dirs=(terms_dir,))
            items = approvals(orig_tbl, loc_tbl, stock_tbl, terms_dirs=(terms_dir,))
            self.assertEqual(len(items), 15)

    def test_check_reused_script_guards_negative_cases(self) -> None:
        by_id = {s.rule_id: s for s in SPECS}

        # 1. wait_assignment (#1207)
        s_wait = by_id['customsInspectionAgree']
        assert s_wait.proposed_script is not None
        self.assertIsNotNone(
            check_reused_script(
                s_wait.kind, s_wait.rc9_stock_script, s_wait.rc9_stock_script
            )
        )
        bad_wait_dur = s_wait.proposed_script.replace(' 0.5 ', ' 1.0 ')
        self.assertIn(
            '命令前缀',
            check_reused_script(s_wait.kind, s_wait.rc9_stock_script, bad_wait_dur)
            or '',
        )
        bad_assign = s_wait.proposed_script.replace('HOLD 3', 'ORBIT_PASSIVE 3')
        self.assertIn(
            '命令前缀',
            check_reused_script(s_wait.kind, s_wait.rc9_stock_script, bad_assign) or '',
        )

        # 2. addtext_story_option (#1353)
        s_toff = by_id['tOffPatrolOpenCommUnknown']
        assert s_toff.proposed_script is not None
        bad_var = s_toff.proposed_script.replace('$shipOrFleet', '$fleet')
        self.assertIn(
            '变量',
            check_reused_script(s_toff.kind, s_toff.rc9_stock_script, bad_var) or '',
        )
        bad_quote = s_toff.proposed_script.replace(r'\"', '', 1)
        self.assertIn(
            '引号边界',
            check_reused_script(s_toff.kind, s_toff.rc9_stock_script, bad_quote) or '',
        )
        bad_story_xp = s_toff.proposed_script.replace('avoidCargoScan', 'otherBonusXp')
        self.assertIn(
            'SetStoryOption',
            check_reused_script(s_toff.kind, s_toff.rc9_stock_script, bad_story_xp)
            or '',
        )

        # 3. set_option_text (#7353)
        s_opt = by_id['asebOpenMHOptionText']
        assert s_opt.proposed_script is not None
        bad_opt_id = s_opt.proposed_script.replace('mh_open', 'mh_other')
        self.assertIn(
            'SetOptionText',
            check_reused_script(s_opt.kind, s_opt.rc9_stock_script, bad_opt_id) or '',
        )
        bad_trailing_space = s_opt.proposed_script.replace('任务"', '任务 "')
        self.assertIn(
            '首尾空白',
            check_reused_script(s_opt.kind, s_opt.rc9_stock_script, bad_trailing_space)
            or '',
        )

        # 4. make_other_fleet_do_thing (#7454)
        s_do = by_id['gaDataGiveDataNegotiateAcceptCoords']
        assert s_do.proposed_script is not None
        bad_days = s_do.proposed_script.replace(
            '$gaData_planetId 2', '$gaData_planetId 5'
        )
        self.assertIn(
            'MakeOtherFleetDoThing',
            check_reused_script(s_do.kind, s_do.rc9_stock_script, bad_days) or '',
        )
        bad_ctrl_line = s_do.proposed_script.replace(
            'MakeOtherFleetGoAway false', 'MakeOtherFleetGoAway true'
        )
        self.assertIn(
            '非授权脚本行',
            check_reused_script(s_do.kind, s_do.rc9_stock_script, bad_ctrl_line) or '',
        )

        # 5. apply_cr_damage (#11523)
        s_cr = by_id['plEnforcerComplySel']
        assert s_cr.proposed_script is not None
        bad_cr = s_cr.proposed_script.replace('0.2 1', '0.4 1')
        self.assertIn(
            'ApplyCRDamage',
            check_reused_script(s_cr.kind, s_cr.rc9_stock_script, bad_cr) or '',
        )

        # 6. show_map_marker (#11545)
        s_map = by_id['plArmadaComms']
        assert s_map.proposed_script is not None
        bad_title = s_map.proposed_script.replace('kazeron Kazeron', 'kazeron 卡泽隆')
        self.assertIn(
            'ShowMapMarker',
            check_reused_script(s_map.kind, s_map.rc9_stock_script, bad_title) or '',
        )
        bad_brace = s_map.proposed_script.replace('Kazeron', '{Kazeron}')
        self.assertIn(
            '花括号',
            check_reused_script(s_map.kind, s_map.rc9_stock_script, bad_brace) or '',
        )

        # 7. Held kind cannot pass check_reused_script
        s_held = by_id['tOffPatrolOpenCommNotFirstTime']
        self.assertIn(
            '未授权',
            check_reused_script(
                s_held.kind, s_held.rc9_stock_script, s_held.rc8_translation_script
            )
            or '',
        )

    def test_only_three_held_scripts_may_be_empty_rechecks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            recheck = root / 'recheck/data/campaign/rules.json'
            draft = root / 'draft/data/campaign/rules.json'
            for path in (recheck, draft):
                path.parent.mkdir(parents=True)
                path.write_text('[]', encoding='utf-8')
            rows = [
                dict(
                    key=s.key_str, original=s.rc9_stock_script, stage=0, translation=''
                )
                for s in HELD_SPECS
                if s.index in (1357, 7440, 7443)
            ]
            recheck.write_text(json.dumps(rows), encoding='utf-8')
            verify_terms_disjoint(root)
            for invalid in [
                rows[:2],
                rows + rows,
                *[
                    [rows[0] | edit, *rows[1:]]
                    for edit in (
                        {'stage': 1},
                        {'translation': 'drift'},
                        {'original': 'drift'},
                        {'key': 'rules.csv#gaDataGiveCoordsSel$script'},
                    )
                ],
            ]:
                recheck.write_text(json.dumps(invalid), encoding='utf-8')
                with self.assertRaises(ReviewRequired):
                    verify_terms_disjoint(root)
            recheck.write_text('[]', encoding='utf-8')
            draft.write_text(json.dumps(rows), encoding='utf-8')
            with self.assertRaises(ReviewRequired):
                verify_terms_disjoint(root)

    def test_terms_disjoint_rejects_script_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            terms = Path(tmp) / 'terms'
            for sub in ('draft', 'recheck'):
                p = terms / sub / 'data' / 'campaign' / 'rules.json'
                p.parent.mkdir(parents=True, exist_ok=True)
                data = (
                    [{'key': 'rules.csv#plArmadaComms$script'}]
                    if sub == 'recheck'
                    else []
                )
                p.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ReviewRequired):
                verify_terms_disjoint(terms)

    def test_verify_overlay_accepts_old_or_approved_and_rejects_partial_or_drift(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stock_csv, _, _, base_dir, inv_path, _ = _build_fixture(Path(tmp))
            stock_tbl = rule_rows(stock_csv.read_text(encoding='utf-8'))
            overlay_tbl = rule_rows(
                (base_dir / 'overlay' / RULES).read_text(encoding='utf-8')
            )
            inv_list = json.loads(inv_path.read_text(encoding='utf-8'))
            inventory = {('csv', RULES, row[2]): Candidate(*row) for row in inv_list}

            # All-old-unapplied
            self.assertFalse(
                verify_audit_overlay(inventory, stock_tbl, overlay_tbl, set())
            )

            # Approved-applied
            applied_tbl = {k: dict(v) for k, v in overlay_tbl.items()}
            for s in APPROVED_SPECS:
                assert s.proposed_script is not None
                applied_tbl[s.rule_id]['script'] = s.proposed_script
            receipts = set(TARGET_KEYS)
            self.assertTrue(
                verify_audit_overlay(inventory, stock_tbl, applied_tbl, receipts)
            )
            self.assertTrue(
                verify_overlay(
                    inventory,
                    stock_tbl,
                    applied_tbl,
                    receipts,
                    base_overlay=overlay_tbl,
                )
            )

            # Partial receipts rejected
            with self.assertRaises(ReviewRequired):
                verify_audit_overlay(
                    inventory, stock_tbl, applied_tbl, receipts - {TARGET_KEYS[0]}
                )
            with self.assertRaises(ReviewRequired):
                verify_audit_overlay(
                    inventory, stock_tbl, overlay_tbl, {TARGET_KEYS[0]}
                )

            # Unreceipted translation or receipted untranslated rejected
            with self.assertRaises(ReviewRequired):
                verify_audit_overlay(inventory, stock_tbl, applied_tbl, set())
            with self.assertRaises(ReviewRequired):
                verify_audit_overlay(inventory, stock_tbl, overlay_tbl, receipts)

            # Control field drift rejected
            bad_ctrl = {k: dict(v) for k, v in applied_tbl.items()}
            bad_ctrl['customsInspectionAgree']['conditions'] = '$option == mutated'
            with self.assertRaises(ReviewRequired):
                verify_audit_overlay(inventory, stock_tbl, bad_ctrl, receipts)

            # Held item modification or receipt rejected
            for held in HELD_SPECS:
                bad_held_tbl = {k: dict(v) for k, v in applied_tbl.items()}
                bad_held_tbl[held.rule_id]['script'] = held.rc8_translation_script
                with self.assertRaises(ReviewRequired):
                    verify_audit_overlay(inventory, stock_tbl, bad_held_tbl, receipts)
                with self.assertRaises(ReviewRequired):
                    verify_audit_overlay(
                        inventory,
                        stock_tbl,
                        applied_tbl,
                        receipts | {held.canonical_key},
                    )

            # Sibling drift caught when base_overlay provided
            bad_sibling = {k: dict(v) for k, v in applied_tbl.items()}
            bad_sibling['plArmadaComms']['text'] = '意外改写旁列'
            with self.assertRaises(ReviewRequired):
                verify_overlay(
                    inventory,
                    stock_tbl,
                    bad_sibling,
                    receipts,
                    base_overlay=overlay_tbl,
                )

    def test_non_utf8_surrogate_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stock_csv, orig_csv, loc_csv, base_dir, _, _ = _build_fixture(Path(tmp))
            stock_tbl = rule_rows(stock_csv.read_text(encoding='utf-8'))
            orig_tbl = rule_rows(orig_csv.read_text(encoding='utf-8'))
            loc_tbl = rule_rows(loc_csv.read_text(encoding='utf-8'))
            items = approvals(orig_tbl, loc_tbl, stock_tbl)
            items[0] = type(items[0])(
                key=items[0].key,
                rule_id=items[0].rule_id,
                source=items[0].source,
                translation=items[0].translation.replace(
                    '扫描中...', '扫描\udc92中...'
                ),
            )
            with self.assertRaises(ReviewRequired):
                _apply_script_batch(
                    (base_dir / 'overlay' / RULES).read_text(encoding='utf-8'),
                    stock_csv.read_text(encoding='utf-8'),
                    items,
                )

    def test_synthetic_replay_and_audit_incremental_successor_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            stock_csv, orig_csv, loc_csv, base_dir, inv_path, terms_dir = (
                _build_fixture(
                    tmp_path, mutate_sibling_fields=True, add_extra_overlay_file=True
                )
            )
            uid = uuid.uuid4().hex[:8]
            out_dir = Path(tempfile.gettempdir()) / f'rc9-followup-ut-{uid}'
            audit_dir = Path(tempfile.gettempdir()) / f'rc9-followup-ut-audit-{uid}'
            try:
                cand_dir = replay(
                    base_dir,
                    stock_csv,
                    out_dir,
                    inventory_path=inv_path,
                    terms_dirs=(terms_dir,),
                    original_path=orig_csv,
                    localization_path=loc_csv,
                    relocated={},
                    closures={},
                    extended={},
                )
                extra_file = cand_dir / 'overlay' / 'data/strings/extra.json'
                self.assertTrue(extra_file.is_file())
                cand_rows = rule_rows(
                    (cand_dir / 'overlay' / RULES).read_text(encoding='utf-8')
                )
                self.assertEqual(
                    cand_rows['anhDiktatPatrolGreeting']['text'], '已写回旁列中文'
                )
                self.assertEqual(
                    cand_rows['anhDiktatPatrolGreeting']['options'], 'opt:已写回选项'
                )
                for held in HELD_SPECS:
                    self.assertEqual(
                        cand_rows[held.rule_id]['script'], held.rc9_stock_script
                    )
                result = json.loads(
                    (cand_dir / 'result.json').read_text(encoding='utf-8')
                )
                self.assertEqual(len(result), 15)

                # Replay refuses existing output dir
                with self.assertRaises(ReviewRequired):
                    replay(
                        base_dir,
                        stock_csv,
                        out_dir,
                        inventory_path=inv_path,
                        terms_dirs=(terms_dir,),
                        original_path=orig_csv,
                        localization_path=loc_csv,
                        relocated={},
                        closures={},
                        extended={},
                    )

                # Incremental audit produces +15 / -15 summary
                audit_incremental(
                    inventory_path=inv_path,
                    base_dir=base_dir,
                    candidate_dir=cand_dir,
                    stock_path=stock_csv,
                    output=audit_dir,
                    relocated={},
                    closures={},
                    extended={},
                )
                summary = json.loads(
                    (audit_dir / 'summary.json').read_text(encoding='utf-8')
                )
                self.assertEqual(summary['batch_approved'], 15)
                self.assertEqual(summary['batch_held'], 4)
            finally:
                shutil.rmtree(out_dir, ignore_errors=True)
                shutil.rmtree(audit_dir, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
