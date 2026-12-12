"""Unit and negative-control tests for rc9_revised_text_terms."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.temporary_scripts.rc9_revised_text_terms.export import (
    DEFAULT_CLASSIFIED_TSV,
    DEFAULT_CORE,
    DEFAULT_DISPLAY_DIR,
    RULES_REL,
    export_revised_text_terms,
    verify_csv_roundtrip,
)
from para_tranz.temporary_scripts.rc9_revised_text_terms.manifest import (
    EXCLUDED_DRAFT_ITEMS,
    EXCLUDED_OBSOLETE_ITEMS,
    ITEMS,
    RETRANSLATE_ITEMS,
    REUSABLE_ITEMS,
    validate_manifest,
)

_HAS_REAL_INPUTS = (
    DEFAULT_CORE.is_dir()
    and DEFAULT_DISPLAY_DIR.is_dir()
    and DEFAULT_CLASSIFIED_TSV.is_file()
)

CSV_HEADER = ['id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes']


def _write_csv_bytes(
    path: Path, rows: list[list[str]], *, raw_0x93_id: str = ''
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(CSV_HEADER)
        for row in rows:
            writer.writerow(row)
    if raw_0x93_id:
        raw = path.read_bytes()
        marker = f'{raw_0x93_id},'.encode('utf-8')
        idx = raw.index(marker)
        pos = raw.index(b'credits.""', idx) + len(b'credits.')
        raw = raw[:pos] + b'\x93' + raw[pos + 2 :]
        path.write_bytes(raw)


def _build_synthetic_fixture(root: Path) -> dict[str, Path]:
    core = root / 'core'
    display = root / 'display'
    rc8_orig = root / 'rc8_orig'
    rc8_loc = root / 'rc8_loc'
    tsv = root / 'classified.tsv'

    stock_rows: list[list[str]] = []
    orig_rows: list[list[str]] = []
    loc_rows: list[list[str]] = []
    audit_entries: list[dict[str, object]] = []
    draft_entries: list[dict[str, object]] = []
    tsv_rows: list[dict[str, str]] = []

    for item in ITEMS:
        cid = item.csv_id
        if item.disposition == 'excluded_obsolete':
            rc9_text = ''
            rc8_text = f'Old {cid} text.'
            zh_text = f'旧{cid}译文。'
        elif item.disposition == 'reusable':
            if cid == 'CMSNTextSuitedPart1_persean':
                rc9_text = '"Hmm. Yes, veto."\n\n"Charter."\n\n"Formal."'
                rc8_text = '"Hmm, yes, veto.\n\nCharter.\n\nFormal."'
                zh_text = '"嗯，是的，否决。\n\n[联盟宪章]。\n\n正式。"'
            elif cid == 'sdtuUmbraAskAgentSD':
                rc9_text = '$HeOrShe blinks, then $heOrShe taps.'
                rc8_text = '$HeOrShe blinks at first, then $heOrShe taps.'
                zh_text = '$HeOrShe一愣，随后$heOrShe敲了敲。'
            else:
                rc9_text = f'"{cid} RC9 text."'
                rc8_text = f'"{cid} RC8 text."'
                zh_text = f'"{cid} 旧译文。"'
        else:
            if cid == 'gaDataMissionTextBasicOrPirates':
                rc9_text = (
                    '"Go to $gaData_planetName in $gaData_systemName, '
                    '$heOrShe says, $gaData_dist ly for $gaData_target."\n\n'
                    'He nods.\n\n"Pay $gaData_reward credits."'
                )
            elif cid == 'gaKAReturnToAcademy2':
                rc9_text = '* * *\n\nYou step off the shuttle.'
            elif cid == 'contactGreetingAristo':
                rc9_text = (
                    '"Hello $playerName," $personName says.\nOR\n'
                    '"Ah," $heOrShe says of $hisOrHer plan.\nOR\n"Good day."'
                )
            elif cid == 'lptOfferTextBarRich':
                rc9_text = (
                    '$lpt_heOrShe puts $lpt_hisOrHer hands together.\n\n'
                    '"To $lpt_visitTargetName on $lpt_entityName in $lpt_systemName '
                    'for $lpt_reward over $lpt_dist."'
                )
            elif cid == 'ZGRtechTurnInResponseFirst':
                rc9_text = '"Useful."\n\n"Find Faro Inesis."\n\n"Paid."\n\nID sent.'
            elif cid == 'CBPirateAristo':
                rc9_text = (
                    '$HeOrShe taps $hisOrHer pad. "$PersonName says $bcb_TargetHeOrShe '
                    'is in $bcb_systemName ($bcb_dist) for $bcb_reward in $bcb_days."'
                )
            else:
                rc9_text = f'RC9 revised {cid} text.'
            rc8_text = f'RC8 old {cid} text.'
            zh_text = f'RC8旧译 {cid}。'

        script = ''
        if cid == 'gaDataMissionTextBasicOrPirates':
            script = 'SetTextHighlights $gaData_dist $gaData_reward'
        elif cid == 'lptOfferTextBarRich':
            script = 'SetTextHighlights $lpt_entityName $lpt_reward $lpt_dist'
        elif cid == 'ZGRtechTurnInResponseFirst':
            script = 'Highlight "Faro Inesis"'
        elif cid == 'CBPirateAristo':
            script = 'Highlight $bcb_dist $bcb_reward $bcb_days'

        stock_rows.append([cid, 'DialogOptionSelected', '', script, rc9_text, '', ''])
        orig_rows.append([cid, 'DialogOptionSelected', '', '', rc8_text, '', ''])
        loc_rows.append([cid, 'DialogOptionSelected', '', '', zh_text, '', ''])

        audit_entries.append(
            {
                'kind': 'csv',
                'path': RULES_REL,
                'key': item.key,
                'status': 'changed_source',
                'source': rc8_text,
                'translation': zh_text,
                'target': rc9_text,
                'resolution': {'status': 'pending'},
            }
        )
        if item.disposition == 'excluded_terms_draft':
            draft_entries.append(
                {'key': item.key, 'original': rc9_text, 'translation': '', 'stage': 0}
            )

        tsv_rows.append(
            {
                'index': str(item.tsv_index),
                'key': item.key,
                'rule_id': cid.strip(),
                'field': 'text',
                'audit_status': 'changed_source',
                'other_team': 'False',
                'subcat': 'changed_text_substantive',
                'actionability': 'manual_retranslate',
            }
        )

    _write_csv_bytes(
        core / RULES_REL, stock_rows, raw_0x93_id='gaDataMissionTextBasicOrPirates'
    )
    _write_csv_bytes(
        display / 'candidate/overlay' / RULES_REL,
        stock_rows,
        raw_0x93_id='gaDataMissionTextBasicOrPirates',
    )
    _write_csv_bytes(rc8_orig / RULES_REL, orig_rows)
    _write_csv_bytes(rc8_loc / RULES_REL, loc_rows)

    (display / 'audit').mkdir(parents=True, exist_ok=True)
    (display / 'audit/mapped-dispositions.json').write_text(
        json.dumps(audit_entries, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    (display / 'candidate/verified-mapped.json').write_text('[]', encoding='utf-8')
    (display / 'terms/draft/data/campaign').mkdir(parents=True, exist_ok=True)
    (display / 'terms/draft/data/campaign/rules.json').write_text(
        json.dumps(draft_entries, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    (display / 'terms/recheck/data/campaign').mkdir(parents=True, exist_ok=True)
    (display / 'terms/recheck/data/campaign/rules.json').write_text(
        '[]', encoding='utf-8'
    )

    with tsv.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                'index',
                'key',
                'rule_id',
                'field',
                'audit_status',
                'other_team',
                'subcat',
                'actionability',
            ],
            delimiter='\t',
            lineterminator='\n',
        )
        writer.writeheader()
        writer.writerows(tsv_rows)

    return {
        'core': core,
        'display': display,
        'rc8_orig': rc8_orig,
        'rc8_loc': rc8_loc,
        'tsv': tsv,
    }


class RevisedTextTermsTests(unittest.TestCase):
    def test_manifest_counts_and_uniqueness(self) -> None:
        validate_manifest()
        self.assertEqual(len(ITEMS), 102)
        self.assertEqual(len(RETRANSLATE_ITEMS), 82)
        self.assertEqual(len(REUSABLE_ITEMS), 8)
        self.assertEqual(len(EXCLUDED_DRAFT_ITEMS), 10)
        self.assertEqual(len(EXCLUDED_OBSOLETE_ITEMS), 2)
        # Ensure leading-space ID is preserved intact
        self.assertIn(
            'rules.csv# gaFCReturnHubLeague$text', {i.key for i in RETRANSLATE_ITEMS}
        )

    def test_synthetic_export_roundtrip_and_no_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            with patch('tempfile.gettempdir', return_value=str(tmp)):
                fx = _build_synthetic_fixture(tmp / 'fx')
                out = tmp / 'out'
                res = export_revised_text_terms(
                    core=fx['core'],
                    display_dir=fx['display'],
                    classified_tsv=fx['tsv'],
                    rc8_orig=fx['rc8_orig'],
                    rc8_loc=fx['rc8_loc'],
                    output=out,
                )
                self.assertEqual(res.retranslate_count, 82)
                self.assertEqual(res.reusable_count, 8)
                self.assertFalse((out / 'overlay').exists())
                self.assertFalse((out / 'candidate').exists())

                entries = CsvFile.read_json_strings(res.draft_json)
                self.assertEqual(len(entries), 82)
                self.assertTrue(
                    all(
                        e.stage == 0
                        and e.translation == ''
                        and e.context.startswith('版本：0.98.5a-RC9 ')
                        for e in entries
                    )
                )
                by_key = {e.key: e for e in entries}
                self.assertIn('rules.csv# gaFCReturnHubLeague$text', by_key)
                self.assertIn(
                    '前导空格', by_key['rules.csv# gaFCReturnHubLeague$text'].context
                )

                reusable = json.loads(res.reusable_json.read_text(encoding='utf-8'))
                self.assertEqual(len(reusable), 8)
                excluded = json.loads(res.excluded_json.read_text(encoding='utf-8'))
                self.assertEqual(len(excluded), 12)

                rt_csv = verify_csv_roundtrip(
                    stock_csv=fx['core'] / RULES_REL,
                    base_overlay_csv=fx['display'] / 'candidate/overlay' / RULES_REL,
                    draft_json=res.draft_json,
                    work_dir=tmp / 'rt',
                )
                self.assertTrue(rt_csv.is_file())

    def test_negative_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            with patch('tempfile.gettempdir', return_value=str(tmp)):
                fx = _build_synthetic_fixture(tmp / 'fx')

                # 1. Existing output dir rejected
                existing = tmp / 'existing'
                existing.mkdir()
                with self.assertRaisesRegex(ValueError, '尚不存在'):
                    export_revised_text_terms(
                        core=fx['core'],
                        display_dir=fx['display'],
                        classified_tsv=fx['tsv'],
                        rc8_orig=fx['rc8_orig'],
                        rc8_loc=fx['rc8_loc'],
                        output=existing,
                    )

                # 2. Output inside repo rejected
                with self.assertRaisesRegex(ValueError, 'TEMP'):
                    export_revised_text_terms(
                        core=fx['core'],
                        display_dir=fx['display'],
                        classified_tsv=fx['tsv'],
                        rc8_orig=fx['rc8_orig'],
                        rc8_loc=fx['rc8_loc'],
                        output=PROJECT_DIRECTORY / 'para_tranz/bad_out',
                    )

                # 3. Premature write receipt in verified-mapped rejected
                (fx['display'] / 'candidate/verified-mapped.json').write_text(
                    json.dumps(
                        [
                            [
                                'csv',
                                RULES_REL,
                                'rules.csv#raoWarHero1$text',
                                'verified_write',
                            ]
                        ]
                    ),
                    encoding='utf-8',
                )
                with self.assertRaisesRegex(ValueError, '已有写入回执'):
                    export_revised_text_terms(
                        core=fx['core'],
                        display_dir=fx['display'],
                        classified_tsv=fx['tsv'],
                        rc8_orig=fx['rc8_orig'],
                        rc8_loc=fx['rc8_loc'],
                        output=tmp / 'out_receipt',
                    )
                (fx['display'] / 'candidate/verified-mapped.json').write_text(
                    '[]', encoding='utf-8'
                )

                # 4. Premature overlay write differing from stock rejected
                ovl_path = fx['display'] / 'candidate/overlay' / RULES_REL
                ovl_bytes = ovl_path.read_bytes().replace(
                    b'"raoWarHero1 RC9 text."',
                    '"提前覆盖译文"'.encode('utf-8'),
                )
                ovl_path.write_bytes(ovl_bytes)
                with self.assertRaisesRegex(ValueError, '疑似提前写入'):
                    export_revised_text_terms(
                        core=fx['core'],
                        display_dir=fx['display'],
                        classified_tsv=fx['tsv'],
                        rc8_orig=fx['rc8_orig'],
                        rc8_loc=fx['rc8_loc'],
                        output=tmp / 'out_ovl',
                    )

    @unittest.skipUnless(_HAS_REAL_INPUTS, '需要 RC9 原版与本地 TEMP 审计目录')
    def test_real_export_and_csv_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            out = tmp / 'real_out'
            res = export_revised_text_terms(output=out)
            self.assertEqual(res.retranslate_count, 82)
            self.assertEqual(res.reusable_count, 8)
            self.assertEqual(res.excluded_draft_count, 10)
            self.assertEqual(res.excluded_obsolete_count, 2)
            rt_csv = verify_csv_roundtrip(
                stock_csv=DEFAULT_CORE / RULES_REL,
                base_overlay_csv=DEFAULT_DISPLAY_DIR / 'candidate/overlay' / RULES_REL,
                draft_json=res.draft_json,
                work_dir=tmp / 'real_rt',
            )
            self.assertTrue(rt_csv.is_file())


if __name__ == '__main__':
    unittest.main()
