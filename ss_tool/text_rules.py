"""非 Jar 游戏规则的统一入口。通用加载、键集和原文检查由 texts 负责。"""

from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.json_loader.json_file import JsonFile
from para_tranz.utils.util import String
from ss_tool import hullmods, intel_tags, settings, unidentified_vessel


def json_loader(path: Path, *, include_intel_tags: bool):
    if include_intel_tags and path.as_posix() == intel_tags.PATH:
        return intel_tags.IntelTagFile
    return JsonFile


def fallback_keys(name: str, entries: dict[str, String]) -> frozenset[str]:
    if Path(name) == unidentified_vessel.SNAPSHOT and (
        unidentified_vessel.predicate(entries) == unidentified_vessel.ENGLISH.lower()
    ):
        return unidentified_vessel.KEYS
    return frozenset(
        key
        for key, value in hullmods.effective(Path(name), entries).items()
        if value == entries[key].original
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
        for row in rows:
            if not row.translation and row.key.rsplit('$', 1)[-1] in (
                'options',
                'script',
            ):
                raise ValueError(f'剧情规则控制字段不可为空：{row.key}')
    return False


def _fleet_name_flags(name: str) -> tuple[bool, bool, bool]:
    # SDDevastation 和 SDResolution 按子串判断；TheUsurpers 另按全名判断。
    return (
        "lion's guard" in name.lower(),
        name == 'Askonia System Defense Armada',
        name == "Lion's Guard Grand Armada",
    )


def verify_rendered(obj, entries, rows) -> None:
    """实写后和反向导出前均以完整快照复核游戏派生内容。"""
    if obj.path.suffix == '.faction':
        for row in rows:
            if row.key.startswith(f'{obj.path.as_posix()}$.fleetTypeNames.') and (
                _fleet_name_flags(row.original) != _fleet_name_flags(row.translation)
            ):
                raise ValueError(f'舰队名译文改变了辛达内战的剧情判定：{row.key}')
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
    # 设计色别名是派生结果，不能当作原有设计色键的人工改译。
    if obj.path.as_posix() == settings.PATH:
        return previous.translation
    return entry.translation
