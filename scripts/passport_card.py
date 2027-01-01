#!/usr/bin/env python3
"""Draw the Flight Passport: one phone-sized picture of a year (or any period) of flights.

  python3 passport_card.py summary.json --out flight-passport.png --config card.json

Input is the summary written by analyze.py, so the numbers match every other Flight Atlas design.
The optional config holds only presentation: name, portrait, subtitle words, units and what stays
private (see references/designs.md). The card is 1080x1920 (story size), saved at double resolution.

`--out` may end in .png, .html or .svg. A PNG needs Chrome, Chromium or Edge, or the Playwright
Python package; without one the HTML is kept so it can be captured with any browser. The list behind
each number is printed for the reply to the person; it never goes on the card.

Stdlib only apart from the optional browser. Everything is drawn from bundled data: Natural Earth
land, the Barlow and IBM Plex Mono fonts and the circle-flags set (licences in assets/passport/).
"""
import argparse
import base64
import datetime as dt
import html
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
import zlib
from pathlib import Path

from airports import lookup
from export_pdf import find_chrome
from places import country_name
from render_report import arc, coordinates

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
KIT = ASSETS / 'passport'
W, H = 1080, 1920
EARTH_KM = 40075       # equator
MOON_KM = 384400       # mean distance
MILES = 0.621371
MONTHS = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
CREDIT = 'Made with Flight Atlas by M Asif Rahman · AR.bd'
CONFIG_KEYS = {'title', 'name', 'mrz_name', 'portrait', 'portrait_focus', 'subtitle', 'subtitle_font', 'units', 'homes', 'issued',
               'leave_out', 'play_down'}
PLACE_KINDS = ('countries', 'cities', 'airports')

# Drawing coordinates: the card is laid out on these and shifted up by LIFT as one group.
CX0, CX1, CT, CB, FOLD, LIFT = 36, 1044, 236, 1926, 932, 121
LX, C2, RX = 92, 474, 988                       # left column, second column, right edge
LON0, LON1, MX0, MX1 = -169, 191, 92, 1036      # map: starts in the Bering Strait
PLANE = ('M11 0C11 -1 9.6 -1.7 8 -1.7H3.6L-1.4 -9H-3.6L-1.2 -1.7H-6L-8 -4.3H-9.6L-8.5 0L-9.6 4.3H-8L-6 1.7H-1.2'
         'L-3.6 9H-1.4L3.6 1.7H8C9.6 1.7 11 1 11 0Z')

PALETTES = {
    'atlas': {
        'back': ('#3B3C41', '#2A2B2F', '#17181A'), 'paper': ('#EFF3EC', '#F2F2EB', '#E1E1DB', '#E6E5DE', '#F7F4EC'),
        'label': '#2546A8', 'ink': '#0B0B0C', 'note': '#55554F', 'faint': '#A3A298', 'wave': '#B9BDB0', 'texture': '#8F8D80',
        'fold': '#BDBDB4', 'name': '#7F8B87', 'route': '#F0882F', 'dot': '#EA5F4B', 'dot_edge': '#8F2318', 'credit': '#A6A7AC',
        'map': ('#F0A9A0', '#DDA2C6', '#B596DC', '#9A9AD6', '#93AEDB', '#8ECBD2', '#90CDD8'),
        'row': ('#A78BE0', '#9DB4F2', '#A9D3F5', '#F3C9C2', '#EDB3C6', '#A98FDC', '#93C4E6', '#9ADBD3')},
    'midnight': {
        'back': ('#0B1626', '#081120', '#050A14'), 'paper': ('#172A45', '#15273F', '#10203A', '#13243D', '#182C48'),
        'label': '#8CC8FF', 'ink': '#F4F7FC', 'note': '#A9B8CC', 'faint': '#7D90AB', 'wave': '#3C557A', 'texture': '#8CA4C6',
        'fold': '#2C4265', 'name': '#9DB0CB', 'route': '#FFB454', 'dot': '#FF7A66', 'dot_edge': '#FFE0D6', 'credit': '#8393AB',
        'map': ('#F08FA8', '#C78BE0', '#9C8CF0', '#7F9AF5', '#6FB4F2', '#67D0DE', '#7BE0CF'),
        'row': ('#A48CF0', '#8CA8FA', '#7CC4FA', '#F5A7B4', '#E59BD0', '#A48CF0', '#7CC4FA', '#74DCCB')},
    'boarding-pass': {
        'back': ('#7A5A42', '#5B412F', '#3A291E'), 'paper': ('#FBF3E0', '#F9EFD9', '#EADDC2', '#F0E4CB', '#FCF5E6'),
        'label': '#A8431F', 'ink': '#2B211A', 'note': '#6B5847', 'faint': '#A8937A', 'wave': '#D6C3A0', 'texture': '#A68C68',
        'fold': '#CDB993', 'name': '#9A8468', 'route': '#1F7A80', 'dot': '#C8452E', 'dot_edge': '#6E1F12', 'credit': '#D2BCA2',
        'map': ('#D98E5F', '#CF9A62', '#BFA468', '#A9A874', '#8FA882', '#7AA592', '#6FA3A0'),
        'row': ('#C9764A', '#CF9A62', '#BFA468', '#D9A98A', '#C98F6B', '#B5764E', '#8FA882', '#6FA3A0')},
    'executive': {
        'back': ('#DDE3EA', '#CFD7E0', '#BCC6D2'), 'paper': ('#FFFFFF', '#FFFFFF', '#EEF1F5', '#F4F6F9', '#FFFFFF'),
        'label': '#245AC2', 'ink': '#101A2A', 'note': '#56657A', 'faint': '#93A0B2', 'wave': '#D3DAE4', 'texture': '#8C9AAE',
        'fold': '#CBD3DE', 'name': '#8593A6', 'route': '#245AC2', 'dot': '#101A2A', 'dot_edge': '#FFFFFF', 'credit': '#4D5B6E',
        'map': ('#B9C3D1', '#B4BFCF', '#AEBBCD', '#A8B6CB', '#A2B2C9', '#9CAEC7', '#96AAC5'),
        'row': ('#9CAEC7', '#8CA2C6', '#7C97C5', '#A9B8CC', '#9CAEC7', '#8CA2C6', '#7C97C5', '#9CAEC7')},
}

# Single-line letters for the dotted name, as perforated into a passport page: path and width on a 38-unit height.
STROKES = {
    'A': ('M0 38L13 0L26 38M5 25H21', 26), 'B': ('M0 0V38H12C29 38 29 18 12 18H0M12 18C26 18 26 0 12 0H0', 24),
    'C': ('M25 6C20 -2 0 -3 0 19C0 41 20 40 25 32', 25), 'D': ('M0 0V38H9C31 38 31 0 9 0H0', 25),
    'E': ('M22 0H0V38H22M0 18H17', 22), 'F': ('M22 0H0V38M0 18H17', 21), 'G': ('M26 6C21 -2 0 -3 0 19C0 41 26 42 26 21H15', 26),
    'H': ('M0 0V38M24 0V38M0 19H24', 24), 'I': ('M0 0V38', 1), 'J': ('M16 0V27C16 41 0 41 0 29', 16),
    'K': ('M0 0V38M23 0L0 22M8 15L24 38', 24), 'L': ('M0 0V38H20', 20), 'M': ('M0 38V0L15 24L30 0V38', 30),
    'N': ('M0 38V0L24 38V0', 24), 'O': ('M14 0C-5 0 -5 38 14 38C33 38 33 0 14 0', 28), 'P': ('M0 38V0H12C28 0 28 21 12 21H0', 24),
    'Q': ('M14 0C-5 0 -5 38 14 38C33 38 33 0 14 0M17 27L28 40', 28), 'R': ('M0 38V0H12C27 0 27 20 12 20H0M13 20L24 38', 24),
    'S': ('M23 6C18 -2 2 -2 2 9C2 21 24 16 24 28C24 40 5 40 0 31', 24), 'T': ('M0 0H26M13 0V38', 26),
    'U': ('M0 0V25C0 42 24 42 24 25V0', 24), 'V': ('M0 0L13 38L26 0', 26), 'W': ('M0 0L9 38L19 8L29 38L38 0', 38),
    'X': ('M0 0L24 38M24 0L0 38', 24), 'Y': ('M0 0L13 18L26 0M13 18V38', 26), 'Z': ('M0 0H24L0 38H24', 24),
    '-': ('M2 20H15', 17), "'": ('M2 0V9', 4), '.': ('M2 36V38', 4),
}
LATIN = {'ß': 'SS', 'Æ': 'AE', 'æ': 'AE', 'Ø': 'O', 'ø': 'O', 'Œ': 'OE', 'œ': 'OE', 'Ł': 'L', 'ł': 'L', 'Đ': 'D', 'đ': 'D', 'Ð': 'D',
         'ð': 'D', 'Þ': 'TH', 'þ': 'TH', 'ı': 'I', '’': "'", '‘': "'", '–': '-', '—': '-'}


class CardError(ValueError):
    """A problem the person can fix; shown without a traceback."""


def esc(value):
    return html.escape(str(value), quote=True)


def _json(name):
    return json.loads((KIT / name).read_text(encoding='utf-8'))


def _b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


# ---------------------------------------------------------------- text

_WIDTHS = None


def text_width(text, size, weight=600, spacing=0):
    """Width in px of text set in the bundled Barlow; other scripts are estimated on the wide side."""
    global _WIDTHS
    if _WIDTHS is None:
        _WIDTHS = _json('widths.json')
    table = _WIDTHS[str(weight)]
    return sum(table.get(ch, 1.0 if unicodedata.east_asian_width(ch) in 'WF' else 0.62) * size + spacing for ch in text)


def fit(text, size, room, weight=600, spacing=0, smallest=18):
    """Largest size (down to `smallest`) at which text fits; shortened with an ellipsis if even that is too wide."""
    full = text_width(text, size, weight, spacing)
    if full > room:
        fixed = spacing * len(text)  # letter spacing does not shrink with the size
        size = max(smallest, math.floor(size * (room - fixed) / (full - fixed) * 10) / 10)
    if text_width(text, size, weight, spacing) > room:
        while text and text_width(text + '…', size, weight, spacing) > room:
            text = text[:-1]
        text = text.rstrip() + '…'
    return text, size


def ascii_name(text):
    """Upper-case A-Z form of a name ('Zoë Łuczak' -> 'ZOE LUCZAK'); characters without one are dropped."""
    text = ''.join(LATIN.get(ch, ch) for ch in str(text or ''))
    text = unicodedata.normalize('NFKD', text).upper()
    return re.sub(r'\s+', ' ', ''.join(ch for ch in text if ch in " -'." or 'A' <= ch <= 'Z')).strip()


def is_latin(text):
    letters = [ch for ch in str(text) if ch.isalpha()]
    return bool(letters) and sum(bool(ascii_name(ch)) for ch in letters) == len(letters)


# ---------------------------------------------------------------- settings

def load_config(config, folder='.'):
    if not isinstance(config or {}, dict):
        raise CardError('the config must be a JSON object, for example {"name": "Nora Vale"}')
    config = dict(config or {})
    unknown = sorted(set(config) - CONFIG_KEYS)
    if unknown:
        raise CardError(f'unknown setting {", ".join(unknown)}; use {", ".join(sorted(CONFIG_KEYS))}')
    for key in ('leave_out', 'play_down'):
        group = config.get(key) or {}
        if not isinstance(group, dict) or set(group) - set(PLACE_KINDS) or not all(isinstance(v, list) for v in group.values()):
            raise CardError(f'{key} must look like {{"countries": ["NO"], "cities": ["Oslo"], "airports": ["OSL"]}}')
        config[key] = group
    if config.get('units', 'km') not in ('km', 'mi'):
        raise CardError('units must be "km" or "mi"')
    if config.get('portrait_focus', 'center') not in ('center', 'top'):
        raise CardError('portrait_focus must be "center" or "top"')
    if config.get('issued'):
        try:
            dt.date.fromisoformat(str(config['issued'])[:10])
        except ValueError:
            raise CardError('issued must be a date like 2026-01-01') from None
    for key in ('portrait', 'subtitle_font'):
        if config.get(key):
            path = Path(config[key]).expanduser()
            path = path if path.is_absolute() else Path(folder) / path
            if not path.is_file():
                raise CardError(f'{key} file not found: {path}')
            config[key] = path
    if isinstance(config.get('subtitle'), str):
        config['subtitle'] = [config['subtitle']]
    return config


def image_type(path):
    head = Path(path).read_bytes()[:12]
    if head.startswith(b'\x89PNG'):
        return 'image/png'
    if head.startswith(b'\xff\xd8'):
        return 'image/jpeg'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'image/webp'
    raise CardError('portrait must be a PNG, JPEG or WebP picture')


def places_mentioned(summary):
    """Every airport and city a summary names anywhere, not only on counted flights.

    Returns ({airport code: (city, country)}, {(city, country)}). Cancelled, planned and duplicate bookings,
    gaps, trains and plane changes are in it too, since reports and questions print those as well.
    """
    air, towns, places = {}, set(), summary.get('places') or {}

    def airport(code, city=None, country=None):
        if code:
            ref = lookup(code) or {}
            old = air.get(code, ('', ''))
            air[code] = (ref.get('city') or city or old[0], country or old[1] or ref.get('country') or '')
    for leg in summary.get('included_legs') or []:
        for side in ('origin', 'destination'):
            airport(leg.get(side), country=leg.get(side + '_country'))
    for code in list(summary.get('home_airports') or []) + list(summary['report'].get('home_airports') or []):
        airport(code)
    for row in summary.get('exclusions') or []:
        airport(row.get('origin')), airport(row.get('destination'))
    for row in (summary.get('gaps') or []) + (summary.get('ground_segments') or []):
        for end in (row.get('from'), row.get('to')):  # an airport code, or a place typed by hand
            if end and (end in air or lookup(end)):
                airport(end)
            elif end:
                towns.add((str(end), ''))
        towns |= {(str(v['city']), str(v.get('country') or '').upper()) for v in row.get('via') or [] if isinstance(v, dict) and v.get('city')}
    for row in places.get('transit_airports', []) + places.get('long_stops', []):
        airport(row['airport'], row.get('city'), row.get('country'))
    towns |= {('', c) for trip in summary.get('trips') or [] for c in trip.get('countries') or []}
    for row in places.get('cities', []) + [stay for trip in summary.get('trips') or [] for stay in trip.get('stays') or []]:
        towns.add((row['city'], row['country']))
        for code in row.get('airports') or []:
            airport(code, row['city'], row['country'])
    return air, towns | {v for v in air.values() if v[0]}


def match_places(group, summary, setting, homes=()):
    """Turn a leave_out / play_down group into ISO codes, city keys and airport codes.

    Hiding a country hides its cities and airports, and hiding a city its airports. Hiding an airport by its code
    hides the city as well, unless the person also flew to another airport there that stays. A name that matches
    nothing stops the run: a typo in a privacy setting must never pass silently.
    """
    air, towns = places_mentioned(summary)
    for home in homes:  # a home airport is printed even when no flight used it, so it is matched too
        ref = lookup(home) or {}
        air.setdefault(home, (ref.get('city') or '', ref.get('country') or ''))
    places = summary.get('places') or {}
    listed = places.get('countries', []) + places.get('transit_only_countries', [])
    names = {c['name'].casefold(): c['country'] for c in listed}
    known = ({c['country'] for c in listed} | {country for _, country in air.values()} | {country for _, country in towns}) - {''}
    names.update({country_name(c).casefold(): c for c in known})
    countries, cities, airports, missed = set(), set(), set(), []
    for value in group.get('countries', []):
        code = str(value).strip().upper()
        code = code if code in known else names.get(str(value).strip().casefold())
        countries.add(code) if code else missed.append(f'country {value}')
    for value in group.get('cities', []):
        want = str(value).strip().casefold()
        hit = {t for t in towns if t[0].casefold() == want}
        cities |= hit
        if not hit:
            missed.append(f'city {value}')
    for value in group.get('airports', []):
        code = str(value).strip().upper()
        airports.add(code) if code in air else missed.append(f'airport {value}')
    if missed:
        raise CardError(f'{setting}: nothing in this report matches {", ".join(missed)}. Check the spelling, so a place you meant to keep private is not shown.')
    flown = {leg[side] for leg in summary.get('included_legs') or [] for side in ('origin', 'destination')} | set(homes)
    for code in sorted(airports):
        city = air[code]
        if city[0] and not any(air[a] == city for a in flown - airports):
            cities.add(city)
    # Luxembourg, Djibouti: city and country share the name, so hiding one hides both.
    countries |= {country for city, country in cities if country and country_name(country).casefold() == city.casefold()}
    cities |= {t for t in towns if t[0] and (t[1] in countries or t[0].casefold() in {c.casefold() for c, _ in cities})}
    airports |= {a for a, t in air.items() if t in cities or t[1] in countries}
    return countries, cities, airports


NATIONAL = {'AE': 'emirat', 'AR': 'argentin', 'AZ': 'azerbaij|azal', 'BD': 'bangla', 'BE': 'belg|brussels', 'BR': 'brasil', 'CH': 'swiss', 'CN': 'chinese', 'CY': 'cypr', 'CZ': 'czech', 'DE': 'german', 'DK': 'danish',
            'ES': 'spanish|iberia', 'FI': 'finn', 'FR': 'french', 'GB': 'british|english|scottish', 'GR': 'greek|hellenic', 'IE': 'irish', 'IT': 'ital', 'KR': 'korea', 'LA': 'lao', 'LK': 'srilank', 'LU': 'luxair', 'MA': 'maroc',
            'NL': 'dutch', 'NO': 'norweg', 'NZ': 'zealand', 'PE': 'peruv', 'PH': 'philippin|filipin', 'PL': 'polish', 'PT': 'portug', 'RU': 'russia|rossiya', 'SA': 'saudi', 'SE': 'swed', 'TH': 'thai', 'TN': 'tunis', 'TR': 'turk',
            'US': 'american', 'VN': 'vietnam'}


def plain_name(value):
    """Lower case without accents: Aeroméxico and AEROMEXICO are the same airline."""
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value)) if not unicodedata.combining(c)).casefold()


def airline_id(name):
    """One key for the ways an airline is written: FlyNamibia, fly namibia, FLYNAMIBIA Airways."""
    words = re.findall(r'[^\W_]+', plain_name(name))
    return ''.join(w for w in words if w not in ('airlines', 'airline', 'airways', 'air', 'lines')) or ''.join(words)


def airline_code(flight):
    """AV from AV 123. ZZ is no airline's code: the made-up examples use it for all of theirs."""
    found = re.match(r'\s*([A-Z][A-Z0-9]|[0-9][A-Z])\s*\d', str(flight or '').upper())
    return found.group(1) if found and found.group(1) != 'ZZ' else None


def private_airline(summary, countries, cities, airports):
    """A test for airlines that would give a private place away.

    An airline can do that without naming it (Avianca and Bogota), so the rule goes by the flights: whoever flew to
    or from the place, on a counted flight or not, is private on every flight, under any spelling and by its code too.
    An airline that never did is private when its name holds the place, as in FlyNamibia or Aeromexico.
    """
    ids, codes = set(), set()
    for leg in (summary.get('included_legs') or []) + (summary.get('exclusions') or []):
        if leg.get('origin') in airports or leg.get('destination') in airports:
            ids.add(airline_id(leg.get('airline') or ''))
            codes.add(airline_code(leg.get('operating_flight')))
    ids -= {'', airline_id('Unknown airline')}
    codes -= {None}
    from airports import table
    stems = {plain_name(c) for c, _ in cities} | {plain_name(r['city']) for r in table().values() if r['country'] in countries and len(r['city']) > 3}
    for c in countries | {country for _, country in cities if country}:  # Aeromexico points to Mexico City too
        name = plain_name(country_name(c))
        stems |= {name, *([name[:-1]] if len(name) > 5 else []), *filter(None, NATIONAL.get(c, '').split('|'))}
    stems = {w for w in stems if len(w) > 2}
    # Long names count anywhere inside (FlyNamibia); short ones only where a word starts, or "Oman" would hide "Romania".
    anywhere = '|'.join(re.escape(w) for w in stems if len(w) > 4)
    starting = '|'.join(re.escape(w) for w in stems if len(w) <= 4)
    parts = [anywhere, rf'(?<![^\W_])(?:{starting})' if starting else '']
    named = re.compile('|'.join(filter(None, parts))) if stems else re.compile(r'(?!)')

    def private(name, flight=None):
        text = plain_name(name or '')
        return airline_id(text) in ids or airline_code(flight) in codes or bool(named.search(text) or named.search(text.replace(' ', '')))
    return private


ALSO = {'AE': ('UAE', 'Emirates'), 'CZ': ('Czechia', 'Czech Republic'), 'GB': ('UK', 'Britain', 'England', 'Scotland', 'Wales', 'Northern Ireland'), 'KR': ('Korea',), 'NL': ('Holland',), 'TR': ('Turkey', 'Türkiye'), 'US': ('USA', 'U.S.', 'America')}


def private_words(countries, cities, airports):
    """A pattern that finds any of these places in free text: names in any case, airport codes in capitals.

    For a country it knows every airport and city there, since a note can name one that no flight touched.
    """
    from airports import table
    inside = [r for r in table().values() if r['country'] in countries]
    names = {c for c, _ in cities} | {country_name(c) for c in countries} | {n for c in countries for n in ALSO.get(c, ())}
    bounded = lambda words: '|'.join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    # Towns in any case as well, but for very short ones: Man and Van are towns somewhere, and words everywhere.
    names |= {r['city'] for r in inside if len(r['city']) > 3}
    short = {name for r in inside if len(r['city']) == 3 for name in (r['city'], r['city'].upper())}
    parts = [f'(?i:{bounded(names)})' if names else '', bounded(airports | {r['iata'] for r in inside} | short)]
    return re.compile(rf'(?<![^\W_])(?:{"|".join(filter(None, parts))})(?![^\W_])') if any(parts) else re.compile(r'(?!)')


def told_place(text, countries, cities, airports):
    """The private place that a typed title, subtitle or note names, or None."""
    for line in text if isinstance(text, (list, tuple)) else [text]:
        line = str(line or '')
        for found in private_words(countries, cities, airports).finditer(line):
            word = found.group()
            # In a line of capitals, AND or AIR is a word, unless that airport is in this report.
            if not (line.upper() == line and len(word) == 3 and word not in airports and lookup(word) and word.casefold() not in {c.casefold() for c, _ in cities}):
                return word
    return None


# ---------------------------------------------------------------- numbers

def period_title(start, end):
    a, b = dt.date.fromisoformat(start[:10]), dt.date.fromisoformat(end[:10])
    last = (b + dt.timedelta(days=1)).day == 1
    if (a.month, a.day, b.month, b.day) == (1, 1, 12, 31):
        return str(a.year) if a.year == b.year else f'{a.year}–{b.year}'
    if a.day == 1 and last:
        if (a.year, a.month) == (b.year, b.month):
            return f'{MONTHS[a.month - 1]} {a.year}'
        if a.year == b.year:
            return f'{MONTHS[a.month - 1]}–{MONTHS[b.month - 1]} {a.year}'
        return f'{MONTHS[a.month - 1]} {a.year} – {MONTHS[b.month - 1]} {b.year}'
    if (a.year, a.month) == (b.year, b.month):
        return f'{a.day}–{b.day} {MONTHS[a.month - 1]} {a.year}' if a != b else f'{a.day} {MONTHS[a.month - 1]} {a.year}'
    left = f'{a.day} {MONTHS[a.month - 1]}' + ('' if a.year == b.year else f' {a.year}')
    return f'{left} – {b.day} {MONTHS[b.month - 1]} {b.year}'


def airline_key(name):
    return re.sub(r'[^a-z0-9]+', ' ', str(name).casefold()).strip()


def facts(summary, config):
    """Every value the card prints, plus the lists behind them. No drawing here."""
    if not isinstance(summary, dict) or not isinstance(summary.get('metrics'), dict) or not isinstance(summary.get('report'), dict):
        raise CardError('this is not a summary from analyze.py; run analyze.py on the ledger first')
    legs = summary.get('included_legs') or []
    if not legs:
        raise CardError('there are no flights in this period, so there is no card to draw')
    report, metrics, places = summary['report'], summary['metrics'], summary.get('places') or {}
    homes = [str(h).strip().upper() for h in (config['homes'] if config.get('homes') is not None else summary.get('home_airports') or [])]
    out_c, out_t, out_a = match_places(config['leave_out'], summary, 'leave_out', homes)
    low_c, low_t, low_a = match_places(config['play_down'], summary, 'play_down', homes)
    for key in ('title', 'subtitle'):
        told = told_place(config.get(key), out_c | low_c, out_t | low_t, out_a | low_a)
        if told:
            raise CardError(f'the {key} names {told}, which should stay private: change the {key}')
    airports, seen = {}, []
    for leg in legs:
        p = coordinates(leg)
        for i, side in enumerate(('origin', 'destination')):
            if leg[side] in out_a:
                continue
            if leg[side] not in airports:
                airports[leg[side]] = None
                seen.append(leg[side])
            if p:
                airports[leg[side]] = (p[2 * i + 1], p[2 * i])
    pairs = {}
    for leg in legs:
        p = coordinates(leg)
        if p and not {leg['origin'], leg['destination']} & out_a:
            pairs.setdefault(tuple(sorted((leg['origin'], leg['destination']))), p)
    countries = [c for c in places.get('countries', []) if c['country'] not in out_c]
    transit = [c for c in places.get('transit_only_countries', []) if c['country'] not in out_c]
    cities = [c for c in places.get('cities', []) if (c['city'], c['country']) not in out_t]
    airlines = {}
    for leg in legs:
        if leg.get('airline') and leg['airline'] != 'Unknown airline':
            airlines.setdefault(airline_key(leg['airline']), leg['airline'])
    quiet = out_a | low_a
    unproven = sum(leg.get('status') == 'itinerary_only' for leg in legs)
    asof, end = str(report['as_of'])[:10], str(report['end_date'])[:10]
    found = {
        'start': str(report['start_date'])[:10], 'end': min(end, asof) if asof >= str(report['start_date'])[:10] else end, 'full_end': end,
        'as_of': asof, 'flights': len(legs), 'minutes': metrics.get('scheduled_minutes') or 0, 'timed': metrics.get('known_duration_count', 0),
        'km': metrics.get('estimated_distance_km') or 0, 'mapped': metrics.get('mapped_flight_count', 0), 'unproven': unproven,
        'airports': airports, 'codes': sorted(a for a in airports if a not in quiet), 'pairs': pairs, 'countries': countries, 'transit': transit,
        'cities': cities, 'airlines': sorted(airlines.values(), key=str.casefold), 'homes': [h for h in homes if h not in quiet][:3],
        'unknown_airline': sum(leg.get('airline') in (None, '', 'Unknown airline') for leg in legs),
        'left_out': {'countries': sorted(out_c), 'cities': sorted({c for c, _ in out_t}), 'airports': sorted(out_a)},
        'played_down': {'countries': sorted(low_c), 'cities': sorted({c for c, _ in low_t}), 'airports': sorted(low_a)},
        'private_words': private_words(out_c | low_c, out_t | low_t, quiet),
        'private_airline': private_airline(summary, out_c | low_c, out_t | low_t, quiet),
        'open_trips': metrics.get('open_trip_count', 0), 'long_stops': [s for s in places.get('long_stops', []) if s['airport'] not in out_a],
    }
    hide = found['private_airline']
    named = {airline_key(leg['airline']) for leg in legs if leg.get('airline') and hide(leg['airline'], leg.get('operating_flight'))}
    found['shown_airlines'] = [a for a in found['airlines'] if airline_key(a) not in named] + ([f'{len(named)} private'] if named else [])
    return found


def flight_time(minutes):
    """('11','d','23','h') style pairs: days and hours from a day up, hours and minutes below."""
    if minutes >= 1440:
        days, hours = divmod(round(minutes / 60), 24)
        return [(f'{days:,}', 'd'), (str(hours), 'h')]
    return [(str(minutes // 60), 'h'), (str(minutes % 60), 'm')]


def compare(km):
    """Times around the Earth and the way to the Moon, as (label, value, unit, share of the way)."""
    laps, moon = km / EARTH_KM, km / MOON_KM
    lap_text = f'{laps:.1f}' if laps >= 0.1 else f'{laps:.2f}'
    if moon >= 1:
        return lap_text, laps, 'TRIPS TO THE MOON', f'{moon:.1f}', '', 1.0
    return lap_text, laps, 'WAY TO THE MOON', f'{moon * 100:.0f}' if moon >= 0.01 else f'{moon * 100:.1f}', '%', moon


def details(f, config):
    """Plain-text list behind each number, for the reply to the person (never for the card)."""
    units = config.get('units', 'km')
    dist = round(f['km'] * (MILES if units == 'mi' else 1))
    lines = [f'Period: {f["start"]} to {f["end"]}' + (f' (so far; the report runs to {f["full_end"]})' if f['end'] != f['full_end'] else ''),
             f'Flights: {f["flights"]}' + (f', of which {f["unproven"]} known only from a booking' if f['unproven'] else ''),
             f'Distance: {dist:,} {units}, straight airport to airport' + (f', for {f["mapped"]} of {f["flights"]} flights' if f['mapped'] < f['flights'] else ''),
             'Flight time: ' + ' '.join(a + ' ' + b for a, b in flight_time(f['minutes'])) + f' scheduled, for {f["timed"]} of {f["flights"]} flights']
    lines.append(f'Countries and territories ({len(f["countries"])}): ' + '; '.join(
        c['name'] + (': ' + ', '.join(x['city'] for x in f['cities'] if x['country'] == c['country'])
                     if any(x['country'] == c['country'] for x in f['cities']) else '') for c in f['countries']))
    if f['transit']:
        lines.append(f'Changed planes only ({len(f["transit"])}): ' + ', '.join(c['name'] for c in f['transit']))
    lines += [f'Cities ({len(f["cities"])}): ' + ', '.join(c['city'] for c in f['cities']),
              f'Airports ({len(f["airports"])}): ' + ', '.join(sorted(f['airports'])),
              f'Airlines ({len(f["airlines"])}): ' + ', '.join(f['shown_airlines'])
              + (f' (airline unknown on {f["unknown_airline"]} flights)' if f['unknown_airline'] else '')]
    named = lambda group: [country_name(c) for c in group['countries']] + group['cities'] + group['airports']
    out, low = named(f['left_out']), named(f['played_down'])
    if out:
        lines.append('Left off the card as asked: ' + ', '.join(out) + '. Flights, distance, time and airlines still include those flights.')
        shown = {c['country'] for c in f['countries']}
        kept = sorted({(lookup(a) or {}).get('country', '') for a in f['left_out']['airports']} & shown)
        if kept:
            lines.append('Still shown: the flag of ' + ', '.join(country_name(c) for c in kept) + '. Leave out the country as well to remove it.')
    if low:
        lines.append('Counted but not named on the card: ' + ', '.join(low))
    for stop in f['long_stops']:
        lines.append(f'Counted for a long stop only: {stop["city"]}, {stop["hours"]} hours between flights. Ask if they left the airport, without quoting the hours; if not, add {stop["airport"]} to airport_only.')
    if f['open_trips']:
        lines.append(f'Open trips: {f["open_trips"]}. The picture does not show this, so say it beside the picture and ask the questions from clarify.py.')
    return '\n'.join(lines)


# ---------------------------------------------------------------- drawing

def card_outline(fold=True):
    """The page's edge: a passport open at its fold, or one flat page."""
    if not fold:
        return (f'M{CX0 + 58} {CT}H{CX1 - 58}Q{CX1} {CT} {CX1} {CT + 58}V{CB - 58}Q{CX1} {CB} {CX1 - 58} {CB}H{CX0 + 58}'
                f'Q{CX0} {CB} {CX0} {CB - 58}V{CT + 58}Q{CX0} {CT} {CX0 + 58} {CT}Z')
    left = (f'C{{x}} {FOLD + 300} {{b}} {FOLD + 250} {{b}} {FOLD + 150}C{{b}} {FOLD + 70} {{a}} {FOLD + 62} {{a}} {FOLD}'
            f'C{{a}} {FOLD - 62} {{c}} {FOLD - 70} {{c}} {FOLD - 150}C{{c}} {FOLD - 240} {{x}} {CT + 330} {{x}} {CT + 220}')
    right = (f'C{{x}} {CT + 330} {{c}} {FOLD - 240} {{c}} {FOLD - 150}C{{c}} {FOLD - 70} {{a}} {FOLD - 62} {{a}} {FOLD}'
             f'C{{a}} {FOLD + 62} {{b}} {FOLD + 70} {{b}} {FOLD + 150}C{{b}} {FOLD + 250} {{x}} {FOLD + 300} {{x}} {CB - 300}')
    r = 58
    return (f'M{CX0 + r} {CT}H{CX1 - r}Q{CX1} {CT} {CX1} {CT + r}V{CT + 220}' + right.format(x=CX1, a=CX1 - 9, b=CX1 + 7, c=CX1 + 9)
            + f'V{CB - r}Q{CX1} {CB} {CX1 - r} {CB}H{CX0 + r}Q{CX0} {CB} {CX0} {CB - r}V{CB - 300}'
            + left.format(x=CX0, a=CX0 + 9, b=CX0 - 7, c=CX0 - 9) + f'V{CT + r}Q{CX0} {CT} {CX0 + r} {CT}Z')


SCALE = (MX1 - MX0) / (LON1 - LON0)


def map_x(lon):
    return MX0 + ((lon - LON0) % 360) * SCALE


def map_y(lat):
    """Miller projection, slightly flattened. South of 50° it eases to a stop, so polar routes stay clear of the flags."""
    m = lambda a: 1.25 * math.log(math.tan(math.pi / 4 + .4 * math.radians(a)))
    y = lambda a: 356 + (m(83.5) - m(min(89.0, a))) * SCALE * 180 / math.pi * .93
    edge = y(-50)
    return y(lat) if lat >= -50 else edge + 34 * (1 - math.exp((edge - y(lat)) / 34))


def polygons():
    for feature in json.loads((ASSETS / 'world-land.geojson').read_text(encoding='utf-8'))['features']:
        geom = feature['geometry']
        yield from ([geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates'])


def land_path():
    out = []
    for poly in polygons():
        if min(q[1] for q in poly[0]) < -60:
            continue  # Antarctica
        lons = [q[0] for q in poly[0]]
        shift = 360 if min(lons) < LON0 and max(lons) < -150 else 0  # the tip of Siberia beyond 180°
        for ring in poly:
            pts = ' '.join(f'{MX0 + ((lon + (shift or (360 if lon < LON0 else 0))) - LON0) * SCALE:.1f} {map_y(max(lat, -56)):.1f}' for lon, lat, *_ in ring)
            out.append('M' + pts + 'Z')
    return ''.join(out)


def route_path(p):
    """Great-circle arc on the card's map, split where it runs off one side and back in on the other."""
    out, previous = '', None
    for lon, lat in arc(*p):
        x, y = map_x(lon), map_y(lat)
        if previous is None:
            out = f'M{x:.1f} {y:.1f}'
        elif abs(x - previous[0]) > (MX1 - MX0) / 2:
            px, py = previous
            edge, other = (MX1, MX0) if px > x else (MX0, MX1)
            step = abs(edge - px) + abs(x - other)
            at = py + (y - py) * (abs(edge - px) / step if step else 0)
            out += f'L{edge} {at:.1f}M{other} {at:.1f}L{x:.1f} {y:.1f}'
        else:
            out += f'L{x:.1f} {y:.1f}'
        previous = (x, y)
    return out


def mix(stops, x, x0=60, x1=1030):
    t = max(0, min(1, (x - x0) / (x1 - x0))) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    a, b = ([int(c[j:j + 2], 16) for j in (1, 3, 5)] for c in stops[i:i + 2])
    return '#' + ''.join(f'{round(u + (v - u) * (t - i)):02X}' for u, v in zip(a, b))


def top_row(homes, t):
    """A line of small planes with the home airport codes spaced evenly in it."""
    y, x, end = CT + 62, 78, 1002
    widths = [27 + 24 + text_width(h, 29, 600, 1) for h in homes]
    planes = max(4, round((end - x - sum(widths)) / 47))
    slots = [round(planes * (i + 1) / (len(homes) + 1)) for i in range(len(homes))]
    gap = (end - x - sum(widths)) / planes
    out = []
    for i in range(planes + 1):
        for h, w in [(h, w) for h, w, s in zip(homes, widths, slots) if s == i]:
            c = mix((mix(t['row'], x), t['label']), .4, 0, 1)  # codes stay readable where the row is pale
            out.append(f'<circle cx="{x:.1f}" cy="{y}" r="13" fill="{c}"/><path transform="translate({x:.1f} {y}) scale(.72)" d="{PLANE}" fill="{t["paper"][0]}"/>'
                       f'<text x="{x + 25:.1f}" y="{y + 10}" font-size="29" font-weight="600" fill="{c}" letter-spacing="1">{esc(h)}</text>')
            x += w
        if i < planes:
            # The row fades towards the middle of each stretch, like ink on a stamp.
            fade = .5 + .45 * abs(math.cos(math.pi * (i + .5) / planes * (len(homes) + 1)))
            out.append(f'<path transform="translate({x:.1f} {y}) scale(1.16)" d="{PLANE}" fill="{mix(t["row"], x)}" opacity="{fade:.2f}"/>')
            x += gap
    return ''.join(out)


def dotted_name(name, t, bottom):
    """The name down the left margin, in perforation dots; any script without A-Z letters is set as text."""
    top, x = 396, 104
    room = bottom - top
    lower = lambda used: min(464, max(top, bottom - used))  # a short name starts below Alaska
    if not name:
        return ''
    if not is_latin(name):
        size = min(46, room / max(1, text_width(name, 1)))
        return (f'<text transform="translate(70 {lower(text_width(name, size)):.0f}) rotate(90)" font-size="{size:.1f}" font-weight="600" fill="{t["name"]}" '
                f'font-family="B,Sub,sans-serif" letter-spacing="2">{esc(name)}</text>')
    length = lambda words: sum(26 if ch == ' ' else STROKES[ch][1] + 13 for ch in words) - 13
    parts = ascii_name(name).split()
    options = [' '.join(parts)]
    if len(parts) > 2:
        options += [' '.join([parts[0]] + [p[0] for p in parts[1:-1]] + [parts[-1]]), f'{parts[0]} {parts[-1]}']
    if len(parts) > 1:
        options += [f'{parts[0][0]} {parts[-1]}', parts[0]]
    words = next((o for o in options if room / length(o) >= .68), min(options, key=length))
    scale = min(1, room / length(words))
    d, offset = '', 0
    for ch in words:
        if ch == ' ':
            offset += 26
            continue
        path, width = STROKES[ch]
        for command, args in re.findall(r'([MLHVC])([^MLHVC]*)', path):
            values = [float(v) for v in re.findall(r'-?[\d.]+', args)]
            if command == 'H':
                values = [values[0] + offset]
            elif command != 'V':
                values = [v + (offset if i % 2 == 0 else 0) for i, v in enumerate(values)]
            d += command + ' '.join(f'{v:g}' for v in values)
        offset += width + 13
    return (f'<path transform="translate({x} {lower(length(words) * scale):.0f}) rotate(90) scale({scale:.3f})" d="{d}" fill="none" stroke="{t["name"]}" '
            f'stroke-width="{2.7 / max(scale, .7):.2f}" stroke-dasharray="0 {5.4 / max(scale, .7):.2f}" stroke-linecap="round"/>')


def flag_layout(visited, transit, room=850):
    """Flag size, step and rows: one row while flags stay large, two when there are many."""
    size = 46
    while True:
        small = size * .8
        count = visited + transit * .8
        step = size * (1.16 if count <= 12 else .83)
        extra = (size * .74 if transit and visited else 0)
        total = (visited - 1) * step + size + (extra + transit * step * .8 if transit else 0) if visited else transit * step * .8
        if total <= room:
            return size, step, small, extra, 1
        if size <= 40 and total / 2 + step <= room:
            return size, step, small, extra, 2
        if size <= 14:
            return size, step, small, extra, 2
        size -= 2


def flag_rows(f, t, flags):
    visited, transit = [c['country'] for c in f['countries']], [c['country'] for c in f['transit']]
    if not visited and not transit:
        return '', 0
    size, step, small, extra, rows = flag_layout(len(visited), len(transit))
    items = [(c, size, step, 1) for c in visited] + [(c, small, step * .8, .72) for c in transit]
    split = [items] if rows == 1 else [items[:math.ceil(len(items) / 2)], items[math.ceil(len(items) / 2):]]
    out = []
    for r, row in enumerate(split):
        cy = 875 - (rows - 1 - r) * (size + 7)
        marks = [i for i in range(1, len(row)) if row[i][3] != row[i - 1][3]]
        width = sum(i[2] for i in row[:-1]) + row[-1][1] + (extra if marks else 0)
        x = (CX0 + CX1) / 2 - width / 2
        for i, (code, d, advance, opacity) in enumerate(row):
            if i in marks:
                x += extra + (size - step if step < size else 0)
                bar = x - extra / 2
                out.append(f'<path d="M{bar:.1f} {cy - size * .35:.1f}V{cy + size * .35:.1f}" stroke="{t["faint"]}" stroke-width="2.2" stroke-linecap="round"/>')
            picture = flags.get('XK' if code == 'KS' else code)
            out.append(f'<circle cx="{x + d / 2:.1f}" cy="{cy}" r="{d / 2 + size * .065:.1f}" fill="{t["paper"][1]}"/>')
            if picture:
                data = base64.b64encode(picture.encode()).decode()
                out.append(f'<image opacity="{opacity}" x="{x:.1f}" y="{cy - d / 2:.1f}" width="{d:.1f}" height="{d:.1f}" href="data:image/svg+xml;base64,{data}"/>')
            else:
                out.append(f'<circle cx="{x + d / 2:.1f}" cy="{cy}" r="{d / 2:.1f}" fill="{t["faint"]}"/><text x="{x + d / 2:.1f}" y="{cy + d * .15:.1f}" '
                           f'text-anchor="middle" font-size="{d * .42:.1f}" font-weight="700" fill="{t["paper"][1]}">{esc(code)}</text>')
            x += advance
    return ''.join(out), rows * (size + 7) - 7


def moon_line(laps, share, t):
    """The Earth with one ring per full lap, and a plane on its way to the Moon."""
    ex, mx, y, r = C2 + 46, RX - 25, 1551, 29
    px = ex + (mx - ex) * share
    near, far = ex + 62, mx - 38
    rings = min(int(laps), 9)
    size = [(33 + i * (20 / max(1, rings - 1)), 9 + i * (8.5 / max(1, rings - 1))) for i in range(rings)]
    half = lambda sweep: ''.join(f'<path d="M{ex - a:.1f} {y}A{a:.1f} {b:.1f} 0 0 {sweep} {ex + a:.1f} {y}"/>' for a, b in size)
    tilt, turn = math.radians(16), math.radians(20)

    def globe(lon, lat):
        l, p = math.radians(lon) - turn, math.radians(lat)
        z = math.sin(tilt) * math.sin(p) + math.cos(tilt) * math.cos(p) * math.cos(l)
        x, up = math.cos(p) * math.sin(l), math.cos(tilt) * math.sin(p) - math.sin(tilt) * math.cos(p) * math.cos(l)
        if z < 0:
            length = math.hypot(x, up) or 1
            x, up = x / length, up / length
        return f'{ex + r * x:.1f} {y - r * up:.1f}'
    earth = ''.join('M' + 'L'.join(globe(*q[:2]) for q in poly[0]) + 'Z' for poly in polygons())
    px = max(near + 8, min(far - 8, px)) if share < 1 else far - 24
    done = f'<path d="M{near} {y}H{px - 26:.1f}" stroke="{t["route"]}" stroke-width="5" stroke-linecap="round"/>' if px - 26 > near else ''
    todo = f'<path d="M{px + 32:.1f} {y}H{far}" stroke="{t["faint"]}" stroke-width="5" stroke-dasharray="0 14.5" stroke-linecap="round"/>' if px + 32 < far else ''
    return (f'<g fill="none" stroke="{t["route"]}" stroke-width="1.9" opacity=".6" transform="rotate(-24 {ex} {y})">{half(1)}</g>'
            f'<circle cx="{ex}" cy="{y}" r="{r}" fill="url(#earth)"/><path d="{earth}" fill="#DCE8C9" opacity=".92"/>'
            f'<g fill="none" stroke="{t["route"]}" stroke-width="1.9" transform="rotate(-24 {ex} {y})">{half(0)}</g>{done}{todo}'
            f'<path transform="translate({px:.1f} {y}) scale(2.1)" d="{PLANE}" fill="{t["dot"]}"/>'
            f'<circle cx="{mx}" cy="{y}" r="25" fill="#C9C8C0" stroke="#9C9B92" stroke-width="2"/><g fill="#AEADA4"><circle cx="{mx - 8}" cy="{y - 8}" r="6"/>'
            f'<circle cx="{mx + 9}" cy="{y + 3}" r="4.5"/><circle cx="{mx - 4}" cy="{y + 12}" r="3.5"/><circle cx="{mx + 7}" cy="{y - 13}" r="2.6"/></g>')


def dot_size(points, usual, smallest=3.2):
    """Dot radius for these places: smaller when many sit close together, so dots do not bury a small country."""
    near = sorted(min((math.hypot(x - a, y - b) for j, (a, b) in enumerate(points) if j != i), default=999) for i, (x, y) in enumerate(points))
    return max(smallest, min(usual, near[len(near) // 3] / 2)) if near else usual


def machine_lines(f, config):
    """The two code lines at the foot of a passport page: playful, and never a real document number."""
    size = 44
    years = f['start'][:4] + ('' if f['start'][:4] == f['end'][:4] else '<' + f['end'][:4])
    if config.get('mrz_name'):
        name = re.sub(r"[ .'-]+", '<', '<'.join(ascii_name(part) for part in str(config['mrz_name']).split('<'))).strip('<')
    else:
        words = re.sub(r"['.]", '', ascii_name(config.get('name'))).split() if is_latin(config.get('name') or '') else []
        name = (words[-1] + ('<<' + '<'.join(words[:-1]) if words[1:] else '')).replace('-', '<').strip('<') if words else ''
    name = name or 'FLIGHT<PASSPORT'
    one = lambda n, word: f'{n}<{word}' + ('' if n == 1 else 'S')
    tail1, tail2 = one(f['flights'], 'FLIGHT'), one(len(f['airports']), 'AIRPORT')
    head1 = (years + '<<' + name)[:size - len(tail1) - 2].rstrip('<')
    day = dt.date.fromisoformat(str(config.get('issued') or f['as_of'])[:10])
    head2 = f'ISSUED{day.day:02d}{MONTHS[day.month - 1]}{day.year % 100:02d}' + ''.join('<<' + h for h in f['homes'])
    return head1 + '<' * (size - len(head1) - len(tail1)) + tail1, head2 + '<' * (size - len(head2) - len(tail2)) + tail2


HATCH = ''.join(f'<circle cx="590" cy="90" r="{215 + i * 5.3:.1f}"/>' for i in range(150))


def code_lines(f, config, t):
    line1, line2 = machine_lines(f, config)
    return (f'''<g font-family="Mz,monospace" font-size="33.9" font-weight="600" fill="{t['ink']}" xml:space="preserve"><text x="{LX}" y="1824" textLength="{RX - LX}">{esc(line1)}</text>'''
            f'<text x="{LX}" y="1870" textLength="{RX - LX}">{esc(line2)}</text></g>')


def frame(body, label, small, t, config, codes, defs='', fold=True):
    """The passport page every card is printed on: paper, pattern, fonts and the credit. `body` is drawn on it."""
    rng = random.Random(3)
    waves = ''.join(f'<path d="M20 {y}q32 {-9 if i % 2 else 9} 64 0{"t64 0" * 16}"/>' for i, y in enumerate(range(CT + 6, FOLD - 6, 13)))
    texture = []
    words_ = codes or ['FLIGHT', 'PASSPORT']
    for i in range(60):
        row = []
        while len(row) < 60:
            batch = words_[:]
            rng.shuffle(batch)
            row += batch
        texture.append(f'<text x="{-300 + (i % 3) * 17}" y="{i * 23}">{esc(" ".join(row[:60]))}</text>')
    face = lambda family, name, weight_: (f'@font-face{{font-family:{family};font-weight:{weight_};src:url(data:font/woff2;base64,{_b64(KIT / name)})}}')
    css = ''.join(face('B', f'barlow-semi-condensed-latin-{w}-normal.woff2', w) for w in (400, 600, 700)) + face('Mz', 'ibm-plex-mono-latin-600-normal.woff2', 600)
    if config.get('subtitle_font'):
        css += f'@font-face{{font-family:Sub;src:url(data:font/{Path(config["subtitle_font"]).suffix.lstrip(".").lower() or "ttf"};base64,{_b64(config["subtitle_font"])})}}'
    stops = lambda colors, at: ''.join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip(at, colors))
    middle = (FOLD - CT) / (CB - CT)
    outline = card_outline(fold)
    line = f'''<path d="M{CX0} {FOLD}H{CX1}" stroke="{t['fold']}" stroke-width="1.6" opacity=".8"/>''' if fold else ''
    shades = ((t['paper'][:2] + t['paper'][2:4] + (t['paper'][1], t['paper'][4]), (0, .33, f'{middle - .0001:.4f}', f'{middle + .0001:.4f}', .51, 1)) if fold
              else ((t['paper'][0], t['paper'][1], t['paper'][4]), (0, .45, 1)))
    lower = FOLD + 2 if fold else CT
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="card-title" font-family="B,Sub,Arial,sans-serif"><title id="card-title">{esc(label)}</title><style>{css}</style><defs>
<linearGradient id="back" x1="0" y1="0" x2="0" y2="1">{stops(t['back'], (0, .5, 1))}</linearGradient>
<linearGradient id="paper" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{CT}" y2="{CB}">{stops(*shades)}</linearGradient>
<radialGradient id="map" gradientUnits="userSpaceOnUse" cx="130" cy="380" r="980">{stops(t['map'], (0, .17, .3, .52, .72, .92, 1))}</radialGradient>
<radialGradient id="earth" cx=".35" cy=".3" r=".9"><stop offset="0" stop-color="#8FB4EE"/><stop offset="1" stop-color="#2546A8"/></radialGradient>
{defs}<clipPath id="card"><path d="{outline}"/></clipPath><clipPath id="lower"><rect x="0" y="{lower}" width="{W}" height="{CB - lower}"/></clipPath><clipPath id="face"><circle cx="{RX - 52}" cy="1056" r="52"/></clipPath>
<filter id="shadow" x="-10%" y="-10%" width="120%" height="120%"><feDropShadow dx="0" dy="14" stdDeviation="22" flood-color="#000" flood-opacity=".42"/></filter></defs>
<rect width="{W}" height="{H}" fill="url(#back)"/><g transform="translate(0 {-LIFT})"><path d="{outline}" fill="url(#paper)" filter="url(#shadow)"/>
<g clip-path="url(#card)"><g fill="none" stroke="{t['wave']}" stroke-width="1.3" opacity=".26">{waves}</g><g class="pattern" clip-path="url(#lower)"><g transform="translate(-60 {FOLD + 130}) rotate(-33)" font-size="17" font-weight="600" fill="{t['texture']}" opacity=".14" letter-spacing="1.5">{''.join(texture)}</g></g>{line}</g>
{body}</g>
<g text-anchor="middle" fill="{t['credit']}" font-weight="400"><text x="{W / 2:g}" y="1850" font-size="{fit(small, 20, W - 90, 400, 0, 13)[1]}">{esc(small)}</text><text x="{W / 2:g}" y="1882" font-size="22" font-weight="600">{esc(CREDIT)}</text></g></svg>'''


def draw(summary, config=None, theme='atlas'):
    """Return (svg, facts). `config` must come from load_config."""
    config = config if config is not None else load_config({})
    t, f = PALETTES[theme], facts(summary, config)
    flag_svg, flag_height = flag_rows(f, t, _json('flags.json'))
    units = config.get('units', 'km')
    title = str(config.get('title') or period_title(f['start'], f['end']) + ' FLIGHT PASSPORT')
    title, title_size = fit(title, 54, RX - LX - 134, 700, .3, 26)
    words = [str(w) for w in (config.get('subtitle') or ['PASSPORT']) if str(w).strip()]
    room = RX - LX - 180
    while len(words) > 1 and text_width(' · '.join(words), 15, 600, 1) > room:
        words.pop()  # too many words even at the smallest size: keep the first ones whole
    sub_size = fit(' · '.join(words), 31, room, 600, 1, 15)[1]
    if len(words) == 1:
        words = [fit(words[0], 31, room, 600, 1, 15)[0]]
    # Each word is isolated so right-to-left words keep their own direction and order.
    subtitle = '<tspan> · </tspan>'.join(f'<tspan>⁨{esc(w)}⁩</tspan>' for w in words)

    label = lambda x, y, text: f'<text x="{x}" y="{y}" font-size="39" font-weight="600" fill="{t["label"]}" letter-spacing=".6">{esc(text)}</text>'

    def value(x, y, pairs, room):
        size = 78
        width = lambda s: sum(text_width(a, s, 700, -1) + text_width(b, s * .72, 400) for a, b in pairs)
        size = min(size, size * room / width(size))
        spans = ''.join(f'{esc(a)}<tspan font-weight="400" font-size="{size * .72:.1f}" letter-spacing="0">{esc(b)}</tspan>' for a, b in pairs)
        return f'<text x="{x - 2}" y="{y}" font-size="{size:.1f}" font-weight="700" fill="{t["ink"]}" letter-spacing="-1" xml:space="preserve">{spans}</text>'
    note = lambda x, y, text: f'<text x="{x}" y="{y}" font-size="21" font-weight="400" fill="{t["note"]}">{esc(text)}</text>'

    spent = flight_time(f['minutes'])
    lap_text, laps, moon_label, moon_text, moon_unit, share = compare(f['km'])
    half, rest = C2 - LX - 30, RX - C2
    numbers = [label(LX, 1196, 'FLIGHT' if f['flights'] == 1 else 'FLIGHTS'), value(LX, 1274, [(f'{f["flights"]:,}', '')], half),
               label(C2, 1196, 'FLIGHT DISTANCE'), value(C2, 1274, [(f'{round(f["km"] * (MILES if units == "mi" else 1)):,}', ' ' + units)] if f['mapped'] else [('–', '')], rest),
               label(LX, 1352, 'FLIGHT TIME'),
               value(LX, 1430, [(spent[0][0], f' {spent[0][1]} '), (spent[1][0], f' {spent[1][1]}')] if f['timed'] else [('–', '')], half),
               label(C2, 1352, 'AROUND THE EARTH'), value(C2, 1430, [(lap_text, ' times')] if f['mapped'] else [('–', '')], rest),
               label(LX, 1508, moon_label), value(LX, 1586, [(moon_text, moon_unit)] if f['mapped'] else [('–', '')], half)]
    if f['mapped'] < f['flights']:
        numbers.append(note(C2, 1302, f'{f["mapped"]} of {f["flights"]} flights measured'))
    if f['timed'] < f['flights']:
        numbers.append(note(LX, 1458, f'{f["timed"]} of {f["flights"]} flights timed'))

    columns = [('COUNTRY' if len(f['countries']) == 1 else 'COUNTRIES', len(f['countries']), f'+{len(f["transit"])} transit' if f['transit'] else ''),
               ('CITY' if len(f['cities']) == 1 else 'CITIES', len(f['cities']), ''),
               ('AIRPORT' if len(f['airports']) == 1 else 'AIRPORTS', len(f['airports']), ''),
               ('AIRLINE' if len(f['airlines']) == 1 else 'AIRLINES', len(f['airlines']) or '–', '')]
    for x, (name, number, extra) in zip((LX, 377, 581, 841), columns):
        numbers.append(label(x, 1664, name) + f'<text x="{x - 2}" y="1736" font-size="66" font-weight="700" fill="{t["ink"]}" letter-spacing="-1">{number}'
                       f'<tspan font-weight="400" font-size="31" letter-spacing="0" dx="8" fill="{t["note"]}">{extra}</tspan></text>')

    if config.get('portrait'):
        focus = 'xMidYMin' if config.get('portrait_focus') == 'top' else 'xMidYMid'
        corner = (f'<g clip-path="url(#face)"><image x="{RX - 104}" y="1004" width="104" height="104" preserveAspectRatio="{focus} slice" '
                  f'href="data:{image_type(config["portrait"])};base64,{_b64(config["portrait"])}"/></g>')
    else:
        corner = (f'<g fill="none" stroke="{t["label"]}" opacity=".8"><circle cx="{RX - 52}" cy="1056" r="50" stroke-width="2.6"/><circle cx="{RX - 52}" cy="1056" r="42" '
                  f'stroke-width="1.6" stroke-dasharray="0 6" stroke-linecap="round"/></g><path transform="translate({RX - 52} 1056) rotate(-35) scale(2.6)" d="{PLANE}" fill="{t["label"]}" opacity=".85"/>')

    busy = len(f['pairs'])
    weight, dot = (2.5, 6.4) if busy <= 60 and len(f['airports']) <= 45 else (1.9, 5.2) if busy <= 120 else (1.5, 4.4)
    routes = ''.join(route_path(p) for p in f['pairs'].values())
    points = sorted((p for p in f['airports'].values() if p), key=lambda p: -p[1])
    dot = dot_size([(map_x(lon), map_y(lat)) for lon, lat in points], dot)
    dots = ''.join(f'<circle cx="{map_x(lon):.1f}" cy="{map_y(lat):.1f}" r="{dot}"/>' for lon, lat in points)
    small = 'Scheduled flight times, straight-line distances.' + (
        f' {f["unproven"]} of {f["flights"]} flights from bookings only, not confirmed as flown.' if f['unproven'] else '')
    body = f'''{top_row(f['homes'], t)}
<g clip-path="url(#land)" opacity=".82" fill="none" stroke="url(#map)" stroke-width="2.15">{HATCH}</g>
{dotted_name(config.get('name'), t, 860 - max(46, flag_height))}
<path class="routes" d="{routes}" fill="none" stroke="{t['route']}" stroke-width="{weight}" stroke-linejoin="round" opacity=".78"/><g class="airports" fill="{t['dot']}" stroke="{t['dot_edge']}" stroke-width="{dot * .31:.1f}">{dots}</g>
<g class="flags">{flag_svg}</g>
<text x="{LX - 2}" y="1046" font-size="{title_size}" font-weight="700" fill="{t['label']}" letter-spacing=".3">{esc(title)}</text>
<path transform="translate({LX + 14} 1083) scale(1.35)" d="{PLANE}" fill="{t['faint']}"/><text x="{LX + 42}" y="1094" font-size="{sub_size}" font-weight="600" fill="{t['faint']}" letter-spacing="1" xml:space="preserve">{subtitle}</text>
{corner}{''.join(numbers)}{moon_line(laps, share, t) if f['mapped'] else ''}
{code_lines(f, config, t)}'''
    return frame(body, f'{title.title()}: {f["flights"]} flights', small, t, config, f['codes'],
                 f'<clipPath id="land"><path d="{land_path()}" clip-rule="evenodd"/></clipPath>'), f


# ---------------------------------------------------------------- files

def page(svg):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Flight passport</title><style>*{{margin:0}}html,body{{width:{W}px;height:{H}px;'
            f'overflow:hidden}}svg{{display:block}}</style></head><body>{svg}</body></html>')


def crop_png(data, height):
    """Cut a PNG to its first `height` rows. Browsers differ in how much of the window they capture."""
    at, width, rows, raw, head = 8, 0, 0, b'', None
    while at < len(data):
        size, kind = struct.unpack('>I4s', data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        if kind == b'IHDR':
            head = bytearray(body)
            width, rows, depth, color = struct.unpack('>IIBB', body[:10])
            if body[12]:
                raise CardError('interlaced screenshot')
        elif kind == b'IDAT':
            raw += body
        at += size + 12
    if rows < height:
        raise CardError(f'screenshot is only {rows} rows high')
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    stride = 1 + (width * channels * depth + 7) // 8
    pixels = zlib.decompress(raw)[:stride * height]
    head[4:8] = struct.pack('>I', height)
    chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    return data[:8] + chunk(b'IHDR', bytes(head)) + chunk(b'IDAT', zlib.compress(pixels, 9)) + chunk(b'IEND', b''), width


def devtools(binary, html_path, method, size=None, timeout=60, **params):
    """Open a page over the browser's DevTools pipe and return the bytes `method` makes of it, or None where there is no pipe.

    The size is exact and the fonts are certain to be loaded, which command-line screenshots do not promise.
    `size` is (width, height, scale) in pixels.
    """
    if os.name != 'posix':
        return None
    import fcntl
    import select
    to_child, from_child = os.pipe(), os.pipe()

    def wire():  # the browser reads commands on descriptor 3 and answers on 4
        a = fcntl.fcntl(to_child[0], fcntl.F_DUPFD_CLOEXEC, 10)
        b = fcntl.fcntl(from_child[1], fcntl.F_DUPFD_CLOEXEC, 10)
        os.dup2(a, 3)
        os.dup2(b, 4)
    deadline, buffer, number = time.monotonic() + timeout, b'', 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        process = subprocess.Popen([binary, '--headless', '--disable-gpu', '--no-sandbox', '--hide-scrollbars', '--no-first-run',
                                    '--remote-debugging-pipe', f'--user-data-dir={profile}', 'about:blank'],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=False, preexec_fn=wire)
        os.close(to_child[0])
        os.close(from_child[1])

        def wait_for(match):
            nonlocal buffer
            while True:
                while b'\0' in buffer:
                    line, buffer = buffer.split(b'\0', 1)
                    message = json.loads(line)
                    if match(message):
                        if 'error' in message:
                            raise CardError(message['error'].get('message', 'browser error'))
                        return message.get('result') or {}
                left = deadline - time.monotonic()
                if left <= 0 or not select.select([from_child[0]], [], [], left)[0]:
                    raise CardError('the browser did not answer in time')
                block = os.read(from_child[0], 1 << 20)
                if not block:
                    raise CardError('the browser closed early')
                buffer += block

        def call(name, session=None, **options):
            nonlocal number
            number += 1
            message = {'id': number, 'method': name, 'params': options, **({'sessionId': session} if session else {})}
            os.write(to_child[1], json.dumps(message).encode() + b'\0')
            return wait_for(lambda m, n=number: m.get('id') == n)
        try:
            tab = call('Target.createTarget', url='about:blank')['targetId']
            session = call('Target.attachToTarget', targetId=tab, flatten=True)['sessionId']
            call('Page.enable', session)
            if size:
                call('Emulation.setDeviceMetricsOverride', session, width=size[0], height=size[1], deviceScaleFactor=size[2], mobile=False)
            call('Page.navigate', session, url=Path(html_path).resolve().as_uri())
            wait_for(lambda m: m.get('method') == 'Page.loadEventFired')
            call('Runtime.evaluate', session, expression='document.fonts.ready.then(() => 1)', awaitPromise=True)
            return base64.b64decode(call(method, session, **params)['data'])
        finally:
            process.kill()
            process.wait()
            os.close(to_child[1])
            os.close(from_child[0])


def shoot_devtools(binary, html_path, png_path, scale):
    shot = devtools(binary, html_path, 'Page.captureScreenshot', (W, H, scale), format='png')
    data, width = crop_png(shot, H * scale) if shot else (None, None)
    if width != W * scale:
        return False
    Path(png_path).write_bytes(data)
    return True


def shoot_chrome(binary, html_path, png_path, scale):
    """Plain --screenshot, for systems without the DevTools pipe."""
    with tempfile.TemporaryDirectory() as tmp:
        shot = Path(tmp) / 'card.png'
        # The window is taller than the card because some versions count browser chrome in its height.
        command = [binary, '--headless', '--disable-gpu', '--no-sandbox', '--hide-scrollbars', f'--force-device-scale-factor={scale}',
                   f'--window-size={W},{H + 200}', '--virtual-time-budget=4000', f'--user-data-dir={tmp}/profile', f'--screenshot={shot}', Path(html_path).resolve().as_uri()]
        subprocess.run(command, capture_output=True, text=True, timeout=60)
        if not shot.exists():
            return False
        data, width = crop_png(shot.read_bytes(), H * scale)
        if width != W * scale:
            return False
        Path(png_path).write_bytes(data)
        return True


def shoot_playwright(html_path, png_path, scale):
    try:
        from playwright.sync_api import sync_playwright  # optional
    except ImportError:
        return False
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page(viewport={'width': W, 'height': H}, device_scale_factor=scale)
        tab.goto(Path(html_path).resolve().as_uri())
        tab.evaluate('document.fonts.ready')
        tab.screenshot(path=str(png_path))
        browser.close()
    return True


def save_png(svg, png_path, scale=2):
    """Write the PNG; returns the engine used, or None when no browser could do it."""
    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / 'card.html'
        html_path.write_text(page(svg), encoding='utf-8')
        chrome = find_chrome()
        for name, attempt in (('chrome', lambda: bool(chrome) and shoot_devtools(chrome, html_path, png_path, scale)),
                              ('chrome --screenshot', lambda: bool(chrome) and shoot_chrome(chrome, html_path, png_path, scale)),
                              ('playwright', lambda: shoot_playwright(html_path, png_path, scale))):
            try:
                if attempt():
                    return name
            except Exception as error:  # a broken browser must not lose the card
                print(f'{name} could not make the picture: {(str(error).splitlines() or [repr(error)])[0]}', file=sys.stderr)
    return None


def run(args, drawing):
    """Read the summary and settings, draw, print the list behind the numbers and write the file."""
    kind = args.out.suffix.lower()
    if kind not in ('.png', '.html', '.svg'):
        sys.exit('--out must end in .png, .html or .svg')
    try:
        summary = json.loads(args.summary.read_text(encoding='utf-8'))
        config = load_config(json.loads(args.config.read_text(encoding='utf-8')) if args.config else {}, args.config.parent if args.config else '.')
        svg, f, *extra = drawing(summary, config)
    except OSError as error:
        sys.exit(f'Could not read {error.filename}: {error.strerror}')
    except json.JSONDecodeError as error:
        sys.exit(f'Not valid JSON (line {error.lineno}): {error.msg}')
    except CardError as error:
        sys.exit(f'Card problem: {error}')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    print('\n'.join([details(f, config)] + [line for lines in extra for line in lines]))
    if kind == '.png':
        engine = save_png(svg, args.out, args.scale)
        if not engine:
            fallback = args.out.with_suffix('.html')
            fallback.write_text(page(svg), encoding='utf-8')
            sys.exit(f'No browser found for the PNG (Chrome, Chromium, Edge or Playwright). The card is at {fallback}: open it at {W}x{H} and take a screenshot.')
    else:
        args.out.write_text(page(svg) if kind == '.html' else svg, encoding='utf-8')
    print(f'Card: {args.out}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('summary', type=Path)
    parser.add_argument('--out', required=True, type=Path, help='.png, .html or .svg')
    parser.add_argument('--config', type=Path, help='JSON with name, portrait, subtitle, units and privacy settings')
    parser.add_argument('--theme', choices=list(PALETTES), default='atlas')
    parser.add_argument('--scale', type=int, choices=(1, 2, 3), default=2, help='PNG pixels per layout pixel (default 2: 2160x3840)')
    args = parser.parse_args()
    run(args, lambda summary, config: draw(summary, config, args.theme))


if __name__ == '__main__':
    main()
