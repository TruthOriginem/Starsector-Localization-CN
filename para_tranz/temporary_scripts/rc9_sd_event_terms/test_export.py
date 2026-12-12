"""Isolated unit, round-trip, and negative-control tests for rc9_sd_event_terms."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import zipfile
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

from para_tranz.jar_loader.class_file import JavaClassFile
from para_tranz.jar_loader.constant_table import ConstantTable
from para_tranz.jar_loader.jar_file import JavaJarFile
from para_tranz.temporary_scripts.rc9_sd_event_terms.export import (
    DEFAULT_CORE,
    DEFAULT_USE_POINTER_NAME,
    RC9_PREFIX,
    REPO,
    ExportRejected,
    _check_baseline_isolation,
    audit_rc9_sd_classes,
    resolve_formal_dir,
    run_export,
)
from para_tranz.temporary_scripts.rc9_sd_event_terms.manifest import (
    ANH_FACTOR_CLASSES,
    DEV_TEST_CLASSES,
    NON_VISIBLE_ONLY_CLASSES,
    SD_PACKAGE_PREFIX,
    SDR_CMD_CLASS,
    build_jar_map_item,
    classify_excluded_constant,
)
from para_tranz.utils.mapping import ClassFileMapItem, JarMapItem
from para_tranz.utils.util import DataFile, String


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Rc9SdEventTermsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rc9_jar = DEFAULT_CORE / 'starfarer.api.jar'
        if not cls.rc9_jar.is_file():
            raise unittest.SkipTest(f'缺少 RC9 游戏 Jar：{cls.rc9_jar}')
        if not (Path(tempfile.gettempdir()) / DEFAULT_USE_POINTER_NAME).is_file():
            raise unittest.SkipTest('未配置 RC9 隔离基线')
        cls.formal_dir = resolve_formal_dir()

    def test_manifest_covers_all_83_classes_and_839_constants(self) -> None:
        jar_classes, excluded_records, counts = audit_rc9_sd_classes(self.rc9_jar)
        self.assertEqual(len(jar_classes), 83)
        self.assertEqual(len(DEV_TEST_CLASSES), 8)
        self.assertEqual(len(NON_VISIBLE_ONLY_CLASSES), 14)
        self.assertEqual(sum(counts.values()), 839)
        self.assertEqual(counts['visible'], 212)
        self.assertEqual(len(excluded_records), 627)

        item = build_jar_map_item()
        self.assertEqual(len(item.class_files), 61)
        self.assertEqual(
            sum(len(cf.include_strings) for cf in item.class_files),
            212,
        )

    def test_baseline_isolation_zero_overlap(self) -> None:
        baseline = _check_baseline_isolation(REPO, self.formal_dir)
        self.assertEqual(baseline['rc8_target_classes'], 0)
        self.assertEqual(baseline['map_target_classes'], 0)
        self.assertEqual(baseline['output_target_entries'], 0)
        self.assertGreater(baseline['formal_starfarer_api_rows'], 7000)

    def test_export_roundtrip_and_readonly_inputs(self) -> None:
        watched_paths = [
            REPO / 'para_tranz' / 'para_tranz_map.json',
            REPO / 'para_tranz' / 'output' / 'starfarer.api.json',
            REPO / 'original' / 'starfarer.api.jar',
            REPO / 'localization' / 'starfarer.api.jar',
            self.formal_dir / 'starfarer.api.jar.tsv',
            self.formal_dir / 'jar-all-dispositions.tsv',
        ]
        before_hashes = {p: _sha256(p) for p in watched_paths}

        with tempfile.TemporaryDirectory(prefix='rc9-sd-test-wrap-') as wrap:
            out_dir = Path(wrap) / 'export'
            summary = run_export(
                core_dir=DEFAULT_CORE,
                output_dir=out_dir,
                formal_dir=self.formal_dir,
            )

            self.assertEqual(summary['visible_exported_count'], 212)
            self.assertEqual(summary['anh_factor_visible_count'], 29)
            rt = cast(dict[str, Any], summary['roundtrip_verification'])
            self.assertEqual(rt['stage0_rebuild_status'], 'unchanged')
            self.assertEqual(rt['synthetic_rebuild_status'], 'updated')
            self.assertEqual(rt['synthetic_readback_count'], 212)
            self.assertEqual(rt['changed_class_count'], 61)
            self.assertTrue(rt['javap_verified'])

            delta_raw = json.loads(
                (out_dir / 'para_tranz_map_delta.json').read_text(encoding='utf-8')
            )
            self.assertEqual(len(delta_raw), 1)
            parsed_item = JarMapItem.from_dict(delta_raw[0])
            self.assertEqual(len(parsed_item.class_files), 61)

            stage0_items = DataFile.read_json_strings(
                out_dir / 'stage0' / 'starfarer.api.json'
            )
            self.assertEqual(len(stage0_items), 211)
            combined = DataFile.read_json_strings(
                out_dir / 'combined' / 'starfarer.api.json'
            )
            reuse = DataFile.read_json_strings(out_dir / 'reuse' / 'starfarer.api.json')
            self.assertEqual([s for s in combined if s.stage], reuse)
            self.assertEqual([s for s in combined if not s.stage], stage0_items)
            self.assertTrue(
                all(s.context.startswith(RC9_PREFIX + '\n') for s in combined)
            )
            self.assertEqual(
                [(s.original, s.translation, s.stage) for s in reuse],
                [('preparing for departure', '准备启程', 1)],
            )
            self.assertEqual(rt['reuse_readback_count'], 1)
            self.assertTrue(rt['wrong_version_rejected'])
            self.assertTrue(
                all(s.stage == 0 and s.translation == '' for s in stage0_items)
            )

        after_hashes = {p: _sha256(p) for p in watched_paths}
        self.assertEqual(before_hashes, after_hashes)

    def test_anh_factors_and_unrest_sources_present(self) -> None:
        item = build_jar_map_item()
        with tempfile.TemporaryDirectory(prefix='rc9-sd-anh-') as wrap:
            out_dir = Path(wrap) / 'export'
            run_export(
                core_dir=DEFAULT_CORE,
                output_dir=out_dir,
                formal_dir=self.formal_dir,
                skip_verify=True,
            )
            items = DataFile.read_json_strings(
                out_dir / 'stage0' / 'starfarer.api.json'
            )

        by_key = {s.key: s for s in items}
        anh_items = [
            s for s in items if any(f':{cls}#' in s.key for cls in ANH_FACTOR_CLASSES)
        ]
        self.assertEqual(len(anh_items), 29)
        self.assertTrue(
            any('mop-haired youth' in s.original for s in anh_items),
            '缺少 ANH 青年飞行员提示词条',
        )
        self.assertTrue(
            any('retired general' in s.original for s in anh_items),
            '缺少 ANH 退役将军提示词条',
        )
        self.assertTrue(
            any('experienced officer' in s.original for s in anh_items),
            '缺少 ANH 经验丰富军官提示词条',
        )

        # SDR_CMD unrest sources + SDFuelShortage + SDResolution
        for reason in (
            'ACA insurgent activity',
            'ARC insurgent activity',
            'VSDC insurgent activity',
            'insurgency',
        ):
            self.assertIn(f'starfarer.api.jar:{SDR_CMD_CLASS}#"{reason}"', by_key)

        self.assertIn(
            f'starfarer.api.jar:{SD_PACKAGE_PREFIX}SDFuelShortage.class#'
            '"Outbreak of civil war in the Sindrian Diktat"',
            by_key,
        )
        self.assertIn(
            f'starfarer.api.jar:{SD_PACKAGE_PREFIX}SDResolution.class#'
            '"League-sponsored counter-insugency"',
            by_key,
        )
        self.assertEqual(len(item.class_files), 61)

    def test_negative_control_rejects_mismatched_context_and_unmapped_items(
        self,
    ) -> None:
        item = build_jar_map_item()
        with tempfile.TemporaryDirectory(prefix='rc9-sd-neg-') as wrap:
            tmp = Path(wrap)
            bad_ctx_json = tmp / 'bad_ctx.json'
            DataFile.write_json_strings(
                bad_ctx_json,
                [
                    String(
                        key=f'starfarer.api.jar:{SDR_CMD_CLASS}#"insurgency"',
                        original='insurgency',
                        translation='[TEST-SDR]',
                        stage=1,
                        context=(
                            '版本：0.98.5a-RC9\n'
                            '文件：starfarer.api.jar\n'
                            f'类：{SDR_CMD_CLASS}\n'
                            '常量号：0197\n'
                            '原始数据："insurgency"\n'
                            '译文数据：""'
                        ),
                    )
                ],
            )
            target_jar = tmp / 'bad_ctx.jar'
            status = JavaJarFile.rebuild_jar(
                item,
                original=self.rc9_jar,
                target=target_jar,
                translations=bad_ctx_json,
            )
            self.assertEqual(status, 'updated')  # first creation writes base jar
            status2 = JavaJarFile.rebuild_jar(
                item,
                original=self.rc9_jar,
                target=target_jar,
                translations=bad_ctx_json,
            )
            self.assertEqual(status2, 'unchanged')
            with zipfile.ZipFile(target_jar) as zf:
                ct = ConstantTable(zf.read(SDR_CMD_CLASS))
                vals = {c.string for c in ct.get_utf8_constants_with_string_ref()}
                self.assertIn('insurgency', vals)
                self.assertNotIn('[TEST-SDR]', vals)

            # Unmapped control/ID/DEV strings must be rejected with warning.
            jar_obj = JavaJarFile(
                item.path,
                [asdict(cf) for cf in item.class_files],
                no_auto_load=False,
                original_path=self.rc9_jar,
                translation_path=self.rc9_jar,
            )
            try:
                res_cf = jar_obj.class_files[f'{SD_PACKAGE_PREFIX}SDResolution.class']
                with self.assertLogs('JavaClassFile', level='WARNING'):
                    updated = res_cf.update_strings(
                        [
                            String(
                                key='neg1',
                                original="lion's guard",
                                translation='[TEST-LG]',
                                stage=1,
                                context=(
                                    '版本：0.98-RC8 词条格式：v2\n'
                                    '文件：starfarer.api.jar\n'
                                    f'类：{SD_PACKAGE_PREFIX}SDResolution.class\n'
                                    '常量号：0916\n'
                                    '原始数据："lion\'s guard"\n'
                                    '译文数据：""'
                                ),
                            ),
                            String(
                                key='neg2',
                                original='navigation',
                                translation='[TEST-NAV]',
                                stage=1,
                                context=(
                                    '版本：0.98-RC8 词条格式：v2\n'
                                    '文件：starfarer.api.jar\n'
                                    f'类：{SD_PACKAGE_PREFIX}SDResolution.class\n'
                                    '常量号：0894\n'
                                    '原始数据："navigation"\n'
                                    '译文数据：""'
                                ),
                            ),
                        ]
                    )
                self.assertEqual(updated, 0)
            finally:
                jar_obj.close_files()

            # EXTRA_REF enum constant protection.
            stage_item = JarMapItem(
                type='jar',
                path='starfarer.api.jar',
                class_files=[
                    ClassFileMapItem(
                        path=f'{SD_PACKAGE_PREFIX}SDDevastation$Stage.class',
                        include_strings=['START'],
                    )
                ],
            )
            stage_jar = JavaJarFile(
                stage_item.path,
                [asdict(cf) for cf in stage_item.class_files],
                no_auto_load=False,
                original_path=self.rc9_jar,
                translation_path=self.rc9_jar,
            )
            try:
                stage_cf = stage_jar.class_files[
                    f'{SD_PACKAGE_PREFIX}SDDevastation$Stage.class'
                ]
                with self.assertLogs('JavaClassFile', level='WARNING'):
                    updated_enum = stage_cf.update_strings(
                        [
                            String(
                                key='neg_enum',
                                original='START',
                                translation='[TEST-ENUM]',
                                stage=1,
                                context=(
                                    '版本：0.98-RC8 词条格式：v2\n'
                                    '文件：starfarer.api.jar\n'
                                    f'类：{SD_PACKAGE_PREFIX}SDDevastation$Stage.class\n'
                                    '常量号：0005\n'
                                    '原始数据："START"\n'
                                    '译文数据：""'
                                ),
                            )
                        ]
                    )
                self.assertEqual(updated_enum, 0)
                parsed = JavaClassFile.parse_jar_string_context(
                    stage_cf.get_strings()[0].context
                )
                self.assertEqual(parsed.original, 'START')
            finally:
                stage_jar.close_files()

    def test_negative_control_rejects_bad_paths_and_unknown_constant(self) -> None:
        self.assertIsNone(
            classify_excluded_constant(SDR_CMD_CLASS, 'BrandNewUntriagedString', False)
        )
        with self.assertRaises(ExportRejected):
            run_export(
                core_dir=DEFAULT_CORE,
                output_dir=REPO / 'para_tranz' / 'output',
                formal_dir=self.formal_dir,
                skip_verify=True,
            )
        with tempfile.TemporaryDirectory(prefix='rc9-sd-existing-') as existing_dir:
            with self.assertRaises(ExportRejected):
                run_export(
                    core_dir=DEFAULT_CORE,
                    output_dir=Path(existing_dir),
                    formal_dir=self.formal_dir,
                    skip_verify=True,
                )


if __name__ == '__main__':
    unittest.main()
