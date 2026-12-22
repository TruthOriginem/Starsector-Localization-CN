from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ss_tool.stock import (  # noqa: E402
    GAME_VERSION,
    HASH_ALGORITHM,
    MANIFEST_FORMAT,
    PLATFORM,
    SCHEMA_VERSION,
    StockError,
    build_stock_manifest,
    main,
    resolve_game_root,
    verify_game,
)


def _create_sample_tree(root: Path) -> None:
    (root / 'empty_dir').mkdir(parents=True)
    (root / 'starsector-core' / 'data').mkdir(parents=True)
    (root / 'starsector.exe').write_bytes(b'exe-content')
    (root / 'starsector-core' / 'starfarer.api.jar').write_bytes(b'jar-content')
    (root / 'starsector-core' / 'data' / '中文.txt').write_text(
        '测试内容', encoding='utf-8'
    )


def _make_junction(link_path: Path, target_path: Path) -> bool:
    if os.name == 'nt':
        result = subprocess.run(
            ['cmd', '/c', 'mklink', '/J', str(link_path), str(target_path)],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
    try:
        os.symlink(target_path, link_path, target_is_directory=True)
        return True
    except OSError:
        return False


def _make_file_symlink(link_path: Path, target_path: Path) -> bool:
    try:
        os.symlink(target_path, link_path)
        return True
    except OSError:
        return False


class ResolveGameRootTest(unittest.TestCase):
    def test_process_env_takes_priority_over_dotenv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / 'repo'
            repo.mkdir()
            (repo / '.env').write_text(
                'ORIGINAL_GAME_FOLDER="from_dotenv"\n', encoding='utf-8'
            )
            with mock.patch.dict(
                os.environ, {'ORIGINAL_GAME_FOLDER': 'from_env/游戏'}, clear=True
            ):
                resolved = resolve_game_root(repo)
                self.assertEqual(
                    resolved, Path(os.path.abspath(repo / 'from_env/游戏'))
                )

    def test_dotenv_supports_quotes_spaces_chinese_bom_and_relative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / '工作区'
            repo.mkdir()
            env_content = (
                '\ufeff# 注释行\n'
                'PARATRANZ_API_KEY=secret_token_do_not_leak\n'
                'export ORIGINAL_GAME_FOLDER = '
                '"../Starsector 中文版/0985 RC9" # 行尾注释\n'
            )
            (repo / '.env').write_text(env_content, encoding='utf-8')
            with mock.patch.dict(
                os.environ, {'ORIGINAL_GAME_FOLDER': '   '}, clear=True
            ):
                resolved = resolve_game_root(repo)
                self.assertNotIn('PARATRANZ_API_KEY', os.environ)
                self.assertEqual(
                    resolved,
                    Path(os.path.abspath(repo / '../Starsector 中文版/0985 RC9')),
                )

    def test_dotenv_single_quotes_and_hash_inside_quotes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            target = Path(tmp) / 'Game #1' / '星际 0985'
            (repo / '.env').write_text(
                f"ORIGINAL_GAME_FOLDER='{target}' # note\n", encoding='utf-8'
            )
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(resolve_game_root(repo), Path(os.path.abspath(target)))

    def test_missing_or_invalid_dotenv_does_not_leak_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            secret = 'SECRET_TOKEN_XYZ_999'
            (repo / '.env').write_text(
                f'PARATRANZ_API_KEY={secret}\nOTHER_CRED=abc123\n',
                encoding='utf-8',
            )
            with mock.patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(StockError) as ctx:
                    resolve_game_root(repo)
                msg = str(ctx.exception)
                self.assertNotIn(secret, msg)
                self.assertNotIn('PARATRANZ_API_KEY', msg)
                self.assertNotIn('OTHER_CRED', msg)

    def test_rejects_unclosed_quote_empty_or_half_anchored_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for bad in ('"unclosed', '""', '"a" trailing', '\\root_only'):
                (repo / '.env').write_text(
                    f'ORIGINAL_GAME_FOLDER={bad}\n', encoding='utf-8'
                )
                with mock.patch.dict(os.environ, {}, clear=True):
                    with self.assertRaises(StockError):
                        resolve_game_root(repo)

    def test_does_not_follow_symlink_when_resolving(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / 'repo'
            real_game = base / 'real_game'
            link_game = base / 'link_game'
            repo.mkdir()
            real_game.mkdir()
            if not _make_junction(link_game, real_game):
                self.skipTest('当前环境不支持创建目录联接或符号链接')
            (repo / '.env').write_text(
                'ORIGINAL_GAME_FOLDER="../link_game"\n', encoding='utf-8'
            )
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(resolve_game_root(repo), link_game)


class BuildAndVerifyGameTest(unittest.TestCase):
    def test_build_manifest_fixed_metadata_and_full_verify_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            manifest_path = base / 'manifest' / 'game.json'
            _create_sample_tree(game)

            manifest = build_stock_manifest(game, manifest_path)
            self.assertEqual(manifest['format'], MANIFEST_FORMAT)
            self.assertEqual(manifest['schema_version'], SCHEMA_VERSION)
            self.assertEqual(manifest['game_version'], GAME_VERSION)
            self.assertEqual(manifest['platform'], PLATFORM)
            self.assertEqual(manifest['hash_algorithm'], HASH_ALGORITHM)
            self.assertEqual(manifest['file_count'], 3)
            self.assertEqual(manifest['directory_count'], 3)
            self.assertIn('empty_dir', manifest['directories'])

            verify_game(game, manifest_path)
            verify_game(
                game,
                manifest_path,
                required=['starsector.exe', 'starsector-core/data/中文.txt'],
            )

    def test_full_tree_rejects_extra_modified_and_missing_items(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            manifest_path = base / 'game.json'
            _create_sample_tree(game)
            build_stock_manifest(game, manifest_path)

            # 多余文件（夹带）
            extra_file = game / 'saves' / 'save1.sav'
            extra_file.parent.mkdir()
            extra_file.write_bytes(b'save')
            with self.assertRaisesRegex(StockError, '多余'):
                verify_game(game, manifest_path)
            extra_file.unlink()
            extra_file.parent.rmdir()

            # 多余空目录
            extra_dir = game / 'mods'
            extra_dir.mkdir()
            with self.assertRaisesRegex(StockError, '多余目录'):
                verify_game(game, manifest_path)
            extra_dir.rmdir()

            # 内容改动
            exe = game / 'starsector.exe'
            original = exe.read_bytes()
            exe.write_bytes(b'tampered!!!')
            with self.assertRaisesRegex(StockError, '内容不符'):
                verify_game(game, manifest_path)
            exe.write_bytes(original)

            # 缺失文件与缺失空目录
            exe.unlink()
            with self.assertRaisesRegex(StockError, '缺失文件'):
                verify_game(game, manifest_path)
            exe.write_bytes(original)

            (game / 'empty_dir').rmdir()
            with self.assertRaisesRegex(StockError, '缺失目录'):
                verify_game(game, manifest_path)

    def test_required_verifies_only_specified_files_and_rejects_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            manifest_path = base / 'game.json'
            _create_sample_tree(game)
            build_stock_manifest(game, manifest_path)

            # 加入多余的 mods / saves / 日志以及另一文件的改动，required 只核对指定文件
            (game / 'saves').mkdir()
            (game / 'saves' / 'slot.xml').write_bytes(b'save')
            (game / 'starsector.exe').write_bytes(b'modified-other')

            verify_game(
                game,
                manifest_path,
                required=['starsector-core/starfarer.api.jar'],
            )

            # 即使存在无关的链接目录，也不影响指定文件的核对
            extra_target = base / 'outside_mods'
            extra_target.mkdir()
            _make_junction(game / 'mods', extra_target)
            verify_game(
                game,
                manifest_path,
                required=['starsector-core/starfarer.api.jar'],
            )

            # 被核对文件被改动则失败
            with self.assertRaisesRegex(StockError, '内容不符'):
                verify_game(game, manifest_path, required=['starsector.exe'])

            # required 不可为空，也不可传裸字符串
            invalid_inputs: list[Any] = [
                [],
                (),
                set(),
                (x for x in ()),
                'starsector.exe',
                b'a',
            ]
            for invalid in invalid_inputs:
                with self.assertRaises(StockError):
                    verify_game(game, manifest_path, required=invalid)

    def test_rejects_case_mismatch_on_disk_and_in_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            manifest_path = base / 'game.json'
            _create_sample_tree(game)
            build_stock_manifest(game, manifest_path)

            # required 中的大小写不符
            with self.assertRaisesRegex(StockError, '大小写'):
                verify_game(game, manifest_path, required=['Starsector.exe'])
            with self.assertRaisesRegex(StockError, '大小写'):
                verify_game(
                    game,
                    manifest_path,
                    required=['starsector.exe', 'Starsector.exe'],
                )

            # 模拟 Windows 大小写不敏感盘上被改名成不同大小写
            exe = game / 'starsector.exe'
            temp_exe = game / 'starsector.exe.tmp_rename'
            exe.rename(temp_exe)
            temp_exe.rename(game / 'Starsector.exe')

            with self.assertRaisesRegex(StockError, '大小写'):
                verify_game(game, manifest_path, required=['starsector.exe'])
            with self.assertRaisesRegex(StockError, '缺失|多余'):
                verify_game(game, manifest_path)

    def test_rejects_path_escape_and_unsafe_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            manifest_path = base / 'game.json'
            _create_sample_tree(game)
            data = build_stock_manifest(game, manifest_path)

            unsafe_paths = [
                '',
                '../secret.txt',
                'starsector-core/../starsector.exe',
                './starsector.exe',
                '/starsector.exe',
                'starsector.exe/',
                'starsector-core//starfarer.api.jar',
                'starsector-core\\starfarer.api.jar',
                'C:/starsector.exe',
                'starsector.exe:stream',
                'starsector.exe ',
                'starsector.exe.',
                'CON',
                'starsector-core/nul.txt',
                'bad\x00name',
            ]
            for bad in unsafe_paths:
                with self.assertRaises(StockError, msg=bad):
                    verify_game(game, manifest_path, required=[bad])

            # 清单内部路径逃逸也要拒绝
            bad_manifest = base / 'bad_escape.json'
            tampered = json.loads(json.dumps(data))
            tampered['files']['../escape.txt'] = {
                'size': 0,
                'sha256': '0' * 64,
            }
            tampered['file_count'] += 1
            bad_manifest.write_text(json.dumps(tampered), encoding='utf-8')
            with self.assertRaises(StockError):
                verify_game(game, bad_manifest)

    def test_rejects_symlinks_and_junctions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            manifest_path = base / 'game.json'
            _create_sample_tree(game)
            build_stock_manifest(game, manifest_path)

            # root 本身是目录联接
            link_root = base / 'link_root'
            if not _make_junction(link_root, game):
                self.skipTest('当前环境不支持创建目录联接')
            with self.assertRaisesRegex(StockError, '符号链接或重解析点'):
                verify_game(link_root, manifest_path)
            with self.assertRaisesRegex(StockError, '符号链接或重解析点'):
                build_stock_manifest(link_root)

            # 替换子目录为联接点
            outside = base / 'outside'
            outside.mkdir()
            (outside / '中文.txt').write_text('测试内容', encoding='utf-8')
            data_dir = game / 'starsector-core' / 'data'
            (data_dir / '中文.txt').unlink()
            data_dir.rmdir()
            self.assertTrue(_make_junction(data_dir, outside))

            with self.assertRaisesRegex(StockError, '符号链接或重解析点'):
                verify_game(
                    game,
                    manifest_path,
                    required=['starsector-core/data/中文.txt'],
                )
            with self.assertRaisesRegex(StockError, '符号链接或重解析点'):
                verify_game(game, manifest_path)

            # 若允许文件符号链接，也检查文件符号链接
            link_file = game / 'link.bin'
            if _make_file_symlink(link_file, game / 'starsector.exe'):
                with self.assertRaisesRegex(StockError, '符号链接或重解析点'):
                    build_stock_manifest(game)

    def test_rejects_manifest_case_alias_duplicate_keys_and_version_errors(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            manifest_path = base / 'game.json'
            _create_sample_tree(game)
            data = build_stock_manifest(game, manifest_path)

            bad_cases = [
                {'format': 'other-format'},
                {'schema_version': 2},
                {'schema_version': True},
                {'game_version': '0.98a-RC8'},
                {'platform': 'linux'},
                {'hash_algorithm': 'md5'},
                {'file_count': 999},
                {'directory_count': 999},
                {'total_bytes': 999},
                {'tree_sha256': 'not-a-hash'},
            ]
            for patch in bad_cases:
                tampered = json.loads(json.dumps(data))
                tampered.update(patch)
                bad_file = base / 'bad_version.json'
                bad_file.write_text(json.dumps(tampered), encoding='utf-8')
                with self.assertRaises(StockError, msg=str(patch)):
                    verify_game(game, bad_file)

            # 清单内部大小写别名碰撞
            alias_manifest = json.loads(json.dumps(data))
            alias_manifest['files']['Starsector.exe'] = alias_manifest['files'][
                'starsector.exe'
            ]
            alias_manifest['file_count'] += 1
            alias_manifest['total_bytes'] += alias_manifest['files']['starsector.exe'][
                'size'
            ]
            bad_alias = base / 'bad_alias.json'
            bad_alias.write_text(json.dumps(alias_manifest), encoding='utf-8')
            with self.assertRaisesRegex(StockError, '大小写别名碰撞'):
                verify_game(game, bad_alias)

            # JSON 重复键
            dup_json = base / 'dup.json'
            dup_json.write_text(
                '{"format":"starsector-stock-manifest","format":"starsector-stock-manifest"}',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(StockError, '重复键'):
                verify_game(game, dup_json)

    def test_cli_refuses_overwrite_without_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'game'
            out = base / 'out.json'
            _create_sample_tree(game)

            self.assertEqual(main([str(game), str(out)]), 0)
            self.assertTrue(out.is_file())
            with self.assertRaisesRegex(StockError, '已存在'):
                main([str(game), str(out)])
            self.assertEqual(main([str(game), str(out), '--overwrite']), 0)


if __name__ == '__main__':
    unittest.main()
