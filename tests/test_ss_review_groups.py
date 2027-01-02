import html
import json
import unittest
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

from para_tranz.config import CONTEXT_HEADER
from para_tranz.jar_loader import v3_snapshot
from para_tranz.jar_loader.v3_context import merge_context
from ss_tool import entries, review_groups, sync
from ss_tool.exclusions import load_exclusions
from ss_tool.paths import RepoPaths
from ss_tool.review_groups import render

ROOT = Path(__file__).resolve().parents[1]


class ReviewGroupsTest(unittest.TestCase):
    def test_flat_catalog_covers_write_groups_and_dependencies(self):
        rows = review_groups.catalog(ROOT)
        groups = defaultdict(set)
        by_key = {}
        for number, group, file, key in rows:
            self.assertEqual(number, review_groups.registry()[group])
            self.assertNotIn(key, by_key)
            by_key[key] = group
            groups[group].add(file)
            context = render(CONTEXT_HEADER, group, 21794)
            self.assertEqual(context.count('<a '), 1)
            href = urlsplit(context.split('"')[1])
            self.assertEqual(href.path, '/projects/21794/strings')
            self.assertEqual(parse_qs(href.query), {'context': [f'>{number}</a>']})
            self.assertEqual(
                context.splitlines()[-1],
                f'关联词条组：<a href="{href.geturl()}" target="_blank">{number}</a>',
            )
            self.assertNotIn(group, context)
        self.assertEqual(
            len(set(review_groups.registry().values())), len(review_groups.registry())
        )
        self.assertEqual(len(groups), len({g.casefold() for g in groups}))
        self.assertEqual(
            groups['story-points'], {'starfarer.api.json', 'starfarer_obf.json'}
        )
        self.assertEqual(
            groups['recent-unrest'],
            groups['story-points'] | {'data/campaign/rules.json'},
        )
        self.assertEqual(by_key['starfarer_obf.jar#004217'], 'obf:tutorial-deploy')
        self.assertEqual(by_key['starfarer_obf.jar#004887'], 'obf:tutorial-deploy')
        self.assertEqual(by_key['starfarer.api.jar#000128'], 'story-points')
        self.assertEqual(by_key['starfarer.api.jar#008199'], 'recent-unrest')
        self.assertEqual(
            by_key['rules.csv#ARCduringStandoffUnrest$script'], 'recent-unrest'
        )
        self.assertEqual(review_groups.registry()['recent-unrest'], '00271')
        for path in (RepoPaths(ROOT).jar_data / 'review_groups').glob('*.tsv'):
            for name, members in v3_snapshot.review_table(path, set(by_key)).items():
                self.assertEqual(len({by_key[k] for k in members}), 1, name)
        for name, members in v3_snapshot.related_keys().items():
            self.assertEqual(len({by_key[k] for k in members}), 1, name)

    def test_escape_only_text_and_refresh_one_link(self):
        note = '说明：<init> & <a href="other">不能点击</a>\r\n附注'
        text = render(note, 'obf:tutorial-deploy')
        self.assertEqual(text.count('<a '), 1)
        self.assertIn('&lt;init&gt; &amp; &lt;a', text)
        self.assertIn('/projects/3489/strings?context=%3E00265%3C%2Fa%3E', text)
        self.assertEqual(render(text, 'obf:tutorial-deploy'), text)
        updated = render(text + '\r\n补充', 'recent-unrest', 21794)
        self.assertNotIn('00265', updated)
        self.assertNotIn('3489', updated)
        self.assertEqual(updated.count('>00271</a>'), 1)
        self.assertEqual(html.unescape(render(updated, None)), note + '\r\n补充')
        self.assertEqual(render('&#60;script&#62;', None), '&amp;#60;script&amp;#62;')

    def test_upgrade_legacy_line_and_keep_manual_notes(self):
        old = (
            '说明\n联审组：[RG:obf:tutorial-deploy] '
            '<a href="/projects/21794/strings?context='
            '%5BRG%3Aobf%3Atutorial-deploy%5D" '
            'target="_blank">查看本组词条</a>\n注：[RG:示例]'
        )
        plain = '说明\n注：[RG:示例]'
        self.assertEqual(render(old, None), plain)
        manual = '附注\n关联词条组：'
        manual += (
            '<a href="/projects/21794/strings?context=other" target="_blank">00123</a>'
        )
        self.assertEqual(html.unescape(render(manual, None)), manual)
        self.assertEqual(
            render(old, 'obf:tutorial-deploy'), render(plain, 'obf:tutorial-deploy')
        )

    def test_registry_requires_contiguous_ids_and_unique_descriptions(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'groups.tsv'
            for rows in (
                '00002\tx',
                '1\tx',
                '00001\tx\n00001\ty',
                '00001\tx\n00002\tx',
                '00001\t',
            ):
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    path.write_text('id\tdescription\n' + rows, encoding='utf-8')
                    review_groups.registry(path)
            path.write_text('id\tdescription\n00001\tz\n00002\ta\n', encoding='utf-8')
            self.assertEqual(review_groups.registry(path), {'z': '00001', 'a': '00002'})

    def test_ambiguous_or_unsafe_navigation_rejected(self):
        with self.assertRaises(ValueError):
            review_groups._index({'one': ['key'], 'two': ['key']})
        with self.assertRaises(ValueError):
            render('说明', 'unregistered')
        with self.assertRaises(ValueError):
            render('说明', 'bad">')
        with self.assertRaises(ValueError):
            render('说明', 'recent-unrest', 0)

    def test_jar_headers_refresh_without_duplicating_escaped_constructors(self):
        for method in ('<init>', '<clinit>'):
            key = 'starfarer_obf.jar#000708'
            header = (
                f'{CONTEXT_HEADER}\n中间名：starfarer_obf.C#{method}'
                f'\n原始名：A.{method}'
            )
            before = render(header + '\n注：甲 & 乙', 'obf:production-ship-type-0707')
            merged = merge_context(key, header, {'context': before})
            self.assertEqual(render(merged, 'obf:production-ship-type-0707'), before)

    def test_sync_and_single_upload_use_the_mapping_not_an_incoming_link(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            base = RepoPaths(repo).snapshot
            file = 'data/campaign/rules.json'
            key = 'rules.csv#ARCduringStandoffUnrest$script'
            header = CONTEXT_HEADER + '\n排序键：csv campaign/rules.00001.03'
            source = base / file
            source.parent.mkdir(parents=True)
            row = dict(
                key=key,
                original='text',
                translation='',
                stage=0,
                context=render(
                    header,
                    'obf:tutorial-deploy',
                ),
            )
            source.write_text(json.dumps([row]), encoding='utf-8')
            dest = repo / 'copy'
            sync._prepare_snapshot(
                base,
                {file: {key: 'text'}},
                dest,
                load_exclusions(RepoPaths(ROOT).exclusions),
            )
            target = entries._local_target(repo, 'add', file, key, None, 21794)
            (staged,) = json.loads((dest / file).read_bytes())
            staged['context'] = review_groups.render_text(
                file, key, staged['context'], 21794, source=header
            )
            self.assertEqual(target, staged)
            assert target is not None
            self.assertIn('>00271</a>', target['context'])
            self.assertIn('/projects/21794/', target['context'])
            self.assertNotIn('00265', target['context'])
            self.assertEqual([row], json.loads(source.read_bytes()))
