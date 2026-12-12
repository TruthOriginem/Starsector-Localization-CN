"""Guards and one-to-many mapping specs for RC9 descriptions.csv extensions."""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from para_tranz.temporary_scripts.migrate_data_batch import (
    Candidate,
    ReviewRequired,
    csv_sites,
    normalize,
)
from para_tranz.utils.mapping import PARA_TRANZ_MAP, CsvMapItem

DESCRIPTIONS = 'data/strings/descriptions.csv'
CSV_COLUMNS = ('id', 'type', 'text1', 'text2', 'text3', 'text4', 'text5', 'notes')

Key = tuple[str, str, str]
DescId = tuple[str, str]
DescField = Literal['text1', 'text2', 'text3', 'text4', 'text5']

THREAT_SHIP_IDS: tuple[str, ...] = (
    'skirmish_unit',
    'overseer_unit',
    'assault_unit',
    'hive_unit',
    'standoff_unit',
    'fabricator_unit',
)
SHROUDED_SHIP_IDS: tuple[str, ...] = (
    'shrouded_vortex',
    'shrouded_tendril',
    'shrouded_eye',
    'shrouded_maelstrom',
    'shrouded_maw',
)
VOLTURN_VARIANT_IDS: tuple[str, ...] = (
    'planet_volturn_achilles',
    'planet_volturn_church',
    'planet_volturn_persean',
    'planet_volturn_indie',
)

ASPECT_SHIP: DescId = ('aspect', 'SHIP')
VOLTURN_CUSTOM: DescId = ('planet_volturn', 'CUSTOM')

UNIDENTIFIED_VESSEL_EN = 'Unidentified Vessel'
UNIDENTIFIED_VESSEL_ZH = '不明舰船'
SHROUDED_ENTITY_EN = 'Unidentified Entity'
SHROUDED_ENTITY_ZH = '不明物体'

UNKNOWN_ENTRY_EN = (
    'UNKNOWN ENTRY\n\nPlease register your Tri-Tachyon datapad to receive the '
    'latest news and updates.'
)
UNKNOWN_ENTRY_ZH = '未知条目\n\n请注册您的速子科技数据平板以获得最新资讯与功能升级。'

VOLTURN_TEXT1_EN = (
    'Volturn possesses a thick atmosphere over a world-sea which has been seeded '
    'with re-engineered Terra-type life forms that have largely displaced the '
    'relatively primitive native organisms which once formed vast drifting colonial '
    'mats. The human population lives in a diverse range of floating habitats and '
    'subsists largely on farming and processing complex organic compounds.'
)
VOLTURN_TEXT1_ZH = (
    'Volturn 是一个拥有浓厚大气层的海洋世界。星球上的海洋被重新设计过的类地生命形式'
    '所播种，它们在很大程度上取代了以漂流聚合群落形式存在的相对原始的本土生物。'
    'Volturn 的居民生活在各类漂浮栖息地之中，'
    '主要依靠养殖业和复杂先进的有机化工产业为生。'
)


def _load_desc_map_item() -> CsvMapItem:
    matches = [
        item
        for item in PARA_TRANZ_MAP
        if isinstance(item, CsvMapItem) and item.path == DESCRIPTIONS
    ]
    if len(matches) != 1:
        raise ReviewRequired(f'PARA_TRANZ_MAP 缺少唯一 {DESCRIPTIONS} 映射')
    return matches[0]


DESC_MAP_ITEM = _load_desc_map_item()


def desc_key_str(row_id: str, row_type: str, field: DescField) -> str:
    return f'descriptions.csv#{(row_id, row_type)}${field}'


def desc_key(row_id: str, row_type: str, field: DescField) -> Key:
    return 'csv', DESCRIPTIONS, desc_key_str(row_id, row_type, field)


@dataclass(frozen=True)
class ExtensionSpec:
    source_id: str
    source_type: str
    target_id: str
    target_type: str
    field: DescField
    inventory_index: int
    inventory_status: str
    source: str
    translation: str
    group: Literal['limited_ship_text3', 'volturn_custom_text1']

    @property
    def source_row_id(self) -> DescId:
        return self.source_id, self.source_type

    @property
    def target_row_id(self) -> DescId:
        return self.target_id, self.target_type

    @property
    def source_key_str(self) -> str:
        return desc_key_str(self.source_id, self.source_type, self.field)

    @property
    def target_key_str(self) -> str:
        return desc_key_str(self.target_id, self.target_type, self.field)

    @property
    def source_key(self) -> Key:
        return 'csv', DESCRIPTIONS, self.source_key_str

    @property
    def target_key(self) -> Key:
        return 'csv', DESCRIPTIONS, self.target_key_str


SPECS: tuple[ExtensionSpec, ...] = (
    *(
        ExtensionSpec(
            source_id='aspect',
            source_type='SHIP',
            target_id=ship_id,
            target_type='SHIP',
            field='text3',
            inventory_index=15290,
            inventory_status='same_key_same_source_candidate',
            source=UNKNOWN_ENTRY_EN,
            translation=UNKNOWN_ENTRY_ZH,
            group='limited_ship_text3',
        )
        for ship_id in (*THREAT_SHIP_IDS, *SHROUDED_SHIP_IDS)
    ),
    *(
        ExtensionSpec(
            source_id='planet_volturn',
            source_type='CUSTOM',
            target_id=planet_id,
            target_type='CUSTOM',
            field='text1',
            inventory_index=14724,
            inventory_status='same_key_same_source_candidate',
            source=VOLTURN_TEXT1_EN,
            translation=VOLTURN_TEXT1_ZH,
            group='volturn_custom_text1',
        )
        for planet_id in VOLTURN_VARIANT_IDS
    ),
)

SOURCE_KEYS: tuple[Key, ...] = (
    desc_key('aspect', 'SHIP', 'text3'),
    desc_key('planet_volturn', 'CUSTOM', 'text1'),
)
TARGET_KEYS: tuple[Key, ...] = tuple(spec.target_key for spec in SPECS)

DESCRIPTION_EXTENDED: dict[Key, tuple[Key, ...]] = {
    source_key: tuple(
        spec.target_key for spec in SPECS if spec.source_key == source_key
    )
    for source_key in SOURCE_KEYS
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReviewRequired(message)


def read_descriptions_file(path: Path, *, strict_utf8: bool = False) -> str:
    require(path.is_file(), f'找不到 {DESCRIPTIONS}：{path}')
    raw = path.read_bytes()
    require(bool(raw), f'descriptions.csv 为空：{path}')
    if strict_utf8:
        try:
            return raw.decode('utf-8', errors='strict')
        except UnicodeDecodeError as exc:
            raise ReviewRequired(f'{path} 非严格 UTF-8 编码：{exc}') from exc
    return raw.decode('utf-8', errors='surrogateescape')


def description_rows(raw_text: str) -> dict[DescId, dict[str, str]]:
    """Parse active descriptions.csv rows keyed by (id, type)."""
    reader = csv.DictReader(io.StringIO(raw_text, newline=''))
    require(
        tuple(reader.fieldnames or ()) == CSV_COLUMNS,
        f'descriptions.csv 列头异常：{reader.fieldnames}',
    )
    rows: dict[DescId, dict[str, str]] = {}
    for row in reader:
        row_id = row['id']
        row_type = row['type']
        if (not row_id and not row_type) or row_id.startswith('#'):
            continue
        require(
            bool(row_id) and bool(row_type),
            f'descriptions.csv 存在半空主键行：{row!r}',
        )
        require(
            None not in row,
            f'descriptions.csv 行列数与表头不匹配：{row_id}/{row_type}',
        )
        key = (row_id, row_type)
        require(key not in rows, f'descriptions.csv 存在重复主键：{key}')
        rows[key] = row
    return rows


def _ensure_desc_table(
    label: str, rows: Mapping[Any, Mapping[str, str]]
) -> Mapping[DescId, Mapping[str, str]]:
    require(bool(rows), f'{label}: descriptions.csv 活跃行不能为空')
    sample_key, sample_row = next(iter(rows.items()))
    if not (
        isinstance(sample_key, tuple)
        and len(sample_key) == 2
        and all(isinstance(part, str) for part in sample_key)
        and 'type' in sample_row
        and 'text1' in sample_row
    ):
        raise ReviewRequired(
            f'{label}: 非 rules.csv 数据不能沿用单键 rules 守卫，'
            '请传入以 (id, type) 为键的 descriptions.csv 表或调用 verify_audit_layer'
        )
    return cast(Mapping[DescId, Mapping[str, str]], rows)


def _verify_witnesses(label: str, rows: Mapping[DescId, Mapping[str, str]]) -> None:
    aspect = rows.get(ASPECT_SHIP)
    require(aspect is not None, f'{label}: 缺少见证行 {ASPECT_SHIP}')
    assert aspect is not None
    require(
        normalize(aspect['text2']) in (UNIDENTIFIED_VESSEL_EN, UNIDENTIFIED_VESSEL_ZH)
        and normalize(aspect['text3']) in (UNKNOWN_ENTRY_EN, UNKNOWN_ENTRY_ZH),
        f'{label}: aspect$text2/text3 见证内容漂移',
    )

    # ui.impl.L$1.createImpl uses this exact English sentinel to select text3.
    for ship_id in THREAT_SHIP_IDS:
        require(
            rows.get((ship_id, 'SHIP'), {}).get('text2') == UNIDENTIFIED_VESSEL_EN,
            f'{label}: {ship_id}$text2 同时参与英文判等，不得替换',
        )

    for ship_id in SHROUDED_SHIP_IDS:
        row = rows.get((ship_id, 'SHIP'))
        require(row is not None, f'{label}: 缺少 Shrouded 见证行 {ship_id}')
        assert row is not None
        require(
            normalize(row['text2']) in (SHROUDED_ENTITY_EN, SHROUDED_ENTITY_ZH),
            f'{label}: ({ship_id}, SHIP)$text2 必须保持 '
            'Unidentified Entity / 不明物体，禁止被误写为不明舰船',
        )

    volturn = rows.get(VOLTURN_CUSTOM)
    require(volturn is not None, f'{label}: 缺少见证行 {VOLTURN_CUSTOM}')
    assert volturn is not None
    require(
        normalize(volturn['text1']) in (VOLTURN_TEXT1_EN, VOLTURN_TEXT1_ZH),
        f'{label}: planet_volturn$text1 见证内容漂移',
    )

    volturn_text3s = set()
    for planet_id in VOLTURN_VARIANT_IDS:
        row = rows.get((planet_id, 'CUSTOM'))
        require(row is not None, f'{label}: 缺少 Volturn 变体行 {planet_id}')
        assert row is not None
        require(row['text2'] == '', f'{label}: ({planet_id}, CUSTOM)$text2 应为空')
        require(
            bool(row['text3'].strip()), f'{label}: ({planet_id}, CUSTOM)$text3 不能为空'
        )
        volturn_text3s.add(normalize(row['text3']))
    require(
        len(volturn_text3s) == len(VOLTURN_VARIANT_IDS),
        f'{label}: Volturn 四变体 $text3 应当各自不同',
    )


def verify_legacy_sources(
    original: Mapping[DescId, Mapping[str, str]],
    localization: Mapping[DescId, Mapping[str, str]],
    stock: Mapping[DescId, Mapping[str, str]],
) -> None:
    """Confirm RC8 sources/translations, empty RC8 targets, and RC9 stock."""
    orig = _ensure_desc_table('RC8 原文', original)
    loc = _ensure_desc_table('RC8 译文', localization)
    stk = _ensure_desc_table('RC9 原版', stock)

    for label, table in (('RC8 原文', orig), ('RC8 译文', loc), ('RC9 原版', stk)):
        require(ASPECT_SHIP in table and VOLTURN_CUSTOM in table, f'{label}: 缺少源行')

    for spec in SPECS:
        src_id = spec.source_row_id
        tgt_id = spec.target_row_id
        require(
            normalize(orig[src_id][spec.field]) == spec.source
            and normalize(loc[src_id][spec.field]) == spec.translation
            and normalize(stk[src_id][spec.field]) == spec.source,
            f'源键 {spec.source_key_str} 原文或正式 RC8 旧译与见证不符',
        )
        require(
            tgt_id in stk and normalize(stk[tgt_id][spec.field]) == spec.source,
            f'RC9 原版目标 {spec.target_key_str} 原文与见证不符',
        )
        if spec.target_type == 'SHIP':
            require(
                tgt_id in orig and tgt_id in loc,
                f'RC8 应当已存在 {tgt_id} 行',
            )
            require(
                orig[tgt_id][spec.field] == '' and loc[tgt_id][spec.field] == '',
                f'RC8 {spec.target_key_str} 原有内容非空，需重新核查',
            )
        else:
            require(
                tgt_id not in orig and tgt_id not in loc,
                f'RC8 不得已存在 RC9 新增行 {tgt_id}',
            )

    for ship_id in THREAT_SHIP_IDS:
        require(
            orig[(ship_id, 'SHIP')]['text2'] == loc[(ship_id, 'SHIP')]['text2'] == '',
            f'{ship_id}$text2 在 RC8 应为空',
        )
    _verify_witnesses('RC9 原版', stk)
    for ship_id in SHROUDED_SHIP_IDS:
        rid: DescId = (ship_id, 'SHIP')
        require(
            normalize(orig[rid]['text2']) == SHROUDED_ENTITY_EN
            and normalize(loc[rid]['text2']) == SHROUDED_ENTITY_ZH
            and normalize(stk[rid]['text2']) == SHROUDED_ENTITY_EN,
            f'Shrouded 见证行 ({ship_id}, SHIP)$text2 在 RC8/RC9 间漂移',
        )


def verify_descriptions_receipts(
    stock_raw: str,
    overlay_raw: str,
    receipts: set[Key],
) -> None:
    """Verify every normalized cell diff in descriptions.csv matches receipts."""
    stock_table = list(csv.reader(io.StringIO(stock_raw, newline='')))
    overlay_table = list(csv.reader(io.StringIO(overlay_raw, newline='')))
    require(
        [len(row) for row in stock_table] == [len(row) for row in overlay_table],
        f'{DESCRIPTIONS}: CSV 行列版式与 RC9 原版不一致',
    )

    stock_sites = csv_sites(stock_raw, DESCRIPTIONS, DESC_MAP_ITEM)
    overlay_sites = csv_sites(overlay_raw, DESCRIPTIONS, DESC_MAP_ITEM)
    require(
        stock_sites.keys() == overlay_sites.keys(),
        f'{DESCRIPTIONS}: 活跃主键与列集合偏离 RC9 原版',
    )

    changed: set[Key] = {
        ('csv', DESCRIPTIONS, key_str)
        for key_str, stock_site in stock_sites.items()
        if normalize(stock_site.value) != normalize(overlay_sites[key_str].value)
    }
    expected: set[Key] = {key for key in receipts if key[1] == DESCRIPTIONS}
    require(
        changed == expected,
        f'{DESCRIPTIONS} 差分与回执不符，缺回执 {sorted(changed - expected)[:3]}，'
        f'缺写入 {sorted(expected - changed)[:3]}',
    )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock: Mapping[DescId, Mapping[str, str]],
    overlay: Mapping[DescId, Mapping[str, str]],
    receipts: set[Key],
    *,
    stock_raw: str | None = None,
    overlay_raw: str | None = None,
) -> None:
    """Audit hook for the 15 RC9 descriptions.csv same-source extensions."""
    stk = _ensure_desc_table('RC9 原版', stock)
    ovl = _ensure_desc_table('隔离层', overlay)
    require(list(stk) == list(ovl), f'{DESCRIPTIONS}: 活跃行 ID、类型或顺序发生变化')

    if stock_raw is not None and overlay_raw is not None:
        verify_descriptions_receipts(stock_raw, overlay_raw, receipts)

    present = receipts.intersection(TARGET_KEYS)
    require(
        len(present) in (0, len(TARGET_KEYS)),
        'descriptions.csv 15 条扩展目标回执必须同时存在或同时缺席',
    )
    for src_key, tgt_keys in DESCRIPTION_EXTENDED.items():
        group_present = receipts.intersection(tgt_keys)
        require(
            len(group_present) in (0, len(tgt_keys)),
            f'{src_key[2]} 的扩展目标回执不完整：{len(group_present)}/{len(tgt_keys)}',
        )

    ordered_keys = list(inventory)
    for spec in SPECS:
        entry = inventory.get(spec.source_key)
        require(entry is not None, f'盘点缺少源键：{spec.source_key}')
        assert entry is not None
        require(
            ordered_keys[spec.inventory_index] == spec.source_key,
            f'盘点索引 #{spec.inventory_index} 与源键 {spec.source_key_str} 不匹配',
        )
        require(
            entry.status == spec.inventory_status
            and normalize(entry.source) == spec.source
            and normalize(entry.translation) == spec.translation
            and normalize(entry.target or '') == spec.source,
            f'{spec.source_key_str}: 盘点记录与原文/旧译不符',
        )
        require(
            spec.target_key not in inventory,
            f'{spec.target_key_str} 不得出现在 RC8 旧版盘点中',
        )
        require(
            spec.source_key in receipts,
            f'源键 {spec.source_key_str} 缺少既有写入回执',
        )

    for label, rows in (('RC9 原版', stk), ('隔离层', ovl)):
        _verify_witnesses(label, rows)

    for spec in SPECS:
        src_id, tgt_id, field = spec.source_row_id, spec.target_row_id, spec.field
        require(
            normalize(stk[src_id][field]) == spec.source
            and normalize(ovl[src_id][field]) == spec.translation,
            f'{spec.source_key_str} 原版或隔离层源译文漂移',
        )
        require(
            normalize(stk[tgt_id][field]) == spec.source,
            f'{spec.target_key_str} 原版文本与见证不符',
        )
        expected_val = spec.translation if spec.target_key in receipts else spec.source
        require(
            normalize(ovl[tgt_id][field]) == expected_val,
            f'{spec.target_key_str} 隔离层文本与回执状态不符',
        )

    target_fields_by_row: dict[DescId, set[str]] = {}
    for spec in SPECS:
        target_fields_by_row.setdefault(spec.target_row_id, set()).add(spec.field)
    for row_id, allowed in target_fields_by_row.items():
        s_row, o_row = stk[row_id], ovl[row_id]
        require(s_row.keys() == o_row.keys(), f'{row_id} 列集合发生漂移')
        for col in s_row:
            if col in allowed:
                continue
            col_key: Key = (
                'csv',
                DESCRIPTIONS,
                f'descriptions.csv#{row_id}${col}',
            )
            if col_key in receipts:
                require(
                    normalize(o_row[col]) != normalize(s_row[col]),
                    f'{row_id}${col} 持有回执但隔离层未写入译文',
                )
            else:
                require(
                    o_row[col] == s_row[col],
                    f'{row_id}${col} 非目标字段未持回执却发生变化',
                )


def verify_audit_layer(
    inventory: Mapping[Key, Candidate],
    *,
    layer_dir: Path,
    stock_core_dir: Path,
    receipts: set[Key],
) -> None:
    """One-call audit hook for audit_rc9_data_dispositions using core & layer paths."""
    stock_raw = read_descriptions_file(stock_core_dir / DESCRIPTIONS, strict_utf8=True)
    overlay_raw = read_descriptions_file(
        layer_dir / 'overlay' / DESCRIPTIONS, strict_utf8=True
    )
    verify_overlay(
        inventory,
        description_rows(stock_raw),
        description_rows(overlay_raw),
        receipts,
        stock_raw=stock_raw,
        overlay_raw=overlay_raw,
    )
