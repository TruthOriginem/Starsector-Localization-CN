"""Byte- and comment-preserving point patcher for the 18 approved skill/skin fields."""

from __future__ import annotations

import warnings
from typing import Any

from para_tranz.json_loader.alexson.parser import AlexsonParser
from para_tranz.json_loader.alexson.syntax_tree import Object
from para_tranz.json_loader.json_file import _ALEXSON_CONFIG
from para_tranz.temporary_scripts.migrate_data_batch import (
    Site,
    json_sites,
    normalize,
    splice,
)
from para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.manifest import (
    SkillSkinTarget,
)
from para_tranz.utils.mapping import JsonMapItem


def parse_alexson_strict(text: str, rel_path: str) -> dict[str, Any]:
    """Parse an Alexson file treating any parser warning as an error."""
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        root = AlexsonParser(normalize(text), _ALEXSON_CONFIG).parse()
    obj = root.get_primary_obj()
    if not isinstance(obj, Object):
        raise ValueError(f'{rel_path}: Alexson 根节点为空')
    parsed = obj.to_dict()
    if not isinstance(parsed, dict):
        raise ValueError(f'{rel_path}: Alexson 根节点不是对象')
    return parsed


def locate_field_sites(
    text: str, rel_path: str, field_names: list[str]
) -> dict[str, Site]:
    """Locate exact character spans for top-level string fields in raw text."""
    item = JsonMapItem('json', rel_path, [f'$.{name}' for name in field_names])
    return json_sites(text, rel_path, item)


def patch_file_text(
    *,
    base_text: str,
    loc_text: str,
    orig_text: str,
    stock_text: str,
    rel_path: str,
    targets: list[SkillSkinTarget],
) -> tuple[str, list[dict[str, Any]], bool]:
    """Point-patch approved fields on ``base_text`` preserving comments and bytes.

    Returns ``(patched_text, write_records, changed)``.
    """
    if not targets:
        raise ValueError(f'{rel_path}: 未提供目标字段')
    if any(t.disposition != 'approved_write' or not t.candidate_value for t in targets):
        raise ValueError(f'{rel_path}: 包含未批准试写的条目')

    # Strictly parse all four versions before touching anything.
    parse_alexson_strict(orig_text, f'original/{rel_path}')
    parse_alexson_strict(loc_text, f'localization/{rel_path}')
    parse_alexson_strict(stock_text, f'stock/{rel_path}')
    parse_alexson_strict(base_text, f'base/{rel_path}')

    fields = [t.field_name for t in targets]
    orig_sites = locate_field_sites(orig_text, rel_path, fields)
    loc_sites = locate_field_sites(loc_text, rel_path, fields)
    stock_sites = locate_field_sites(stock_text, rel_path, fields)
    base_sites = locate_field_sites(base_text, rel_path, fields)

    edits: list[tuple[Site, str]] = []
    records: list[dict[str, Any]] = []
    already_applied_count = 0

    for target in targets:
        key = target.key
        for label, site_map in (
            ('original', orig_sites),
            ('localization', loc_sites),
            ('stock', stock_sites),
            ('base', base_sites),
        ):
            if key not in site_map:
                raise ValueError(f'{rel_path}: 在 {label} 中未定位到 {key}')

        orig_site = orig_sites[key]
        loc_site = loc_sites[key]
        stock_site = stock_sites[key]
        base_site = base_sites[key]

        if normalize(orig_site.value) != normalize(target.rc8_original):
            raise ValueError(
                f'{key}: RC8 原文不符 {orig_site.value!r} != {target.rc8_original!r}'
            )
        if normalize(stock_site.value) != normalize(target.rc9_stock):
            raise ValueError(
                f'{key}: RC9 stock 不符 {stock_site.value!r} != {target.rc9_stock!r}'
            )
        if normalize(loc_site.value) != normalize(target.rc8_localization):
            raise ValueError(
                f'{key}: RC8 译文不符 {loc_site.value!r} != {target.rc8_localization!r}'
            )
        if normalize(loc_site.value) != normalize(target.candidate_value or ''):
            raise ValueError(
                f'{key}: 裁定译文与 RC8 译文不一致 '
                f'{target.candidate_value!r} != {loc_site.value!r}'
            )

        if normalize(base_site.value) == normalize(target.candidate_value or ''):
            already_applied_count += 1
            continue

        if normalize(base_site.value) != normalize(target.rc9_stock):
            raise ValueError(
                f'{key}: 基线当前值既非 RC9 stock 也非裁定译文: {base_site.value!r}'
            )

        loc_lexeme = loc_text[loc_site.start : loc_site.end]
        edits.append((base_site, loc_lexeme))
        records.append(
            {
                'key': key,
                'rel_path': rel_path,
                'json_path': target.json_path,
                'before': base_site.value,
                'after': loc_site.value,
                'before_lexeme': base_text[base_site.start : base_site.end],
                'after_lexeme': loc_lexeme,
            }
        )

    if already_applied_count == len(targets) and not edits:
        return base_text, [], False
    if already_applied_count > 0:
        raise ValueError(f'{rel_path}: 检测到部分字段已写入的混合状态')

    patched = splice(base_text, edits)
    parse_alexson_strict(patched, f'patched/{rel_path}')
    return patched, records, True


def reverse_patch_file_text(
    *,
    patched_text: str,
    stock_text: str,
    rel_path: str,
    targets: list[SkillSkinTarget],
) -> str:
    """Restore patched fields back to exact RC9 stock lexemes."""
    fields = [t.field_name for t in targets]
    patched_sites = locate_field_sites(patched_text, rel_path, fields)
    stock_sites = locate_field_sites(stock_text, rel_path, fields)
    edits: list[tuple[Site, str]] = []
    for target in targets:
        key = target.key
        p_site = patched_sites.get(key)
        s_site = stock_sites.get(key)
        if p_site is None or s_site is None:
            raise ValueError(f'{key}: 逆向还原定位失败')
        if normalize(p_site.value) != normalize(target.candidate_value or ''):
            raise ValueError(f'{key}: 待还原值与裁定译文不符 {p_site.value!r}')
        edits.append((p_site, stock_text[s_site.start : s_site.end]))
    restored = splice(patched_text, edits)
    parse_alexson_strict(restored, f'restored/{rel_path}')
    return restored
