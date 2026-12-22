"""Verify the shadow Jar at rejected sites; terminal uses are evidence, not approval."""

import base64
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from para_tranz.temporary_scripts.audit_rc8_shadow_origins import require

from . import percent_uses, tooltip_arguments

_HEADER = 'key\tldc\tfrom\tuse\toperand\tconsumer\tforward_to\tmerged'
_MAIN = 'org.fossic.starsector.preprocessing.AuditRc8FormatUses'


def _index(value: str) -> int:
    require(
        value.isascii() and value.isdecimal() and str(int(value)) == value,
        'Invalid use index',
    )
    return int(value)


def parse_uses(
    text: str, reviews: dict[str, dict], *, include_edges: bool = False
) -> dict[str, dict]:
    lines = iter(text.splitlines())
    require(next(lines, None) == _HEADER, 'Unexpected use evidence header')
    edges = defaultdict(dict)
    unknown = set()
    for line in lines:
        key, ldc, start, use, arg, consumer, via, join = line.split('\t')
        require(
            key in reviews
            and _index(ldc) == reviews[key]['ldc']
            and key not in unknown,
            f'Invalid use site: {key}',
        )
        if (start, use, arg, consumer, via, join) == ('', '', '', 'unknown', '', ''):
            require(not edges[key], f'Conflicting use evidence: {key}')
            unknown.add(key)
            continue
        edge = _index(start), _index(use), _index(arg)
        require(
            edge not in edges[key]
            and join in {'true', 'false'}
            and consumer not in {'', 'unknown'},
            f'Invalid or duplicate edge: {key}',
        )
        edges[key][edge] = (consumer, _index(via) if via else None, join == 'true')
    require(edges.keys() == reviews.keys(), 'Missing use evidence')
    result: dict[str, dict] = {}
    shared = defaultdict(set)
    for key, graph in edges.items():
        site = reviews[key]
        reachable = {site['ldc']}
        while True:
            following = {
                via
                for (start, _, _), (_, via, _) in graph.items()
                if start in reachable and via is not None
            }
            if following <= reachable:
                break
            reachable.update(following)
        terminals = set()
        flags = {'unknown'} if key in unknown else set()
        snapshots = defaultdict(set)
        for (start, use, arg), (consumer, via, merged) in graph.items():
            require(start in reachable, f'Disconnected evidence: {key}')
            if merged:
                flags.add('merged')
            if consumer.startswith('java/lang/StringBuilder#'):
                flags.add('builder')
                # Builders are tracked by allocation, not by state at each read.
                if consumer.startswith('java/lang/StringBuilder#toString#'):
                    snapshots[start].add(use)
            if consumer.startswith('java/lang/String#format#'):
                flags.add('string_format')
            if consumer.startswith('java/lang/String#equals#'):
                flags.add('string_comparison')
            if consumer.startswith(
                (
                    'org/apache/log4j/Logger#',
                    'java/lang/RuntimeException#<init>#',
                    'com/fs/starfarer/api/util/RuleException#<init>#',
                )
            ):
                flags.add('diagnostic')
            if '#addParaWithMarkup#' in consumer:
                flags.add('markup')
            if via is None:
                terminals.add((use, arg, consumer))
                shared[
                    site['owner'],
                    site['method'],
                    site['descriptor'],
                    use,
                    arg,
                    consumer,
                ].add(key)
        if any(len(reads) > 1 for reads in snapshots.values()):
            flags.add('builder_multiple_reads')
        if not terminals:
            flags.add('no_terminal')
        elif len(terminals) > 1:
            flags.add('multiple_terminals')
        result[key] = dict(
            flags=sorted(flags),
            terminals=[
                dict(instruction=i, operand=n, consumer=c)
                for i, n, c in sorted(terminals)
            ],
        )
        if include_edges:
            result[key]['edges'] = [
                dict(
                    start=start,
                    use=use,
                    operand=arg,
                    consumer=c,
                    forward_to=via,
                    merged=join,
                )
                for (start, use, arg), (c, via, join) in sorted(graph.items())
            ]
        if percent_uses.rejected(site):
            result[key]['percentUse'] = percent_uses.classify(site, graph)
    peers = defaultdict(set)
    for group in shared.values():
        if len(group) > 1:
            for key in group:
                peers[key].update(group - {key})
    for key, others in peers.items():
        result[key]['sharedOperandWith'] = sorted(others)
    return result


def trace(
    classpath: str, jar: Path, work: Path, reviews: dict[str, dict], resolved: dict
) -> dict:
    if not reviews:
        return {'verifiedLoads': 0}
    uses = parse_uses(_probe(classpath, jar, work, reviews, resolved), reviews)
    targets = tooltip_arguments.select(reviews, uses)
    extra = {}
    if targets:
        selected = {key: reviews[key] for key in targets}
        text = _probe(
            classpath, jar, work, selected, resolved, mode='tooltip-arguments'
        )
        evidence = tooltip_arguments.parse_arguments(text, targets)
        for key, detail in evidence.items():
            uses[key]['tooltipArguments'] = detail
        extra['tooltipArguments'] = dict(
            Counter(
                detail.get('sample', detail['status']) for detail in evidence.values()
            )
        )
    details = {k: u['percentUse'] for k, u in uses.items() if 'percentUse' in u}
    if details:
        suffixes = {k: reviews[k] for k, d in details.items() if d['kind'] == 'suffix'}
        if suffixes:
            text = _probe(
                classpath, jar, work, suffixes, resolved, mode='percent-prefix'
            )
            prefixes = percent_uses.read_prefixes(text, suffixes)
            for key, prefix in prefixes.items():
                details[key]['prefix'] = prefix
                text = resolved[key]['translation']
                details[key]['translationStartsWithPercent'] = text.startswith('%')
        extra['percentUses'] = dict(
            Counter(d.get('prefix', d['kind']) for d in details.values())
        )
    for key, use in uses.items():
        reviews[key]['uses'] = use
    return dict(
        verifiedLoads=len(uses),
        flags=dict(Counter(f for u in uses.values() for f in u['flags'])),
        **extra,
        sharedOperand=sum('sharedOperandWith' in u for u in uses.values()),
    )


def _probe(
    classpath: str,
    jar: Path,
    work: Path,
    reviews: dict[str, dict],
    resolved: dict,
    *,
    mode: str = '',
    probe_class: str = _MAIN,
) -> str:
    name = mode.partition('-')[0] or 'format'
    request = work / f'{name}-sites.tsv'
    with request.open('w', encoding='utf-8', newline='\n') as out:
        for key, site in sorted(reviews.items()):
            payload = base64.b64encode(resolved[key]['translation'].encode()).decode(
                'ascii'
            )
            fields = [
                key,
                site['owner'],
                site['method'],
                site['descriptor'],
                str(site['ldc']),
                payload,
            ]
            require(
                not any(set(f) & set('\t\r\n') for f in fields),
                f'Invalid request: {key}',
            )
            out.write('\t'.join(fields) + '\n')
    run = subprocess.run(
        [
            'java',
            '-Dfile.encoding=UTF-8',
            f'-Djava.io.tmpdir={work}',
            '-cp',
            classpath,
            probe_class,
            str(jar),
            str(request),
            *(['--' + mode] if mode else []),
        ],
        stdout=subprocess.PIPE,
        check=True,
        timeout=180,
    )
    return run.stdout.decode('utf-8')
