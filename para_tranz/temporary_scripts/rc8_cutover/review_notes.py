"""Check offline review coordinates against a fresh replay, not prose validity."""

from pathlib import Path

from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

from .rehearse import _encode
from .review_packets import _CANDIDATES, _REVIEW

_FIELDS = {
    'evidence8',
    'evidence9',
    'counterexample',
    'recommendation',
    'translation_review',
    'missing',
}


def _site(site: dict) -> list:
    return [
        site[k]
        for k in ('owner', 'method', 'descriptor', 'ordinal', 'original', 'draft')
    ]


def _terminals(evidence: dict) -> list:
    return [
        [edge['use'], edge['operand'], edge['consumer'], edge['merged']]
        for edge in evidence['edges']
        if edge['forward_to'] is None
    ]


def context(data: dict, key: str) -> dict:
    """Pin both builds without duplicating call graphs or authorizing a site."""
    task = data['review']['entries'][key]
    result = dict(
        rc8=_site(task['source']),
        oldOffset=task['sourcePhysical']['legacyOffset'],
        disposition=task['disposition'],
    )
    if task['target'] is not None:
        result.update(
            rc9=_site(task['target']),
            hold=task['hold'],
            group=task['group'],
            flags=task['targetFlags'],
            ledgerDraftDiffers=task['ledgerDraftDiffers'],
        )
    else:
        result['unbound'] = task['dispositionEvidence']
    if key in data['stores']['entries']:
        result.update(
            store8=data['stores']['entries'][key], store9=task.get('targetStore')
        )
    if task['reason'] != 'no_consumer_review':
        source = data['entries'][key]
        result.update(
            anchors=[source['left'], source['right']],
            flags8=source['flags'],
            terminals8=_terminals(source['evidence']),
        )
        if task['target'] is not None:
            result['terminals9'] = _terminals(task['targetUses'])
    if task['reason'] in _CANDIDATES:
        result['candidateWindow'] = data['windows']['entries'][key]
    if task['reason'] == 'candidate_group':
        review = data['review']
        entries = review['entries']
        result['companions9'] = {
            member: _site(
                entries[member]['target']
                if member in entries
                else review['groupCompanions'][member]
            )
            for member in task['group']['members']
            if member != key
        }
    if task['reason'] == 'candidate_pending':
        result['observed9'] = data['review']['observations'][key]
    if task['reason'] == 'window_tie':
        result['competingLoads'] = data['windows']['entries'][key]['competingLoads']
    return result


def proposed_sites(path: Path) -> dict:
    """Only the coordinates are inputs. The probe independently derives usage."""
    rows = read_json(path)
    require(isinstance(rows, dict), 'Invalid pending reviews')
    result = {}
    for key, row in rows.items():
        for field in ('context', 'observed9', 'physical'):
            require(isinstance(row, dict) and field in row, f'Missing {field}: {key}')
            row = row[field]
        result[key] = row
    return result


def validate(jars: dict, scope: str, path: Path) -> dict:
    """Scope is selected by the caller, never by the review file itself."""
    require(scope in _REVIEW, f'Unknown review scope: {scope}')
    expected = {}
    for jar, data in jars.items():
        for key, task in data['review']['entries'].items():
            if task['reason'] != scope:
                continue
            require(
                key.startswith(jar + '#') and key not in expected,
                f'Wrong review Jar: {key}',
            )
            expected[key] = context(data, key)
    rows = read_json(path)
    require(
        bool(expected) and isinstance(rows, dict) and rows.keys() == expected.keys(),
        f'Wrong review inventory: {scope}',
    )
    seen = set()
    for key, row in rows.items():
        require(
            isinstance(row, dict) and row.keys() == _FIELDS | {'context'},
            f'Wrong review fields: {key}',
        )
        require(
            _encode(row['context']) == _encode(expected[key]),
            f'Review context drift: {key}',
        )
        require(
            all(isinstance(row[f], str) and row[f].strip() for f in _FIELDS),
            f'Empty review: {key}',
        )
        pair = row['evidence8'].strip(), row['evidence9'].strip()
        require(pair not in seen, f'Repeated evidence pair: {key}')
        seen.add(pair)
    return {k: {f: r[f] for f in _FIELDS} for k, r in rows.items()}
