"""Pure translation transfer decisions for the RC9 Jar ID lifecycle."""

from para_tranz.temporary_scripts.legacy_v3_snapshot import _KEY, _STAGES

_RELATIONS = {'same_use', 'changed_use', 'cross_jar', 'new', 'unresolved'}


def _text(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f'{name} must be a string')
    try:
        value.encode('utf-8', errors='strict')
    except UnicodeEncodeError as exc:
        raise ValueError(f'{name} must be valid UTF-8') from exc
    return value


def _jar(key: object) -> str:
    key = _text(key, 'key')
    match = _KEY.fullmatch(key)
    if match is None or not key.isprintable() or key.endswith('#000000'):
        raise ValueError(f'invalid key: {key!r}')
    return match[1]


def decide(
    source: dict | None,
    target_key: str,
    original: str,
    *,
    relation: str,
    safe: bool,
) -> dict:
    """Decide one target row; ownership history and ID allocation are external."""
    target_jar = _jar(target_key)
    original = _text(original, 'original')
    if not isinstance(relation, str) or relation not in _RELATIONS:
        raise ValueError('invalid relation')
    if type(safe) is not bool:
        raise ValueError('safe must be a boolean')

    result = {
        'key': target_key,
        'original': original,
        'translation': '',
        'stage': 0,
        'decision': 'fresh',
    }
    if relation == 'new':
        if source is not None:
            raise ValueError('new requires no source row')
        return result

    if not isinstance(source, dict):
        raise ValueError('relation requires a source row')
    if not {'key', 'original', 'translation', 'stage'} <= source.keys():
        raise ValueError('source row is missing required fields')
    source_key = source['key']
    source_jar = _jar(source_key)
    source_original = _text(source['original'], 'source original')
    translation = _text(source['translation'], 'source translation')
    stage = source['stage']
    if type(stage) is not int or stage not in _STAGES:
        raise ValueError('invalid stage')

    same_key = source_key == target_key
    same_jar = source_jar == target_jar
    if relation in {'same_use', 'unresolved'}:
        if not same_key:
            raise ValueError('relation requires the same full key')
        if relation == 'unresolved':
            result['decision'] = 'hold'
        elif source_original != original:
            result['decision'] = 'changed_source'
        elif safe:
            result.update(translation=translation, stage=stage, decision='inherit')
        else:
            result['decision'] = 'hold'
    elif relation == 'changed_use':
        if not same_jar or same_key:
            raise ValueError('changed_use requires different keys in the same Jar')
    elif same_jar:
        raise ValueError('cross_jar requires different Jars')
    return result
