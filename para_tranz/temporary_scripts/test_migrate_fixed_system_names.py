"""固定星系 overlay 的隔离回放测试，无需 JDK、原版数据或 TEMP 证据。"""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from para_tranz.temporary_scripts import migrate_fixed_system_names as migration

NAME = 'Askonia.java'
PATH = migration.SYSTEMS / NAME
ANCHOR = 'custom:salus_nav'
SOURCE = (
    b'public void generate(SectorAPI sector) {\r\n'
    b'// A different use of "Salus Navigation Buoy"\r\n'
    b'  SectorEntityToken salus_nav = system.addCustomEntity("askonia_nav_buoy",\r\n'
    b'      "Salus Navigation Buoy", "nav_buoy", Factions.DIKTAT);\r\n'
    b'  salus_nav.setCircularOrbitPointingDown(a2, 110-60, 1400, 45);\r\n'
    b'}\r\n'
)
OLD = 'Salus Navigation Buoy'
TRANSLATION = 'Salus 导航浮标'
OFFSET = SOURCE.rindex(b'"Salus Navigation Buoy"')
VERIFIED = (
    SOURCE[:OFFSET]
    + '"Salus 导航浮标"'.encode('utf-8')
    + SOURCE[OFFSET + len(b'"Salus Navigation Buoy"') :]
)
ROW = {
    'path': PATH.as_posix(),
    'old_key': f'{PATH.as_posix()}#"{OLD}"',
    'anchor': ANCHOR,
    'id_rc8': 'null',
    'id_rc9': '"askonia_nav_buoy"',
    'rc8_line': '4',
    'rc8_zh_line': '4',
    'rc9_line': '4',
    'new_game_entry_line': '66',
    'old_en': OLD,
    'rc9_en': OLD,
    'trial_zh': TRANSLATION,
    'status': 'verified_trial_write',
}


class FixedSystemNamesTest(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(TemporaryDirectory()))
        self.rc9, self.out, self.verified, self.v6 = (
            tmp / name for name in ('rc9', 'out', 'verified', 'v6')
        )
        for root, content in ((self.rc9, SOURCE), (self.verified, VERIFIED)):
            source = root / PATH
            source.parent.mkdir(parents=True)
            source.write_bytes(content)
        self.v6.mkdir()
        self.ledger = tmp / 'fixed.tsv'
        repo = tmp / 'repo'
        repo.mkdir()
        self.enterContext(patch.object(migration, 'REPO', repo))
        self.enterContext(patch.object(migration, 'LEDGER', self.ledger))
        self.enterContext(
            patch.dict(
                migration.SITES,
                {
                    NAME: {
                        ANCHOR: migration.Site(
                            OFFSET,
                            '"askonia_nav_buoy", @, "nav_buoy", Factions.DIKTAT);',
                            'salus_nav.setCircularOrbitPointingDown('
                            'a2, 110-60, 1400, 45);',
                        )
                    }
                },
                clear=True,
            )
        )
        self.write_rows(ROW)

    def write_rows(self, *rows: dict[str, str]):
        with self.ledger.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream, delimiter='\t')
            writer.writerow(migration.COLUMNS)
            writer.writerows([row[key] for key in migration.COLUMNS] for row in rows)

    def replay(self):
        return migration.materialize(
            self.rc9, self.out, verified_overlay=self.verified, v6_overlay=self.v6
        )

    def test_isolated_overlay_and_readback(self):
        other = self.v6 / 'data/campaign/abilities.csv'
        other.parent.mkdir(parents=True)
        other.write_bytes(b'v6')
        self.assertEqual(self.replay(), 1)
        self.assertEqual((self.out / 'overlay' / PATH).read_bytes(), VERIFIED)
        self.assertEqual((self.rc9 / PATH).read_bytes(), SOURCE)
        self.assertEqual(other.read_bytes(), b'v6')
        self.assertEqual(
            json.loads((self.out / 'result.json').read_text(encoding='utf-8')),
            [['java', PATH.as_posix(), ROW['old_key'], 'verified_write']],
        )
        with self.assertRaises(FileExistsError):
            self.replay()

    def test_same_offset_and_old_name_reject_changed_context_without_reference(self):
        old = b'"Salus Navigation Buoy"'
        for before, after, error in (
            (b'addCustomEntity', b'setCustomEntity', 'Java 调用锚点'),
            (b'askonia_nav_buoy', b'altered_nav_buoy', 'Java 调用参数'),
            (b'"nav_buoy"', b'"com_buoy"', 'Java 调用参数'),
            (b'Factions.DIKTAT', b'Factions.PIRATE', 'Java 调用参数'),
            (b'110-60', b'110+60', '轨道或注册上下文'),
        ):
            with self.subTest(before=before):
                changed = SOURCE.replace(before, after)
                self.assertEqual(changed.rindex(old), OFFSET)
                self.assertEqual(changed[:OFFSET].count(b'\n'), 3)
                (self.rc9 / PATH).write_bytes(changed)
                with self.assertRaisesRegex(migration.ReviewRequired, error):
                    migration.materialize(self.rc9, self.out)
                self.assertFalse(self.out.exists())

    def test_duplicate_anchor_with_different_name_is_rejected(self):
        duplicate = (
            b'  SectorEntityToken salus_nav = system.addCustomEntity('
            b'"other_id", "Different Name", "nav_buoy", Factions.DIKTAT);\r\n'
        )
        # 重复声明使用同一锚点；在原点位后插入，不触发位置校验。
        changed = SOURCE[:-3] + duplicate + SOURCE[-3:]
        (self.rc9 / PATH).write_bytes(changed)
        with self.assertRaisesRegex(migration.ReviewRequired, '锚点不唯一'):
            migration.materialize(self.rc9, self.out)
        self.assertFalse(self.out.exists())

    def test_same_offset_inside_block_comment_is_rejected(self):
        changed = SOURCE.replace(b'// A different use', b'/* A different use')
        changed = changed[:-3] + b'*/\r\n' + changed[-3:]
        self.assertEqual(changed.rindex(b'"Salus Navigation Buoy"'), OFFSET)
        (self.rc9 / PATH).write_bytes(changed)
        with self.assertRaisesRegex(migration.ReviewRequired, 'Java 调用锚点'):
            migration.materialize(self.rc9, self.out)
        self.assertFalse(self.out.exists())

    def test_unrelated_change_preserved_without_reference(self):
        (self.rc9 / PATH).write_bytes(SOURCE + b'// unrelated\r\n')
        self.assertEqual(migration.materialize(self.rc9, self.out), 1)
        self.assertEqual(
            (self.out / 'overlay' / PATH).read_bytes(), VERIFIED + b'// unrelated\r\n'
        )

    def test_changed_ledger_values(self):
        for updates, error in (
            ({'id_rc9': '"wrong_id"'}, '实体 ID'),
            ({'id_rc8': '"askonia_nav_buoy"'}, '实体 ID'),
            ({'rc9_en': 'Salus Navigation buoy'}, '原名称'),
            ({'rc9_line': '2'}, '位置'),
            ({'trial_zh': '另一个译名'}, '试写产物'),
        ):
            with self.subTest(updates=updates):
                self.write_rows(ROW | updates)
                with self.assertRaisesRegex(migration.ReviewRequired, error):
                    self.replay()
                self.assertFalse(self.out.exists())

    def test_bad_ledger_scope(self):
        for rows in ((), (ROW, ROW), (ROW | {'path': '../Askonia.java'},)):
            with self.subTest(rows=rows):
                self.write_rows(*rows)
                with self.assertRaises(migration.ReviewRequired):
                    self.replay()
                self.assertFalse(self.out.exists())

    def test_refuses_different_verified_artifact(self):
        (self.verified / PATH).write_bytes(SOURCE)
        with self.assertRaisesRegex(migration.ReviewRequired, '试写产物'):
            self.replay()
        self.assertFalse(self.out.exists())

    def test_v6_rejects_case_folded_overlap(self):
        conflict = self.v6 / PATH.as_posix().upper()
        conflict.parent.mkdir(parents=True)
        conflict.write_bytes(b'v6')
        with self.assertRaisesRegex(migration.ReviewRequired, 'v6.*冲突'):
            self.replay()
        self.assertFalse(self.out.exists())
        self.assertEqual(conflict.read_bytes(), b'v6')

    def test_refuses_output_in_input_trees_or_repository(self):
        for root in (self.rc9, self.verified, self.v6, migration.REPO):
            with self.subTest(root=root):
                with self.assertRaisesRegex(migration.ReviewRequired, '输出必须'):
                    migration.materialize(
                        self.rc9,
                        root / self.out.parent.name,
                        verified_overlay=self.verified,
                        v6_overlay=self.v6,
                    )


class RepositoryLedgerTest(unittest.TestCase):
    def test_exact_approved_scope(self):
        rows = migration.read_ledger(migration.LEDGER)
        counts = [
            sum(path == (migration.SYSTEMS / n).as_posix() for path, _ in rows)
            for n in ('Askonia.java', 'Galatia.java', 'TiaTaxet.java')
        ]
        self.assertEqual(counts, [13, 7, 4])


if __name__ == '__main__':
    unittest.main()
