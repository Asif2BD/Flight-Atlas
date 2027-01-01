#!/usr/bin/env python3
"""Take private places out of an analyzed summary, for the outputs that list flights and trips.

The pictures read `leave_out` and `play_down` from the card settings themselves. The PDF, the web
report, its covers and the spreadsheet use this copy of the summary instead, so the same settings
protect every result:

- **leave_out**: flights, counted or not, to or from the place are not listed or mapped, and trips, places, notes and
  warnings that name it are gone. Totals (flights, distance, time, airlines) still include them,
  and the report says how many flights that is without saying where.
- **play_down**: the flights stay, with the place shown as "Private" and no flight number.

An airline that flew to or from the place, or carries it in its name, becomes "Private airline" on every flight, in both.

A setting that matches nothing stops the run, and so does a title or coverage note that names the place.
Stdlib only.
"""
import copy
import functools
import re

from airports import lookup, table
from analyze import NO_DURATION, NO_WAY_THERE
from passport_card import CardError, match_places, private_airline, private_words, told_place

OPEN = ('origin', 'destination')


@functools.lru_cache(maxsize=1)
def known_towns():
    return {r['city'].casefold() for r in table().values()}


def private_places(summary, config):
    """((countries, cities, airports) left off, the same for played down), or None when nothing is private."""
    groups = [(config or {}).get(k) or {} for k in ('leave_out', 'play_down')]
    if not any(any(g.values()) for g in groups):
        return None
    return tuple(match_places(g, summary, n, summary.get('home_airports') or []) for g, n in zip(groups, ('leave_out', 'play_down')))


def questions(summary, config):
    """(clarifying questions that name no private place, how many were held back)."""
    asked, hidden = copy.deepcopy(summary.get('clarifications') or []), private_places(summary, config)
    if not hidden:
        return asked, 0
    words = private_words(*(a | b for a, b in zip(*hidden)))
    kept = []
    for q in asked:
        for key in ('legs', 'airports'):  # one question about several flights: ask about the others
            if isinstance(q.get(key), list):
                q[key] = [x for x in q[key] if not names_one(x, words)]
        if words.search(str(q.get('hint') or '')):
            q.pop('hint')
        if q.get('legs', True) and q.get('airports', True) and not names_one({k: v for k, v in q.items() if k != 'kind'}, words):
            kept.append(q)
    return kept, len(asked) - len(kept)


def names_one(item, words):
    """True when a place in this question, flight or code is private. Ids count too: they often hold the route."""
    if isinstance(item, dict):
        return any(names_one(v, words) for v in item.values())
    if isinstance(item, (list, tuple)):
        return any(names_one(v, words) for v in item)
    return bool(words.search(str(item)) or words.search(str((lookup(item) or {}).get('city') or '')))


def last_look(item, words):
    """Whatever was typed into a field that nobody expected a place in (a kind, a way of travel) goes as well."""
    if isinstance(item, dict):
        return {k: last_look(v, words) for k, v in item.items()}
    if isinstance(item, list):
        return [last_look(v, words) for v in item]
    return words.sub('Private', item) if isinstance(item, str) else item


def redact(summary, config):
    """A copy of the summary with the private places of `config` (from load_config) removed or unnamed."""
    hidden = private_places(summary, config)
    if not hidden:
        return summary
    (out_c, out_t, out_a), (low_c, low_t, low_a) = hidden
    s = copy.deepcopy(summary)
    legs, places, homes = s['included_legs'], s.get('places') or {}, s.get('home_airports') or []
    low_a = low_a - out_a
    shown = sorted({l[k] for l in legs for k in OPEN} & low_a) + sorted(low_a - {l[k] for l in legs for k in OPEN})
    alias = {code: 'Private' + (f' {i}' if i > 1 else '') for i, code in enumerate(shown, 1)}
    names = private_words(out_c | low_c, out_t | low_t, out_a | low_a)
    for key in ('title', 'coverage_note'):
        told = told_place(s['report'].get(key), out_c | low_c, out_t | low_t, out_a | low_a)
        if told:
            raise CardError(f'the report {key.replace("_", " ")} names {told}, which should stay private: change it in the ledger and run analyze.py again')

    touches = lambda l, group: l.get('origin') in group or l.get('destination') in group
    hidden = {l['id'] for l in legs if touches(l, out_a)}
    renamed = {l['id'] for l in legs if touches(l, low_a)}
    masked = lambda code: alias.get(code, code)
    new_id = {i: f'private-{n}' for n, i in enumerate((l['id'] for l in legs if l['id'] in renamed or names.search(l['id'])), 1)}
    airline = private_airline(summary, out_c | low_c, out_t | low_t, out_a | low_a)
    uncounted = {x.get('id') for x in s.get('exclusions', []) if touches(x, out_a | low_a)} - {None}
    known = lambda leg_id: new_id.get(leg_id, leg_id)

    def clean(leg):
        for k in OPEN:
            if leg.get(k) in low_a:
                leg[k], leg[k + '_private'] = alias[leg[k]], True
                if leg.get(k + '_country') in low_c:
                    leg[k + '_country'] = None
        if leg['id'] in renamed:
            leg['operating_flight'] = None
        leg['id'] = known(leg['id'])
        if airline(leg.get('airline'), leg.get('operating_flight')):
            leg.update(airline=leg['airline'] if leg.get('airline') == 'Unknown airline' else 'Private airline', operating_flight=None)
        return leg
    s['included_legs'] = legs = [clean(l) for l in legs if l['id'] not in hidden]
    s['longest_legs'] = sorted((l for l in legs if l['scheduled_minutes'] is not None), key=lambda l: -l['scheduled_minutes'])[:5]
    s['shortest_leg'] = min((l for l in legs if l['scheduled_minutes'] is not None), key=lambda l: l['scheduled_minutes'], default=None)
    s['routes'] = [{**r, 'origin': masked(r['origin']), 'destination': masked(r['destination'])} for r in s.get('routes', []) if not touches(r, out_a)]
    secret = {l['airline'] for l in summary['included_legs'] if airline(l.get('airline'), l.get('operating_flight'))}
    mix = {}
    for row in s.get('airlines') or []:
        name = 'Private airline' if row['airline'] in secret and row['airline'] != 'Unknown airline' else row['airline']
        old = mix.setdefault(name, {**row, 'airline': name, 'flights': 0, 'minutes': 0})
        old['flights'], old['minutes'] = old['flights'] + row['flights'], old['minutes'] + row['minutes']
    s['airlines'] = sorted(mix.values(), key=lambda row: -row['flights'])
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
        kept_ids = [known(i) for i in trip['leg_ids'] if i not in hidden]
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
        trip['stays'] = [{**c, 'city': 'Private', 'airports': []} if (c['city'], c['country']) in low_t or c['country'] in low_c else {**c, 'airports': [masked(a) for a in c.get('airports') or [] if a not in out_a]}
                         for c in trip.get('stays') or [] if (c['city'], c['country']) not in out_t and c['country'] not in out_c]
        trip['countries'] = [c for c in trip.get('countries') or [] if c not in out_c | low_c]
        if trip.get('breaks'):
            trip['breaks'] = [{**b, 'from': masked(b['from']), 'to': masked(b['to']), 'after_id': known(b['after_id']), 'before_id': known(b['before_id'])} for b in trip['breaks'] if not {b['from'], b['to']} & out_a]
        for key in ('home_change', 'return_booked', 'continues'):
            if key in trip and names_one(trip[key], names):
                trip.pop(key)
        trips.append(trip)
    s['trips'] = trips

    gone = private_words(out_c, out_t, out_a)

    def checks(items):
        """Gaps and ground legs: gone with a place left off. Notes typed by hand go too, since they can name any village."""
        out = []
        for g in items:
            ends = [g.get('from'), g.get('to')]
            if any(e in out_a or (e and gone.search(str(e))) for e in ends) or {g.get(k) for k in ('leg_id', 'after_id', 'before_id')} & (hidden | uncounted):
                continue
            # A town typed by hand that no table knows (Sintra) could be anywhere, so that row is not listed either.
            if any(e and not lookup(e) and str(e).casefold() not in known_towns() for e in ends):
                continue
            g = {**g, **{k: alias.get(g[k]) or ('Private' if names.search(str(g[k])) else g[k]) for k in ('from', 'to') if g.get(k)},
                 **{k: known(g[k]) for k in ('leg_id', 'after_id', 'before_id') if g.get(k)}}
            for key in ('via', 'id'):
                g.pop(key, None)
            if g.get('note') not in (NO_WAY_THERE, NO_DURATION):
                g.pop('note', None)
            out.append(g)
        return out
    s['gaps'], s['ground_segments'] = checks(s.get('gaps', [])), checks(s.get('ground_segments', []))
    # An airport that the reference table does not know could be anywhere, so such a row is not listed either.
    s['exclusions'] = [{**{k: v for k, v in x.items() if k not in ('id', 'airline', 'operating_flight')}, 'reason': re.sub(r' of .*', '', str(x.get('reason') or ''))} for x in s.get('exclusions', [])
                       if not touches(x, out_a | low_a) and all(lookup(x[k]) for k in OPEN if x.get(k))]
    s['warnings'] = [w for w in s.get('warnings', []) if not names.search(w) and not w.startswith('visit ') and not any(re.search(rf'(?<![\w-]){re.escape(i)}(?![\w-])', w) for i in hidden | renamed | uncounted)]
    s['clarifications'] = []  # for the conversation only, never for a shared file; clarify.py takes the same settings
    if hidden:
        n = len(hidden)
        s['privacy_note'] = f'{n} flight{"s are" if n != 1 else " is"} counted in the totals but not listed, as the traveler asked.'
    return last_look(s, names)
