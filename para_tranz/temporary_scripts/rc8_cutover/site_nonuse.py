"""Conservative labels for observed literal-use edges, never approval decisions.

Each edge is a dict with the raw probe's ``consumer``, ``operand``,
``forward_to`` (int or None), and ``merged`` (bool). The graph in
``format_uses.parse_uses(..., include_edges=True)`` returns this edge shape.
An empty list means missing evidence, not proof of no consumer.
"""

_LOG_CALLS = {
    f'org/apache/log4j/Logger#{level}#(Ljava/lang/Object;)V'
    for level in ('trace', 'debug', 'info', 'warn', 'error', 'fatal')
} | {
    f'org/apache/log4j/Logger#{level}#(Ljava/lang/Object;Ljava/lang/Throwable;)V'
    for level in ('trace', 'debug', 'info', 'warn', 'error', 'fatal')
}
_CONTROL_CALLS = {
    'java/lang/String#equals#',
    'java/lang/String#equalsIgnoreCase#',
    'java/lang/String#hashCode#',
    'java/lang/String#startsWith#',
    'java/lang/String#endsWith#',
    'java/lang/String#matches#',
}
_CONTROL_OPCODES = {'opcode#165', 'opcode#166', 'opcode#198', 'opcode#199'}


def usage_flags(edges: list[dict]) -> list[str]:
    """Report overlapping observations; unknown or merged evidence stays open."""
    if not edges:
        return ['unknown']
    flags = set()
    terminals = []
    for edge in edges:
        consumer = edge.get('consumer')
        operand = edge.get('operand')
        via = edge.get('forward_to')
        if (
            not isinstance(consumer, str)
            or not consumer
            or consumer == 'unknown'
            or type(operand) is not int
            or operand < 0
            or 'forward_to' not in edge
            or (via is not None and (type(via) is not int or via < 0))
            or type(edge.get('merged')) is not bool
        ):
            flags.add('unknown')
            continue
        if edge['merged']:
            flags.add('merged')
        if consumer in _CONTROL_OPCODES or any(
            consumer.startswith(prefix) for prefix in _CONTROL_CALLS
        ):
            flags.add('possible_control')
        if consumer.startswith('field#'):
            flags.add('field_use')
        if consumer == 'opcode#83':
            flags.add('array_store')
        if consumer == 'opcode#176':
            flags.add('return')
        if via is None:
            terminals.append(edge)
    if not terminals:
        flags.add('no_terminal')
    # Only direct message-argument calls count: logger configuration, receiver,
    # throwable, mixed consumers and forwarded/merged graphs are excluded.
    if (
        terminals
        and len(terminals) == len(edges)
        and not flags.intersection({'unknown', 'merged'})
        and all(e['consumer'] in _LOG_CALLS and e['operand'] == 1 for e in terminals)
    ):
        flags.add('log_only_candidate')
    return sorted(flags)
