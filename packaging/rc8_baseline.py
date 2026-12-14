"""Rebuild the trusted RC8 Windows release inputs offline; never produce a package."""

import argparse
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

from rc8_archives import compare_jar
from rc8_fonts import FONT_NAMES, compare_fonts

ROOT = Path(__file__).resolve().parents[1]
ALEXSON = 'para_tranz/json_loader/alexson'
JARS = (
    'starfarer.api.jar',
    'starfarer_obf.jar',
    'fs.common_obf.jar',
    'fs.sound_obf.jar',
)
OVERLAY = {'localization/localization_version.json'} | {
    f'localization/graphics/fonts/{name}{suffix}'
    for name in FONT_NAMES
    for suffix in ('.fnt', '_0.png')
}
STATIC = (
    {'localization_version.json', 'localization_license.txt'}
    | {
        f'graphics/ui/{name}'
        for name in (
            'launcher_bg.jpg',
            'loading_widget_glow.png',
            'play_button0.png',
            'play_button1.png',
            'starsector_title_alpha.png',
        )
    }
    | {
        f'graphics/fonts/{name}{suffix}'
        for name in (
            *FONT_NAMES,
            'orbitron12condensed',
            'orbitron20aa',
            'orbitron20aabold',
            'orbitron24aa',
            'orbitron24aabold',
            'victor10',
            'victor14',
            'victor16',
        )
        for suffix in ('.fnt', '_0.png')
    }
)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def git(*args: str, repo: Path = ROOT) -> str:
    return subprocess.check_output(
        ['git', '--no-replace-objects', '-c', 'core.autocrlf=false', *args], cwd=repo
    ).decode('utf-8')


def resolve(ref: str) -> str:
    return git('rev-parse', '--verify', '--end-of-options', f'{ref}^{{commit}}').strip()


def compare_refs(refs: dict[str, str]) -> None:
    # Compare all three pairs: the two alternative fonts must not be the same overlay.
    for a, b in itertools.combinations(refs, 2):
        diff = git(
            'diff',
            '--no-ext-diff',
            '--ignore-submodules=none',
            '--no-renames',
            '--name-status',
            '-z',
            refs[a],
            refs[b],
            '--',
        ).split('\0')[:-1]
        changes = dict(zip(diff[1::2], diff[::2], strict=True))
        expected = dict.fromkeys(OVERLAY | {'README.md'}, 'M')
        unexpected = sorted(changes.items() ^ expected.items())[:8]
        require(
            changes == expected,
            f'{a}/{b}: unexpected differences: {unexpected}',
        )


def extract(ref: str, target: Path, *paths: str, repo: Path = ROOT) -> None:
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        archive = Path(tmp) / 'source.tar'
        git('archive', '--format=tar', '-o', str(archive), ref, '--', *paths, repo=repo)
        with tarfile.open(archive) as stream:
            for member in stream:
                require(
                    member.isfile() or member.isdir(), f'Unexpected link: {member.name}'
                )
                stream.extract(member, target, filter='data')


def files(folder: Path) -> set[str]:
    return {
        path.relative_to(folder).as_posix()
        for path in folder.rglob('*')
        if path.is_file()
    }


def check_palette(game: bytes, original: bytes) -> None:
    # The duplicate keys are intentional here. Parsing into a dict would lose them.
    marker = b'"designTypeColors":{\n'
    require(game.count(marker) == 1, 'Missing or ambiguous designTypeColors')
    start = game.index(marker) + len(marker)
    end = game.index(b'\t},', start)
    palette = game[start:end]
    keys = re.findall(rb'^\t\t"([^"]+)":\[', palette, re.MULTILINE)
    require(
        len(keys) == len(set(keys)) == 24
        and game[:end] + b'\n\n' + palette + game[end:] == original,
        'Expected exactly one duplicate of the 24 designTypeColors entries',
    )


def input_manifest(game: Path, original: Path) -> dict:
    # The historical original tree is a selected subset, with one hand-edited config.
    trees = []
    for folder in (game, original):
        paths = files(folder)
        require(
            {p for p in paths if p.lower().endswith('.jar')} == set(JARS),
            f'Unexpected Jar inventory: {folder}',
        )
        trees.append(paths - set(JARS))
    raw, selected = trees
    require(selected <= raw, f'Original-only files: {sorted(selected - raw)[:8]}')
    changed = sorted(
        name
        for name in selected
        if (game / name).read_bytes() != (original / name).read_bytes()
    )
    require(
        changed == ['data/config/settings.json'],
        f'Unexpected original edits: {changed}',
    )
    check_palette(
        (game / changed[0]).read_bytes(), (original / changed[0]).read_bytes()
    )
    return {
        'duplicated_palette_entries': 24,
        'game_jars': list(JARS),
        'selected_data': len(selected),
        'modified_data': changed,
        'unselected_data': sorted(raw - selected),
    }


def inventory(work: Path) -> tuple[dict, set[str]]:
    pt = work / 'para_tranz'
    mapping = json.loads((pt / 'para_tranz_map.json').read_text(encoding='utf-8'))
    sources = {}
    snapshots = set()
    original = work / 'original'
    for rule in mapping:
        paths = list(original.glob(rule['path']))
        require(bool(paths), f'Empty mapping: {rule["path"]}')
        for path in paths:
            relative = path.relative_to(original).as_posix()
            require(
                relative not in sources and path.is_file(),
                f'Ambiguous mapping: {relative}',
            )
            sources[relative] = rule['type']
            snapshots.add(
                rule.get('combined_output')
                or Path(relative).with_suffix('.json').as_posix()
            )
    require(
        {p for p, t in sources.items() if t == 'jar'} == set(JARS[:2]),
        'Wrong translated Jars',
    )
    output = pt / 'output'
    present = files(output)
    require(snapshots <= present, f'Missing snapshots: {sorted(snapshots - present)}')
    counts = {}
    for name in sorted(present):
        rows = json.loads((output / name).read_text(encoding='utf-8'))
        require(isinstance(rows, list) and bool(rows), f'Invalid snapshot: {name}')
        counts[name] = len(rows)
    return {
        'mappings': len(mapping),
        'mapped_files': dict(Counter(sources.values())),
        'snapshot_entries': counts,
        'unmapped_snapshots': sorted(present - snapshots),
    }, set(sources)


def compare_data(reference: Path, actual: Path, mapped: set[str]) -> dict:
    expected, current = files(reference) - set(JARS), files(actual) - set(JARS)
    require(
        expected == current,
        f'Non-Jar inventory mismatch: {sorted(expected ^ current)[:10]}',
    )
    results = {}
    for name in sorted(expected):
        left, right = (root.joinpath(name).read_bytes() for root in (reference, actual))
        status = 'identical'
        if left != right:
            status = 'different'
            if (
                not name.lower().endswith(('.png', '.jpg', '.jpeg'))
                and b'\0' not in left + right
                and left.replace(b'\r\n', b'\n') == right.replace(b'\r\n', b'\n')
            ):
                status = 'line_endings'
        origin = (
            'static'
            if name in STATIC
            else 'mapped_file'
            if name in mapped
            else 'unmapped_file'
        )
        results[name] = {'source': origin, 'comparison': status}
    return {
        'counts': dict(Counter(row['comparison'] for row in results.values())),
        'files': results,
    }


def review_findings(report: dict) -> list[str]:
    for mode in ('clean_import', 'incremental_import'):
        for name, item in report[mode]['files'].items():
            if item['source'] == 'static':
                require(
                    item['comparison'] == 'identical', f'Static resource drift: {name}'
                )
            if mode == 'incremental_import':
                require(item['comparison'] != 'different', f'Incremental drift: {name}')
    return [
        key
        for key, value in (
            (
                'clean_data_differences',
                report['clean_import']['counts'].get('different'),
            ),
            ('unmapped_snapshots', report['inputs']['unmapped_snapshots']),
            ('clean_warnings', report['clean_warnings']),
            ('incremental_warnings', report['incremental_warnings']),
        )
        if value
    ]


def run(command: list[str], cwd: Path, env: dict, log: Path) -> None:
    with log.open('wb') as stream:
        result = subprocess.run(
            command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT
        )
    if result.returncode:
        raise RuntimeError(log.read_text(encoding='utf-8', errors='replace')[-3000:])


def preprocess(work: Path, env: dict) -> dict:
    mvn = shutil.which('mvn')
    if mvn is None:
        raise ValueError('Need Maven on PATH')
    project = work / 'jar_pre_processing'
    version = work / 'toolchain.log'
    run([mvn, '-version'], project, env, version)
    tools = version.read_text(encoding='utf-8', errors='replace')
    java = re.search(r'Java version: (\d+[^,\s]*)', tools)
    maven = re.search(r'Apache Maven ([\d.]+)', tools)
    if not java or java[1].split('.')[0] != '17' or not maven:
        raise ValueError('Requires Maven running on Java 17')
    run(
        [
            mvn,
            '-o',
            '-Dfile.encoding=UTF-8',
            'compile',
            'org.codehaus.mojo:exec-maven-plugin:3.5.0:java',
        ],
        project,
        env,
        work / 'maven.log',
    )
    report = json.loads(
        (project / 'target/preprocess-work/preprocess-report.json').read_text(
            encoding='utf-8'
        )
    )
    selection = report['patchSelection']
    require(
        selection['enabledGroups'] == ['localization']
        and not selection['enabledOptimizations']
        and not selection['requestedProfiling']
        and not selection['requestedDisabledGroups'],
        'Unexpected patch selection',
    )
    patches = report['patches']
    require(
        len(patches) == 19
        and len({p['patchId'] for p in patches}) == 15
        and all(
            p['status'] == 'ok' and p['expected'] == p['applied'] == p['verified']
            for p in patches
        ),
        'Patch count mismatch',
    )
    return {
        'java': java[1],
        'maven': maven[1],
        'selection': selection,
        'patches': patches,
    }


def import_local(work: Path, env: dict) -> list[str]:
    path = work / 'para_tranz/logs/para_tranz_script.log'
    path.unlink(missing_ok=True)
    run(
        [
            sys.executable,
            '-I',
            '-X',
            'utf8',
            'para_tranz/para_tranz_script.py',
            '2',
            '--rebuild-jars',
        ],
        work,
        env,
        work / 'import.log',
    )
    log = path.read_text(encoding='utf-8')
    totals = re.findall(
        r'jar 重建导入完成：更新 (\d+) 个，内容未变化 (\d+) 个，缺少词条文件跳过 0 个',
        log,
    )
    errors = [
        line
        for line in log.splitlines()
        if re.search(r'\[(ERROR|CRITICAL)\]|未更新词条', line)
    ]
    require(
        len(totals) == 1
        and sum(map(int, totals[0])) == 2
        and 'ParaTranz 词条导入到译文数据完成' in log
        and not errors,
        f'Legacy import incomplete: {errors[:3] or totals}',
    )
    return [line.strip() for line in log.splitlines() if '[WARNING]' in line]


def replay(refs: dict[str, str], temp: Path) -> dict:
    compare_refs(refs)
    base = refs['lantinghei']
    work, old = temp / 'work', temp / 'reference'
    extract(base, old, 'original', 'localization')
    extract(
        base,
        work,
        'game data',
        'jar_pre_processing/src/main',
        'jar_pre_processing/pom.xml',
        'jar_pre_processing/vendor',
        'para_tranz',
    )
    link = git('ls-tree', base, '--', ALEXSON).split()
    require(link[:2] == ['160000', 'commit'], 'Missing Alexson gitlink')
    sub = link[2]
    extract(sub, work / ALEXSON, repo=ROOT / ALEXSON)
    manifest = input_manifest(work / 'game data', old / 'original')
    profiles = {}
    reference = old / 'localization'
    for profile in ('simsong', 'zongyi'):
        overlay = temp / profile
        extract(refs[profile], overlay, *sorted(OVERLAY))
        profiles[profile] = compare_fonts(reference, overlay / 'localization', profile)
    original, localized = work / 'original', work / 'localization'
    shutil.copytree(old / 'original/data', original / 'data')
    localized.mkdir()
    env = os.environ.copy()
    for name in ('PYTHONPATH', 'PARATRANZ_PROJECT_ID', 'PARATRANZ_API_KEY'):
        env.pop(name, None)
    env.update(
        TEMP=str(temp),
        TMP=str(temp),
        JAVA_TOOL_OPTIONS=f'-Dfile.encoding=UTF-8 "-Djava.io.tmpdir={temp}"',
    )
    patch = preprocess(work, env)
    originals = {
        jar: compare_jar(old / 'original' / jar, original / jar) for jar in JARS
    }
    inputs, mapped = inventory(work)
    inputs.update(manifest)
    require(
        files(original) == files(old / 'original'),
        'Preprocessed original inventory changed',
    )
    raw = files(original) - set(JARS)
    require(
        all(
            (original / name).read_bytes() == (old / 'original' / name).read_bytes()
            for name in raw
        ),
        'Preprocessing changed non-Jar sources',
    )
    target = files(reference) - set(JARS)
    require(
        target - raw == STATIC and raw - target == {'data/missions/mission_list.csv'},
        'Unexpected static files or original-only paths',
    )
    for name in sorted(target):
        output = localized / name
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile((reference if name in STATIC else original) / name, output)
    require(files(localized) == target | set(JARS), 'Unexpected preprocessing outputs')
    warnings = import_local(work, env)
    jars = {jar: compare_jar(reference / jar, localized / jar) for jar in JARS}
    cold = compare_data(reference, localized, mapped)
    # Reimport on the old data tree separately to expose template dependencies.
    shutil.copytree(reference / 'data', localized / 'data', dirs_exist_ok=True)
    incremental_warnings = import_local(work, env)
    incremental = compare_data(reference, localized, mapped)
    repeated = {jar: compare_jar(reference / jar, localized / jar) for jar in JARS}
    return {
        'mode': 'offline-baseline-only',
        'release_ready': False,
        'commits': refs,
        'alexson': sub,
        'platform': 'windows',
        'game_version': '0.98a-RC8',
        'font_profiles': profiles,
        'overlay_paths': sorted(OVERLAY),
        'original_jar_comparison': originals,
        'localized_jar_comparison': jars,
        'incremental_jar_comparison': repeated,
        'preprocessing': patch,
        'inputs': inputs,
        'clean_import': cold,
        'incremental_import': incremental,
        'clean_warnings': warnings,
        'incremental_warnings': incremental_warnings,
    }


def write_report(refs: dict[str, str], output: Path) -> dict:
    parent = output.parent.resolve(strict=True)
    out = parent / output.name
    require(
        not os.path.lexists(out)
        and parent.is_relative_to(Path(tempfile.gettempdir()).resolve())
        and not parent.is_relative_to(ROOT.resolve(strict=True))
        and out.suffix.lower() == '.json'
        and ':' not in out.name,
        'Choose a new JSON report in TEMP outside the repository',
    )
    with tempfile.TemporaryDirectory(dir=parent, prefix='m0-') as folder:
        tmp = Path(folder)
        report = replay(refs, tmp)
        report['review_required'] = review_findings(report)
        result = tmp / 'report.json'
        result.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
        # Windows rename refuses existing destinations, including a concurrent writer.
        require(not os.path.lexists(out), 'Report already exists')
        result.rename(out)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for profile in ('lantinghei', 'simsong', 'zongyi'):
        parser.add_argument(
            '--' + profile, required=True, help='Trusted RC8 baseline Git commit'
        )
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    refs = {p: resolve(getattr(args, p)) for p in ('lantinghei', 'simsong', 'zongyi')}
    require(
        sys.platform == 'win32' and sys.version_info[:2] == (3, 14),
        'Requires Windows and Python 3.14',
    )
    report = write_report(refs, args.output)
    print(
        'Clean:',
        report['clean_import']['counts'],
        'incremental:',
        report['incremental_import']['counts'],
    )
    if report['review_required']:
        print('Review required:', ', '.join(report['review_required']))
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
