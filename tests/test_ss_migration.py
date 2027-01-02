"""ss_tool.migration 离线词条变更清单工具单元测试。"""

from __future__ import annotations

import ast
import copy
import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ss_tool.migration import (  # noqa: E402
    DEFAULT_RETIRED_VERSION,
    apply,
    export_active,
    is_retired,
    plan,
)


def _row(
    key: str,
    original: str,
    translation: str = '',
    stage: int = 0,
    context: str = '',
    *,
    entry_id: int | None = None,
    extra: dict | None = None,
) -> dict:
    item: dict = {
        'key': key,
        'original': original,
        'translation': translation,
        'stage': stage,
        'context': context,
    }
    if entry_id is not None:
        item['id'] = entry_id
    if extra is not None:
        item.update(copy.deepcopy(extra))
    return item


class MigrationPlanAndApplyTests(unittest.TestCase):
    def test_jar_context_rename_and_refresh_preserve_notes_and_reverse(self):
        old = 'starfarer.api.jar:game/A$1.class#"Hi":2'
        key = 'starfarer.api.jar#000013'
        header = (
            '版本：0.98.5a-RC9/v3\n中间名：starfarer_api.class_000001#<clinit>\n'
            '原始名：game.A$1.<clinit>'
        )
        note = '\r\n  手工\n疑问说明：原有疑问\n\n'
        v2 = (
            '版本：0.98-RC8 词条格式：v2\n文件：starfarer.api.jar\n'
            '类：game/A$1.class\n常量号：0004\n同值序号：2\n'
            '原始数据："Hi"\n译文数据："含"引号"\n换行"'
        )
        previous = [
            _row(
                old,
                'Hi',
                '含"引号"\n换行',
                2,
                v2 + note,
                entry_id=42,
                extra={'comments': ['a']},
            )
        ]
        current = [{'key': key, 'original': 'Hi', 'context': header}]
        actions = plan(previous, current, renames={old: key})
        updated = apply(previous, actions)
        self.assertEqual(
            updated, [previous[0] | {'key': key, 'context': header + note}]
        )
        self.assertEqual(apply(updated, actions, reverse=True), previous)
        self.assertEqual(plan(updated, current), [])
        self.assertEqual(plan(updated, updated), [])
        a = [updated[0] | {'context': header + '\n说明A\n说明B'}]
        b = [current[0] | {'context': header + '\n说明B\n说明C'}]
        combined = apply(a, plan(a, b))
        self.assertEqual(combined[0]['context'], header + '\n说明A\n说明B\n说明C')
        self.assertEqual(plan(combined, b), [])
        a[0]['context'] = header + '\r\n说明A\r\n说明B'
        b[0]['context'] = header + '\n说明B\r\n说明C\n\n说明B'
        combined = apply(a, plan(a, b))
        self.assertEqual(combined[0]['context'], a[0]['context'] + '\r\n说明C\n\n说明B')
        self.assertEqual(plan(combined, b), [])
        self.assertEqual(apply(combined, plan(a, b), reverse=True), a)
        retired = apply(previous, plan(previous, [], retire=[old]))
        self.assertTrue(retired[0]['context'].startswith(v2 + note.rstrip('\n')))

    def test_intentional_empty_survives_rename_and_source_update(self):
        for stage in (1, 5):
            for original in ('The ', 'An '):
                old = [_row('old', 'The ', '', stage, entry_id=42)]
                current = [{'key': 'new', 'original': original}]
                changes = plan(old, current, renames={'old': 'new'})
                after = apply(old, changes)
                self.assertEqual(after, [dict(old[0], key='new', original=original)])
                self.assertEqual(apply(after, changes, reverse=True), old)
                with self.assertRaises(ValueError):
                    apply([dict(after[0], stage=0)], changes, reverse=True)
                with self.assertRaisesRegex(ValueError, '有意写空'):
                    plan(
                        old, current, renames={'old': 'new'}, questions={'new': '待核'}
                    )

    def test_clear_only_exact_source_copies_on_source_change(self):
        old = [
            _row('a', 'FireAll Old', 'FireAll Old', 5, entry_id=1),
            _row('b', '原文', '原文', 1, entry_id=2),
            _row('c', 'Old', 'Old ', 1, entry_id=3),
            _row('d', 'Old', '旧译', 5, entry_id=4),
            _row('e', 'Old', 'Old', 1, entry_id=5),
        ]
        current = [
            {'key': 'a', 'original': 'FireAll New'},
            {'key': 'moved', 'original': '原文 '},
            {'key': 'c', 'original': 'New'},
            {'key': 'd', 'original': 'New'},
            {'key': 'same', 'original': 'Old'},
        ]
        changes = plan(old, current, renames={'b': 'moved', 'e': 'same'})
        after = apply(old, changes)
        self.assertEqual(
            {r['id']: (r['translation'], r['stage']) for r in after},
            {1: ('', 0), 2: ('', 0), 3: ('Old ', 0), 4: ('旧译', 0), 5: ('Old', 1)},
        )
        self.assertEqual(apply(after, changes, reverse=True), old)

    def test_unchanged_and_context_only_preserve_stage_id_and_custom_attrs(
        self,
    ) -> None:
        old = [
            _row(
                'abilities.csv#go_dark$name',
                'Go Dark',
                '匿踪',
                5,
                '版本：0.98-RC8',
                entry_id=101,
                extra={'extra': {'lock': True}, 'custom_tag': 'keep'},
            ),
            _row(
                'abilities.csv#distress$name',
                'Distress Call',
                '求救呼号',
                -1,
                '版本：0.98-RC8',
                entry_id=102,
            ),
            _row(
                'abilities.csv#burn$desc',
                'Burn faster',
                '加速航行',
                3,
                '版本：0.98-RC8',
                entry_id=103,
            ),
        ]
        current = [
            {
                'key': 'abilities.csv#go_dark$name',
                'original': 'Go Dark',
                'context': '版本：0.98-RC8',
            },
            {
                'key': 'abilities.csv#distress$name',
                'original': 'Distress Call',
                'context': '版本：0.98.5a-RC9',
            },
            {
                'key': 'abilities.csv#burn$desc',
                'original': 'Burn faster',
                'context': '版本：0.98-RC8',
            },
        ]

        old_snapshot = copy.deepcopy(old)
        current_snapshot = copy.deepcopy(current)
        changes = plan(old, current)

        self.assertEqual(old, old_snapshot)
        self.assertEqual(current, current_snapshot)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]['op'], 'update')
        self.assertEqual(changes[0]['old_key'], 'abilities.csv#distress$name')
        self.assertEqual(changes[0]['after']['stage'], -1)
        self.assertEqual(changes[0]['after']['id'], 102)
        self.assertEqual(changes[0]['after']['context'], '版本：0.98.5a-RC9')

        applied = apply(old, changes)
        self.assertEqual(applied[0], old[0])
        self.assertEqual(applied[0]['extra'], {'lock': True})
        self.assertEqual(applied[0]['custom_tag'], 'keep')
        self.assertEqual(applied[1]['stage'], -1)
        self.assertEqual(applied[1]['context'], '版本：0.98.5a-RC9')
        self.assertEqual(applied[2], old[2])

        restored = apply(applied, changes, reverse=True)
        self.assertEqual(restored, old)

    def test_source_change_resets_stage_keeps_translation_and_clean_context(
        self,
    ) -> None:
        old = [
            _row('k#punct', 'Hello.', '你好。', 5, 'ctx0', entry_id=1),
            _row('k#case', 'Hull', '船体', 1, 'ctx0', entry_id=2),
            _row('k#space', 'Burn  level', '航速', 3, 'ctx0', entry_id=3),
            _row('k#fmt', 'Cost: %s', '花费：%s', 5, 'ctx0', entry_id=4),
        ]
        current = [
            {'key': 'k#punct', 'original': 'Hello!', 'context': 'ctx1'},
            {'key': 'k#case', 'original': 'hull', 'context': 'ctx1'},
            {'key': 'k#space', 'original': 'Burn level', 'context': 'ctx1'},
            {'key': 'k#fmt', 'original': 'Cost: %d', 'context': 'ctx1'},
        ]

        changes = plan(old, current)
        self.assertEqual(
            [c['op'] for c in changes], ['update', 'update', 'update', 'update']
        )
        applied = apply(old, changes)
        for idx, row in enumerate(applied):
            self.assertEqual(row['stage'], 0)
            self.assertEqual(row['translation'], old[idx]['translation'])
            self.assertEqual(row['context'], 'ctx1')
            self.assertNotIn(old[idx]['original'], row['context'])
            self.assertNotIn(old[idx]['translation'], row['context'])
            self.assertEqual(row['id'], old[idx]['id'])

        self.assertEqual(apply(applied, changes, reverse=True), old)

    def test_add_new_entry_has_empty_translation_stage_zero_and_no_forged_id(
        self,
    ) -> None:
        old = [_row('k#keep', 'Keep', '保留', 1, 'ctx', entry_id=10)]
        current = [
            {'key': 'k#keep', 'original': 'Keep', 'context': 'ctx'},
            {'key': 'k#new1', 'original': 'New One', 'context': 'ctx-new-1'},
            {'key': 'k#new2', 'original': 'New Two', 'context': 'ctx-new-2'},
        ]
        changes = plan(old, current)
        self.assertEqual([c['op'] for c in changes], ['add', 'add'])
        for c in changes:
            self.assertIsNone(c['before'])
            self.assertIsNone(c['old_key'])
            self.assertNotIn('id', c['after'])
            self.assertEqual(c['after']['translation'], '')
            self.assertEqual(c['after']['stage'], 0)

        applied = apply(old, changes)
        self.assertEqual([r['key'] for r in applied], ['k#keep', 'k#new1', 'k#new2'])
        self.assertNotIn('id', applied[1])
        self.assertNotIn('id', applied[2])
        self.assertEqual(apply(applied, changes, reverse=True), old)

    def test_questions_sets_stage_two_with_note_and_preserves_context(self) -> None:
        old = [
            _row(
                'starfarer_obf.jar#004710',
                'per unit',
                '每',
                5,
                '版本：0.98-RC8\n文件：starfarer_obf.jar',
                entry_id=4710,
                extra={'meta': 'cargo'},
            )
        ]
        current = [
            {
                'key': 'starfarer_obf.jar#004710',
                'original': 'per unit',
                'context': '版本：0.98.5a-RC9\n文件：starfarer_obf.jar',
            }
        ]
        note = '漏译 per unit 且 { 仍可见，请联查 #004711。'
        changes = plan(old, current, questions={'starfarer_obf.jar#004710': note})
        self.assertEqual(len(changes), 1)
        after = changes[0]['after']
        self.assertEqual(after['stage'], 2)
        self.assertEqual(after['translation'], '每')
        self.assertEqual(after['id'], 4710)
        self.assertEqual(after['meta'], 'cargo')
        self.assertIn('版本：0.98.5a-RC9', after['context'])
        self.assertIn(f'疑问说明：{note}', after['context'])

        applied = apply(old, changes)
        self.assertEqual(apply(applied, changes, reverse=True), old)

    def test_rename_same_jar_and_swap_and_key_reuse(self) -> None:
        old = [
            _row(
                'starfarer.api.jar#000001',
                'Alpha',
                '甲',
                5,
                'c1',
                entry_id=1,
                extra={'tag': 'a'},
            ),
            _row(
                'starfarer.api.jar#000002',
                'Beta',
                '乙',
                1,
                'c2',
                entry_id=2,
                extra={'tag': 'b'},
            ),
        ]
        current = [
            {
                'key': 'starfarer.api.jar#000002',
                'original': 'Alpha',
                'context': 'c1-rc9',
            },
            {
                'key': 'starfarer.api.jar#000001',
                'original': 'Beta!',
                'context': 'c2-rc9',
            },
            {
                'key': 'starfarer.api.jar#000003',
                'original': 'Gamma',
                'context': 'c3-rc9',
            },
        ]
        renames = {
            'starfarer.api.jar#000001': 'starfarer.api.jar#000002',
            'starfarer.api.jar#000002': 'starfarer.api.jar#000001',
        }
        changes = plan(
            old,
            current,
            renames=renames,
            questions={'starfarer.api.jar#000002': '联查命名'},
        )
        self.assertEqual([c['op'] for c in changes], ['rename', 'rename', 'add'])
        applied = apply(old, changes)
        by_key = {r['key']: r for r in applied}
        self.assertEqual(by_key['starfarer.api.jar#000002']['id'], 1)
        self.assertEqual(by_key['starfarer.api.jar#000002']['tag'], 'a')
        self.assertEqual(by_key['starfarer.api.jar#000002']['stage'], 2)
        self.assertEqual(by_key['starfarer.api.jar#000001']['id'], 2)
        self.assertEqual(by_key['starfarer.api.jar#000001']['stage'], 0)
        self.assertEqual(by_key['starfarer.api.jar#000001']['translation'], '乙')
        self.assertNotIn('id', by_key['starfarer.api.jar#000003'])
        self.assertEqual(apply(applied, changes, reverse=True), old)

        # 旧键改名腾出位置，同时同名新增
        old2 = [_row('k#A', 'Old A', '旧A', 1, 'c', entry_id=9)]
        cur2 = [
            {'key': 'k#B', 'original': 'Old A', 'context': 'c'},
            {'key': 'k#A', 'original': 'Fresh A', 'context': 'c'},
        ]
        ch2 = plan(old2, cur2, renames={'k#A': 'k#B'})
        app2 = apply(old2, ch2)
        self.assertEqual([r['key'] for r in app2], ['k#B', 'k#A'])
        self.assertEqual(app2[0]['id'], 9)
        self.assertNotIn('id', app2[1])
        self.assertEqual(apply(app2, ch2, reverse=True), old2)

    def test_retire_marks_context_without_deletion_and_export_active_filters(
        self,
    ) -> None:
        old = [
            _row(
                'rules.csv#ArroyoAskAboutZGR4',
                'Combined text',
                '旧组合译文',
                5,
                '版本：0.98-RC8\n文件：rules.csv',
                entry_id=501,
                extra={'extra': {'owner': 'arroyo'}},
            ),
            _row('rules.csv#keep', 'Keep', '保留', 1, '版本：0.98-RC8', entry_id=502),
            _row(
                'rules.csv#older_retired',
                'Legacy',
                '历史',
                5,
                '版本：0.97\n最后适用版本：0.97a',
                entry_id=500,
            ),
        ]
        current = [
            {
                'key': 'rules.csv#keep',
                'original': 'Keep',
                'context': '版本：0.98.5a-RC9',
            },
            {
                'key': 'rules.csv#ArroyoAskAboutZGR4_a',
                'original': 'Split A',
                'context': '版本：0.98.5a-RC9',
            },
            {
                'key': 'rules.csv#ArroyoAskAboutZGR4_b',
                'original': 'Split B',
                'context': '版本：0.98.5a-RC9',
            },
        ]
        changes = plan(old, current, retire=['rules.csv#ArroyoAskAboutZGR4'])
        self.assertEqual([c['op'] for c in changes], ['retire', 'update', 'add', 'add'])

        applied = apply(old, changes)
        # 退役条目不得删除，保留 id、自定义属性、译文与原 stage
        self.assertEqual(len(applied), 5)
        retired_row = applied[0]
        self.assertTrue(is_retired(retired_row))
        self.assertEqual(retired_row['id'], 501)
        self.assertEqual(retired_row['extra'], {'owner': 'arroyo'})
        self.assertEqual(retired_row['translation'], '旧组合译文')
        self.assertEqual(retired_row['stage'], 5)
        self.assertIn(
            f'最后适用版本：{DEFAULT_RETIRED_VERSION}', retired_row['context']
        )

        # 导出当前有效项：包含新增 stage 0，过滤本轮与历史退役项
        active = export_active(applied, active_keys=[c['key'] for c in current])
        self.assertEqual(
            [r['key'] for r in active],
            [
                'rules.csv#keep',
                'rules.csv#ArroyoAskAboutZGR4_a',
                'rules.csv#ArroyoAskAboutZGR4_b',
            ],
        )
        self.assertEqual(active[0]['id'], 502)

        snapshot = export_active(
            applied,
            active_keys=[c['key'] for c in current],
            snapshot_fields_only=True,
        )
        self.assertEqual(
            set(snapshot[0].keys()),
            {'key', 'original', 'translation', 'stage', 'context'},
        )

        # 原样还原
        self.assertEqual(apply(applied, changes, reverse=True), old)

    def test_small_batch_apply_and_reverse_rollback(self) -> None:
        old = [
            _row(
                'starfarer.api.jar#000010',
                'One',
                '一',
                5,
                'v098',
                entry_id=10,
                extra={'k': 1},
            ),
            _row('starfarer.api.jar#000011', 'Two', '二', 1, 'v098', entry_id=11),
            _row('starfarer.api.jar#000012', 'Three', '三', 5, 'v098', entry_id=12),
            _row('starfarer.api.jar#000013', 'Four', '四', 3, 'v098', entry_id=13),
        ]
        current = [
            {'key': 'starfarer.api.jar#000010', 'original': 'One!', 'context': 'v0985'},
            {'key': 'starfarer.api.jar#000011', 'original': 'Two', 'context': 'v0985'},
            {
                'key': 'starfarer.api.jar#000020',
                'original': 'Three',
                'context': 'v0985',
            },
            {'key': 'starfarer.api.jar#000021', 'original': 'Five', 'context': 'v0985'},
        ]
        changes = plan(
            old,
            current,
            renames={'starfarer.api.jar#000012': 'starfarer.api.jar#000020'},
            retire=['starfarer.api.jar#000013'],
            questions={'starfarer.api.jar#000011': '需复核语境'},
            last_version='0.98a-RC8',
        )
        # 5 项变更：update(#10)、update(#11 question)、rename(#12->#20)、
        # retire(#13)、add(#21)
        self.assertEqual(len(changes), 5)

        # 序列化往返模拟离线保存的变更清单文件
        serialized = json.loads(json.dumps(changes, ensure_ascii=False))
        batch1 = serialized[:2]
        batch2 = serialized[2:4]
        batch3 = serialized[4:]

        step1 = apply(old, batch1)
        step2 = apply(step1, batch2)
        step3 = apply(step2, batch3)
        self.assertEqual(step3, apply(old, serialized))

        # 逐批可逆还原
        back2 = apply(step3, batch3, reverse=True)
        self.assertEqual(back2, step2)
        back1 = apply(back2, batch2, reverse=True)
        self.assertEqual(back1, step1)
        back0 = apply(back1, batch1, reverse=True)
        self.assertEqual(back0, old)

        # 负控：第一批之后若被外部篡改（漂移），后续批次与回滚均必须拒绝
        drifted = copy.deepcopy(step1)
        drifted[0]['translation'] = '被手工改写的译文'
        with self.assertRaises(ValueError):
            apply(drifted, batch1, reverse=True)

        drifted2 = copy.deepcopy(step1)
        drifted2[2]['stage'] = 0
        with self.assertRaises(ValueError):
            apply(drifted2, batch2)

    def test_negative_controls_reject_unsafe_or_conflicting_operations(self) -> None:
        old_api = [
            _row('starfarer.api.jar#000001', 'Alpha', '甲', 1, 'c', entry_id=1),
            _row('starfarer.api.jar#000002', 'Beta', '乙', 1, 'c', entry_id=2),
        ]

        # 1. 未明确缺失不能擅自退役
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    }
                ],
            )

        # 2. 跨 Jar 错配拒绝（renames 与 old/current）
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer_obf.jar#000002',
                        'original': 'Beta',
                        'context': 'c',
                    },
                ],
                renames={'starfarer.api.jar#000002': 'starfarer_obf.jar#000002'},
            )
        with self.assertRaises(ValueError):
            plan(
                [_row('starfarer.api.jar#000001', 'Alpha', '甲', 1, 'c')],
                [
                    {
                        'key': 'starfarer_obf.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    }
                ],
                retire=['starfarer.api.jar#000001'],
            )
        with self.assertRaises(ValueError):
            plan(
                [_row('starfarer.api.jar#000001', 'Alpha', '甲', 1, 'c')],
                [{'key': 'rules.csv#x', 'original': 'Alpha', 'context': 'c'}],
                retire=['starfarer.api.jar#000001'],
            )

        # 3. 禁止通过 renames 多对一伪合并（真拆合须传旧退役 + 新键）
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000099',
                        'original': 'Merged',
                        'context': 'c',
                    }
                ],
                renames={
                    'starfarer.api.jar#000001': 'starfarer.api.jar#000099',
                    'starfarer.api.jar#000002': 'starfarer.api.jar#000099',
                },
            )

        # 4. retire 与 current 或 renames 冲突，或未知键
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer.api.jar#000002',
                        'original': 'Beta',
                        'context': 'c',
                    },
                ],
                retire=['starfarer.api.jar#000002'],
            )
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer.api.jar#000003',
                        'original': 'Beta',
                        'context': 'c',
                    },
                ],
                renames={'starfarer.api.jar#000002': 'starfarer.api.jar#000003'},
                retire=['starfarer.api.jar#000002'],
            )
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer.api.jar#000002',
                        'original': 'Beta',
                        'context': 'c',
                    },
                ],
                retire=['starfarer.api.jar#999999'],
            )

        # 5. questions 不能用于新增、改源或空说明
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer.api.jar#000002',
                        'original': 'Beta',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer.api.jar#000003',
                        'original': 'New',
                        'context': 'c',
                    },
                ],
                questions={'starfarer.api.jar#000003': '新增不能标2'},
            )
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha changed',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer.api.jar#000002',
                        'original': 'Beta',
                        'context': 'c',
                    },
                ],
                questions={'starfarer.api.jar#000001': '改源必须为0'},
            )
        with self.assertRaises(ValueError):
            plan(
                old_api,
                [
                    {
                        'key': 'starfarer.api.jar#000001',
                        'original': 'Alpha',
                        'context': 'c',
                    },
                    {
                        'key': 'starfarer.api.jar#000002',
                        'original': 'Beta',
                        'context': 'c',
                    },
                ],
                questions={'starfarer.api.jar#000001': '   '},
            )

        # 6. 非法 stage / bool id / 重复 id
        with self.assertRaises(ValueError):
            plan(
                [_row('k#1', 'A', '甲', True, 'c')],  # type: ignore[arg-type]
                [{'key': 'k#1', 'original': 'A', 'context': 'c'}],
            )
        with self.assertRaises(ValueError):
            plan(
                [
                    _row('k#1', 'A', '甲', 1, 'c', entry_id=1),
                    _row('k#2', 'B', '乙', 1, 'c', entry_id=1),
                ],
                [
                    {'key': 'k#1', 'original': 'A', 'context': 'c'},
                    {'key': 'k#2', 'original': 'B', 'context': 'c'},
                ],
            )

        # 7. apply 拒绝伪造平台 ID 的新增、重复目标键、键冲突以及跨 Jar 变更
        with self.assertRaises(ValueError):
            apply(
                old_api,
                [
                    {
                        'op': 'add',
                        'old_key': None,
                        'new_key': 'starfarer.api.jar#000003',
                        'before': None,
                        'after': {
                            'id': 9999,
                            'key': 'starfarer.api.jar#000003',
                            'original': 'X',
                            'translation': '',
                            'stage': 0,
                            'context': '',
                        },
                    }
                ],
            )
        with self.assertRaises(ValueError):
            apply(
                old_api,
                [
                    {
                        'op': 'add',
                        'old_key': None,
                        'new_key': 'starfarer.api.jar#000002',
                        'before': None,
                        'after': {
                            'key': 'starfarer.api.jar#000002',
                            'original': 'Dup',
                            'translation': '',
                            'stage': 0,
                            'context': '',
                        },
                    }
                ],
            )
        with self.assertRaises(ValueError):
            apply(
                old_api,
                [
                    {
                        'op': 'rename',
                        'old_key': 'starfarer.api.jar#000001',
                        'new_key': 'starfarer_obf.jar#000001',
                        'before': old_api[0],
                        'after': {**old_api[0], 'key': 'starfarer_obf.jar#000001'},
                    }
                ],
            )

        # 8. export_active 对 active_keys 缺项/退役项冲突检测
        retired_rows = [
            _row(
                'k#1',
                'A',
                '甲',
                5,
                f'最后适用版本：{DEFAULT_RETIRED_VERSION}',
                entry_id=1,
            ),
            _row('k#2', 'B', '', 0, 'ctx', entry_id=2),
        ]
        with self.assertRaises(ValueError):
            export_active(retired_rows, active_keys=['k#1', 'k#2'])
        with self.assertRaises(ValueError):
            export_active(retired_rows, active_keys=['k#2', 'k#3'])

    def test_module_uses_stdlib_only_and_no_network_apis(self) -> None:
        source = (REPO_ROOT / 'ss_tool' / 'migration.py').read_text(encoding='utf-8')
        # 项目依赖也逐项审计，禁止间接引入平台客户端。
        modules = {
            'para_tranz.config',
            'para_tranz.version',
            'para_tranz.values',
            'para_tranz.jar_loader.v3_context',
        }
        for module in modules:
            path = REPO_ROOT.joinpath(*module.split('.')).with_suffix('.py')
            source += '\n' + path.read_text(encoding='utf-8')
        tree = ast.parse(source)
        imported_roots: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_roots.add(alias.name.split('.', 1)[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module not in modules:
                    imported_roots.add(node.module.split('.', 1)[0])

        self.assertTrue(
            imported_roots
            <= {
                '__future__',
                'copy',
                'collections',
                'typing',
                're',
                'pathlib',
                'hashlib',
            }
        )
        for forbidden in ('urllib', 'http', 'requests', 'socket', 'paratranz_api'):
            self.assertNotIn(forbidden, source)


if __name__ == '__main__':
    unittest.main()
