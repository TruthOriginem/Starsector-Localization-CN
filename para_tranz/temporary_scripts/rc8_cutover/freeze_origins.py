"""Trace historical RC8 loads; these links never authorize translation writes.

The inputs are evidence, not class files: matching indices and text here do not
independently prove constant-pool contents or field identity.
"""


def _location(owner: str, load: dict) -> tuple:
    return owner, load['method'], load['descriptor'], load['instruction']


def trace(rows: dict[str, dict], pre: dict, by_old: dict[str, str]) -> dict[str, dict]:
    """Join each held legacy load to its unique post-decoupling proof load."""
    if pre.get('schema') != 1 or not isinstance(pre.get('classes'), dict):
        raise ValueError('invalid pre evidence')
    post = {}
    for key, row in rows.items():
        if row['oldKey'] != key or not isinstance(row['original'], str):
            raise ValueError(f'invalid row: {key}')
        for load in row['loads']:
            if row['status'] != 'candidate':
                raise ValueError(f'non-candidate post load: {key}')
            location = _location(row['class'], load)
            if location in post:
                raise ValueError(f'duplicate post location: {location}')
            if load['utf8Index'] != row['legacyUtf8Index']:
                raise ValueError(f'post index mismatch: {key}')
            post[location] = (key, row, load)

    result = {}
    used = set()
    for key, row in rows.items():
        status = row['status']
        if status not in ('missing', 'needs_special'):
            continue
        owner, index = row['class'], row['legacyUtf8Index']
        evidence = pre['classes'][owner]
        if evidence['hasPatchedClass'] is not True or row['loads']:
            raise ValueError(f'invalid held evidence: {key}')
        non_ldc = index in evidence['nonLdcUtf8']
        if non_ldc != (status == 'needs_special'):
            raise ValueError(f'non-load evidence mismatch: {key}')
        loads = [load for load in evidence['loads'] if load['utf8Index'] == index]
        if not loads:
            raise ValueError(f'no pre loads: {key}')
        sites = []
        for before in loads:
            location = _location(owner, before)
            if location in used or before['equivalentMethod'] is not True:
                raise ValueError(f'duplicate or unequal pre load: {key}')
            used.add(location)
            match = post.get(location)
            if match is None:
                raise ValueError(f'missing post load: {key}')
            target, target_row, after = match
            if (
                after['equivalentMethod'] is not True
                or after['utf8Index'] == index
                or target_row['original'] != row['original']
            ):
                raise ValueError(f'post evidence mismatch: {key}')
            sites.append(
                dict(
                    oldKey=target,
                    provisionalKey=by_old.get(target),
                    pre=before,
                    post=after,
                )
            )
        result[key] = dict(kind=status, sites=sites)
    return result
