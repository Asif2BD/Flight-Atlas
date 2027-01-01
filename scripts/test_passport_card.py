#!/usr/bin/env python3
"""The Flight Passport card: numbers, privacy settings, layout limits and the PNG step. Synthetic data only."""
import contextlib
import io
import json
import os
import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

import passport_card as card
from analyze import analyze
from enrich import enrich
from merge_ledgers import merge
from render_report import render

ROOT = Path(__file__).resolve().parent.parent


def leg(ident, day, origin, destination, minutes=120, **extra):
    row = {'id': ident, 'traveler_id': 't', 'departure_date': day, 'origin': origin, 'destination': destination, 'status': 'user_confirmed',
           'evidence_ids': ['synthetic'], 'airline': 'Example Air', **extra}
    if minutes:
        row.update(scheduled_minutes=minutes, duration_basis='ticket_advertised')
    return row


def summary(legs, home=('OSL',), start='2025-01-01', end='2025-12-31', as_of=None, **extra):
    data = {'schema_version': 1, 'report': {'title': 'Synthetic', 'start_date': start, 'end_date': end, 'as_of': as_of or end, 'home_airports': list(home)},
            'legs': legs, **extra}
    return analyze(enrich(data)[0])


def draw(s, theme='atlas', **settings):
    return card.draw(s, card.load_config(settings), theme)


ROUND = [leg('a', '2025-03-01', 'OSL', 'LIS', 240), leg('b', '2025-03-08', 'LIS', 'OSL', 235)]
# Oslo - Amsterdam (changing planes) - Lima and back, and a weekend in Reykjavik.
YEAR = [leg('a', '2025-02-01', 'OSL', 'AMS', 110), leg('b', '2025-02-01', 'AMS', 'LIM', 760), leg('c', '2025-02-20', 'LIM', 'AMS', 740),
        leg('d', '2025-02-21', 'AMS', 'OSL', 110), leg('e', '2025-06-06', 'OSL', 'KEF', 165), leg('f', '2025-06-09', 'KEF', 'OSL', 160)]


class NumberTests(unittest.TestCase):
    def test_card_uses_the_analyzed_numbers(self):
        s = summary(YEAR)
        svg, f = draw(s, name='Nora Vale')
        m = s['metrics']
        self.assertEqual((f['flights'], f['km'], f['minutes']), (m['flight_count'], m['estimated_distance_km'], m['scheduled_minutes']))
        self.assertEqual([c['country'] for c in f['countries']], ['NO', 'PE', 'IS'])
        self.assertEqual([c['country'] for c in f['transit']], ['NL'])
        for text in (f'{m["estimated_distance_km"]:,}', '+1 transit', '2025 FLIGHT PASSPORT', card.CREDIT):
            self.assertIn(text, svg)

    def test_bundled_example_runs(self):
        data = json.loads((ROOT / 'assets/example-passport-ledger.json').read_text(encoding='utf-8'))
        enriched, warnings, _ = enrich(data)
        s = analyze(enriched)
        self.assertEqual((warnings, s['warnings'], s['metrics']['open_trip_count']), ([], [], 0))
        _, f = card.draw(s, card.load_config(json.loads((ROOT / 'assets/example-passport-card.json').read_text(encoding='utf-8'))))
        self.assertEqual((f['flights'], len(f['countries']), len(f['transit']), len(f['cities'])), (39, 16, 2, 22))

    def test_comparisons(self):
        self.assertEqual(card.compare(40075)[0], '1.0')
        self.assertEqual(card.compare(961)[0], '0.02')
        self.assertEqual(card.compare(192200)[2:5], ('WAY TO THE MOON', '50', '%'))
        self.assertEqual(card.compare(961)[3], '0.2')
        self.assertEqual(card.compare(768800)[2:5], ('TRIPS TO THE MOON', '2.0', ''))

    def test_flight_time_below_and_above_a_day(self):
        self.assertEqual(card.flight_time(130), [('2', 'h'), ('10', 'm')])
        self.assertEqual(card.flight_time(1440 * 3 + 89), [('3', 'd'), ('1', 'h')])
        self.assertEqual(card.flight_time(1440 * 2 - 10), [('2', 'd'), ('0', 'h')])

    def test_period_titles(self):
        for start, end, want in (('2025-01-01', '2025-12-31', '2025'), ('2023-01-01', '2025-12-31', '2023–2025'), ('2025-01-01', '2025-06-30', 'JAN–JUN 2025'),
                                 ('2025-05-01', '2025-05-31', 'MAY 2025'), ('2024-11-01', '2025-02-28', 'NOV 2024 – FEB 2025'), ('2025-06-04', '2025-06-18', '4–18 JUN 2025'),
                                 ('2024-12-20', '2025-01-05', '20 DEC 2024 – 5 JAN 2025')):
            self.assertEqual(card.period_title(start, end), want)

    def test_year_to_date_says_so(self):
        s = summary(ROUND, as_of='2025-06-30')
        svg, f = draw(s)
        self.assertIn('JAN–JUN 2025 FLIGHT PASSPORT', svg)
        self.assertIn('so far', card.details(f, {}))

    def test_partial_evidence_is_disclosed(self):
        legs = [leg('a', '2025-03-01', 'OSL', 'LIS', None), leg('b', '2025-03-08', 'LIS', 'OSL', status='itinerary_only')]
        svg, _ = draw(summary(legs))
        self.assertIn('1 of 2 flights timed', svg)
        self.assertIn('1 of 2 flights from bookings only', svg)
        full, _ = draw(summary(ROUND))
        self.assertNotIn('flights timed', full)
        self.assertNotIn('bookings only', full)

    def test_airline_spellings_count_once(self):
        legs = [leg('a', '2025-03-01', 'OSL', 'LIS', airline='Demo-Air'), leg('b', '2025-03-08', 'LIS', 'OSL', airline='demo air'),
                leg('c', '2025-04-01', 'OSL', 'KEF', airline=None), leg('d', '2025-04-03', 'KEF', 'OSL')]
        _, f = draw(summary(legs))
        self.assertEqual((f['airlines'], f['unknown_airline']), (['Demo-Air', 'Example Air'], 1))

    def test_no_flights_is_a_clear_error(self):
        with self.assertRaisesRegex(card.CardError, 'no flights'):
            draw(summary([]))
        with self.assertRaisesRegex(card.CardError, 'analyze.py'):
            draw({'legs': []})

    def test_nights_are_never_mentioned(self):
        svg, f = draw(summary(YEAR))
        words = re.sub(r'base64,[A-Za-z0-9+/=]+', '', svg) + card.details(f, {})
        self.assertNotRegex(words.lower(), r'\bnights?\b')


class PrivacyTests(unittest.TestCase):
    def printed(self, svg):
        """All text in the picture, without the embedded fonts and flags."""
        return re.sub(r'base64,[A-Za-z0-9+/=]+', '', svg)

    def test_left_out_country_disappears_but_totals_stay(self):
        s = summary(YEAR)
        full, before = draw(s)
        svg, f = draw(s, leave_out={'countries': ['Peru']})
        self.assertNotIn('LIM', self.printed(svg))
        self.assertEqual((f['flights'], f['km'], f['minutes']), (before['flights'], before['km'], before['minutes']))
        self.assertEqual((len(f['countries']), len(f['cities']), len(f['airports'])), (len(before['countries']) - 1, len(before['cities']) - 1, len(before['airports']) - 1))
        self.assertEqual(svg.count('<image'), full.count('<image') - 1)
        self.assertFalse(any('LIM' in pair for pair in f['pairs']))
        self.assertIn('Left off the card as asked: Peru', card.details(f, {}))

    def test_left_out_city_takes_its_airports_with_it(self):
        svg, f = draw(summary(YEAR), leave_out={'cities': ['lima']})
        self.assertNotIn('LIM', self.printed(svg))
        self.assertNotIn('LIM', f['airports'])
        self.assertIn('the flag of Peru', card.details(f, {}))

    def test_played_down_place_counts_without_being_named(self):
        s = summary(YEAR)
        _, before = draw(s)
        svg, f = draw(s, play_down={'countries': ['PE'], 'airports': ['osl']})
        self.assertNotRegex(self.printed(svg), r'\b(LIM|OSL)\b')
        self.assertEqual((len(f['countries']), len(f['airports']), len(f['pairs'])), (len(before['countries']), len(before['airports']), len(before['pairs'])))

    def test_a_privacy_typo_stops_the_card(self):
        for settings in ({'leave_out': {'countries': ['Perru']}}, {'play_down': {'cities': ['Limma']}}, {'leave_out': {'airports': ['ZZZ']}}):
            with self.assertRaisesRegex(card.CardError, 'nothing in this report matches'):
                draw(summary(YEAR), **settings)

    def test_unknown_settings_are_refused(self):
        for settings in ({'hide': ['PE']}, {'leave_out': ['PE']}, {'leave_out': {'country': ['PE']}}, {'units': 'nm'}, {'portrait': '/nowhere.png'}, {'issued': 'today'}, ['name']):
            with self.assertRaises(card.CardError):
                card.load_config(settings)

    def test_homes_can_be_removed_or_replaced(self):
        s = summary(YEAR)
        self.assertEqual(draw(s, homes=[])[1]['homes'], [])
        self.assertIn('<<LIS', card.machine_lines(draw(s, homes=['lis'])[1], {})[1])

    def test_home_airports_without_flights_obey_the_privacy_settings(self):
        s = summary(ROUND, home=['OSL', 'TRF'])
        self.assertIn('TRF', self.printed(draw(s)[0]))
        for settings in ({'leave_out': {'countries': ['NO']}}, {'play_down': {'countries': ['Norway']}}, {'leave_out': {'cities': ['Torp']}}, {'play_down': {'airports': ['TRF']}}):
            self.assertNotIn('TRF', self.printed(draw(s, **settings)[0]), settings)

    def test_private_ledger_fields_never_reach_the_card(self):
        legs = [dict(l, evidence_ids=['secret-ref'], evidence_note='secret-note', operating_flight='ZZ777') for l in ROUND]
        svg, f = draw(summary(legs))
        for secret in ('secret-ref', 'secret-note', 'ZZ777'):
            self.assertNotIn(secret, svg + card.details(f, {}))


class LayoutTests(unittest.TestCase):
    def test_flags_fit_from_one_to_a_hundred(self):
        for visited in (1, 2, 12, 13, 24, 30, 36, 60, 100):
            for transit in (0, 1, 9):
                size, step, small, extra, rows = card.flag_layout(visited, transit)
                f = {'countries': [{'country': 'NO'}] * visited, 'transit': [{'country': 'NL'}] * transit}
                svg, height = card.flag_rows(f, card.PALETTES['atlas'], {'NO': '<svg/>', 'NL': '<svg/>'})
                xs = [(float(x), float(w)) for x, w in re.findall(r'<image[^>]* x="([-\d.]+)"[^>]* width="([\d.]+)"', svg)]
                self.assertEqual(len(xs), visited + transit)
                self.assertGreater(min(x for x, _ in xs), card.CX0 + 10, (visited, transit))
                self.assertLess(max(x + w for x, w in xs), card.CX1 - 10, (visited, transit))
                self.assertLessEqual(height, 92)
        self.assertEqual(card.flag_layout(1, 0)[4], 1)
        self.assertEqual(card.flag_layout(36, 0)[4], 2)

    def test_every_airport_country_has_a_flag(self):
        from airports import table
        flags = set(card._json('flags.json')) | {'KS'}
        self.assertEqual({a['country'] for a in table().values()} - flags, set())

    def test_unknown_flag_falls_back_to_letters(self):
        svg, _ = card.flag_rows({'countries': [{'country': 'QQ'}], 'transit': []}, card.PALETTES['atlas'], {})
        self.assertIn('>QQ<', svg)

    def test_pacific_route_leaves_one_side_and_returns_on_the_other(self):
        s = summary([leg('a', '2025-03-01', 'AKL', 'SCL', 680), leg('b', '2025-03-09', 'SCL', 'AKL', 740)], home=['AKL'])
        path = card.route_path(next(iter(draw(s)[1]['pairs'].values())))
        self.assertEqual(path.count('M'), 2)
        for part in path.split('M')[1:]:
            xs = [float(p.split()[0]) for p in part.split('L')]
            self.assertTrue(all(abs(a - b) < 100 for a, b in zip(xs, xs[1:])))

    def test_polar_and_same_airport_routes_stay_on_the_map(self):
        for p in ((-45.0, 170.5, -33.9, 18.4), (64.1, -21.9, 35.5, 139.8), (60.2, 11.1, 60.2, 11.1)):
            ys = [float(v) for v in re.findall(r'[ML][\d.]+ ([\d.]+)', card.route_path(p))]
            self.assertTrue(all(310 < y < 800 for y in ys), p)

    def test_long_and_accented_names(self):
        self.assertEqual(card.ascii_name('Zoë D’Ávila-Łuczak'), "ZOE D'AVILA-LUCZAK")
        f = draw(summary(ROUND))[1]
        for name, head in (('Zoë D’Ávila-Łuczak', '2025<<DAVILA<LUCZAK<<ZOE<'), ('Maximiliana Konstantinopolitanskaya Featherstonehaugh', '2025<<FEATHERSTONEHAUGH<<'),
                           ('Cher', '2025<<CHER<<'), ('Ζωή Παππά', '2025<<FLIGHT<PASSPORT<'), (None, '2025<<FLIGHT<PASSPORT<'), ('- .', '2025<<FLIGHT<PASSPORT<')):
            lines = card.machine_lines(f, {'name': name})
            self.assertTrue(lines[0].startswith(head), lines[0])
            self.assertEqual([len(line) for line in lines], [44, 44])
            self.assertTrue(lines[0].endswith('<2<FLIGHTS'))
            draw(summary(ROUND), name=name)
        for given, head in (('Vale, Nora', 'VALE<NORA<'), ('VALE<<NORA', 'VALE<<NORA<'), ('Łuczak<<Zoë', 'LUCZAK<<ZOE<')):
            self.assertTrue(card.machine_lines(f, {'mrz_name': given})[0].startswith('2025<<' + head), given)

    def test_dotted_name_keeps_inside_the_page(self):
        for name in ('Bo', 'Nora Vale', 'Alexandra Maria Montgomery', 'Maximiliana Konstantinopolitanskaya-Featherstonehaugh', 'Ζωή Παππά'):
            svg = card.dotted_name(name, card.PALETTES['atlas'], 768)
            self.assertGreaterEqual(int(re.search(r'translate\(\d+ (\d+)\)', svg).group(1)), 396)

    def test_long_title_and_subtitle_shrink_then_shorten(self):
        svg, _ = draw(summary(ROUND), title='W' * 200, subtitle=['PASSPORT'] * 12)
        self.assertNotIn('W' * 60, svg)
        self.assertIn('…', svg)
        for words in (['PASSPORT'] * 12, ['P' * 300], ['PASSPORT', 'PASS'], ['جواز سفر'] * 30):
            line = re.search(r'font-size="([\d.]+)"[^>]*xml:space="preserve">((?:<tspan>[^<]*</tspan>)+)</text>', draw(summary(ROUND), subtitle=words)[0])
            text = re.sub(r'<[^>]+>|[\u2068\u2069]', '', line.group(2))
            self.assertTrue(text)
            self.assertLessEqual(card.text_width(text, float(line.group(1)), 600, 1), card.RX - card.LX - 179)

    def test_every_theme_and_untrusted_text(self):
        for theme in card.PALETTES:
            svg, _ = draw(summary(YEAR), theme, name='<b>Nora & "Vale"</b>', title='<script>alert(1)</script>', subtitle=['<i>x</i>', 'جواز سفر'])
            self.assertNotIn('<script>', svg)
            self.assertNotIn('<i>', svg)
            import xml.dom.minidom
            xml.dom.minidom.parseString(svg.encode('utf-8'))

    def test_portrait_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp) / 'me.jpg', Path(tmp) / 'me.gif'
            good.write_bytes(b'\xff\xd8\xff\xe0rest')
            bad.write_bytes(b'GIF89a')
            self.assertIn('data:image/jpeg;base64,', draw(summary(ROUND), portrait=str(good))[0])
            self.assertIn('data:image/jpeg', card.draw(summary(ROUND), card.load_config({'portrait': 'me.jpg'}, tmp))[0])
            with self.assertRaisesRegex(card.CardError, 'PNG, JPEG or WebP'):
                draw(summary(ROUND), portrait=str(bad))


class PlaceCorrectionTests(unittest.TestCase):
    """Ledger `visits` and `airport_only`: places flights miss, and stops that were only an airport."""

    def test_visits_add_cities_and_countries_everywhere(self):
        visits = [{'city': 'Bergen', 'country': 'no', 'date': '2025-05-02', 'status': 'documented'}, {'country': 'SE', 'status': 'user_confirmed'},
                  {'city': 'Haarlem', 'country': 'NL', 'date': '2025-02-20', 'status': 'user_confirmed'}, {'city': 'lisbon', 'country': 'PT', 'status': 'documented'}]
        s = summary(YEAR + [leg('g', '2025-09-01', 'OSL', 'LIS'), leg('h', '2025-09-05', 'LIS', 'OSL')], visits=visits)
        places = s['places']
        self.assertEqual({c['country'] for c in places['countries']}, {'NO', 'PE', 'IS', 'SE', 'NL', 'PT'})
        self.assertEqual(places['transit_only_countries'], [])
        self.assertEqual(sorted(c['city'] for c in places['cities'] if c['country'] == 'PT'), ['Lisbon'])
        self.assertEqual(next(c for c in places['countries'] if c['country'] == 'SE')['cities'], [])
        self.assertEqual(s['metrics']['flight_count'], 8)
        self.assertIn('Sweden', card.details(draw(s)[1], {}))
        render(s)  # the full report accepts them too

    def test_unusable_visits_are_dropped_with_a_warning(self):
        visits = [{'city': 'Lima', 'country': 'Peru', 'status': 'documented'}, {'city': 'Bergen', 'country': 'NO', 'status': 'inferred'},
                  {'city': 'Bergen', 'country': 'NO', 'date': '2024-05-02', 'status': 'documented'}, {'city': 'Bergen', 'country': 'NO', 'date': 'May', 'status': 'documented'}, 'Bergen']
        s = summary(ROUND, visits=visits)
        self.assertEqual(len([w for w in s['warnings'] if 'ignored' in w]), 5)
        self.assertEqual(s['metrics']['visited_city_count'], 2)

    def test_visits_after_the_evidence_cutoff_wait(self):
        visits = [{'city': 'Bergen', 'country': 'NO', 'date': '2025-09-01', 'status': 'documented'}]
        s = summary(ROUND, as_of='2025-06-30', visits=visits)
        self.assertEqual(s['metrics']['visited_city_count'], 2)
        self.assertTrue(any('evidence cutoff' in w for w in s['warnings']))

    def test_airport_only_turns_a_long_stop_into_transit(self):
        legs = [leg('a', '2025-02-01', 'OSL', 'AMS'), leg('b', '2025-02-05', 'AMS', 'LIM'), leg('c', '2025-02-20', 'LIM', 'OSL')]
        self.assertIn('NL', {c['country'] for c in summary(legs)['places']['countries']})
        s = summary(legs, airport_only=['ams', 'OSL', 'GRU'])
        self.assertEqual([c['country'] for c in s['places']['transit_only_countries']], ['NL'])
        self.assertIn('NO', {c['country'] for c in s['places']['countries']})  # a home is never only an airport
        self.assertEqual(sum('airport_only' in w for w in s['warnings']), 2)

    def test_merge_keeps_both_lists(self):
        part = {'report': {}, 'legs': [], 'visits': [{'city': 'Bergen', 'country': 'NO', 'status': 'documented'}], 'airport_only': ['AMS']}
        out, _ = merge([part, part])
        self.assertEqual((len(out['visits']), out['airport_only']), (1, ['AMS']))


def png(width, height, channels=3):
    rows = b''.join(b'\0' + bytes([y % 256]) * (width * channels) for y in range(height))
    chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2 if channels == 3 else 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')


class FileTests(unittest.TestCase):
    def test_crop_keeps_the_top_rows(self):
        data, width = card.crop_png(png(4, 10, 4), 6)
        self.assertEqual((width, struct.unpack('>II', data[16:24])), (4, (4, 6)))
        at = data.index(b'IDAT')
        size = struct.unpack('>I', data[at - 4:at])[0]
        self.assertEqual(len(zlib.decompress(data[at + 4:at + 4 + size])), 6 * (1 + 4 * 4))
        with self.assertRaises(card.CardError):
            card.crop_png(png(4, 5), 6)

    @unittest.skipUnless(os.name == 'posix', 'uses a small script as the browser')
    def test_plain_screenshot_path(self):
        """A stand-in browser that, like some versions, captures more rows than the card has."""
        with tempfile.TemporaryDirectory() as tmp:
            source, browser, out = Path(tmp) / 'shot.png', Path(tmp) / 'browser', Path(tmp) / 'card.png'
            source.write_bytes(png(card.W, card.H + 200))
            browser.write_text(f'#!{sys.executable}\nimport shutil,sys\nt=[a for a in sys.argv if a.startswith("--screenshot=")][0].split("=",1)[1]\nshutil.copy({str(source)!r},t)\n')
            browser.chmod(0o755)
            self.assertTrue(card.shoot_chrome(str(browser), Path(tmp) / 'x.html', out, 1))
            self.assertEqual(struct.unpack('>II', out.read_bytes()[16:24]), (card.W, card.H))

    def run_main(self, tmp, *args, chrome=None):
        (Path(tmp) / 's.json').write_text(json.dumps(summary(ROUND)), encoding='utf-8')
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['passport_card.py', str(Path(tmp) / 's.json'), *args]), mock.patch.object(card, 'find_chrome', lambda: chrome), \
                mock.patch.object(card, 'shoot_playwright', lambda *a: False), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            card.main()
        return out.getvalue()

    def test_without_a_browser_the_html_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(SystemExit, 'No browser found'):
                self.run_main(tmp, '--out', str(Path(tmp) / 'card.png'))
            self.assertIn('FLIGHT PASSPORT', (Path(tmp) / 'card.html').read_text(encoding='utf-8'))

    def test_svg_and_html_output_with_config_beside_the_portrait(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'me.png').write_bytes(png(4, 4))
            (Path(tmp) / 'card.json').write_text(json.dumps({'name': 'Nora Vale', 'portrait': 'me.png'}), encoding='utf-8')
            for name in ('card.svg', 'card.html'):
                printed = self.run_main(tmp, '--out', str(Path(tmp) / name), '--config', str(Path(tmp) / 'card.json'), '--theme', 'midnight')
                self.assertIn('Countries and territories (2): Norway: Oslo; Portugal: Lisbon', printed)
                self.assertIn('VALE&lt;&lt;NORA', (Path(tmp) / name).read_text(encoding='utf-8'))
            (Path(tmp) / 'card.json').write_text('{"leave_out": {"cities": ["Atlantis"]}}', encoding='utf-8')
            with self.assertRaisesRegex(SystemExit, 'Card problem'):
                self.run_main(tmp, '--out', str(Path(tmp) / 'x.svg'), '--config', str(Path(tmp) / 'card.json'))

    def test_real_browser_when_there_is_one(self):
        chrome = card.find_chrome()
        if not chrome:
            self.skipTest('no Chrome, Chromium or Edge here')
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'card.png'
            if not card.save_png(draw(summary(ROUND))[0], out, 1):
                self.skipTest('the browser here cannot take pictures')
            self.assertEqual(struct.unpack('>II', out.read_bytes()[16:24]), (card.W, card.H))


if __name__ == '__main__':
    unittest.main()
