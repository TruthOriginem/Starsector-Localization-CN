"""Reconcile the Windows RC8 shadow and RC9 rehearsal without allocating IDs."""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.jar_loader.v3_catalog import merge_manifest
from para_tranz.jar_loader.v3_snapshot import (
    _read_manifest,
    _Site,
    _unique_members,
    export_snapshot,
    import_snapshot,
)

ROOT = Path(__file__).resolve().parents[2]
V3 = ROOT / 'para_tranz/jar_v3'
BINDINGS = V3 / 'bindings/0.98.5a-RC9/windows/post-display'
DOCS = ROOT / 'docs/paratranz'
JARS = ('starfarer.api.jar', 'starfarer_obf.jar')
NONORDINARY = {
    'pending_locations',
    'internal_control',
    'diagnostic_preserved',
    'stock_hidden_control',
    'asm',
    'merged',
    'overwritten_or_unused',
    'retired_save',
    'retired_use',
}


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def read_json(path: Path):
    return json.loads(
        path.read_text(encoding='utf-8'), object_pairs_hook=_unique_members
    )


def ledger(path: Path, column: str) -> dict[str, tuple[str, str]]:
    result = {}
    with path.open(encoding='utf-8', newline='') as f:
        rows = csv.reader(f, delimiter='\t', strict=True)
        require(
            next(rows, None) == [column, 'disposition', 'row_details_json'],
            f'Unexpected ledger: {path}',
        )
        for key, status, evidence in rows:
            require(
                key not in result
                and key.partition('#')[0] in JARS
                and '#' in key
                and bool(evidence.strip()),
                f'Invalid ledger row: {key}',
            )
            result[key] = status, evidence
    return result


def check_ids(
    jar: str,
    previous: set[str],
    counter: int,
    dispositions: dict[str, str],
    added: set[str],
    current: set[str],
) -> None:
    """Check the prior high-water mark, including holes and non-writing keys."""
    require(
        type(counter) is int and 1 <= counter <= 1_000_000, f'Invalid counter: {jar}'
    )
    for key in previous | added:
        owner, _, number = key.partition('#')
        require(
            owner == jar and re.fullmatch('[0-9]{6}', number) is not None,
            f'Foreign or invalid key: {key}',
        )
        if key in added:
            require(int(number) >= counter, f'Reused historical ID: {key}')
        else:
            require(0 < int(number) < counter, f'Invalid historical ID: {key}')
    require(
        previous == dispositions.keys() and previous.isdisjoint(added),
        f'History missing or relabelled: {jar}',
    )
    require(
        set(dispositions.values()) <= NONORDINARY | {'ordinary'},
        f'Unknown disposition: {jar}',
    )
    ordinary = {k for k, state in dispositions.items() if state == 'ordinary'}
    require(current == ordinary | added, f'Unaccounted or non-ordinary binding: {jar}')


def verify_closed(history: dict[str, tuple[str, str]], path: Path) -> None:
    # Four historical explanations use a short English note instead of the
    # later Chinese evidence. Neither representation changes the disposition.
    legacy = {
        'starfarer.api.jar#004976': [
            'bounty map label only; stock title and ordering preserved'
        ],
        'starfarer_obf.jar#002419': [
            'stock Codex hullmod design-type predicate',
            'refit display localization is isolated',
        ],
        **{
            f'starfarer_obf.jar#{n:06d}': [
                'stock manufacturer and tag ID',
                'refit display localization is isolated',
            ]
            for n in (3677, 3678)
        },
    }
    remaining = {
        k: v
        for k, v in history.items()
        if v[0] not in {'ordinary', 'pending_locations'}
    }
    with path.open(encoding='utf-8', newline='') as f:
        rows = csv.reader(f, delimiter='\t', strict=True)
        require(
            next(rows, None) == ['old_key', 'disposition', 'evidence'],
            'Invalid closure header',
        )
        for key, status, note in rows:
            require(
                key in remaining and bool(note.strip()), f'Unexpected closure: {key}'
            )
            actual, raw = remaining.pop(key)
            require(actual == status, f'Closure disposition drift: {key}')
            if raw != note:
                details = json.loads(raw)
                require(
                    details == [note] or (key in legacy and details == legacy[key]),
                    f'Closure evidence drift: {key}',
                )
    require(not remaining, 'Missing closure evidence')


def commodity_drafts() -> dict[str, tuple[str, str]]:
    # This evidence file uses raw TSV with JSON string cells, not CSV quoting.
    lines = (
        (DOCS / 'jar_v3_api_commodity_show_total_evidence.tsv')
        .read_text(encoding='utf-8')
        .splitlines()
    )
    require(len(lines) == 5, 'Unexpected commodity evidence size')
    header = lines[0].split('\t')
    result = {}
    for line in lines[1:]:
        row = dict(zip(header, line.split('\t'), strict=True))
        result[row['key']] = (
            json.loads(row['old_draft_json']),
            json.loads(row['candidate_cn_json']),
        )
    require(
        set(result) == {f'starfarer.api.jar#{n:06d}' for n in (2265, 2267, 2269, 2271)},
        'Unexpected commodity evidence',
    )
    return result


def verify_details(
    site: _Site, raw: str, corrections: dict[str, tuple[str, str]]
) -> bool:
    """Allow documented draft changes, never a moved site."""
    current = site.render_write(site.draft).rstrip('\n').split('\t')[1:]
    details = json.loads(raw)
    if details == current:
        return False
    if site.key in corrections:
        old, new = corrections[site.key]
        if (
            site.draft == new
            and details == site.render_write(old).rstrip('\n').split('\t')[1:]
        ):
            return True
    raise ValueError(f'Unexplained ledger drift: {site.key}')


def audit_jar(
    shadow: Path, formal: Path, jar: str, history: dict, additions: dict, tmp: Path
) -> dict:
    previous = _read_manifest(shadow / f'{jar}.draft-writes.tsv')
    catalog = read_json(shadow / f'{jar}.sites.json')
    require(
        catalog['schema'] == 1
        and catalog['jar'] == jar
        and catalog['target'] == '0.98a-RC8'
        and catalog['platform'] == 'windows'
        and catalog['status'] == 'provisional_shadow_only'
        and catalog['nextEntryId'] == len(previous) + 1
        and {f'{jar}#{n}' for n in catalog['sites']} == previous.keys(),
        f'Wrong RC8 catalog: {jar}',
    )
    for key, site in previous.items():
        require(
            catalog['sites'][key.split('#')[1]]
            == dict(
                owner=site.owner,
                method=site.method,
                descriptor=site.descriptor,
                expectedOriginal=site.original,
                sameBaselineOrdinal=site.ordinal,
                write='ldc',
            ),
            f'RC8 site drift: {key}',
        )
    manifest = tmp / f'{jar}.tsv'
    merge_manifest(V3 / 'stable' / manifest.name, BINDINGS / manifest.name, manifest)
    require(
        manifest.read_bytes() == (formal / manifest.name).read_bytes(),
        f'RC9 manifest drift: {jar}',
    )
    current = _read_manifest(manifest)
    states = {k: v[0] for k, v in history.items() if k.startswith(jar + '#')}
    added = {k for k in additions if k.startswith(jar + '#')}
    check_ids(jar, set(previous), catalog['nextEntryId'], states, added, set(current))
    corrections = commodity_drafts()
    stale = []
    for key, site in current.items():
        status, details = (additions if key in added else history)[key]
        require(status == 'ordinary', f'Unexpected addition: {key}')
        if verify_details(site, details, corrections):
            stale.append(key)

    # Regenerate from the checked-in inputs. Never use the ledger as a write source.
    draft = tmp / f'{jar}.json'
    export_snapshot(
        manifest, draft, reference_version='0.98.5a-RC9', include_drafts=True
    )
    require(
        read_json(draft) == read_json(formal / f'{jar}.draft.json'),
        f'Draft drift: {jar}',
    )
    out = tmp / f'{jar}.writes.tsv'
    groups = V3 / 'review_groups' / manifest.name
    percent = BINDINGS / f'{jar}.literal-percent.tsv' if jar == JARS[0] else None
    preview = formal / f'{jar}.guard-pass-preview.json'
    import_snapshot(
        manifest, preview, out, literal_percent_sites=percent, review_groups=groups
    )
    require(
        out.read_bytes() == (formal / 'writes' / out.name).read_bytes(),
        f'Preview drift: {jar}',
    )
    writes = _read_manifest(out)
    import_snapshot(
        manifest, draft, out, literal_percent_sites=percent, review_groups=groups
    )
    require(out.read_bytes() == b'', f'Residual draft writes: {jar}')
    held = set()
    for line in (formal / f'{jar}.held.tsv').read_text(encoding='utf-8').splitlines():
        key, reason = line.split('\t', 1)
        require(
            key not in held and reason.startswith(key + ': '), f'Invalid hold: {key}'
        )
        held.add(key)
    require(
        held == current.keys() - writes.keys()
        and all(current[k] == v for k, v in writes.items()),
        f'Hold or translation drift: {jar}',
    )
    shared = previous.keys() & current.keys()
    changed = {k for k in shared if previous[k].original != current[k].original}
    # Mutate one original at a time, keeping the rest of the real preview intact.
    rows = read_json(preview)
    mutant = tmp / 'stale.json'
    for row in rows:
        key = row['key']
        if key not in changed:
            continue
        before = row.copy()
        row.update(
            original=previous[key].original, translation=previous[key].draft, stage=5
        )
        mutant.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        row.update(before)
        try:
            import_snapshot(
                manifest,
                mutant,
                out,
                literal_percent_sites=percent,
                review_groups=groups,
            )
        except ValueError as exc:
            if not str(exc).endswith(f'original mismatch for {key}'):
                raise
        else:
            raise ValueError(f'Stale original accepted: {key}')
        require(out.read_bytes() == b'', f'Rejected import changed output: {key}')
    return dict(
        history=dict(Counter(states.values())),
        additions=sorted(added),
        preview_writes=len(writes),
        held=len(held),
        historical_drafts=sorted(stale),
        changed_original_preview=sorted(changed & writes.keys()),
        changed_original_held=sorted(changed & held),
        changed_owner=sorted(
            k for k in shared if previous[k].owner != current[k].owner
        ),
    )


def load_ledgers(formal: Path) -> tuple[dict, dict]:
    history = ledger(formal / 'jar-all-dispositions.tsv', 'old_key')
    additions = ledger(formal / 'rc9-new-keys.tsv', 'key')
    verify_closed(history, DOCS / 'jar_v3_closed_without_ordinary.tsv')
    pending = (
        (DOCS / 'jar_v3_pending_locations.tsv')
        .read_text(encoding='utf-8')
        .splitlines()[1:]
    )
    require(
        len(history) == 12518 and len(additions) == 5, 'Unexpected rehearsal input size'
    )
    require(
        sorted(line.split('\t') for line in pending)
        == sorted(
            [k, *json.loads(v[1])]
            for k, v in history.items()
            if v[0] == 'pending_locations'
        ),
        'Pending locations drift',
    )
    return history, additions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shadow', type=Path, required=True)
    parser.add_argument('--formal', type=Path, required=True)
    args = parser.parse_args()
    history, additions = load_ledgers(args.formal)
    with TemporaryDirectory() as tmp:
        results = {
            jar: audit_jar(args.shadow, args.formal, jar, history, additions, Path(tmp))
            for jar in JARS
        }
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
