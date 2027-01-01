#!/usr/bin/env python3
"""Write every counted flight to a spreadsheet file (CSV), one row per flight.

  python3 flight_list.py summary.json --out my-flights.csv

Input is the summary from analyze.py, so the list has the same flights as every picture and report.
The file opens in Excel, Google Sheets, Numbers and LibreOffice. It holds no booking references,
ticket numbers or email details. Stdlib only.
"""
import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

from airports import lookup
from passport_card import CardError, load_config
from places import country_name
from privacy import redact
from render_report import plain

MILES = 0.621371
HEAD = ['Date', 'Departs', 'Arrives', 'From', 'From city', 'From country', 'To', 'To city', 'To country', 'Airline', 'Flight', 'Scheduled duration', 'Hours', 'Distance', 'Trip', 'How sure']


def safe(value):
    """Text that a spreadsheet would run as a formula is kept as text."""
    value = str(value if value is not None else '')
    return "'" + value if value.startswith(('=', '+', '-', '@', '\t', '\r')) else value


def clock(value, leg):
    """Local time as printed on the ticket, with the days later it lands: 07:40 (+1)."""
    if not value or 'T' not in value:
        return ''
    later = (dt.date.fromisoformat(value[:10]) - dt.date.fromisoformat(leg['departure_date'][:10])).days
    return value[11:16] + (f' ({later:+d})' if later else '')


def rows(summary, units='km'):
    trips = {leg_id: i for i, trip in enumerate(summary.get('trips') or [], 1) for leg_id in trip['leg_ids']}
    for leg in summary['included_legs']:
        ends = []
        for side in ('origin', 'destination'):
            ref = lookup(leg[side]) or {}
            ends += [leg[side], ref.get('city') or '', country_name(leg.get(side + '_country') or ref.get('country') or '')]
        private = leg.get('origin_private') or leg.get('destination_private')
        minutes, km = leg.get('scheduled_minutes'), None if private else leg.get('estimated_distance_km')  # a distance would give the place away
        yield [leg['departure_date'], clock(leg.get('departure_local'), leg), clock(leg.get('arrival_local'), leg), *map(safe, ends), safe('' if leg.get('airline') == 'Unknown airline' else leg.get('airline')), safe(leg.get('operating_flight')),
               f'{minutes // 60}h {minutes % 60:02d}m' if minutes is not None else '', round(minutes / 60, 2) if minutes is not None else '',
               round(km * (MILES if units == 'mi' else 1)) if km is not None else '', trips.get(leg['id'], ''), plain(leg.get('status'))]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('summary', type=Path)
    parser.add_argument('--out', required=True, type=Path, help='CSV file to write')
    parser.add_argument('--config', type=Path, help='passport_card.py settings; here only leave_out and play_down matter')
    parser.add_argument('--units', choices=('km', 'mi'), default='km')
    args = parser.parse_args()
    try:
        summary = json.loads(args.summary.read_text(encoding='utf-8'))
        config = load_config(json.loads(args.config.read_text(encoding='utf-8')) if args.config else {}, args.config.parent if args.config else '.')
        table = list(rows(redact(summary, config), args.units))
    except OSError as error:
        sys.exit(f'Could not read {error.filename}: {error.strerror}')
    except CardError as error:
        sys.exit(f'List problem: {error}')
    except (ValueError, KeyError, TypeError):
        sys.exit('This is not a summary from analyze.py; run analyze.py on the ledger first')
    if not table:
        sys.exit('There are no flights in this period, so there is no list to write')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, 'w', newline='', encoding='utf-8-sig') as fh:  # the mark makes Excel read accents correctly
        writer = csv.writer(fh)
        writer.writerow([f'Distance ({args.units})' if h == 'Distance' else h for h in HEAD])
        writer.writerows(table)
    metrics = summary['metrics']
    left = metrics['flight_count'] - len(table)
    print(f'{len(table)} flights, {sum(r[HEAD.index("Hours")] != "" for r in table)} with a known time, {left} left off as asked, trips with a flight missing: {metrics.get("open_trip_count", 0)}. File: {args.out}')


if __name__ == '__main__':
    main()
