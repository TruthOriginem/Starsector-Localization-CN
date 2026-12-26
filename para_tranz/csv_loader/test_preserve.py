import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from para_tranz.csv_loader import rules_review
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String


class CsvPreserveTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def csv_file(self, data, name='sample.csv', ids='id'):
        original = self.root / 'original' / name
        translation = self.root / 'translation' / name
        original.parent.mkdir(parents=True, exist_ok=True)
        translation.parent.mkdir(parents=True, exist_ok=True)
        original.write_bytes(data)
        translation.write_bytes(data)
        return CsvFile(Path(name), ids, {'text'}, original, translation), translation

    def update(self, csv, row_id, value, stage=1):
        key = csv.generate_string_key(row_id, 'text')
        csv.update_strings(
            [
                String(
                    key,
                    'English',
                    value,
                    stage,
                    csv.generate_row_context(csv.original_id_data[row_id]),
                )
            ]
        )

    def test_unchanged_preserves_bytes_and_empty_records(self):
        data = b'id,,text,,note\r\n1,,"Hello",,x\n\r\n,, , ,\r\n2,,World,,y\n'
        csv, path = self.csv_file(data)
        csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_partial_update_preserves_other_fields_and_line_endings(self):
        data = (
            b'id,text,note,more\r\n1,Hello,"a\x92\x93\x94 ""quoted""",'
            b'literal\\n^n\n2,World,keep,end\r\n'
        )
        csv, path = self.csv_file(data)
        self.update(csv, ('1',), '你好')
        csv.save_file()
        self.assertEqual(
            path.read_bytes(), data.replace(b'1,Hello,', '1,你好,'.encode())
        )

    def test_composite_id_quoted_multiline_and_second_save(self):
        data = b'id,variant,text,note\nA,one,Hello,first\r\nA,two,World,second\n'
        csv, path = self.csv_file(data, ids=['id', 'variant'])
        self.update(csv, ('A', 'two'), '你好 "船长"\n第二行^n末尾')
        csv.save_file()
        expected = data.replace(b'World', '"你好 ""船长""\r\n第二行\\n末尾"'.encode())
        self.assertEqual(path.read_bytes(), expected)
        csv.save_file()
        self.assertEqual(path.read_bytes(), expected)
        reloaded = CsvFile(
            Path('sample.csv'), ['id', 'variant'], {'text'}, csv.original_path, path
        )
        self.assertEqual(
            reloaded.translation_id_data[('A', 'two')]['text'],
            '你好 "船长"\n第二行^n末尾',
        )

    def test_stage_zero_does_not_write(self):
        data = b'id,text\n1,Hello\n'
        csv, path = self.csv_file(data)
        self.update(csv, ('1',), '未完成', stage=0)
        self.assertEqual(csv.translation_id_data[('1',)]['text'], 'Hello')
        csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_direct_clear_preserves_other_fields(self):
        data = b'id,text,note\n1,"Hello",keep\r\n'
        csv, path = self.csv_file(data)
        csv.translation_id_data[('1',)]['text'] = ''
        csv.save_file()
        self.assertEqual(path.read_bytes(), b'id,text,note\n1,,keep\r\n')

    def test_duplicate_text_header_rejects_update(self):
        data = b'id,text,text,note\n1,first,second,keep\n'
        csv, path = self.csv_file(data)
        self.update(csv, ('1',), '你好')
        with self.assertRaises(ValueError):
            csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_missing_physical_column_rejects_update(self):
        data = b'id,note,text\n1,keep\n'
        csv, path = self.csv_file(data)
        csv.translation_id_data[('1',)]['text'] = '你好'
        with self.assertRaises(ValueError):
            csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_external_change_rejects_update(self):
        data = b'id,text,note\n1,Hello,keep\n'
        csv, path = self.csv_file(data)
        self.update(csv, ('1',), '你好')
        external = b'id,text,note\n1,Hello,external\n'
        path.write_bytes(external)
        with self.assertRaises(ValueError):
            csv.save_file()
        self.assertEqual(path.read_bytes(), external)

    def test_replace_failure_preserves_target_and_cleans_temporary_file(self):
        data = b'id,text,note\n1,Hello,keep\n'
        csv, path = self.csv_file(data)
        self.update(csv, ('1',), '你好')
        before = set(path.parent.iterdir())
        with patch('os.replace', side_effect=OSError('replace failed')) as replace:
            with self.assertRaises(OSError):
                csv.save_file()
        replace.assert_called_once()
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual(set(path.parent.iterdir()), before)

    def test_control_column_update_is_rejected(self):
        data = b'id,text,note\n1,Hello,keep\n'
        csv, path = self.csv_file(data)
        csv.translation_id_data[('1',)]['note'] = 'changed'
        with self.assertRaises(ValueError):
            csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_duplicate_empty_headers_preserve_values_on_update(self):
        data = b'id,,text,,note\n1,left,Hello,right,keep\r\n'
        csv, path = self.csv_file(data)
        self.update(csv, ('1',), '你好')
        csv.save_file()
        self.assertEqual(path.read_bytes(), data.replace(b'Hello', '你好'.encode()))

    def test_reject_unrepresentable_input_before_replacement(self):
        data = b'id,text,note\n1,Hello,\xff\n'
        for bad in ('\udcff', 'one\rtwo', r'one\ntwo'):
            with self.subTest(bad=bad):
                csv, path = self.csv_file(data)
                csv.translation_id_data[('1',)]['text'] = bad
                with self.assertRaises(ValueError):
                    csv.save_file()
                self.assertEqual(path.read_bytes(), data)

    def test_noop_does_not_reformat_permissive_input(self):
        data = b'id,text,n\x92te\n1,Hello,"foo"bar\n'
        csv, path = self.csv_file(data)
        csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_reject_unvalidated_rows_and_changed_ids(self):
        data = b'id,text\n1,Hello\n#2,comment\n'
        for change in ('detached', 'comment', 'id'):
            with self.subTest(change=change):
                csv, path = self.csv_file(data)
                if change == 'detached':
                    csv.translation_data[0] = {'id': '1', 'text': 'changed'}
                elif change == 'comment':
                    csv.translation_data[1]['text'] = 'changed'
                else:
                    csv.translation_data[0]['id'] = 'other'
                with self.assertRaises(ValueError):
                    csv.save_file()
                self.assertEqual(path.read_bytes(), data)

    def test_blank_records_before_real_change_and_no_final_newline(self):
        data = b'id,text,note\r\n\r\n1,Hello,\xff\n\n2,World,"line\nend"'
        csv, path = self.csv_file(data)
        self.update(csv, ('2',), '中文,逗号')
        csv.save_file()
        self.assertEqual(
            path.read_bytes(), data.replace(b'World', '"中文,逗号"'.encode())
        )

    def test_duplicate_id_header_rejects_change(self):
        data = b'id,id,text\n1,2,Hello\n'
        csv, path = self.csv_file(data)
        self.update(csv, ('2',), '你好')
        with self.assertRaises(ValueError):
            csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_reject_read_only_target(self):
        data = b'id,text\n1,Hello\n'
        csv, path = self.csv_file(data)
        self.update(csv, ('1',), '你好')
        path.chmod(0o444)
        try:
            with self.assertRaises(PermissionError):
                csv.save_file()
            self.assertEqual(path.read_bytes(), data)
        finally:
            path.chmod(0o600)

    def test_bad_option_id_still_rejected(self):
        data = b'id,text,options\n1,Hello,leave:Leave\n'
        csv, path = self.csv_file(data, name='rules.csv')
        csv.text_column_names.add('options')
        csv.translation_id_data[('1',)]['options'] = 'other:离开'
        with self.assertRaisesRegex(ValueError, '选项ID'):
            csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def test_additional_rules_table_uses_dialogue_validation(self):
        data = b'id,text,script,options\n1,,,2:leave:Leave\n'
        csv, path = self.csv_file(data, name='data/campaign/rules/askoniaCrisis2.csv')
        row = csv.translation_id_data[('1',)]
        row['options'] = '2:wrong:离开'
        with self.assertRaisesRegex(ValueError, '选项ID'):
            csv.save_file()
        row['options'] = '2:leave:离开'
        row['script'] = 'Highlight one\nHighlight two'
        with self.assertRaisesRegex(ValueError, '高亮命令'):
            csv.save_file()
        self.assertEqual(path.read_bytes(), data)

    def rule(self, rule_id, name='data/campaign/rules.csv'):
        data = f'id,text,script,options\n{rule_id},Hello,,leave:Leave\n'
        csv, _ = self.csv_file(data.encode(), name=name)
        key = (rule_id,)
        return csv, csv.original_id_data[key], csv.translation_id_data[key]

    def test_reviewed_reflows_only_suppress_text_line_counts(self):
        self.assertEqual(len(rules_review._REVIEWED_REFLOWS), 13)
        for key, pair in rules_review._REVIEWED_REFLOWS.items():
            with self.subTest(key=key):
                csv, original, row = self.rule(
                    key.removeprefix('rules.csv#').removesuffix('$text')
                )
                original['text'], row['text'] = pair
                row['script'] = 'Highlight "缺失目标"'
                with self.assertLogs(csv.logger, level='WARNING') as logs:
                    csv.validate_before_save()
                self.assertEqual(len(logs.output), 1)
                self.assertIn('缺失了高亮命令目标', logs.output[0])

    def test_reviewed_reflow_requires_exact_key_path_and_both_texts(self):
        rule = 'gaRRMissionTextPirate3'
        path = 'data/campaign/rules.csv'
        source = 'Academician Sebestyen looks up, reassured.\n\n"So you\'ll do it?"'
        target = (
            'Sebestyen 院士抬起头来，显然对此感到欣慰。"那么，您同意接下这项任务？"'
        )
        csv, original, row = self.rule(rule, path)
        original['text'], row['text'] = source, target
        with self.assertNoLogs(csv.logger, level='WARNING'):
            csv.validate_before_save()
        for name, rule_id, before, after in (
            (path, rule, source + '!', target),
            (path, rule, source, target + '!'),
            (path, 'other', source, target),
            ('other/rules.csv', rule, source, target),
        ):
            with self.subTest(name=name, rule=rule_id, before=before):
                csv, original, row = self.rule(rule_id, name)
                original['text'], row['text'] = before, after
                with self.assertLogs(csv.logger, level='WARNING') as logs:
                    csv.validate_before_save()
                self.assertIn('原文行数', logs.output[0])

    def test_stock_bribe_only_suppresses_known_highlight(self):
        csv, original, row = self.rule('ise_offerBribeSelNotEnough')
        original['script'] = row['script'] = (
            'SetTextHighlights $ise_bribeAmountDGSSetShortcut cutCommLink "ESCAPE"'
        )
        original['text'] = 'Pay $ise_bribeAmountDGS'
        row['text'] = '支付\n星币'
        with self.assertLogs(csv.logger, level='WARNING') as logs:
            csv.validate_before_save()
        self.assertEqual(len(logs.output), 2)
        self.assertIn('缺失了原文中的token', logs.output[0])
        self.assertIn('原文行数', logs.output[1])
        row['text'] = '支付 $ise_bribeAmountDGS 星币'
        row['script'] += ' "新增目标"'
        with self.assertLogs(csv.logger, level='WARNING') as logs:
            csv.validate_before_save()
        self.assertIn('新增目标', logs.output[0])
        self.assertIn('ESCAPE', logs.output[0])

    def test_stock_threats_do_not_cover_same_script_neighbor(self):
        prefix = 'AdjustRepActivePerson VENGEFUL -50\nSetTextHighlightColors bad\n'
        for rule in ('PLLeaveThreatsC2', 'PLLeaveThreatsD2'):
            csv, original, row = self.rule(rule)
            original['script'] = prefix + 'Highlight "will never be allowed to rejoin"'
            row['script'] = prefix + 'Highlight "再也不能加入联盟"'
            if rule == 'PLLeaveThreatsC2':
                with self.assertNoLogs(csv.logger, level='WARNING'):
                    csv.validate_before_save()
                original['text'] += ' will never be allowed to rejoin'
            with self.assertLogs(csv.logger, level='WARNING') as logs:
                csv.validate_before_save()
            self.assertIn('再也不能加入联盟', logs.output[0])

    def test_stock_hyder_requires_unchanged_fallback(self):
        csv, original, row = self.rule(
            'SDSErelayHyderInterruptAngry3', 'data/campaign/rules/askoniaCrisis2.csv'
        )
        original['script'] = row['script'] = (
            '$global.sdse_hyderDeniedNegotiations = true\n'
            'AddTextSmall "Hyder unequivocally rejects your assistance" highlight\n'
            'Highlight "critical high interest"\nResumeNormalMusic\n'
            'EndConversation DO_NOT_FIRE\nHideVisual'
        )
        with self.assertNoLogs(csv.logger, level='WARNING'):
            csv.validate_before_save()
        row['options'] = 'leave:离开'
        with self.assertLogs(csv.logger, level='WARNING') as logs:
            csv.validate_before_save()
        self.assertIn('critical high interest', logs.output[0])
        row['options'] = 'wrong:离开'
        with self.assertRaisesRegex(ValueError, '选项ID'):
            csv.validate_before_save()

    def test_highlights_allow_natural_chinese_in_text_and_options(self):
        data = b'id,text,script,options\n1,Hello,,leave:Leave\n'
        csv, _ = self.csv_file(data, name='rules.csv')
        row = csv.translation_id_data[('1',)]
        row['text'] = '可能在短期内被摧毁。售价：123,456。'
        row['options'] = 'leave:立即离开此地'
        row['script'] = 'Highlight "短期内被摧毁" "123,456" "离开" $runtime'
        with self.assertNoLogs(csv.logger, level='WARNING'):
            csv.validate_before_save()

    def test_highlights_require_matching_text_and_complete_numbers(self):
        data = b'id,text,script,options\n1,Hello,,leave:Leave\n'
        csv, _ = self.csv_file(data, name='rules.csv')
        row = csv.translation_id_data[('1',)]
        row['text'] = '售价：123,456。折扣：7.5%。库存：２，３４５。倍率：１．２。'
        row['options'] = 'leave:立即离开'
        for target in (
            '撤退',
            '立即 离开',
            '123',
            '456',
            '23',
            '7',
            '5%',
            '３４５',
            '２',
        ):
            with self.subTest(target=target):
                row['script'] = f'SetTextHighlights "{target}"'
                with self.assertLogs(csv.logger, level='WARNING') as logs:
                    csv.validate_before_save()
                self.assertIn('缺失了高亮命令目标', logs.output[0])

    def test_highlights_do_not_hide_missing_tokens_or_line_changes(self):
        data = b'id,text,script\n1,Hello $market,\n'
        csv, _ = self.csv_file(data, name='rules.csv')
        row = csv.translation_id_data[('1',)]
        row['text'] = '即将抵达\n目的地。'
        row['script'] = 'Highlight "抵达"'
        with self.assertLogs(csv.logger, level='WARNING') as logs:
            csv.validate_before_save()
        self.assertIn('缺失了原文中的token', logs.output[0])
        self.assertIn('原文行数', logs.output[1])

    def test_duplicate_highlights_rejected_without_writing(self):
        data = b'id,text,script\r\n1,Hello,"Highlight one\nHighlight two"\r\n'
        csv, path = self.csv_file(data, name='rules.csv')
        with self.assertRaisesRegex(ValueError, '高亮命令'):
            csv.save_file()
        self.assertEqual(path.read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
