"""Join RC8 reconciliation and Windows RC9 evidence. Never emit a write map."""

import argparse
import tempfile
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.jar_loader.v3_snapshot import _read_manifest
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import (
    JARS,
    crosswalk,
    read_json,
    require,
)

from . import freeze_origins, rehearse, review_notes, review_packets, site_bulk
from .rehearse import API, OBF, _encode, isolated_output, publish_report

# Findings from the expanded createTooltip sample, not evidence of wrong identity.
_SAMPLE = {
    f'{OBF}#000450': '漏掉多艘小舰与较少大型舰船的数量权衡',
    f'{OBF}#000455': '漏掉以大型舰船为主，较小护航舰被收窄为护卫舰',
    **{f'{OBF}#{i:06}': '占主导被强化为几乎完全组成' for i in (464, 470, 476)},
    f'{OBF}#000482': '复核训练程度及性质的增译',
}
_SPECIAL = {
    'asm': 'display_patch',
    'internal_control': 'keep_original',
    'stock_hidden_control': 'keep_original',
    'diagnostic_preserved': 'keep_original',
    'overwritten_or_unused': 'keep_original',
    'retired_save': 'retire',
    'retired_use': 'retire',
    'merged': 'merged',
    'pending_locations': 'location_review',
}
_HISTORY = {
    'missing': 'history_only',
    'needs_special': 'preserve_field',
    'unchanged': 'no_existing_write',
    'internal_id': 'keep_original',
    'dialog_control': 'display_patch',
}


def route(kind: str, reasons: set[str]) -> str:
    if kind != 'ordinary':
        require(kind in _SPECIAL, f'Unknown disposition: {kind}')
        return _SPECIAL[kind]
    if 'quarantine' in reasons:
        return 'keep_original'
    if 'held' in reasons:
        return 'format_hold'
    if 'possible_control' in reasons or 'string_predicate' in reasons:
        return 'control_review'
    if reasons & {
        'identity',
        'location',
        'competition',
        'consumer_drift',
        'rc9_window_drift',
    }:
        return 'identity_review'
    if reasons - {
        'legacy_format',
        'format',
        'sample_finding',
        'review_group',
        'draft_changed',
        'ledger_draft',
    }:
        return 'use_review'
    return 'translation_review' if reasons else 'inheritance_candidate'


def _withdrawals(jar, catalog, held, writes, report, risk, groups):
    expected = set(catalog) - set(held)
    removed = expected - writes.keys()
    require(
        all(k in expected and catalog[k] == v for k, v in writes.items())
        and len(removed) == {API: 27, OBF: 30}[jar]
        and sorted(removed) == risk['withdrawn']
        and removed == report['previous_stages'].keys()
        and all(
            type(v) is int and v in (1, 3) for v in report['previous_stages'].values()
        )
        and report['candidate_writes'] == len(writes)
        and report['original_writes'] == len(expected)
        and report['previous_holds'] == len(held)
        and report['candidate_holds'] == len(held) + len(removed),
        f'Quarantine drift: {jar}',
    )
    for key in removed & groups.keys():
        require(set(groups[key]['members']) <= removed, f'Split review group: {key}')
    return removed


def _snapshots(before, after, stages, catalog):
    require(
        len(before) == len(after) == len(catalog)
        and {r['key'] for r in before} == catalog.keys(),
        'Snapshot inventory drift',
    )
    for old, current in zip(before, after, strict=True):
        key = old['key']
        expected = old
        if key in stages:
            require(old['stage'] == stages[key], f'Wrong rollback stage: {key}')
            expected = old | {'stage': 0}
        require(
            type(current['stage']) is int and current == expected,
            f'Snapshot drift: {key}',
        )


def _check_origins(jar: str, origins: dict) -> None:
    counts = Counter(
        (row['kind'], site['provisionalKey'] is not None)
        for row in origins.values()
        for site in row['sites']
    )
    expected = {
        API: {
            ('missing', True): 1740,
            ('needs_special', True): 2,
            ('needs_special', False): 3,
        },
        OBF: {
            ('missing', True): 1028,
            ('missing', False): 3,
            ('needs_special', True): 2,
            ('needs_special', False): 17,
        },
    }
    require(counts == expected[jar], f'Lost or extra pre-decoupling loads: {jar}')


def _decision(key, previous, target, kind, data, group, held, removed, guard):
    locating = data['entries'][key]
    window = data['windows']['entries'].get(key, {})
    screen = data['risk']['entries'].get(key, {})
    reasons = set(locating['flags']) | set(screen.get('risks', []))
    task = data['review']['entries'].get(key, {})
    reasons.update(task.get('targetFlags', []))
    if window.get('outcome') in review_packets._UNRESOLVED:
        reasons.add('location')
    if key in removed:
        reasons.add('quarantine')
    if key in held:
        reasons.add('held')
    if group:
        reasons.add('review_group')
    if guard:
        reasons.add('legacy_format')
    if key in _SAMPLE:
        reasons.add('sample_finding')
    if task.get('ledgerDraftDiffers'):
        reasons.add('ledger_draft')
    if target is not None:
        if previous.original != target.original:
            reasons.add('source_changed')
        if previous.draft != target.draft:
            reasons.add('draft_changed')
        if review_packets._site_changed(previous, target):
            reasons.add('identity')
    return dict(
        action=route(kind, reasons),
        reasons=sorted(reasons),
        location8=window.get('outcome', locating['decision']),
        strictProof=locating['strictProof'],
        sampleFinding=_SAMPLE.get(key),
        sampled=key in data['risk']['sample'],
        risk=screen or None,
    )


def _notes(bulk):
    result = {}
    for scope, rows in bulk['advisoryNotes'].items():
        for key, note in rows.items():
            require(
                key not in result
                and scope in review_packets._REVIEW
                and scope != 'candidate_other'
                and note.keys() == review_notes._FIELDS
                and all(isinstance(v, str) and v.strip() for v in note.values()),
                f'Bad advisory: {key}',
            )
            result[key] = (scope, note)
    require(len(result) == 915, 'Incomplete advisories')
    return result


def _advisories() -> list[list[str]]:
    paths = {
        'no_consumer_review': 'store',
        'flow_review': 'flow',
        'window_tie': 'window',
    }
    notes = []
    for scope in sorted(review_packets._REVIEW - {'candidate_other'}):
        label = paths.get(scope, scope)
        path = PROJECT_DIRECTORY / f'docs/paratranz/jar_v3_rc8_{label}_reviews.json'
        notes.append([scope, str(path)])
    return notes


def build(
    shadow: Path,
    snapshot: Path,
    proof: Path,
    pre: Path,
    bulk: Path,
    patched: Path,
    pairs: Path,
    stock: Path,
    probe_classpath: str,
    formal: Path,
    candidate: Path,
    output: Path,
    reference: Path | None = None,
) -> dict:
    sources = [
        patched,
        pairs,
        stock,
        shadow,
        snapshot,
        proof,
        pre,
        bulk.parent,
        formal.parent,
        candidate,
    ]
    if reference is not None:
        sources.append(reference.parent)
    output = isolated_output(output, *sources)
    formal = formal.resolve(strict=True)
    links = crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    ledger = review_packets.ledger(formal, links)
    quarantine = read_json(candidate / 'quarantine.json')
    require(quarantine.keys() == JARS.keys(), 'Unexpected quarantine Jar')
    old: dict[str, dict] = {}
    new: dict[str, dict] = {}
    reports = {API: proof / 'api-report.json', OBF: proof / 'report.json'}
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        work = Path(directory)
        # Recreate all evidence from the Jars. A self-consistent report can still
        # contain substituted rivals, consumer edges or same-build decisions.
        audit = site_bulk.replay(
            patched,
            shadow,
            pairs,
            reports[API],
            reports[OBF],
            work / 'bulk',
            probe_classpath,
            reference=bulk,
            window_evidence=True,
            store_evidence=True,
            review_formal=formal,
            review_candidates=True,
            notes=_advisories(),
            risk_stock=stock,
            risk_candidate=candidate,
        )
        notes = _notes(audit)
        recovery = rehearse.rehearse(
            shadow, snapshot, reports[API], reports[OBF], work / 'recovery'
        )
        for jar, path in reports.items():
            evidence = {r['oldKey']: r for r in read_json(path)['entries']}
            by_old = {v: k for k, v in links.items() if k.startswith(jar + '#')}
            origins = freeze_origins.trace(
                evidence,
                read_json(pre / (jar.removesuffix('.jar') + '.pre.evidence.json')),
                by_old,
            )
            data = audit['jars'][jar]
            source = _read_manifest(shadow / f'{jar}.draft-writes.tsv')
            catalog, held, groups = review_packets._catalog(work, formal, jar, ledger)
            writes = _read_manifest(candidate / 'writes' / f'{jar}.writes.tsv')
            removed = _withdrawals(
                jar, catalog, held, writes, quarantine[jar], data['risk'], groups
            )
            _snapshots(
                read_json(
                    review_packets._sealed(formal, f'{jar}.guard-pass-preview.json')
                ),
                read_json(candidate / 'snapshots' / f'{jar}.json'),
                quarantine[jar]['previous_stages'],
                catalog,
            )
            require(
                data['risk']['sample']
                == {API: [f'{API}#000124', f'{API}#000215'], OBF: [f'{OBF}#000450']}[
                    jar
                ],
                f'Sample drift: {jar}',
            )
            require(
                origins.keys()
                == {
                    k
                    for k, r in evidence.items()
                    if r['status'] in ('missing', 'needs_special')
                },
                'History origin drift',
            )
            _check_origins(jar, origins)
            for key in catalog.keys() - links.keys():
                new[key] = dict(
                    target=asdict(catalog[key]),
                    action='new_key_review',
                    identityApproved=False,
                    translationApproved=False,
                    candidateWrite=key in writes,
                    hold=held.get(key),
                    inherit=False,
                    authorizeWrite=False,
                )
            for record in recovery['files'][jar]['entries']:
                legacy, key = record['oldKey'], record['newKey']
                require(legacy not in old, f'Duplicate legacy key: {legacy}')
                row = old[legacy] = dict(
                    jar=jar,
                    provisionalKey=key,
                    stage8=record['oldStage'],
                    identityApproved=False,
                    translationApproved=False,
                    proof8=evidence[legacy],
                    guard8=record['guard'],
                    inherit=False,
                    authorizeWrite=False,
                )
                if not key:
                    row.update(
                        action=_HISTORY[record['status']],
                        history=record['status'],
                        origin8=origins.get(legacy),
                    )
                    continue
                kind, detail = ledger[key]
                site = catalog.get(key)
                row.update(
                    _decision(
                        key,
                        source[key],
                        site,
                        kind,
                        data,
                        groups.get(key),
                        held,
                        removed,
                        record['guard'],
                    )
                )
                row.update(
                    source8=asdict(source[key]),
                    disposition9=kind,
                    target9=asdict(site) if site else None,
                    specialEvidence=None if site else detail,
                    group=groups.get(key),
                    hold9=held.get(key),
                    candidateWrite=key in writes,
                    advisory=notes.pop(key, None),
                    decision8=data['entries'][key]['decision'],
                    rule8=data['entries'][key]['rule'],
                )
    require(
        all(
            k in audit['jars'][OBF]['risk']['entries']
            and not audit['jars'][OBF]['risk']['entries'][k]['risks']
            for k in _SAMPLE
        ),
        'Sample review drift',
    )
    require(
        not notes and len(new) == 5 and len(old) == recovery['recoveredRows'] == 13672,
        'Incomplete candidate reconciliation',
    )
    result: dict = dict(
        mode='offline_freeze_review_only',
        releaseReady=False,
        platformVerified=False,
        identityApproved=False,
        translationApproved=False,
        authorizeWrite=False,
        entries=old,
        newKeys=new,
        summary=dict(
            oldKeys=len(old),
            mapped=len(links),
            newKeys=len(new),
            actions=dict(Counter(r['action'] for r in old.values())),
            candidateWrites=sum(
                r.get('candidateWrite', False) for r in [*old.values(), *new.values()]
            ),
        ),
    )
    require(result['summary']['candidateWrites'] == 10970, 'Wrong candidate size')
    raw = _encode(result)
    if reference:
        require(raw == reference.read_bytes(), 'Freeze evidence drift')
    publish_report(output, 'freeze.json', raw)
    return result['summary']


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        'shadow',
        'snapshot',
        'proof',
        'pre',
        'bulk',
        'patched',
        'pairs',
        'stock',
        'formal',
        'candidate',
        'output',
    ):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--probe-classpath', required=True)
    parser.add_argument('--reference', type=Path)
    print(build(**vars(parser.parse_args())))


if __name__ == '__main__':
    main()
