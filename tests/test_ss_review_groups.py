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
from ss_tool.review_groups import render

ROOT = Path(__file__).resolve().parents[1]


class ReviewGroupsTest(unittest.TestCase):
    def test_flat_catalog_covers_write_groups_and_dependencies(self):
        rows = review_groups.catalog(ROOT)
        groups = defaultdict(set)
        by_key = {}
        for group, file, key in rows:
            self.assertNotIn(key, by_key)
            by_key[key] = group
            groups[group].add(file)
            context = render(CONTEXT_HEADER, group, 21794)
            self.assertEqual(context.count('<a '), 1)
            href = urlsplit(context.split('"')[1])
            self.assertEqual(href.path, '/projects/21794/strings')
            self.assertEqual(parse_qs(href.query), {'context': [f'[RG:{group}]']})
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
        for path in (ROOT / 'para_tranz/jar_v3/review_groups').glob('*.tsv'):
            for name, members in v3_snapshot.review_table(path, set(by_key)).items():
                self.assertEqual(len({by_key[k] for k in members}), 1, name)
        for name, members in v3_snapshot.related_keys().items():
            self.assertEqual(len({by_key[k] for k in members}), 1, name)

    def test_escape_only_text_and_refresh_one_link(self):
        note = '说明：<init> & <a href="other">不能点击</a>\r\n附注'
        text = render(note, 'obf:tutorial-deploy')
        self.assertEqual(text.count('<a '), 1)
        self.assertIn('&lt;init&gt; &amp; &lt;a', text)
        self.assertIn(
            '/projects/3489/strings?context=%5BRG%3Aobf%3Atutorial-deploy%5D', text
        )
        self.assertEqual(render(text, 'obf:tutorial-deploy'), text)
        updated = render(text + '\r\n补充', 'new', 21794)
        self.assertNotIn('tutorial-deploy', updated)
        self.assertNotIn('3489', updated)
        self.assertEqual(updated.count('[RG:new]'), 1)
        self.assertEqual(html.unescape(render(updated, None)), note + '\r\n补充')
        self.assertEqual(render('&#60;script&#62;', None), '&amp;#60;script&amp;#62;')

    def test_ambiguous_or_unsafe_navigation_rejected(self):
        with self.assertRaises(ValueError):
            review_groups._index({'one': ['key'], 'two': ['key']})
        with self.assertRaises(ValueError):
            render('人工附注 [RG:other]', 'group')
        with self.assertRaises(ValueError):
            render('说明', 'bad">')
        with self.assertRaises(ValueError):
            render('说明', 'group', 0)

    def test_jar_headers_refresh_without_duplicating_escaped_constructors(self):
        for method in ('<init>', '<clinit>'):
            key = 'starfarer_obf.jar#000708'
            header = (
                f'{CONTEXT_HEADER}\n中间名：starfarer_obf.C#{method}'
                f'\n原始名：A.{method}'
            )
            before = render(header + '\n注：甲 & 乙', 'old')
            merged = merge_context(key, header, {'context': before})
            self.assertEqual(render(merged, 'old'), before)

    def test_sync_and_single_upload_use_the_mapping_not_an_incoming_link(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            base = repo / 'para_tranz/output'
            file = 'data/campaign/rules.json'
            key = 'rules.csv#ARCduringStandoffUnrest$script'
            source = base / file
            source.parent.mkdir(parents=True)
            row = dict(
                key=key,
                original='text',
                translation='',
                stage=0,
                context=render(CONTEXT_HEADER, 'wrong'),
            )
            source.write_text(json.dumps([row]), encoding='utf-8')
            dest = repo / 'copy'
            sync._prepare_snapshot(base, {file: {key: 'text'}}, dest, 21794)
            target = entries._local_target(repo, 'add', file, key, None, 21794)
            self.assertEqual([target], json.loads((dest / file).read_bytes()))
            assert target is not None
            self.assertIn('[RG:recent-unrest]', target['context'])
            self.assertIn('/projects/21794/', target['context'])
            self.assertNotIn('wrong', target['context'])
            self.assertEqual([row], json.loads(source.read_bytes()))
