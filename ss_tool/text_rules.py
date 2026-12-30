"""非 Jar 游戏规则的统一入口。通用加载、键集和原文检查由 texts 负责。"""

from pathlib import Path

from para_tranz import arc_unrest
from para_tranz.csv_loader import csv_preserve
from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.json_loader.json_file import JsonFile
from para_tranz.utils.util import String
from para_tranz.values import has_translation
from ss_tool import (
    hullmods,
    intel_tags,
    rules_highlights,
    settings,
    unidentified_vessel,
)

# 人物面板按文字相等省略重复职位。只绑定同一势力内会并列的军衔和职位。
_TITLES = {
    'diktat_achilles': ('factionLeader', 'factionLeader', 'Supreme Executor'),
    'sindrian_diktat': ('factionLeader', 'factionLeader', 'Supreme Executor'),
    'hegemony': ('factionLeader', 'factionLeader', 'High Hegemon'),
    'tritachyon': ('factionLeader', 'factionLeader', 'CEO'),
    'luddic_church': ('spaceCommander', 'patrolCommander', 'Deacon-Captain'),
    'persean_league': ('spaceCommander', 'fleetCommander', 'Navarch'),
    'pirates': ('spaceCommander', 'patrolCommander', 'Captain'),
}


def title_keys(faction: str) -> tuple[str, str]:
    rank, post, _ = _TITLES[faction]
    prefix = f'data/world/factions/{faction}.faction$.ranks.'
    return f'{prefix}ranks.{rank}.name', f'{prefix}posts.{post}.name'


# 仅声明快照归属和组名。成员由与校验器共用的规则生成，不另抄一份词条键。
REVIEW_GROUPS: dict[str, dict[str, tuple[str, ...]]] = {
    'data/world/factions/factions_combined.json': {
        f'title-{faction}': title_keys(faction) for faction in _TITLES
    },
    unidentified_vessel.SNAPSHOT.as_posix(): {
        'unidentified-vessel': tuple(sorted(unidentified_vessel.KEYS)),
    },
    Path(hullmods.CSV).with_suffix('.json').as_posix(): {
        'manufacturer-' + name.lower().replace(' ', '-'): hullmods.manufacturer_keys(
            ids
        )
        for name, _, ids in hullmods.MANUFACTURERS
    },
    Path(hullmods.JAVA).with_suffix('.json').as_posix(): {
        'safety-overrides': tuple(hullmods.SAFETY),
    },
    arc_unrest.RULES: {
        **rules_highlights.REVIEW_GROUPS,
        'recent-unrest': (arc_unrest.SCRIPT_KEY,),
    },
}


def _titles(faction: str, entries: dict[str, String]) -> dict[str, str]:
    original = _TITLES[faction][2]
    keys = title_keys(faction)
    if not any(key in entries for key in keys):
        return {}
    for key in keys:
        if key not in entries or entries[key].original != original:
            raise ValueError(f'联审职衔缺失或原文不符：{key}')
    pair = [entries[key] for key in keys]
    if any(not has_translation(row.translation, row.stage) for row in pair):
        return dict.fromkeys(keys, original)
    if not pair[0].translation.strip() or pair[0].translation != pair[1].translation:
        raise ValueError(f'同一职衔的军衔和职位须同译且非空：{keys}')
    return dict.fromkeys(keys, pair[0].translation)


def json_loader(path: Path, *, include_intel_tags: bool):
    if include_intel_tags and path.as_posix() == intel_tags.PATH:
        return intel_tags.IntelTagFile
    return JsonFile


def fallback_keys(
    name: str, entries: dict[str, String], *, arc_jar: String | None = None
) -> frozenset[str]:
    if Path(name) == Path(arc_unrest.RULES):
        script = entries.get(arc_unrest.SCRIPT_KEY)
        if (arc_jar or script) and arc_unrest.effective(arc_jar, script) is None:
            return frozenset({arc_unrest.SCRIPT_KEY})
        return frozenset()
    if Path(name) == Path('data/world/factions/factions_combined.json'):
        return frozenset(
            key
            for faction in _TITLES
            for key, value in _titles(faction, entries).items()
            if value == entries[key].original
        )
    if Path(name) == unidentified_vessel.SNAPSHOT and (
        unidentified_vessel.predicate(entries) == unidentified_vessel.ENGLISH.lower()
    ):
        return unidentified_vessel.KEYS
    return frozenset(
        key
        for key, value in hullmods.effective(Path(name), entries).items()
        if value == entries[key].original
    )


def _admiral_conditions(obj: CsvFile, *, prepare: bool) -> None:
    # $rank 是本地化显示名。仅行星杀手交付的两条霸主专属对话按稳定军衔 ID 选择。
    if 'conditions' in obj.text_column_names:
        raise ValueError('剧情规则的 conditions 不可作为翻译字段')
    for rule, option in (
        ('pk_hegPaySelAdmiral', 'pk_hegPay'),
        ('pk_hegPaySel2Admiral', 'pk_hegPay2'),
    ):
        original = obj.original_id_data.get((rule,), {})
        current = obj.translation_id_data.get((rule,), {})
        before = f'$option == {option}\n$rank == admiral'
        after = f'$option == {option}\n$rankId == spaceAdmiral'
        if (
            original.get('trigger') != 'DialogOptionSelected'
            or original.get('conditions') != before
            or current.get('trigger') != 'DialogOptionSelected'
            or current.get('conditions') != (before if prepare else after)
        ):
            raise ValueError(f'霸主交付行星杀手的上将规则不匹配：{rule}')
        if prepare:
            current['conditions'] = after
    if prepare:
        # 先生成控制列基底，后续普通译文写入仍只允许映射列。
        obj._source = csv_preserve.render(
            obj._source,
            obj.translation_data,
            obj.translation_id_data,
            ['id'],
            {'conditions'},
        )


def prepare_render(obj, rows, entries, dest: Path) -> bool:
    """检查游戏控制字段。返回 True 表示特殊格式已自行写入并校验。"""
    if obj.path.as_posix() == settings.PATH:
        stock = obj.original_path.read_bytes().decode('utf-8')
        rendered = settings.render(stock, {row.key: entries[row.key] for row in rows})
        obj.translation_path = dest / obj.path
        obj.translation_path.parent.mkdir(parents=True, exist_ok=True)
        obj.translation_path.write_text(rendered, encoding='utf-8', newline='')
        verify_rendered(obj, entries, rows)
        return True
    if isinstance(obj, CsvFile) and (
        obj.path.name == 'rules.csv'
        or obj.path.as_posix() == 'data/campaign/rules/askoniaCrisis2.csv'
    ):
        if obj.path.as_posix() == 'data/campaign/rules.csv':
            _admiral_conditions(obj, prepare=True)
            projected = rules_highlights.projected(entries, warn=obj.logger.warning)
            for row in rows:
                if row.key in projected:
                    row.translation = projected[row.key]
        for row in rows:
            if not row.translation and row.key.rsplit('$', 1)[-1] in (
                'options',
                'script',
            ):
                raise ValueError(f'剧情规则控制字段不可为空：{row.key}')
    return False


def _fleet_name_flags(name: str) -> tuple[bool, ...]:
    # 辛达内战按子串和剧情舰队全名判断；Hidden 还会改变势力前缀的拼法。
    return (
        "lion's guard" in name.lower(),
        name == 'Askonia System Defense Armada',
        name == "Lion's Guard Grand Armada",
        name == 'Askonia 星系防御无敌舰队',
        name == '狮心卫队大无敌舰队',
        name.startswith('Hidden'),
    )


def verify_rendered(obj, entries, rows, *, fallback=frozenset()) -> None:
    """实写后和反向导出前均以完整快照复核游戏派生内容。"""
    if isinstance(obj, CsvFile) and obj.path.as_posix() == 'data/campaign/rules.csv':
        if arc := entries.get(arc_unrest.SCRIPT_KEY):
            script = arc.original if arc.key in fallback else arc.translation
            if (
                obj.translation_id_data[('ARCduringStandoffUnrest',)]['script']
                != script
            ):
                raise ValueError(f'{arc.key} 动乱计时键实写值不匹配')
        _admiral_conditions(obj, prepare=False)
        for key, expected in rules_highlights.projected(entries).items():
            rule, column = key.removeprefix('rules.csv#').rsplit('$', 1)
            if obj.translation_id_data[(rule,)][column] != expected:
                raise ValueError(f'剧情高亮联审实写值不匹配：{key}')
    if obj.path.suffix == '.faction':
        prefix = obj.path.as_posix() + '$.'
        if obj.path.stem in _TITLES:
            expected = _titles(obj.path.stem, entries)
            actual = {row.key: row.translation for row in rows}
            for key, value in expected.items():
                if actual.get(key) != value:
                    raise ValueError(f'联审职衔实写值不匹配：{key}')
        for row in rows:
            field = row.key.removeprefix(prefix)
            if (
                field.startswith(('ranks.', 'fleetTypeNames.'))
                or field in ('entityNamePrefix', 'personNamePrefix')
            ) and not row.translation.strip():
                raise ValueError(f'势力职衔、舰队名及名称前缀不可为空：{row.key}')
            if field.startswith('fleetTypeNames.') and (
                _fleet_name_flags(row.original) != _fleet_name_flags(row.translation)
            ):
                raise ValueError(f'舰队名改变了剧情判定或隐藏前缀：{row.key}')
    if obj.path.as_posix() == 'data/scripts/world/systems/Samarra.java':
        for row in rows:
            # GateEntityPlugin 会给使用通用名的星门重新命名。
            if row.original == 'Samarra Gate' and row.translation.strip() in (
                '',
                'Inactive Gate',
                '不运转的星门',
            ):
                raise ValueError(f'Samarra 星门须保留专名：{row.key}')
    if obj.path.as_posix() in (hullmods.CSV, hullmods.JAVA):
        hullmods.verify(obj, entries)
    if obj.path.as_posix() == unidentified_vessel.PATH:
        unidentified_vessel.verify(
            obj.translation_path, unidentified_vessel.predicate(entries)
        )
    if obj.path.as_posix() == settings.PATH:
        settings.verify(
            obj.original_path.read_bytes().decode('utf-8'),
            obj.translation_path.read_bytes().decode('utf-8'),
            {row.key: entries[row.key] for row in rows},
        )


def export_value(obj, entry: String, previous: String) -> str:
    # 派生脚本已与生效正文一起核验，导出时保留原快照的译文和草稿。
    if (
        obj.path.as_posix() == 'data/campaign/rules.csv'
        and entry.key in rules_highlights.SCRIPT_KEYS
    ):
        return previous.translation
    # 设计色别名是派生结果，不能当作原有设计色键的人工改译。
    if obj.path.as_posix() == settings.PATH:
        return previous.translation
    return entry.translation
