"""只读 Windows RC8 原版与预览清单，在新建临时副本内演练安装、换字体和恢复。"""

import argparse
import hashlib
import re
import sys
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

from game_integrity import validate_original_game_folder
from preview_manifest import COMMITS, COVER, GAME, TARGET, encode, isolated, verify
from preview_zip import _check_ancestors
from rc8_baseline import require
from rehearsal_audit import assert_tree, expected_tree, tree
from rehearsal_settings import patch_settings
from rehearsal_transaction import PREFIX, SETTINGS, ChangeSet, InjectedFailure
from windows_preview import copy_inputs, staging

# 有向欧拉回路，六种切换各一次，结束时可用首次安装的原始备份直接回滚。
ROUTE = (
    'lantinghei',
    'simsong',
    'lantinghei',
    'zongyi',
    'simsong',
    'zongyi',
    'lantinghei',
)
ADDED = {
    'graphics/fonts/orbitron12condensed_0.png',
    'localization_license.txt',
    'localization_version.json',
}
CUSTOM = '"普通":[9,8,7,255], # 玩家自定义'.encode()


def _player_fixture(game: Path) -> bytes:
    for name in (
        'mods/fixture/mod_info.json',
        'saves/fixture/campaign.xml',
        'screenshots/fixture.png',
        'starsector-core/data/config/unknown.txt',
        'starsector-core/graphics/fonts/unknown.fnt',
    ):
        path = game / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(f'preserve {name}'.encode())
    (game / 'saves/fixture/empty').mkdir()
    path = game / PREFIX / SETTINGS
    raw = path.read_bytes()
    newline = b'\r\n' if b'\r\n' in raw else b'\n'
    header = b'"designTypeColors":{' + newline
    require(raw.count(header) == raw.count(b'"fps":60,') == 1, '玩家配置夹具失锚')
    player = raw.replace(b'"fps":60,', b'"fps":73,').replace(
        header, header + b'\t\t' + CUSTOM + newline
    )
    path.write_bytes(player)
    return player


def _fault(change: ChangeSet, settings: bytes, count: int, expected: dict) -> None:
    try:
        change.apply(settings, fail_after=count)
    except InjectedFailure:
        assert_tree(expected, tree(change.core.parent))
    else:
        raise AssertionError('未触发指定故障')


def _exercise(
    temp: Path, root: Path, profiles: dict, *, expected_added=ADDED, cover=COVER
) -> dict:
    game = temp / 'game'
    player = _player_fixture(game)
    initial = tree(game)
    source = root / ROUTE[0] / SETTINGS
    _check_ancestors(source)
    translated = source.read_bytes()
    require(
        hashlib.sha256(translated).hexdigest()
        == profiles[ROUTE[0]][SETTINGS]['sha256'],
        '配置模板与预览清单不符',
    )
    settings = patch_settings(player, translated)
    require(
        b'"fps":73,' in settings
        and settings.count(CUSTOM) == 1
        and len(settings.splitlines()) == len(player.splitlines()) + 23
        and all(
            re.search(rb'(?m)^[ \t]*"' + key + rb'": *true,', settings)
            for key in (b'cjkMode', b'showCNTranslationCredits')
        )
        and patch_settings(settings, translated) == settings,
        '玩家设置保护或幂等校验失败',
    )
    states = {
        font: expected_tree(initial, profiles[font], settings) for font in COMMITS
    }
    first = states[ROUTE[0]]

    def install() -> ChangeSet:
        return ChangeSet(temp, root / ROUTE[0], initial, first)

    interrupted = install()
    added = {
        name for name, item in interrupted.entries.items() if item['before'] is None
    }
    require(added == expected_added, '新增目标与预期基准不一致')
    # 在新增图集已写入、但后续文件尚未写入时失败，覆盖新增和替换两条恢复路径。
    cut = (
        list(interrupted.entries).index('graphics/fonts/orbitron12condensed_0.png') + 1
    )
    _fault(interrupted, settings, cut, initial)
    installed = install()
    installed.apply(settings)
    observed = tree(game)
    assert_tree(first, observed)
    font_file = game / PREFIX / 'graphics/fonts/orbitron12condensed.fnt'
    require(
        b'page id=0 file="orbitron12condensed_0.png"' in font_file.read_bytes(),
        '私有字体图集引用错误',
    )
    no_op = ChangeSet(temp, root / ROUTE[0], observed, first)
    no_op.apply(settings)
    require(not no_op.entries, '同字体复跑不应写入')
    assert_tree(first, tree(game))
    switches = []
    for previous, current in pairwise(ROUTE):
        if not switches:
            _fault(
                ChangeSet(temp, root / current, first, states[current]),
                settings,
                3,
                first,
            )
        change = ChangeSet(temp, root / current, states[previous], states[current])
        require(set(change.entries) == cover, '字体切换与许可文件集合不一致')
        change.apply(settings)
        assert_tree(states[current], tree(game))
        switches.append(
            {'from': previous, 'to': current, 'written': sorted(change.entries)}
        )

    # 玩家安装后又改了设置时，整批恢复必须在改动其他文件之前拒绝。
    live = game / PREFIX / SETTINGS
    edited = settings.replace(b'"fps":73,', b'"fps":74,')
    live.write_bytes(edited)
    try:
        installed.restore()
    except ValueError as exc:
        require(SETTINGS in str(exc), '恢复未因预期的玩家改动拒绝')
        assert_tree(
            {**first, PREFIX + SETTINGS: hashlib.sha256(edited).hexdigest()}, tree(game)
        )
    else:
        raise AssertionError('恢复覆盖了玩家后续修改')
    live.write_bytes(settings)  # 只撤回本演练注入的改动。
    installed.restore()
    assert_tree(initial, tree(game))
    return {
        'checked_tree_entries': len(initial),
        'install': installed.entries,
        'added': sorted(added),
        'replaced': len(installed.entries) - len(added),
        'repeat_writes': len(no_op.entries),
        'switches': switches,
        'restored_after_writes': {'install': cut, 'switch': 3},
        'post_install_edit_refused': True,
        'initial_tree_restored': True,
    }


def rehearse(root: Path, digest: str, target: str, game: Path, output: Path) -> dict:
    root = isolated(root, new=False)
    output = isolated(output, new=True)
    require(game.is_absolute(), '请指定原版游戏根目录的绝对路径')
    _check_ancestors(game)
    game = game.resolve(strict=True)
    require(
        not root.is_relative_to(game)
        and not game.is_relative_to(root)
        and not output.is_relative_to(root)
        and not output.is_relative_to(game),
        '输入与输出必须独立',
    )
    data = verify(root, digest, target, ROUTE[0])
    original = validate_original_game_folder(game, GAME)
    with staging(output) as (temp, ready):
        copy_inputs(game, temp / 'game')
        validate_original_game_folder(temp / 'game', GAME)
        results = _exercise(temp, root, data['profiles'])
        validate_original_game_folder(game, GAME)
        verify(root, digest, target, ROUTE[0])
        report = {
            'mode': 'isolated-files-only',
            'release_ready': False,
            'target': target,
            'manifest_sha256': digest,
            'stock': asdict(original),
            **results,
        }
        (ready / 'rehearsal.json').write_bytes(encode(report))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='M1 预览根目录')
    parser.add_argument('--digest', required=True, help='M1 构建时独立保存的清单摘要')
    parser.add_argument('--game', type=Path, required=True, help='只读原版游戏根目录')
    parser.add_argument('--target', choices=[TARGET], required=True)
    parser.add_argument('--output', type=Path, required=True, help='仅输出报告的新目录')
    args = parser.parse_args()
    require(
        sys.platform == 'win32' and sys.version_info[:2] == (3, 14),
        '需要 Windows 和 Python 3.14',
    )
    report = rehearse(args.root, args.digest, args.target, args.game, args.output)
    print(
        '隔离演练通过：',
        report['replaced'],
        '个替换，',
        len(report['added']),
        '个新增，',
        len(report['switches']),
        '次切换，完整恢复。',
    )


if __name__ == '__main__':
    main()
