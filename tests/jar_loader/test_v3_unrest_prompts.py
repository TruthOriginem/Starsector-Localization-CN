"""RC10 动乱计时键及提示联审。使用真实分组表与独立模拟清单。"""

import json
import tempfile
import unittest
from pathlib import Path

from para_tranz import arc_unrest
from para_tranz.jar_loader.v3_snapshot import SnapshotFiles, import_snapshots
from para_tranz.utils.util import String
from tests.jar_loader.test_v3_snapshot import _row, _tsv

_API = 'starfarer.api.jar'
_OBF = 'starfarer_obf.jar'
_TABLES = Path(__file__).resolve().parents[2] / 'para_tranz/jar_v3/review_groups'


class UnrestPromptsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.entries: dict[str, tuple[str, str]] = {}

    def add(self, jar: str, rows: dict[int, tuple[str, str]]) -> None:
        self.entries.update({f'{jar}#{n:06}': pair for n, pair in rows.items()})

    def load(
        self,
        change: int = 0,
        value: str = '',
        stage: int = 1,
        *,
        omit: int = 0,
        rules: dict[str, String] | None = None,
    ) -> set[str]:
        sources = []
        for jar in (_OBF, _API):
            manifest, rows = [], []
            for key, (original, text) in self.entries.items():
                if not key.startswith(jar + '#'):
                    continue
                n = int(key[-6:])
                manifest.append(_tsv(original, key=key, ordinal=n))
                rows.append(
                    _row(
                        original,
                        value if n == change else text,
                        stage if n == change else 1,
                        key=key,
                    )
                )
            if not rows:
                continue
            table = (_TABLES / f'{jar}.tsv').read_text(encoding='utf-8').splitlines()
            selected = [
                line
                for line in table[1:]
                if line.split('\t')[1] in self.entries
                and not line.endswith(f'#{omit:06}')
            ]
            group = self.root / f'{jar}.groups'
            group.write_text(
                '\n'.join([table[0], *reversed(selected)]), encoding='utf-8'
            )
            source = SnapshotFiles(
                self.root / jar,
                self.root / f'{jar}.json',
                self.root / f'{jar}.out',
                group if selected else None,
            )
            source.manifest.write_text(''.join(manifest), encoding='utf-8')
            source.snapshot.write_text(json.dumps(rows), encoding='utf-8')
            sources.append(source)
        count = import_snapshots(sources, rules=rules)
        written = {
            line.split('\t')[0]
            for s in sources
            for line in s.output.read_text(encoding='utf-8').splitlines()
        }
        self.assertEqual(count, len(written))
        return written

    def unrest(self) -> None:
        reasons = {n: (f'reason {n}', f'原因{n}') for n in range(8113, 8138)}
        reasons[8115] = reasons[8116] = (
            'League-sponsored counter-insurgency',
            '联盟平叛行动',
        )
        reasons[8121] = ('League-sponsored counter-insugency', '联盟平叛作战')
        reasons[8193] = ('VSDC insurgent activity', 'VSDC 叛乱活动')
        self.add(_API, reasons)

    def test_unrest_atomicity_and_exact_equality(self) -> None:
        self.unrest()
        self.assertEqual(self.load(), set(self.entries))
        for stage, draft in [(0, ''), (0, '联盟平叛行动'), (3, '')]:
            self.assertFalse(self.load(8193, draft, stage))
        for n, text, error in [
            (8116, '不同', '同译'),
            (8121, '联盟平叛行动', '碰撞'),
            (8193, '原因8113', '碰撞'),
            (8114, ' ', '空白'),
        ]:
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, error):
                self.load(n, text)
        with self.assertRaisesRegex(ValueError, '完整'):
            self.load(8114, '', 0, omit=8193)

    def test_arc_waits_only_for_csv_and_uses_final_reasons(self) -> None:
        self.unrest()
        other = set(self.entries)
        self.add(_API, {8199: (arc_unrest.ENGLISH, 'ARC 叛乱活动')})
        script = String(arc_unrest.SCRIPT_KEY, arc_unrest.SCRIPT, '', 0)
        rules = {script.key: script}
        self.assertEqual(self.load(), other)
        self.assertEqual(self.load(rules=rules), other)
        script.stage = 3
        self.assertEqual(self.load(rules=rules), other)
        script.translation = arc_unrest.SCRIPT.replace(
            arc_unrest.ENGLISH, 'ARC 叛乱活动'
        )
        self.assertEqual(self.load(rules=rules), set(self.entries))
        self.assertEqual(self.load(8199, '草稿', 0, rules=rules), other)
        self.assertEqual(self.load(8193, '', 0, rules=rules), {arc_unrest.ARC_UNREST})
        self.assertEqual(
            self.load(8193, arc_unrest.ENGLISH, rules=rules), set(self.entries)
        )
        with self.assertRaisesRegex(ValueError, '碰撞'):
            self.load(8193, 'ARC 叛乱活动', rules=rules)
        with self.assertRaisesRegex(ValueError, '逐字同译'):
            self.load(8199, 'ARC 叛乱活动 ', rules=rules)
        with self.assertRaisesRegex(ValueError, '动乱命令缺失'):
            self.load(rules={})
        with self.assertRaisesRegex(ValueError, '碰撞'):
            self.load(8193, arc_unrest.ENGLISH)

    def test_arc_without_the_26_still_checks_external_reasons(self) -> None:
        self.add(_API, {8199: (arc_unrest.ENGLISH, '测试'), 5602: (' raid', ' 劫掠')})
        self.add(_OBF, {1679: ('Colony stabilized', '殖民地稳定性')})
        for reason in ('玩家 劫掠', '殖民地稳定性', 'ACA insurgent activity'):
            script = String(
                arc_unrest.SCRIPT_KEY,
                arc_unrest.SCRIPT,
                arc_unrest.SCRIPT.replace(arc_unrest.ENGLISH, reason),
                1,
            )
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(ValueError, '外部原因'),
            ):
                self.load(8199, reason, rules={script.key: script})

    def test_external_reasons_use_final_values_before_either_jar_is_written(
        self,
    ) -> None:
        self.unrest()
        self.add(
            _API,
            {
                3788: ('Luddic Church takeover operation', '教会夺占'),
                2907: (' sabotage', ' 破坏'),
                3809: (' inspection', ' 视察团'),
                5554: (' bombardment', ' 轰炸'),
                5602: (' raid', ' 劫掠'),
            },
        )
        self.add(_OBF, {1679: ('Colony stabilized', '殖民地稳定性')})
        self.assertEqual(self.load(), set(self.entries))
        saved = {p: p.read_bytes() for p in self.root.glob('*.out')}
        for text in (
            '教会夺占',
            '殖民地稳定性',
            'ACA insurgent activity',
            'ARC insurgent activity',
            'Strikes and protests due to vigilante anti-Luddic violence',
            '霸主 视察团',
            '玩家 轰炸',
            '海盗 劫掠',
            '卢德 破坏',
        ):
            with (
                self.subTest(text=text),
                self.assertRaisesRegex(ValueError, '外部原因'),
            ):
                self.load(8193, text)
        self.assertEqual(saved, {p: p.read_bytes() for p in saved})
        self.entries[f'{_API}#008193'] = ('VSDC insurgent activity', '玩家 raid')
        self.assertEqual(self.load(), set(self.entries))
        with self.assertRaisesRegex(ValueError, '外部原因'):
            self.load(5602, ' 劫掠', 0)
        self.entries[f'{_OBF}#001679'] = (
            'Colony stabilized',
            'VSDC insurgent activity',
        )
        with self.assertRaisesRegex(ValueError, '外部原因'):
            self.load(8113, '', 0)

    def test_only_related_body_and_marks_wait(self) -> None:
        self.add(
            _API,
            {
                1636: ('Press ESCAPE', '按 ESC'),
                8158: ('ESCAPE', 'ESC'),
                4851: ('The Hegemony', '霸主势力'),
                8166: ('Hegemony', '霸主'),
                5724: (
                    '%s ly: will not meaningfully contribute to hyperspace topology',
                    '%s 光年内不会再有效地提高对超空间测绘的认知',
                ),
                5725: ('will not meaningfully contribute', '不会再有效地提高'),
                8169: ('hyperspace topology', '超空间测绘'),
            },
        )
        self.assertEqual(self.load(), set(self.entries))
        for members in [(1636, 8158), (4851, 8166), (5724, 5725, 8169)]:
            expected = set(self.entries) - {f'{_API}#{n:06}' for n in members}
            for n in members:
                for draft in ('', '草稿'):
                    self.assertEqual(self.load(n, draft, 0), expected)
        for n, text in [
            (1636, 'ESC、ESC'),
            (8166, '帝国'),
            (5725, 's'),
            (5724, '%s 超空间测绘不会再有效地提高'),
            (8169, '提高对超空间测绘'),
        ]:
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, '高亮'):
                self.load(n, text)

    def test_pairs_and_literal_symbols_are_local_to_their_prompts(self) -> None:
        self.add(_API, {n: ('Deep Space', '深空') for n in (8174, 8175, 8196, 8197)})
        self.add(
            _API,
            {8167: ('Added ', '已将 '), 8168: (' to local storage', ' 存入当地仓库')},
        )
        self.add(
            _OBF,
            {
                5228: (' SP, ', ' 故事点， '),
                5229: ('% XP]', '% 额外经验]'),
                5233: ('UNBOUND', '未绑定'),
            },
        )
        self.assertEqual(self.load(), set(self.entries))
        for jar, n in [(_API, 8174), (_API, 8196), (_API, 8167), (_OBF, 5228)]:
            self.assertEqual(
                self.load(n, '', 0),
                set(self.entries) - {f'{jar}#{i:06}' for i in (n, n + 1)},
            )
        for n, text in [
            (8175, '星空'),
            (8196, '星空'),
            (8167, '将'),
            (8168, '存入仓库'),
            (5228, '故事点， '),
            (5228, ' 2 故事点， '),
            (5229, '％ 经验]'),
            (5229, '% 经验'),
            (5229, '%% 经验]'),
        ]:
            with self.subTest(n=n, text=text), self.assertRaises(ValueError):
                self.load(n, text)

    def test_new_nouns_depend_on_templates_but_not_the_reverse(self) -> None:
        self.add(
            _API,
            {
                n: ('fragment', '片段')
                for n in (
                    3111,
                    3112,
                    3118,
                    3119,
                    4317,
                    4318,
                    4348,
                    4360,
                    4456,
                    4514,
                    4978,
                    *range(5036, 5040),
                    *range(5062, 5078),
                    5095,
                    5096,
                )
            },
        )
        self.add(_API, {n: ('crisis', '危机') for n in (3184, 8160, 8162)})
        self.add(_API, {n: ('task', '任务') for n in (8163, 8164)})
        self.add(
            _OBF,
            {
                497: ('Select', '选择'),
                502: ('Auto-', '自动'),
                503: (' when learned', ' 当其可用时'),
                672: ('ship blueprints', '舰船蓝图'),
                697: ('weapon blueprints', '武器蓝图'),
                5230: ('fighter blueprints', '战机蓝图'),
            },
        )
        self.assertEqual(self.load(), set(self.entries))
        for jar, members in [
            (_API, (8160, 8162)),
            (_API, (8163, 8164)),
            (_OBF, (5230,)),
        ]:
            self.assertEqual(
                self.load(members[0], '草稿', 0),
                set(self.entries) - {f'{jar}#{n:06}' for n in members},
            )
        for n in (3111, 3119, 5038, 5062, 5076, 5077, 5096, 497, 502, 503, 672):
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, '配套'):
                self.load(n, '', 0)
        for n, text in [
            (3184, '危局'),
            (8162, '危局'),
            (8164, '委托'),
            (5230, '武器蓝图'),
        ]:
            with self.subTest(n=n), self.assertRaises(ValueError):
                self.load(n, text)
