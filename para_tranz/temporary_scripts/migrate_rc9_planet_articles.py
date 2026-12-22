"""Replay the five RC8 planet counter words against the current RC9 data layer."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import json_sites, splice
from para_tranz.utils.mapping import JsonMapItem

REPO = Path(__file__).resolve().parents[2]
TARGET = 'data/config/planets.json'
IDS = ('arid', 'ice_giant', 'irradiated', 'star_orange', 'star_orange_giant')
PATHS = {f'$.{identifier}.aOrAn' for identifier in IDS}
KEYS = {TARGET + path for path in PATHS}
ARTICLE_FIELDS = JsonMapItem('json', TARGET, ['$.*.aOrAn'])


def materialize(old: str, translated: str, stock: str, base: str) -> str:
    """Splice only old-authored values and require exact reverse recovery."""
    rows = [
        json_sites(text, TARGET, ARTICLE_FIELDS)
        for text in (old, translated, stock, base)
    ]
    if any(set(sites) != KEYS for sites in rows):
        raise ValueError('行星显式量词键集偏离五条旧译的范围')
    old_sites, translated_sites, stock_sites, base_sites = rows
    for key in sorted(KEYS):
        if (
            old_sites[key].value != 'an'
            or stock_sites[key].value != 'an'
            or base_sites[key].value != 'an'
            or translated_sites[key].value != '一颗'
        ):
            raise ValueError(f'{key}: 原文、现行值或 RC8 旧译漂移')
    edits = [
        (
            base_sites[key],
            translated[translated_sites[key].start : translated_sites[key].end],
        )
        for key in KEYS
    ]
    result = splice(base, edits)
    actual = json_sites(result, TARGET, ARTICLE_FIELDS)
    if set(actual) != KEYS or any(site.value != '一颗' for site in actual.values()):
        raise ValueError('候选量词回读错误')
    reverse = [
        (actual[key], base[base_sites[key].start : base_sites[key].end]) for key in KEYS
    ]
    if splice(result, reverse) != base:
        raise ValueError('候选包含未批准的字节变化')
    return result


def _read(path: Path) -> str:
    return path.read_bytes().decode('utf-8')


def replay(core: Path, layer: Path, audit: Path, formal: Path, output: Path) -> None:
    temp = Path(tempfile.gettempdir()).resolve()
    output = output.resolve()
    core, layer, audit, formal = [
        path.resolve(strict=True) for path in (core, layer, audit, formal)
    ]
    if (
        output == temp
        or not output.is_relative_to(temp)
        or output.exists()
        or any(
            output.is_relative_to(root)
            for root in (REPO, core.parent, layer.parent, audit.parent, formal.parent)
        )
    ):
        raise ValueError('输出须为 TEMP 下与仓库、游戏及输入隔离的新目录')
    ledger = json.loads(_read(audit / 'mapped-dispositions.json'))
    if len(ledger) != 17847 or any(row['key'] in KEYS for row in ledger):
        raise ValueError('现行历史台账尺寸错误或重复计入量词')
    base = layer / 'overlay'
    result = materialize(
        *(
            _read(root / TARGET)
            for root in (REPO / 'original', REPO / 'localization', core, base)
        )
    )
    overlay = output / 'overlay'
    (overlay / TARGET).parent.mkdir(parents=True)
    (overlay / TARGET).write_bytes(result.encode('utf-8'))
    classes = output / 'classes'
    mods = output / 'no-mods'
    classes.mkdir()
    mods.mkdir()
    log_config = output / 'log4j.properties'
    log_config.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    jre_bin = core.parent / 'jre/bin'
    cp = os.pathsep.join(
        str(path)
        for path in (
            classes,
            formal / 'reviewed/starfarer.api.jar',
            formal / 'reviewed/starfarer_obf.jar',
            core / '*',
        )
    )
    probe = Path(__file__).with_name('VerifyPlanetArticlesRc9.java')
    subprocess.run(
        [
            str(jre_bin / 'javac.exe'),
            '-J-Dfile.encoding=UTF-8',
            '-encoding',
            'UTF-8',
            '-cp',
            cp,
            '-d',
            str(classes),
            str(probe),
        ],
        cwd=output,
        check=True,
    )
    command = [
        str(jre_bin / 'java.exe'),
        '-Dfile.encoding=UTF-8',
        '-noverify',
        f'-Dlog4j.configuration={log_config.as_uri()}',
        f'-Dcom.fs.starfarer.settings.paths.mods={mods}',
        '-cp',
        cp,
        'VerifyPlanetArticlesRc9',
        str(core),
    ]
    for label, root, article in (
        ('base', base, 'an'),
        ('candidate', overlay, '一颗'),
        ('negative', base, '一颗'),
    ):
        run = subprocess.run(
            [*command, str(root), article],
            cwd=output,
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        (output / f'{label}.log').write_text(run.stdout + run.stderr, encoding='utf-8')
        if label == 'negative':
            if run.returncode == 0 or 'arid: unexpected article an' not in run.stderr:
                raise ValueError('负控未拒绝漏写量词的基底')
        elif run.returncode != 0 or 'PLANET_ARTICLES_OK' not in run.stdout:
            raise ValueError(
                f'{label} 原生探针失败，请查看 {output / (label + ".log")}'
            )
    print(f'五条行星量词隔离回放及原生正负控通过：{output}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('core', 'layer', 'audit', 'formal', 'output'):
        parser.add_argument(f'--{arg}', required=True, type=Path)
    args = parser.parse_args()
    replay(args.core, args.layer, args.audit, args.formal, args.output)


if __name__ == '__main__':
    main()
