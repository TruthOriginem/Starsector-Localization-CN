"""Closed field mappings for the Windows RC8 API shadow Tiny."""

# Explicit provisional numbers survive class reordering and new fields.
# Codex <clinit> stores for sites 006965–007005, verified against javap.
# The other groups are the static first arguments at the constructor call sites.
SITE_FIELDS = {
    'com/fs/starfarer/api/impl/codex/CodexDataV2': {
        'ALL_TYPES': 1,
        'ALL_DAMAGE_TYPES': 2,
        'HIGH_EXPLOSIVE': 3,
        'KINETIC': 4,
        'DAM_ENERGY': 5,
        'FRAGMENTATION': 6,
        'FRIGATES': 7,
        'DESTROYERS': 8,
        'CRUISERS': 9,
        'CAPITALS': 10,
        'COMBAT_SHIPS': 11,
        'PHASE_SHIPS': 12,
        'CARRIERS': 13,
        'CIVILIAN': 14,
        'SMALL': 15,
        'MEDIUM': 16,
        'LARGE': 17,
        'FIGHTER_WEAPON': 18,
        'BALLISTIC': 19,
        'MISSILE': 20,
        'ENERGY': 21,
        'HYBRID': 22,
        'COMPOSITE': 23,
        'SYNERGY': 24,
        'UNIVERSAL': 25,
        'BEAM': 26,
        'FIGHTER': 27,
        'BOMBER': 28,
        'INTERCEPTOR': 29,
        'OTHER': 30,
        'DMODS': 31,
        'INTRINSIC': 32,
        'PLANETS': 33,
        'STARS': 34,
        'GAS_GIANTS': 35,
        'HABITABLE': 36,
        'COLONY': 37,
        'AI_CORE': 38,
        'BLUEPRINTS': 39,
        'INDUSTRIES': 40,
        'STRUCTURES': 41,
    },
    'com/fs/starfarer/api/impl/SimulatorPluginImpl': {
        'AGGRO_DEFAULT': 42,
        'AGGRO_CAUTIOUS': 43,
        'AGGRO_STEADY': 44,
        'AGGRO_AGGRESSIVE': 45,
        'AGGRO_RECKLESS': 46,
        'AGGRO_NORMAL': 47,
        'AGGRO_DO_NOTHING': 48,
        'AGGRO_DEFENSES': 49,
        'AGGRO_STATIONARY': 50,
        'OFFICERS_CUSTOM_NONE': 51,
        'OFFICERS_CUSTOM_SOME': 52,
        'OFFICERS_CUSTOM_5': 53,
        'OFFICERS_CUSTOM_6': 54,
        'OFFICERS_NONE': 55,
        'OFFICERS_DEFAULT': 56,
        'OFFICERS_ALL': 57,
        'AI_CORES_NONE': 58,
        'AI_CORES_SOME': 59,
        'AI_CORES_GAMMA': 60,
        'AI_CORES_BETA': 61,
        'AI_CORES_ALPHA': 62,
        'AI_CORES_OMEGA': 63,
        'QUALITY_MAX_DMODS': 64,
        'QUALITY_SOME_DMODS': 65,
        'QUALITY_NO_DMODS': 66,
        'QUALITY_SOME_SDMODS': 67,
        'QUALITY_MANY_SMODS': 68,
        'INTEGRATE_CORES_ID': 78,
        'RANDOMIZE_VARIANTS_ID': 79,
    },
    'com/fs/starfarer/api/plugins/impl/CoreAutofitPlugin': {
        'USE_FROM_CARGO': 69,
        'USE_FROM_STORAGE': 70,
        'BUY_FROM_MARKET': 71,
        'BUY_FROM_BLACK_MARKET': 72,
        'UPGRADE': 73,
        'STRIP': 74,
        'ALWAYS_REINFORCED_HULL': 75,
        'ALWAYS_BLAST_DOORS': 76,
        'RANDOMIZE': 77,
    },
}


def with_site_fields(tiny: str) -> str:
    """Add stable temporary field identities to an unmodified, field-free Tiny."""
    lines = tiny.splitlines(keepends=True)
    positions: dict[str, int] = {}
    for index, line in enumerate(lines):
        parts = line.rstrip('\r\n').split('\t')
        if len(parts) > 1 and parts[0] == '' and parts[1] == 'f':
            raise ValueError('Tiny already contains a field mapping')
        if len(parts) >= 3 and parts[0] == 'c' and parts[1] in SITE_FIELDS:
            owner = parts[1]
            if owner in positions:
                raise ValueError(f'duplicate owner: {owner}')
            positions[owner] = index
    missing = SITE_FIELDS.keys() - positions.keys()
    if missing:
        raise ValueError(f'missing owners: {sorted(missing)}')

    additions: dict[int, str] = {}
    for owner, fields in SITE_FIELDS.items():
        index = positions[owner]
        line = lines[index]
        ending = '\r\n' if line.endswith('\r\n') else '\n'
        if not line.endswith(('\n', '\r')):
            raise ValueError(f'owner line has no line ending: {owner}')
        rows = []
        for field, number in fields.items():
            rows.append(f'\tf\tLjava/lang/String;\t{field}\tfield_{number:06d}{ending}')
        additions[index] = ''.join(rows)
    return ''.join(line + additions.get(index, '') for index, line in enumerate(lines))


def validate_site_fields(tiny: str, *, api: bool) -> None:
    """Allow legacy pairs or the complete reviewed assignment."""
    owner = ''
    found = []
    for line in tiny.splitlines():
        if line.startswith('c\t'):
            owner = line.split('\t')[1]
        elif line.startswith('\tf\t'):
            found.append((owner, line))
    if not found:
        return
    expected = [
        (owner, f'\tf\tLjava/lang/String;\t{field}\tfield_{number:06d}')
        for owner, fields in SITE_FIELDS.items()
        for field, number in fields.items()
    ]
    legacy = [
        row for row in expected if not row[1].endswith(('field_000078', 'field_000079'))
    ]
    if not api or sorted(found) not in (sorted(legacy), sorted(expected)):
        raise ValueError('Unexpected RC8 field mappings')
