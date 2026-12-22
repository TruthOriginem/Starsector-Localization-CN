"""Screen the ordinary tail on real Windows RC9 inputs. No binding or approval."""

from collections import Counter, defaultdict
from pathlib import Path

from para_tranz.temporary_scripts import legacy_v3_snapshot as v3_snapshot
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require

from . import format_uses, keyboard, review_packets, site_windows
from .rehearse import API, OBF

# Stock and post-display string inventories for this Windows build only.
_COUNTS = {API: (31868, 31917, 485), OBF: (21037, 21349, 672)}
_UI = 'com/fs/starfarer/api/ui/'
_LABEL = f'L{_UI}LabelAPI;'
_TEXT = 'Ljava/lang/String;'
_PANEL = 'com/fs/starfarer/api/campaign/TextPanelAPI'
_DISPLAY = {
    f'{_UI}TooltipMakerAPI#addPara#({_TEXT}F){_LABEL}': 'paragraph',
    f'{_UI}TooltipMakerAPI#addPara#({_TEXT}Ljava/awt/Color;F){_LABEL}': 'paragraph',
    f'{_UI}TooltipMakerAPI#addTitle#({_TEXT}){_LABEL}': 'title',
    f'{_PANEL}#addParagraph#({_TEXT}){_LABEL}': 'paragraph',
}


def _screen(
    task: dict, source: dict, window: dict, matches: list[int], held: bool
) -> tuple[str | None, list[str]]:
    old, new = source['evidence'], task['targetUses']
    reasons = set(source['flags'] + task['targetFlags'] + old['flags'] + new['flags'])
    if held:
        reasons.add('quarantine')
    if task['ledgerDraftDiffers']:
        reasons.add('ledger_draft')
    if source['occurrences'] != 1 or len(matches) != 1 or window['matches'] != 1:
        reasons.add('competition')
    if old.get('sharedOperandWith') or new.get('sharedOperandWith'):
        reasons.add('shared_operand')
    if old['edges'] != new['edges']:
        reasons.add('consumer_drift')
    text = task['source']
    if not text['draft'].strip() or set('%{}<>$[]\\\r\n') & set(
        text['original'] + text['draft']
    ):
        reasons.add('format')
    for edge in old['edges'] + new['edges']:
        if edge['consumer'].startswith('java/lang/String#contains#'):
            reasons.add('string_predicate')
        if edge['merged']:
            reasons.add('merged')
    usage = None
    if len(new['edges']) == 1:
        edge = new['edges'][0]
        if (
            edge['operand'] == 1
            and edge['forward_to'] is None
            and edge['start'] == text['ordinal']
        ):
            usage = _DISPLAY.get(edge['consumer'])
    if usage is None:
        reasons.add('outside_direct_display')
    return usage, sorted(reasons)


def _sample(entries: dict) -> list[str]:
    # Round-robin across display uses, then methods; stable keys break ties.
    buckets = defaultdict(lambda: defaultdict(list))
    for key, row in sorted(entries.items()):
        if not row['risks']:
            buckets[row['usage']][tuple(row['method'])].append(key)
    count = sum(len(keys) for methods in buckets.values() for keys in methods.values())
    if count < 10:  # A single sample would exceed the 10% cap.
        return []
    queues = []
    for _, methods in sorted(buckets.items()):
        queues.append(
            [
                key
                for _, _, key in sorted(
                    (i, method, k)
                    for method, keys in methods.items()
                    for i, k in enumerate(keys)
                )
            ]
        )
    ranked = sorted(
        (i, group, k) for group, keys in enumerate(queues) for i, k in enumerate(keys)
    )
    return [k for _, _, k in ranked[: count // 10]]


def _readback(
    work: Path, cp: str, jar: str, root: Path, suffix: str, count: int
) -> dict:
    archive = root / jar
    require(archive.resolve(strict=True) == archive, f'Wrong {suffix} path: {jar}')
    output = work / f'{jar}.{suffix}.tsv'
    keyboard._java(work, cp, site_windows._SCANNER, str(archive), str(output))
    return site_windows._read(output, count)


def _position(task: dict) -> tuple:
    return tuple(task['physical'][f] for f in ('owner', 'method', 'descriptor', 'ldc'))


def _inspect(
    tasks: dict, jar: str, stock: dict, candidate: dict, removed: set[str]
) -> dict:
    locations = {}
    by_text = defaultdict(list)
    for pos, (literal, _) in stock.items():
        by_text[pos[:3], literal].append(pos[-1])
    for key, task in tasks.items():
        pos = _position(task)
        src = task['source']
        require(
            key.startswith(jar + '#')
            and src['key'] == key
            and src == task['target']
            and task['disposition'] == 'ordinary'
            and task['hold'] is None
            and task['group'] is None
            and task['reviewedLiteral'] == src['draft']
            and not task['authorizeWrite']
            and not task['inherit'],
            f'Invalid ordinary candidate: {key}',
        )
        actual = src['original'] if key in removed else src['draft']
        require(
            pos not in locations
            and pos in stock
            and pos in candidate
            and stock[pos][0] == src['original']
            and candidate[pos][0] == actual,
            f'Invalid RC9 readback: {key}',
        )
        locations[pos] = sorted(by_text[pos[:3], src['original']])
    return locations


def _trace(work: Path, cp: str, archive: Path, scan: dict, positions: list) -> dict:
    # Probe all competing loads, including unmanaged positions. These request
    # labels are local to the probe, not ParaTranz IDs or mapping proposals.
    requests, literals, lookup = {}, {}, {}
    for i, pos in enumerate(positions, 1):
        require(pos in scan, f'Missing competing position: {pos}')
        label = f'{archive.name}#{i:06d}'
        lookup[label] = pos
        requests[label] = dict(
            zip(('owner', 'method', 'descriptor', 'ldc'), pos, strict=True)
        )
        literals[label] = {'translation': scan[pos][0]}
    trace = format_uses._probe(cp, archive, work, requests, literals)
    uses = format_uses.parse_uses(trace, requests, include_edges=True)
    return {lookup[k]: u['edges'] for k, u in uses.items()}


def _check_delta(sealed: dict, candidate: dict, restored: dict, inverse: dict) -> None:
    # Compare even the unselected rivals: the same consumer can serve two branches.
    expected = sealed.copy()
    seen = set()
    for key, site in restored.items():
        pos = _position({'physical': review_packets._request(site, inverse)})
        require(
            pos not in seen and pos in sealed and sealed[pos][0] == site.draft,
            f'Invalid withdrawn location: {key}',
        )
        seen.add(pos)
        expected[pos] = (site.original, sealed[pos][1])
    require(
        expected == candidate, 'Unexpected RC9 literal or instruction window change'
    )


def build(
    work: Path,
    cp: str,
    formal: Path,
    stock_root: Path,
    candidate_root: Path,
    jar: str,
    data: dict,
) -> dict:
    tasks = {
        k: t
        for k, t in data['review']['entries'].items()
        if t['reason'] == 'candidate_other'
    }
    raw_count, output_count, task_count = _COUNTS[jar]
    require(len(tasks) == task_count, f'Wrong scope: {jar}')
    name = f'writes/{jar}.writes.tsv'
    previous = v3_snapshot._read_manifest(review_packets._sealed(formal, name))
    writes = v3_snapshot._read_manifest(candidate_root / name)
    require(
        bool(writes) and all(previous.get(k) == v for k, v in writes.items()),
        f'Unexpected candidate writes: {jar}',
    )
    removed = previous.keys() - writes.keys()
    stock = _readback(work, cp, jar, stock_root, 'stock9', raw_count)
    output = candidate_root / 'reviewed'
    require(not (stock_root / jar).samefile(output / jar), 'Identical risk inputs')
    candidate = _readback(work, cp, jar, output, 'candidate9', output_count)
    sealed = _readback(work, cp, jar, formal / 'reviewed', 'sealed9', output_count)
    inverse = review_packets._inverse(
        work, review_packets._sealed(formal, f'{jar}.tiny')
    )
    _check_delta(sealed, candidate, {k: previous[k] for k in removed}, inverse)
    matches = _inspect(tasks, jar, stock, candidate, removed)
    positions = sorted({(*p[:3], i) for p, ords in matches.items() for i in ords})
    before = _trace(work, cp, stock_root / jar, stock, positions)
    after = _trace(work, cp, output / jar, candidate, positions)
    require(before == after, f'RC9 consumption drift: {jar}')
    entries: dict[str, dict] = {}
    for key, task in tasks.items():
        pos = _position(task)
        require(
            before[pos] and before[pos] == task['targetUses']['edges'],
            f'RC9 path drift: {key}',
        )
        usage, risks = _screen(
            task,
            data['entries'][key],
            data['windows']['entries'][key],
            matches[pos],
            key in removed,
        )
        if stock[pos][1] != candidate[pos][1]:
            risks = sorted([*risks, 'rc9_window_drift'])
        entries[key] = dict(
            method=list(pos[:3]),
            usage=usage,
            risks=risks,
            observed=candidate[pos][0],
            competitors=[
                dict(ordinal=i, observed=candidate[place][0], edges=before[place])
                for i in matches[pos]
                if (place := (*pos[:3], i)) != pos
            ],
            inherit=False,
            authorizeWrite=False,
        )
    sample = _sample(entries)
    low = sum(not row['risks'] for row in entries.values())
    require(
        not low or 5 * low <= 100 * len(sample) <= 10 * low,
        f'Insufficient sampling pool: {jar}',
    )
    return dict(
        entries=entries,
        withdrawn=sorted(removed),
        lowRisk=low,
        sample=sample,
        escalated=len(entries) - low,
        riskCounts=dict(Counter(f for row in entries.values() for f in row['risks'])),
    )
