"""中文菜单与命令行共用的操作入口。"""

import json
import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

from ss_tool import files, jars, review_groups, stock, texts
from ss_tool.paths import REPO_ROOT as _REPO
from ss_tool.paths import RepoPaths
from ss_tool.snapshots import check_snapshot

_MARKER = 'starsector-core/starfarer.api.zip'


def _verify(repo: Path, game: Path, command: str, full: bool) -> None:
    manifest = RepoPaths(repo).stock_manifest
    if not manifest.is_file():
        raise ValueError(f'缺少已确认的原版清单：{manifest.relative_to(repo)}')
    if repo.is_relative_to(game) or game.is_relative_to(repo):
        raise ValueError('原版目录与仓库必须相互独立')
    if full:
        stock.verify_game(game, manifest)
        return
    required = {_MARKER}
    patterns = texts.text_inputs(repo)
    if command in ('build', 'package'):
        required.add('starsector-core/' + files.NAME_TABLE)
    if command in ('build', 'package', 'check'):
        required.update('starsector-core/' + name for name in jars.BUILD_INPUTS)
        required.update(
            'starsector-core/graphics/ui/' + name for name in files.UI_IMAGES
        )
        patterns.extend(
            [
                'starsector-core/graphics/fonts/*.fnt',
                'starsector-core/graphics/fonts/*.png',
            ]
        )
    stock.verify_inputs(game, manifest, required, patterns)


def _search(snapshot: Path, query: str) -> None:
    needle = query.strip().casefold()
    if not needle:
        raise ValueError('搜索内容不能为空')
    if not snapshot.is_dir():
        raise ValueError('缺少词条快照')
    count = 0
    for file in sorted(snapshot.rglob('*.json')):
        for row in json.loads(file.read_text(encoding='utf-8')):
            values = [row[k] for k in ('key', 'original', 'translation')]
            if any(needle in value.casefold() for value in values):
                print(file.relative_to(snapshot), *values, sep='\t')
                count += 1
    print(f'找到 {count} 条词条。')


def _publish(source: Path, target: Path, game: Path) -> None:
    """先复制到目标卷再改名，不删除或覆盖已有输出。"""
    target = target.absolute()
    resolved = target.resolve()
    if resolved != target:
        raise ValueError('输出目录不能经过链接或上级路径')
    if resolved.is_relative_to(_REPO) and not any(
        resolved.is_relative_to(_REPO / path) for path in ('build', 'dist')
    ):
        raise ValueError('仓库内只能输出到 build 或 dist')
    if resolved.is_relative_to(game.resolve()):
        raise ValueError('不能写入原版目录')
    if os.path.lexists(target):
        raise ValueError(f'输出已存在：{target}')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix='.ss-') as tmp:
        staged = Path(tmp) / 'output'
        shutil.copytree(source, staged)
        staged.rename(target)
    print(f'已生成：{target}')


def _deliver(repo: Path, game: Path, command: str, work: Path, options: dict) -> None:
    from ss_tool import build, packages

    commit = build.ensure_clean(repo)
    full = options.get('full', False)
    _verify(repo, game, command, full)
    print(f'正在构建 {stock.GAME_VERSION} · {commit[:10]}…', flush=True)
    builds = build.assemble(repo, game, work / 'assemble', options['font'])
    output = work / 'result'
    if command == 'package':
        output.mkdir()
        label = '完整汉化版' if full else '独立汉化包'
        print(
            f'已构建 {len(builds)} 款字体，正在生成{label}（{options["format"]}）…',
            flush=True,
        )
        packages.package(
            repo, game, builds, output, full=full, format=options['format']
        )
        parent = RepoPaths(repo).dist
    else:
        for name, source in builds.items():
            (output / name).mkdir(parents=True)
            source.rename(output / name / 'localization')
        parent = RepoPaths(repo).build
    if build.ensure_clean(repo) != commit:
        raise ValueError('构建期间 Git 提交发生变化')
    dest = parent / f'{commit[:10]}-{uuid4().hex[:8]}'
    _publish(output, dest, game)
    if command == 'package':
        for item in sorted(dest.rglob('*')):
            if item.is_file():
                size = item.stat().st_size / 1024**2
                print(f'  {item.relative_to(dest)}（{size:.1f} MiB）')


def run(command: str, **options) -> int:
    repo = _REPO
    paths = RepoPaths(repo)
    snapshot = paths.snapshot
    if command == 'review-groups':
        rows = review_groups.catalog(repo)
        print('id\tdescription\tfile\tkey')
        for row in rows:
            print(*row, sep='\t')
        return 0
    if command == 'search':
        _search(snapshot, options['query'])
        return 0
    if command == 'check' and options.get('snapshot'):
        count = check_snapshot(snapshot)
        print(f'本地快照质量检查完成：{count} 条词条。')
        return 0
    game = stock.resolve_game_root(repo)
    if command == 'entries':
        from ss_tool.entries import maintain

        maintain(repo, game, **options)
        return 0
    if command not in ('build', 'package'):
        _verify(repo, game, command, options.get('full', False))
    if command == 'extract':
        with tempfile.TemporaryDirectory(dir=files.temporary_root(repo, game)) as tmp:
            key = options['key']
            output = options.get('output')
            if output is None:
                if not isinstance(key, str):
                    raise ValueError('提取多个 Jar 键必须指定 --output 新目录')
                jars.extract_entry(repo, snapshot, Path(tmp), key)
            else:
                keys = [key] if isinstance(key, str) else key
                staged, _ = jars.stage_entries(repo, snapshot, Path(tmp), keys)
                _publish(staged, Path(output), game)
    elif command == 'check':
        print(f'原版校验通过：{stock.GAME_VERSION}')
    elif command == 'sync':
        from ss_tool.sync import sync

        source = options.get('from_dir')
        if source is not None and not source.strip():
            raise ValueError('请指定离线词条目录')
        sync(
            repo,
            game,
            Path(source) if source is not None else None,
            project=options.get('project'),
            update_version=options.get('update_version', True),
        )
        print(
            f'已同步至 {snapshot} 和 {paths.localization}。'
            '请检查两处 git diff，提交后再打包。'
        )
    elif command in ('export', 'build', 'package'):
        temp = files.temporary_root(repo, game)
        with tempfile.TemporaryDirectory(prefix='ss-', dir=temp) as tmp:
            work = Path(tmp)
            if command == 'export':
                project = options.get('project', review_groups.DEFAULT_PROJECT)
                dest = work / 'snapshot'
                jars.validate_jars(repo, snapshot, work / 'jars')
                texts.export_texts(
                    repo, game, snapshot, paths.localization, dest, project=project
                )
                for jar in jars.TRANSLATABLE:
                    name = jar.removesuffix('.jar') + '.json'
                    shutil.copy2(snapshot / name, dest / name)
                jars.refresh_contexts(repo, dest, work / 'jars', project=project)
                target = (
                    options.get('output') or paths.build / f'export-{uuid4().hex[:8]}'
                )
                _publish(dest, Path(target), game)
            else:
                _deliver(repo, game, command, work, options)
    else:
        raise ValueError(f'未知命令：{command}')
    return 0
