"""Attach sealed RC9 observations to RC8 review tasks. No match or write decisions."""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.jar_loader import v3_catalog
from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import (
    mapped_descriptor,
    read_json,
    require,
    symbols,
)

from . import format_uses, site_stores
from .site_nonuse import usage_flags

_ROOT = PROJECT_DIRECTORY / 'para_tranz/jar_v3'
_TARGET = '0.98.5a-RC9/windows/post-display'
_UNRESOLVED = {'window_tie', 'flow_review', 'no_consumer_review'}
_CANDIDATES = {
    'candidate_control',
    'candidate_log',
    'candidate_pending',
    'candidate_special',
    'candidate_held',
    'candidate_drift',
    'candidate_group',
    'candidate_draft',
    'candidate_other',
}
_REVIEW = _UNRESOLVED | _CANDIDATES


def _scope(
    outcome: str,
    flags: list[str],
    include_candidates: bool,
    *,
    disposition: str,
    held: bool,
) -> str | None:
    if outcome in _UNRESOLVED:
        return outcome
    require(
        outcome in {'already_candidate', 'window_candidate'}, 'Unknown window result'
    )
    if not include_candidates:
        return None
    if 'possible_control' in flags:
        return 'candidate_control'
    if 'log_only_candidate' in flags:
        return 'candidate_log'
    if disposition == 'pending_locations':
        return 'candidate_pending'
    if disposition != 'ordinary':
        return 'candidate_special'
    return 'candidate_held' if held else 'candidate_other'


def _site_changed(source: v3_snapshot._Site, target: v3_snapshot._Site) -> bool:
    # Use intermediary symbols. Physical obfuscation and draft edits are not site drift.
    return any(
        getattr(source, field) != getattr(target, field)
        for field in ('owner', 'method', 'descriptor', 'ordinal', 'original')
    )


def _ordinary_scope(source, target, grouped: bool) -> str:
    if _site_changed(source, target):
        return 'candidate_drift'
    if grouped:
        return 'candidate_group'
    if source.draft != target.draft:
        return 'candidate_draft'
    return 'candidate_other'


def _sealed(formal: Path, name: str) -> Path:
    # Use the existing offline bundle's seal; never refresh it from the inputs.
    expected = read_json(formal.parent / 'sealed.json')['formal_files']
    path = formal / name
    require(
        path.resolve(strict=True) == path and formal.name == 'formal',
        'Wrong bundle path',
    )
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    require(expected.get('formal/' + name) == actual, f'RC9 seal mismatch: {name}')
    return path


def _rows(path: Path, header: str) -> dict:
    result = {}
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.reader(stream, delimiter='\t', strict=True)
        require(
            next(reader, None) == [header, 'disposition', 'row_details_json'],
            'Wrong ledger header',
        )
        for key, kind, details in reader:
            require(
                key not in result and bool(key and kind and details),
                f'Wrong ledger row: {key}',
            )
            result[key] = (
                kind,
                json.loads(details) if details.startswith('[') else details,
            )
    return result


def ledger(formal: Path, links: dict) -> dict:
    old = _rows(_sealed(formal, 'jar-all-dispositions.tsv'), 'old_key')
    require(old.keys() == links.keys(), 'Wrong legacy ledger keys')
    new = _rows(_sealed(formal, 'rc9-new-keys.tsv'), 'key')
    jars = {key.partition('#')[0] for key in old}
    require(
        not old.keys() & new.keys()
        and all(
            k.partition('#')[0] in jars and kind == 'ordinary'
            for k, (kind, _) in new.items()
        ),
        'Wrong new ledger keys',
    )
    return old | new


def _inverse(work: Path, tiny: Path) -> dict:
    # The source reader rejects fields. Omit only well-formed field records from
    # this method-only view, after verifying the original Tiny against its seal.
    view = work / tiny.name
    lines = []
    for line in tiny.read_text(encoding='utf-8').splitlines():
        if line.startswith('\tf\t'):
            require(
                len(line.split('\t')) == 5 and all(line.split('\t')[2:]),
                'Bad Tiny field',
            )
        else:
            lines.append(line)
    view.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    classes, methods = symbols(view)
    return {
        (classes[o], m, mapped_descriptor(d, classes)): (o, n, d)
        for (o, n, d), m in methods.items()
    }


def _catalog(work: Path, formal: Path, jar: str, ledger_rows: dict):
    name = jar + '.tsv'
    merged = work / name
    v3_catalog.merge_manifest(
        _ROOT / 'stable' / name, _ROOT / 'bindings' / _TARGET / name, merged
    )
    manifest = v3_snapshot._read_manifest(merged)
    require(
        manifest == v3_snapshot._read_manifest(_sealed(formal, name)),
        f'Catalog drift: {jar}',
    )
    writes = v3_snapshot._read_manifest(_sealed(formal, f'writes/{jar}.writes.tsv'))
    held = {}
    for line in (
        _sealed(formal, f'{jar}.held.tsv').read_text(encoding='utf-8').splitlines()
    ):
        key, reason = line.split('\t', 1)
        require(key not in held and reason.startswith(key + ': '), f'Bad hold: {key}')
        held[key] = reason
    require(
        not (writes.keys() & held.keys())
        and writes.keys() | held.keys() == manifest.keys(),
        f'Incomplete write/hold partition: {jar}',
    )
    ordinary = {
        k
        for k, (kind, _) in ledger_rows.items()
        if k.startswith(jar + '#') and kind == 'ordinary'
    }
    require(manifest.keys() == ordinary, f'Wrong ordinary inventory: {jar}')
    for key, site in manifest.items():
        require(
            key.startswith(jar + '#') and writes.get(key, site) == site,
            f'Write drift: {key}',
        )
        _, details = ledger_rows[key]
        # The old ledger can retain a superseded draft. Only compare identity
        # and source; the current catalog and observed write govern readback.
        expected = site.render_write(site.draft).rstrip('\n').split('\t')[1:6]
        require(
            isinstance(details, list) and len(details) == 6 and details[:5] == expected,
            f'Ledger drift: {key}',
        )
    groups = v3_snapshot._read_review_groups(
        _sealed(formal, f'{jar}.groups.tsv'), manifest
    )
    for group, members in groups.items():
        require(
            len({k in writes for k in members}) == 1, f'Partial review group: {group}'
        )
    return (
        manifest,
        held,
        {
            k: dict(group=g, members=members)
            for g, members in groups.items()
            for k in members
        },
    )


def _request(site: v3_snapshot._Site, inverse: dict) -> dict:
    method = site.owner, site.method, site.descriptor
    require(method in inverse, f'No physical method: {site.key}')
    owner, name, desc = inverse[method]
    return dict(owner=owner, method=name, descriptor=desc, ldc=site.ordinal)


def build(
    work: Path,
    cp: str,
    shadow: Path,
    formal: Path,
    jar: str,
    ledger_rows: dict,
    rows: dict,
    data: dict,
    *,
    include_candidates: bool = False,
    proposals: dict | None = None,
) -> dict:
    source = v3_snapshot._read_manifest(shadow / f'{jar}.draft-writes.tsv')
    target, held, groups = _catalog(work, formal, jar, ledger_rows)
    inverse = _inverse(work, _sealed(formal, f'{jar}.tiny'))
    archive = _sealed(formal, 'reviewed/' + jar)
    tasks: dict[str, dict] = {}
    methods = defaultdict(list)
    requests, literals = {}, {}
    for key, window in data['windows']['entries'].items():
        kind, detail = ledger_rows[key]
        reason = _scope(
            window['outcome'],
            data['entries'][key]['flags'],
            include_candidates,
            disposition=kind,
            held=key in held,
        )
        if reason is None:
            continue
        old = source[key]
        require((kind == 'ordinary') == (key in target), f'Wrong target scope: {key}')
        task = dict(
            reason=reason,
            legacy=rows[key]['oldKey'],
            source=asdict(old),
            sourcePhysical=dict(
                owner=rows[key]['class'].removesuffix('.class'), **rows[key]['loads'][0]
            ),
            disposition=kind,
            target=None,
            crossVersion='unassessed',
            inherit=False,
            authorizeWrite=False,
        )
        tasks[key] = task
        methods[old.owner, old.method, old.descriptor].append(key)
        if key not in target:
            task['dispositionEvidence'] = detail
            continue
        site = target[key]
        if reason == 'candidate_other':
            task['reason'] = _ordinary_scope(old, site, key in groups)
        requests[key] = _request(site, inverse)
        literals[key] = {'translation': site.original if key in held else site.draft}
        task.update(
            target=asdict(site),
            physical=requests[key],
            hold=held.get(key),
            group=groups.get(key),
            reviewedLiteral=literals[key]['translation'],
            ledgerDraftDiffers=detail[5] != v3_snapshot._encode(site.draft),
        )
    trace = format_uses._probe(cp, archive, work, requests, literals)
    uses = format_uses.parse_uses(trace, requests, include_edges=True)
    for key, evidence in uses.items():
        tasks[key].update(
            targetUses=evidence, targetFlags=usage_flags(evidence['edges'])
        )
    # Check these slots independently on RC9, even when RC8 has no read edge.
    slots = {k: r for k, r in requests.items() if k in data['stores']['entries']}
    if slots:
        traces = format_uses._probe(
            cp, archive, work, slots, literals, probe_class=site_stores._MAIN
        )
        for key, store in site_stores.parse(traces, slots).items():
            tasks[key]['targetStore'] = store
    review = dict(
        baseline=_TARGET,
        counts=dict(Counter(t['disposition'] for t in tasks.values())),
        methods=[
            dict(method=m, keys=sorted(keys)) for m, keys in sorted(methods.items())
        ],
        entries=tasks,
    )
    # Read out-of-scope group members separately: their presence must not
    # change the shared-operand set of the original review tasks.
    extra = {
        member
        for task in tasks.values()
        if task['reason'] == 'candidate_group'
        for member in task['group']['members']
        if member not in tasks
    }
    if extra:
        peers = {k: _request(target[k], inverse) for k in sorted(extra)}
        drafts = {k: {'translation': target[k].draft} for k in peers}
        trace = format_uses._probe(cp, archive, work, peers, drafts)
        format_uses.parse_uses(trace, peers)
        review['groupCompanions'] = {k: asdict(target[k]) for k in peers}
    if proposals is not None:
        review['observations'] = _observe_pending(
            work, cp, archive, tasks, proposals, inverse, target
        )
    return review


def _observe_pending(work, cp, archive, tasks, proposals, inverse, target):
    """Replay proposed *unbound* locations, separate from ordinary reads and writes."""
    occupied = {
        (*inverse[s.owner, s.method, s.descriptor], s.ordinal) for s in target.values()
    }
    owners = {m[0]: physical[0] for m, physical in inverse.items()}
    reverse = {physical: m for m, physical in inverse.items()}
    requests, literals, observations = {}, {}, {}
    for key, task in tasks.items():
        if task['reason'] != 'candidate_pending':
            continue
        site = proposals.get(key)
        require(
            isinstance(site, list)
            and len(site) == 4
            and all(
                isinstance(i, str) and i and not set(i) & set('\t\r\n')
                for i in site[:3]
            )
            and type(site[3]) is int
            and site[3] >= 0,
            f'Invalid proposed site: {key}',
        )
        owner, name, desc, ldc = site
        source = task['source']
        method = source['owner'], source['method'], source['descriptor']
        physical = owner, name, desc
        require(
            task['target'] is None
            and task['disposition'] == 'pending_locations'
            and tuple(site) not in occupied
            and inverse.get(method, physical) == physical
            and reverse.get(physical, method) == method
            and owners.get(method[0], owner) == owner,
            f'Proposed site conflicts with catalog or Tiny: {key}',
        )
        occupied.add(tuple(site))
        requests[key] = dict(owner=owner, method=name, descriptor=desc, ldc=ldc)
        literals[key] = {'translation': source['original']}
        observations[key] = dict(physical=site, tinyMethod=method in inverse)
    if requests:
        trace = format_uses._probe(cp, archive, work, requests, literals)
        for key, usage in format_uses.parse_uses(trace, requests).items():
            require(bool(usage['terminals']), f'No observed consumer: {key}')
            observations[key]['terminals'] = usage['terminals']
    return observations
