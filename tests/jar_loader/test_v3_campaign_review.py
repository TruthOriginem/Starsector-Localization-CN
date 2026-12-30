"""离线测试战役提示，仅读取联审表，清单和译文均在临时目录构造。"""

import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.jar_loader import v3_campaign_review as review
from para_tranz.jar_loader.v3_snapshot import SnapshotFiles, import_snapshots
from tests.jar_loader.test_v3_snapshot import _row, _tsv


class CampaignReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.api = SnapshotFiles(
            self.root / 'api.tsv',
            self.root / 'api.json',
            self.root / 'writes',
            self.root / 'groups.tsv',
        )
        self.table = (
            (
                Path(__file__).resolve().parents[2]
                / 'para_tranz/jar_v3/review_groups/starfarer.api.jar.tsv'
            )
            .read_text(encoding='utf-8')
            .splitlines()[1:]
        )
        self.entries: dict[str, tuple[str, str]] = {}

    def group(self, name: str, *entries: tuple[str, str]) -> tuple[str, ...]:
        keys = review.GROUPS[name]
        self.entries.update(zip(keys, entries, strict=True))
        return keys

    def load(
        self,
        *extra: SnapshotFiles,
        key: str | set[str] = '',
        value: str = '',
        stage: int = 1,
    ) -> set[str]:
        changed = {key} if isinstance(key, str) else key
        manifest, rows = [], []
        for n, (k, (original, text)) in enumerate(self.entries.items()):
            manifest.append(_tsv(original, key=k, ordinal=n))
            rows.append(
                _row(
                    original,
                    value if k in changed else text,
                    stage if k in changed else 1,
                    key=k,
                )
            )
        self.api.manifest.write_text(''.join(manifest), encoding='utf-8')
        self.api.snapshot.write_text(json.dumps(rows[::-1]), encoding='utf-8')
        selected = [line for line in self.table if line.split('\t')[1] in self.entries]
        assert self.api.review_groups is not None
        self.api.review_groups.write_text(
            'group\tkey\n' + '\n'.join(reversed(selected)), encoding='utf-8'
        )
        count = import_snapshots([self.api, *extra])
        written = {
            line.split('\t')[0]
            for source in (self.api, *extra)
            for line in source.output.read_text(encoding='utf-8').splitlines()
        }
        self.assertEqual(count, len(written))
        return written

    def test_every_group_waits_for_empty_and_nonempty_drafts(self) -> None:
        groups = review.GROUPS.values()
        for members in groups:
            self.entries.update(dict.fromkeys(members, ('text', '译')))
        for index, draft in [(0, ''), (-1, '草稿 %d')]:
            pending = {members[index] for members in groups}
            self.assertEqual(self.load(key=pending, value=draft, stage=0), set())

    def test_confirmed_original_name_counts_but_is_not_written(self) -> None:
        name = 'Achilles Andrada'
        body, mark = self.group(
            'askonia-achilles-fleet', (name + ' lost.', name + ' 战败。'), (name, name)
        )
        self.assertEqual(self.load(), {body})
        self.assertEqual(self.load(key=mark, value=name, stage=0), set())
        for key, value, stage in [
            (mark, '', 1),
            (mark, '', 5),
            (mark, '', 2),
            (mark, ' ', 1),
            (mark, 'Hector', 1),
            (body, name * 2, 1),
            (body, '战败', 1),
            (body, name + '%', 1),
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load(key=key, value=value, stage=stage)
        self.assertEqual(self.load(key=mark, value=name, stage=5), {body})

    def test_rao_empty_legacy_body_does_not_hold_neighbor_back(self) -> None:
        name = 'Horus Yaribay'
        body, mark = self.group(
            'askonia-rao-rebels',
            (name + ' supports Rao.', name + ' 支持 Rao。'),
            (name, name),
        )
        other, _ = self.group(
            'askonia-rao-horus', (name + ' helps.', name + ' 提供援助。'), (name, name)
        )
        self.assertEqual(body, 'starfarer.api.jar#007478')
        self.assertEqual(self.load(key=body, stage=0), {other})
        self.assertEqual(self.load(key=mark, stage=0), {other})
        self.assertEqual(self.load(), {other, body})
        with self.assertRaisesRegex(ValueError, '高亮'):
            self.load(key=body, value='只有 Rao。')
        with self.assertRaisesRegex(ValueError, '空白'):
            self.load(key=body, value='', stage=5)

    def test_hyder_corrects_only_two_marks_and_preserves_breaks(self) -> None:
        name = 'Oxana Hyder'
        corrected = (name + "'", name)
        first = self.group(
            'askonia-hyder-arrest',
            (name + ' arrested.\n\nReport.', name + ' 被捕。\n\n详情。'),
            corrected,
        )
        second = self.group(
            'askonia-hyder-defection',
            (name + ' defected.', name + ' 倒戈。'),
            corrected,
        )
        self.assertEqual(self.load(), set(first + second))
        self.assertEqual(self.load(key=first[1], stage=0), set(second))
        for key in (first[1], second[1]):
            for mark in (name + "'", 'Hyder'):
                with self.assertRaises(ValueError):
                    self.load(key=key, value=mark)
        with self.assertRaisesRegex(ValueError, '尾撇号'):
            self.load(key=second[0], value=name + "' 倒戈。")
        with self.assertRaisesRegex(ValueError, '换行'):
            self.load(key=first[0], value=name + ' 被捕。\n详情。')

    def test_shared_highlight_and_joined_command(self) -> None:
        branches = self.group(
            'askonia-dissolution',
            ('A1', '强权灭亡'),
            ('A2', '强权崩溃'),
            ('A3', '强权被吞并'),
            ('A', '强权'),
        )
        command = self.group(
            'askonia-command',
            ('If High Command', '若最高指挥部'),
            (' is disrupted.', '瘫痪。'),
            ('High Command', '最高指挥部'),
        )
        self.assertEqual(self.load(), set(branches + command))
        before = self.api.output.read_bytes()
        for key in branches[:3]:
            with self.assertRaisesRegex(ValueError, '高亮'):
                self.load(key=key, value='消亡。')
        with self.assertRaisesRegex(ValueError, '高亮'):
            self.load(key=command[1], value='最高指挥部瘫痪。')
        with self.assertRaisesRegex(ValueError, '格式参数'):
            self.load(key=command[1], value='在 %2$s 瘫痪。')
        self.assertEqual(before, self.api.output.read_bytes())

    def test_event_indexes_do_not_restart_at_fragment_boundaries(self) -> None:
        prefix, _, last = self.group(
            'askonia-fuel',
            ('Fuel ', '燃料'),
            (' %s: %s points ', '%s：%s 点'),
            ('below %s.', '低于 %s。'),
        )
        self.assertEqual(self.load(), set(self.entries))
        self.assertEqual(self.load(key=prefix, stage=0), set())
        with self.assertRaisesRegex(ValueError, '格式参数'):
            self.load(key=last, value='低于 %1$s。')

    def test_consistency_does_not_spread_drafts(self) -> None:
        independent = self.group('order-days', ('days', '天'), ('day', '天'))
        left, right = review._SAME[4]
        self.entries[left] = self.entries[right] = ('Support', '援助')
        self.assertEqual(self.load(key=right, stage=0), {*independent, left})
        with self.assertRaisesRegex(ValueError, '必须一致'):
            self.load(key=right, value='支持')
        with self.assertRaisesRegex(ValueError, '必须一致'):
            self.load(key=independent[0], value='日')

    def test_force_size_and_jump_replacement(self) -> None:
        body, mark = self.group(
            'force-small',
            ('A %s force with capital ship', '%s特遣队有一艘主力舰'),
            ('capital ship', '一艘主力舰'),
        )
        size = review._SIZE['force-small']
        self.entries[size] = ('Small', '小型')
        jump = self.group(
            'jump-high',
            ('Fuel %s, %s, %s supplies', '燃料%s，%s，补给%s'),
            ('lowers readiness', '战备降低'),
        )
        self.assertEqual(self.load(), set(self.entries))
        self.assertEqual(self.load(key=size, stage=0), {body, mark, *jump})
        with self.assertRaisesRegex(ValueError, '高亮'):
            self.load(key=body, value='%s特遣队有一艘主力舰和小型舰船')
        with self.assertRaisesRegex(ValueError, '高亮'):
            self.load(key=jump[0], value='燃料%s，战备降低%s，补给%s')
        with self.assertRaisesRegex(ValueError, '高亮'):
            self.load(key=mark, value='小型')

    def test_only_confirmed_names_can_stay_unchanged_in_a_pair(self) -> None:
        body, mark = self.group(
            'parts-smod', ('With s-mods', '装有 s-mods'), ('s-mods', 's-mods')
        )
        with self.assertRaisesRegex(ValueError, '缺少译文'):
            self.load()
        self.assertEqual(self.load(key=mark, stage=0), set())
        self.assertEqual(self.load(key=body, value='With s-mods'), set())

    def test_market_dependency_is_one_way(self) -> None:
        independent = self.group('order-days', ('days', '天'), ('day', '天'))
        prefix = min(review._MARKET & review._ON_OR_AT)
        self.entries[prefix] = ('Go to ', '前往')
        for k in review._api(5048, 5050):
            self.entries[k] = (', ', '，')
        for k in review._api(5057, 5059):
            self.entries[k] = (', a size %s ', '，规模：%s，')
        for k in review._api(5049, 5051, 5058, 5060, 5061):
            self.entries[k] = ('in hyperspace', '位于超空间')
        obf = SnapshotFiles(
            self.root / 'obf.tsv', self.root / 'obf.json', self.root / 'obf'
        )
        at, on = 'starfarer_obf.jar#000835', 'starfarer_obf.jar#000836'
        obf.manifest.write_text(
            _tsv('at', key=at) + _tsv('on', key=on, ordinal=2), encoding='utf-8'
        )
        obf.snapshot.write_text(
            json.dumps([_row('at', '', key=at), _row('on', '', key=on)]),
            encoding='utf-8',
        )
        self.assertEqual(
            self.load(obf, key=prefix, stage=0),
            (set(self.entries) - {prefix}) | {at, on},
        )
        self.assertEqual(self.load(obf), set(self.entries) | {at, on})
        with self.assertRaisesRegex(ValueError, '市场模板'):
            self.load(obf, key='starfarer.api.jar#005057', stage=0)
        with self.assertRaisesRegex(ValueError, '格式参数'):
            self.load(obf, key='starfarer.api.jar#005057', value='，规模：')
        for text in ('', '　', '{'):
            with (
                self.subTest(text=text),
                self.assertRaisesRegex(ValueError, '市场前缀'),
            ):
                self.load(obf, key=prefix, value=text)

        self.entries[prefix] = ('Go to ', '前往{')
        for k in review._api(5048, 5050):
            self.entries[k] = (', ', '}，')
        for k in review._api(5057, 5059):
            self.entries[k] = (', a size %s ', '}，规模：{%s}，')
        self.assertEqual(self.load(obf), set(self.entries) | {at, on})
        obf.snapshot.write_text(
            json.dumps([_row('at', '在', key=at), _row('on', '', key=on)]),
            encoding='utf-8',
        )
        with self.assertRaisesRegex(ValueError, '市场介词'):
            self.load(obf)
        self.assertTrue(set(independent) <= self.load(obf, key=prefix, stage=0))
