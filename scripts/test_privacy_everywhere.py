#!/usr/bin/env python3
"""Hide every country, city and airport of one record in turn, make every result, and search each for the hidden names.

The record holds all the ways a place can get in: flights, plane changes, home, a cancelled, missed, planned and
duplicate booking, a flight outside the dates, another traveler, a train with a stop, notes, hints and rejected
visits. Synthetic data only.
"""
import concurrent.futures
import contextlib
import functools
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import clarify
import export_pdf
import flight_list
import passport_card as pc
import share_cards as sc
from airports import table
from places import country_name
from privacy import redact
from render_report import render
from test_passport_card import leg, summary


def excluded(day, origin, destination, status, **extra):
    return leg(f'{day}-{origin}-{destination}', day, origin, destination, status=status, **extra)


def flown(day, origin, destination, minutes=120, **extra):
    # Ids, flight numbers and notes name the route, as they do in real ledgers.
    # So do many airlines, which take the name of a city or a country.
    ref = table()[destination if origin == 'OSL' else origin]
    extra.setdefault('airline', f'{ref["city"]} Example Air' if minutes == 120 else f'Air {country_name(ref["country"])} Example')
    return leg(f'{day}-{origin}-{destination}', day, origin, destination, minutes, operating_flight=f'ZZ{100 + int(day[5:7]) * 30 + int(day[8:])}', **extra)


LEGS = [
    flown('2024-02-01', 'OSL', 'LIS', 240), flown('2024-02-04', 'LIS', 'PDL', None), flown('2024-02-09', 'PDL', 'LIS'), flown('2024-02-11', 'LIS', 'OSL', 235),
    flown('2024-05-01', 'OSL', 'AMS'), flown('2024-05-01', 'AMS', 'NBO', 480), flown('2024-05-06', 'NBO', 'ZNZ'),  # no way back on record
    flown('2024-08-01', 'OSL', 'EZE', 800), flown('2024-08-12', 'AEP', 'OSL', 800),  # two airports, one city
    flown('2025-01-05', 'OSL', 'CPH'), flown('2025-01-12', 'ARN', 'OSL'),  # by train in between
    flown('2025-03-01', 'OSL', 'LUX'), flown('2025-03-04', 'LUX', 'OSL'),
    leg('long', '2025-06-01', 'OSL', 'PER', None, departure_local='2025-06-01T10:00', arrival_local='2025-06-02T06:00'),
    leg('onward', '2025-06-03', 'PER', 'AKL', None, departure_local='2025-06-03T09:00', arrival_local='2025-06-03T23:30'),
    flown('2025-06-20', 'AKL', 'OSL', 1500),
    excluded('2024-02-06', 'LIS', 'FNC', 'cancelled'), excluded('2024-05-09', 'ZNZ', 'MBA', 'missed'), excluded('2025-01-09', 'ARN', 'GOT', 'cancelled'),
    excluded('2025-10-01', 'OSL', 'BGO', 'planned'), excluded('2025-11-01', 'OSL', 'HEL', 'user_confirmed'), excluded('2026-03-01', 'OSL', 'TOS', 'user_confirmed'),
    excluded('2024-02-02', 'LIS', 'OPO', 'other_traveler'), {**excluded('2025-03-02', 'OSL', 'LUX', 'user_confirmed'), 'duplicate_of': '2025-03-01-OSL-LUX'},
]
EXTRA = {
    'ground_segments': [{'id': 'train', 'after_id': '2025-01-05-OSL-CPH', 'before_id': '2025-01-12-ARN-OSL', 'from': 'CPH', 'to': 'ARN', 'status': 'user_confirmed', 'mode': 'train',
                         'note': 'Train from Copenhagen to Stockholm, lunch in Malmo.', 'via': [{'city': 'Malmo', 'country': 'SE'}]}],
    'manual_gaps': [{'kind': 'missing_flight', 'from': 'FAO', 'to': 'Porto', 'note': 'Perhaps a hop from Faro to Porto.'},
                    {'kind': 'missing_flight', 'note': 'A weekend in Helsinki may be missing.'},
                    {'kind': 'hint', 'after_id': '2024-05-06-NBO-ZNZ', 'note': 'A hotel in Mombasa until 20 May.'}],
    'visits': [{'city': 'Evora', 'country': 'PT', 'date': '2024-02-10', 'status': 'user_confirmed'}, {'city': 'Bergen', 'country': 'NO', 'date': '2024-07-01', 'status': 'maybe'},
               {'city': 'Flam', 'country': 'NO', 'date': '2023-07-01', 'status': 'user_confirmed'}],
    'airport_only': ['GOT'],
}
TYPED = {'Evora': 'PT', 'Malmo': 'SE', 'Flam': 'NO'}  # places no flight of this record touched


@functools.lru_cache(maxsize=1)
def record():
    return summary([dict(l) for l in LEGS], start='2024-01-01', end='2025-12-31', as_of='2025-09-01', **json.loads(json.dumps(EXTRA)))


def mentioned():
    codes = {l[s] for l in LEGS for s in ('origin', 'destination')} | {'FAO'}
    return {c: table()[c] for c in codes}


def secrets(kind, value):
    """Every word that would give the place away."""
    air = mentioned()
    if kind == 'countries':
        inside = {c: r for c, r in air.items() if r['country'] == value}
        return {country_name(value), *inside, *(r['city'] for r in inside.values()), *(c for c, country in TYPED.items() if country == value)}
    if kind == 'cities':
        inside = [c for c, r in air.items() if r['city'] == value]
        return {value, *inside}
    flown_here = {l[s] for l in LEGS for s in ('origin', 'destination') if l['status'] == 'user_confirmed' and '2024' <= l['departure_date'][:4] <= '2025' and l['departure_date'] <= '2025-09-01'}
    other = [c for c in flown_here if c != value and air[c]['city'] == air[value]['city']]
    return {value} if other else {value, air[value]['city']}


def outputs(s, settings):
    """(name, text) for everything a person can be handed, made the way the scripts make it."""
    config = pc.load_config(settings)
    yield 'passport', pc.draw(s, config)[0]
    for card in sc.CARDS:
        for trip in [t['id'] for t in s['trips']] if card == 'trip' else [None]:
            yield f'{card} {trip or ""}', sc.draw(card, s, config, 'atlas', trip)[0]
    safe = redact(s, config)
    yield 'summary', json.dumps(safe, ensure_ascii=False)
    for layout in ('routes', 'points', 'globe', 'journey', 'timeline'):
        page, cover = render(safe, 'atlas', layout, True)
        yield f'report {layout}', page
        yield f'cover {layout}', cover
    with tempfile.TemporaryDirectory() as tmp:
        source, cfg, out, kept = (Path(tmp) / n for n in ('s.json', 'c.json', 'f.csv', 'r.html'))
        source.write_text(json.dumps(s), encoding='utf-8')
        cfg.write_text(json.dumps(settings), encoding='utf-8')
        with mock.patch.object(export_pdf, 'find_chrome', lambda: None):
            export_pdf.export(s, Path(tmp) / 'r.pdf', engine='chrome', keep_html=kept, cover='map', config=config)
        yield 'PDF pages', kept.read_text(encoding='utf-8')
        for main, name, args in ((flight_list.main, 'spreadsheet', ['--out', str(out)]), (clarify.main, 'questions', [])):
            heard = io.StringIO()
            with mock.patch.object(sys, 'argv', [name, str(source), '--config', str(cfg), *args]), contextlib.redirect_stdout(heard):
                main()
            yield name, out.read_text(encoding='utf-8-sig') if args else heard.getvalue()


def text_of(document):
    """Everything readable: words, titles, labels and attributes, without fonts, pictures and styles."""
    document = re.sub(r'<style.*?</style>|(?<= d)="[^"]*"|base64,[^"\')]+', '', document, flags=re.S)
    return document


def leaks(job):
    """Every output of this setting that still gives the place away."""
    setting, kind, value = job
    words = secrets(kind, value)
    # Names in any case (titles are printed in capitals), codes as capitals only.
    codes, names = ('|'.join(re.escape(w) for w in sorted(words, key=len, reverse=True) if (len(w) == 3 and w.isupper()) == code) for code in (True, False))
    find = re.compile(rf'(?<![A-Za-z0-9])(?:{"|".join(filter(None, (codes, f"(?i:{names})" if names else "")))})(?![A-Za-z0-9])')
    with contextlib.redirect_stderr(io.StringIO()):
        texts = [(name, text_of(document)) for name, document in outputs(record(), {setting: {kind: [value]}})]
    return [f'{" ".join(job)}, {name}: ...{text[max(0, m.start() - 40):m.end() + 20]}' for name, text in texts for m in [find.search(text)] if m]


def airline_record(name, code, hub, touches):
    """Two trips on the airline. It flies to its hub, or never does and the hub is only on a cancelled booking with another."""
    out = hub if touches else 'AGP'
    other = {} if touches else {'airline': 'Example Air', 'operating_flight': 'ZZ9'}
    return summary([leg('a', '2024-02-01', 'OSL', out, airline=name, operating_flight=f'{code}501'), leg('b', '2024-02-09', out, 'OSL', airline=name.upper(), operating_flight=f'{code} 502'),
                    leg('c', '2025-03-01', 'OSL', 'CPH', airline=f'{name} Airlines', operating_flight=f'{code}503'), leg('d', '2025-03-05', 'CPH', 'OSL', airline='Partner Air', operating_flight=f'{code}504' if touches else 'ZZ4'),
                    leg('e', '2025-04-01', 'OSL', hub, status='cancelled', **other)], start='2024-01-01')


def airline_leaks(job):
    """Every output that still names the airline or one of its flight numbers, with its hub hidden."""
    name, code, hub, setting, kind, touches = job
    value = table()[hub][{'countries': 'country', 'cities': 'city'}[kind]] if kind != 'airports' else hub
    find = re.compile(rf'(?i){r"[ ]?".join(name.replace(" ", ""))}|(?<![A-Za-z0-9]){code} ?50\d')
    with contextlib.redirect_stderr(io.StringIO()):
        texts = [(n, text_of(d)) for n, d in outputs(airline_record(name, code, hub, touches), {setting: {kind: [value]}})]
    return [f'{job} {n}: ...{t[max(0, m.start() - 40):m.end() + 20]}' for n, t in texts for m in [find.search(t)] if m]


def run(work, jobs):
    """All the leaks found, on several processors where that works."""
    try:
        with concurrent.futures.ProcessPoolExecutor() as pool:
            found = list(pool.map(work, jobs))
    except (OSError, ImportError, NotImplementedError, concurrent.futures.BrokenExecutor):  # no worker processes here
        found = [work(job) for job in jobs]
    return [x for row in found for x in row]


class HideEverythingTests(unittest.TestCase):
    def sweep(self, kind, values):
        self.assertEqual(run(leaks, [(setting, kind, value) for setting in ('leave_out', 'play_down') for value in values]), [])

    def test_the_record_shows_every_place_when_nothing_is_hidden(self):
        # Otherwise the sweeps below would pass by finding nothing to hide.
        everything = ' '.join(text_of(d) for _, d in outputs(record(), {})) + ' '.join(record()['warnings'])
        for word in ('Lisbon', 'LIS', 'FNC', 'Faro', 'FAO', 'Evora', 'Malmo', 'Bergen', 'BGO', 'Nairobi', 'AMS', 'Netherlands', 'Mombasa', 'MBA', 'Helsinki', 'GOT', 'Luxembourg', 'Buenos Aires', 'Perth'):
            self.assertRegex(everything, rf'\b{word}\b')

    def test_every_country(self):
        self.sweep('countries', sorted({r['country'] for r in mentioned().values()}))

    def test_every_city(self):
        self.sweep('cities', sorted({r['city'] for r in mentioned().values()} | set(TYPED) - {'Flam'}))

    def test_every_airport_by_code(self):
        self.sweep('airports', sorted(mentioned()))

    def test_what_is_not_private_stays(self):
        config = pc.load_config({'leave_out': {'countries': ['Portugal']}})
        safe = redact(record(), config)
        rows = {(x['origin'], x['destination']) for x in safe['exclusions']}
        self.assertTrue({('ARN', 'GOT'), ('ZNZ', 'MBA'), ('OSL', 'BGO')} <= rows)
        self.assertEqual([l['id'] for l in safe['included_legs']], [l['id'] for l in record()['included_legs'] if 'LIS' not in l['id'] and 'PDL' not in l['id']])
        self.assertEqual(safe['metrics']['flight_count'], record()['metrics']['flight_count'])
        one = redact(record(), pc.load_config({'leave_out': {'airports': ['EZE']}}))
        self.assertIn('Buenos Aires', [c['city'] for c in one['places']['cities']])  # they also flew from its other airport
        both = redact(record(), pc.load_config({'leave_out': {'airports': ['EZE', 'AEP']}}))
        self.assertNotIn('Buenos Aires', json.dumps(both))

    def test_an_airport_nobody_knows_is_not_listed_beside_a_private_place(self):
        s = {**record(), 'exclusions': [{'id': 'x', 'origin': 'OSL', 'destination': 'QQQ', 'reason': 'status: cancelled', 'departure_date': '2024-03-01'}]}
        self.assertEqual(redact(s, pc.load_config({'leave_out': {'countries': ['PT']}}))['exclusions'], [])

    def test_a_private_name_in_the_card_title_stops_the_run(self):
        for title in ('My LISBON year', 'Coimbra and back'):  # Coimbra: in Portugal, on no flight here
            with self.assertRaisesRegex(pc.CardError, 'title names'):
                pc.draw(record(), pc.load_config({'title': title, 'leave_out': {'countries': ['PT']}}))

    def test_the_questions_say_that_some_were_held_back(self):
        heard, told = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            source, config = Path(tmp) / 's.json', Path(tmp) / 'c.json'
            source.write_text(json.dumps(record()), encoding='utf-8')
            config.write_text('{"leave_out": {"cities": ["Zanzibar"]}}', encoding='utf-8')
            with mock.patch.object(sys, 'argv', ['clarify.py', str(source), '--config', str(config)]), contextlib.redirect_stdout(heard), contextlib.redirect_stderr(told):
                clarify.main()
        self.assertIn('How did you get from', heard.getvalue())
        self.assertIn('1 more question is about a place they keep private', told.getvalue())

    def test_real_airlines_in_every_result(self):
        # Invented names missed what real ones do: a place inside a word, an adjective, or no hint in the name at all.
        cases = [('FlyNamibia', 'WV', 'WDH'), ('Avianca', 'AV', 'BOG'), ('Aeromexico', 'AM', 'MEX'), ('Tunisair', 'TU', 'TUN'), ('Royal Air Maroc', 'AT', 'CMN'), ('Royal Jordanian', 'RJ', 'AMM'), ('EgyptAir', 'MS', 'CAI')]
        self.assertEqual(run(airline_leaks, [(*case, setting, kind, True) for case in cases for setting in ('leave_out', 'play_down') for kind in ('countries', 'cities', 'airports')]), [])
        # Never flown there, so only the name can tell; Avianca's does not.
        self.assertEqual(run(airline_leaks, [(*case, setting, kind, False) for case in cases if case[0] != 'Avianca' for setting in ('leave_out', 'play_down') for kind in ('countries', 'cities', 'airports')]), [])

    def test_airlines_show_when_nothing_is_hidden(self):
        s = airline_record('Aeromexico', 'AM', 'MEX', True)
        everything = ' '.join(text_of(d) for _, d in outputs(s, {}))
        self.assertIn('Aeromexico', everything)
        self.assertIn('AM501', everything)

    def test_private_airline_rule(self):
        hide = pc.private_airline({'included_legs': [{'airline': 'Avianca', 'operating_flight': 'AV 12', 'origin': 'OSL', 'destination': 'BOG'}]}, set(), {('Bogota', 'CO')}, {'BOG'})
        for name, flight in (('AVIANCA Airlines', None), ('Aviança', None), ('Partner Air', 'AV77')):
            self.assertTrue(hide(name, flight), name)
        self.assertFalse(hide('Partner Air', 'PA77'))
        named = lambda *countries: pc.private_airline({}, set(countries), set(), set())
        for country, name in (('AT', 'Austrian'), ('TR', 'Turkish Airlines'), ('NO', 'Norwegian'), ('MX', 'Aeroméxico'), ('BD', 'Air Bangla'), ('LK', 'Sri Lankan'), ('GL', 'Air Greenland')):
            self.assertTrue(named(country)(name), name)
        self.assertFalse(named('NO', 'TR')('Example Air'))
        self.assertFalse(named('OM')('Romania Example'))  # short names only at the start of a word
        mix = {a['airline'] for a in redact(record(), pc.load_config({'leave_out': {'countries': ['LU']}}))['airlines']}
        self.assertIn('Private airline', mix)
        self.assertFalse(any('Luxembourg' in a for a in mix))

    def test_typed_places_and_references(self):
        typed = [{'kind': 'missing_flight', 'from': 'Sintra', 'to': 'OSL', 'note': 'x'}, {'kind': 'missing_flight', 'leg_id': '2024-02-06-LIS-FNC', 'note': 'x'}, {'kind': 'missing_flight', 'from': 'OSL', 'to': 'Helsinki', 'note': 'x'}]
        safe = redact({**record(), 'gaps': typed}, pc.load_config({'leave_out': {'countries': ['PT']}}))
        self.assertEqual(safe['gaps'], [{'kind': 'missing_flight', 'from': 'OSL', 'to': 'Helsinki'}])

    def test_everyday_country_names_in_a_title(self):
        for country, title in (('GB', 'My UK year'), ('NL', 'Home from Holland'), ('US', 'Across America')):
            self.assertTrue(pc.told_place(title, {country}, set(), set()), title)

    def test_a_town_in_lower_case_is_found(self):
        self.assertEqual(pc.told_place('holiday in porto', {'PT'}, set(), set()), 'porto')
        self.assertIsNone(pc.told_place('the man in the van', {'CI', 'TR'}, set(), set()))

    def test_typed_words_in_any_field_go(self):
        typed = [{'kind': 'unknown_duration', 'after_id': 'long', 'note': 'Recorded flight has no reconciled scheduled duration; check the Lisbon ticket.'}, {'kind': 'maybe via Lisbon', 'note': 'x'}]
        train = [{**record()['ground_segments'][0], 'mode': 'train booked in Lisbon'}]
        s = {**record(), 'gaps': typed, 'ground_segments': train}
        safe = redact(s, pc.load_config({'leave_out': {'countries': ['PT']}}))
        self.assertNotIn('Lisbon', json.dumps(safe))
        self.assertNotIn('note', safe['gaps'][0])
        self.assertIn('no hours assigned', json.dumps(redact(record(), pc.load_config({'leave_out': {'countries': ['LU']}}))))  # the analyzer's own note stays
        self.assertNotIn('Lisbon', ' '.join(text_of(d) for _, d in outputs(s, {'leave_out': {'countries': ['PT']}})))

    def test_one_flight_id_inside_another(self):
        s = summary([leg('f1', '2025-02-01', 'OSL', 'LIS'), leg('f12', '2025-03-01', 'OSL', 'CPH')])
        s['warnings'] = ['f1: check the time', 'f12: check the time']
        self.assertEqual(redact(s, pc.load_config({'leave_out': {'cities': ['Lisbon']}}))['warnings'], ['f12: check the time'])

    def test_a_subtitle_is_checked_and_capitals_are_not_codes(self):
        with self.assertRaisesRegex(pc.CardError, 'subtitle names Lisbon'):
            pc.draw(record(), pc.load_config({'subtitle': ['Passport', 'Lisbon'], 'leave_out': {'countries': ['PT']}}))
        both = {'leave_out': {'countries': ['US']}}  # AND is Anderson's airport there
        s = summary([leg('a', '2025-02-01', 'OSL', 'DEN'), leg('b', '2025-02-09', 'DEN', 'OSL')])
        pc.draw(s, pc.load_config({**both, 'title': 'NORA AND THEO'}))
        with self.assertRaisesRegex(pc.CardError, 'title names DEN'):
            pc.draw(s, pc.load_config({**both, 'title': 'OSL TO DEN'}))

    def test_clock_times_with_a_space_are_read(self):
        self.assertEqual(flight_list.clock('2025-03-02 07:40', {'departure_date': '2025-03-01'}), '07:40 (+1)')
        self.assertEqual(flight_list.clock('2025-03-02', {'departure_date': '2025-03-01'}), '')

    def test_the_page_behind_a_pdf_is_deleted(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(export_pdf, 'find_chrome', lambda: 'chrome'), mock.patch.object(export_pdf, 'with_devtools', lambda *a: True):
            _, page = export_pdf.export(record(), Path(tmp) / 'r.pdf', engine='chrome')
            self.assertFalse(page.parent.exists())


if __name__ == '__main__':
    unittest.main()
