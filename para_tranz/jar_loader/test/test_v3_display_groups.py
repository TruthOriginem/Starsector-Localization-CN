"""联审使用最小模拟清单、组表和快照，不依赖正式项目的补词进度。"""

import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader.test.test_v3_snapshot import _row, _tsv
from para_tranz.jar_loader.v3_snapshot import import_snapshot

_REACTIVATE = ('Reassign to ship.', '将调回原舰。')
_SHIP = ('to ship', '调回原舰')
_WARNING = ('Repair this d-mod.', '需要大修以移除故障。')
_MARK = ('d-mod', '故障')
_OBF = {
    'officer-activation-buttons': {
        5120: ('Deactivate', '停用'),
        5121: ('Activate', '启用'),
        5122: ('Activate', '启用'),
    },
    'officer-deactivate-info': {
        5124: ('Up to %s, full salary.', '上限 %s，仍领全薪。'),
        5125: ('full salary', '全薪'),
    },
    'officer-reactivate-info': {5126: _REACTIVATE, 5127: _SHIP},
    'officer-reactivate-remote': {5129: _REACTIVATE, 5130: _SHIP},
    'officer-tooltip-monthly-salary': {
        4853: ('Salary: %s (unassigned, %s)', '未指派：%s（%s）'),
        4854: ('Salary: %s', '月薪：%s'),
        4855: ('Salary: %s', '月薪：%s'),
        5135: ('Salary: %s (civilized, %s)', '按 %2$s 发薪：%1$s'),
    },
    'captain-picker-view': {5139: ('Compact', '紧凑'), 5140: ('Full', '详细')},
    'perma-mod-parts-source': {
        5167: (' in cargo', '在货舱'),
        5168: (' or storage', '或仓库'),
    },
    'perma-mod-parts-stock': {
        5169: ('Amount of ', '消耗的 '),
        5170: (' to ', ' 数量，'),
        5171: ('repair', '用于维修'),
    },
    'codex-parts-warning': {5173: _WARNING, 5174: _MARK},
    'tooltip-parts-warning': {5185: _WARNING, 5186: _MARK},
}
_API = {
    'derelict-contingent-footnote': {
        6215: ('*Maximum effect reached at ', '*达到增益上限需要的故障数量为 '),
        6216: (' d-mods.', '。'),
    },
    'polarized-armor-footnote': {
        6431: ('*Ships without shields have ', '*无护盾舰船视作处于 '),
        6432: ('% hard flux.', '% 的硬幅能状态下。'),
    },
    'hull-restoration-chance': {
        7514: ('Chance ', '有 '),
        7515: (' to avoid', ' 几率避免'),
    },
    'hull-restoration-parts': {
        7516: ('Find ', '找到 '),
        7517: (' by ', ' 的几率增加至 '),
    },
    'polarized-armor-speed': {
        7518: ('Up to +', '航速最多 +'),
        7519: (' speed*', ' 点*'),
    },
}


class DisplayGroupTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.groups = self.root / 'groups.tsv'
        self.output = self.root / 'writes.tsv'

    def prepare(self, jar: str, groups: dict[str, dict[int, tuple[str, str]]]) -> None:
        self.rows = {}
        table, manifest = [], []
        for group, entries in groups.items():
            for n, (original, translation) in entries.items():
                key = f'{jar}#{n:06}'
                if group:
                    table.append(f'{group}\t{key}\n')
                manifest.append(_tsv(original, key=key, ordinal=n))
                self.rows[n] = _row(original, translation, key=key)
        self.groups.write_text(
            'group\tkey\n' + ''.join(reversed(table)), encoding='utf-8'
        )
        (self.root / 'manifest').write_text(''.join(manifest), encoding='utf-8')

    def load(self, n: int, value: str, stage: int = 1) -> set[int]:
        snapshot = self.root / 'snapshot'
        rows = [
            row | {'translation': value, 'stage': stage} if i == n else row
            for i, row in self.rows.items()
        ]
        snapshot.write_text(json.dumps(rows), encoding='utf-8')
        count = import_snapshot(
            self.root / 'manifest', snapshot, self.output, review_groups=self.groups
        )
        written = {
            int(line.split('\t')[0].split('#')[1])
            for line in self.output.read_text(encoding='utf-8').splitlines()
        }
        self.assertEqual(count, len(written))
        return written

    def test_drafts_defer_only_their_group_including_old_salary_lines(self) -> None:
        for jar, groups in [('starfarer_obf.jar', _OBF), ('starfarer.api.jar', _API)]:
            self.prepare(jar, groups)
            for group, members in groups.items():
                for n, (_, translation) in members.items():
                    with self.subTest(group=group, n=n):
                        for draft in ('', '草稿 %d'):
                            self.assertEqual(
                                self.load(n, draft, 0),
                                self.rows.keys() - members.keys(),
                            )
                        self.assertEqual(self.load(n, translation, 5), set(self.rows))

    def test_bad_groups_do_not_replace_the_plan(self) -> None:
        extra = {5128: ('Officers %s, multiplier %s', '人数 %s，薪资倍率 %s')}
        self.prepare('starfarer_obf.jar', _OBF | {'': extra})
        self.load(5135, '', 0)
        saved = self.output.read_bytes()
        for n, value, error in (
            (5120, '启用', 'Activate'),
            (5121, '启用 ', 'Activate'),
            (5122, '上任', 'Activate'),
            (5124, '全薪', '格式参数'),
            (5125, 's', '高亮'),
            (5127, '　', '空白'),
            (5128, '人数 %s，薪资倍率 %s×', '倍率'),
            (5129, '调回原舰。', '复任'),
            (5130, '原舰', '复任'),
            (5135, '%1$s（%1$s）', '格式参数'),
            (5135, '%s（%s%%）', '百分号'),
            (5139, '详细', '视图'),
            (5173, '故障与故障', '高亮'),
            (5186, '损坏', '高亮'),
        ):
            with (
                self.subTest(n=n, value=value),
                self.assertRaisesRegex(ValueError, error),
            ):
                self.load(n, value)
            self.assertEqual(self.output.read_bytes(), saved)

    def test_group_membership_is_checked_before_fallback(self) -> None:
        self.prepare('starfarer_obf.jar', _OBF)
        table = self.groups.read_text(encoding='utf-8')
        for group in ('officer-tooltip-monthly-salary', 'codex-parts-warning'):
            self.groups.write_text(table.replace(group, 'other', 1), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, group):
                self.load(5135, '', 0)

    def test_other_groups_still_reject_missing_translations(self) -> None:
        self.prepare('starfarer_obf.jar', {'other': {1: _WARNING, 2: _MARK}})
        with self.assertRaisesRegex(ValueError, '缺少译文'):
            self.load(2, '', 0)

    def test_skill_symbols_and_literal_percent(self) -> None:
        extra = {
            7507: ('-%s damage (%s)', '伤害 -%s（%s）'),
            7508: ('%s hull*', '结构 %s*'),
            7512: ('+%s hitpoints (%s)', '耐久 +%s（%s）'),
            7520: ('% overload duration', '% 过载时间'),
        }
        self.prepare('starfarer.api.jar', _API | {'': extra})
        self.assertEqual(self.load(7520, '% 过载时长'), set(self.rows))
        for n, value in (
            (7507, '伤害 %s（%s）'),
            (7508, '结构 %s'),
            (7512, '耐久 %s（%s）'),
            (7515, '% 几率避免'),
            (7517, '的几率 ×'),
            (7518, '航速最多'),
            (7519, ' 点'),
            (7520, '过载时间'),
            (7520, '%% 过载时间'),
            (7520, '过载时间 %'),
        ):
            with self.subTest(n=n, value=value), self.assertRaises(ValueError):
                self.load(n, value)
