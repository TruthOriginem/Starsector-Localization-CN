"""Offline triage of AuditReviewedLiteralUses output. Not a display allowlist."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from para_tranz.jar_loader.v3_snapshot import _read_manifest, _Site

HEADER = (
    'key\towner\tmethod\tdesc\tldc\tfrom\tuse\toperand\tconsumer\tforward_to\tmerged'
)
COMPARISONS = {
    'equals',
    'equalsIgnoreCase',
    'startsWith',
    'endsWith',
    'contains',
    'matches',
    'compareTo',
    'compareToIgnoreCase',
    'regionMatches',
    'contentEquals',
    'indexOf',
    'lastIndexOf',
}


FACTION_SETTERS = {
    f'com/fs/starfarer/campaign/Faction#{name}#(Ljava/lang/String;)V'
    for name in (
        'setDisplayNameWithArticleOverride',
        'setDisplayIsOrAreOverride',
        'setPersonNamePrefixAOrAnOverride',
    )
}


def classify(path: Path, writes: dict[str, _Site]) -> dict[str, list[str]]:
    physical = {}
    edges = defaultdict(set)
    unknown = set()
    faction_settings = set()
    terminals = defaultdict(set)
    merged = set()
    comparisons = set()
    emptiness = set()
    empty_arguments = set()
    with path.open(encoding='utf-8') as f:
        if f.readline().rstrip('\n') != HEADER:
            raise ValueError(f'Unexpected evidence header: {path}')
        for line in f:
            (
                key,
                owner,
                method,
                desc,
                ldc,
                source,
                use,
                operand,
                consumer,
                forward,
                join,
            ) = line.rstrip('\n').split('\t')
            identity = owner, method, desc, ldc
            if (
                key not in writes
                or ldc != str(writes[key].ordinal)
                or not all(identity)
                or physical.setdefault(key, identity) != identity
            ):
                raise ValueError(f'Unknown or inconsistent use site: {key}')
            edge = source, use, operand
            if key in unknown or edge in edges[key] or (not source and edges[key]):
                raise ValueError(f'Duplicate or conflicting use evidence: {key}')
            edges[key].add(edge)
            if (source, use, operand, consumer, forward, join) == (
                '',
                '',
                '',
                'unknown',
                '',
                '',
            ):
                unknown.add(key)
                continue
            if (
                join not in ('true', 'false')
                or not consumer
                or consumer == 'unknown'
                or not all(
                    i.isascii()
                    and i.isdecimal()
                    and (i == '0' or not i.startswith('0'))
                    for i in (source, use, operand, forward or '0')
                )
            ):
                raise ValueError(f'Invalid use edge: {key}')
            if join == 'true':
                merged.add(key)
            if forward:
                continue
            terminals[key].add((use, operand, consumer))
            if operand == '1' and consumer in FACTION_SETTERS:
                faction_settings.add(key)
            cls, _, name = consumer.partition('#')
            if cls != 'java/lang/String':
                continue
            op = name.partition('#')[0]
            if op in COMPARISONS:
                comparisons.add(key)
                if operand != '0' and not writes[key].draft:
                    empty_arguments.add(key)
            elif op in {'isBlank', 'isEmpty'}:
                emptiness.add(key)
    if (
        not writes
        or writes.keys() != physical.keys()
        or len(set(physical.values())) != len(writes)
    ):
        raise ValueError('Incomplete or duplicate physical site coverage')
    multiple = {key for key, uses in terminals.items() if len(uses) > 1}
    return dict(
        no_terminal=sorted(writes.keys() - terminals.keys()),
        multiple=sorted(multiple),
        merged=sorted(merged),
        comparisons=sorted(comparisons),
        multiple_comparisons=sorted(multiple & comparisons),
        emptiness=sorted(emptiness),
        empty_comparison_arguments=sorted(empty_arguments),
        faction_settings=sorted(faction_settings),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('writes', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    writes = _read_manifest(args.writes)
    flags = classify(args.evidence, writes)
    review = set().union(*flags.values())
    print(
        json.dumps(
            dict(
                writes=len(writes),
                review=len(review),
                counts={k: len(v) for k, v in flags.items()},
                keys=flags,
            ),
            indent=2,
        )
    )
    if review:
        parser.exit(
            2,
            f'{len(review)} sites need review; not cleared for automatic inheritance\n',
        )


if __name__ == '__main__':
    main()
