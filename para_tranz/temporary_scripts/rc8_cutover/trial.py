"""Shared, temporary RC8 import and forward-build checks for offline reviews."""

from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from .keyboard import _java
from .rehearse import _encode

_WRITER = 'org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain'


def trial_plan(manifest: Path, work: Path, reviews: dict) -> Path:
    """Only the isolated trial activates rows in a complete snapshot."""
    source = work / 'draft.json'
    v3_snapshot.export_snapshot(
        manifest, source, reference_version='0.98a-RC8', include_drafts=True
    )
    rows = read_json(source)
    groups = work / 'groups.tsv'
    groups.write_text(
        'group\tkey\n' + ''.join(f'{s["group"]}\t{k}\n' for k, s in reviews.items()),
        encoding='utf-8',
    )
    out = work / 'trial.tsv'

    def run(active: set[str]) -> int:
        data = [
            r
            | {
                'translation': reviews[r['key']]['proposed'],
                'stage': int(r['key'] in active),
            }
            if r['key'] in reviews
            else r
            for r in rows
        ]
        source.write_bytes(_encode(data))
        return v3_snapshot.import_snapshot(manifest, source, out, review_groups=groups)

    require(run(set()) == 0 and out.read_bytes() == b'', 'Draft must emit zero writes')
    active = set(reviews)
    require(run(active) == len(active), 'Incomplete trial')
    expected = ''.join(
        s.render_write(reviews[k]['proposed'])
        for k, s in v3_snapshot._read_manifest(manifest).items()
        if k in active
    ).encode()
    require(out.read_bytes() == expected, 'Unexpected trial writes')
    sizes = Counter(site['group'] for site in reviews.values())
    for key, site in reviews.items():
        group = site['group']
        if sizes[group] == 1:
            continue
        try:
            run(active - {key})
        except ValueError as exc:
            require(
                str(exc).endswith(
                    f'review group {group!r} requires nonempty approved '
                    f'rewrites for: {key}'
                )
                and out.read_bytes() == expected,
                'Unexpected partial import result',
            )
        else:
            raise ValueError(f'Partial group accepted without {key}')
    return out


def build_trial(
    cp: str,
    shadow: Path,
    patched: Path,
    work: Path,
    plan: Path,
    reviews: dict,
    jar: str,
) -> Path:
    candidate = work / 'candidate' / jar
    candidate.parent.mkdir()
    original = (patched / jar).resolve(strict=True)
    _java(
        work,
        cp,
        _WRITER,
        str(original),
        str(shadow / f'{jar}.tiny'),
        str(plan),
        str(candidate),
    )
    with ZipFile(original) as base, ZipFile(candidate) as result:
        require(base.namelist() == result.namelist(), 'Jar entry drift')
        changed = {n for n in base.namelist() if base.read(n) != result.read(n)}
        require(
            changed == {s['owner'] + '.class' for s in reviews.values()},
            'Unexpected edited classes',
        )
    return candidate
