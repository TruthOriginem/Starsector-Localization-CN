import csv
import json
import tempfile
import unittest
from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import DataFile, String
from ss_tool import texts
from ss_tool.rules_highlights import projected
from ss_tool.snapshots import read_entries
from tests.fixtures import copy_exclusions

_RULES = Path('data/campaign/rules.csv')
_FIRE = '\nFireBest gaTJ_briefing5response'
_JUMP = 'SetTextHighlights "Transverse Jump"'
_PERSON = 'SetTextHighlights "Scylla Coureuse"'
_EN = _PERSON + ' "Transverse Jump"' + _FIRE
_CN = _PERSON + ' "横轴跳跃"' + _FIRE


def _pair(rule, original, script, translated, command, stages):
    base = f'rules.csv#{rule}$'
    return {
        base + 'text': String(base + 'text', original, translated, stages[0]),
        base + 'script': String(base + 'script', script, command, stages[1]),
    }


class RulesHighlightsTest(unittest.TestCase):
    def briefing(self, stages, body='Scylla Coureuse 研究横轴跳跃', script=_CN):
        return _pair(
            'gaTJMissionText5',
            'Scylla Coureuse researched Transverse Jump',
            _PERSON + '\n' + _JUMP + _FIRE,
            body,
            script,
            stages,
        )

    def test_briefing_merges_in_order_and_preserves_fire_best(self):
        for stages in ((0, 0), (0, 5), (1, 0), (5, 1)):
            with self.subTest(stages=stages):
                pair = self.briefing(stages)
                self.assertEqual(
                    projected(pair)['rules.csv#gaTJMissionText5$script'],
                    _CN if stages[0] else _EN,
                )
                self.assertEqual(
                    pair['rules.csv#gaTJMissionText5$script'].translation, _CN
                )

    def test_approved_rewording_can_change_target_with_body(self):
        pair = self.briefing(
            (1, 5),
            'Scylla Coureuse 提出了横向跃迁',
            _CN.replace('横轴跳跃', '横向跃迁'),
        )
        self.assertIn('横向跃迁', projected(pair)['rules.csv#gaTJMissionText5$script'])

    def test_bad_commands_and_incomplete_bindings_fail(self):
        for pair in (
            self.briefing((1, 1), script=''),
            self.briefing((0, 1), script=_CN.replace(_FIRE, '')),
            self.briefing((0, 1), script=_CN + _FIRE),
            self.briefing((1, 5), script=_CN.replace('横轴跳跃', '$variable')),
        ):
            with self.subTest(pair=pair), self.assertRaisesRegex(ValueError, '高亮'):
                projected(pair)
        pair = self.briefing((1, 5))
        pair.pop('rules.csv#gaTJMissionText5$text')
        with self.assertRaisesRegex(ValueError, '缺少'):
            projected(pair)

    def test_uncertain_display_targets_warn_without_blocking_or_using_drafts(self):
        for stage, body, expected in (
            (5, '横轴跳跃 Scylla Coureuse', _CN),
            (5, 'Scylla Coureuse 横轴跳跃和横轴跳跃', _CN),
            (0, 'Scylla Coureuse 横轴跳跃 Transverse Jump', _EN),
            (0, 'Scylla Coureuse', _EN),
            (0, 'Scylla Coureuse 横轴跳跃和横轴跳跃', _EN),
            (1, 'Scylla Coureuse 研究横向跃迁', _CN),
        ):
            with self.subTest(stage=stage, body=body):
                pair = self.briefing((1, stage), body)
                messages = []
                result = projected(pair, warn=messages.append)
                key = 'rules.csv#gaTJMissionText5$script'
                self.assertEqual(result[key], expected)
                self.assertEqual(result, projected(pair))
                self.assertEqual(len(messages), 1)
                self.assertIn(key, messages[0])

    def test_published_and_draft_values_round_trip_without_reading_drafts(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        game, dest, snapshot = root / 'game', root / 'dest', root / 'snapshot'
        mapping = root / 'para_tranz/para_tranz_map.json'
        mapping.parent.mkdir()
        copy_exclusions(root)
        mapping.write_text(
            json.dumps(
                [
                    {
                        'type': 'csv',
                        'path': _RULES.as_posix(),
                        'id_column_name': 'id',
                        'text_column_names': ['text', 'script', 'options'],
                    }
                ]
            ),
            encoding='utf-8',
        )
        rows = self.briefing((0, 5), '不应使用正文草稿')
        rows.update(
            _pair(
                'StrandedInDeepSpace2',
                'Use Transverse Jump.',
                _JUMP,
                '不应使用正文草稿',
                'SetTextHighlights "横轴跳跃"',
                (0, 5),
            )
        )
        rows.update(
            _pair(
                'mercs_leavingInitial',
                'A high-priority call.',
                'Highlight "high-priority call"',
                '收到高优先级通讯请求。',
                '草稿\nFireBest Wrong',
                (5, 0),
            )
        )
        option = 'rules.csv#mercs_leavingInitial$options'
        rows[option] = String(option, 'answer:Answer', 'answer:接受', 5)
        source = game / 'starsector-core' / _RULES
        source.parent.mkdir(parents=True)
        with source.open('w', encoding='utf-8', newline='') as stream:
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
            for rule in (
                'StrandedInDeepSpace2',
                'gaTJMissionText5',
                'mercs_leavingInitial',
            ):
                base = f'rules.csv#{rule}$'
                writer.writerow(
                    [
                        rule,
                        '',
                        '',
                        rows[base + 'script'].original,
                        rows[base + 'text'].original,
                        rows[option].original if rule == 'mercs_leavingInitial' else '',
                    ]
                )
        rel = _RULES.with_suffix('.json')
        DataFile.write_json_strings(snapshot / rel, list(rows.values()))
        with self.assertNoLogs(CsvFile.logger, level='WARNING'):
            texts.render_texts(root, game, snapshot, dest)
        path = dest / _RULES
        _, _, records = CsvFile.load_csv(path, 'id')
        self.assertEqual(records['StrandedInDeepSpace2',]['script'], _JUMP)
        self.assertEqual(records['gaTJMissionText5',]['script'], _EN)
        mercs = records['mercs_leavingInitial',]
        self.assertEqual(mercs['script'], 'Highlight "高优先级通讯请求"')
        self.assertEqual(mercs['text'], '收到高优先级通讯请求。')
        self.assertEqual(mercs['options'], 'answer:接受')
        texts.export_texts(root, game, snapshot, dest, root / 'export')
        exported = read_entries(root / 'export' / rel)
        for key, row in rows.items():
            self.assertEqual(
                (exported[key].stage, exported[key].translation),
                (row.stage, row.translation),
            )
        path.write_bytes(
            path.read_bytes().replace(b'FireBest gaTJ_', b'FireBest changed_')
        )
        with self.assertRaisesRegex(ValueError, '联审实写值'):
            texts.export_texts(root, game, snapshot, dest, root / 'bad')
