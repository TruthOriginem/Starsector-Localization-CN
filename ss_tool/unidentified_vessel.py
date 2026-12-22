"""联审 RC10 舰船描述与 L$1.createImpl 的单一判等常量。"""

from pathlib import Path

from para_tranz.csv_loader.csv_file import CsvFile
from para_tranz.utils.util import String
from para_tranz.values import has_translation

PATH = 'data/strings/descriptions.csv'
SNAPSHOT = Path(PATH).with_suffix('.json')
PLAN = 'unidentified-vessel.txt'
ENGLISH = 'Unidentified Vessel'
CHINESE = '不明舰船'
SHIPS = frozenset(
    {
        'aspect',
        'assault_unit',
        'fabricator_unit',
        'facet',
        'hive_unit',
        'overseer_unit',
        'shard_left',
        'shard_right',
        'skirmish_unit',
        'standoff_unit',
        'tesseract',
        'ziggurat',
    }
)
KEYS = frozenset(f"descriptions.csv#('{ship}', 'SHIP')$text2" for ship in SHIPS)


def predicate(entries: dict[str, String]) -> str:
    """同一组只能整体回退或整体汉化，判据取原版 toLowerCase 后的值。"""
    captions = set()
    pending = False
    for key in KEYS:
        entry = entries.get(key)
        if entry is None or entry.original != ENGLISH:
            raise ValueError(f'不明舰船词条缺失或原文不符：{key}')
        if entry.stage == 0 and entry.translation:
            pending = True
            continue
        captions.add(
            entry.translation
            if has_translation(entry.translation, entry.stage)
            else entry.original
        )
    if captions and captions not in ({CHINESE}, {ENGLISH}):
        raise ValueError('不明舰船的 12 条 SHIP.text2 必须全中或全英')
    # 只有一个判据。未译完时已审核的同组词条也暂缓写入，不改快照。
    return ENGLISH.lower() if pending else captions.pop().lower()


# Description.setText1/2 使用 String.trim()，只去掉 U+0020 及以下字符。
_TRIM = ''.join(map(chr, range(33)))


def verify(path: Path, expected: str) -> None:
    """回读实际 CSV，连同 text2 缺省时使用的 text1 首段检查误命中。"""
    if expected not in (ENGLISH.lower(), CHINESE):
        raise ValueError(f'非法不明舰船判据：{expected}')
    _, _, rows = CsvFile.load_csv(path, ['id', 'type'])
    caption = CHINESE if expected == CHINESE else ENGLISH
    for ship in SHIPS:
        row = rows.get((ship, 'SHIP'))
        if row is None or row['text2'] != caption:
            raise ValueError(f'不明舰船实写值与判据不匹配：{ship}，预期 {caption}')
    for (ship, kind), row in rows.items():
        if kind != 'SHIP' or ship in SHIPS:
            continue
        value = row['text2'].strip(_TRIM)
        if value in ('', 'No description... yet'):
            value = row['text1'].strip(_TRIM).partition('\n')[0]
        if value.lower() == expected:
            raise ValueError(f'不明舰船判据误命中其他舰船：{ship}')
