"""重放已核对的 42 个 RC9 非规则字段；仅输出当前合并数据之上的隔离叠加层。"""

import argparse
import csv
import io
import json
import os
import re
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from para_tranz.json_loader.alexson.parser import AlexsonParser
from para_tranz.json_loader.alexson.syntax_tree import Object
from para_tranz.json_loader.json_file import _ALEXSON_CONFIG
from para_tranz.temporary_scripts.migrate_data_batch import (
    Site,
    audit_value,
    csv_sites,
    json_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.migrate_nonrule_display import (
    LEDGER as PRIOR_LEDGER,
)
from para_tranz.temporary_scripts.migrate_nonrule_display import (
    REPO,
    compile_scanner,
    migrate_java,
    raw_at,
    read,
    read_ledger,
    require,
    run_java,
    scan_java,
)
from para_tranz.utils.mapping import PARA_TRANZ_MAP, CsvMapItem, JsonMapItem

LEDGER = Path(__file__).with_name('nonrule_followup_rc9.tsv')
BASE_COUNTS = {'csv': 11250, 'java': 281, 'json': 1467, 'txt': 19}
ACTIONS = {'复用': 26, '按RC9微调': 16, '已覆盖别名': 2, '保留原版参数': 1, '暂挂': 19}
WRITE = {'复用', '按RC9微调'}
HULLMODS = 'data/hullmods/hull_mods.csv'
SHIPS = 'data/hulls/ship_data.csv'
WEAPONS = 'data/weapons/weapon_data.csv'
DESCRIPTIONS = 'data/strings/descriptions.csv'
STRINGS = 'data/strings/strings.json'
TOOLTIPS = 'data/strings/tooltips.json'
SKILL = 'data/characters/skills/polarized_armor.skill'
ALIASES = {
    63: ('kite_original_Stock', 'kite_original'),
    64: ('ziggurat_Experimental', 'ziggurat'),
}
FORMAT = re.compile(r'\{\{(?:30%|600)\}\}|%[sd]|\^n')
KEY_HEADER = (
    'number',
    'status',
    'kind',
    'path',
    'old_key',
    'reason',
    'RC8',
    'RC8 zh',
    'RC9',
    'proposed zh',
)


@dataclass(frozen=True)
class Entry:
    number: int
    status: str
    kind: str
    path: str
    key: str
    reason: str
    old: str
    localized: str
    vanilla: str
    translation: str

    @property
    def identity(self) -> tuple[str, str]:
        return self.path, self.key


def read_followup() -> dict[int, Entry]:
    with LEDGER.open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, delimiter='\t', strict=True)
        require(tuple(next(rows, [])) == KEY_HEADER, '候选证据表列名不符')
        entries = {}
        for line, row in enumerate(rows, 1):
            require(
                len(row) == len(KEY_HEADER) and row[0] == str(line),
                '候选证据编号或列数不符',
            )
            strings = [json.loads(column) for column in row[6:]]
            require(
                all(isinstance(text, str) for text in strings),
                f'字面量格式不符：{line}',
            )
            entry = Entry(line, *row[1:6], *strings)
            require(
                entry.kind in ('csv', 'json') and bool(entry.reason),
                f'无效决策：{line}',
            )
            require(
                bool(entry.translation) == (entry.status in WRITE),
                f'决定与译文不符：{line}',
            )
            require(
                entry.status != '复用' or entry.translation == entry.localized,
                f'复用译文被改写：{line}',
            )
            entries[line] = entry
    require(Counter(e.status for e in entries.values()) == ACTIONS, '决策分布不符')
    require(len({e.identity for e in entries.values()}) == len(entries), '重复旧键')
    return entries


def read_base(
    base: Path, expected_counts: dict[str, int] | None = BASE_COUNTS
) -> tuple[list[list[str]], set[tuple[str, str]]]:
    rows = json.loads((base / 'verified-mapped.json').read_text(encoding='utf-8'))
    require(isinstance(rows, list), '基线台账必须是列表')
    keys = set()
    kinds: Counter[str] = Counter()
    for row in rows:
        require(
            isinstance(row, list)
            and len(row) == 4
            and all(isinstance(v, str) for v in row),
            '合并台账行结构不符',
        )
        kind, path, key, status = row
        p = PurePosixPath(path)
        require(
            status == 'verified_write'
            and bool(key)
            and path == p.as_posix()
            and p.parts[:1] == ('data',)
            and '..' not in p.parts
            and '\\' not in path
            and ':' not in path
            and (path, key) not in keys
            and (base / 'overlay' / path).is_file(),
            f'合并台账条目无效：{path} {key}',
        )
        keys.add((path, key))
        kinds[kind] += 1
    if expected_counts is not None:
        require(
            kinds == expected_counts,
            f'不是预期的 {sum(expected_counts.values()):,} 条完整合并台账',
        )
    return rows, keys


def verify_prior(
    old: Path,
    localized: Path,
    rc9: Path,
    overlay: Path,
    keys: set[tuple[str, str]],
    temp: Path,
) -> set[tuple[str, str]]:
    prior = read_ledger(PRIOR_LEDGER)
    prior_keys = {(path, e.old_key) for path, entries in prior.items() for e in entries}
    require(len(prior_keys) == 32 and prior_keys <= keys, '当前合并台账缺上一批 32 条')
    java_paths = sorted(path for path in prior if path.endswith('.java'))
    compile_scanner(temp)
    old_methods, localized_methods, rc9_methods = (
        scan_java(root, java_paths, temp) for root in (old, localized, rc9)
    )
    for path in java_paths:
        expected, _ = migrate_java(
            path,
            prior[path],
            (read(old / path), read(localized / path), read(rc9 / path)),
            (old_methods[path], localized_methods[path], rc9_methods[path]),
        )
        require(read(overlay / path) == expected, f'上一批 Java 译文或源码回退：{path}')
    for path in prior.keys() - set(java_paths):
        (item,) = (
            m for m in PARA_TRANZ_MAP if isinstance(m, CsvMapItem) and m.path == path
        )
        before, previous = (
            csv_sites(read(root / path), path, item) for root in (overlay, localized)
        )
        for entry in prior[path]:
            require(
                before[entry.old_key].value == previous[entry.old_key].value
                and normalize(before[entry.old_key].value) == entry.rc8_zh,
                f'上一批 CSV 译文回退：{entry.old_key}',
            )
    return prior_keys


def map_paths(rc9: Path, paths: set[str]) -> dict[str, CsvMapItem | JsonMapItem]:
    out = {}
    for item in PARA_TRANZ_MAP:
        if isinstance(item, (CsvMapItem, JsonMapItem)):
            for file in rc9.glob(item.path):
                path = file.relative_to(rc9).as_posix()
                if path in paths:
                    require(path not in out, f'映射重复：{path}')
                    out[path] = item
    require(out.keys() == paths, f'目标未映射：{paths - out.keys()}')
    return out


def locate(text: str, path: str, item: CsvMapItem | JsonMapItem) -> dict[str, Site]:
    return (
        csv_sites(text, path, item)
        if isinstance(item, CsvMapItem)
        else json_sites(text, path, item)
    )


def format_tokens(value: str) -> list[str]:
    require(
        not re.search(r'[%{}^$\\]', FORMAT.sub('', value)),
        f'出现未批准的格式标记：{value}',
    )
    return FORMAT.findall(value)


def verify_format(entry: Entry) -> None:
    key = entry.key
    translation = entry.translation
    # 仅这四个改装正文沿用旧译的零宽高亮边界；买卖 Formatter 保持裸槽。
    if entry.number in {8, 10, 12, 20}:
        require(
            translation.count('{%s}') == entry.vanilla.count('%s'),
            f'改装高亮槽变化：{key}',
        )
        translation = translation.replace('{%s}', '%s')
    require(
        format_tokens(entry.vanilla) == format_tokens(translation),
        f'占位符或数值标记变化：{key}',
    )
    en, zh = (
        re.findall(r'[0-9]+', value) for value in (entry.vanilla, entry.translation)
    )
    # 拖缆旧译合并了第二个同值 1，保留实际加成 1，禁止类推。
    require(
        (en, zh) == (['1', '1'], ['1']) if entry.number == 22 else en == zh,
        f'数值变化：{key}',
    )
    if entry.number == 34:
        require(
            entry.translation.count('\n\n') == 1
            and '约 {{600}} 单位/秒' in entry.translation,
            f'微型燃烧的数值单位或段落变化：{key}',
        )


def csv_token(value: str) -> str:
    out = io.StringIO(newline='')
    csv.writer(out, lineterminator='\r\n').writerow([value])
    return out.getvalue().removesuffix('\r\n')


def edit_file(
    path: str,
    item: CsvMapItem | JsonMapItem,
    texts: tuple[str, str, str, str],
    entries: list[Entry],
) -> tuple[str, list[dict[str, str | int]]]:
    old, localized, vanilla, before = (locate(text, path, item) for text in texts)
    require(vanilla.keys() == before.keys(), f'合并层字段布局改变：{path}')
    expected = {key: field.value for key, field in before.items()}
    edits = []
    changes: list[dict[str, str | int]] = []
    for e in entries:
        key = e.key
        require(
            e.kind == ('csv' if isinstance(item, CsvMapItem) else 'json'),
            f'映射类型不符：{key}',
        )
        require(
            all(key in sites for sites in (old, localized, vanilla, before)),
            f'字段缺失：{key}',
        )
        require(
            tuple(
                audit_value(sites[key].value, item)
                for sites in (old, localized, vanilla)
            )
            == (e.old, e.localized, e.vanilla),
            f'RC8/旧译/RC9 字面值变化：{key}',
        )
        require(
            before[key].value == vanilla[key].value != e.translation,
            f'合并层已写入或目标无实际变化：{key}',
        )
        verify_format(e)
        token = (
            csv_token(e.translation)
            if isinstance(item, CsvMapItem)
            else json.dumps(e.translation, ensure_ascii=False)
        )
        prior_token = raw_at(texts[3], before[key])
        require(
            prior_token == raw_at(texts[2], vanilla[key]),
            f'合并层目标字节已变化：{key}',
        )
        edits.append((before[key], token))
        expected[key] = e.translation
        changes.append(
            dict(number=e.number, path=path, key=key, before=prior_token, after=token)
        )
    result = splice(texts[3], edits)
    after = locate(result, path, item)
    require(
        {key: field.value for key, field in after.items()} == expected,
        f'写入复读不符：{path}',
    )
    encoding = 'surrogateescape'
    restored = splice(
        result, [(after[e.key], raw_at(texts[3], before[e.key])) for e in entries]
    )
    require(
        restored.encode('utf-8', encoding) == texts[3].encode('utf-8', encoding),
        f'目标外存在字节差分：{path}',
    )
    return result, changes


def active_rows(text: str, *, include_comments: bool = False) -> list[dict[str, str]]:
    return [
        r
        for r in csv.DictReader(io.StringIO(text, newline=''))
        if r['id'] and (include_comments or not r['id'].startswith('#'))
    ]


def by_id(text: str) -> dict[str, dict[str, str]]:
    rows = active_rows(text)
    result = {r['id']: r for r in rows}
    require(len(rows) == len(result), '对照 CSV 存在重复 ID')
    return result


def verify_categories(
    path: str, vanilla: str, before: str, after: str, keys: set[tuple[str, str]]
) -> None:
    source, base, final = map(by_id, (vanilla, before, after))
    require(source.keys() == base.keys() == final.keys(), f'分类表 ID 集合变化：{path}')
    if path == HULLMODS:
        a, b = 'recovery_shuttles', 'converted_fighterbay'

        def tags(value: str) -> list[str]:
            return [t.strip() for t in value.split(',') if t.strip()]

        names = {'Fighters': '战机', 'Logistics': '后勤', 'Requires Dock': '需要船坞'}
        require(
            source[a]['uiTags'] == source[b]['uiTags'] == ', '.join(names)
            and base[b]['uiTags'] == final[a]['uiTags'] == ', '.join(names.values())
            and (path, f'hull_mods.csv#{b}$uiTags') in keys,
            '回收穿梭机完整 UI 标签组或对照变化',
        )
        require(
            source[a]['tags'] == base[a]['tags'] == final[a]['tags']
            and 'req_spaceport' in tags(final[a]['tags']),
            '独立的船坞限制变化',
        )
        counts: Counter[str] = Counter()
        for id_, row in source.items():
            tag_list = tags(row['uiTags'])
            if not names.keys() & set(tag_list):
                continue
            counts.update(t for t in tag_list if t in names)
            translated = tags(final[id_]['uiTags'])
            require(
                len(tag_list) == len(translated)
                and all(
                    names.get(t, z) == z
                    for t, z in zip(tag_list, translated, strict=True)
                ),
                f'共用 UI 分类不一致：{id_}',
            )
        require(
            counts == {'Fighters': 5, 'Logistics': 12, 'Requires Dock': 12},
            '共享 UI 标签覆盖变化',
        )
        return
    column, groups = (
        ('tech/manufacturer', [('Midline', '中线技术', 36)])
        if path == SHIPS
        else (
            'primaryRoleStr',
            [
                ('Anti Shield', '反护盾', 23),
                ('General', '通用', 19),
                ('Point Defense', '点防御', 12),
                ('General / Point Defense', '通用 / 点防御', 1),
            ],
        )
    )
    for english, chinese, count in groups:
        group = {id_ for id_, row in source.items() if row[column] == english}
        require(
            len(group) == count and all(final[id_][column] == chinese for id_ in group),
            f'显示分类对照不一致：{english}',
        )


def values(
    path: str, text: str, mapping: dict[str, CsvMapItem | JsonMapItem]
) -> dict[str, str]:
    return {
        key.removeprefix(path): site.value
        for key, site in locate(text, path, mapping[path]).items()
    }


def verify_highlights(
    vanilla: dict[str, str], before: dict[str, str], after: dict[str, str]
) -> None:
    prefix = '$.fleetInteractionDialog.'
    raw, base, result = (
        {k.removeprefix(prefix): v for k, v in data.items() if k.startswith(prefix)}
        for data in (vanilla, before, after)
    )
    pairs = (
        ('playerDisruptedEnemy', 'highlghtDisruptedEnemy'),
        ('playerTooLargeToDisengage', 'highlightDisengage'),
        ('playerTooLargeToDisengage', 'highlightTooLarge'),
    )
    require(
        raw[pairs[1][0]].count(raw[pairs[1][1]]) == 0,
        '原版过大舰队正文的错配前提已变化',
    )
    for body, highlight in pairs:
        require(
            result[body].count(result[highlight]) == 1,
            f'舰队高亮未唯一命中真实正文：{body}/{highlight}',
        )
    require(
        all(
            base[key] == result[key]
            for key in (
                'highlghtDisruptedEnemy',
                'playerTooLargeToDisengage',
                'highlightTooLarge',
            )
        ),
        '已有舰队正文或高亮发生修改',
    )


def json_object(text: str) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        node = AlexsonParser(normalize(text), _ALEXSON_CONFIG).parse().get_primary_obj()
    if not isinstance(node, Object):
        raise TypeError(type(node))
    return node.to_dict()


def verify_skill(texts: tuple[str, str, str, str], after: str) -> None:
    for text, name, levels in zip(
        (*texts, after),
        ('Elite', '精英', 'Elite', 'Elite', '精英'),
        ((4,), (4,), (4, 5), (4, 5), (4, 5)),
        strict=True,
    ):
        skill = json_object(text)
        require(
            skill['id'] == 'polarized_armor' and skill['elite'] is True,
            '技能 ID/精英标记不符',
        )
        groups = skill['effectGroups']
        require(
            len(groups) == 3
            and [g['requiredSkillLevel'] for g in groups] == [0, 1, 2]
            and all(not g.get('name') for g in groups[:2]),
            '普通/精英组布局不符',
        )
        effects = [
            {
                'type': 'SHIP',
                'script': 'com.fs.starfarer.api.impl.campaign.skills.'
                f'PolarizedArmor$Level{i}',
            }
            for i in levels
        ]
        require(
            groups[2]
            == {
                'name': name,
                'requiredSkillLevel': 2,
                'effectBasedOnLevel': False,
                'effects': effects,
            },
            '精英组效果、类型或级别变化',
        )


def verify_variants(
    entries: dict[int, Entry],
    old: Path,
    localized: Path,
    rc9: Path,
    overlay: Path,
    keys: set[tuple[str, str]],
    mapping: dict[str, CsvMapItem | JsonMapItem],
) -> list[dict[str, str]]:
    def scan(*roots: Path) -> dict[str, set[str]]:
        ids = {variant: set() for variant, _ in ALIASES.values()}
        files = {
            file.relative_to(root).as_posix(): file
            for root in roots
            for file in (root / 'data/variants').rglob('*.variant')
        }
        for path, file in files.items():
            variant = json_object(read(file))['variantId']
            if variant in ids:
                ids[variant].add(path)
        return ids

    old_ids, new_ids, merged_ids = scan(old), scan(rc9), scan(rc9, overlay)
    evidence = []
    for number, (variant, hull) in ALIASES.items():
        e = entries[number]
        target = f'data/variants/{variant}.variant'
        key = f'{target}$.displayName'
        require(
            e.status == '已覆盖别名'
            and e.key == f'{e.path}$.displayName'
            and e.path != target
            and (target, key) in keys,
            f'别名旧键或合并目标不符：{variant}',
        )
        require(
            old_ids[variant] == {e.path, target}
            and new_ids[variant] == merged_ids[variant] == {target},
            f'variant ID 路径集合变化：{variant}',
        )
        require(
            not (rc9 / e.path).exists() and not (overlay / e.path).exists(),
            f'旧 variant 路径仍存在：{e.path}',
        )
        for root, path, label in (
            (old, e.path, e.old),
            (old, target, e.old),
            (localized, e.path, e.localized),
            (localized, target, e.localized),
            (rc9, target, e.old),
            (overlay, target, e.localized),
        ):
            doc = json_object(read(root / path))
            require(
                (doc['variantId'], doc['hullId'], doc['displayName'])
                == (variant, hull, label),
                f'别名显示名或 ID 不符：{root / path}',
            )
        vanilla, before = (read(root / target) for root in (rc9, overlay))
        a, b = (
            locate(text, target, mapping[target])[key] for text in (vanilla, before)
        )
        require(
            splice(before, [(b, raw_at(vanilla, a))]) == vanilla,
            f'规范 variant 除显示名外发生变化：{target}',
        )
        evidence.append(
            dict(
                old_path=e.path,
                old_key=e.key,
                target_path=target,
                target_key=key,
                variant_id=variant,
                hull_id=hull,
                display_name=e.localized,
            )
        )
    return evidence


def verify_untouched(
    entries: dict[int, Entry],
    root: Path,
    localized: Path,
    rc9: Path,
    overlay: Path,
    files: dict[str, str],
    keys: set[tuple[str, str]],
    mapping: dict[str, CsvMapItem | JsonMapItem],
) -> dict[str, object]:
    desc = DESCRIPTIONS
    texts = [read(rc9 / desc), read(overlay / desc), files[desc]]
    interior = "descriptions.csv#('coronal_tap', 'GALLERY')$"
    exterior = "descriptions.csv#('coronal_tap2', 'GALLERY')$"
    for number, name in ((50, 'text1'), (51, 'text2')):
        entry = entries[number]
        require(
            entry.key == interior + name
            and entry.status == '暂挂'
            and entry.identity not in keys,
            '内部场景被当作活动词条',
        )
        item = mapping[desc]
        for base, expected in ((root, entry.old), (localized, entry.localized)):
            require(
                audit_value(
                    locate(read(base / desc), desc, item)[entry.key].value, item
                )
                == expected,
                f'内部场景 RC8 证据变化：{entry.key}',
            )
        for text in texts:
            comments = [
                r
                for r in active_rows(text, include_comments=True)
                if r['id'] == '#coronal_tap' and r['type'] == 'GALLERY'
            ]
            sites = locate(text, desc, item)
            require(
                entry.key not in sites
                and len(comments) == 1
                and comments[0][name] == entry.old
                and exterior + name in sites,
                '内部场景注释或相邻外部场景边界变化',
            )
    original, before, after = (locate(text, desc, mapping[desc]) for text in texts)
    require(
        original[exterior + 'text1'].value == 'Coronal Tap, Exterior'
        and (desc, exterior + 'text2') in keys
        and before[exterior + 'text2'].value
        == after[exterior + 'text2'].value
        == entries[51].localized,
        '外部场景没有保持已验证译文',
    )
    e = entries[55]
    key = 'weapon_data.csv#realitydisruptor$customPrimaryHL'
    body = 'weapon_data.csv#realitydisruptor$customPrimary'
    require(
        e.key == key
        and e.status == '保留原版参数'
        and (WEAPONS, body) in keys
        and e.identity not in keys,
        '实相干扰器正文/参数台账混用',
    )
    w = mapping[WEAPONS]
    a, b, c, d, f = (
        locate(text, WEAPONS, w)
        for text in (
            *(read(p / WEAPONS) for p in (root, localized, rc9, overlay)),
            files[WEAPONS],
        )
    )
    require(
        (a[key].value, b[key].value, c[key].value, d[key].value, f[key].value)
        == (e.old, e.localized, '2{x} | 5', '2{x} | 5', '2{x} | 5'),
        '实相干扰器替换实参变动',
    )
    require(
        d[body].value != c[body].value
        and f[body].value == d[body].value
        and f[body].value.count('{%s}') == 2
        and format_tokens(f[body].value.replace('{%s}', '%s')) == ['%s', '%s'],
        '实相干扰器已译正文或两槽变化',
    )
    return {
        'inactive_gallery': {
            'id': '#coronal_tap',
            'type': 'GALLERY',
            'fields': ['text1', 'text2'],
            'exterior_id': 'coronal_tap2',
        },
        'retained_parameter': {
            'key': key,
            'value': f[key].value,
            'verified_body': body,
        },
    }


def nearby(code: str, span: int, *anchors: str) -> None:
    # 短指令窗口验证同一调用点的常量、取参和消费；不依赖常量池或指令偏移。
    lines = code.splitlines()
    for i, line in enumerate(lines):
        if anchors[0] not in line:
            continue
        window = '\n'.join(lines[i : i + span])
        offset = 0
        for fragment in anchors:
            match = window.find(fragment, offset)
            if match < 0:
                break
            offset = match + len(fragment)
        else:
            return
    require(False, f'RC9 调用点变动：{anchors}')


def verify_bytecode(jars: str) -> None:
    def dump(name: str) -> str:
        return run_java(
            'javap',
            '-J-Dfile.encoding=UTF-8',
            '-p',
            '-c',
            '-classpath',
            jars,
            'com.fs.starfarer.' + name,
        )

    nearby(
        dump('coreui.o0OO$o'),
        28,
        '// String tooltipBuy',
        '// String tooltipSell',
        '// class com/fs/starfarer/coreui/o0OO$o$2',
        '.createTextTooltip:',
    )
    commerce = (
        dump('coreui.o0OO$o$2')
        .split('  public java.lang.String super(java.lang.String);', 1)[1]
        .split('\n  public ', 1)[0]
    )
    for verb in ('Buy', 'Sell'):
        nearby(
            commerce,
            23,
            'iconst_2',
            'iconst_0',
            'iconst_1',
            f'.compute{verb}Cost:',
            'Misc.getWithDGS:(F)Ljava/lang/String;',
            'aastore',
            'java/lang/String.format:',
            'areturn',
        )
    fleet = dump('api.impl.campaign.FleetInteractionDialogPluginImpl')
    nearby(
        fleet,
        9,
        '// String playerDisruptedEnemy',
        '// String highlghtDisruptedEnemy',
        'Method addText:',
    )
    nearby(
        fleet,
        20,
        '// String playerTooLargeToDisengage',
        'TextPanelAPI.addParagraph:',
        '// String highlightTooLarge',
        '// String highlightDisengage',
        'LabelAPI.setHighlight:',
    )
    nearby(
        dump('codex2.CodexDetailPanel'), 16, '.getText5Paras:', '.addParaWithMarkup:'
    )
    nearby(
        dump('loading.SpecStore'),
        36,
        '// String uiTags',
        '// String ,',
        'java/lang/String.split:',
        'java/lang/String.trim:',
        '.addUITag:',
    )
    nearby(
        dump('api.impl.codex.CodexDataV2$26'),
        13,
        '.getUITags:',
        'java/util/Set.contains:',
    )
    nearby(dump('api.combat.BaseHullMod'), 2, '// String req_spaceport', '.hasTag:')
    nearby(
        dump('loading.SkillSpec'),
        36,
        '// String name',
        '// String requiredSkillLevel',
        'SkillSpec$SkillEffectSpec.setName:',
    )
    nearby(
        dump('campaign.CampaignState'),
        2,
        '// String kite_original_Stock',
        'FleetData.addFleetMember:',
    )
    nearby(
        dump('api.impl.campaign.world.TTBlackSite'),
        2,
        '// String ziggurat_Experimental',
        'FleetDataAPI.addFleetMember:',
    )


COMMERCE_PROBE = """
import com.fs.starfarer.api.*;
import com.fs.starfarer.api.util.Misc;
import java.util.*;
final class VerifyNonruleCommerce {
    public static void main(String[] args) {
        Locale.setDefault(Locale.US);
        var type = SettingsAPI.class;
        Global.setSettings((SettingsAPI) java.lang.reflect.Proxy.newProxyInstance(
            type.getClassLoader(), new Class<?>[]{type}, (proxy, method, values) -> {
                return switch (method.getName()) {
                    case "getBoolean" -> false;
                    case "getFloat" -> 0f;
                    case "getInt" -> 0;
                    case "getColor" -> java.awt.Color.WHITE;
                    default -> throw new AssertionError(method);
                };
            }));
        String[] prices = {"0", "1,234", "1,234,567"};
        float[] amounts = {0, 1234, 1234567};
        for (int i = 0; i < prices.length; i++) {
            String amount = Misc.getWithDGS(amounts[i]);
            if (!amount.equals(prices[i])) throw new AssertionError(amount);
            for (int j = 0; j < 2; j++) {
                String formatted = String.format(args[j], "ship", amount);
                String expectedText = args[j].replaceFirst("%s", "ship")
                    .replace("%s", amount);
                if (!formatted.equals(expectedText))
                    throw new AssertionError(formatted);
                try {
                    String.format(args[j + 2], "ship", amount);
                    throw new AssertionError("old %d accepted String");
                } catch (IllegalFormatConversionException expected) {
                    if (expected.getConversion() != 'd'
                            || expected.getArgumentClass() != String.class)
                        throw expected;
                }
            }
            String.format(args[4], "ship", 1, 2, 3);
            System.out.println(amount);
        }
    }
}
"""


def verify_commerce(
    entries: dict[int, Entry],
    vanilla: dict[str, str],
    before: dict[str, str],
    after: dict[str, str],
    jars: str,
    temp: Path,
) -> list[str]:
    targets = ['$.fleetScreen.tooltipBuy.body', '$.fleetScreen.tooltipSell.body']
    texts = [after[key] for key in targets]
    for n, key in zip((59, 60), targets, strict=True):
        require(
            entries[n].key == TOOLTIPS + key
            and format_tokens(after[key]) == ['%s', '%s'],
            f'买卖 tooltip 格式变化：{key}',
        )
    for name, sig in (
        ('Take', ['%s']),
        ('Give', ['%s']),
        ('Scuttle', ['%s', '%d', '%d', '%d']),
    ):
        key = f'$.fleetScreen.tooltip{name}.body'
        require(
            before[key] == after[key]
            and re.findall(r'%[sd]', before[key])
            == re.findall(r'%[sd]', vanilla[key])
            == sig,
            f'相邻 tooltip 格式变化：{key}',
        )
    source = temp / 'VerifyNonruleCommerce.java'
    source.write_text(COMMERCE_PROBE, encoding='utf-8')
    return run_java(
        'java',
        '-Dfile.encoding=UTF-8',
        '-cp',
        jars,
        str(source),
        *texts,
        entries[59].localized,
        entries[60].localized,
        after['$.fleetScreen.tooltipScuttle.body'],
    ).splitlines()


def replay(
    old: Path, localized: Path, rc9: Path, pointer: Path, output: Path
) -> tuple[int, int]:
    old, localized, rc9, pointer, output = (
        p.resolve() for p in (old, localized, rc9, pointer, output)
    )
    base = Path(pointer.read_text(encoding='utf-8').strip())
    require(base.is_absolute(), '合并层指针必须是绝对路径')
    base = base.resolve(strict=True)
    overlay = base / 'overlay'
    for source in (REPO, old, localized, rc9, pointer, base):
        require(
            not output.is_relative_to(source) and not source.is_relative_to(output),
            '输出必须在仓库和所有输入之外',
        )
    if output.exists():
        raise FileExistsError(output)

    rows, keys = read_base(base)
    entries = read_followup()
    require(
        all(e.identity not in keys for e in entries.values()),
        '合并层已覆盖本批旧键；禁止覆写',
    )
    by_path: dict[str, list[Entry]] = defaultdict(list)
    for e in entries.values():
        if e.status in WRITE:
            by_path[e.path].append(e)
    alias_paths = {
        f'data/variants/{variant}.variant' for variant, _ in ALIASES.values()
    }
    mapping = map_paths(rc9, by_path.keys() | alias_paths)
    inputs = {}
    files = {}
    changes = []
    for path, group in by_path.items():
        target = overlay / path
        texts = (
            read(old / path),
            read(localized / path),
            read(rc9 / path),
            read(target if target.is_file() else rc9 / path),
        )
        inputs[path] = texts
        files[path], delta = edit_file(path, mapping[path], texts, group)
        changes.extend(delta)

    for path in (HULLMODS, SHIPS, WEAPONS):
        verify_categories(path, inputs[path][2], inputs[path][3], files[path], keys)
    verify_skill(inputs[SKILL], files[SKILL])
    verify_highlights(
        *(
            values(STRINGS, text, mapping)
            for text in (*inputs[STRINGS][2:], files[STRINGS])
        )
    )
    aliases = verify_variants(entries, old, localized, rc9, overlay, keys, mapping)
    evidence = verify_untouched(
        entries, old, localized, rc9, overlay, files, keys, mapping
    )
    jars = os.pathsep.join(str(p) for p in sorted(rc9.glob('*.jar')))
    with TemporaryDirectory(prefix='starsector-nonrule-followup-') as directory:
        temp = Path(directory)
        prior_keys = verify_prior(old, localized, rc9, overlay, keys, temp)
        verify_bytecode(jars)
        vanilla_tips, base_tips, final_tips = (
            values(TOOLTIPS, text, mapping)
            for text in (*inputs[TOOLTIPS][2:], files[TOOLTIPS])
        )
        prices = verify_commerce(
            entries, vanilla_tips, base_tips, final_tips, jars, temp
        )

    writes = [
        [e.kind, e.path, e.key, 'verified_write']
        for e in entries.values()
        if e.status in WRITE
    ]
    require(len(changes) == len(writes) == 42 and len(files) == 12, '输出覆盖不符')
    output.mkdir(parents=True, exist_ok=False)
    for path, text in files.items():
        target = output / 'overlay' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode('utf-8', 'surrogateescape'))
    ledgers = {
        'result.json': writes,
        'verified-mapped.json': rows + writes,
        'changes.json': sorted(changes, key=lambda c: int(c['number'])),
        'decisions.json': [
            dict(
                number=e.number,
                status=e.status,
                kind=e.kind,
                path=e.path,
                key=e.key,
                reason=e.reason,
            )
            for e in entries.values()
        ],
        'evidence.json': dict(
            base=str(base),
            base_count=len(rows),
            preserved_prior_count=len(prior_keys),
            commerce_prices=prices,
            aliases=aliases,
            **evidence,
        ),
    }
    for name, contents in ledgers.items():
        (output / name).write_text(
            json.dumps(contents, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
            newline='\n',
        )
    return len(writes), len(rows) + len(writes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path, help='RC8 原文目录')
    parser.add_argument('localized', type=Path, help='RC8 旧译目录')
    parser.add_argument('rc9', type=Path, help='RC9 原版 starsector-core')
    parser.add_argument(
        '--base-pointer', type=Path, required=True, help='当前合并数据指针文件'
    )
    parser.add_argument('output', type=Path, help='仓库外、新建的上层叠加目录')
    args = parser.parse_args()
    count, total = replay(
        args.old, args.localized, args.rc9, args.base_pointer, args.output
    )
    print(f'写入 {count} 个字段，合并台账 {total} 条：{args.output}')


if __name__ == '__main__':
    main()
