import unittest

from para_tranz.temporary_scripts.rc8_cutover.format_uses import parse_uses
from para_tranz.temporary_scripts.rc8_cutover.site_nonuse import usage_flags


def edge(consumer, operand=1, forward_to=None, merged=False):
    return dict(
        consumer=consumer, operand=operand, forward_to=forward_to, merged=merged
    )


class UsageTests(unittest.TestCase):
    def test_parse_uses_edge_interface(self):
        evidence = (
            'key\tldc\tfrom\tuse\toperand\tconsumer\tforward_to\tmerged\n'
            'a\t1\t1\t2\t1\torg/apache/log4j/Logger#info#(Ljava/lang/Object;)V\t\tfalse\n'
        )
        site = dict(ldc=1, owner='Owner', method='method', descriptor='()V')
        edges = parse_uses(evidence, {'a': site}, include_edges=True)['a']['edges']
        self.assertEqual(usage_flags(edges), ['log_only_candidate'])

    def test_unknown_is_not_no_consumer(self):
        self.assertEqual(usage_flags([]), ['unknown'])
        self.assertIn('unknown', usage_flags([{'consumer': 'unknown'}]))
        self.assertIn('unknown', usage_flags([edge('x', forward_to='bad')]))

    def test_direct_log_only_requires_message_and_all_edges(self):
        log = 'org/apache/log4j/Logger#info#(Ljava/lang/Object;)V'
        self.assertEqual(usage_flags([edge(log)]), ['log_only_candidate'])
        for edges in (
            [edge(log, operand=0)],
            [edge(log), edge('example/Display#show#()V')],
            [edge(log, merged=True)],
            [edge(log, forward_to=2)],
            [edge('org/apache/log4j/Logger#setLevel#(Lorg/apache/log4j/Level;)V')],
            [edge('org/apache/log4j/Logger#info#(Ljava/lang/String;)V')],
        ):
            with self.subTest(edges=edges):
                self.assertNotIn('log_only_candidate', usage_flags(edges))

    def test_actual_opcodes_and_fields(self):
        for opcode in (165, 166, 198, 199):
            self.assertIn('possible_control', usage_flags([edge(f'opcode#{opcode}')]))
        for consumer, expected in (
            ('opcode#83', 'array_store'),
            ('opcode#176', 'return'),
            ('field#some/Owner#name#Ljava/lang/String;', 'field_use'),
        ):
            flags = usage_flags([edge(consumer)])
            self.assertIn(expected, flags)
            self.assertNotIn('possible_control', flags)

    def test_control_and_log_overlap(self):
        flags = usage_flags(
            [
                edge('java/lang/String#equals#(Ljava/lang/Object;)Z'),
                edge('org/apache/log4j/Logger#info#(Ljava/lang/Object;)V'),
            ]
        )
        self.assertIn('possible_control', flags)
        self.assertNotIn('log_only_candidate', flags)


if __name__ == '__main__':
    unittest.main()
