"""Read-only v3 site candidates. Structural matches never authorize a write."""

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .v3_catalog import _DESCRIPTOR, _KEY, _METHOD, _ORDINAL, _OWNER, _StableMethod
from .v3_snapshot import _decode, _unique_members

_USE = r'(?:[0-9]|[1-9][0-9]|1[0-9]{2}):[0-9]+:(?:true|false)'
_TYPE = r'\[*[BCDFIJSZTR]'
_CALL = re.compile(rf'\((?:{_TYPE})*\)(?:V|{_TYPE})')


def _flow(values: list, uses: list[str]) -> tuple[str, ...]:
    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        raise ValueError('Invalid flow evidence')
    direct = []
    for token in values:
        match = re.fullmatch(rf'([DF]):({_USE}):(.+)', token)
        if not match:
            raise ValueError('Malformed flow token')
        role, use, shape = match.groups()
        opcode = int(use.partition(':')[0])
        if 182 <= opcode <= 186:
            valid = _CALL.fullmatch(shape)
        elif 178 <= opcode <= 181:
            valid = re.fullmatch(_TYPE, shape)
        else:
            valid = shape == '-'
        if not valid:
            raise ValueError('Invalid consumer type shape')
        if role == 'D':
            direct.append(use)
    if sorted(direct) != uses or values != sorted(values) or (values and not direct):
        raise ValueError('Inconsistent direct and forwarded uses')
    return tuple(values)


def _enum_use(flow: tuple[str, ...] | None) -> bool:
    if not flow or len(flow) != 1:
        return False
    match = re.fullmatch(r'D:183:([0-9]+):false:\((TI.*)\)V', flow[0])
    if not match:
        return False
    position = int(match[1]) - 1  # Receiver is operand 0.
    arguments = re.findall(_TYPE, match[2])
    return 2 <= position < len(arguments) and arguments[position] == 'T'


def _argument_use(
    argument: object, flow: tuple[str, ...] | None, branch: object
) -> bool:
    if not isinstance(argument, str) or not flow or len(flow) != 1:
        return False
    if re.fullmatch(r'\$[A-Za-z][A-Za-z0-9_]*', argument):
        return flow[0] in ('D:185:2:false:(RR)R', 'D:185:2:false:(TRF)V')
    if branch is not None:
        return False
    if re.fullmatch('sim:[A-Z][A-Z0-9_]*', argument):
        return bool(re.fullmatch(r'D:183:[23]:false:\(TTT(?:T|ZTT)\)V', flow[0]))
    return (
        bool(re.fullmatch('deposit:[a-z][a-z0-9_]*', argument))
        and flow[0] == 'D:183:2:false:(TT)V'
    )


def _fields(value: object, names: str) -> dict:
    if not isinstance(value, dict) or value.keys() != set(names.split()):
        raise ValueError(f'Expected exactly these site fields: {names}')
    return value


def _field_use(field: object, flow: tuple[str, ...] | None) -> bool:
    if not isinstance(field, str) or not re.fullmatch(
        r'field_(?!000000)[0-9]{6}', field
    ):
        return False
    if not flow or len(flow) != 1:
        return False
    return (
        flow[0] == 'D:179:0:false:T'
        or bool(re.fullmatch(r'D:183:[23]:false:\(TTT(?:T|ZTT)\)V', flow[0]))
        or bool(re.fullmatch(r'D:183:[24]:false:\(TTZT\)V', flow[0]))
    )


def _stage_use(
    stage: object, flow: tuple[str, ...] | None, *, tutorial: bool = False
) -> bool:
    if not isinstance(stage, str) or not re.fullmatch('[A-Z][A-Z0-9_]*', stage):
        return False
    if not flow or len(flow) not in (1, 3):
        return False
    sinks = (
        '185:1:false:(TF)R',
        '185:1:false:(TRF)R',
        '185:1:false:(TFR[T)R',
    )
    if not tutorial:
        sinks += ('184:0:false:(TRRF)V',)
    if len(flow) == 1:
        return flow[0].removeprefix('D:') in sinks
    return (
        flow[0] in ('D:183:1:false:(T)V', 'D:182:1:false:(T)R')
        and flow[1] == 'F:182:0:false:()T'
        and flow[2].removeprefix('F:') in sinks
    )


def _event_use(
    flow: tuple[str, ...] | None, before: tuple[int, ...], after: tuple[int, ...]
) -> bool:
    if flow == ('D:83:2:false:-',):
        # String[1], dup, index zero, LDC, AASTORE, invokeinterface.
        return before[-4:] == (4, 189, 89, 3) and after[:2] == (83, 185)
    return flow in (('D:185:1:false:(TFR[T)R',), ('D:185:1:false:(TFRR[T)R',))


def _patrol_use(
    action: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
) -> bool:
    if not isinstance(action, str):
        return False
    side, _, role = action.partition(':')
    if side not in ('pirate', 'regular'):
        return False
    if role in ('prepare', 'travel', 'patrol', 'standDown'):
        return flow == ('D:176:0:false:-',) and after[:1] == (176,)
    return (
        role in ('travelTo', 'objective', 'jumpPoint', 'market', 'returnTo')
        and before[-2:] == (187, 89)
        and after[:5] == (183, 25, 182, 182, 176)
        and flow == ('D:183:1:false:(T)V', 'F:176:0:false:-', 'F:182:0:false:()T')
    )


# Only the twelve complete arrays in the Windows RC8 initializer are supported.
_VIP_POOLS = {
    f'{faction}:{field}:{size}': {str(i) for i in range(size)}
    for faction, sizes in {
        'all': (6, 7),
        'luddic_church': (4, 12),
        'hegemony': (1, 7),
        'tritachyon': (1, 5),
        'persean': (1, 7),
        'pirates': (2, 6),
    }.items()
    for field, size in zip(('subjects', 'events'), sizes, strict=True)
}


def _vip_use(
    address: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
) -> bool:
    if not isinstance(address, str) or flow != ('D:83:2:false:-',):
        return False
    pool, _, slot = address.rpartition(':')
    return (
        slot in _VIP_POOLS.get(pool, set())
        and len(before) >= 2
        and before[-2] == 89  # DUP, constant index, LDC, AASTORE
        and (before[-1] in (16, 17) or (int(slot) <= 5 and before[-1] == 3 + int(slot)))
        and after[:1] == (83,)
    )


_FACTION_POOL = 'faction:78'
# Real slots with no RC8 v2 entry. Check but never claim them.
_UNMANAGED = {
    _FACTION_POOL: {'52': 'Inc', '56': 'MC'},
    'slipsurge': {'giant.3.strength': '---'},
}
_SLIPSURGE_CELLS = {
    f'{row}.{column}'
    for row in (
        'header',
        *(f'giant.{i}' for i in range(4)),
        *(f'all.{i}' for i in range(6)),
    )
    for column in ('type', 'strength')
}


_MONTHLY_ROLES = {
    'FLEET',
    'OUTPOSTS',
    'PRODUCTION_WEAPONS',
    'STOCKPILING',
    'RESTOCKING',
    'CREW',
    'MARINES',
    'LAST_MONTH_DEBT',
    'INDUSTRIES',
    'INCENTIVES',
    'EXPORTS',
} | {
    f'{node}.{section}'
    for node in ('PRODUCTION', 'STOCKPILING', 'RESTOCKING')
    for section in ('cargo', 'ships')
}


_SENTENCE_DESCRIPTORS = {
    'cost': '(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/String;)V',
    'delivery': '()Ljava/lang/String;',
}
_SENTENCE_GROUPS = {
    'cost': {
        f'{mode}.{kind}.{part}'
        for mode in ('codex', 'fleet')
        for kind in ('both', 'cr', 'fuel')
        for part in ('initial', 'joined', 'body', 'tail')
    }
    - {'fleet.fuel.tail'}
    | {'codex.both.deployment'},
    'delivery': {
        f'{owner}.{part}'
        for owner in ('owned', 'other')
        for part in ('urgent', 'destination', 'location', 'period', 'pirates', 'cells')
    }
    | {
        'owned.exclaims',
        'owned.composure',
        'capacity.fuel.spaceAvailable',
        'capacity.cargo.spaceAvailable',
        'offer.playerOwned.checksPad',
        'offer.escrow.checksPad',
        'offer.noEscrow.checksPad',
    },
}
_APPEND = 'D:182:1:false:(T)R'
_STRINGIFY = 'F:182:0:false:()T'
_SEED = 'F:183:1:false:(T)V'
_MERGED_VALUE = 'F:184:0:true:(R)T'
_SHOW_COST = 'F:185:1:false:(TFR[T)R'


def _cost_shape(role: str):
    mode, kind, part = role.split('.')
    if part == 'initial':
        return (
            (182 if mode == 'codex' else 23, 11, 149, 158, 25, 199),
            (58, 167, 187, 89, 25, 184),
            ('D:184:0:true:(R)T', _STRINGIFY, _SEED, _SHOW_COST),
        )
    if part == 'joined':
        return (
            (167, 187, 89, 25, 184, 183),
            (182, 182, 58, 25, 187, 89),
            (_APPEND, _STRINGIFY, _STRINGIFY, _SEED, _MERGED_VALUE, _SHOW_COST),
        )
    end = (182, 25, 182, 182, 23, 25)
    continuation = (182, 18, 182, 25, 182, 182)
    after = end
    if part == 'body':
        before = (25, 187, 89, 25, 184, 183)
        if mode == 'codex' and kind != 'cr':
            after = (182, 25, 182, 18, 182, 18 if kind == 'both' else 25)
        elif kind != 'fuel':
            after = continuation
    elif part == 'tail':
        if mode == 'codex' and kind != 'cr':
            before = (184, 183, 18, 182, 25, 182)
            if kind == 'both':
                after = continuation
        else:
            before = (89, 25, 184, 183, 18, 182)
    else:  # deployment
        before = (18, 182, 25, 182, 18, 182)
    return before, after, (_APPEND, _STRINGIFY, _SHOW_COST)


def _delivery_flow(returns: int, builders: int, plain: int, merged: int):
    # One constructor per subsequent builder; valueOf may have several producers.
    return (
        (_APPEND,)
        + ('F:176:0:true:-',) * returns
        + (_STRINGIFY,) * builders
        + (_SEED,) * (builders - 1)
        + ('F:184:0:false:(R)T',) * plain
        + (_MERGED_VALUE,) * merged
    )


def _delivery_shape(role: str):
    part = role.rsplit('.', 1)[1]
    pronoun = (182, 25, 182, 182, 18, 182)
    branch = (182, 182, 58, 167, 187, 89)
    if part == 'checksPad':
        return (18, 182, 25, 182, 184, 182), pronoun, _delivery_flow(1, 1, 0, 0)
    if part == 'spaceAvailable':
        return (164, 187, 89, 25, 184, 183), branch, _delivery_flow(3, 4, 0, 3)
    if part in ('pirates', 'cells'):
        after = branch if part == 'cells' else (182, 182, 58, 167, 25, 180)
        return (153, 187, 89, 25, 184, 183), after, _delivery_flow(3, 9, 4, 13)
    name = (25, 180, 180, 185, 185, 182)
    person = (182, 18, 182, 25, 182, 182)
    before, after = {
        'exclaims': (person, pronoun),
        'composure': (person, pronoun),
        'urgent': (name, (182, 18, 182, 18, 182, 25)),
        'destination': ((180, 185, 185, 182, 18, 182), (182, 18, 182, 25, 180, 180)),
        'location': ((185, 182, 18, 182, 18, 182), (182, 25, 180, 180, 185, 185)),
        'period': (name, (182, 182, 58, 25, 180, 180)),
    }[part]
    return before, after, _delivery_flow(3, 12, 7, 15)


def _sentence_use(
    address: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
) -> bool:
    if not isinstance(address, str):
        return False
    group, _, role = address.partition(':')
    if role not in _SENTENCE_GROUPS.get(group, set()):
        return False
    shape = _cost_shape(role) if group == 'cost' else _delivery_shape(role)
    return (before, after, flow) == shape


def _monthly_use(
    address: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
) -> bool:
    if not isinstance(address, str):
        return False
    group, _, role = address.partition(':')
    if group != 'monthly' or role not in _MONTHLY_ROLES:
        return False
    if '.' in role:
        # The showCargo and showShips headings follow different isEmpty guards.
        prefix = (192, 58) if role.endswith('.cargo') else (185, 87)
        return (
            before == (*prefix, 25, 185, 154, 25)
            and after == (25, 25, 178, 23, 185, 87)
            and flow == ('D:185:1:false:(TRRRF)R',)
        )
    if role in ('STOCKPILING', 'RESTOCKING'):
        return (
            before == (153, 25, 180, 193, 153, 25)
            and after == (11, 185, 87, 25, 180, 192)
            and flow == ('D:185:1:false:(TF)R',)
        )
    if before != (178, 25, 180, 182, 153, 25):
        return False
    if role in ('CREW', 'MARINES'):
        return after == (11, 25, 4, 189, 89, 3) and flow == ('D:185:1:false:(TFR[T)R',)
    return after == (11, 185, 87, 167, 178, 25) and flow == ('D:185:1:false:(TF)R',)


def _slipsurge_use(
    address: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
) -> bool:
    if not isinstance(address, str) or flow != ('D:83:2:false:-',):
        return False
    group, _, cell = address.partition(':')
    if group != 'slipsurge' or cell not in _SLIPSURGE_CELLS:
        return False
    # beginTable packs pairs of label and width. addRow packs alignment, color, label.
    if cell == 'header.type':
        return before == (25, 18, 7, 189, 89, 3) and after == (83, 89, 4, 23, 23, 102)
    if cell == 'header.strength':
        return before == (23, 102, 184, 83, 89, 5) and after == (83, 89, 6, 23, 184, 83)
    if cell.endswith('.type'):
        return before == (89, 4, 25, 83, 89, 5) and after == (83, 89, 6, 178, 83, 89)
    # The two final rows lead to GOTO and addTable respectively.
    tail = {'giant.3.strength': (167, 25, 16), 'all.5.strength': (25, 18, 3)}
    return before == (89, 7, 25, 83, 89, 8) and after == (
        83,
        185,
        87,
        *tail.get(cell, (25, 16, 189)),
    )


_POSTFIX_POOLS = {
    f'{faction}:{size}': {str(i) for i in range(size)}
    for faction, size in (('pirates', 52), ('luddic_path', 22), ('faction', 78))
}


def _postfix_use(
    address: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
    *,
    faction: bool = False,
) -> bool:
    if not isinstance(address, str) or flow != ('D:182:1:false:(R)V',):
        return False
    pool, _, slot = address.rpartition(':')
    if (pool == _FACTION_POOL) != faction or slot not in _POSTFIX_POOLS.get(
        pool, set()
    ):
        return False
    # Only the first and last two slots see construction or the final pick.
    left = {0: (187, 89, 183, 58, 25), 1: (183, 58, 25, 18, 182, 25)}
    right = {0: (182, 25, 182, 192, 176), 1: (182, 25, 18, 182, 25, 182)}
    remaining = len(_POSTFIX_POOLS[pool]) - 1 - int(slot)
    return before == left.get(
        int(slot), (18, 182, 25, 18, 182, 25)
    ) and after == right.get(remaining, (182, 25, 18, 182, 25, 18))


_DEPARTMENT_TAGS = {'social', 'industrial', 'military', 'science', 'weird'}


def _department_use(
    address: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
) -> bool:
    if not isinstance(address, str) or flow != ('D:184:0:false:(T[T)V',):
        return False
    window = address.split('/')
    if len(window) != 5 or window[2] == '_':
        return False
    if (
        window[0] == window[4] == '_'
    ):  # A 35-entry registry cannot have both ends in view.
        return False
    if (window[1] == '_' and window[0] != '_') or (
        window[3] == '_' and window[4] != '_'
    ):
        return False
    for group in window:
        if group != '_':
            tags = group.split('+')
            if tags != sorted(set(tags)) or not _DEPARTMENT_TAGS.issuperset(tags):
                return False
    # Only the first registration follows list creation instead of another add.
    if window[1] == '_':
        if before != (18, 179, 187, 89, 183, 179):
            return False
    else:
        previous = len(window[1].split('+'))
        if (
            len(before) != 6
            or before[:2] != (189 if previous == 1 else 83, 89)
            or not 3 <= before[2] < 3 + previous
            or before[-3:] != (178, 83, 184)
        ):
            return False
    size = len(window[2].split('+'))
    return (
        len(after) == 6
        and after[:3] == (3 + size, 189, 89)
        and 3 <= after[3] < 3 + size
        and after[4:] == (178, 83)
    )


_SIM_DESCRIPTOR = (
    '(Lcom/fs/starfarer/api/plugins/SimulatorPlugin$SimCategoryData;)Ljava/util/List;'
)
# A field can serve two different constructors: AGGRO_DEFAULT has both a
# personality substitution and a separate faction-default description.
_SIM_GROUPS = {
    **{f'field_{i:06}:regex': {'pattern', 'replacement'} for i in range(42, 47)},
    **{f'field_{i:06}': {'description'} for i in (42, 63)},
    **{f'field_{i:06}': {'description', 'punctuation'} for i in (60, 61, 62)},
    **{f'field_{i:06}': {'title', 'description'} for i in (78, 79)},
}


def _address(value: str) -> tuple[str, str]:
    group, _, slot = value.rpartition(':')
    if slot in ('pattern', 'replacement'):
        group += ':regex'
    return group, slot


def _sim_use(
    address: object,
    flow: tuple[str, ...] | None,
    before: tuple[int, ...],
    after: tuple[int, ...],
) -> bool:
    if not isinstance(address, str):
        return False
    group, role = _address(address)
    roles = _SIM_GROUPS.get(group, set())
    if role not in roles:
        return False
    if role == 'pattern':
        return (
            before == (187, 89, 184, 18, 185, 185)
            and after == (18, 182, 184, 183, 25, 182)
            and flow == ('D:182:1:false:(TT)T',)
        )
    if role == 'replacement':
        return (
            before == (89, 184, 18, 185, 185, 18)
            and after == (182, 184, 183, 25, 182, 182)
            and flow == ('D:182:2:false:(TT)T',)
        )
    if role == 'title':
        return (
            before[-3:] == (187, 89, 178)
            and after == (187, 89, 18, 183, 25, 182)
            and flow == ('D:183:2:false:(TTT)V',)
        )
    if 'title' in roles:
        ctor = '(TTT)V'
    elif 'punctuation' in roles:
        ctor = '(TTTZTT)V'
    else:
        ctor = '(TTTT)V'
    if role == 'punctuation':
        direct = 'D:182:1:false:(T)R'
        window = before == (187, 89, 18, 183, 25, 182) and after == (
            182,
            25,
            182,
            25,
            182,
            182,
        )
    else:
        direct = 'D:183:1:false:(T)V'
        window = before == (187, 89, 178, 18, 187, 89) and after[:3] == (183, 25, 182)
    return window and flow == (direct, 'F:182:0:false:()T', f'F:183:3:false:{ctor}')


def _method(owner: str, name: str, descriptor: str) -> _StableMethod:
    if not (
        isinstance(owner, str)
        and re.fullmatch(_OWNER, owner)
        and isinstance(name, str)
        and _METHOD.fullmatch(name)
        and isinstance(descriptor, str)
        and _DESCRIPTOR.fullmatch(descriptor)
    ):
        raise ValueError('Invalid intermediary method')
    return owner, name, descriptor


def _opcodes(values: list) -> tuple[int, ...]:
    if not (
        isinstance(values, list)
        and len(values) <= 6
        and all(type(v) is int and 0 <= v <= 199 for v in values)
    ):
        raise ValueError('Invalid opcode window')
    return tuple(values)


@dataclass(frozen=True)
class Anchor:
    before: tuple[int, ...]
    after: tuple[int, ...]
    uses: tuple[str, ...]
    flow: tuple[str, ...] | None = None
    enum_name: str | None = None
    argument: str | None = None
    is_male: bool | None = None
    field: str | None = None
    mission_stage: str | None = None
    event_stage: str | None = None
    tutorial_stage: str | None = None
    patrol_action: str | None = None
    vip_pool: str | None = None
    sim_text: str | None = None
    department_tags: str | None = None
    base_postfix: str | None = None
    faction_postfix: str | None = None
    slipsurge_cell: str | None = None
    monthly_report: str | None = None
    sentence_part: str | None = None

    def group_address(self) -> str | None:
        return (
            self.vip_pool
            or self.sim_text
            or self.base_postfix
            or self.faction_postfix
            or self.slipsurge_cell
            or self.monthly_report
            or self.sentence_part
        )

    def context(self) -> Anchor:
        return Anchor(self.before, self.after, self.uses)

    def render(self) -> dict:
        value: dict[str, object] = dict(
            kind='ldc-context', before=self.before, after=self.after, uses=self.uses
        )
        if self.flow is not None:
            value.update(kind='ldc-flow', flow=self.flow)
        if self.enum_name is not None:
            value['enumName'] = self.enum_name
        if self.argument is not None:
            value['argument'] = self.argument
        if self.is_male is not None:
            value['isMale'] = self.is_male
        if self.field is not None:
            value['field'] = self.field
        if self.mission_stage is not None:
            value['missionStage'] = self.mission_stage
        if self.event_stage is not None:
            value['eventStage'] = self.event_stage
        if self.tutorial_stage is not None:
            value['tutorialStage'] = self.tutorial_stage
        if self.patrol_action is not None:
            value['patrolAction'] = self.patrol_action
        if self.vip_pool is not None:
            value['vipPool'] = self.vip_pool
        if self.sim_text is not None:
            value['simText'] = self.sim_text
        if self.department_tags is not None:
            value['departmentTags'] = self.department_tags
        if self.base_postfix is not None:
            value['basePostfix'] = self.base_postfix
        if self.faction_postfix is not None:
            value['factionPostfix'] = self.faction_postfix
        if self.slipsurge_cell is not None:
            value['slipsurgeCell'] = self.slipsurge_cell
        if self.monthly_report is not None:
            value['monthlyReport'] = self.monthly_report
        if self.sentence_part is not None:
            value['sentencePart'] = self.sentence_part
        return value

    @classmethod
    def parse(cls, raw: object) -> Anchor:
        enriched = isinstance(raw, dict) and raw.get('kind') == 'ldc-flow'
        fields = 'kind before after uses'
        if enriched:
            fields += ' flow'
            if 'enumName' in raw:
                fields += ' enumName'
            elif 'field' in raw:
                fields += ' field'
            elif 'missionStage' in raw:
                fields += ' missionStage'
            elif 'eventStage' in raw:
                fields += ' eventStage'
            elif 'tutorialStage' in raw:
                fields += ' tutorialStage'
            elif 'patrolAction' in raw:
                fields += ' patrolAction'
            elif 'vipPool' in raw:
                fields += ' vipPool'
            elif 'simText' in raw:
                fields += ' simText'
            elif 'departmentTags' in raw:
                fields += ' departmentTags'
            elif 'basePostfix' in raw:
                fields += ' basePostfix'
            elif 'factionPostfix' in raw:
                fields += ' factionPostfix'
            elif 'slipsurgeCell' in raw:
                fields += ' slipsurgeCell'
            elif 'monthlyReport' in raw:
                fields += ' monthlyReport'
            elif 'sentencePart' in raw:
                fields += ' sentencePart'
            elif 'argument' in raw:
                fields += ' argument'
                if 'isMale' in raw:
                    fields += ' isMale'
        obj = _fields(raw, fields)
        uses = obj['uses']
        if not (
            (enriched or obj['kind'] == 'ldc-context')
            and isinstance(uses, list)
            and all(isinstance(u, str) and re.fullmatch(_USE, u) for u in uses)
            and uses == sorted(uses)
        ):
            raise ValueError('Invalid LDC use evidence')
        flow = _flow(obj['flow'], uses) if enriched else None
        name = obj.get('enumName')
        if 'enumName' in obj and not (
            isinstance(name, str)
            and re.fullmatch('[A-Z][A-Z0-9_]*', name)
            and _enum_use(flow)
        ):
            raise ValueError('Invalid enum witness')
        argument = obj.get('argument')
        branch = obj.get('isMale')
        if 'isMale' in obj and type(branch) is not bool:
            raise ValueError('Invalid token branch')
        if 'argument' in obj and not _argument_use(argument, flow, branch):
            raise ValueError('Invalid argument witness')
        field = obj.get('field')
        if 'field' in obj and not _field_use(field, flow):
            raise ValueError('Invalid field witness')
        stage = obj.get('missionStage')
        if 'missionStage' in obj and not _stage_use(stage, flow):
            raise ValueError('Invalid mission stage witness')
        before, after = _opcodes(obj['before']), _opcodes(obj['after'])
        event = obj.get('eventStage')
        if 'eventStage' in obj and not (
            isinstance(event, str)
            and re.fullmatch('[A-Z][A-Z0-9_]*', event)
            and _event_use(flow, before, after)
        ):
            raise ValueError('Invalid event stage witness')
        tutorial = obj.get('tutorialStage')
        if 'tutorialStage' in obj and not _stage_use(tutorial, flow, tutorial=True):
            raise ValueError('Invalid tutorial stage witness')
        patrol = obj.get('patrolAction')
        if 'patrolAction' in obj and not _patrol_use(patrol, flow, before, after):
            raise ValueError('Invalid patrol action witness')
        pool = obj.get('vipPool')
        if 'vipPool' in obj and not _vip_use(pool, flow, before, after):
            raise ValueError('Invalid VIP pool witness')
        sim = obj.get('simText')
        if 'simText' in obj and not _sim_use(sim, flow, before, after):
            raise ValueError('Invalid simulator text witness')
        department = obj.get('departmentTags')
        if 'departmentTags' in obj and not _department_use(
            department, flow, before, after
        ):
            raise ValueError('Invalid department tag witness')
        postfix = obj.get('basePostfix')
        if 'basePostfix' in obj and not _postfix_use(postfix, flow, before, after):
            raise ValueError('Invalid base postfix witness')
        faction = obj.get('factionPostfix')
        if 'factionPostfix' in obj and not _postfix_use(
            faction, flow, before, after, faction=True
        ):
            raise ValueError('Invalid faction postfix witness')
        cell = obj.get('slipsurgeCell')
        if 'slipsurgeCell' in obj and not _slipsurge_use(cell, flow, before, after):
            raise ValueError('Invalid slipsurge cell witness')
        monthly = obj.get('monthlyReport')
        if 'monthlyReport' in obj and not _monthly_use(monthly, flow, before, after):
            raise ValueError('Invalid monthly report witness')
        sentence = obj.get('sentencePart')
        if 'sentencePart' in obj and not _sentence_use(sentence, flow, before, after):
            raise ValueError('Invalid sentence part witness')
        return cls(
            before,
            after,
            tuple(uses),
            flow,
            name,
            argument,
            branch,
            field,
            stage,
            event,
            tutorial,
            patrol,
            pool,
            sim,
            department,
            postfix,
            faction,
            cell,
            monthly,
            sentence,
        )


@dataclass(frozen=True)
class Load:
    method: _StableMethod
    ordinal: int
    original: str
    anchor: Anchor

    def candidate(self) -> dict:
        owner, method, descriptor = self.method
        return dict(
            owner=owner,
            method=method,
            descriptor=descriptor,
            writer='ldc-string',
            expectedOriginal=self.original,
            anchor=self.anchor.render(),
        )


def read_evidence(path: Path) -> list[Load]:
    """Consume a fresh TargetSiteEvidence scan, including unselected competitors."""
    loads = []
    seen = set()
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            owner, name, desc, number, original, anchor = line.rstrip('\n').split('\t')
            method = _method(owner, name, desc)
            if not _ORDINAL.fullmatch(number) or int(number) > 2_147_483_647:
                raise ValueError('Invalid scan ordinal')
            location = method, int(number)
            if location in seen:
                raise ValueError(f'Duplicate scanned load: {location}')
            seen.add(location)
            data = json.loads(_decode(anchor), object_pairs_hook=_unique_members)
            loads.append(Load(*location, _decode(original), Anchor.parse(data)))
    if not loads:
        raise ValueError('Empty LDC scan')
    return loads


@dataclass(frozen=True)
class Result:
    status: str
    loads: tuple[Load, ...] = ()
    proof: str | None = None


def _match(
    raw: object, index: dict[tuple[_StableMethod, Anchor], list[Load]]
) -> Result:
    site = _fields(raw, 'owner method descriptor writer expectedOriginal anchor')
    method = _method(site['owner'], site['method'], site['descriptor'])
    original = site['expectedOriginal']
    if site['writer'] != 'ldc-string' or not isinstance(original, str):
        raise ValueError('Invalid LDC candidate')
    anchor = Anchor.parse(site['anchor'])
    if anchor.vip_pool is not None and method[1:] != ('<clinit>', '()V'):
        raise ValueError('VIP pool witness outside class initializer')
    if anchor.sim_text is not None and method[2] != _SIM_DESCRIPTOR:
        raise ValueError('Simulator text witness outside option builder')
    if anchor.department_tags is not None and method[1:] != ('<clinit>', '()V'):
        raise ValueError('Department tags outside class initializer')
    if (anchor.base_postfix or anchor.faction_postfix) and (
        method[2] != '()Ljava/lang/String;' or method[1].startswith('<')
    ):
        raise ValueError('Postfix outside string picker')
    if anchor.slipsurge_cell and (
        method[2] != '(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V'
        or method[1].startswith('<')
    ):
        raise ValueError('Slipsurge cell outside tooltip method')
    if anchor.monthly_report and (
        method[2] != '(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/Object;)V'
        or method[1].startswith('<')
    ):
        raise ValueError('Monthly report outside tooltip method')
    sentence_group = (anchor.sentence_part or '').partition(':')[0]
    if anchor.sentence_part and (
        method[2] != _SENTENCE_DESCRIPTORS[sentence_group] or method[1].startswith('<')
    ):
        raise ValueError('Sentence part outside expected method')
    matches = index.get((method, anchor.context()), [])
    proof = 'context'
    # An earlier, less specific candidate must still see every competitor.
    # A new witness is required even when the old context would be unique.
    if anchor.flow is not None:
        if len(matches) > 1:
            proof = 'flow'
        matches = [m for m in matches if m.anchor.flow == anchor.flow]
    if anchor.enum_name is not None:
        if method[1:] != ('<clinit>', '()V'):
            raise ValueError('Enum witness outside class initializer')
        if len(matches) > 1:
            proof = 'enum'
        matches = [m for m in matches if m.anchor.enum_name == anchor.enum_name]
    if anchor.argument is not None:
        if len(matches) > 1:
            proof = 'argument'
        matches = [m for m in matches if m.anchor.argument == anchor.argument]
    if anchor.is_male is not None:
        if len(matches) > 1:
            proof = 'branch'
        matches = [m for m in matches if m.anchor.is_male is anchor.is_male]
    if anchor.field is not None:
        if anchor.flow == ('D:179:0:false:T',) and method[1:] != ('<clinit>', '()V'):
            raise ValueError('Static store witness outside class initializer')
        if len(matches) > 1:
            proof = 'field'
        matches = [m for m in matches if m.anchor.field == anchor.field]
    for label, role, attr in (
        ('stage', anchor.mission_stage, 'mission_stage'),
        ('event', anchor.event_stage, 'event_stage'),
        ('tutorial', anchor.tutorial_stage, 'tutorial_stage'),
        ('patrol', anchor.patrol_action, 'patrol_action'),
        ('pool', anchor.vip_pool, 'vip_pool'),
        ('sim', anchor.sim_text, 'sim_text'),
        ('department', anchor.department_tags, 'department_tags'),
        ('postfix', anchor.base_postfix, 'base_postfix'),
        ('faction', anchor.faction_postfix, 'faction_postfix'),
        ('slipsurge', anchor.slipsurge_cell, 'slipsurge_cell'),
        ('monthly', anchor.monthly_report, 'monthly_report'),
        (sentence_group, anchor.sentence_part, 'sentence_part'),
    ):
        if role is None:
            continue
        if len(matches) > 1:
            proof = label
        # An unsupported arm can block a binding, but cannot satisfy the requested role.
        if not any(getattr(m.anchor, attr) == role for m in matches):
            return Result('missing_anchor')
        matches = [m for m in matches if getattr(m.anchor, attr) in (None, role)]
    if not matches:
        return Result('missing_anchor')
    if not anchor.uses:
        return Result('no_consumer')
    # Never break a structural tie with text, even if just one branch kept it.
    if len(matches) > 1:
        same = sum(m.original == original for m in matches)
        return Result('ambiguous_same_text' if same > 1 else 'ambiguous_shape')
    (load,) = matches
    # A context-only candidate cannot claim the table's otherwise unique placeholder.
    if address := load.anchor.group_address():
        group, slot = _address(address)
        if slot in _UNMANAGED.get(group, {}):
            return Result('missing_anchor')
    if load.original != original:
        return Result('changed_source')
    return Result('unique', (load,), proof)


def _check_groups(
    groups: dict[tuple[_StableMethod, str], list[tuple[str, str]]],
    loads: list[Load],
    results: dict[str, Result],
) -> None:
    # A slot is a local address, not a stable name. Require a complete bijection
    # and unchanged originals for the entire pool or expression.
    if not groups:
        return
    observed = defaultdict(list)
    invalid = set()
    for load in loads:
        if address := load.anchor.group_address():
            group, slot = _address(address)
            observed[load.method, group].append(slot)
            fixed = _UNMANAGED.get(group, {}).get(slot)
            if fixed is not None and load.original != fixed:
                invalid.add((load.method, group))
    required = (
        _VIP_POOLS
        | _SIM_GROUPS
        | _POSTFIX_POOLS
        | {'slipsurge': _SLIPSURGE_CELLS, 'monthly': _MONTHLY_ROLES}
        | _SENTENCE_GROUPS
    )
    for group, members in groups.items():
        expected = required[group[1]]
        managed = expected.difference(_UNMANAGED.get(group[1], {}))
        if (
            sorted(slot for _, slot in members) != sorted(managed)
            or sorted(observed[group]) != sorted(expected)
            or any(results[key].status != 'unique' for key, _ in members)
        ):
            invalid.add(group)
    for key, result in results.items():
        if any(
            (address := load.anchor.group_address())
            and (load.method, _address(address)[0]) in invalid
            for load in result.loads
        ):
            results[key] = Result('missing_anchor')


def resolve(
    path: Path, loads: list[Load], *, jar: str, version: str, platform: str
) -> dict[str, Result]:
    """Resolve one provisional Windows baseline, not a cross-version identity."""
    data = _fields(
        json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=_unique_members),
        'schemaVersion status jar version platform nextEntryId entries',
    )
    entries = data['entries']
    counter = data['nextEntryId']
    if not (
        _KEY.fullmatch(jar + '#000001')
        and path.name == jar + '.sites.json'
        and type(data['schemaVersion']) is int
        and data['schemaVersion'] == 1
        and data['status'] == 'provisional_shadow_only'
        and (data['jar'], data['version'], data['platform']) == (jar, version, platform)
        and platform == 'windows'
        and type(counter) is int
        and 1 < counter <= 1_000_000
        and isinstance(entries, dict)
        and entries
    ):
        raise ValueError('Invalid or mismatched provisional Windows baseline')
    index = defaultdict(list)
    for load in loads:
        index[load.method, load.anchor.context()].append(load)
    results = {}
    claimed = set()
    groups = defaultdict(list)
    for number, entry in entries.items():
        key = f'{jar}#{number}'
        if not _KEY.fullmatch(key) or not 0 < int(number) < counter:
            raise ValueError(f'Invalid local ID or nextEntryId: {key}')
        if not isinstance(entry, dict):
            raise ValueError(f'Invalid entry: {key}')
        state = entry.get('state')
        if state in ('absent', 'retain_original', 'unresolved'):
            _fields(entry, 'state')
            results[key] = Result(state)
            continue
        sites = _fields(entry, 'state sites')['sites']
        if state != 'candidate' or not isinstance(sites, list) or not sites:
            raise ValueError(f'Invalid candidate sites: {key}')
        matches = [_match(site, index) for site in sites]
        for site in sites:
            anchor = site['anchor']
            if 'departmentTags' in anchor and (jar, version) != (
                'starfarer.api.jar',
                '0.98a-RC8',
            ):
                raise ValueError('Department tags are local to the RC8 API Jar')
            if (
                address := anchor.get('vipPool')
                or anchor.get('simText')
                or anchor.get('basePostfix')
                or anchor.get('factionPostfix')
                or anchor.get('slipsurgeCell')
                or anchor.get('monthlyReport')
                or anchor.get('sentencePart')
            ):
                if len(sites) != 1:
                    raise ValueError('Grouped candidates require individual keys')
                group, slot = _address(address)
                if group == _FACTION_POOL:
                    if (jar, version) != ('starfarer_obf.jar', '0.98a-RC8'):
                        raise ValueError(
                            'Faction postfixes are local to the RC8 obfuscated Jar'
                        )
                elif (jar, version) != ('starfarer.api.jar', '0.98a-RC8'):
                    raise ValueError('Grouped addresses are local to the RC8 API Jar')
                if slot in _UNMANAGED.get(group, {}):
                    label = (
                        'faction postfix'
                        if group == _FACTION_POOL
                        else 'slipsurge cell'
                    )
                    raise ValueError(f'Unmanaged {label} cannot be a candidate')
                method = _method(site['owner'], site['method'], site['descriptor'])
                groups[method, group].append((key, slot))
        if len({s['expectedOriginal'] for s in sites}) != 1:
            raise ValueError(f'Inconsistent originals: {key}')
        found = tuple(load for match in matches for load in match.loads)
        for load in found:
            location = load.method, load.ordinal
            if location in claimed:
                raise ValueError(f'Load claimed more than once: {key}')
            claimed.add(location)
        # Report a failed multi-site entry as a whole. Never expose partial bindings.
        if len(matches) == 1:
            results[key] = matches[0]
        else:
            results[key] = next(
                (m for m in matches if m.status != 'unique'), Result('unique', found)
            )
    _check_groups(groups, loads, results)
    return results
