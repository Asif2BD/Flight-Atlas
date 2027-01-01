#!/usr/bin/env python3
"""Build the full Flight Atlas report as a PDF: cover page, maps, charts, every trip and every flight.

  python3 export_pdf.py summary.json --out flight-report.pdf --theme atlas --layout routes

It renders the full HTML report (cover on its own first page) and prints it with the first
engine it finds: headless Chrome, Chromium or Edge; the WeasyPrint Python package; or
wkhtmltopdf. If none is available it keeps the HTML and says so, so the report can be printed
from any browser (File > Print > Save as PDF). Stdlib only apart from the optional engines.
Always open the PDF and check every page before sending it.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from render_report import render

CHROMES = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge', 'msedge', 'chrome')
MAC_APPS = ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
            '/Applications/Chromium.app/Contents/MacOS/Chromium',
            '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge')
WIN_APPS = (r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')


def find_chrome():
    override = os.environ.get('FLIGHT_ATLAS_CHROME')
    if override and os.path.exists(override):
        return override
    for name in CHROMES:
        path = shutil.which(name)
        if path:
            return path
    for path in MAC_APPS + WIN_APPS:
        if os.path.exists(path):
            return path
    # Browsers that Playwright downloaded are not on the PATH.
    for root in filter(None, (os.environ.get('PLAYWRIGHT_BROWSERS_PATH'), os.path.expanduser('~/.cache/ms-playwright'), '/opt/pw-browsers')):
        for pattern in ('chromium-*/chrome-linux*/chrome', 'chromium_headless_shell-*/chrome-*/*headless*shell'):
            found = [p for p in sorted(Path(root).glob(pattern), reverse=True) if os.access(p, os.X_OK)]
            if found:
                return str(found[0])
    return None


def with_chrome(binary, html_path, pdf_path):
    command = [binary, '--headless', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
               f'--print-to-pdf={pdf_path}', Path(html_path).resolve().as_uri()]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    return result.returncode == 0 and Path(pdf_path).exists() and Path(pdf_path).stat().st_size > 0


def with_devtools(binary, html_path, pdf_path):
    """Chrome over its DevTools pipe. Tried first: some builds hang or do nothing on --print-to-pdf."""
    from passport_card import devtools  # imported here because passport_card needs find_chrome from this module
    data = devtools(binary, html_path, 'Page.printToPDF', timeout=120, printBackground=True, preferCSSPageSize=True)
    if data and data.startswith(b'%PDF'):
        Path(pdf_path).write_bytes(data)
        return True
    return False


def with_weasyprint(html_path, pdf_path):
    try:
        import weasyprint  # optional
    except ImportError:
        return False
    weasyprint.HTML(filename=str(html_path)).write_pdf(str(pdf_path))
    return Path(pdf_path).exists()


def with_wkhtmltopdf(html_path, pdf_path):
    binary = shutil.which('wkhtmltopdf')
    if not binary:
        return False
    result = subprocess.run([binary, '--enable-local-file-access', '--print-media-type', str(html_path), str(pdf_path)], capture_output=True, text=True, timeout=120)
    return result.returncode == 0 and Path(pdf_path).exists()


def page_count(pdf_path):
    """Page count when it can be read cheaply, else None (compressed PDFs hide it from a byte scan)."""
    try:
        import pypdfium2  # optional
        return len(pypdfium2.PdfDocument(str(pdf_path)))
    except Exception:
        pass
    counts = [int(n) for n in re.findall(rb'/Type\s*/Pages\b[^>]*?/Count\s+(\d+)', Path(pdf_path).read_bytes())]
    return max(counts) if counts else None


def passport_cover(document, summary, theme, config):
    """Put the Flight Passport on the first page, edge to edge, in place of the map cover."""
    import base64
    from passport_card import PALETTES, draw  # needs find_chrome from this module, so not imported at the top
    svg, _ = draw(summary, config, theme)
    svg = re.sub(r'<g class="pattern".*?</g></g>', '', svg, flags=re.S)  # its letters would fill the PDF's copyable text
    top, middle, end = PALETTES[theme]['back']
    page = (f'<style>@page card{{margin:0}}.card-page{{display:flex;justify-content:center;background:linear-gradient({top},{middle},{end})}}.card-page img{{display:block;width:100%;max-width:560px;height:auto}}'
            '@media print{.card-page{page:card;break-after:page;width:100%;height:100vh;-webkit-print-color-adjust:exact;print-color-adjust:exact}.card-page img{width:auto;max-width:none;height:100vh}}</style>'
            f'<section class="card-page" aria-label="Flight passport"><img alt="Flight passport" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}"></section>')
    return document.replace('<main>', page + '<main>', 1)


def export(summary, pdf_path, theme='atlas', layout='routes', engine='auto', keep_html=None, cover='map', config=None):
    from privacy import redact
    document, _ = render(redact(summary, config), theme, layout, cover_page=cover == 'map')
    if cover == 'passport':
        document = passport_cover(document, summary, theme, config)
    pdf_path = Path(pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    html_path = Path(keep_html) if keep_html else Path(tempfile.mkdtemp()) / 'flight-report.html'
    html_path.write_text(document, encoding='utf-8')
    attempts = []
    chrome = find_chrome() if engine in ('auto', 'chrome') else None
    if chrome:
        attempts.append(('chrome', lambda: with_devtools(chrome, html_path, pdf_path)))
        attempts.append(('chrome', lambda: with_chrome(chrome, html_path, pdf_path)))
    if engine in ('auto', 'weasyprint'):
        attempts.append(('weasyprint', lambda: with_weasyprint(html_path, pdf_path)))
    if engine in ('auto', 'wkhtmltopdf'):
        attempts.append(('wkhtmltopdf', lambda: with_wkhtmltopdf(html_path, pdf_path)))
    for name, attempt in attempts:
        try:
            if attempt():
                if not keep_html:  # a private report does not stay behind in the temporary folder
                    shutil.rmtree(html_path.parent, ignore_errors=True)
                return name, html_path
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    return None, html_path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('summary', type=Path)
    parser.add_argument('--out', required=True, type=Path, help='PDF to write')
    parser.add_argument('--theme', choices=['atlas', 'midnight', 'boarding-pass', 'executive'], default='atlas')
    parser.add_argument('--layout', choices=['routes', 'points', 'globe', 'journey', 'timeline'], default='routes')
    parser.add_argument('--engine', choices=['auto', 'chrome', 'weasyprint', 'wkhtmltopdf'], default='auto')
    parser.add_argument('--cover', choices=['map', 'passport'], default='map', help='first page: the map cover of the chosen layout, or the Flight Passport')
    parser.add_argument('--config', type=Path, help='passport_card.py settings: leave_out and play_down for the whole report, name and portrait for --cover passport')
    parser.add_argument('--html', type=Path, help='also keep the full HTML here')
    args = parser.parse_args()
    try:
        from passport_card import CardError, load_config
        summary = json.loads(args.summary.read_text(encoding='utf-8'))
        config = load_config(json.loads(args.config.read_text(encoding='utf-8')) if args.config else {}, args.config.parent if args.config else '.')
    except (OSError, json.JSONDecodeError) as error:
        sys.exit(f'Could not read summary or config: {error}')
    except CardError as error:
        sys.exit(f'Cover problem: {error}')
    try:
        engine, html_path = export(summary, args.out, args.theme, args.layout, args.engine, args.html, args.cover, config)
    except CardError as error:
        sys.exit(f'Cover problem: {error}')
    if not engine:
        if not args.html:
            html_path = shutil.move(str(html_path), args.out.with_suffix('.html'))
        sys.exit(f'No PDF engine found (Chrome, Chromium, Edge, WeasyPrint or wkhtmltopdf). '
                 f'The full report is at {html_path}: open it in a browser and use Print > Save as PDF.')
    print(json.dumps({'pdf': str(args.out), 'pages': page_count(args.out), 'engine': engine, **({'html': str(html_path)} if args.html else {})}))


if __name__ == '__main__':
    main()
