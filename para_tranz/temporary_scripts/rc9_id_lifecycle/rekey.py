"""Rehearse RC9 key changes in isolation; this does not inherit platform state."""

import json
from collections import defaultdict
from pathlib import Path

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.temporary_scripts.audit_rc9_jar_transition import BINDINGS, JARS, V3
from para_tranz.temporary_scripts.legacy_v3_snapshot import (
    _read_manifest,
    _read_review_groups,
    _unique_members,
    export_snapshot,
    import_snapshot,
)

from .transfer import _jar


def _tsv_keys(source: Path, target: Path, aliases: dict[str, str], column: int) -> None:
    lines = source.read_bytes().splitlines(keepends=True)
    result = []
    for line in lines:
        cells = line.split(b'\t')
        key = cells[column].rstrip(b'\r\n').decode('utf-8')
        replacement = aliases.get(key)
        if replacement is not None:
            cells[column] = (
                replacement.encode('utf-8') + cells[column][len(key.encode('utf-8')) :]
            )
        result.append(b'\t'.join(cells))
    target.write_bytes(b''.join(result))


def replay(formal: Path, jar: str, aliases: dict[str, str], work: Path) -> dict:
    """Compare a rekeyed simulation with verified writes, without changing inputs."""
    if jar not in JARS:
        raise ValueError(f'Unknown Jar: {jar}')
    if not work.is_dir() or any(work.iterdir()):
        raise ValueError('work must be an existing empty directory')
    work_path = work.resolve()
    if any(
        work_path == p.resolve() or work_path in p.resolve().parents
        for p in (formal, V3)
    ):
        raise ValueError('work cannot contain input directories')
    if any(
        p.resolve() == work_path or p.resolve() in work_path.parents
        for p in (formal, V3)
    ):
        raise ValueError('work cannot be inside input directories')

    name = f'{jar}.tsv'
    stable, bindings = V3 / 'stable' / name, BINDINGS / name
    groups = V3 / 'review_groups' / name
    percent = BINDINGS / f'{jar}.literal-percent.tsv' if jar == JARS[0] else None
    baseline = work / 'baseline.tsv'
    merge_manifest(stable, bindings, baseline)
    if baseline.read_bytes() != (formal / name).read_bytes():
        raise ValueError('formal manifest differs from merged inputs')
    sites = _read_manifest(baseline)
    temporary = {k for k in sites if k.startswith(jar + '#900')}
    if not temporary or aliases.keys() != temporary:
        raise ValueError('temporary keys must be replaced exactly once')
    for new in aliases.values():
        if _jar(new) != jar:
            raise ValueError(f'invalid target key: {new}')
    if (
        len(set(aliases.values())) != len(aliases)
        or set(aliases.values()) & sites.keys()
    ):
        raise ValueError('target keys conflict with existing keys or each other')

    review = _read_review_groups(groups, sites)
    if review != _read_review_groups(formal / f'{jar}.groups.tsv', sites):
        raise ValueError('review group membership drift')
    group_members = sum(
        key in aliases for members in review.values() for key in members
    )
    new_stable, new_bindings = work / 'stable.tsv', work / 'bindings.tsv'
    new_groups, new_manifest = work / 'groups.tsv', work / 'manifest.tsv'
    _tsv_keys(stable, new_stable, aliases, 0)
    _tsv_keys(bindings, new_bindings, aliases, 0)
    _tsv_keys(groups, new_groups, aliases, 1)
    new_percent = None
    if percent is not None:
        new_percent = work / 'literal-percent.tsv'
        _tsv_keys(percent, new_percent, aliases, 0)
    merge_manifest(new_stable, new_bindings, new_manifest)
    expected_groups = {
        name: [aliases.get(key, key) for key in keys] for name, keys in review.items()
    }
    if _read_review_groups(new_groups, _read_manifest(new_manifest)) != expected_groups:
        raise ValueError('review group rekey drift')
    restored_manifest = work / 'restored-manifest.tsv'
    reverse = {new: old for old, new in aliases.items()}
    _tsv_keys(new_manifest, restored_manifest, reverse, 0)
    if restored_manifest.read_bytes() != baseline.read_bytes():
        raise ValueError('rekeyed manifest changed non-key data')

    preview = json.loads(
        (formal / f'{jar}.guard-pass-preview.json').read_text(encoding='utf-8'),
        object_pairs_hook=_unique_members,
    )
    if not isinstance(preview, list):
        raise ValueError('preview must be an array')
    for row in preview:
        if not isinstance(row, dict) or not isinstance(row.get('key'), str):
            raise ValueError('invalid preview entry')
        row['key'] = aliases.get(row['key'], row['key'])
    new_preview = work / 'preview.json'
    new_preview.write_text(json.dumps(preview, ensure_ascii=False), encoding='utf-8')
    writes = work / 'writes.tsv'
    count = import_snapshot(
        new_manifest,
        new_preview,
        writes,
        literal_percent_sites=new_percent,
        review_groups=new_groups,
    )
    restored = work / 'restored-writes.tsv'
    _tsv_keys(writes, restored, reverse, 0)
    if restored.read_bytes() != (formal / 'writes' / f'{jar}.writes.tsv').read_bytes():
        raise ValueError('restored writes differ from formal preview writes')
    draft = work / 'draft.json'
    export_snapshot(
        new_manifest, draft, reference_version='0.98.5a-RC9', include_drafts=True
    )
    draft_output = work / 'draft-writes.tsv'
    draft_count = import_snapshot(
        new_manifest,
        draft,
        draft_output,
        literal_percent_sites=new_percent,
        review_groups=new_groups,
    )
    if draft_count != 0 or draft_output.read_bytes() != b'':
        raise ValueError('draft produced writes')
    translations: dict[str, set[str]] = defaultdict(set)
    for site in _read_manifest(writes).values():
        translations[site.original].add(site.draft)
    return dict(
        writes=count,
        rekeyed_group_members=group_members,
        draft_writes=draft_count,
        originals_with_distinct_translations=sum(
            len(values) > 1 for values in translations.values()
        ),
    )
