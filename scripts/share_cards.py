#!/usr/bin/env python3
"""Draw the other phone-sized pictures: countries map, globe, one trip, and years side by side.

  python3 share_cards.py countries summary.json --out my-countries.png --config card.json
  python3 share_cards.py globe     summary.json --out my-globe.png
  python3 share_cards.py trip      summary.json --out my-trip.png --trip trip-3
  python3 share_cards.py years     summary.json --out my-years.png

They share the Flight Passport's page, fonts, colours, settings and privacy rules (see passport_card.py
and references/designs.md), and take the same summary from analyze.py, so every picture agrees with
the report. `trip` needs --trip only when the summary holds more than one trip; without it, the
script lists them. The plain-text list behind each picture is printed for the reply to the person.

Stdlib only apart from the optional browser for PNG.
"""
import argparse
import base64
import json
import math
import re
import sys
from pathlib import Path

import passport_card as pc
from airports import lookup
from layouts import globe_centers, orthographic, endpoints
from passport_card import (CB, CT, FOLD, KIT, LX, MILES, MONTHS, PALETTES, PLANE, RX, CardError, esc, fit, flight_time, text_width)
from places import country_name
from render_report import arc, coordinates

CARDS = ('countries', 'globe', 'trip', 'years')
MAX_TRIP_LEGS, MAX_YEARS = 20, 24
WIDE = (72, 322, 936, 578)                      # map window on the trip card: x, y, width, height


# ---------------------------------------------------------------- shared pieces

def text(x, y, value, size, color, weight=600, anchor='start', spacing=0):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:.1f}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}"'
            + (f' letter-spacing="{spacing}"' if spacing else '') + f' xml:space="preserve">{esc(value)}</text>')


def value_line(x, y, pairs, size, room, t):
    """Big number with its small unit, shrunk to the room it has."""
    width = lambda s: sum(text_width(a, s, 700, -1) + text_width(b, s * .62, 400) for a, b in pairs)
    size = min(size, size * room / max(1, width(size)))
    spans = ''.join(f'{esc(a)}<tspan font-weight="400" font-size="{size * .62:.1f}" letter-spacing="0">{esc(b)}</tspan>' for a, b in pairs)
    return f'<text x="{x - 2:.1f}" y="{y}" font-size="{size:.1f}" font-weight="700" fill="{t["ink"]}" letter-spacing="-1" xml:space="preserve">{spans}</text>'


def distance(km, units):
    return f'{round(km * (MILES if units == "mi" else 1)):,}', ' ' + units


def one(n, word, many=None):
    return word if n == 1 else many or word + 'S'


def spent(minutes):
    a, b = flight_time(minutes)
    return [(a[0], f' {a[1]} '), (b[0], f' {b[1]}')]


def heading(title, sub, t, y=1046, room=RX - LX - 134):
    title, size = fit(title, 54, room, 700, .3, 26)
    sub, small = fit(sub, 30, room - 46, 600, 1, 17)
    return (text(LX - 2, y, title, size, t['label'], 700, spacing=.3)
            + f'<path transform="translate({LX + 14} {y + 37}) scale(1.35)" d="{PLANE}" fill="{t["faint"]}"/>' + text(LX + 42, y + 48, sub, small, t['faint'], 600, spacing=1))


def stamp(t, y=1056):
    """The round plane stamp in the corner (the card's place for a portrait when none is given)."""
    x = RX - 52
    return (f'<g fill="none" stroke="{t["label"]}" opacity=".8"><circle cx="{x}" cy="{y}" r="50" stroke-width="2.6"/><circle cx="{x}" cy="{y}" r="42" '
            f'stroke-width="1.6" stroke-dasharray="0 6" stroke-linecap="round"/></g><path transform="translate({x} {y}) rotate(-35) scale(2.6)" d="{PLANE}" fill="{t["label"]}" opacity=".85"/>')


def corner(config, t, y=1056):
    if not config.get('portrait'):
        return stamp(t, y)
    focus = 'xMidYMin' if config.get('portrait_focus') == 'top' else 'xMidYMid'
    return (f'<g transform="translate(0 {y - 1056})"><g clip-path="url(#face)"><image x="{RX - 104}" y="1004" width="104" height="104" preserveAspectRatio="{focus} slice" '
            f'href="data:{pc.image_type(config["portrait"])};base64,{pc._b64(config["portrait"])}"/></g></g>')


def flag(code, x, y, d, flags, t, opacity=1):
    picture = flags.get('XK' if code == 'KS' else code)
    if picture:
        data = base64.b64encode(picture.encode()).decode()
        return f'<image opacity="{opacity}" x="{x:.1f}" y="{y - d / 2:.1f}" width="{d:.1f}" height="{d:.1f}" href="data:image/svg+xml;base64,{data}"/>'
    return (f'<circle cx="{x + d / 2:.1f}" cy="{y:.1f}" r="{d / 2:.1f}" fill="{t["faint"]}"/>'
            + text(x + d / 2, y + d * .15, code, d * .42, t['paper'][1], 700, 'middle'))


def quiet(f):
    """Airports, cities and countries whose name or code is printed nowhere."""
    groups = (f['left_out'], f['played_down'])
    return ({a for g in groups for a in g['airports']}, {c for g in groups for c in g['cities']}, {c for g in groups for c in g['countries']})


def city_of(code):
    return (lookup(code) or {}).get('city') or code


def labels(points, t, box, size=24, taken=()):
    """Names beside dots, each in the first free spot around its dot; one that fits nowhere is left out."""
    placed = [(x - 9, y - 9, x + 9, y + 9) for x, y, _ in points] + list(taken)
    out, missed = [], []
    for i, (x, y, name) in enumerate(points):
        if not name:
            continue
        w, h = text_width(name, size, 600), size * .8
        near = ((13, h * .42, 'start'), (-13, h * .42, 'end'), (0, -15, 'middle'), (0, 15 + h, 'middle'), (11, -11, 'start'), (-11, -11, 'end'),
                (11, h + 10, 'start'), (-11, h + 10, 'end'))
        far = tuple((a * 2.1, b * 2.1 if b > h or b < 0 else b, s) for a, b, s in near[2:])
        for dx, dy, anchor in near + far:
            left = x + dx - (w if anchor == 'end' else w / 2 if anchor == 'middle' else 0)
            spot = (left - 3, y + dy - h - 2, left + w + 3, y + dy + 4)
            inside = spot[0] >= box[0] and spot[2] <= box[2] and spot[1] >= box[1] and spot[3] <= box[3]
            if inside and not any(a < spot[2] and c > spot[0] and b < spot[3] and d > spot[1] for j, (a, b, c, d) in enumerate(placed) if j != i):
                placed.append(spot)
                out.append(f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="{anchor}">{esc(name)}</text>')
                break
        else:
            missed.append(name)
    return (f'<g font-size="{size}" font-weight="600" fill="{t["ink"]}" stroke="{t["paper"][1]}" stroke-width="5" stroke-linejoin="round" '
            f'paint-order="stroke">{"".join(out)}</g>'), missed


# ---------------------------------------------------------------- globe

def rim(points, center, cx, cy, r):
    """A closed shape on the globe; points behind the horizon slide to its edge. None when all of it is hidden."""
    seen, out = False, []
    for lon, lat in points:
        x, y, z = orthographic(lon, lat, *center)
        if z < 0:
            length = math.hypot(x, y) or 1
            x, y = x / length, y / length
        else:
            seen = True
        out.append(f'{cx + r * x:.1f} {cy + r * y:.1f}')
    return 'M' + 'L'.join(out) + 'Z' if seen else None


def dense(ring, step=3):
    for a, b in zip(ring, ring[1:]):
        n = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / step))
        for i in range(n):
            yield a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n


def line(points, center, cx, cy, r):
    """An open line on the near side of the globe."""
    out, drawing = '', False
    for lon, lat in points:
        x, y, z = orthographic(lon, lat, *center)
        if z < 0:
            drawing = False
            continue
        out += f'{"L" if drawing else "M"}{cx + r * x:.1f} {cy + r * y:.1f}'
        drawing = True
    return out


def globe(name, center, cx, cy, r, f, t, weight=3, dot=7, clip=None, grid=15, by_land=()):
    """One view of the Earth with the routes and airports on it. `clip` is a window for close-ups."""
    at = [orthographic(*p, *center) for p in f['airports'].values() if p]
    dot = pc.dot_size([(r * x, r * y) for x, y, z in at if z > .02], dot, 3)
    shade = pc.mix((t['paper'][1], t['map'][4]), .22, 0, 1)
    land = ''.join(filter(None, (rim(dense(ring), center, cx, cy, r) for poly in pc.polygons() for ring in poly)))
    lines = ''.join(line([(lon, lat) for lat in range(-88, 89, 2)], center, cx, cy, r) for lon in range(-180, 180, grid))
    lines += ''.join(line([(lon, lat) for lon in range(-180, 181, 2)], center, cx, cy, r) for lat in range(-75, 90, grid))
    routes = ''.join(line(arc(*p, steps=160), center, cx, cy, r) for p in f['pairs'].values())
    dots, seen = [], []
    for code, p in f['airports'].items():
        if p:
            x, y, z = orthographic(*p, *center)
            if z > EDGE:
                seen.append((code, cx + r * x, cy + r * y))
                dots.append(f'<circle cx="{cx + r * x:.1f}" cy="{cy + r * y:.1f}" r="{dot}"/>')
    window = clip or f'<circle cx="{cx}" cy="{cy}" r="{r}"/>'
    reach = r if not clip else 480
    hatch = ''.join(f'<circle cx="{cx - reach * .55:.0f}" cy="{cy - reach * .9:.0f}" r="{20 + i * 6.1:.1f}"/>' for i in range(int(reach * 2.9 / 6.1)))
    return (f'<defs><clipPath id="{name}"><path d="{land}" clip-rule="evenodd"/></clipPath><clipPath id="{name}w">{window}</clipPath>'
            f'<radialGradient id="{name}s" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="{t["paper"][4]}"/><stop offset=".55" stop-color="{shade}"/>'
            f'<stop offset="1" stop-color="{pc.mix((t["paper"][1], t["map"][3]), .5, 0, 1)}"/></radialGradient></defs>'
            f'<g clip-path="url(#{name}w)"><circle cx="{cx}" cy="{cy}" r="{r}" fill="{shade if clip else f"url(#{name}s)"}"/>'
            f'<path d="{lines}" fill="none" stroke="{t["wave"]}" stroke-width="1.2" opacity=".6"/>'
            f'<g clip-path="url(#{name})"><circle cx="{cx}" cy="{cy}" r="{r}" fill="{t["paper"][1]}" opacity=".75"/><g fill="none" stroke="url(#map)" stroke-width="3.1">{hatch}</g></g>'
            f'<path d="{land}" fill="none" stroke="{t["map"][3]}" stroke-width="1.1" opacity=".6"/>'
            f'<path class="routes" d="{routes}" fill="none" stroke="{t["route"]}" stroke-width="{weight}" stroke-linejoin="round" opacity=".88"/>'
            + (f'<path class="ground" d="{"".join(line(arc(a[1], a[0], b[1], b[0]), center, cx, cy, r) for a, b in by_land)}" fill="none" stroke="{t["note"]}" stroke-width="{weight}" stroke-dasharray="0 9" stroke-linecap="round"/>' if by_land else '') +
            f'<g class="airports" fill="{t["dot"]}" stroke="{t["dot_edge"]}" stroke-width="{dot * .31:.1f}">{"".join(dots)}</g></g>'
            + ('' if clip else f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["map"][3]}" stroke-width="2.4" opacity=".8"/>')), seen


EDGE = .02  # an airport this close to the rim of a globe cannot be seen


def draw_globe(summary, config, t, f):
    units, names = config.get('units', 'km'), quiet(f)[0]
    if not any(f['airports'].values()):
        raise CardError('no airport in this period has a position, so there is no globe to draw')
    used = {}
    legs = [l for l in summary['included_legs'] if not {l['origin'], l['destination']} & set(f['left_out']['airports'])]
    for leg in legs:
        for side in ('origin', 'destination'):
            used[leg[side]] = used.get(leg[side], 0) + 1
    points = {c: p for c, p in endpoints(legs).items()} or {c: p for c, p in f['airports'].items() if p}
    (first, second), _ = globe_centers(legs, points)
    first = (first[0], max(-38, min(48, first[1])))
    hidden = [c for c, p in f['airports'].items() if p and orthographic(*p, *first)[2] <= EDGE]
    # The main view was moved off the pole, so make sure that the small globe shows all that it hides now.
    worst = lambda center: min(orthographic(*f['airports'][c], *center)[2] for c in hidden)
    if hidden and worst(second) <= EDGE:
        second = max([(lon, lat) for lon in range(-180, 180, 10) for lat in range(-80, 81, 10)], key=worst)
    lost = [c for c in hidden if orthographic(*f['airports'][c], *second)[2] <= EDGE]
    title = str(config.get('title') or f'{pc.period_title(f["start"], f["end"])} ON THE GLOBE')
    who = str(config.get('name') or '').strip()
    cx, cy, r = 540, 874, 404
    busy = len(f['pairs'])
    main, seen = globe('g1', first, cx, cy, r, f, t, 3.4 if busy <= 60 else 2.3, 8 if busy <= 60 else 5.6)
    order = sorted((s for s in seen if s[0] not in names), key=lambda s: -used.get(s[0], 0))
    shown = {s[0] for s in order[:26]}
    tags, _ = labels([(x, y, code if code in shown else '') for code, x, y in sorted(seen, key=lambda s: -used.get(s[0], 0))], t, (cx - r, cy - r, cx + r, cy + r), 21)
    inset = ''
    if hidden:
        small, far = globe('g2', second, 888, 1318, 104, f, t, 2, 4.4, grid=30)
        far, _ = labels([(x, y, code if code in hidden and code not in names else '') for code, x, y in far], t, (770, 1200, 1006, 1428), 17)
        inset = f'<circle cx="888" cy="1318" r="113" fill="{t["paper"][1]}"/>' + small + far + text(888, 1446, 'THE OTHER SIDE', 19, t['note'], 600, 'middle', 1.5)
    dist = distance(f['km'], units)
    lap, *_ = pc.compare(f['km'])
    cols = [(LX, one(f['flights'], 'FLIGHT'), [(f'{f["flights"]:,}', '')]), (300, 'DISTANCE', [dist] if f['mapped'] else [('–', '')]),
            (648, 'AROUND THE EARTH', [(lap, ' times')] if f['mapped'] else [('–', '')])]
    numbers = ''.join(text(x, 1506, n, 32, t['label'], 600, spacing=.6) + value_line(x, 1574, v, 66, room, t) for (x, n, v), room in zip(cols, (185, 320, 340)))
    if f['mapped'] < f['flights']:
        numbers += text(300, 1600, f'{f["mapped"]} of {f["flights"]} flights measured', 19, t['note'], 400)
    counts = f'{len(f["countries"])} {one(len(f["countries"]), "country", "countries")}, {len(f["cities"])} {one(len(f["cities"]), "city", "cities")}, {len(f["airports"])} {one(len(f["airports"]), "airport", "airports")}'
    flags, _ = pc.flag_rows(f, t, pc._json('flags.json'))
    body = (pc.top_row(f['homes'], t) + heading(title, who.upper() if who and pc.is_latin(who) else who or counts.upper(), t, 384, RX - LX)
            + main + tags + inset + numbers + (text(LX, 1632, counts, 29, t['note'], 400) if who else '')
            + f'<g class="flags" transform="translate(0 {832 if who else 812})">{flags}</g>' + pc.code_lines(f, config, t))
    lines = [f'Hidden from the main view, shown in the small globe: {", ".join(sorted(set(hidden) - set(lost) - names))}'] if set(hidden) - set(lost) - names else []
    if set(lost) - names:
        lines.append(f'On neither globe, so name them in the reply: {", ".join(sorted(set(lost) - names))}')
    return body, title, False, '', lines


# ---------------------------------------------------------------- countries

def country_shapes():
    for feature in json.loads((pc.ASSETS / 'world-countries.geojson').read_text(encoding='utf-8'))['features']:
        geom = feature['geometry']
        out = ''
        for poly in ([geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']):
            lons = [q[0] for q in poly[0]]
            if min(q[1] for q in poly[0]) < -60:
                continue
            shift = 360 if min(lons) < pc.LON0 and max(lons) < -150 else 0
            for ring in poly:
                out += 'M' + ' '.join(f'{pc.MX0 + (lon + (shift or (360 if lon < pc.LON0 else 0)) - pc.LON0) * pc.SCALE:.1f} {pc.map_y(max(lat, -56)):.1f}' for lon, lat, *_ in ring) + 'Z'
        if out:
            yield feature['properties'].get('iso_a2'), out


def name_grid(f, t, top, bottom):
    """Every country with its flag, in as many columns as the list needs; cities while there is room."""
    _, low_cities, low = quiet(f)
    items, flags, n = sorted(f['countries'], key=lambda c: pc.ascii_name(c['name'])), pc._json('flags.json'), len(f['countries'])
    columns = next((c for most, c in ((7, 1), (16, 2), (33, 3), (64, 4)) if n <= most), 5)
    rows = math.ceil(n / columns)
    step = min((bottom - top) / rows, {1: 96, 2: 82, 3: 62}.get(columns, 46))
    width = (RX - LX) / columns
    d = min(step * .78, {1: 62, 2: 54, 3: 42}.get(columns, 30))
    size = min({1: 40, 2: 34, 3: 28, 4: 23}.get(columns, 19), step * .62)
    top += max(0, (bottom - top - rows * step) / 2) * (.5 if columns > 1 else .35)
    out = []
    for i, c in enumerate(items):
        x, y = LX + i // rows * width, top + (i % rows + .5) * step
        out.append(flag(c['country'], x, y, d, flags, t))
        if c['country'] in low:
            continue
        room, left = width - d - 30, x + d + size * .5
        cities = [k['city'] for k in f['cities'] if k['country'] == c['country'] and k['city'] not in low_cities]
        name, s = fit(c['name'], size, room, 600, 0, size * .78)
        if columns <= 2 and cities:
            small = min(22, size * .62)
            while len(cities) > 1 and text_width(', '.join(cities), small, 400) > room:
                cities = cities[:-2] + [f'+{int(cities[-1][1:]) + 1 if cities[-1].startswith("+") and cities[-1][1:].isdigit() else 2}']
            line_, _ = fit(', '.join(cities), small, room, 400, 0, 13)
            out.append(text(left, y - size * .06, name, s, t['ink'], 600) + text(left, y + size * .74, line_, small, t['note'], 400))
        else:
            out.append(text(left, y + s * .34, name, s, t['ink'], 600))
    return ''.join(out)


def draw_countries(summary, config, t, f):
    n = len(f['countries'])
    if not n:
        raise CardError('no country counts as visited in this period, so there is no countries picture to draw')
    visited, passed = {c['country'] for c in f['countries']}, {c['country'] for c in f['transit']}
    low = quiet(f)[2]
    fills, large = {True: [], False: [], None: []}, set()
    for code, d in country_shapes():
        xy = [float(v) for v in re.findall(r'-?[\d.]+', d)]
        if max(max(xy[::2]) - min(xy[::2]), max(xy[1::2]) - min(xy[1::2])) > 17:
            large.add(code)
        fills[True if code in visited else False if code in passed else None].append(d)
    dots, halos = [], {}
    for c in f['cities']:
        ref = lookup((c.get('airports') or [None])[0]) or c
        if isinstance(ref.get('lat'), (int, float)) and isinstance(ref.get('lon'), (int, float)):
            dots.append((pc.map_x(ref['lon']), pc.map_y(ref['lat'])))
            if c['country'] not in large:  # too small to see filled in: a patch of its color stands in for it
                halos.setdefault(c['country'], dots[-1])
    r = pc.dot_size(dots, 4.6 if len(dots) <= 60 else 3.8, 2.8)
    title = str(config.get('title') or f'{n} {one(n, "COUNTRY", "COUNTRIES")}')
    period = pc.period_title(f['start'], f['end'])
    sub = f'{period} · {len(f["cities"])} {one(len(f["cities"]), "CITY", "CITIES")}' + (f' · {len(passed)} MORE IN TRANSIT' if passed else '')
    named = [c['name'] for c in f['transit'] if c['country'] not in low]
    transit = ''
    bottom = 1772
    if named:
        line_, s = fit('Only changed planes in ' + ', '.join(named), 23, RX - LX, 400, 0, 17)
        transit, bottom = text(LX, 1768, line_, s, t['note'], 400), 1732
    body = (pc.top_row(f['homes'], t)
            + f'<g stroke="{t["paper"][1]}" stroke-width="1" stroke-linejoin="round" fill-rule="evenodd"><path d="{"".join(fills[None])}" fill="{t["wave"]}" opacity=".55"/>'
            f'<path d="{"".join(fills[False])}" fill="url(#map)" opacity=".42"/><path class="visited" d="{"".join(fills[True])}" fill="url(#strong)"/></g>'
            + '<g fill="url(#strong)" opacity=".55">' + ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11"/>' for x, y in halos.values()) + '</g>'
            + pc.dotted_name(config.get('name'), t, 880)
            + f'<g class="airports" fill="{t["dot"]}" stroke="{t["dot_edge"]}" stroke-width="{r * .31:.1f}">' + ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}"/>' for x, y in dots) + '</g>'
            + heading(title, sub, t) + corner(config, t) + name_grid(f, t, 1136, bottom) + transit + pc.code_lines(f, config, t))
    # Stronger than the passport's map: the fill alone has to say "been there".
    deep = [pc.mix((c, t['label']), .34, 0, 1) for c in t['map']]
    strong = ''.join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip((0, .17, .3, .52, .72, .92, 1), deep))
    defs = f'<radialGradient id="strong" gradientUnits="userSpaceOnUse" cx="130" cy="380" r="980">{strong}</radialGradient>'
    return body, title, True, defs, []


# ---------------------------------------------------------------- one trip

def find_trip(summary, wanted):
    trips = summary.get('trips') or []
    if wanted:
        hit = next((x for x in trips if x['id'] == wanted or x['id'] == f'trip-{wanted}'), None)
        if not hit:
            raise CardError(f'there is no {wanted} here. Trips: {trip_list(trips)}')
        return hit
    if len(trips) == 1:
        return trips[0]
    raise CardError(f'this summary holds {len(trips)} trips; choose one with --trip. Trips: {trip_list(trips)}' if trips else 'there is no trip in this summary')


def trip_list(trips):
    return '; '.join(f'{x["id"]} {x["start_date"]} to {x["end_date"]} ' + '-'.join(x['route']) for x in trips)


def day(value, year=False):
    y, m, d = (int(v) for v in str(value)[:10].split('-'))
    return f'{d} {MONTHS[m - 1]}' + (f' {y}' if year else '')


def duration(minutes):
    return f'{minutes // 60} h {minutes % 60:02d} m' if minutes is not None else 'time unknown'


def trip_summary(summary, trip):
    """The same summary cut down to one trip, so every number on the card belongs to it."""
    ids = set(trip['leg_ids'])
    legs = [l for l in summary['included_legs'] if l['id'] in ids]
    homes = set(summary.get('home_airports') or [])
    stays = trip.get('stays') or []
    visited = list(dict.fromkeys(c for c in [s['country'] for s in stays] + (trip.get('countries') or []) if c))
    known = set(visited)
    touched = {l[s + '_country'] for l in legs for s in ('origin', 'destination') if l.get(s + '_country') and l[s] not in homes}
    minutes = [l['scheduled_minutes'] for l in legs if l['scheduled_minutes'] is not None]
    km = [l['estimated_distance_km'] for l in legs if l['estimated_distance_km'] is not None]
    countries = [{'country': c, 'name': country_name(c)} for c in visited]
    home_countries = {(lookup(h) or {}).get('country') for h in homes}
    return {**summary, 'report': {**summary['report'], 'start_date': trip['start_date'], 'end_date': trip['end_date'], 'as_of': max(str(summary['report']['as_of'])[:10], trip['end_date'])},
            'included_legs': legs, 'home_airports': [h for h in summary.get('home_airports') or [] if any(h in (l['origin'], l['destination']) for l in legs)],
            'places': {'countries': countries, 'cities': [{**s, 'airports': s.get('airports') or []} for s in stays],
                       'transit_only_countries': [{'country': c, 'name': country_name(c)} for c in sorted(touched - known - home_countries)]},
            'ground_segments': [g for g in summary.get('ground_segments') or [] if g.get('after_id') in ids and g.get('before_id') in ids],
            'metrics': {**summary['metrics'], 'flight_count': len(legs), 'scheduled_minutes': sum(minutes), 'known_duration_count': len(minutes),
                        'estimated_distance_km': round(sum(km)), 'mapped_flight_count': len(km), 'open_trip_count': int(any(x in ('outbound_missing', 'return_missing', 'gap') for x in [trip['status'], *trip.get('flags', [])]))}}


def close_up(f, t, names, taken=(), by_land=()):
    """Map window fitted to the trip: a curved close-up, or the flat world map when the trip goes too far round."""
    pts = [q for p in f['pairs'].values() for q in arc(*p, steps=40)] or [p for p in f['airports'].values() if p]
    x0, y0, w, h = WIDE
    window = f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="26"/>'
    tag = lambda code: '' if code in names else city_of(code)
    vector = [0.0, 0.0, 0.0]
    for lon, lat in pts:
        a, b = math.radians(lon), math.radians(lat)
        vector = [v + q for v, q in zip(vector, (math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b)))]
    size = math.sqrt(sum(v * v for v in vector))
    center = (math.degrees(math.atan2(vector[1], vector[0])), math.degrees(math.asin(vector[2] / size))) if pts and size / len(pts) > .3 else None
    for _ in range(12 if center else 0):  # centre the drawn extent, not the average
        flat = [orthographic(*q, *center) for q in pts]
        if min(q[2] for q in flat) < .2:
            center = None
            break
        dx, dy = (max(q[0] for q in flat) + min(q[0] for q in flat)) / 2, (max(q[1] for q in flat) + min(q[1] for q in flat)) / 2
        center = ((center[0] + math.degrees(dx) / max(.2, math.cos(math.radians(center[1]))) + 180) % 360 - 180, max(-85, min(85, center[1] - math.degrees(dy))))
    if not center:
        routes = ''.join(pc.route_path(p) for p in f['pairs'].values())
        seen = [(c, pc.map_x(p[0]), pc.map_y(p[1])) for c, p in f['airports'].items() if p]
        world = (f'<g transform="translate(0 24)"><g clip-path="url(#land)" opacity=".82" fill="none" stroke="url(#map)" stroke-width="2.15">{pc.HATCH}</g>'
                 f'<path class="routes" d="{routes}" fill="none" stroke="{t["route"]}" stroke-width="3" opacity=".85"/><g class="airports" fill="{t["dot"]}" stroke="{t["dot_edge"]}" '
                 f'stroke-width="2.2">' + ''.join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7"/>' for _, x, y in seen) + '</g>')
        tags, missed = labels([(x, y, tag(c)) for c, x, y in seen], t, (60, 330, 1020, 880), 22, [(a, b - 24, c, d - 24) for a, b, c, d in taken])
        return world + tags + '</g>', f'<clipPath id="land"><path d="{pc.land_path()}" clip-rule="evenodd"/></clipPath>', missed
    flat = [orthographic(*q, *center) for q in pts]
    wide, high = max(q[0] for q in flat) - min(q[0] for q in flat), max(q[1] for q in flat) - min(q[1] for q in flat)
    r = max(330, min(1900, (w - 250) / max(wide, 1e-6), (h - 130) / max(high, 1e-6)))
    drawing, seen = globe('g1', center, x0 + w / 2, y0 + h / 2, round(r), f, t, 4, 8.5, window, 15 if r < 700 else 10 if r < 1300 else 5, by_land)
    tags, missed = labels([(x, y, tag(c)) for c, x, y in seen], t, (x0 + 8, y0 + 8, x0 + w - 8, y0 + h - 8), 27, taken)
    return drawing + tags + f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="26" fill="none" stroke="{t["fold"]}" stroke-width="2"/>', '', missed


def trip_title(f, config):
    _, low, _ = quiet(f)
    cities = list(dict.fromkeys(c['city'] for c in f['cities'] if c['city'] not in low))
    if config.get('title'):
        return str(config['title'])
    if not cities:
        return f'TRIP FROM {city_of(f["homes"][0]).upper()}' if f['homes'] else 'ONE TRIP'
    for n in (4, 3, 2, 1):
        if n <= len(cities) or n == 1:
            rest = len(cities) - n
            name = ', '.join(cities[:n]) + (f' +{rest}' if rest > 0 else '')
            if rest <= 0 and n > 1:
                name = ', '.join(cities[:n - 1]) + ' & ' + cities[n - 1]
            if text_width(name.upper(), 44, 700, .3) <= RX - LX - 134 or n == 1:
                return name.upper()


def draw_trip(summary, config, t, f):
    names = quiet(f)[0]
    units = config.get('units', 'km')
    flags, size = pc._json('flags.json'), 44
    picks = [c['country'] for c in f['countries']][:12]
    left = RX - 10 - len(picks) * (size * .84) - size * .16
    strip = (f'<rect x="{left - 10:.1f}" y="{862 - size / 2 - 9}" width="{len(picks) * size * .84 + size * .16 + 20:.1f}" height="{size + 18}" rx="{size / 2 + 9}" fill="{t["paper"][1]}" opacity=".92"/>'
             + ''.join(flag(c, left + i * size * .84, 862, size, flags, t) for i, c in enumerate(picks))) if picks else ''
    out_a = set(f['left_out']['airports'])
    by_land = [(f['airports'][g['from']], f['airports'][g['to']]) for g in summary.get('ground_segments') or []
               if not {g['from'], g['to']} & out_a and f['airports'].get(g['from']) and f['airports'].get(g['to'])]
    world, defs, missed = close_up(f, t, names, [(left - 14, 826, RX + 40, 900)] if picks else [], by_land)
    title = trip_title(f, config)
    first, last = summary['report']['start_date'], summary['report']['end_date']
    dates = day(first, True) if first == last else f'{day(first, first[:4] != last[:4])} – {day(last, True)}'
    who = str(config.get('name') or '').strip()
    sub = ' · '.join(filter(None, (who.upper() if pc.is_latin(who) else who, dates)))
    half = [(LX, one(f['flights'], 'FLIGHT'), [(f'{f["flights"]:,}', '')], 150), (262, 'DISTANCE', [distance(f['km'], units)] if f['mapped'] else [('–', '')], 290),
            (572, 'FLIGHT TIME', spent(f['minutes']) if f['timed'] else [('–', '')], 230), (826, one(len(f['countries']), 'COUNTRY', 'COUNTRIES'), [(str(len(f['countries'])), '')], 160) if f['countries']
            else (826, one(len(f['airports']), 'AIRPORT'), [(str(len(f['airports'])), '')], 160)]
    numbers = ''.join(text(x, 1170, n, 30, t['label'], 600, spacing=.6) + value_line(x, 1232, v, 60, room, t) for x, n, v, room in half)
    if f['timed'] < f['flights']:
        numbers += text(572, 1254, f'{f["timed"]} of {f["flights"]} flights timed', 19, t['note'], 400)
    if f['mapped'] < f['flights']:
        numbers += text(262, 1254, f'{f["mapped"]} of {f["flights"]} flights measured', 19, t['note'], 400)
    legs = summary['included_legs']
    ground = {g['after_id']: g for g in summary.get('ground_segments') or []}
    rows = [(leg, ground.get(leg['id'])) for leg in legs]
    shown = rows[:MAX_TRIP_LEGS]
    top, bottom = 1262, 1772
    units_ = len(shown) + .45 * sum(bool(g) for _, g in shown)
    step = min(98, (bottom - top) / units_)
    roomy = step >= 60
    code = min(44, step * .72)
    y, out = top, []
    for leg, by in shown:
        mid = y + step / 2
        show = lambda c: '···' if c in names else c
        a, b = show(leg['origin']), show(leg['destination'])
        air = '' if leg.get('airline') in (None, 'Unknown airline') or f['private_airline'](leg['airline'], leg.get('operating_flight')) else leg['airline']
        base = mid + code * (.2 if roomy else .35)
        out.append(f'<path d="M{LX} {y:.1f}H{RX}" stroke="{t["fold"]}" stroke-width="1.4"/>' + text(LX, base, day(leg['departure_date']), min(27, step * .55), t['note'], 600)
                   + text(222, base, a, code, t['ink'], 700) + text(560, base, b, code, t['ink'], 700, 'end')
                   + f'<path d="M{222 + text_width(a, code, 700) + 16:.1f} {base - code * .34:.1f}H{560 - text_width(b, code, 700) - 16:.1f}" stroke="{t["route"]}" stroke-width="3" stroke-dasharray="0 9" stroke-linecap="round"/>'
                   + f'<path transform="translate(391 {base - code * .34:.1f}) scale({code / 29:.2f})" d="{PLANE}" fill="{t["dot"]}"/>')
        if roomy:
            small = min(21, step * .25)
            under = lambda c: '' if c in names else fit(city_of(c), small, 158, 400, 0, 14)[0]
            out.append(text(222, base + small * 1.25, under(leg['origin']), small, t['note'], 400) + text(560, base + small * 1.25, under(leg['destination']), small, t['note'], 400, 'end'))
            line_, s = fit(air, 27, RX - 612, 600, 0, 18)
            out.append(text(612, base - (small * .1), duration(leg['scheduled_minutes']), min(32, code * .78), t['ink'], 600) + text(612, base + small * 1.25, line_, min(s, small + 2), t['note'], 400))
        else:
            s = min(25, step * .55)
            out.append(text(612, base, duration(leg['scheduled_minutes']), s, t['ink'], 600) + text(770, base, fit(air, s, RX - 770, 400, 0, 12)[0], s, t['note'], 400))
        y += step
        if by:
            how = str(by.get('mode') or 'ground').replace('_', ' ')
            how = 'ground' if f['private_words'].search(how) else how
            way = ' '.join(filter(None, (how, 'from', city_of(by['from']) if by['from'] not in names else '···', 'to', city_of(by['to']) if by['to'] not in names else '···')))
            out.append(text(222, y + step * .28, fit('by ' + way, min(23, step * .3), RX - 222, 400, 0, 12)[0], min(23, step * .3), t['faint'], 600))
            y += step * .45
    if len(rows) > len(shown):
        out.append(text(RX, bottom + 14, f'+{len(rows) - len(shown)} more flights', 20, t['note'], 400, 'end'))
    body = (pc.top_row(f['homes'], t) + world + f'<g class="flags">{strip}</g>' + heading(title, sub, t) + corner(config, t) + numbers + ''.join(out) + pc.code_lines(f, config, t))
    return body, title, True, defs, [f'Not named on the map for lack of room: {", ".join(missed)}'] if missed else []


# ---------------------------------------------------------------- years

def year_rows(summary, f):
    """Numbers per calendar year, with what stays private taken out of the place counts."""
    out_c, out_a = set(f['left_out']['countries']), set(f['left_out']['airports'])
    rows, met = [], set()
    for a in summary.get('annual') or []:
        if 'countries' not in a:
            raise CardError('this summary was made by an older analyze.py; run analyze.py again')
        here = [c for c in a['countries'] if c not in out_c]
        legs = [l for l in summary['included_legs'] if l['departure_date'].startswith(str(a['year']))]
        pairs = {}
        for l in legs:
            p = coordinates(l)
            if p and not {l['origin'], l['destination']} & out_a:
                pairs.setdefault(tuple(sorted((l['origin'], l['destination']))), p)
        rows.append({'year': a['year'], 'flights': a['flights'], 'minutes': a['minutes'], 'km': a['distance_km'], 'countries': len(here), 'new': len(set(here) - met) if met or rows else None,
                     'untimed': a['unknown_duration_count'], 'unmapped': a['unmapped_flight_count'], 'pairs': pairs,
                     'part': (f['start'][:4] == str(a['year']) and f['start'][5:10] != '01-01') or (f['end'][:4] == str(a['year']) and f['end'][5:10] != '12-31'),
                     'so_far': f['end'][:4] == str(a['year']) and f['end'] < f['full_end'] or f['end'][:4] == str(a['year']) and f['end'][5:10] != '12-31'})
        met |= set(here)
    return rows


def draw_years(summary, config, t, f):
    rows = [r for r in year_rows(summary, f) if str(r['year']) <= f['end'][:4]]
    while rows and not rows[0]['flights']:
        rows.pop(0)
    if len(rows) < 2:
        raise CardError('comparing years needs flights in at least two calendar years; widen the report dates, or use the flight passport for one year')
    units = config.get('units', 'km')
    shown, most = rows[-MAX_YEARS:], max(r['flights'] for r in rows[-MAX_YEARS:])
    title = str(config.get('title') or f'{shown[0]["year"]}–{shown[-1]["year"]}, YEAR BY YEAR')
    who = str(config.get('name') or '').strip()
    total = f'{f["flights"]:,} FLIGHTS · {"".join(distance(f["km"], units)).upper()} · {len(f["countries"])} {one(len(f["countries"]), "COUNTRY", "COUNTRIES")}'
    label = lambda r: str(r['year'])
    hours = lambda r: ' '.join(a + ' ' + b for a, b in flight_time(r['minutes'])) if r['minutes'] else '–'
    notes = []

    def covered(x, y, words, size, color, weight, known, flights):
        """A number, and for how many of the year's flights it is known when that is not all."""
        words, size = fit(words + (f' ({known} of {flights})' if 0 < known < flights else ''), size, RX - x, weight, 0, 17)
        return text(x, y, words, size, color, weight)
    if len(shown) <= 4:
        # A small map per year: the shape of the year is what people compare.
        top, bottom = 452, 1776
        step = min(470, (bottom - top) / len(shown))
        top += (bottom - top - step * len(shown)) / 2
        scale = min(.6, (step - 46) / 505)
        out = [pc.top_row(f['homes'], t), heading(title, ' · '.join(filter(None, (who.upper() if pc.is_latin(who) else who, total))) if len(who) < 22 else total, t, 388, RX - LX)]
        for i, r in enumerate(shown):
            y, width = top + i * step, 944 * scale
            left = LX + width + 44
            busy = len(r['pairs'])
            places = {q for p in r['pairs'].values() for q in ((p[1], p[0]), (p[3], p[2]))}
            base = y + step / 2 - 505 * scale / 2
            dot = pc.dot_size([(pc.map_x(a), pc.map_y(b)) for a, b in places], 9 if busy < 40 else 7, 4.5)
            out.append(f'<path d="M{LX} {y:.1f}H{RX}" stroke="{t["fold"]}" stroke-width="1.6"/><g transform="translate({LX - pc.MX0 * scale:.1f} {base - 352 * scale + 6:.1f}) scale({scale:.3f})">'
                       f'<g clip-path="url(#land)" opacity=".85" fill="none" stroke="url(#map)" stroke-width="2.6">{pc.HATCH}</g>'
                       f'<path class="routes" d="{"".join(pc.route_path(p) for p in r["pairs"].values())}" fill="none" stroke="{t["route"]}" stroke-width="{4 if busy < 40 else 2.8}" opacity=".85"/>'
                       f'<g fill="{t["dot"]}" stroke="{t["dot_edge"]}" stroke-width="2.4">' + ''.join(f'<circle cx="{pc.map_x(a):.1f}" cy="{pc.map_y(b):.1f}" r="{dot:.1f}"/>' for a, b in sorted(places)) + '</g></g>')
            room, mid = RX - left, y + step / 2
            tag = ' so far' if r['so_far'] else ' (part)' if r['part'] else ''
            out.append(text(left, mid - 92, label(r), 46, t['label'], 700, spacing=.5) + (text(left + text_width(label(r), 46, 700) + 10, mid - 92, tag, 25, t['note'], 400) if tag else '')
                       + value_line(left, mid - 18, [(f'{r["flights"]:,}', ' ' + one(r['flights'], 'flight', 'flights'))], 74, room, t)
                       + f'<rect x="{left:.1f}" y="{mid + 4:.1f}" width="{room:.1f}" height="11" rx="5.5" fill="{t["wave"]}" opacity=".55"/>'
                       + (f'<rect class="bar" x="{left:.1f}" y="{mid + 4:.1f}" width="{max(11, room * r["flights"] / most):.1f}" height="11" rx="5.5" fill="{t["label"]}"/>' if r['flights'] else '')
                       + covered(left, mid + 56, ''.join(distance(r['km'], units)) if r['unmapped'] < r['flights'] or not r['flights'] else 'distance unknown', 31, t['ink'], 600, r['flights'] - r['unmapped'], r['flights'])
                       + covered(left, mid + 94, f'{hours(r)} flight time' if r['minutes'] else 'flight times unknown', 27, t['note'], 400, r['flights'] - r['untimed'], r['flights'])
                       + text(left, mid + 130, f'{r["countries"]} {one(r["countries"], "country", "countries")}' + (f', {r["new"]} new' if r['new'] else ''), 27, t['note'], 400))
        body, fold = ''.join(out) + pc.code_lines(f, config, t), False
    else:
        routes = ''.join(pc.route_path(p) for p in f['pairs'].values())
        busy = len(f['pairs'])
        r_ = 6 if busy <= 80 else 4.2
        flags, high = pc.flag_rows(f, t, pc._json('flags.json'))
        points = [p for p in f['airports'].values() if p]
        top, bottom = 1186, 1776
        step = min(74, (bottom - top) / len(shown))
        size = min(34, step * .66)
        cols = ((LX, 'start', 'YEAR'), (200, 'start', one(2, 'FLIGHT')), (716, 'end', units.upper()), (858, 'end', 'FLIGHT TIME'), (RX, 'end', 'COUNTRIES'))
        out = [text(x, top - 16, n, 21, t['label'], 600, a, .8) for x, a, n in cols]
        for i, r in enumerate(shown):
            base = top + (i + .5) * step + size * .35
            bar = 330 * r['flights'] / most
            out.append(f'<path d="M{LX} {top + i * step:.1f}H{RX}" stroke="{t["fold"]}" stroke-width="1.2"/>' + text(LX, base, label(r) + ('*' if r['part'] else ''), size, t['ink'], 700)
                       + (f'<rect class="bar" x="200" y="{top + (i + .5) * step - size * .36:.1f}" width="{max(4, bar):.1f}" height="{size * .72:.1f}" rx="{min(6, size * .2):.1f}" fill="{t["label"]}"/>' if r['flights'] else '')
                       + text(200 + max(4, bar) * bool(r['flights']) + 10, base, str(r['flights']), size, t['ink'], 700)
                       + text(716, base, distance(r['km'], units)[0], size * .88, t['ink'], 400, 'end') + text(858, base, hours(r), size * .88, t['ink'], 400, 'end')
                       + text(RX, base, str(r['countries']), size * .88, t['ink'], 600, 'end'))
        body, fold = (pc.top_row(f['homes'], t) + f'<g clip-path="url(#land)" opacity=".82" fill="none" stroke="url(#map)" stroke-width="2.15">{pc.HATCH}</g>'
                      + pc.dotted_name(config.get('name'), t, 860 - max(46, high))
                      + f'<path class="routes" d="{routes}" fill="none" stroke="{t["route"]}" stroke-width="{2.5 if busy <= 60 else 1.7}" opacity=".78"/><g class="airports" fill="{t["dot"]}" stroke="{t["dot_edge"]}" '
                      f'stroke-width="{r_ * .31:.1f}">' + ''.join(f'<circle cx="{pc.map_x(a):.1f}" cy="{pc.map_y(b):.1f}" r="{r_}"/>' for a, b in points) + f'</g><g class="flags">{flags}</g>'
                      + heading(title, total, t) + corner(config, t) + ''.join(out) + pc.code_lines(f, config, t)), True
        if any(r['part'] for r in shown):
            notes.append('* only part of this year is covered.')
        if f['mapped'] < f['flights']:
            notes.append(f'Distance known for {f["mapped"]} of {f["flights"]} flights.')
        if f['timed'] < f['flights']:
            notes.append(f'Time known for {f["timed"]} of {f["flights"]}.')
    f['notes'] = notes
    lines = ['Per year: ' + '; '.join(f'{r["year"]}{" (part of the year)" if r["part"] else ""}: {r["flights"]} {one(r["flights"], "flight", "flights")}, {"".join(distance(r["km"], units))}, {hours(r)}, {r["countries"]} {one(r["countries"], "country", "countries")}'
                                      + (f', {r["new"]} not in an earlier year here' if r['new'] else '') + (f', {r["untimed"]} without a known time' if r['untimed'] else '') + (f', {r["unmapped"]} without a known distance' if r['unmapped'] else '') for r in rows)]
    if len(rows) > len(shown):
        lines.append(f'The picture shows the last {MAX_YEARS} years; {len(rows) - len(shown)} earlier ones are only in the totals.')
    lines.append('Compare with care if the search found less for some years (an older mailbox, missing receipts): say so to the person.')
    return body, title, fold, f'<clipPath id="land"><path d="{pc.land_path()}" clip-rule="evenodd"/></clipPath>', lines


# ---------------------------------------------------------------- run

DRAW = {'countries': draw_countries, 'globe': draw_globe, 'trip': draw_trip, 'years': draw_years}
NOTE = {'countries': 'Counted: every country with a stay, home included. Not counted: changing planes.', 'globe': 'Scheduled flights, straight-line distances.',
        'trip': 'Scheduled flight times, straight-line distances.', 'years': 'Scheduled flight times, straight-line distances.'}


def draw(card, summary, config=None, theme='atlas', trip=None):
    """Return (svg, facts, extra lines for the reply)."""
    config = config if config is not None else pc.load_config({})
    if not isinstance(summary, dict) or not isinstance(summary.get('metrics'), dict):
        raise CardError('this is not a summary from analyze.py; run analyze.py on the ledger first')
    if card == 'trip':
        whole = summary
        summary = trip_summary(summary, find_trip(summary, trip))
        # A private place that is elsewhere in the year is fine; one that is nowhere in it is still a typo.
        hide = pc.facts(whole, config)['private_airline']  # an airline can be private because of another trip
        config = {**config, **{k: here_only(config[k], whole, summary) for k in ('leave_out', 'play_down')}}
    t, f = PALETTES[theme], pc.facts(summary, config)
    if card == 'trip':
        f['private_airline'] = hide
    body, title, fold, defs, lines = DRAW[card](summary, config, t, f)
    small = ' '.join([NOTE[card], *f.get('notes', [])]) + (f' {f["unproven"]} of {f["flights"]} flights from bookings only, not confirmed as flown.' if f['unproven'] else '')
    return pc.frame(body, f'{title.title()}: {f["flights"]} flights', small, t, config, f['codes'], defs, fold), f, lines


def here_only(group, whole, part):
    """Keep the private places that the trip touches, as airport, city and country names it can match."""
    countries, cities, airports = pc.match_places(group, whole, 'privacy', whole.get('home_airports') or [])
    air, towns = pc.places_mentioned(part)
    here = {c['country'] for c in part['places']['countries'] + part['places']['transit_only_countries']} | {country for _, country in towns}
    return {'countries': sorted(countries & here), 'cities': sorted({c for c, _ in cities & towns}), 'airports': sorted(airports & set(air))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('card', choices=CARDS)
    parser.add_argument('summary', type=Path)
    parser.add_argument('--out', required=True, type=Path, help='.png, .html or .svg')
    parser.add_argument('--config', type=Path, help='the same JSON settings as passport_card.py')
    parser.add_argument('--theme', choices=list(PALETTES), default='atlas')
    parser.add_argument('--trip', help='which trip to draw, for example trip-3')
    parser.add_argument('--scale', type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    pc.run(args, lambda summary, config: draw(args.card, summary, config, args.theme, args.trip))


if __name__ == '__main__':
    main()
