"""Rehearse a counterfactual RC8-to-RC9 Windows chain, without issuing IDs."""

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from para_tranz.temporary_scripts.audit_rc9_jar_transition import (
    JARS,
    audit_jar,
    load_ledgers,
    read_json,
    require,
)
from para_tranz.temporary_scripts.legacy_v3_snapshot import (
    export_snapshot,
    import_snapshot,
)

from .lifecycle import ShadowChain
from .rekey import replay
from .transfer import decide


def _trial_import(work: Path, rows: list[dict]) -> None:
    source, output = work / 'trial.json', work / 'trial.tsv'
    source.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
    percent = work / 'literal-percent.tsv'
    import_snapshot(
        work / 'manifest.tsv',
        source,
        output,
        literal_percent_sites=percent if percent.exists() else None,
        review_groups=work / 'groups.tsv',
    )
    require(output.read_bytes() == b'', 'Unexpected state transfer')


def _shadow_rows(
    shadow: Path, jar: str, work: Path, aliases: dict[str, str], audit: dict
) -> list[dict]:
    # The shadow is a draft, not an approved platform snapshot. Never infer a
    # reviewed use from equal text or from a successful historical preview.
    old = work / 'rc8.json'
    export_snapshot(
        shadow / f'{jar}.draft-writes.tsv',
        old,
        reference_version='0.98a-RC8',
        include_drafts=True,
    )
    sources = {r['key']: r for r in read_json(old)}
    rows = []
    changed = set(audit['changed_original_preview'] + audit['changed_original_held'])
    fresh = set(aliases.values())
    for target in read_json(work / 'draft.json'):
        key = target['key']
        source = None if key in fresh else sources[key]
        relation = (
            'new' if source is None else 'same_use' if key in changed else 'unresolved'
        )
        row = decide(
            source,
            key,
            target['original'],
            relation=relation,
            safe=False,
        )
        expected = (
            'fresh' if key in fresh else 'changed_source' if key in changed else 'hold'
        )
        require(
            row['decision'] == expected
            and row['stage'] == 0
            and not row['translation'],
            f'Unexpected transfer: {key}',
        )
        rows.append(row)
    require(
        {r['key'] for r in rows if r['decision'] == 'changed_source'} == changed,
        'Changed originals drift',
    )
    return rows


def _reject_foreign(work: Path, rows: list[dict], key: str, foreign: str) -> None:
    # Keep even the original and draft unchanged: ownership alone must reject it.
    mutant = [r if r['key'] != key else r | {'key': foreign} for r in rows]
    output = work / 'trial.tsv'
    sentinel = b'previous output\n'
    output.write_bytes(sentinel)
    try:
        _trial_import(work, mutant)
    except ValueError as exc:
        if not str(exc).endswith(f'unknown key {foreign!r}'):
            raise
    else:
        raise ValueError(f'Foreign key accepted: {foreign}')
    require(output.read_bytes() == sentinel, 'Failed import changed previous output')


def rehearse(shadow: Path, formal: Path) -> dict:
    history, additions = load_ledgers(formal)
    results, snapshots = {}, {}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for jar in JARS:
            audit = audit_jar(shadow, formal, jar, history, additions, root)
            chain = ShadowChain(read_json(shadow / f'{jar}.sites.json'))
            seed = chain.head
            states = {key: history[key][0] for key in seed.states}
            new = chain.advance(seed, states, len(audit['additions']))
            aliases = dict(zip(audit['additions'], new, strict=True))
            work = root / jar
            work.mkdir()
            comparison = replay(formal, jar, aliases, work)
            require(
                comparison['writes'] == audit['preview_writes'], 'Preview count drift'
            )
            rows = _shadow_rows(shadow, jar, work, aliases, audit)
            chain.head.check_bindings({r['key'] for r in rows})
            _trial_import(work, rows)
            snapshots[jar] = rows
            results[jar] = dict(
                previous_next=seed.next_id,
                simulated_next=chain.head.next_id,
                history=audit['history'],
                identities=len(chain.head.states),
                aliases=aliases,
                preview_comparison=comparison,
                decisions=dict(Counter(r['decision'] for r in rows)),
                transfer_writes=0,
            )
        api, obf = JARS
        local_ids = [{r['key'].split('#')[1] for r in snapshots[jar]} for jar in JARS]
        common = set.intersection(*local_ids)
        collisions = {k.split('#')[1] for k in results[obf]['aliases'].values()}
        require(
            bool(collisions) and collisions <= common,
            'Expected both Jar owners for simulated OBF numbers',
        )
        for number in sorted(collisions):
            for jar, other in ((api, obf), (obf, api)):
                _reject_foreign(
                    root / jar, snapshots[jar], f'{jar}#{number}', f'{other}#{number}'
                )
    return dict(
        release_ready=False,
        scenario='provisional_windows_shadow_only',
        jars=results,
        shared_local_numbers=len(common),
        foreign_key_rejections=2 * len(collisions),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shadow', type=Path, required=True)
    parser.add_argument('--formal', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(rehearse(args.shadow, args.formal), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
