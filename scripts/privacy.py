#!/usr/bin/env python3
"""Take private places out of an analyzed summary, for the outputs that list flights and trips.

The pictures read `leave_out` and `play_down` from the card settings themselves. The PDF, the web
report, its covers and the spreadsheet use this copy of the summary instead, so the same settings
protect every result:

- **leave_out**: flights to or from the place are not listed or mapped, and trips, places, notes and
  warnings that name it are gone. Totals (flights, distance, time, airlines) still include them,
  and the report says how many flights that is without saying where.
- **play_down**: the flights stay, with the place shown as "Private" and no flight number.

A setting that matches nothing stops the run, and so does a title or coverage note that names the place.
Stdlib only.
"""
import copy
import re

from airports import lookup
from passport_card import CardError, match_places
from places import country_name

OPEN = ('origin', 'destination')


def redact(summary, config):
    """A copy of the summary with the private places of `config` (from load_config) removed or unnamed."""
    config = config or {}
    groups = [config.get('leave_out') or {}, config.get('play_down') or {}]
    if not any(any(g.values()) for g in groups):
        return summary
    s = copy.deepcopy(summary)
    legs, places, homes = s['included_legs'], s.get('places') or {}, s.get('home_airports') or []
    (out_c, out_t, out_a), (low_c, low_t, low_a) = (match_places(g, legs, places, n, homes) for g, n in zip(groups, ('leave_out', 'play_down')))
    low_a = low_a - out_a
    alias = {code: 'Private' + (f' {i}' if i > 1 else '') for i, code in enumerate(sorted(low_a), 1)}
    city = lambda code: (lookup(code) or {}).get('city')
    secret = {*out_a, *low_a, *(c for c, _ in out_t | low_t), *(city(a) for a in out_a | low_a), *(country_name(c) for c in out_c | low_c)} - {None, ''}
    # An airport left off by code can share its city with one that stays (Heathrow and Gatwick): that city is no secret.
    kept = {city(l[k]) for l in legs for k in OPEN if l[k] not in out_a | low_a} - {c for c, _ in out_t | low_t}
    secret -= kept
    names = re.compile('|'.join(rf'(?<!\w){re.escape(x)}(?!\w)' for x in sorted(secret, key=len, reverse=True)), re.I) if secret else re.compile(r'(?!)')
    for key in ('title', 'coverage_note'):
        if names.search(str(s['report'].get(key) or '')):
            raise CardError(f'the report {key.replace("_", " ")} names a place that should stay private: change it in the ledger and run analyze.py again')

    touches = lambda l, group: l.get('origin') in group or l.get('destination') in group
    hidden = {l['id'] for l in legs if touches(l, out_a)}
    renamed = {l['id'] for l in legs if touches(l, low_a)}
    masked = lambda code: alias.get(code, code)

    def clean(leg):
        for k in OPEN:
            if leg.get(k) in low_a:
                leg[k], leg[k + '_private'] = alias[leg[k]], True
                if leg.get(k + '_country') in low_c:
                    leg[k + '_country'] = None
        if leg.get('id') in renamed:
            leg['operating_flight'] = None
        return leg
    s['included_legs'] = legs = [clean(l) for l in legs if l['id'] not in hidden]
    s['longest_legs'] = sorted((l for l in legs if l['scheduled_minutes'] is not None), key=lambda l: -l['scheduled_minutes'])[:5]
    s['shortest_leg'] = min((l for l in legs if l['scheduled_minutes'] is not None), key=lambda l: l['scheduled_minutes'], default=None)
    s['routes'] = [{**r, 'origin': masked(r['origin']), 'destination': masked(r['destination'])} for r in s.get('routes', []) if not touches(r, out_a)]
    s['home_airports'] = [masked(h) for h in homes if h not in out_a]
    if 'home_airports' in s['report']:
        s['report']['home_airports'] = s['home_airports']

    if places:
        cities = [c for c in places.get('cities', []) if (c['city'], c['country']) not in out_t and c['country'] not in out_c]
        for c in cities:
            c['airports'] = [masked(a) for a in c['airports'] if a not in out_a]
        low_cities = {(c['city'], c['country']) for c in cities if (c['city'], c['country']) in low_t or c['country'] in low_c}
        places['countries'] = [c for c in places.get('countries', []) if c['country'] not in out_c]
        for c in places['countries']:
            c['cities'] = [n for n in c.get('cities', []) if (n, c['country']) not in out_t | low_cities]
            if c['country'] in low_c:
                c.update(name='Private', cities=[])
        places['cities'] = [{**c, 'city': 'Private'} if (c['city'], c['country']) in low_cities else c for c in cities]
        places['transit_only_countries'] = [{**c, 'name': 'Private'} if c['country'] in low_c else c for c in places.get('transit_only_countries', []) if c['country'] not in out_c]
        places['transit_airports'] = [x for x in places.get('transit_airports', []) if x['airport'] not in out_a | low_a]
        places['long_stops'] = [x for x in places.get('long_stops', []) if x['airport'] not in out_a | low_a]
        s['metrics'].update(visited_country_count=len(places['countries']), visited_city_count=len(places['cities']), transit_only_country_count=len(places['transit_only_countries']))
    everywhere = {l[k] for l in summary['included_legs'] for k in OPEN}
    s['metrics']['airport_count'] = len(everywhere - out_a)
    for year in s.get('annual', []):
        year['airports'] = [masked(a) for a in year.get('airports', []) if a not in out_a]
        year['countries'] = [c for c in year.get('countries', []) if c not in out_c | low_c]

    trips = []
    for trip in s.get('trips', []):
        kept_ids = [i for i in trip['leg_ids'] if i not in hidden]
        if not kept_ids:
            continue
        trip['leg_ids'] = kept_ids
        route = []
        for code in trip['route']:
            code = '(left off)' if code in out_a else masked(code)
            if not (code == '(left off)' and route and route[-1] == code):
                route.append(code)
        trip['route'] = route
        trip['destinations'] = [masked(a) for a in trip['destinations'] if a not in out_a]
        trip['stays'] = [{**c, 'city': 'Private', 'airports': []} if (c['city'], c['country']) in low_t or c['country'] in low_c else c
                         for c in trip.get('stays') or [] if (c['city'], c['country']) not in out_t and c['country'] not in out_c]
        if trip.get('breaks'):
            trip['breaks'] = [{**b, 'from': masked(b['from']), 'to': masked(b['to'])} for b in trip['breaks'] if not {b['from'], b['to']} & out_a]
        trip.pop('home_change', None)
        trips.append(trip)
    s['trips'] = trips

    def checks(items):
        """Gaps and ground legs: gone with a place left off; the free text of the others only if it names nothing private."""
        out = []
        for g in items:
            ends = {g.get('from'), g.get('to')}
            if ends & out_a or {g.get(k) for k in ('leg_id', 'after_id', 'before_id')} & hidden:
                continue
            g = {**g, **{k: masked(g[k]) for k in ('from', 'to') if g.get(k)}}
            g.pop('via', None)
            if names.search(str(g.get('note') or '')):
                g.pop('note')
            out.append(g)
        return out
    s['gaps'], s['ground_segments'] = checks(s.get('gaps', [])), checks(s.get('ground_segments', []))
    s['exclusions'] = [x for x in s.get('exclusions', []) if not touches(x, out_a | low_a)]
    s['warnings'] = [w for w in s.get('warnings', []) if not names.search(w) and not any(re.search(rf'\b{re.escape(i)}\b', w) for i in hidden | renamed)]
    s['clarifications'] = []  # for the conversation only, never for a shared file
    if hidden:
        n = len(hidden)
        s['privacy_note'] = f'{n} flight{"s are" if n != 1 else " is"} counted in the totals but not listed, as the traveler asked.'
    return s
