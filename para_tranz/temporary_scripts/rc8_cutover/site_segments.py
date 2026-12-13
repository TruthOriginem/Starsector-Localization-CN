"""Same-method segment evidence for a single Jar; never authorizes a write."""

from bisect import bisect_left, bisect_right
from collections import defaultdict

from para_tranz.jar_loader import v3_sites


def segment_evidence(
    loads: list[v3_sites.Load], anchors: dict[str, v3_sites.Load]
) -> dict[tuple[tuple[str, str, str], int], tuple[str | None, str | None, int]]:
    """Return nearest other anchors and same-text count in their open interval.

    Loads must be a complete scan of one Jar. Anchor keys identify structural
    unique matches in that same scan; this function does not establish uniqueness.
    """
    jars = {key.split('#', 1)[0] for key in anchors if '#' in key}
    if len(jars) > 1:
        raise ValueError('Anchors from multiple Jars')
    locations = {}
    methods = defaultdict(list)
    for load in loads:
        if type(load.ordinal) is not int or not 0 <= load.ordinal <= 2_147_483_647:
            raise ValueError('Invalid load ordinal')
        location = load.method, load.ordinal
        if location in locations:
            raise ValueError(f'Duplicate load position: {location}')
        locations[location] = load
        methods[load.method].append(load)

    anchor_positions = {}
    for key, load in anchors.items():
        location = load.method, load.ordinal
        if location not in locations or locations[location] != load:
            raise ValueError(f'Anchor absent or misaligned: {key}')
        if location in anchor_positions:
            raise ValueError(f'Duplicate anchor position: {location}')
        anchor_positions[location] = key

    result = {}
    for method, items in methods.items():
        items.sort(key=lambda load: load.ordinal)
        points = [
            (load.ordinal, anchor_positions[method, load.ordinal])
            for load in items
            if (method, load.ordinal) in anchor_positions
        ]
        positions = [position for position, _ in points]
        texts = defaultdict(list)
        for load in items:
            texts[load.original].append(load.ordinal)
        for load in items:
            left_index = bisect_left(positions, load.ordinal) - 1
            right_index = bisect_right(positions, load.ordinal)
            left = points[left_index] if left_index >= 0 else None
            right = points[right_index] if right_index < len(points) else None
            matches = texts[load.original]
            start = bisect_right(matches, left[0]) if left else 0
            end = bisect_left(matches, right[0]) if right else len(matches)
            result[method, load.ordinal] = (
                left[1] if left else None,
                right[1] if right else None,
                end - start,
            )
    return result
