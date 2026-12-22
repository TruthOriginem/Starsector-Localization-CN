import json
import tempfile
import unittest
from pathlib import Path
from typing import cast
from zipfile import ZipFile

from para_tranz.config import EXPORTED_STRING_CONTEXT_PREFIX
from para_tranz.jar_loader.class_file import JavaClassFile
from para_tranz.jar_loader.legacy_audit import LegacyWord, Load, audit
from para_tranz.jar_loader.test.fixtures import make_class


class LegacyAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.jar = self.root / 'test.jar'
        self.owner = 'example/Test.class'
        self.value = 'Unknown Location'
        self.snapshot = self.root / 'snapshot.json'
        self.inventory = self.root / 'inventory.json'
        self.mapping = self.root / 'map.json'
        with ZipFile(self.jar, 'w') as z:
            z.writestr(self.owner, make_class())
        self.put(
            self.mapping,
            [
                {
                    'type': 'jar',
                    'path': self.jar.name,
                    'class_files': [
                        {'path': self.owner, 'include_strings': [self.value, 'Other']}
                    ],
                }
            ],
        )

    def put(self, path: Path, data: object) -> None:
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')

    def row(self, u: int, occurrence: int, translation: str) -> LegacyWord:
        return {
            'key': JavaClassFile.make_legacy_key(
                self.jar.name, self.owner, self.value, occurrence
            ),
            'original': self.value,
            'translation': translation,
            'stage': 1,
            'context': EXPORTED_STRING_CONTEXT_PREFIX
            + f'文件：{self.jar.name}\n类：{self.owner}\n'
            + f'常量号：{u:04}\n同值序号：{occurrence}\n'
            + f'原始数据："{self.value}"\n译文数据："{translation}"',
        }

    @staticmethod
    def load(index: int, instruction: int = 5, equivalent: bool = True) -> Load:
        return {
            'utf8Index': index,
            'instruction': instruction,
            'legacyOffset': 11,
            'method': 'generate',
            'descriptor': '()V',
            'equivalentMethod': equivalent,
        }

    def run_audit(
        self, words: list[LegacyWord], loads: list[Load], non_ldc: tuple[int, ...] = ()
    ) -> list[dict]:
        self.put(self.snapshot, words)
        self.put(
            self.inventory,
            {
                'schema': 1,
                'legacyJar': str(self.jar),
                'classes': {
                    self.owner: {
                        'hasPatchedClass': True,
                        'nonLdcUtf8': non_ldc,
                        'loads': loads,
                    }
                },
            },
        )
        return cast(
            list[dict],
            audit(self.jar, self.snapshot, self.inventory, self.mapping)['entries'],
        )

    def test_same_text_different_meaning_does_not_reuse_unused_occurrence(self) -> None:
        rows = self.run_audit(
            [
                self.row(5, 0, '旧保留词条'),
                self.row(7, 1, '位置甲'),
                self.row(9, 2, '位置乙'),
            ],
            [self.load(7, 5), self.load(9, 12)],
        )
        self.assertEqual(
            ['missing', 'candidate', 'candidate'], [r['status'] for r in rows]
        )
        self.assertEqual([], rows[0]['loads'])
        self.assertEqual([5, 12], [r['loads'][0]['instruction'] for r in rows[1:]])
        self.assertEqual(['位置甲', '位置乙'], [r['translation'] for r in rows[1:]])
        self.assertNotIn('newKey', rows[1])

    def test_multiple_loads_non_ldc_and_changed_method_need_review(self) -> None:
        rows = self.run_audit(
            [self.row(5, 0, '一'), self.row(7, 1, '二'), self.row(9, 2, '三')],
            [
                self.load(5, 0),
                self.load(5, 1),
                self.load(7),
                self.load(9, equivalent=False),
            ],
            non_ldc=(7,),
        )
        self.assertEqual(
            ['ambiguous', 'needs_special', 'needs_special'], [r['status'] for r in rows]
        )
        self.assertEqual('method_not_equivalent_before_decoupling', rows[2]['reason'])

    def test_legacy_index_key_and_jar_must_match_exactly(self) -> None:
        wrong_key = self.row(7, 1, '二')
        wrong_key['key'] += 'x'
        wrong_jar = self.row(9, 2, '三')
        wrong_jar['context'] = wrong_jar['context'].replace(
            '文件：test.jar', '文件：other.jar'
        )
        reports = self.run_audit([self.row(7, 0, '一'), wrong_key, wrong_jar], [])
        self.assertEqual(
            ['legacy_utf8_differs', 'legacy_key_differs', 'wrong_jar'],
            [r['reason'] for r in reports],
        )

    def test_duplicate_snapshot_key_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, '重复 key'):
            self.run_audit(
                [self.row(5, 0, '翻译甲'), self.row(5, 0, '翻译乙')], [self.load(5)]
            )
