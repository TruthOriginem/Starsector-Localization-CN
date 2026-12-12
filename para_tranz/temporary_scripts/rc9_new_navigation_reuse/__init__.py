"""RC9 new-key navigation reuse verification, stage:1 export, and replay package."""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORT_ATTRS = frozenset(
    {
        'build_review_checklist',
        'build_review_strings',
        'build_stage1_strings',
        'export_navigation_reuse',
    }
)
_GUARD_ATTRS = frozenset(
    {
        'EXPECTED_APPROVED_COUNT',
        'EXPECTED_HOLD_COUNT',
        'EXPECTED_LOCKED_COUNT',
        'EXPECTED_TOTAL_COUNT',
        'HISTORICAL_LOCKED_KEYS',
        'MANIFEST_PATH',
        'LineMapping',
        'NavigationHoldEntry',
        'NavigationReuseEntry',
        'NavigationReuseManifest',
        'approvals',
        'audit_candidate',
        'derive_translation_from_donor',
        'load_manifest',
        'verify_disjoint_and_locks',
        'verify_overlay',
        'verify_reuse_sources',
    }
)
_REPLAY_ATTRS = frozenset({'replay'})

__all__ = sorted(_EXPORT_ATTRS | _GUARD_ATTRS | _REPLAY_ATTRS)


def __getattr__(name: str) -> Any:
    if name in _EXPORT_ATTRS:
        return getattr(import_module('.export', __name__), name)
    if name in _GUARD_ATTRS:
        return getattr(import_module('.guards', __name__), name)
    if name in _REPLAY_ATTRS:
        return getattr(import_module('.replay', __name__), name)
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
