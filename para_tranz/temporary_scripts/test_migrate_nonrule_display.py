import json
import shutil
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.migrate_nonrule_display import (
    DESCRIPTIONS,
    LEDGER,
    SKILLS,
    V6_COUNT,
    V6_CSV_COUNTS,
    Entry,
    ReviewRequired,
    compile_scanner,
    migrate_csv,
    migrate_java,
    read_ledger,
    read_v6,
    scan_java,
)

SKILL = 'skill_data.csv#example$description'
PREVIOUS = 'skill_data.csv#example$name'
CSV_ROW = Entry(
    'csv',
    SKILLS,
    SKILL,
    'csv typographic only',
    "Pilot's report",
    '飞行员报告，节选',
    'Pilot’s report',
)
HEADER = 'id,name,description,author,non_display\r\n'
CSV_INPUTS = (
    HEADER + "example,Name,Pilot's report,Author,untouched\r\n",
    HEADER + 'example,名称,"飞行员报告，节选",Author,untouched\r\n',
    HEADER + 'example,Name,Pilot’s report,Author,untouched\r\n',
    HEADER + 'example,名称,Pilot’s report,Author,untouched\r\n',
)
STATUS_PATH = 'data/shipsystems/scripts/MicroBurnStats.java'
STATUS = """package data.shipsystems.scripts;
// 😀: Javac reports UTF-16 offsets.
public class MicroBurnStats extends BaseShipSystemScript {
    public StatusData getStatusData(int index, State state, float effectLevel) {
        return new StatusData("Engine ready", false);
    }
}
"""
OMNI_PATH = 'data/hullmods/OmniShieldEmitter.java'
OMNI = """package data.hullmods;
public class OmniShieldEmitter extends BaseHullMod {
    public String getUnapplicableReason(ShipAPI ship) {
        if (ship.getVariant().getHullMods().contains("frontemitter")) return "reason";
        return "other";
    }
}
"""
MISSION_PATH = 'data/missions/direstraits/MissionDefinition.java'
MISSION = """package data.missions.direstraits;
public class MissionDefinition implements MissionDefinitionPlugin {
    public void defineMission(MissionDefinitionAPI api) {
        api.initFleet(FleetSide.PLAYER, "HSS", FleetGoal.ESCAPE, false, 5);
        api.initFleet(FleetSide.ENEMY, "TTS", FleetGoal.ATTACK, true, 5);
        api.setFleetTagline(FleetSide.PLAYER, "player");
        api.setFleetTagline(FleetSide.ENEMY, "enemy");
        api.addBriefingItem("first");
        api.addBriefingItem("second");
        api.defeatOnShipLoss("ISS Black Star");
    }
}
"""


class TestCsvDisplay(unittest.TestCase):
    def test_exact_csv_diff_preserves_v6_and_row_layout(self):
        result = migrate_csv(SKILLS, [CSV_ROW], CSV_INPUTS, {PREVIOUS})
        self.assertEqual(
            result, CSV_INPUTS[3].replace('Pilot’s report', '"飞行员报告，节选"')
        )

    def test_cp1252_quotes_are_normalized_before_audit_only(self):
        old, localized, rc9, v6 = CSV_INPUTS
        # CP1252 inner quotes become doubled ASCII quotes before CSV parsing.
        old = old.replace("Pilot's report", '"Pilot\'s \udc93report\udc94"')
        rc9_raw = '"Pilot’s ""report"""'
        rc9, v6 = (text.replace('Pilot’s report', rc9_raw) for text in (rc9, v6))
        row = replace(CSV_ROW, rc8_en='Pilot\'s "report"', rc9_en='Pilot’s "report"')
        self.assertEqual(
            migrate_csv(SKILLS, [row], (old, localized, rc9, v6), {PREVIOUS}),
            v6.replace(rc9_raw, '"飞行员报告，节选"'),
        )

    def test_v6_drift_outside_approved_fields_rejected(self):
        old, localized, rc9, v6 = CSV_INPUTS
        for modified in (
            v6.replace('untouched', 'mutated'),
            v6.replace('\r\n', '\n'),
        ):
            with self.subTest(modified=modified):
                with self.assertRaisesRegex(ReviewRequired, '台账字段外有字节变化'):
                    migrate_csv(
                        SKILLS, [CSV_ROW], (old, localized, rc9, modified), {PREVIOUS}
                    )

    def test_v6_translation_drift_rejected(self):
        old, localized, rc9, v6 = CSV_INPUTS
        with self.assertRaisesRegex(ReviewRequired, '与原批次旧译不符'):
            migrate_csv(
                SKILLS,
                [CSV_ROW],
                (old, localized, rc9, v6.replace('名称', '其他')),
                {PREVIOUS},
            )

    def test_source_drift_rejected(self):
        old, localized, rc9, v6 = CSV_INPUTS
        with self.assertRaisesRegex(ReviewRequired, '原文或旧译不符'):
            migrate_csv(
                SKILLS,
                [CSV_ROW],
                (
                    old,
                    localized,
                    rc9.replace('report', 'order'),
                    v6.replace('report', 'order'),
                ),
                {PREVIOUS},
            )

    def test_placeholder_rejected_even_with_matching_ledger(self):
        old, localized, rc9, v6 = CSV_INPUTS
        with self.assertRaisesRegex(ReviewRequired, '占位符'):
            migrate_csv(
                SKILLS,
                [replace(CSV_ROW, rc8_zh='飞行员报告，$name')],
                (old, localized.replace('节选', '$name'), rc9, v6),
                {PREVIOUS},
            )

    def test_duplicate_row_id_rejected(self):
        old, localized, rc9, v6 = CSV_INPUTS
        with self.assertRaisesRegex(ReviewRequired, '重复 CSV 定位键'):
            migrate_csv(
                SKILLS,
                [CSV_ROW],
                (old + old.removeprefix(HEADER), localized, rc9, v6),
                {PREVIOUS},
            )

    def test_manifest_counts(self):
        entries = read_ledger(LEDGER)
        self.assertEqual(sum(len(rows) for rows in entries.values()), 32)
        self.assertEqual(len(entries[SKILLS]), 5)
        self.assertEqual(len(entries[DESCRIPTIONS]), 12)
        self.assertEqual(
            sum(len(rows) for path, rows in entries.items() if path.endswith('.java')),
            15,
        )

    def test_v6_ledger_overlap_rejected(self):
        with TemporaryDirectory() as directory:
            batch = Path(directory)
            ledger = [
                ['csv', path, f'{Path(path).name}#fixture_{i}$name', 'verified_write']
                for path, count in V6_CSV_COUNTS.items()
                for i in range(count)
            ]
            ledger.extend(
                ['java', 'other.java', f'synthetic#{i}', 'verified_write']
                for i in range(V6_COUNT - len(ledger))
            )
            file = batch / 'result.json'
            entries = read_ledger(LEDGER)
            file.write_text(json.dumps(ledger), encoding='utf-8')
            self.assertEqual(
                len(read_v6(batch, entries)[SKILLS]), V6_CSV_COUNTS[SKILLS]
            )
            ledger[0][2] = entries[SKILLS][0].old_key
            file.write_text(json.dumps(ledger), encoding='utf-8')
            with self.assertRaisesRegex(ReviewRequired, '与 v6 字段重叠'):
                read_v6(batch, entries)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), '需要 JDK 17+')
class TestJavaDisplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = cls.enterClassContext(TemporaryDirectory(prefix='rc9-nonrule-test-'))
        cls.classes = Path(work).resolve() / 'classes'
        compile_scanner(cls.classes)

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()

    def scan(self, path: str, text: str):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode('utf-8'))
        return scan_java(self.root, [path], self.classes)[path]

    def test_status_changes_only_literal_with_utf16_offsets(self):
        old = self.scan(STATUS_PATH, STATUS)
        zh = STATUS.replace('Engine ready', '引擎就绪')
        translated = self.scan(STATUS_PATH, zh)
        row = Entry(
            'java',
            STATUS_PATH,
            'unused',
            'new StatusData(string, false)',
            'Engine ready',
            '引擎就绪',
            'Engine ready',
        )
        target = STATUS.replace('\n', '\r\n')
        actual, method = migrate_java(
            STATUS_PATH,
            [row],
            (STATUS, zh, target),
            (
                old,
                translated,
                self.scan(STATUS_PATH, target),
            ),
        )
        self.assertEqual(actual, target.replace('Engine ready', '引擎就绪'))
        self.assertEqual(self.scan(STATUS_PATH, actual).body, method)

    def test_status_rejects_wrong_flag_or_nonreturn_use(self):
        for changed in (
            STATUS.replace(', false', ', true'),
            STATUS.replace('return new', 'var ignored = new').replace(
                ', false);', ', false); return null;'
            ),
        ):
            with self.subTest(changed=changed):
                with self.assertRaisesRegex(ReviewRequired, 'status return'):
                    self.scan(STATUS_PATH, changed)

    def test_omni_keeps_hullmod_id_out_of_display_slots(self):
        self.assertEqual(
            [s.value for s in self.scan(OMNI_PATH, OMNI).slots], ['reason', 'other']
        )
        with self.assertRaisesRegex(ReviewRequired, 'frontemitter guard'):
            self.scan(
                OMNI_PATH,
                OMNI.replace(
                    'ship.getVariant().getHullMods().contains("frontemitter")', 'false'
                ),
            )
        with self.assertRaisesRegex(ReviewRequired, 'reason return'):
            self.scan(OMNI_PATH, OMNI.replace('"frontemitter"', '"other_id"'))

    def test_mission_rejects_changed_fleet_or_defeat_condition(self):
        self.assertEqual(len(self.scan(MISSION_PATH, MISSION).slots), 4)
        with self.assertRaisesRegex(ReviewRequired, 'mission fleet side'):
            self.scan(
                MISSION_PATH,
                MISSION.replace(
                    'FleetSide.PLAYER, "player"', 'FleetSide.ENEMY, "player"'
                ),
            )
        with self.assertRaisesRegex(ReviewRequired, 'mission defeat condition'):
            self.scan(MISSION_PATH, MISSION.replace('ISS Black Star', 'other ship'))


if __name__ == '__main__':
    unittest.main()
