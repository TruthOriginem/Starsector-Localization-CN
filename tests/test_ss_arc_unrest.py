import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.utils.util import DataFile, String
from ss_tool import texts

RULES = Path('data/campaign/rules.csv')
RULE = 'ARCduringStandoffUnrest'
KEY = f'rules.csv#{RULE}$script'
SCRIPT = 'SDR_CMD addSDInsurgentActivity 1 "ARC insurgent activity"'
CHANGED = SCRIPT.replace('insurgent activity', '叛乱活动')


class ArcUnrestTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.game = self.root / 'game'
        self.dest = self.root / 'rendered'
        self.snapshot = self.root / 'snapshot'
        self.path = self.snapshot / RULES.with_suffix('.json')
        mapping = self.root / 'para_tranz/para_tranz_map.json'
        mapping.parent.mkdir()
        rules = next(
            item
            for item in texts._mapping(Path(__file__).resolve().parents[1])
            if item['path'] == RULES.as_posix()
        )
        mapping.write_text(json.dumps([rules]), encoding='utf-8')
        self.source = self.game / 'starsector-core' / RULES
        self.source.parent.mkdir(parents=True)

    def render(self, stage=0, translation='', *, include_arc=True):
        entries = [String('rules.csv#other$script', SCRIPT, CHANGED, 1)]
        with self.source.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(
                ['id', 'trigger', 'conditions', 'script', 'text', 'options']
            )
            for suffix in ('', '2'):
                writer.writerow(
                    [
                        f'pk_hegPaySel{suffix}Admiral',
                        'DialogOptionSelected',
                        f'$option == pk_hegPay{suffix}\n$rank == admiral',
                        '',
                        '',
                        '',
                    ]
                )
            writer.writerow(['other', 'Other', '', SCRIPT, '', ''])
            if include_arc:
                writer.writerow([RULE, RULE, '$global.askoniaStandoff', SCRIPT, '', ''])
                entries.append(String(KEY, SCRIPT, translation, stage))
        DataFile.write_json_strings(self.path, entries)
        texts.render_texts(self.root, self.game, self.snapshot, self.dest)
        return self.dest / RULES

    def export(self):
        dest = self.root / 'export'
        texts.export_texts(self.root, self.game, self.snapshot, self.dest, dest)
        return texts._entries(dest / RULES.with_suffix('.json'))

    def test_draft_falls_back_and_round_trips_without_locking_other_rows(self):
        rendered = self.render(0, CHANGED)
        self.assertEqual(rendered.read_text(encoding='utf-8').count('叛乱活动'), 1)
        entries = self.export()
        self.assertEqual((entries[KEY].stage, entries[KEY].translation), (0, CHANGED))
        self.assertEqual(entries['rules.csv#other$script'].translation, CHANGED)

    def test_rejects_effective_drift_before_writing(self):
        for changed in (CHANGED, SCRIPT.lower(), SCRIPT + '\nFireBest Other', ''):
            with self.subTest(changed=changed):
                with self.assertRaisesRegex(
                    ValueError, 'ARCduringStandoffUnrest.*动乱'
                ):
                    self.render(1, changed)
                self.assertFalse((self.dest / RULES).exists())

    def test_export_rejects_manual_drift_even_with_untranslated_snapshot(self):
        rendered = self.render()
        rendered.write_bytes(
            rendered.read_bytes().replace(b'ARC insurgent', b'Arc insurgent')
        )
        with self.assertRaisesRegex(ValueError, 'ARCduringStandoffUnrest.*动乱'):
            self.export()

    def test_confirmed_original_is_accepted(self):
        self.render(1, SCRIPT)
        self.assertEqual(self.export()[KEY].translation, SCRIPT)

    def test_partial_table_without_arc_script(self):
        self.render(include_arc=False)
        self.assertNotIn(KEY, self.export())
