"""An in-memory Windows shadow chain. No catalog persistence or release IDs."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from para_tranz.temporary_scripts.audit_rc9_jar_transition import (
    JARS,
    NONORDINARY,
    require,
)

from .transfer import _jar, decide

_RETIRED = {'retired_use', 'retired_save'}


@dataclass(frozen=True)
class Revision:
    jar: str
    next_id: int
    states: Mapping[str, str]

    def check_bindings(self, keys: set[str]) -> None:
        """Read-only consumers get no counter mutation or allocation operation."""
        expected = {k for k, state in self.states.items() if state == 'ordinary'}
        require(keys == expected, f'Unknown or missing binding: {self.jar}')


class ShadowChain:
    """Only the latest revision in this rehearsal can advance, even on a no-op."""

    def __init__(self, catalog: dict):
        jar = catalog['jar']
        require(
            jar in JARS
            and type(catalog['schema']) is int
            and catalog['schema'] == 1
            and catalog['status'] == 'provisional_shadow_only'
            and catalog['target'] == '0.98a-RC8'
            and catalog['platform'] == 'windows',
            'Expected the RC8 Windows shadow seed',
        )
        counter = catalog['nextEntryId']
        require(
            type(counter) is int and 1 <= counter <= 1_000_000, 'Invalid nextEntryId'
        )
        states = {}
        require(isinstance(catalog['sites'], dict), 'Expected local site IDs')
        for local in catalog['sites']:
            key = f'{jar}#{local}'
            require(
                isinstance(local, str) and _jar(key) == jar and int(local) < counter,
                f'Invalid history or counter: {key}',
            )
            states[key] = 'ordinary'
        self._head = Revision(jar, counter, MappingProxyType(states))

    @property
    def head(self) -> Revision:
        return self._head

    def advance(
        self, base: Revision, dispositions: dict[str, str], additions: int
    ) -> tuple[str, ...]:
        """Allocate consecutive numbers once; never fill a historical gap."""
        self._head, keys = self._project(base, dispositions, additions)
        return keys

    def _project(
        self, base: Revision, dispositions: dict[str, str], additions: int
    ) -> tuple[Revision, tuple[str, ...]]:
        require(base is self.head, 'Stale or foreign Windows revision')
        require(
            dispositions.keys() == base.states.keys(), 'Incomplete or foreign history'
        )
        require(
            set(dispositions.values()) <= NONORDINARY | {'ordinary', 'absent'},
            'Unknown disposition',
        )
        for key, old in base.states.items():
            if old in _RETIRED:
                require(dispositions[key] == old, f'Retired identity reused: {key}')
        require(type(additions) is int and additions >= 0, 'Invalid addition count')
        end = base.next_id + additions
        require(end <= 1_000_000, 'Jar ID space exhausted')
        keys = tuple(f'{base.jar}#{n:06d}' for n in range(base.next_id, end))
        updated = dispositions | dict.fromkeys(keys, 'ordinary')
        return Revision(base.jar, end, MappingProxyType(updated)), keys

    def move_to(
        self,
        base: Revision,
        source: dict,
        destination: 'ShadowChain',
        target_base: Revision,
        original: str,
    ) -> dict:
        """One controlled move: reject both changes if either projection fails."""
        key = source['key']
        require(
            base.jar != target_base.jar and base.states.get(key) == 'ordinary',
            'Expected an ordinary source in a different Jar',
        )
        old, _ = self._project(base, dict(base.states) | {key: 'absent'}, 0)
        new, (target,) = destination._project(target_base, dict(target_base.states), 1)
        row = decide(source, target, original, relation='cross_jar', safe=False)
        self._head, destination._head = old, new
        return row
