#!/usr/bin/env python3
"""Checks on the repository itself: the built files match their source, and the prompts point where they should."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'scripts')]
import build  # noqa: E402
import passport_card as pc  # noqa: E402
import share_cards as sc  # noqa: E402
from analyze import analyze  # noqa: E402
from enrich import enrich  # noqa: E402


class RepoTests(unittest.TestCase):
    def test_built_files_are_current(self):
        self.assertEqual(build.stale(), [], 'run python3 tools/build.py')

    def test_each_prompt_is_one_line_with_the_link_and_a_picture(self):
        ids = [p['id'] for p in build.DATA['prompts']]
        self.assertEqual(len(ids), len(set(ids)))
        for p in build.DATA['prompts']:
            line = build.wording(p)
            self.assertNotIn('\n', line)
            self.assertTrue(line.endswith(build.DATA['link']), line)
            self.assertLess(len(line), 200)
            self.assertTrue((ROOT / f'docs/prompts/{p["id"]}.jpg').exists(), p['id'])

    def test_the_link_is_written_in_one_place(self):
        """Apart from the built files, a short link lives only in prompts.json."""
        link = build.DATA['link']
        if link == build.REPO:
            return
        for path in [ROOT / 'SKILL.md', *ROOT.glob('references/*.md'), *ROOT.glob('scripts/*.py')]:
            self.assertNotIn(link, path.read_text(encoding='utf-8'), path.name)

    def test_readme_links_exist(self):
        for doc in (ROOT / 'README.md', ROOT / 'prompts/README.md'):
            text = doc.read_text(encoding='utf-8')
            for target in re.findall(r'\]\(([^)#]+)\)|<img src="([^"]+)"', text):
                target = next(t for t in target if t)
                if not target.startswith('http'):
                    self.assertTrue((doc.parent / target).exists(), f'{doc.name}: {target}')

    def test_version_is_the_same_everywhere(self):
        version = re.search(r'version: (\S+)', (ROOT / 'SKILL.md').read_text(encoding='utf-8')).group(1)
        self.assertIn(f'version-{version}-', (ROOT / 'README.md').read_text(encoding='utf-8'))

    def test_made_up_travelers_run_clean(self):
        for name, flights, countries in (('three-years', 79, 22), ('one-trip', 5, None)):
            ledger, warnings, _ = enrich(json.loads((ROOT / f'examples/{name}.json').read_text(encoding='utf-8')))
            s = analyze(ledger)
            self.assertEqual((warnings, s['warnings'], s['metrics']['flight_count'], s['metrics']['open_trip_count']), ([], [], flights, 0))
            if countries:
                self.assertEqual(s['metrics']['visited_country_count'], countries)
            sc.draw('trip' if name == 'one-trip' else 'years', s, pc.load_config({}))


if __name__ == '__main__':
    unittest.main()
