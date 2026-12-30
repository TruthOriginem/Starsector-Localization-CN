"""当前版本 Jar 快照校验和从原版构建。"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from para_tranz import arc_unrest
from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import (
    SnapshotFiles,
    export_snapshot,
    import_snapshots,
)
from ss_tool import review_groups, texts, unidentified_vessel
from ss_tool.files import collect_files, temporary_root, unique_members
from ss_tool.stock import GAME_VERSION, PLATFORM

TRANSLATABLE = ('starfarer.api.jar', 'starfarer_obf.jar')
BUILD_INPUTS = (*TRANSLATABLE, 'fs.common_obf.jar', 'fs.sound_obf.jar')
_VERSION = f'{GAME_VERSION}/{PLATFORM}'
_PACKAGE = 'org.fossic.starsector.preprocessing.v3'


def _prepare_java(repo: Path, work: Path) -> Path:
    source = repo / 'jar_pre_processing'
    project = work / 'java-project'
    project.mkdir()
    shutil.copy2(source / 'pom.xml', project / 'pom.xml')
    shutil.copytree(source / 'src', project / 'src')
    return project


def _cached_maven(repo: Path) -> Path:
    properties = repo / 'jar_pre_processing/.mvn/wrapper/maven-wrapper.properties'
    lines = properties.read_text(encoding='utf-8').splitlines()
    url = next(
        line.split('=', 1)[1].strip()
        for line in lines
        if line.startswith('distributionUrl=')
    )
    name = Path(urlparse(url).path).name.removesuffix('.zip').removesuffix('-bin')
    digest = hashlib.sha256(url.encode('utf-8')).hexdigest()
    home = Path(os.environ.get('MAVEN_USER_HOME', Path.home() / '.m2'))
    executable = (
        home
        / 'wrapper/dists'
        / name
        / digest
        / 'bin'
        / ('mvn.cmd' if os.name == 'nt' else 'mvn')
    )
    if not executable.is_file():
        raise RuntimeError('找不到 Maven Wrapper 的本地缓存，请先准备指定版本的 Maven')
    return executable


def _run_java(
    repo: Path, project: Path, work: Path, main: str, args: list[Path], *, compile: bool
) -> None:
    temp = work / 'java-temp'
    temp.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.update(TEMP=str(temp), TMP=str(temp))
    if any('"' in str(arg) for arg in args):
        raise ValueError('Jar 构建路径不能包含双引号')
    arguments = ' '.join(f'"{arg}"' for arg in args)
    maven_home = _cached_maven(repo).parent.parent
    launchers = list((maven_home / 'boot').glob('plexus-classworlds-*.jar'))
    if len(launchers) != 1:
        raise RuntimeError('Maven Wrapper 缓存不完整，请重新准备缓存')
    java = (
        Path(os.environ['JAVA_HOME'])
        / 'bin'
        / ('java.exe' if os.name == 'nt' else 'java')
        if os.environ.get('JAVA_HOME')
        else shutil.which('java')
    )
    if not java:
        raise RuntimeError('找不到 Java，请检查 JAVA_HOME 和 PATH')
    cmd = [
        str(java),
        '-Dfile.encoding=UTF-8',
        f'-Djava.io.tmpdir={temp}',
        '-classpath',
        str(launchers[0]),
        f'-Dclassworlds.conf={maven_home / "bin/m2.conf"}',
        f'-Dmaven.home={maven_home}',
        f'-Dmaven.multiModuleProjectDirectory={project}',
        'org.codehaus.plexus.classworlds.launcher.Launcher',
        '-o',
        '-B',
        '-q',
    ]
    if compile:
        cmd.append('compile')
    cmd += [
        'exec:java',
        f'-Dexec.mainClass={_PACKAGE}.{main}',
        f'-Dexec.args={arguments}',
    ]
    try:
        result = subprocess.run(
            cmd,
            cwd=project,
            env=env,
            text=True,
            encoding='utf-8',
            errors='replace',
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
    except OSError as exc:
        raise RuntimeError('无法运行 Maven，请检查 Java 和 Maven') from exc
    # 构建时会再次检查同一份计划，只在首次校验时报告排版提示。
    if main == 'SnapshotPlanCheck':
        messages = [
            line.removeprefix('SS_WARN: ')
            for line in dict.fromkeys(result.stdout.splitlines())
            if line.startswith('SS_WARN: ')
        ]
        for message in messages:
            print('警告：' + message, file=sys.stderr)
        if len(messages) > 1:
            print(
                f'Jar 排版提示共 {len(messages)} 条，详情见上方警告。', file=sys.stderr
            )
    if result.returncode:
        # 工作目录会在失败时清理，将诊断单独留在系统临时目录。
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            prefix=f'ss-{main}-',
            dir=temporary_root(repo),
            suffix='.log',
            delete=False,
        ) as log:
            log.write(result.stdout)
        raise RuntimeError(f'Jar 校验或构建失败，详情见 {log.name}')


def _check_numbering(jar: str, manifest: Path, ledger: Path) -> None:
    """已分配的编号必须恰好属于当前绑定、暂挂或永久退役之一。"""
    data = json.loads(
        ledger.read_text(encoding='utf-8'), object_pairs_hook=unique_members
    )
    if not isinstance(data, dict) or set(data) != {
        'nextEntryId',
        'reserved',
        'retired',
    }:
        raise ValueError(f'{jar} 编号账本字段不完整或未知')

    def number(value: object) -> int:
        if (
            not isinstance(value, str)
            or not re.fullmatch(r'[0-9]{6}', value)
            or value == '000000'
        ):
            raise ValueError(f'{jar} 编号非法：{value!r}')
        return int(value)

    limit = number(data['nextEntryId'])
    used: set[int] = set()

    def register(value: str) -> None:
        n = number(value)
        if n >= limit or n in used:
            raise ValueError(f'{jar} 编号越界、重复或已被保留：{value}')
        used.add(n)

    for field in ('retired', 'reserved'):
        if not isinstance(data[field], list):
            raise ValueError(f'{jar} {field} 必须为编号数组')
        for value in data[field]:
            register(value)
    with manifest.open(encoding='utf-8') as stream:
        for line in stream:
            key = line.partition('\t')[0]
            if not key.startswith(jar + '#'):
                raise ValueError(f'{jar} 清单包含其他 Jar 的编号：{key}')
            register(key[len(jar) + 1 :])
    if len(used) != limit - 1:
        raise ValueError(f'{jar} 已分配编号有缺口，请核对绑定、保留和退役清单')


def validate_jars(repo: Path, snapshot: Path, work: Path) -> None:
    """检查完整快照、Tiny 写入位置和跨 Jar 依赖，不生成 Jar。"""
    repo, snapshot, work = (Path(p).resolve() for p in (repo, snapshot, work))
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise ValueError('Jar 工作目录必须为空')
    data = repo / 'para_tranz/jar_v3'
    bindings = data / 'bindings' / _VERSION / 'post-display'
    tiny = repo / 'jar_pre_processing/mappings' / _VERSION / 'display'
    writes = work / 'writes'
    writes.mkdir()
    try:
        sources = []
        for jar in TRANSLATABLE:
            manifest = work / f'{jar}.manifest.tsv'
            merge_manifest(
                data / 'stable' / f'{jar}.tsv', bindings / f'{jar}.tsv', manifest
            )
            _check_numbering(jar, manifest, data / 'numbering' / f'{jar}.json')
            sources.append(
                SnapshotFiles(
                    manifest,
                    snapshot / f'{jar.removesuffix(".jar")}.json',
                    writes / f'{jar}.writes.tsv',
                    review_groups=data / 'review_groups' / f'{jar}.tsv',
                )
            )
        rules = None
        if (snapshot / 'data').exists():
            entries = texts._entries(snapshot / unidentified_vessel.SNAPSHOT)
            (writes / unidentified_vessel.PLAN).write_text(
                unidentified_vessel.predicate(entries), encoding='utf-8'
            )
            rules = texts._entries(snapshot / arc_unrest.RULES)
        import_snapshots(sources, rules=rules)
        project = _prepare_java(repo, work)
        _run_java(
            repo,
            project,
            work,
            'SnapshotPlanCheck',
            [
                tiny / f'{TRANSLATABLE[0]}.tiny',
                writes / f'{TRANSLATABLE[0]}.writes.tsv',
                tiny / f'{TRANSLATABLE[1]}.tiny',
                writes / f'{TRANSLATABLE[1]}.writes.tsv',
            ],
            compile=True,
        )
    except (OSError, ValueError) as exc:
        raise ValueError(f'Jar 快照校验失败：{exc}') from exc


def _append_entries(
    repo: Path, work: Path, path: Path, jar: str, keys: list[str]
) -> bytes:
    """只在暂存副本追加显式指定的键，返回替换前的文件内容。"""
    from para_tranz.config import CONTEXT_HEADER

    before = path.read_bytes()
    rows = json.loads(before.decode('utf-8'), object_pairs_hook=unique_members)
    if (
        not isinstance(rows, list)
        or not rows
        or any(
            not isinstance(r, dict)
            or not isinstance(r.get('context'), str)
            or r['context'].split('\n', 1)[0].rstrip('\r') != CONTEXT_HEADER
            for r in rows
        )
    ):
        raise ValueError(f'{path.name} 不是当前版本的有效快照，请先核对版本')
    requested = set(keys)
    for row in rows:
        if isinstance(key := row.get('key'), str) and key in requested:
            raise ValueError(
                f'本地已存在 {key}，不会覆盖；如需预览上传，请用 ss entries add'
            )

    data = repo / 'para_tranz/jar_v3'
    manifest = work / f'{jar}.catalog.tsv'
    merge_manifest(
        data / 'stable' / f'{jar}.tsv',
        data / 'bindings' / _VERSION / 'post-display' / f'{jar}.tsv',
        manifest,
    )
    empty = work / f'{jar}.empty.json'
    export_snapshot(
        manifest,
        empty,
        reference_version=GAME_VERSION,
        mappings=repo / 'jar_pre_processing/mappings',
    )
    candidates = {r['key']: r for r in json.loads(empty.read_text(encoding='utf-8'))}
    groups = review_groups.jar_index(repo, jar, set(candidates))
    for key in keys:
        if key not in candidates:
            raise ValueError(f'未找到 {key}，请先审核并补齐稳定清单、绑定和编号账本')
        target = candidates[key]
        target['context'] = review_groups.render(target['context'], groups.get(key))
        if not target['original'].strip():
            raise ValueError(f'{key} 新增词条原文不能为空白')
        rows.append(target)
        original = json.dumps(target['original'], ensure_ascii=False)
        print(f'{key} 原文（含空白）：{original}')
    path.write_text(
        json.dumps(rows, ensure_ascii=False, indent=4), encoding='utf-8', newline='\n'
    )
    return before


def stage_entries(
    repo: Path, snapshot: Path, work: Path, keys: list[str]
) -> tuple[Path, dict[Path, bytes]]:
    """复制完整快照，按 Jar 补齐空译后联合校验一次，保留原地替换的核对依据。"""
    if not keys:
        raise ValueError('请至少指定一个 Jar 键')
    grouped: dict[str, list[str]] = {}
    for key in keys:
        jar = key.partition('#')[0]
        if jar not in TRANSLATABLE or not re.fullmatch(r'[^#]+#[0-9]{6}', key):
            raise ValueError('请提供有效的 Jar 键，例如 starfarer_obf.jar#005106')
        group = grouped.setdefault(jar, [])
        if key in group:
            raise ValueError(f'重复指定 Jar 键：{key}')
        group.append(key)

    files = collect_files(snapshot, '有效快照')
    staged = work / 'snapshot'
    shutil.copytree(snapshot, staged)
    originals = {}
    for jar, group in grouped.items():
        name = jar.removesuffix('.jar') + '.json'
        if name not in files:
            raise ValueError(f'本地缺少 {name}，请先准备当前版本的完整快照')
        originals[files[name]] = _append_entries(repo, work, staged / name, jar, group)
    print(f'正在校验 {len(keys)} 个新增键、完整 Jar 清单和跨包依赖…', flush=True)
    validate_jars(repo, staged, work / 'check')
    return staged, originals


def extract_entry(repo: Path, snapshot: Path, work: Path, key: str) -> None:
    """单键原地补入，替换前核对快照未被其他操作改动。"""
    staged, originals = stage_entries(repo, snapshot, work, [key])
    path, before = originals.popitem()
    name = path.name
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        pending = Path(tmp) / name
        shutil.copyfile(staged / name, pending)
        if path.read_bytes() != before:
            raise ValueError('校验期间快照已变化，未覆盖，请核对后再提取')
        pending.replace(path)
    print(f'本地已补入状态 0 空译，未访问平台：{path}')
    print(
        f'核对后可预览上传：ss entries add --file {name} --key "{key}" '
        '--project <项目ID> --journal <新目录>'
    )


def refresh_contexts(
    repo: Path,
    snapshot: Path,
    work: Path,
    *,
    project: int = review_groups.DEFAULT_PROJECT,
) -> None:
    """仅在同步或导出的暂存目录刷新上下文，复用刚校验过的完整清单。"""
    for jar in TRANSLATABLE:
        path = snapshot / f'{jar.removesuffix(".jar")}.json'
        if not path.is_file():
            raise ValueError(f'缺少已校验快照：{path}')
        groups = review_groups.jar_index(
            repo, jar, {row['key'] for row in json.loads(path.read_bytes())}
        )
        export_snapshot(
            work / f'{jar}.manifest.tsv',
            path,
            reference_version=GAME_VERSION,
            mappings=repo / 'jar_pre_processing/mappings',
            format_context=lambda key, text, groups=groups: review_groups.render(
                text, groups.get(key), project
            ),
        )


def build_jars(repo: Path, game: Path, snapshot: Path, work: Path) -> Path:
    """从已校验的游戏目录和快照构建四个 Jar。"""
    repo, game, work = (Path(p).resolve() for p in (repo, game, work))
    validate_jars(repo, snapshot, work)
    plan = work / 'writes' / unidentified_vessel.PLAN
    if not (Path(snapshot) / 'data').exists():
        # 纯 Jar 快照未提供任何非 Jar 文本，配套的是未汉化原版 CSV。
        english = unidentified_vessel.ENGLISH.lower()
        unidentified_vessel.verify(
            game / 'starsector-core' / unidentified_vessel.PATH, english
        )
        plan.write_text(english, encoding='utf-8')
    maps = repo / 'jar_pre_processing/mappings' / _VERSION
    output_parent = work / 'java-temp' / 'build'
    output_parent.mkdir()
    output = output_parent / 'release'
    _run_java(
        repo,
        work / 'java-project',
        work,
        'BuildMain',
        [
            game / 'starsector-core',
            maps.parent / 'structure',
            maps / 'display' / f'{TRANSLATABLE[0]}.tiny',
            maps / 'display' / f'{TRANSLATABLE[1]}.tiny',
            work / 'writes',
            output,
        ],
        compile=False,
    )
    if not all((output / jar).is_file() for jar in BUILD_INPUTS):
        raise RuntimeError('Jar 构建结果不完整')
    return output
