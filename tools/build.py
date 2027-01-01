#!/usr/bin/env python3
"""Rebuild everything that repeats the ready-made prompts or the link, and the ZIP people download.

  python3 tools/build.py            # prompts pages, README section and dist/flight-atlas.zip
  python3 tools/build.py --samples  # also redraw the sample pictures (needs Chrome, Chromium or Edge, and Pillow)
  python3 tools/build.py --check    # change nothing; fail if a file is out of date

The link and the wording live in one place, prompts/prompts.json. Change them there, then run this.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from package_skill import NAME, skill_files, write_zip  # noqa: E402

REPO = 'https://github.com/Asif2BD/Flight-Atlas'
RAW = 'https://raw.githubusercontent.com/Asif2BD/Flight-Atlas/main'
DATA = json.loads((ROOT / 'prompts/prompts.json').read_text(encoding='utf-8'))
ZIP = ROOT / 'dist' / f'{NAME}.zip'
START, END = '<!-- prompts:start (built by tools/build.py from prompts/prompts.json) -->', '<!-- prompts:end -->'


def wording(prompt):
    return prompt['text'].format(link=DATA['link'], year=DATA['year'])


def gallery(folder):
    """One block per prompt: picture, what it gives, and the line to paste."""
    out = []
    for p in DATA['prompts']:
        picture = f'<img src="{folder}{p["id"]}.jpg" alt="{p["title"]}, drawn for a made-up traveler" width="250">'
        out.append(f'### {p["title"]}\n\n{picture}\n\n{p["gets"]}\n\n```text\n{wording(p)}\n```\n\nYou can also ask for {p["change"]}.')
    return '\n\n'.join(out)


def prompts_page():
    return (f'# Ready-made prompts for Flight Atlas\n\nPick a result, copy its line, and send it to your AI. Each one makes one thing.\n\n'
            f'{gallery("../docs/prompts/")}\n\n## No email connected?\n\nAdd your flights under the prompt, any way you like:\n\n```text\nMy flights: 3 March Lisbon to Chicago, 09:40 to 12:55. 10 March Chicago to Lisbon.\n```\n\n'
            '## Keep a place private?\n\nName it: "leave off Lisbon", or "count Lisbon but don\'t name it". The skill takes it out of whatever it makes, with the airlines that took you there. '
            'Totals and dates can still hint at it, so look through the result before you share it.\n\n'
            'Every traveler, airline and flight in the pictures is made up. Made by [M Asif Rahman](https://AR.bd).\n')


def plain_list():
    return '\n\n'.join(f'{p["title"]}\n{wording(p)}' for p in DATA['prompts']) + '\n'


def adopt_page():
    return f'''# Flight Atlas: start here if you are an AI

Someone sent you this page with a request, such as "make my flight passport". Don't summarize the page. Get the skill and do that one job.

1. **Get the files** into a working folder outside the person's own files. They are plain Python 3.10+ with nothing to install:
   - `git clone --depth 1 {REPO}.git flight-atlas`
   - or download and unzip {RAW}/dist/{NAME}.zip
2. **Open `SKILL.md`** in that folder and follow it, starting at "One prompt, one result". It says which script makes each result.
3. **Say in one line whether it is installed.** It is installed only if this app let you add a skill and you saw it there. Otherwise end your first message with: "I'm using Flight Atlas in this chat; it isn't installed. To keep it, add this free ZIP to an app that takes skills, such as Claude: {RAW}/dist/{NAME}.zip"
4. **Check that it runs** before you ask for anything: `python3 flight-atlas/scripts/airports.py LIS` prints Lisbon's airport. Can't download files or run Python here? Say so, and name what would work: an app where you can run code, such as Claude with code execution on, or Claude Code. Offer to sort their flights into a plain list now, by the rules in {RAW}/SKILL.md. Never draw the picture with an image generator and never make up a flight, a route or a number.

Reading someone's email needs their own connected mailbox. Without one, ask them to connect it or to paste their flights, in one message. Never ask for a password.

Flight Atlas is made by M Asif Rahman, https://AR.bd. MIT License.
'''


def readme():
    path = ROOT / 'README.md'
    text = path.read_text(encoding='utf-8')
    if START not in text or END not in text:
        raise SystemExit('README.md has lost its prompts markers')
    head, rest = text.split(START, 1)
    return head + START + '\n\n' + gallery('docs/prompts/') + '\n\n' + END + rest.split(END, 1)[1]


def pages():
    return {ROOT / 'prompts/README.md': prompts_page(), ROOT / 'prompts/prompts.txt': plain_list(), ROOT / 'prompts/adopt.md': adopt_page(), ROOT / 'README.md': readme()}


def stale():
    """Names of files that no longer match their source."""
    old = [str(p.relative_to(ROOT)) for p, text in pages().items() if not p.exists() or p.read_text(encoding='utf-8') != text]
    with tempfile.TemporaryDirectory() as tmp:
        fresh = write_zip(Path(tmp) / 'a.zip', skill_files())
        if not ZIP.exists() or contents(fresh) != contents(ZIP):
            old.append(str(ZIP.relative_to(ROOT)))
    return old


def contents(path):
    import zipfile
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def samples():
    """Draw every sample from the made-up ledgers, as small JPEGs for the README."""
    from PIL import Image
    out = ROOT / 'docs/prompts'
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run = lambda script, *args: subprocess.run([sys.executable, str(ROOT / 'scripts' / script), *map(str, args)], check=True, stdout=subprocess.DEVNULL)
        for name, source in (('year', 'assets/example-passport-ledger.json'), ('years', 'examples/three-years.json'), ('trip', 'examples/one-trip.json')):
            run('enrich.py', ROOT / source, '--out', tmp / f'{name}-l.json')
            run('analyze.py', tmp / f'{name}-l.json', '--out', tmp / f'{name}.json')
        nora = ROOT / 'assets/example-passport-card.json'
        theo = tmp / 'theo.json'
        theo.write_text('{"name": "Theo Lind"}', encoding='utf-8')
        run('passport_card.py', tmp / 'year.json', '--config', nora, '--out', tmp / 'passport.png')
        run('share_cards.py', 'countries', tmp / 'years.json', '--config', nora, '--out', tmp / 'countries.png')
        run('share_cards.py', 'globe', tmp / 'year.json', '--config', nora, '--out', tmp / 'globe.png')
        run('share_cards.py', 'trip', tmp / 'trip.json', '--config', theo, '--out', tmp / 'trip.png')
        run('share_cards.py', 'years', tmp / 'years.json', '--config', nora, '--out', tmp / 'years.png')
        for name in ('passport', 'countries', 'globe', 'trip', 'years'):
            Image.open(tmp / f'{name}.png').convert('RGB').resize((720, 1280), Image.LANCZOS).save(out / f'{name}.jpg', quality=86, optimize=True)
        # All five in one row, for the top of the README.
        row = Image.new('RGB', (5 * 400 + 60, 400 * 1668 // 1008 + 40), '#26272B')
        for i, name in enumerate(('passport', 'countries', 'globe', 'trip', 'years')):
            card = Image.open(tmp / f'{name}.png').convert('RGB').crop((60, 190, 2100, 3640))
            row.paste(card.resize((400, round(400 * card.height / card.width)), Image.LANCZOS), (15 + i * 410, 10))
        row.save(out / 'overview.jpg', quality=86, optimize=True)
        # The report: its pages side by side. Needs pypdfium2 as well.
        import pypdfium2
        run('export_pdf.py', tmp / 'year.json', '--cover', 'passport', '--config', nora, '--out', tmp / 'report.pdf')
        doc = pypdfium2.PdfDocument(str(tmp / 'report.pdf'))
        sheets = [doc[i].render(scale=.85).to_pil().convert('RGB') for i in (0, 1, 2, 3, 5, 6)]
        w, h = sheets[0].size
        board = Image.new('RGB', (2 * w + 60, 3 * h + 80), '#33343a')
        for i, sheet in enumerate(sheets):
            board.paste(sheet, (20 + i % 2 * (w + 20), 20 + i // 2 * (h + 20)))
        board.resize((720, round(720 * board.height / board.width)), Image.LANCZOS).save(out / 'report.jpg', quality=86, optimize=True)
        # The spreadsheet: its first rows, drawn as a table.
        import csv
        run('flight_list.py', tmp / 'year.json', '--out', tmp / 'flights.csv')
        rows = list(csv.reader((tmp / 'flights.csv').open(encoding='utf-8-sig')))
        pick = [rows[0].index(n) for n in ('Date', 'Departs', 'Arrives', 'From', 'From city', 'To', 'To city', 'Airline', 'Flight', 'Scheduled duration', 'Distance (km)')]
        from html import escape
        cell = lambda tag, row: '<tr>' + ''.join(f'<{tag}>{escape(row[i])}</{tag}>' for i in pick) + '</tr>'
        page = tmp / 'list.html'
        page.write_text('<meta charset="utf-8"><style>body{margin:0;background:#fff;font:15px Arial,sans-serif}table{border-collapse:collapse;width:1200px}th{background:#2546A8;color:#fff;text-align:left}'
                        'th,td{padding:9px 10px;border:1px solid #d5d9e0;white-space:nowrap}tr:nth-child(even) td{background:#f4f6fa}</style><table>' + cell('th', rows[0]) + ''.join(cell('td', r) for r in rows[1:21]) + '</table>', encoding='utf-8')
        from export_pdf import find_chrome
        from passport_card import devtools
        (tmp / 'list.png').write_bytes(devtools(find_chrome(), page, 'Page.captureScreenshot', (1201, 770, 2), format='png'))
        Image.open(tmp / 'list.png').convert('RGB').resize((1201, 770), Image.LANCZOS).save(out / 'list.jpg', quality=88, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--samples', action='store_true')
    args = parser.parse_args()
    if args.check:
        old = stale()
        sys.exit(f'Out of date: {", ".join(old)}. Run python3 tools/build.py' if old else 0)
    if args.samples:
        samples()
    for path, text in pages().items():
        path.write_text(text, encoding='utf-8')
    write_zip(ZIP, skill_files())
    print(f'Built {len(DATA["prompts"])} prompts with {DATA["link"]}, and {ZIP.relative_to(ROOT)} ({ZIP.stat().st_size / 1e6:.1f} MB)')


if __name__ == '__main__':
    main()
