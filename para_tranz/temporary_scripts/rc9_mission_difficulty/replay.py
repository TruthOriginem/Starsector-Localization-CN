"""Replay the fourteen RC8 mission difficulty labels without changing other fields."""

import argparse
import csv
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from para_tranz.json_loader.json_file import JsonFile
from para_tranz.temporary_scripts.migrate_data_batch import json_sites, splice
from para_tranz.temporary_scripts.rc9_rules_display_text40.replay import (
    REVIEWED_JARS,
    run_logged,
    snapshot_anchors,
)
from para_tranz.utils.mapping import JsonMapItem

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUFFIX = '$.difficulty'
TOTAL = 14


def source_text(path: Path) -> str:
    return path.read_bytes().decode('utf-8')


def patch(rel: str, texts: tuple[str, str, str, str], source: str, legacy: str) -> str:
    _, localized, _, baseline = texts
    key = rel + SUFFIX
    item = JsonMapItem('json', rel, ['$.difficulty'])
    old, translated, native, current = [json_sites(t, rel, item)[key] for t in texts]
    if (
        not legacy
        or legacy == source
        or old.value != source
        or native.value != source
        or current.value != source
        or translated.value != legacy
    ):
        raise ValueError(f'{key}: 原版、旧译或基线字段漂移')
    updated = splice(
        baseline, [(current, localized[translated.start : translated.end])]
    )
    check = json_sites(updated, rel, item)[key]
    if (
        check.value != legacy
        or splice(updated, [(check, baseline[current.start : current.end])]) != baseline
    ):
        raise ValueError(f'{key}: 难度值或逆向还原失败')
    return updated


def build_candidate(core: Path, base: Path, out: Path, ledgers: list[Path]) -> dict:
    ledger = ROOT / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
    with ledger.open(encoding='utf-8', newline='') as handle:
        rows = [
            row
            for row in csv.DictReader(handle, delimiter='\t')
            if row['stable_key_or_path'].endswith('/descriptor.json' + SUFFIX)
        ]
    expected = {}
    ledger_texts = [p.read_text(encoding='utf-8') for p in ledgers]
    with (core / 'data/missions/mission_list.csv').open(
        encoding='utf-8-sig', newline=''
    ) as stream:
        missions = [row['mission'].strip() for row in csv.DictReader(stream)]
    ids = [Path(row['stable_key_or_path']).parent.name for row in rows]
    if (
        len(missions) != TOTAL
        or len(ids) != TOTAL
        or len(set(ids)) != TOTAL
        or sorted(missions) != sorted(ids)
    ):
        raise ValueError('任务清单与 14 个批准字段范围不一致')
    for row, mid in zip(rows, ids, strict=True):
        rel = f'data/missions/{mid}/descriptor.json'
        key = rel + SUFFIX
        if key != row['stable_key_or_path'] or any(
            key in text for text in ledger_texts
        ):
            raise ValueError(f'{key}: 目标范围错误或命中主台账')
        source, legacy = row['rc8_original'], row['rc8_localization']
        files = (ROOT / 'original', ROOT / 'localization', core, base)
        old, loc, stock, baseline = (source_text(p / rel) for p in files)
        updated = patch(rel, (old, loc, stock, baseline), source, legacy)
        target = out / 'overlay' / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(updated.encode('utf-8'))
        expected[mid] = (source, legacy)
    return expected


def verify_export(core: Path, base: Path, out: Path, expected: dict) -> None:
    mapping = json.loads(
        (ROOT / 'para_tranz/para_tranz_map.json').read_text(encoding='utf-8')
    )
    matches = [m for m in mapping if m.get('path') == 'data/missions/*/descriptor.json']
    if len(matches) != 1 or set(matches[0]['text_paths']) != {'$.title', SUFFIX}:
        raise ValueError('任务描述映射范围错误')
    entries = []
    for mid, (source, legacy) in expected.items():
        rel = f'data/missions/{mid}/descriptor.json'
        previous = JsonFile(rel, ['$.title'], core / rel, base / rel).get_strings()
        exported = JsonFile(
            rel, matches[0]['text_paths'], core / rel, out / 'overlay' / rel
        ).get_strings()
        previous_titles = [entry for entry in exported if entry.key == rel + '$.title']
        difficulty = [entry for entry in exported if entry.key == rel + SUFFIX]
        if (
            len(previous) != 1
            or list(map(asdict, previous_titles)) != list(map(asdict, previous))
            or len(exported) != 2
            or len(difficulty) != 1
            or (difficulty[0].original, difficulty[0].translation, difficulty[0].stage)
            != (source, legacy, 1)
        ):
            raise ValueError(f'{rel}: 导出标题或难度不符')
        entries.extend(map(asdict, exported))
    (out / 'mission_descriptor_combined.json').write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8',
        newline='\n',
    )


def verify_native(
    core: Path, base: Path, formal: Path, out: Path, expected: dict
) -> None:
    jars = [formal / 'reviewed' / name for name in REVIEWED_JARS]
    jars.extend(p for p in sorted(core.glob('*.jar')) if p.name not in REVIEWED_JARS)
    cp = os.pathsep.join(map(str, jars))
    classes = out / 'classes'
    classes.mkdir()
    run_logged(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '--release',
            '17',
            '-cp',
            cp,
            '-d',
            classes,
            HERE / 'VerifyMissionDifficulty.java',
        ],
        out,
        out / 'compile.log',
    )
    jar_jre = 'java.exe' if os.name == 'nt' else 'java'
    logger = HERE.parent / 'rc9_kanta_options/log4j.properties'
    java = [
        core.parent / 'jre/bin' / jar_jre,
        '-noverify',
        '-Dfile.encoding=UTF-8',
        '-Dlog4j.configuration=' + logger.as_uri(),
        '-cp',
        str(classes) + os.pathsep + cp,
        'VerifyMissionDifficulty',
        core,
    ]
    loaded = []
    for mode, overlays in [
        ('stock', []),
        ('baseline', [base]),
        ('candidate', [base, out / 'overlay']),
    ]:
        log = run_logged([*java, *overlays], out, out / f'{mode}.log')
        loaded.append(
            [
                json.loads(line[8:])
                for line in log.splitlines()
                if line.startswith('MISSION ')
            ]
        )
    stock, baseline, candidate = loaded
    ids = [r['id'] for r in baseline]
    if (
        len(ids) != TOTAL
        or set(ids) != expected.keys()
        or any([r['id'] for r in scene] != ids for scene in (stock, candidate))
    ):
        raise ValueError('原生任务清单或有序 ID 漂移')
    for s, b, c in zip(stock, baseline, candidate, strict=True):
        source, legacy = expected[b['id']]
        if (s['difficulty'], b['difficulty'], c['difficulty']) != (
            source,
            source,
            legacy,
        ):
            raise ValueError(f'{b["id"]}: 原生难度读回失败')
        if {**b, 'difficulty': legacy} != c:
            raise ValueError(f'{b["id"]}: 非目标原生字段变化')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    if not out.is_relative_to(temp) or out == temp or out.exists():
        parser.error('--output 必须为尚不存在的 TEMP 子目录')
    ptr = temp / 'starsector-rc9-remaining-data-f531f795'
    use_ptr = temp / 'starsector-rc9-current-use-audit.txt'
    anchors = snapshot_anchors(ptr, use_ptr)
    base = Path(anchors['data']) / 'overlay'
    formal = Path(anchors['formal'])
    ledgers = [
        Path(anchors['audit']) / 'mapped-dispositions.json',
        base.parent / 'verified-mapped.json',
        formal / 'jar-all-dispositions.tsv',
    ]
    out.mkdir()
    core = args.core.resolve()
    expected = build_candidate(core, base, out, ledgers)
    verify_export(core, base, out, expected)
    verify_native(core, base, formal, out, expected)
    if anchors != snapshot_anchors(ptr, use_ptr):
        raise ValueError('复跑期间 HEAD 或指针漂移')
    (out / 'result.json').write_text(
        json.dumps(
            {'verified': expected, 'anchors': anchors, 'full_client': False},
            ensure_ascii=False,
            indent=2,
        )
        + '\n',
        encoding='utf-8',
        newline='\n',
    )
    print(f'{len(expected)} exact mission difficulty labels verified: {out}')


if __name__ == '__main__':
    main()
