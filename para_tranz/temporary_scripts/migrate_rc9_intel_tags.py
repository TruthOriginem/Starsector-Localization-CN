"""Replay the 16 verified RC8 intel filter tag names onto RC9 tag_data.json."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from para_tranz.json_loader.json_file import JsonFile
from para_tranz.temporary_scripts.inventory_unmapped_migration import parse_json

REPO = Path(__file__).resolve().parents[2]
TARGET = 'data/config/tag_data.json'

BASE_KEYS: tuple[str, ...] = (
    'New',
    'Important',
    'Story',
    'Major events',
    'Colony threats',
    'Accepted',
    'Exploration',
    'Fleet log',
    'Luddic shrines',
)

# Verified getIntelTags Set.add consumers in RC9 starfarer.api.jar
MIGRATE_SPECS: dict[str, tuple[str, tuple[str, ...]]] = {
    'Agreements': (
        '协议',
        (
            'FactionCommissionIntel',
            'LuddicChurchImmigrationDeal',
            'PerseanLeagueMembership',
            'SindrianDiktatFuelDeal',
            'TriTachyonDeal',
            'CommodityProductionMission',
        ),
    ),
    'Bounties': (
        '赏金',
        (
            'PersonBountyIntel',
            'SystemBountyIntel',
            'LuddicPathBaseIntel',
            'PirateBaseIntel',
        ),
    ),
    'Contacts': ('联络人', ('ContactIntel',)),
    'Decivilized': ('文明丧失', ('DecivIntel',)),
    'Fleet departures': ('舰队离港', ('TradeFleetDepartureIntel',)),
    'Gates': ('星门', ('GateIntel', 'GateHaulerIntel', 'WormholeIntel')),
    'Hostilities': ('敌对活动', ('FactionHostilityIntel',)),
    'Local': ('附近事件', ('BaseIntelPlugin',)),
    'Marker': ('标记', ('MapMarkerIntel',)),
    'Military': (
        '军事行动',
        (
            'FleetGroupIntel',
            'HegemonyInspectionIntel',
            'SupportFleetIntel',
            'PunitiveExpeditionIntel',
            'RaidIntel',
        ),
    ),
    'Missions': (
        '任务',
        (
            'BaseMissionIntel',
            'BaseHubMission',
            'AnalyzeEntityMissionIntel',
            'SurveyPlanetMissionIntel',
            'PlanetaryShieldIntel',
            'ScientistAICoreIntel',
        ),
    ),
    'Production': ('生产', ('ProductionReportIntel',)),
    'Salvage': ('打捞', ('SalvorsTallyIntel',)),
    'Smuggling': ('走私活动', ('TradeFleetDepartureIntel',)),
    'Trade': ('贸易活动', ('DeliveryMissionIntel', 'ProcurementMissionIntel')),
    'Warning beacons': ('警告信标', ('WarningBeaconIntel',)),
}

HELD_SPECS: dict[str, str] = {
    'Commission': '雇佣协议',
    'Comm sniffers': '传感器嗅探',
}

LAYOUT_HELD_KEYS: tuple[str, ...] = (
    'data/config/tag_data.json$.Bounties.width',
    'data/config/tag_data.json$.Contacts.width',
    'data/config/tag_data.json$["Fleet log"].sort',
    'data/config/tag_data.json$.Local.width',
    'data/config/tag_data.json$.Missions.width',
)


def _loads(text: str) -> dict[str, dict[str, object]]:
    doc = parse_json(text, strict=True).to_dict_or_array()
    if not isinstance(doc, dict):
        raise ValueError('tag_data.json 顶层必须为 JSON 对象')
    for key, entry in doc.items():
        if not isinstance(key, str) or not isinstance(entry, dict):
            raise ValueError(f'{key!r}: 标签条目必须为 JSON 对象')
    return doc


def _stable_name_key(tag_id: str) -> str:
    if ' ' in tag_id:
        return f'{TARGET}$["{tag_id}"].name'
    return f'{TARGET}$.{tag_id}.name'


def _read(path: Path) -> str:
    return path.read_bytes().decode('utf-8')


def materialize(old: str, translated: str, stock: str, base: str) -> str:
    """Insert only the 16 NAME-only RC8 tags while preserving all 9 base entries."""
    old_doc = _loads(old)
    translated_doc = _loads(translated)
    stock_doc = _loads(stock)
    base_doc = _loads(base)

    expected_base = set(BASE_KEYS)
    if (
        set(old_doc) != expected_base
        or set(stock_doc) != expected_base
        or set(base_doc) != expected_base
    ):
        raise ValueError('原版或现行基底 tag_data.json 键集偏离 9 个基础标签')

    for key in BASE_KEYS:
        stock_entry = stock_doc[key]
        base_entry = base_doc[key]
        if (
            not isinstance(base_entry.get('name'), str)
            or not base_entry['name']
            or base_entry['name'] == stock_entry.get('name')
        ):
            raise ValueError(f'{key}: 现行基底缺少已汉化的基础标签名称')
        for attr in ('color', 'width', 'putFirst', 'sort'):
            if base_entry.get(attr) != stock_entry.get(attr):
                raise ValueError(f'{key}.{attr}: 现行基底与 RC9 原版属性不一致')

    expected_legacy = expected_base | set(MIGRATE_SPECS) | set(HELD_SPECS)
    if set(translated_doc) != expected_legacy:
        raise ValueError('RC8 译文 tag_data.json 键集偏离预期的 27 个标签')

    add_entries: dict[str, dict[str, str]] = {}
    for key in sorted(MIGRATE_SPECS):
        expected_zh, _ = MIGRATE_SPECS[key]
        legacy_name = translated_doc[key].get('name')
        if not isinstance(legacy_name, str) or legacy_name != expected_zh:
            raise ValueError(f'{key}: RC8 旧译名称漂移 ({legacy_name!r})')
        add_entries[key] = {'name': legacy_name}

    for key, expected_held in HELD_SPECS.items():
        legacy_name = translated_doc[key].get('name')
        if legacy_name != expected_held:
            raise ValueError(f'{key}: 留审旧译名称漂移 ({legacy_name!r})')

    point = base.rfind('}')
    if point < 0 or base[point + 1 :].strip() != '':
        raise ValueError('无法定位 tag_data.json 末尾大括号')

    newline = '\r\n' if '\r\n' in base else '\n'
    inserted = ''.join(
        (
            f'\t{json.dumps(k)}:{{"name":{json.dumps(v["name"], ensure_ascii=False)}}},'
            f'{newline}'
        )
        for k, v in add_entries.items()
    )
    result = base[:point] + inserted + base[point:]

    actual_doc = _loads(result)
    if set(actual_doc) != expected_base | set(MIGRATE_SPECS):
        raise ValueError('候选 tag_data.json 键集偏离预期的 25 个标签')
    for key in BASE_KEYS:
        if actual_doc[key] != base_doc[key]:
            raise ValueError(f'{key}: 现有基础标签对象被意外改写')
    for key in MIGRATE_SPECS:
        if actual_doc[key] != add_entries[key]:
            raise ValueError(f'{key}: 候选标签未保持纯 NAME-only 结构')
    for key in HELD_SPECS:
        if key in actual_doc:
            raise ValueError(f'{key}: 留审标签意外写入候选输出')

    if result[:point] + result[point + len(inserted) :] != base:
        raise ValueError('候选包含未批准的字节变化，逆向还原失败')
    return result


def verify_mapping_and_export(core: Path, base: Path, overlay: Path) -> None:
    """Confirm para_tranz_map.json already maps $.*.name and produces no duplicates."""
    mapping = json.loads((REPO / 'para_tranz/para_tranz_map.json').read_text('utf-8'))
    matches = [item for item in mapping if item.get('path') == TARGET]
    if len(matches) != 1 or matches[0].get('text_paths') != ['$.*.name']:
        raise ValueError('para_tranz_map.json 中 tag_data.json 映射不符合 $.*.name')
    base_entries = [
        (e.key, e.original, e.translation, e.stage)
        for e in JsonFile(
            TARGET, ['$.*.name'], core / TARGET, base / TARGET
        ).get_strings()
    ]
    cand_entries = [
        (e.key, e.original, e.translation, e.stage)
        for e in JsonFile(
            TARGET, ['$.*.name'], core / TARGET, overlay / TARGET
        ).get_strings()
    ]
    if len(base_entries) != len(BASE_KEYS) or base_entries != cand_entries:
        raise ValueError('导出词条出现重复或与 9 条基础映射不一致')


def verify_consumers(core: Path) -> None:
    """Verify getIntelTags Set.add consumers and held exclusions in RC9 jars."""
    api_jar = core / 'starfarer.api.jar'
    obf_jar = core / 'starfarer_obf.jar'
    jre_javap = core.parent / 'jre/bin' / ('javap.exe' if os.name == 'nt' else 'javap')
    javap_bin = str(jre_javap) if jre_javap.exists() else 'javap'

    get_tags_re = re.compile(
        r'^  public [^\n]* getIntelTags\([^\n]*?\);\n(.*?)(?=^  \S|\Z)',
        re.S | re.M,
    )

    def run_javap(jar: Path, full_cls: str) -> str:
        return subprocess.check_output(
            [
                javap_bin,
                '-J-Dfile.encoding=UTF-8',
                '-classpath',
                str(jar),
                '-p',
                '-c',
                full_cls,
            ],
            encoding='utf-8',
        )

    def inspect_get_intel_tags(jar: Path, full_cls: str) -> str:
        match = get_tags_re.search(run_javap(jar, full_cls))
        if not match:
            raise ValueError(f'{full_cls} 缺少 getIntelTags')
        return match.group(1)

    with ZipFile(api_jar) as zf:
        names = zf.namelist()
        by_short: dict[str, str] = {}
        for name in names:
            if name.endswith('.class'):
                by_short[Path(name).stem] = name[:-6].replace('/', '.')

        for tag, (_, classes) in MIGRATE_SPECS.items():
            pattern = re.compile(
                r'ldc[^\n]*// String '
                + re.escape(tag)
                + r'\s*\r?\n[^\n]*InterfaceMethod java/util/Set\.add:',
                re.M,
            )
            for short in classes:
                full_cls = by_short[short]
                body = inspect_get_intel_tags(api_jar, full_cls)
                if not pattern.search(body):
                    raise ValueError(f'{full_cls}.getIntelTags 未 Set.add({tag!r})')

        # Verify Commission has zero Set.add consumers across both RC9 jars
        comm_pattern = re.compile(
            r'ldc[^\n]*// String Commission\s*\r?\n'
            r'[^\n]*InterfaceMethod java/util/Set\.add:',
            re.M,
        )
        for jar in (api_jar, obf_jar):
            with ZipFile(jar) as jz:
                for entry in jz.namelist():
                    if not entry.endswith('.class'):
                        continue
                    raw = jz.read(entry)
                    if b'getIntelTags' in raw and b'Commission' in raw:
                        cls_name = entry[:-6].replace('/', '.')
                        m = get_tags_re.search(run_javap(jar, cls_name))
                        if m and comm_pattern.search(m.group(1)):
                            raise ValueError(f'{cls_name} 意外 Set.add("Commission")')

        # Verify CommSnifferIntel adds "Comm sniffers" and binds to comm_sniffer / relay
        sniffer_out = run_javap(api_jar, by_short['CommSnifferIntel'])
        if (
            '// String Comm sniffers' not in sniffer_out
            or '// String Comm Sniffer' not in sniffer_out
        ):
            raise ValueError('CommSnifferIntel 字节码证据异常')


def _verify_ledgers(audit: Path, formal: Path | None) -> None:
    ledger = json.loads(_read(audit / 'mapped-dispositions.json'))
    target_keys = {_stable_name_key(k) for k in (*MIGRATE_SPECS, *HELD_SPECS)}
    if len(ledger) != 17847 or any(row['key'] in target_keys for row in ledger):
        raise ValueError('现行历史台账尺寸错误或重复计入情报标签')

    if formal is not None:
        formal_tsv = (
            formal / 'jar-all-dispositions.tsv'
            if (formal / 'jar-all-dispositions.tsv').exists()
            else formal.parent / 'jar-all-dispositions.tsv'
        )
        if formal_tsv.exists():
            lines = _read(formal_tsv).splitlines()
            if len(lines) != 12519 or any(TARGET in line for line in lines[1:]):
                raise ValueError('FORMAL 台账行数异常或包含 tag_data.json')

    reconcil_path = REPO / 'docs/paratranz/data_migration_unmapped_reconciliation.tsv'
    with reconcil_path.open(encoding='utf-8', newline='') as handle:
        rows = [
            row
            for row in csv.DictReader(handle, delimiter='\t')
            if row['stable_key_or_path'].startswith(TARGET)
        ]
    if len(rows) != 23:
        raise ValueError(f'对账表 tag_data.json 行数应为 23，实际 {len(rows)}')
    by_key = {row['stable_key_or_path']: row for row in rows}
    for key, (zh, _) in MIGRATE_SPECS.items():
        sk = _stable_name_key(key)
        if sk not in by_key or by_key[sk]['rc8_localization'] != zh:
            raise ValueError(f'对账表缺少或错配：{sk}')


def _make_layout_negative_overlay(candidate_text: str, dest_root: Path) -> Path:
    """Inject old width/sort layout overrides to prove the native probe catches them."""
    mutated, sort_hits = re.subn(
        r'("Fleet log":\{[^}]*"sort":)45\b',
        r'\g<1>35',
        candidate_text,
        count=1,
    )
    mutated, width_hits = re.subn(
        r'"Contacts":\{"name":"联络人"\}',
        '"Contacts":{"name":"联络人","width":118}',
        mutated,
        count=1,
    )
    if sort_hits != 1 or width_hits != 1 or mutated == candidate_text:
        raise ValueError('构造布局负控失败')
    target = dest_root / TARGET
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(mutated.encode('utf-8'))
    return dest_root


def replay(
    core: Path,
    layer: Path,
    audit: Path,
    formal: Path,
    output: Path,
) -> None:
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

    _verify_ledgers(audit, formal)
    verify_consumers(core)

    base = layer / 'overlay'
    old_text = _read(REPO / 'original' / TARGET)
    loc_text = _read(REPO / 'localization' / TARGET)
    stock_text = _read(core / TARGET)
    base_text = _read(base / TARGET)
    result_text = materialize(old_text, loc_text, stock_text, base_text)

    overlay = output / 'overlay'
    (overlay / TARGET).parent.mkdir(parents=True)
    (overlay / TARGET).write_bytes(result_text.encode('utf-8'))

    verify_mapping_and_export(core, base, overlay)

    base_doc = _loads(base_text)
    cand_doc = _loads(result_text)
    expected_base_path = output / 'expected-base.json'
    expected_cand_path = output / 'expected-candidate.json'
    expected_base_path.write_text(
        json.dumps(base_doc, ensure_ascii=False), encoding='utf-8'
    )
    expected_cand_path.write_text(
        json.dumps(cand_doc, ensure_ascii=False), encoding='utf-8'
    )

    layout_neg = _make_layout_negative_overlay(result_text, output / 'layout-negative')

    classes = output / 'classes'
    mods = output / 'no-mods'
    classes.mkdir()
    mods.mkdir()
    log_config = output / 'log4j.properties'
    log_config.write_text('log4j.rootLogger=OFF\n', encoding='ascii')

    jre_bin = core.parent / 'jre/bin'
    javac_bin = jre_bin / ('javac.exe' if os.name == 'nt' else 'javac')
    java_bin = jre_bin / ('java.exe' if os.name == 'nt' else 'java')
    cp = os.pathsep.join(
        str(path)
        for path in (
            classes,
            formal / 'reviewed/starfarer.api.jar',
            formal / 'reviewed/starfarer_obf.jar',
            core / '*',
        )
    )
    probe = Path(__file__).with_name('VerifyIntelTagsRc9.java')
    subprocess.run(
        [
            str(javac_bin),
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
        str(java_bin),
        '-Dfile.encoding=UTF-8',
        '-noverify',
        f'-Dlog4j.configuration={log_config.as_uri()}',
        f'-Dcom.fs.starfarer.settings.paths.mods={mods}',
        '-cp',
        cp,
        'VerifyIntelTagsRc9',
        str(core),
    ]

    runs = (
        ('base', base, expected_base_path, 'INTEL_TAG_SPEC_OK count=9'),
        ('candidate', overlay, expected_cand_path, 'INTEL_TAG_SPEC_OK count=25'),
        ('omission-negative', base, expected_cand_path, 'unexpected spec count 9'),
        ('layout-negative', layout_neg, expected_cand_path, 'unexpected spec for '),
    )
    for label, root, exp_json, marker in runs:
        run = subprocess.run(
            [*command, str(root), str(exp_json)],
            cwd=output,
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        (output / f'{label}.log').write_text(run.stdout + run.stderr, encoding='utf-8')
        if label.endswith('negative'):
            if run.returncode == 0 or marker not in run.stderr:
                raise ValueError(f'{label} 负控未按预期拒绝非法输入')
        elif run.returncode != 0 or marker not in run.stdout:
            raise ValueError(
                f'{label} 原生探针失败，请查看 {output / (label + ".log")}'
            )

    print(f'16 条情报标签隔离回放及原生正负控通过：{output}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('core', 'layer', 'audit', 'formal', 'output'):
        parser.add_argument(f'--{arg}', required=True, type=Path)
    args = parser.parse_args()
    replay(args.core, args.layer, args.audit, args.formal, args.output)


if __name__ == '__main__':
    main()
