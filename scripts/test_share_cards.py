#!/usr/bin/env python3
"""The countries, globe, trip and years pictures, the flight list and the passport cover of the PDF. Synthetic data only."""
import base64
import csv
import io
import contextlib
import json
import re
import sys
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path
from unittest import mock

import export_pdf
import flight_list
import passport_card as pc
import share_cards as sc
from analyze import analyze
from enrich import enrich
from privacy import redact
from render_report import render
from test_passport_card import YEAR, leg, summary

ROOT = Path(__file__).resolve().parent.parent
TRAIN = [leg('a', '2025-06-01', 'EDI', 'CPH', 115), leg('b', '2025-06-05', 'ARN', 'HEL', 60), leg('c', '2025-06-09', 'HEL', 'EDI', 170)]
BY_TRAIN = [{'id': 'g', 'after_id': 'a', 'before_id': 'b', 'from': 'CPH', 'to': 'ARN', 'status': 'user_confirmed', 'mode': 'train', 'via': [{'city': 'Malmo', 'country': 'SE'}]}]
YEARS = [leg('p', '2023-04-01', 'OSL', 'LIS', 240), leg('q', '2023-04-09', 'LIS', 'OSL', 235), leg('r', '2024-04-01', 'OSL', 'LIS', 240),
         leg('s', '2024-04-09', 'LIS', 'OSL', 235)] + YEAR


def draw(card, s, theme='atlas', trip=None, **settings):
    svg, f, lines = sc.draw(card, s, pc.load_config(settings), theme, trip)
    xml.dom.minidom.parseString(svg)
    return svg, f, lines


def words(svg):
    return re.findall(r'>([^<>]+)</t', svg)


class CardTests(unittest.TestCase):
    def test_every_card_in_every_palette_carries_the_credit(self):
        s = summary(YEARS, start='2023-01-01')
        for card in sc.CARDS:
            for theme in pc.PALETTES:
                svg, _, _ = draw(card, s, theme, trip='trip-1' if card == 'trip' else None, name='Nora Vale')
                self.assertIn(pc.CREDIT, svg, (card, theme))

    def test_countries_lists_stays_and_keeps_plane_changes_apart(self):
        svg, f, _ = draw('countries', summary(YEAR))
        shown = words(svg)
        self.assertIn('3 COUNTRIES', shown)
        for name in ('Iceland', 'Norway', 'Peru', 'Only changed planes in Netherlands'):
            self.assertIn(name, shown)
        self.assertNotIn('Netherlands', shown)

    def test_countries_fit_from_one_to_a_hundred(self):
        codes = [c for c in json.loads((pc.KIT / 'flags.json').read_text(encoding='utf-8')) if len(c) == 2][:100]
        for n in (1, 7, 16, 33, 64, 100):
            f = {'countries': [{'country': c, 'name': 'Saint Somewhere and the Islands'} for c in codes[:n]], 'cities': [],
                 'left_out': {k: [] for k in pc.PLACE_KINDS}, 'played_down': {k: [] for k in pc.PLACE_KINDS}}
            svg = sc.name_grid(f, pc.PALETTES['atlas'], 1136, 1732)
            ys = [float(y) for y in re.findall(r' y="([\d.]+)"', svg)]
            self.assertTrue(1100 < min(ys) and max(ys) < 1745, n)
            self.assertEqual(svg.count('<image'), n)

    def test_globe_shows_each_airport_on_one_of_its_sides(self):
        s = summary(YEAR + [leg('x', '2025-09-01', 'OSL', 'SYD', 1300), leg('y', '2025-09-20', 'SYD', 'OSL', 1300)])
        svg, _, lines = draw('globe', s)
        self.assertIn('THE OTHER SIDE', svg)
        self.assertTrue(lines)
        near, _, _ = draw('globe', summary(YEAR[4:]))
        self.assertNotIn('THE OTHER SIDE', near)

    def test_trip_needs_a_choice_and_counts_only_itself(self):
        s = summary(YEAR)
        with self.assertRaisesRegex(pc.CardError, 'trip-1 2025-02-01 to 2025-02-21 OSL-AMS-LIM-AMS-OSL'):
            draw('trip', s)
        with self.assertRaisesRegex(pc.CardError, 'no trip-9'):
            draw('trip', s, trip='trip-9')
        svg, f, _ = draw('trip', s, trip='trip-1')
        self.assertEqual((f['flights'], [c['name'] for c in f['countries']], [c['name'] for c in f['transit']]), (4, ['Peru'], ['Netherlands']))
        self.assertIn('LIMA', words(svg))
        self.assertIn('12 h 40 m', svg)
        self.assertEqual(draw('trip', summary(YEAR[4:]))[1]['flights'], 2)  # a single trip needs no choice

    def test_trip_shows_the_train_and_places_reached_by_it(self):
        s = summary(TRAIN, home=['EDI'], ground_segments=BY_TRAIN)
        svg, f, _ = draw('trip', s)
        self.assertIn('by train from Copenhagen to Stockholm', svg)
        self.assertEqual({c['name'] for c in f['countries']}, {'Denmark', 'Sweden', 'Finland'})

    def test_trip_right_round_the_world_uses_the_flat_map(self):
        legs = [leg('a', '2025-01-02', 'OSL', 'YHZ', 500), leg('b', '2025-01-08', 'YHZ', 'HNL', 660), leg('c', '2025-01-15', 'HNL', 'SYD', 620), leg('d', '2025-01-25', 'SYD', 'OSL', 1300)]
        svg, _, _ = draw('trip', summary(legs))
        self.assertIn('id="land"', svg)
        self.assertNotIn('id="g1"', svg)

    def test_years_count_each_year_and_its_new_countries(self):
        s = summary(YEARS, start='2023-01-01')
        rows = sc.year_rows(s, pc.facts(s, pc.load_config({})))
        self.assertEqual([(r['year'], r['flights'], r['countries'], r['new']) for r in rows], [(2023, 2, 2, None), (2024, 2, 2, 0), (2025, 6, 3, 2)])
        self.assertEqual(sum(r['km'] for r in rows), s['metrics']['estimated_distance_km'])
        svg, _, lines = draw('years', s)
        self.assertIn('2023–2025, YEAR BY YEAR', words(svg))
        self.assertIn('2025: 6 flights', lines[0])
        with self.assertRaisesRegex(pc.CardError, 'two calendar years'):
            draw('years', summary(YEAR))

    def test_years_table_for_long_histories_and_part_years(self):
        legs = [leg(f'{y}{k}', f'{y}-05-0{k + 1}', *ends, 240) for y in range(1998, 2026) for k, ends in enumerate((('OSL', 'LIS'), ('LIS', 'OSL')))]
        svg, _, lines = draw('years', summary(legs, start='1998-03-01', as_of='2025-12-31'))
        self.assertEqual(svg.count('class="bar"'), sc.MAX_YEARS)
        self.assertTrue(any('4 earlier ones' in l for l in lines))
        svg, _, _ = draw('years', summary(YEARS, start='2023-01-01', as_of='2025-06-30'))
        self.assertIn(' so far', svg)

    def test_private_places_stay_off_every_card(self):
        s = summary(YEARS, start='2023-01-01')
        for card in sc.CARDS:
            svg, _, _ = draw(card, s, trip='trip-3' if card == 'trip' else None, leave_out={'countries': ['Peru']}, play_down={'cities': ['Reykjavik']})
            for secret in ('Peru', 'PERU', 'Lima', 'LIMA', 'LIM', 'Reykjavik', 'KEF'):
                self.assertFalse([w for w in words(svg) if re.search(rf'\b{secret}\b', w)], (card, secret))
        with self.assertRaisesRegex(pc.CardError, 'nothing in this report matches'):
            draw('trip', s, trip='trip-3', leave_out={'cities': ['Limma']})

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / 's.json', Path(tmp) / 'c.svg'
            source.write_text(json.dumps(summary(YEAR)), encoding='utf-8')
            heard = io.StringIO()
            with mock.patch.object(sys, 'argv', ['share_cards.py', 'countries', str(source), '--out', str(out)]), contextlib.redirect_stdout(heard):
                sc.main()
            self.assertIn('Countries and territories (3)', heard.getvalue())
            self.assertTrue(out.read_text(encoding='utf-8').startswith('<svg'))
            with mock.patch.object(sys, 'argv', ['share_cards.py', 'trip', str(source), '--out', str(out)]), self.assertRaisesRegex(SystemExit, 'choose one with --trip'):
                sc.main()


class ListTests(unittest.TestCase):
    def test_one_row_per_flight_with_no_formulas(self):
        s = summary([leg('a', '2025-03-01', 'OSL', 'LIS', 240, airline='=cmd()', operating_flight='ZZ1'), leg('b', '2025-03-08', 'LIS', 'OSL', None)])
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / 's.json', Path(tmp) / 'f.csv'
            source.write_text(json.dumps(s), encoding='utf-8')
            with mock.patch.object(sys, 'argv', ['flight_list.py', str(source), '--out', str(out)]), contextlib.redirect_stdout(io.StringIO()):
                flight_list.main()
            rows = list(csv.DictReader(io.StringIO(out.read_text(encoding='utf-8-sig'))))
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]['From city'], rows[0]['To country'], rows[0]['Scheduled duration'], rows[0]['Airline']), ('Oslo', 'Portugal', '4h 00m', "'=cmd()"))
        self.assertEqual((rows[1]['Scheduled duration'], rows[1]['How sure'], rows[1]['Trip']), ('', 'Confirmed', '1'))


class PrivacyTests(unittest.TestCase):
    """One place left off and one unnamed must stay out of every result a person can share."""
    LEGS = [dict(l) for l in YEARS]
    SECRET = ('Peru', 'Lima', 'LIM', 'Reykjavik', 'KEF', 'ZZ901', 'ZZ902', 'ZZ903', 'ZZ904')
    SETTINGS = {'leave_out': {'countries': ['Peru']}, 'play_down': {'cities': ['Reykjavik']}, 'name': 'Nora Vale'}

    def setUp(self):
        legs = [dict(l) for l in self.LEGS]
        for number, l in enumerate((l for l in legs if {l['origin'], l['destination']} & {'LIM', 'KEF'}), 901):
            l['operating_flight'] = f'ZZ{number}'
        legs += [leg('gone', '2025-11-01', 'OSL', 'LIM', status='cancelled')]
        self.summary = summary(legs, start='2023-01-01', manual_gaps=[{'kind': 'missing_flight', 'note': 'Perhaps a second trip to Lima.'}])
        self.config = pc.load_config(self.SETTINGS)

    def assertSilent(self, text, where):
        for secret in self.SECRET:
            found = re.search(rf'(?i)(?<![A-Za-z0-9]){secret}(?![A-Za-z0-9])', text)
            self.assertIsNone(found, f'{where} names {secret}: ...{text[max(0, found.start() - 60):found.end() + 30] if found else ""}')

    def test_pictures(self):
        for card in sc.CARDS:
            for trip in [t['id'] for t in self.summary['trips']] if card == 'trip' else [None]:
                svg, _, _ = sc.draw(card, self.summary, self.config, 'atlas', trip)
                self.assertSilent(' '.join(words(svg)), f'{card} {trip or ""}')
        self.assertSilent(' '.join(words(pc.draw(self.summary, self.config)[0])), 'passport')

    def test_report_and_covers_in_every_layout(self):
        safe = redact(self.summary, self.config)
        for layout in ('routes', 'points', 'globe', 'journey'):
            page, cover = render(safe, 'atlas', layout, True)
            self.assertSilent(re.sub(r'<style>.*?</style>', '', page, flags=re.S), f'report {layout}')
            self.assertSilent(cover, f'cover {layout}')
            self.assertNotIn('Perhaps', page)
        self.assertIn('2 flights are counted in the totals but not listed', page)
        self.assertIn(f'<strong>{self.summary["metrics"]["flight_count"]}</strong>', page)

    def test_pdf_source_uses_the_settings(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(export_pdf, 'find_chrome', lambda: None):
            keep = Path(tmp) / 'r.html'
            export_pdf.export(self.summary, Path(tmp) / 'r.pdf', engine='chrome', keep_html=keep, cover='passport', config=self.config)
            page = keep.read_text(encoding='utf-8')
        cover = base64.b64decode(re.search(r'svg\+xml;base64,([^"]+)"', page).group(1)).decode()
        self.assertSilent(' '.join(words(cover)), 'PDF cover')
        self.assertSilent(re.sub(r'<style>.*?</style>|base64,[^"]+', '', page, flags=re.S), 'PDF pages')

    def test_spreadsheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, config, out = (Path(tmp) / n for n in ('s.json', 'c.json', 'f.csv'))
            source.write_text(json.dumps(self.summary), encoding='utf-8')
            config.write_text(json.dumps(self.SETTINGS), encoding='utf-8')
            heard = io.StringIO()
            with mock.patch.object(sys, 'argv', ['flight_list.py', str(source), '--config', str(config), '--out', str(out)]), contextlib.redirect_stdout(heard):
                flight_list.main()
            text = out.read_text(encoding='utf-8-sig')
        self.assertSilent(text, 'spreadsheet')
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), self.summary['metrics']['flight_count'] - 2)
        self.assertEqual({r['Distance (km)'] for r in rows if 'Private' in (r['From'], r['To'])}, {''})
        self.assertIn('left off as asked', heard.getvalue())
        self.assertNotIn(',\'', text)  # an empty cell stays empty

    def test_a_city_that_shares_its_country_name_hides_both(self):
        s = summary([leg('a', '2025-02-01', 'AKL', 'LUX', 620), leg('b', '2025-02-09', 'LUX', 'AKL', 600), leg('c', '2025-05-01', 'AKL', 'NAN', 180), leg('d', '2025-05-09', 'NAN', 'AKL', 180)])
        config = pc.load_config({'leave_out': {'cities': ['Luxembourg']}})
        self.assertNotIn('Luxembourg', json.dumps(redact(s, config)['places']))
        self.assertEqual(redact(s, config)['metrics']['visited_country_count'], 2)
        for card in ('countries', 'globe'):
            self.assertNotIn('Luxembourg', ' '.join(words(sc.draw(card, s, config, 'atlas', None)[0])))

    def test_names_in_free_text_and_typos_stop_the_run(self):
        told = {**self.summary, 'report': {**self.summary['report'], 'title': 'My year with Peru in it'}}
        with self.assertRaisesRegex(pc.CardError, 'title names Peru'):
            redact(told, self.config)
        with self.assertRaisesRegex(pc.CardError, 'nothing in this report matches'):
            redact(self.summary, pc.load_config({'leave_out': {'cities': ['Limma']}}))

    def test_without_settings_nothing_changes(self):
        self.assertIs(redact(self.summary, pc.load_config({})), self.summary)


class RecordTests(unittest.TestCase):
    def test_a_long_stop_on_the_way_is_flagged_not_hidden(self):
        legs = [leg('a', '2025-02-01', 'OSL', 'PER', None, departure_local='2025-02-01T10:00', arrival_local='2025-02-02T06:00'),
                leg('b', '2025-02-03', 'PER', 'AKL', None, departure_local='2025-02-03T09:00', arrival_local='2025-02-03T23:30'),
                leg('c', '2025-02-20', 'AKL', 'PER', 620), leg('d', '2025-02-20', 'PER', 'OSL', 800)]
        s = summary(legs)
        self.assertEqual([(x['airport'], x['hours']) for x in s['places']['long_stops']], [('PER', 27)])
        self.assertEqual(next(c for c in s['places']['cities'] if c['city'] == 'Perth')['first_date'], '2025-02-02')  # the day it landed
        self.assertIn('Counted for a long stop only: Perth, 27 hours', pc.details(pc.facts(s, pc.load_config({})), {}))

    def test_an_obvious_home_is_not_asked_about(self):
        trips = [leg(f'{i}{k}', f'2025-0{i}-0{k + 1}', *ends) for i, far in enumerate(('LIS', 'KEF', 'EDI'), 1) for k, ends in enumerate((('OSL', far), (far, 'OSL')))]
        kinds = lambda s: [q['kind'] for q in s['clarifications']]
        self.assertNotIn('confirm_home', kinds(summary(trips, home=())))
        self.assertIn('confirm_home', kinds(summary(trips[:2], home=())))

    def test_report_speaks_plainly_about_what_it_left_out(self):
        s = summary(YEAR + [leg('x', '2025-08-01', 'OSL', 'PRG', status='cancelled'), leg('y', '2025-08-02', 'OSL', 'VIE', status='other_traveler')])
        page, _ = render(s)
        self.assertIn('Cancelled: OSL → PRG, 1 Aug 2025', page)
        self.assertNotIn('VIE', page)
        self.assertNotIn('status:', page)

    def test_a_visit_over_new_year_counts_in_the_year_it_landed(self):
        legs = [leg('a', '2023-05-01', 'OSL', 'LIS'), leg('b', '2023-05-05', 'LIS', 'OSL'), leg('c', '2023-12-31', 'OSL', 'PER', None, departure_local='2023-12-31T20:00', arrival_local='2024-01-02T06:00'),
                leg('d', '2024-01-20', 'PER', 'OSL')]
        s = summary(legs, start='2023-01-01', end='2024-12-31')
        self.assertEqual([y['countries'] for y in s['annual']], [['NO', 'PT'], ['AU', 'NO']])
        self.assertEqual([y['flights'] for y in s['annual']], [3, 1])  # flights stay with the day they left
        self.assertEqual([r['new'] for r in sc.year_rows(s, pc.facts(s, pc.load_config({})))], [None, 1])

    def test_each_trip_keeps_its_own_checked_visits(self):
        legs = [leg(f'{m}{k}', f'2025-0{m}-0{d}', *ends) for m in (3, 6) for k, d, ends in (('a', 1, ('OSL', 'LIS')), ('b', 8, ('LIS', 'OSL')))]
        visits = [{'city': 'Seville', 'country': 'ES', 'date': f'2025-0{m}-04', 'status': 'user_confirmed'} for m in (3, 6)] + [{'country': 'AD', 'date': '2025-06-05', 'status': 'user_confirmed'}]
        s = summary(legs, visits=visits)
        self.assertEqual([sorted(t['countries']) for t in s['trips']], [['ES', 'PT'], ['AD', 'ES', 'PT']])
        for trip in ('trip-1', 'trip-2'):
            svg, f, _ = draw('trip', s, trip=trip)
            self.assertIn('SEVILLE', ' '.join(words(svg)))
        self.assertEqual(sorted(c['country'] for c in f['countries']), ['AD', 'ES', 'PT'])
        svg, f, _ = draw('trip', s, trip='trip-2', leave_out={'countries': ['Andorra']})
        self.assertEqual(sorted(c['country'] for c in f['countries']), ['ES', 'PT'])
        self.assertNotIn('AD', redact(s, pc.load_config({'leave_out': {'countries': ['AD']}}))['trips'][1]['countries'])

    def test_a_train_over_new_year_keeps_its_stop_in_the_old_year(self):
        legs = [leg('a', '2023-12-29', 'OSL', 'CPH'), leg('b', '2024-01-05', 'ARN', 'OSL'), leg('c', '2024-05-01', 'OSL', 'LIS'), leg('d', '2024-05-09', 'LIS', 'OSL')]
        train = [{**BY_TRAIN[0], 'via': [{'city': 'Malmo', 'country': 'SE', 'date': '2023-12-31'}]}]
        s = summary(legs, start='2023-01-01', end='2024-12-31', ground_segments=train)
        self.assertEqual([sorted(y['countries']) for y in s['annual']], [['DK', 'NO', 'SE'], ['NO', 'PT', 'SE']])
        self.assertEqual([r['new'] for r in sc.year_rows(s, pc.facts(s, pc.load_config({})))], [None, 1])

    def test_every_airport_is_on_one_of_the_globes(self):
        # Near a pole the main view is moved to where land is, and the small one has to follow.
        for far in (('SFO', 'AKL'), ('ANC', 'PER'), ('SCL', 'PER', 'LIS'), ('TOS', 'ANC', 'NBO'), ('AKL', 'SCL', 'OSL')):
            legs = [leg(f'{x}{k}', f'2025-0{i}-0{k + 1}', *ends) for i, x in enumerate(far, 1) for k, ends in enumerate((('JNB', x), (x, 'JNB')))]
            with mock.patch.object(sc, 'globe', wraps=sc.globe) as made:
                _, _, lines = draw('globe', summary(legs, home=('JNB',)))
            centers = [c.args[1] for c in made.call_args_list]
            for code in ('JNB', *far):
                ref = sc.lookup(code)
                self.assertGreater(max(sc.orthographic(ref['lon'], ref['lat'], *c)[2] for c in centers), sc.EDGE, (far, code))
            self.assertFalse(any('neither' in line for line in lines), far)

    def test_pictures_say_when_distance_or_time_is_partial(self):
        legs = YEARS + [leg('w', '2024-10-01', 'OSL', 'QQX', None), leg('v', '2024-10-05', 'QQX', 'OSL')]
        s = summary(legs, start='2023-01-01')
        m = s['metrics']
        self.assertEqual(m['flight_count'] - m['mapped_flight_count'], 2)
        self.assertIn(f'{m["mapped_flight_count"]} of {m["flight_count"]} flights measured', ' '.join(words(draw('globe', s)[0])))
        few = ' '.join(words(draw('years', s)[0]))
        self.assertIn('km (2 of 4)', few)
        self.assertIn('flight time (3 of 4)', few)
        early = [leg(f'e{y}', f'{y}-04-01', 'OSL', 'LIS') for y in (2019, 2020, 2021, 2022)]
        many = ' '.join(words(draw('years', summary(early + legs, start='2019-02-01'))[0]))
        self.assertIn(f'Distance known for {m["mapped_flight_count"] + 4} of {m["flight_count"] + 4} flights', many)
        self.assertIn('only part of this year', many)


class PassportCoverTests(unittest.TestCase):
    def test_passport_is_the_first_page(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(export_pdf, 'find_chrome', lambda: None):
            keep = Path(tmp) / 'r.html'
            export_pdf.export(summary(YEAR), Path(tmp) / 'r.pdf', engine='chrome', keep_html=keep, cover='passport', config=pc.load_config({'name': 'Nora Vale'}))
            page = keep.read_text(encoding='utf-8')
        self.assertLess(page.index('class="card-page"'), page.index('<main>'))
        self.assertNotIn('class="cover-page"', page)


if __name__ == '__main__':
    unittest.main()
