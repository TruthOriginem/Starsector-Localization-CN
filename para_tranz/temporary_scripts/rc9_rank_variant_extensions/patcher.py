"""Byte-preserving, idempotent, and reversible Alexson field patchers."""

from __future__ import annotations

import json
from collections.abc import Sequence

from para_tranz.temporary_scripts.migrate_data_batch import Site, splice

from .guards import (
    ExtensionSpec,
    Key,
    locate_json_sites,
    parse_alexson,
    require,
    walk_leaves,
)


def _json_string_literal(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def apply_json_specs(
    current_text: str,
    stock_text: str,
    rel_path: str,
    specs: Sequence[ExtensionSpec],
) -> tuple[str, list[Key], list[Key]]:
    """Idempotently apply translation specs to an Alexson/JSON file text."""
    cur_sites = locate_json_sites(current_text, rel_path)
    stock_sites = locate_json_sites(stock_text, rel_path)
    before_leaves = walk_leaves(parse_alexson(current_text, f'before/{rel_path}'))

    edits: list[tuple[Site, str]] = []
    edited: list[Key] = []
    already: list[Key] = []
    expected_changed_leaves: set[tuple[str | int, ...]] = set()

    for spec in specs:
        require(
            spec.target_path == rel_path,
            f'路径不匹配：{spec.target_path} != {rel_path}',
        )
        stock_site = stock_sites.get(spec.target_key_str)
        cur_site = cur_sites.get(spec.target_key_str)
        require(
            stock_site is not None and stock_site.value == spec.source,
            f'{spec.target_key_str}: 原版字段值与预期不符',
        )
        require(cur_site is not None, f'{spec.target_key_str}: 当前文件缺少目标定位')
        assert cur_site is not None

        if cur_site.value == spec.translation:
            already.append(spec.target_key)
        else:
            require(
                cur_site.value == spec.source,
                f'{spec.target_key_str}: 目标当前值既非原值也非目标译文：'
                f'{cur_site.value!r}',
            )
            edits.append((cur_site, _json_string_literal(spec.translation)))
            edited.append(spec.target_key)
            expected_changed_leaves.add(spec.target_json_leaf)

    if not edits:
        return current_text, edited, already

    patched = splice(current_text, edits)
    after_leaves = walk_leaves(parse_alexson(patched, f'after/{rel_path}'))
    require(
        before_leaves.keys() == after_leaves.keys(),
        f'{rel_path}: 写入后 JSON 键结构发生变化',
    )
    actual_changed = {
        segs for segs in before_leaves if before_leaves[segs] != after_leaves[segs]
    }
    require(
        actual_changed == expected_changed_leaves,
        f'{rel_path}: 写入后变更键集偏离预期：'
        f'{actual_changed ^ expected_changed_leaves}',
    )
    after_sites = locate_json_sites(patched, rel_path)
    for spec in specs:
        require(
            after_sites.get(spec.target_key_str) is not None
            and after_sites[spec.target_key_str].value == spec.translation,
            f'{spec.target_key_str}: 写入后回读失败',
        )
    return patched, edited, already


def reverse_json_specs(
    current_text: str,
    stock_text: str,
    rel_path: str,
    specs: Sequence[ExtensionSpec],
) -> tuple[str, list[Key], list[Key]]:
    """Reverse translated targets back to exact stock/base lexemes."""
    cur_sites = locate_json_sites(current_text, rel_path)
    stock_sites = locate_json_sites(stock_text, rel_path)

    edits: list[tuple[Site, str]] = []
    reverted: list[Key] = []
    already: list[Key] = []

    for spec in specs:
        require(
            spec.target_path == rel_path,
            f'路径不匹配：{spec.target_path} != {rel_path}',
        )
        stock_site = stock_sites.get(spec.target_key_str)
        cur_site = cur_sites.get(spec.target_key_str)
        require(
            stock_site is not None and stock_site.value == spec.source,
            f'{spec.target_key_str}: 原版字段值与预期不符',
        )
        require(cur_site is not None, f'{spec.target_key_str}: 当前文件缺少目标定位')
        assert stock_site is not None and cur_site is not None

        if cur_site.value == spec.source:
            already.append(spec.target_key)
        else:
            require(
                cur_site.value == spec.translation,
                f'{spec.target_key_str}: 逆向前目标值与译文不符：{cur_site.value!r}',
            )
            edits.append((cur_site, stock_text[stock_site.start : stock_site.end]))
            reverted.append(spec.target_key)

    if not edits:
        return current_text, reverted, already

    restored = splice(current_text, edits)
    parse_alexson(restored, f'restored/{rel_path}')
    return restored, reverted, already
