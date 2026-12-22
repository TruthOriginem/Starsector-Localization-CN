import unittest

from para_tranz.temporary_scripts.rc8_cutover.site_fields import (
    SITE_FIELDS,
    validate_site_fields,
    with_site_fields,
)


class SiteFieldsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.owners = tuple(SITE_FIELDS)
        self.tiny = (
            'tiny\t2\t0\tobf\tintermediary\n'
            + ''.join(
                f'c\t{owner}\tshadow/{index}\n\tm\t()V\tx\tm_{index}\n'
                for index, owner in enumerate(reversed(self.owners))
            )
            + 'c\tother/Owner\tshadow/other\n'
        )

    def test_fixed_fields_and_preserved_lines(self) -> None:
        result = with_site_fields(self.tiny)
        lines = result.splitlines(keepends=True)
        original = ''.join(line for line in lines if not line.startswith('\tf\t'))
        self.assertEqual(original, self.tiny)
        current = ''
        found: dict[str, list[tuple[str, str]]] = {}
        for line in lines:
            parts = line.rstrip('\r\n').split('\t')
            if parts[0] == 'c':
                current = parts[1]
            elif parts[:3] == ['', 'f', 'Ljava/lang/String;']:
                found.setdefault(current, []).append((parts[3], parts[4]))
        numbers = []
        for owner, fields in SITE_FIELDS.items():
            expected = []
            for field, number in fields.items():
                numbers.append(number)
                expected.append((field, f'field_{number:06d}'))
            self.assertEqual(found[owner], expected)
        self.assertEqual(sorted(numbers), list(range(1, 80)))
        self.assertEqual(found[self.owners[0]][0], ('ALL_TYPES', 'field_000001'))
        self.assertEqual(found[self.owners[0]][-1], ('STRUCTURES', 'field_000041'))
        self.assertEqual(found[self.owners[2]][-1], ('RANDOMIZE', 'field_000077'))

    def test_only_legacy_or_complete_reviewed_assignment(self) -> None:
        result = with_site_fields(self.tiny)
        validate_site_fields(self.tiny, api=True)
        validate_site_fields(self.tiny, api=False)
        validate_site_fields(result, api=True)
        integrate = '\tf\tLjava/lang/String;\tINTEGRATE_CORES_ID\tfield_000078\n'
        randomize = '\tf\tLjava/lang/String;\tRANDOMIZE_VARIANTS_ID\tfield_000079\n'
        legacy = result.replace(integrate, '').replace(randomize, '')
        validate_site_fields(legacy, api=True)
        lines = result.splitlines()
        lines[2], lines[3] = lines[3], lines[2]
        validate_site_fields('\n'.join(lines), api=True)
        swapped = (
            result.replace('field_000001', 'tmp')
            .replace('field_000002', 'field_000001')
            .replace('tmp', 'field_000002')
        )
        partial = result.replace(
            '\tf\tLjava/lang/String;\tALL_TYPES\tfield_000001\n', ''
        )
        wrong_owner = result.replace(self.owners[0], 'unrelated/Owner')
        swapped_new = (
            result.replace('field_000078', 'tmp')
            .replace('field_000079', 'field_000078')
            .replace('tmp', 'field_000079')
        )
        misplaced_new = result.replace(integrate, '').replace(
            'c\tother/Owner\tshadow/other\n',
            'c\tother/Owner\tshadow/other\n' + integrate,
        )
        for text, api in (
            (result.replace(integrate, ''), True),
            (result.replace(randomize, ''), True),
            (swapped_new, True),
            (misplaced_new, True),
            (
                legacy.replace(
                    '\tf\tLjava/lang/String;\tALL_TYPES\tfield_000001\n', ''
                ),
                True,
            ),
            (legacy, False),
            (swapped, True),
            (partial, True),
            (wrong_owner, True),
            (result, False),
        ):
            with self.assertRaisesRegex(ValueError, 'Unexpected RC8 field'):
                validate_site_fields(text, api=api)

    def test_crlf_and_no_final_newline(self) -> None:
        tiny = self.tiny.replace('\n', '\r\n').rstrip('\r\n')
        result = with_site_fields(tiny)
        self.assertEqual(
            ''.join(
                x for x in result.splitlines(keepends=True) if not x.startswith('\tf\t')
            ),
            tiny,
        )
        self.assertNotIn('\n', result.replace('\r\n', ''))

    def test_reject_missing_duplicate_and_existing_fields(self) -> None:
        with self.assertRaisesRegex(ValueError, 'missing owners'):
            with_site_fields(
                self.tiny.replace(f'c\t{self.owners[0]}\t', 'c\tmissing\t')
            )
        with self.assertRaisesRegex(ValueError, 'duplicate owner'):
            with_site_fields(self.tiny + f'c\t{self.owners[0]}\tduplicate\n')
        with self.assertRaisesRegex(ValueError, 'already contains'):
            with_site_fields(self.tiny + '\tf\tI\tx\ty\n')


if __name__ == '__main__':
    unittest.main()
