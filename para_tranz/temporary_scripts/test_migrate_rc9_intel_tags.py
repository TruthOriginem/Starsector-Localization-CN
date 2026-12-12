import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.json_loader.json_file import JsonFile
from para_tranz.temporary_scripts.migrate_rc9_intel_tags import (
    BASE_KEYS,
    HELD_SPECS,
    LAYOUT_HELD_KEYS,
    MIGRATE_SPECS,
    REPO,
    TARGET,
    _loads,
    _stable_name_key,
    materialize,
)


def _build_fixture_base(*, translated: bool, fleet_sort: int = 45) -> str:
    entries = {
        'New': (
            '新消息' if translated else 'New',
            {'color': 'buttonShortcut', 'width': 150, 'putFirst': True, 'sort': 10},
        ),
        'Important': (
            '重要' if translated else 'Important',
            {'width': 150, 'putFirst': True, 'sort': 20},
        ),
        'Story': (
            '故事' if translated else 'Story',
            {'width': 150, 'putFirst': True, 'sort': 29},
        ),
        'Major events': (
            '重大事件' if translated else 'Major events',
            {'width': 150, 'putFirst': True, 'sort': 30},
        ),
        'Colony threats': (
            '殖民地威胁' if translated else 'Colony threats',
            {'width': 150, 'putFirst': True, 'sort': 34},
        ),
        'Accepted': (
            '已接受' if translated else 'Accepted',
            {'width': 151, 'putFirst': True, 'sort': 37.5},
        ),
        'Exploration': (
            '探索' if translated else 'Exploration',
            {'width': 150, 'putFirst': True, 'sort': 45},
        ),
        'Fleet log': (
            '舰队日志' if translated else 'Fleet log',
            {'width': 150, 'putFirst': True, 'sort': fleet_sort},
        ),
        'Luddic shrines': (
            '卢德圣地' if translated else 'Luddic shrines',
            {'color': [75, 200, 0, 255]},
        ),
    }
    lines = ['{', '\t# only applies to intel tags']
    for key in BASE_KEYS:
        name, extra = entries[key]
        lines.append(f'\t{json.dumps(key)}:{{')
        lines.append(f'\t\t"name":{json.dumps(name, ensure_ascii=False)},')
        for k, v in extra.items():
            lines.append(f'\t\t{json.dumps(k)}:{json.dumps(v)},')
        lines.append('\t},')
    lines.append('#\t"Contacts":{')
    lines.append('#\t\t"name":"Contacts",')
    lines.append('#\t\t"width":118,')
    lines.append('#\t},')
    lines.append('}')
    return '\r\n'.join(lines) + '\r\n'


def _build_fixture_legacy() -> str:
    base_doc = _loads(_build_fixture_base(translated=True, fleet_sort=35))
    for k, width in (
        ('Contacts', 118),
        ('Local', 118),
        ('Missions', 119),
        ('Bounties', 119),
    ):
        base_doc[k] = {'name': MIGRATE_SPECS[k][0], 'width': width}
    for k, (zh, _) in MIGRATE_SPECS.items():
        if k not in base_doc:
            base_doc[k] = {'name': zh}
    for k, zh in HELD_SPECS.items():
        base_doc[k] = {'name': zh}
    return json.dumps(base_doc, ensure_ascii=False, indent='\t')


class TestMigrateRc9IntelTags(unittest.TestCase):
    def test_no_hardcoded_user_temp_paths(self) -> None:
        for rel in ('migrate_rc9_intel_tags.py', 'VerifyIntelTagsRc9.java'):
            text = (Path(__file__).resolve().parent / rel).read_text(encoding='utf-8')
            self.assertNotIn('AppData\\Local\\Temp', text)
            self.assertNotIn('AppData/Local/Temp', text)
            self.assertNotIn('C:\\Users\\', text)

    def test_materialize_name_only_and_preserves_base(self) -> None:
        stock = _build_fixture_base(translated=False, fleet_sort=45)
        base = _build_fixture_base(translated=True, fleet_sort=45)
        legacy = _build_fixture_legacy()

        result = materialize(stock, legacy, stock, base)
        self.assertIn('\r\n', result)
        self.assertIn('#\t"Contacts":{', result)
        doc = _loads(result)
        self.assertEqual(len(doc), 25)
        self.assertEqual(doc['Fleet log']['sort'], 45)
        for key in MIGRATE_SPECS:
            self.assertEqual(doc[key], {'name': MIGRATE_SPECS[key][0]})
        for key in HELD_SPECS:
            self.assertNotIn(key, doc)

    def test_refuses_layout_drift_in_base(self) -> None:
        stock = _build_fixture_base(translated=False, fleet_sort=45)
        bad_base = _build_fixture_base(translated=True, fleet_sort=35)
        legacy = _build_fixture_legacy()
        with self.assertRaisesRegex(ValueError, 'Fleet log.sort'):
            materialize(stock, legacy, stock, bad_base)

    def test_mapping_and_export_no_duplicates(self) -> None:
        mapping = json.loads(
            (REPO / 'para_tranz/para_tranz_map.json').read_text('utf-8')
        )
        matches = [m for m in mapping if m.get('path') == TARGET]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['text_paths'], ['$.*.name'])

        stock = _build_fixture_base(translated=False, fleet_sort=45)
        base = _build_fixture_base(translated=True, fleet_sort=45)
        legacy = _build_fixture_legacy()
        candidate = materialize(stock, legacy, stock, base)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_p = root / 'orig.json'
            cand_p = root / 'cand.json'
            orig_p.write_text(stock, encoding='utf-8')
            cand_p.write_text(candidate, encoding='utf-8')
            rows = JsonFile(TARGET, ['$.*.name'], orig_p, cand_p).get_strings()
            self.assertEqual(len(rows), 9)
            self.assertEqual(len({r.key for r in rows}), 9)

    def test_reconciliation_tsv_invariants(self) -> None:
        tsv = REPO / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
        with tsv.open(encoding='utf-8', newline='') as fh:
            rows = [
                r
                for r in csv.DictReader(fh, delimiter='\t')
                if r['stable_key_or_path'].startswith(TARGET)
            ]
        self.assertEqual(len(rows), 23)
        by_key = {r['stable_key_or_path']: r for r in rows}
        for key in MIGRATE_SPECS:
            self.assertEqual(
                by_key[_stable_name_key(key)]['current_disposition'], '隔离已验证'
            )
        for key in HELD_SPECS:
            self.assertEqual(
                by_key[_stable_name_key(key)]['current_disposition'], '人工留审'
            )
        for key in LAYOUT_HELD_KEYS:
            self.assertEqual(by_key[key]['current_disposition'], '人工留审')
