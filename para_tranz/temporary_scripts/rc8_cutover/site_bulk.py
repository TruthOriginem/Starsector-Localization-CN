"""Read-only Windows RC8 same-build candidate audit, outside the binding pipeline."""

import argparse
import os
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from para_tranz.jar_loader import v3_sites
from para_tranz.temporary_scripts import audit_rc8_shadow_origins as origins
from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from . import (
    candidate_risk,
    format_uses,
    keyboard,
    review_notes,
    review_packets,
    site_pairs,
    site_stores,
    site_windows,
)
from .rehearse import API, OBF, _encode, isolated_output, publish_report
from .site_fields import with_site_fields
from .site_nonuse import usage_flags
from .site_segments import segment_evidence

_VERIFY = 'org.fossic.starsector.preprocessing.VerifyRc8BulkShadow'
# Windows RC8: all string loads, ZIP entries and loads in mapped methods.
_TOTALS = {API: (28754, 3540, 13470), OBF: (20590, 2928, 8789)}
_AMBIGUOUS = {'ambiguous_shape', 'ambiguous_same_text'}


def _requests(rows: dict) -> dict:
    requests = {}
    for key, row in rows.items():
        (load,) = row['loads']
        requests[key] = dict(
            owner=row['class'].removesuffix('.class'),
            method=load['method'],
            descriptor=load['descriptor'],
            ldc=load['instruction'],
        )
    return requests


def _uses(work: Path, cp: str, patched: Path, translated: Path, rows: dict) -> dict:
    requests = _requests(rows)
    english = {key: {'translation': row['original']} for key, row in rows.items()}

    def trace(archive: Path, literals: dict) -> dict:
        text = format_uses._probe(cp, archive, work, requests, literals)
        return format_uses.parse_uses(text, requests, include_edges=True)

    evidence = trace(patched, english)
    require(evidence == trace(translated, rows), f'Use graph drift: {patched.name}')
    return evidence


def _historical(
    sites: dict[str, v3_snapshot._Site], catalog: dict
) -> dict[str, v3_sites.Load]:
    """Attach old positions only to the source side of the comparison."""
    old = {}
    for key, site in sites.items():
        entry = catalog['entries'][key.partition('#')[2]]
        (raw,) = entry['sites']
        load = v3_sites.Load(
            (site.owner, site.method, site.descriptor),
            site.ordinal,
            site.original,
            v3_sites.Anchor.parse(raw['anchor']),
        )
        require(_encode(raw) == _encode(load.candidate()), f'Candidate drift: {key}')
        old[key] = load
    return old


def _locate(
    old: dict[str, v3_sites.Load],
    loads: list[v3_sites.Load],
    strict: dict[str, v3_sites.Result],
    uses: dict,
) -> dict:
    """Derive both intervals independently. Never promote a candidate to anchor."""
    require(old.keys() == strict.keys() == uses.keys(), 'Incomplete evidence')
    stable = {}
    for key, result in strict.items():
        if result.status == 'unique':
            (stable[key],) = result.loads
            require(stable[key] == old[key], f'Strict anchor drift: {key}')
        else:
            require(
                result.status in _AMBIGUOUS | {'no_consumer'} and not result.loads,
                f'Unrecognized strict result: {key}',
            )
    before = segment_evidence(list(old.values()), {k: old[k] for k in stable})
    after = segment_evidence(loads, stable)
    frequencies = Counter((x.method, x.original) for x in loads)
    intervals = defaultdict(list)
    positions = {}
    for load in loads:
        loc = load.method, load.ordinal
        intervals[load.method, load.original, *after[loc][:2]].append(load)
        positions[loc] = load
    entries = {}
    claimed = set()
    for key, source in old.items():
        status = strict[key].status
        location = source.method, source.ordinal
        left, right, _ = before[location]
        count = frequencies[source.method, source.original]
        local = intervals[source.method, source.original, left, right]
        # The old physical position is a veto, never a fallback or a tiebreaker.
        require(
            positions.get(location) == source and after[location][:2] == (left, right),
            f'Source drift: {key}',
        )
        flags = usage_flags(uses[key]['edges'])
        rule = None
        if key in stable:
            decision = 'strict_unique'
        elif status == 'no_consumer':
            decision = 'no_consumer_review'
        elif not (left or right):
            decision = 'no_anchor'
        elif count > 1 and not (left and right):
            decision = 'open_interval'
        elif len(local) != 1:
            decision = 'ambiguous_interval'
        else:
            (target,) = local
            require(
                target.anchor == source.anchor and target.ordinal == source.ordinal,
                f'Incorrect rediscovery: {key}',
            )
            rule = 'bounded_repeat' if count > 1 else 'method_text'
            decision = (
                'flow_review'
                if {'unknown', 'merged', 'no_terminal'}.intersection(flags)
                else 'same_build_candidate'
            )
        if decision in {'strict_unique', 'same_build_candidate'}:
            require(location not in claimed, f'Conflicting candidate: {key}')
            claimed.add(location)
        entries[key] = dict(
            strict=status,
            strictProof=strict[key].proof,
            decision=decision,
            rule=rule,
            left=left,
            right=right,
            occurrences=count,
            intervalOccurrences=len(local),
            flags=flags,
        )
        if key not in stable:
            entries[key]['evidence'] = uses[key]
    return entries


def _jar(
    work: Path, cp: str, patched: Path, shadow: Path, pairs: Path, jar: str, rows: dict
) -> dict:
    tiny = f'{jar}.tiny'
    original = (shadow / tiny).read_bytes().decode('utf-8')
    expected = with_site_fields(original) if jar == API else original
    require((pairs / tiny).read_bytes() == expected.encode(), f'Tiny drift: {jar}')
    archive = patched / jar
    translated = (shadow / 'result' / jar).resolve(strict=True)
    require(
        translated == shadow / 'result' / jar
        and archive.resolve(strict=True) == archive
        and not archive.samefile(translated),
        f'Wrong baseline: {jar}',
    )
    request = work / 'verify.tsv'
    request.write_bytes(keyboard._request(rows))
    count, members, mapped = _TOTALS[jar]
    result = keyboard._java(
        work, cp, _VERIFY, str(archive), str(translated), str(request)
    )
    require(
        result
        == [
            f'PASS RC8 bulk: jar={jar} loads={count} '
            f'sites={len(rows)} entries={members}'
        ],
        f'Incomplete shadow replay: {jar}',
    )
    loads = site_pairs._scan(work, cp, patched, pairs, jar)
    require(len(loads) == mapped, f'Incomplete method scan: {jar}')
    path = pairs / f'{jar}.sites.json'
    require(path.resolve(strict=True) == path, f'Wrong sites path: {jar}')
    strict = v3_sites.resolve(
        path, loads, jar=jar, version=site_pairs._VERSION, platform='windows'
    )
    catalog = read_json(path)
    require(
        strict.keys() == rows.keys() and catalog['nextEntryId'] == len(rows) + 1,
        f'Candidate inventory drift: {jar}',
    )
    old = _historical(
        v3_snapshot._read_manifest(shadow / f'{jar}.draft-writes.tsv'), catalog
    )
    entries = _locate(old, loads, strict, _uses(work, cp, archive, translated, rows))
    pending = [e for e in entries.values() if e['strict'] != 'unique']
    return dict(
        stringLoads=count,
        mappedLoads=len(loads),
        zipEntries=members,
        strictCounts=dict(Counter(e['strict'] for e in entries.values())),
        decisions=dict(Counter(e['decision'] for e in entries.values())),
        candidates=dict(
            Counter(
                e['rule'] for e in pending if e['decision'] == 'same_build_candidate'
            )
        ),
        pendingFlags=dict(Counter(f for e in pending for f in e['flags'])),
        entries=entries,
    )


def replay(
    patched: Path,
    shadow: Path,
    pairs: Path,
    api_report: Path,
    obf_report: Path,
    output: Path,
    probe_classpath: str,
    reference: Path | None = None,
    *,
    window_evidence: bool = False,
    store_evidence: bool = False,
    review_formal: Path | None = None,
    review_candidates: bool = False,
    notes: list[list[str]] | None = None,
    risk_stock: Path | None = None,
    risk_candidate: Path | None = None,
) -> dict:
    patched, shadow, pairs = (p.resolve(strict=True) for p in (patched, shadow, pairs))
    sources = [patched, shadow, pairs, api_report.parent, obf_report.parent]
    require(not review_candidates or review_formal is not None, 'Missing formal input')
    if risk_stock is not None or risk_candidate is not None:
        require(
            review_candidates and risk_stock is not None and risk_candidate is not None,
            'Risk screening needs both RC9 inputs and candidate review',
        )
        assert risk_stock is not None and risk_candidate is not None
        risk_stock, risk_candidate = (
            risk_stock.resolve(strict=True),
            risk_candidate.resolve(strict=True),
        )
        sources.extend([risk_stock, risk_candidate])
    scopes = {}
    for scope, filename in notes or []:
        require(scope in review_packets._REVIEW, f'Unknown review scope: {scope}')
        require(
            review_formal is not None and scope not in scopes,
            'Missing formal input or duplicate review scope',
        )
        require(
            review_candidates or scope not in review_packets._CANDIDATES,
            'Candidate notes require --review-candidates',
        )
        scopes[scope] = Path(filename).resolve(strict=True)
    if review_formal is not None:
        require(
            window_evidence and store_evidence,
            'Review requires window and store evidence',
        )
        review_formal = review_formal.resolve(strict=True)
        sources.append(review_formal.parent)
    if reference is not None:
        sources.append(reference.parent)
    proposals = (
        review_notes.proposed_sites(scopes['candidate_pending'])
        if 'candidate_pending' in scopes
        else None
    )
    output = isolated_output(output, *sources)
    cp = keyboard._classpath(*(Path(p) for p in probe_classpath.split(os.pathsep)))
    links = origins.crosswalk(read_json(shadow / 'paratranz-v3-keys.provisional.json'))
    jars = {}
    ledger = review_packets.ledger(review_formal, links) if review_formal else {}
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        for jar, report in ((API, api_report), (OBF, obf_report)):
            rows = origins.verify_jar(shadow, read_json(report), jar, links)
            data = _jar(Path(tmp), cp, patched, shadow, pairs, jar, rows)
            if window_evidence:
                data['windows'] = site_windows.compare(
                    Path(tmp),
                    cp,
                    patched / jar,
                    shadow / 'result' / jar,
                    rows,
                    data,
                    include_sites=review_formal is not None,
                )
            if store_evidence:
                subset = site_stores.select(rows, data['entries'])
                data['stores'] = site_stores.compare(
                    Path(tmp),
                    cp,
                    patched / jar,
                    shadow / 'result' / jar,
                    _requests(subset),
                    subset,
                )
            if review_formal is not None:
                data['review'] = review_packets.build(
                    Path(tmp),
                    cp,
                    shadow,
                    review_formal,
                    jar,
                    ledger,
                    rows,
                    data,
                    include_candidates=review_candidates,
                    proposals=proposals,
                )
                if risk_stock is not None and risk_candidate is not None:
                    data['risk'] = candidate_risk.build(
                        Path(tmp),
                        cp,
                        review_formal,
                        risk_stock,
                        risk_candidate,
                        jar,
                        data,
                    )
            jars[jar] = data
    audit = dict(
        mode='same_build_evidence_only',
        version=site_pairs._VERSION,
        platform='windows',
        crossVersion='not_assessed',
        releaseReady=False,
        writes=0,
        jars=jars,
    )
    if scopes:
        audit['advisoryNotes'] = {
            scope: review_notes.validate(jars, scope, path)
            for scope, path in scopes.items()
        }
    raw = _encode(audit)
    if reference is not None:
        require(reference.read_bytes() == raw, 'Bulk evidence drift')
    publish_report(output, 'report.json', raw)
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (
        'patched',
        'shadow',
        'pairs',
        'api-report',
        'obf-report',
        'output',
        'reference',
    ):
        parser.add_argument('--' + flag, type=Path, required=flag != 'reference')
    parser.add_argument('--risk-stock', type=Path)
    parser.add_argument('--risk-candidate', type=Path)
    parser.add_argument('--review-formal', type=Path)
    parser.add_argument('--review-candidates', action='store_true')
    parser.add_argument('--notes', action='append', nargs=2, metavar=('SCOPE', 'FILE'))
    parser.add_argument('--store-evidence', action='store_true')
    parser.add_argument('--window-evidence', action='store_true')
    parser.add_argument('--probe-classpath', required=True)
    audit = replay(**vars(parser.parse_args()))
    for jar, data in audit['jars'].items():
        print(jar, data['decisions'], data['candidates'], data['pendingFlags'])
        if 'review' in data:
            print(jar, data['review']['counts'])
        if 'stores' in data:
            print(jar, data['stores']['counts'])
        if 'windows' in data:
            print(jar, data['windows']['counts'])


if __name__ == '__main__':
    main()
