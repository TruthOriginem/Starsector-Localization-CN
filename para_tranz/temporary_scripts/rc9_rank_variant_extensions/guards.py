"""Guards and cross-loader/cross-file source-target specs for RC9 extensions."""

from __future__ import annotations

import warnings
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from para_tranz.json_loader.alexson.parser import AlexsonParser
from para_tranz.json_loader.json_file import _ALEXSON_CONFIG
from para_tranz.temporary_scripts.migrate_data_batch import (
    Candidate,
    ReviewRequired,
    Site,
    csv_sites,
    json_sites,
    normalize,
)
from para_tranz.utils.mapping import PARA_TRANZ_MAP, CsvMapItem, JsonMapItem

Key = tuple[str, str, str]
GroupKind = Literal['default_ranks', 'variant_display_name']
LoaderKind = Literal['json', 'csv']

DEFAULT_RANKS_PATH = 'data/world/factions/default_ranks.json'
COMMODITIES_PATH = 'data/campaign/commodities.csv'
VARIANT_MAP_PATH = 'data/variants/**/*.variant'
FACTION_DIR = 'data/world/factions'

AURORA_ASSAULT_PATH = 'data/variants/aurora/aurora_Assault.variant'
AURORA_SUPPORT_PATH = 'data/variants/aurora/aurora_Support.variant'
APOGEE_STARTING_PATH = 'data/variants/apogee_Starting.variant'

GRENDEL_ASSAULT_PATH = 'data/variants/grendel_Assault.variant'
GRENDEL_SUPPORT_PATH = 'data/variants/grendel_Support.variant'
HYPERION_STARTING_PATH = 'data/variants/hyperion_Starting.variant'
MUDSKIPPER2_STARTING_PATH = 'data/variants/mudskipper2_Starting.variant'

NEW_VARIANT_PATHS: tuple[str, ...] = (
    GRENDEL_ASSAULT_PATH,
    GRENDEL_SUPPORT_PATH,
    HYPERION_STARTING_PATH,
    MUDSKIPPER2_STARTING_PATH,
)

# 7 new visible export keys in RC9 default_ranks.json that must remain English.
DEFAULT_RANKS_UNTRANSLATED_NEW: dict[str, str] = {
    f'{DEFAULT_RANKS_PATH}$.ranks.artificialIntelligence.name': (
        'Artificial Intelligence'
    ),
    f'{DEFAULT_RANKS_PATH}$.ranks.fugitive.name': 'Fugitive',
    f'{DEFAULT_RANKS_PATH}$.posts.personnelOfficer.name': 'Personnel Officer',
    f'{DEFAULT_RANKS_PATH}$.posts.underworldBoss.name': 'Underworld Boss',
    f'{DEFAULT_RANKS_PATH}$.posts.associate_academician.name': (
        'Associate Academician'
    ),
    f'{DEFAULT_RANKS_PATH}$.posts.assistant_academician.name': (
        'Assistant Academician'
    ),
    f'{DEFAULT_RANKS_PATH}$.posts.exile.name': 'Exile',
}

VARIANT_SOURCE_CONSISTENCY: dict[str, str] = {
    'Assault': '突击',
    'Support': '支援',
    'Custom': '特装',
}

RANK_CRIMINAL_LEAVES: tuple[tuple[str, ...], ...] = (('ranks', 'criminal', 'name'),)
CORE_POST_LEAVES: tuple[tuple[str, ...], ...] = (
    ('posts', 'gammaCore', 'name'),
    ('posts', 'betaCore', 'name'),
    ('posts', 'alphaCore', 'name'),
)


@dataclass(frozen=True)
class ExtensionSpec:
    """One RC9 target slot paired with its verified RC8 source slot."""

    group: GroupKind
    source_loader: LoaderKind
    source_path: str
    source_key_str: str
    inventory_index: int
    inventory_status: str
    target_loader: Literal['json']
    target_path: str
    target_key_str: str
    source: str
    translation: str
    variant_id: str | None = None
    hull_id: str | None = None
    goal_variant: bool | None = None

    @property
    def source_key(self) -> Key:
        return self.source_loader, self.source_path, self.source_key_str

    @property
    def target_key(self) -> Key:
        return self.target_loader, self.target_path, self.target_key_str

    @property
    def target_json_leaf(self) -> tuple[str, ...]:
        _, _, leaf = self.target_key_str.partition('$.')
        require(bool(leaf), f'无效 JSON 目标键：{self.target_key_str}')
        return tuple(leaf.split('.'))


SPECS: tuple[ExtensionSpec, ...] = (
    ExtensionSpec(
        group='default_ranks',
        source_loader='json',
        source_path=DEFAULT_RANKS_PATH,
        source_key_str=f'{DEFAULT_RANKS_PATH}$.posts.criminal.name',
        inventory_index=16760,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=DEFAULT_RANKS_PATH,
        target_key_str=f'{DEFAULT_RANKS_PATH}$.ranks.criminal.name',
        source='Criminal',
        translation='罪犯',
    ),
    ExtensionSpec(
        group='default_ranks',
        source_loader='csv',
        source_path=COMMODITIES_PATH,
        source_key_str='commodities.csv#gamma_core$name',
        inventory_index=48,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=DEFAULT_RANKS_PATH,
        target_key_str=f'{DEFAULT_RANKS_PATH}$.posts.gammaCore.name',
        source='Gamma Core',
        translation='Gamma 核心',
    ),
    ExtensionSpec(
        group='default_ranks',
        source_loader='csv',
        source_path=COMMODITIES_PATH,
        source_key_str='commodities.csv#beta_core$name',
        inventory_index=47,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=DEFAULT_RANKS_PATH,
        target_key_str=f'{DEFAULT_RANKS_PATH}$.posts.betaCore.name',
        source='Beta Core',
        translation='Beta 核心',
    ),
    ExtensionSpec(
        group='default_ranks',
        source_loader='csv',
        source_path=COMMODITIES_PATH,
        source_key_str='commodities.csv#alpha_core$name',
        inventory_index=46,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=DEFAULT_RANKS_PATH,
        target_key_str=f'{DEFAULT_RANKS_PATH}$.posts.alphaCore.name',
        source='Alpha Core',
        translation='Alpha 核心',
    ),
    ExtensionSpec(
        group='variant_display_name',
        source_loader='json',
        source_path=AURORA_ASSAULT_PATH,
        source_key_str=f'{AURORA_ASSAULT_PATH}$.displayName',
        inventory_index=17127,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=GRENDEL_ASSAULT_PATH,
        target_key_str=f'{GRENDEL_ASSAULT_PATH}$.displayName',
        source='Assault',
        translation='突击',
        variant_id='grendel_Assault',
        hull_id='grendel',
        goal_variant=True,
    ),
    ExtensionSpec(
        group='variant_display_name',
        source_loader='json',
        source_path=AURORA_SUPPORT_PATH,
        source_key_str=f'{AURORA_SUPPORT_PATH}$.displayName',
        inventory_index=17131,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=GRENDEL_SUPPORT_PATH,
        target_key_str=f'{GRENDEL_SUPPORT_PATH}$.displayName',
        source='Support',
        translation='支援',
        variant_id='grendel_Support',
        hull_id='grendel',
        goal_variant=True,
    ),
    ExtensionSpec(
        group='variant_display_name',
        source_loader='json',
        source_path=APOGEE_STARTING_PATH,
        source_key_str=f'{APOGEE_STARTING_PATH}$.displayName',
        inventory_index=17121,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=HYPERION_STARTING_PATH,
        target_key_str=f'{HYPERION_STARTING_PATH}$.displayName',
        source='Custom',
        translation='特装',
        variant_id='hyperion_Starting',
        hull_id='hyperion',
    ),
    ExtensionSpec(
        group='variant_display_name',
        source_loader='json',
        source_path=APOGEE_STARTING_PATH,
        source_key_str=f'{APOGEE_STARTING_PATH}$.displayName',
        inventory_index=17121,
        inventory_status='same_key_same_source_candidate',
        target_loader='json',
        target_path=MUDSKIPPER2_STARTING_PATH,
        target_key_str=f'{MUDSKIPPER2_STARTING_PATH}$.displayName',
        source='Custom',
        translation='特装',
        variant_id='mudskipper2_Starting',
        hull_id='mudskipper2',
    ),
)


def _build_extended() -> dict[Key, tuple[Key, ...]]:
    grouped: dict[Key, list[Key]] = defaultdict(list)
    for spec in SPECS:
        grouped[spec.source_key].append(spec.target_key)
    return {source: tuple(targets) for source, targets in grouped.items()}


EXTENDED: dict[Key, tuple[Key, ...]] = _build_extended()
SOURCE_KEYS: tuple[Key, ...] = tuple(EXTENDED.keys())
TARGET_KEYS: tuple[Key, ...] = tuple(spec.target_key for spec in SPECS)


def require(condition: bool, message: str) -> None:
    """Raise ReviewRequired when a guard invariant does not hold."""
    if not condition:
        raise ReviewRequired(message)


def read_utf8_exact(path: Path) -> str:
    """Read UTF-8 bytes without newline translation."""
    return path.read_bytes().decode('utf-8')


def write_utf8_exact(path: Path, text: str) -> None:
    """Write UTF-8 bytes without newline translation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode('utf-8'))


def json_map_item(rel_path: str) -> JsonMapItem:
    """Return the ParaTranz JsonMapItem governing rel_path."""
    if rel_path.startswith('data/variants/') and rel_path.endswith('.variant'):
        lookup = VARIANT_MAP_PATH
    else:
        lookup = rel_path
    for item in PARA_TRANZ_MAP:
        if isinstance(item, JsonMapItem) and item.path == lookup:
            return item
    raise ReviewRequired(f'PARA_TRANZ_MAP 缺少 JSON 映射：{rel_path}')


def csv_map_item(rel_path: str) -> CsvMapItem:
    """Return the ParaTranz CsvMapItem governing rel_path."""
    for item in PARA_TRANZ_MAP:
        if isinstance(item, CsvMapItem) and item.path == rel_path:
            return item
    raise ReviewRequired(f'PARA_TRANZ_MAP 缺少 CSV 映射：{rel_path}')


def parse_alexson(text: str, label: str) -> Any:
    """Parse Alexson text with warnings escalated to errors."""
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        try:
            return (
                AlexsonParser(normalize(text), _ALEXSON_CONFIG)
                .parse()
                .to_dict_or_array()
            )
        except Exception as exc:  # noqa: BLE001
            raise ReviewRequired(f'{label}: Alexson 解析失败：{exc}') from exc


def walk_leaves(
    node: Any, segs: tuple[str | int, ...] = ()
) -> dict[tuple[str | int, ...], Any]:
    """Flatten a parsed JSON/Alexson tree into leaf-path -> scalar value."""
    leaves: dict[tuple[str | int, ...], Any] = {}
    if isinstance(node, dict):
        if not node:
            leaves[segs] = {}
        for k, v in node.items():
            leaves.update(walk_leaves(v, (*segs, k)))
    elif isinstance(node, list):
        if not node:
            leaves[segs] = []
        for idx, elem in enumerate(node):
            leaves.update(walk_leaves(elem, (*segs, idx)))
    else:
        leaves[segs] = node
    return leaves


def locate_json_sites(text: str, rel_path: str) -> dict[str, Site]:
    """Locate mapped JSON string sites for rel_path using json_sites."""
    return json_sites(text, rel_path, json_map_item(rel_path))


def locate_csv_sites(text: str, rel_path: str) -> dict[str, Site]:
    """Locate mapped CSV field sites for rel_path using csv_sites."""
    return csv_sites(text, rel_path, csv_map_item(rel_path))


def _read_source_values(root: Path) -> dict[Key, str]:
    values: dict[Key, str] = {}
    ranks_text = read_utf8_exact(root / DEFAULT_RANKS_PATH)
    ranks_sites = locate_json_sites(ranks_text, DEFAULT_RANKS_PATH)
    comm_text = (
        (root / COMMODITIES_PATH).read_bytes().decode('utf-8', 'surrogateescape')
    )
    comm_sites = locate_csv_sites(comm_text, COMMODITIES_PATH)

    for spec in SPECS:
        if spec.source_loader == 'csv':
            require(
                spec.source_key_str in comm_sites,
                f'{root}: 缺少 CSV 源键 {spec.source_key_str}',
            )
            values[spec.source_key] = comm_sites[spec.source_key_str].value
        elif spec.source_path == DEFAULT_RANKS_PATH:
            require(
                spec.source_key_str in ranks_sites,
                f'{root}: 缺少 default_ranks 源键 {spec.source_key_str}',
            )
            values[spec.source_key] = ranks_sites[spec.source_key_str].value
        else:
            var_path = root / spec.source_path
            require(
                var_path.is_file(), f'{root}: 缺少源 variant 文件 {spec.source_path}'
            )
            var_sites = locate_json_sites(read_utf8_exact(var_path), spec.source_path)
            require(
                spec.source_key_str in var_sites,
                f'{root}: 缺少源 variant 键 {spec.source_key_str}',
            )
            values[spec.source_key] = var_sites[spec.source_key_str].value
    return values


def _verify_variant_consistency(
    stock_or_orig_root: Path,
    loc_or_overlay_root: Path,
    *,
    label: str,
    require_all_variants: bool,
) -> None:
    """Confirm every translated Assault/Support/Custom variant matches canonical zh."""
    var_dir = loc_or_overlay_root / 'data/variants'
    require(var_dir.is_dir(), f'{label}: 缺少 data/variants 目录')
    counts: dict[str, int] = defaultdict(int)
    for loc_file in sorted(var_dir.rglob('*.variant')):
        rel = loc_file.relative_to(loc_or_overlay_root).as_posix()
        orig_file = stock_or_orig_root / rel
        if not orig_file.is_file():
            if require_all_variants:
                raise ReviewRequired(f'{label}: 存在原版缺失的 variant：{rel}')
            continue
        orig_sites = locate_json_sites(read_utf8_exact(orig_file), rel)
        loc_sites = locate_json_sites(read_utf8_exact(loc_file), rel)
        key = f'{rel}$.displayName'
        if key not in orig_sites or key not in loc_sites:
            continue
        src_val = orig_sites[key].value
        if src_val in VARIANT_SOURCE_CONSISTENCY:
            expected_zh = VARIANT_SOURCE_CONSISTENCY[src_val]
            require(
                loc_sites[key].value == expected_zh,
                f'{label}: {rel} displayName "{src_val}" 译文不一致：'
                f'{loc_sites[key].value!r} != {expected_zh!r}',
            )
            counts[src_val] += 1
    for src_val in VARIANT_SOURCE_CONSISTENCY:
        require(
            counts[src_val] > 0,
            f'{label}: 未找到任何 "{src_val}" 舰船装配见证',
        )


def _verify_no_faction_overrides(root: Path, *, label: str) -> None:
    """Ensure no .faction file overrides criminal rank or AI core posts."""
    factions_dir = root / FACTION_DIR
    require(factions_dir.is_dir(), f'{label}: 缺少 {FACTION_DIR}')
    for fpath in sorted(factions_dir.glob('*.faction')):
        parsed = parse_alexson(read_utf8_exact(fpath), f'{label}/{fpath.name}')
        require(isinstance(parsed, dict), f'{label}/{fpath.name}: 顶层必须为对象')
        ranks_section = parsed.get('ranks')
        if isinstance(ranks_section, dict):
            sub_ranks = ranks_section.get('ranks')
            if isinstance(sub_ranks, dict):
                require(
                    'criminal' not in sub_ranks,
                    f'{label}/{fpath.name}: 意外覆写 ranks.criminal',
                )
            sub_posts = ranks_section.get('posts')
            if isinstance(sub_posts, dict):
                for post_id in ('gammaCore', 'betaCore', 'alphaCore'):
                    require(
                        post_id not in sub_posts,
                        f'{label}/{fpath.name}: 意外覆写 posts.{post_id}',
                    )


def verify_legacy_sources(orig_root: Path, loc_root: Path, stock_root: Path) -> None:
    """Verify RC8 original/localization sources, RC9 stock targets, and absence."""
    orig_vals = _read_source_values(orig_root)
    loc_vals = _read_source_values(loc_root)
    stock_vals = _read_source_values(stock_root)

    for spec in SPECS:
        require(
            orig_vals[spec.source_key] == spec.source
            and stock_vals[spec.source_key] == spec.source
            and loc_vals[spec.source_key] == spec.translation,
            f'源键 {spec.source_key_str} 在 RC8/RC9/旧译之间不匹配',
        )

    # Confirm targets did NOT exist in RC8 original or localization.
    for label, root in (('RC8 原文', orig_root), ('RC8 旧译', loc_root)):
        ranks_sites = locate_json_sites(
            read_utf8_exact(root / DEFAULT_RANKS_PATH), DEFAULT_RANKS_PATH
        )
        for spec in SPECS:
            if spec.group == 'default_ranks':
                require(
                    spec.target_key_str not in ranks_sites,
                    f'{label}: 不应预先包含新增键 {spec.target_key_str}',
                )
            else:
                require(
                    not (root / spec.target_path).exists(),
                    f'{label}: 不应预先包含新增文件 {spec.target_path}',
                )

    # Confirm targets exist in RC9 stock with expected English values & structure.
    stock_ranks_text = read_utf8_exact(stock_root / DEFAULT_RANKS_PATH)
    stock_ranks_sites = locate_json_sites(stock_ranks_text, DEFAULT_RANKS_PATH)
    for key_str, expected_en in DEFAULT_RANKS_UNTRANSLATED_NEW.items():
        require(
            key_str in stock_ranks_sites
            and stock_ranks_sites[key_str].value == expected_en,
            f'RC9 原版 default_ranks 新增未译键漂移：{key_str}',
        )

    for spec in SPECS:
        if spec.group == 'default_ranks':
            require(
                spec.target_key_str in stock_ranks_sites
                and stock_ranks_sites[spec.target_key_str].value == spec.source,
                f'RC9 原版缺少或漂移：{spec.target_key_str}',
            )
        else:
            var_path = stock_root / spec.target_path
            require(
                var_path.is_file(), f'RC9 原版缺少 variant 文件：{spec.target_path}'
            )
            var_text = read_utf8_exact(var_path)
            var_sites = locate_json_sites(var_text, spec.target_path)
            require(
                spec.target_key_str in var_sites
                and var_sites[spec.target_key_str].value == spec.source,
                f'RC9 原版 {spec.target_key_str} 原文不符',
            )
            parsed = parse_alexson(var_text, f'stock/{spec.target_path}')
            require(isinstance(parsed, dict), f'stock/{spec.target_path} 非 JSON 对象')
            require(
                parsed.get('variantId') == spec.variant_id
                and parsed.get('hullId') == spec.hull_id
                and parsed.get('displayName') == spec.source,
                f'stock/{spec.target_path} 结构字段与预期不符',
            )
            if spec.goal_variant is not None:
                require(
                    parsed.get('goalVariant') is spec.goal_variant,
                    f'stock/{spec.target_path} goalVariant 偏离预期',
                )

    _verify_no_faction_overrides(stock_root, label='RC9 原版')
    _verify_variant_consistency(
        orig_root, loc_root, label='RC8 旧译', require_all_variants=False
    )


def verify_overlay(
    inventory: Mapping[Key, Candidate],
    stock_root: Path,
    overlay_root: Path,
    receipts: set[Key],
    *,
    base_overlay_root: Path | None = None,
) -> None:
    """Audit hook for the 4 default_ranks keys and 4 variant displayNames."""
    present = receipts.intersection(TARGET_KEYS)
    require(
        len(present) in (0, len(TARGET_KEYS)),
        'default_ranks 4 格与 4 个 variant 目标回执必须同时存在或同时缺席',
    )
    has_targets = len(present) == len(TARGET_KEYS)

    # 1. Inventory and source receipt verification (cross-loader & cross-file).
    ordered_keys = list(inventory)
    for spec in SPECS:
        entry = inventory.get(spec.source_key)
        require(entry is not None, f'盘点缺少源键：{spec.source_key}')
        assert entry is not None
        require(
            ordered_keys[spec.inventory_index] == spec.source_key,
            f'盘点索引 #{spec.inventory_index} 与源键 {spec.source_key} 不匹配',
        )
        require(
            entry.status == spec.inventory_status
            and normalize(entry.source) == spec.source
            and normalize(entry.translation) == spec.translation
            and normalize(entry.target or '') == spec.source,
            f'{spec.source_key}: 盘点记录与源值/旧译不符',
        )
        require(
            spec.target_key not in inventory,
            f'{spec.target_key} 不得出现在 RC8 盘点中',
        )
        require(
            spec.source_key in receipts,
            f'源键 {spec.source_key} 缺少既有写入回执',
        )

    # 2. Source slots in overlay_root must still carry verified translations.
    overlay_sources = _read_source_values(overlay_root)
    for spec in SPECS:
        require(
            overlay_sources[spec.source_key] == spec.translation,
            f'覆盖层源键 {spec.source_key} 译文漂移：'
            f'{overlay_sources[spec.source_key]!r}',
        )

    # 3. default_ranks.json full-leaf & receipt-consistency verification.
    stock_ranks_text = read_utf8_exact(stock_root / DEFAULT_RANKS_PATH)
    overlay_ranks_text = read_utf8_exact(overlay_root / DEFAULT_RANKS_PATH)
    stock_ranks_tree = parse_alexson(stock_ranks_text, f'stock/{DEFAULT_RANKS_PATH}')
    overlay_ranks_tree = parse_alexson(
        overlay_ranks_text, f'overlay/{DEFAULT_RANKS_PATH}'
    )
    stock_leaves = walk_leaves(stock_ranks_tree)
    overlay_leaves = walk_leaves(overlay_ranks_tree)
    require(
        stock_leaves.keys() == overlay_leaves.keys(),
        f'{DEFAULT_RANKS_PATH} 键结构相对 RC9 原版发生增删或位移',
    )
    changed_leaf_keys = {
        f'{DEFAULT_RANKS_PATH}$.{".".join(map(str, segs))}'
        for segs in stock_leaves
        if stock_leaves[segs] != overlay_leaves[segs]
    }
    expected_ranks_receipts = {
        key_str for _, path, key_str in receipts if path == DEFAULT_RANKS_PATH
    }
    require(
        changed_leaf_keys == expected_ranks_receipts,
        f'{DEFAULT_RANKS_PATH} 改动键与回执不符：'
        f'缺回执 {sorted(changed_leaf_keys - expected_ranks_receipts)}，'
        f'缺写入 {sorted(expected_ranks_receipts - changed_leaf_keys)}',
    )

    overlay_ranks_sites = locate_json_sites(overlay_ranks_text, DEFAULT_RANKS_PATH)
    for key_str, expected_en in DEFAULT_RANKS_UNTRANSLATED_NEW.items():
        require(
            overlay_ranks_sites.get(key_str) is not None
            and overlay_ranks_sites[key_str].value == expected_en,
            f'{DEFAULT_RANKS_PATH} 待译新增键 {key_str} 不得被修改',
        )

    for spec in SPECS:
        if spec.group != 'default_ranks':
            continue
        expected_val = spec.translation if has_targets else spec.source
        site = overlay_ranks_sites.get(spec.target_key_str)
        require(
            site is not None and site.value == expected_val,
            f'{spec.target_key_str} 覆盖层内容与回执状态不符',
        )

    # 4. 4 new .variant files: absent before replay, single-field translated after.
    for spec in SPECS:
        if spec.group != 'variant_display_name':
            continue
        overlay_var = overlay_root / spec.target_path
        if not has_targets:
            require(
                not overlay_var.exists(),
                f'未写入回执前不得在覆盖层存在 {spec.target_path}',
            )
            continue
        require(overlay_var.is_file(), f'写入回执后缺少新增覆盖文件 {spec.target_path}')
        stock_var_text = read_utf8_exact(stock_root / spec.target_path)
        overlay_var_text = read_utf8_exact(overlay_var)
        stock_var_leaves = walk_leaves(
            parse_alexson(stock_var_text, f'stock/{spec.target_path}')
        )
        overlay_var_leaves = walk_leaves(
            parse_alexson(overlay_var_text, f'overlay/{spec.target_path}')
        )
        require(
            stock_var_leaves.keys() == overlay_var_leaves.keys(),
            f'{spec.target_path} JSON 结构相对原版发生变化',
        )
        diff_leaves = {
            segs
            for segs in stock_var_leaves
            if stock_var_leaves[segs] != overlay_var_leaves[segs]
        }
        require(
            diff_leaves == {('displayName',)},
            f'{spec.target_path} 仅允许改动 displayName，实际：{sorted(diff_leaves)}',
        )
        var_sites = locate_json_sites(overlay_var_text, spec.target_path)
        site = var_sites.get(spec.target_key_str)
        require(
            site is not None and site.value == spec.translation,
            f'{spec.target_key_str} 回读译文不符：{site}',
        )

    _verify_no_faction_overrides(overlay_root, label='覆盖层')
    _verify_variant_consistency(
        stock_root, overlay_root, label='覆盖层', require_all_variants=True
    )

    if base_overlay_root is not None:
        base_files = {
            p.relative_to(base_overlay_root).as_posix(): p
            for p in base_overlay_root.rglob('*')
            if p.is_file()
        }
        after_files = {
            p.relative_to(overlay_root).as_posix(): p
            for p in overlay_root.rglob('*')
            if p.is_file()
        }
        added_files = set(after_files) - set(base_files)
        removed_files = set(base_files) - set(after_files)
        expected_added = set(NEW_VARIANT_PATHS) if has_targets else set()
        require(
            not removed_files and added_files == expected_added,
            f'覆盖层新增/删除文件集合偏离预期：added={sorted(added_files)}, '
            f'removed={sorted(removed_files)}',
        )
        changed_existing = {
            rel
            for rel in base_files
            if base_files[rel].read_bytes() != after_files[rel].read_bytes()
        }
        expected_changed = {DEFAULT_RANKS_PATH} if has_targets else set()
        require(
            changed_existing == expected_changed,
            f'覆盖层既有文件字节改动偏离预期：{sorted(changed_existing)}',
        )
