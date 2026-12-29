"""RC10 船插的制造商筛选键和安全协议超驰提示须分别整组生效。"""

from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String
from para_tranz.values import has_translation

CSV = 'data/hullmods/hull_mods.csv'
JAVA = 'data/hullmods/SafetyOverrides.java'
COLUMN = 'tech/manufacturer'
MANUFACTURERS = (
    (
        'Threat',
        '威胁',
        ('fragment_coordinator', 'fragment_swarm', 'secondary_fabricator'),
    ),
    (
        'Shrouded Dweller',
        '渊幕原种',
        ('shrouded_lens', 'shrouded_mantle', 'shrouded_thunderhead'),
    ),
)
# 句首在备用分支再次出现，只联审首次出现的前缀和对应的后半句。
PREFIX = 'Crew casualties during combat are increased, even if the ship has not taken '
SUFFIX = 'any hull damage. Hazard pay increases monthly crew salaries by %s'
SAFETY = {f'{JAVA}#"{PREFIX}":0': PREFIX, f'{JAVA}#"{SUFFIX}"': SUFFIX}


def manufacturer_keys(ids: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(f'hull_mods.csv#{item}${COLUMN}' for item in ids)


def _group(entries: dict[str, String], originals: dict[str, str]) -> dict[str, str]:
    for key, original in originals.items():
        if key not in entries or entries[key].original != original:
            raise ValueError(f'船插联审词条缺失或原文不符：{key}')
    if any(entries[key].stage == 0 for key in originals):
        return originals
    values = {}
    for key in originals:
        row = entries[key]
        values[key] = (
            row.translation
            if has_translation(row.translation, row.stage)
            else row.original
        )
    if values != originals:
        for key, value in values.items():
            if value == originals[key] or not value.strip():
                raise ValueError(f'船插联审须整组写入非空译文或整组回退：{key}')
    return values


def effective(snapshot: Path, entries: dict[str, String]) -> dict[str, str]:
    result = {}
    if snapshot == Path(CSV).with_suffix('.json'):
        for original, label, ids in MANUFACTURERS:
            originals = dict.fromkeys(manufacturer_keys(ids), original)
            values = _group(entries, originals)
            if values != originals and set(values.values()) != {label}:
                raise ValueError(f'船插制造商 {original} 必须统一译为「{label}」')
            result.update(values)
    elif snapshot == Path(JAVA).with_suffix('.json'):
        result = _group(entries, SAFETY)
        sentence = ''.join(result.values())
        if sentence.count('%') != 1 or '%s' not in sentence:
            raise ValueError('安全协议超驰两段合计须保留一个 %s')
    return result


def verify(obj, entries: dict[str, String]) -> None:
    expected = effective(obj.path.with_suffix('.json'), entries)
    if isinstance(obj, CsvFile):
        # 空制造商不产生词条，仍须保留游戏的 Common 默认分组。
        _, _, rows = CsvFile.load_csv(obj.translation_path, 'id')
        for row_id, original in obj.original_id_data.items():
            key = obj.generate_string_key(row_id, COLUMN)
            if rows.get(row_id, {}).get(COLUMN) != expected.get(key, original[COLUMN]):
                raise ValueError(f'船插制造商实写值不匹配：{key}')
    else:
        obj.load_from_file()
        actual = {row.key: row.translation for row in obj.get_strings()}
        for key, value in expected.items():
            if actual.get(key) != value:
                raise ValueError(f'安全协议超驰实写值不匹配：{key}')
