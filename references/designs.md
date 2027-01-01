# Ready-made designs and output choices

Flight Atlas by M Asif Rahman · [AR.bd](https://AR.bd)
## Layout first, color second

Offer Route Atlas (`routes`), Airport Pins (`points`), World Globe (`globe`), and Journey Ribbon (`journey`). These are different graphic encodings, not four palette swaps. Routes uses a projected connection map that draws each airport pair once, thicker when flown more often; points uses airport markers without route lines; globe uses two orthographic views centred on where the airports actually are (the busiest region first, then whatever it hides); journey lists up to eight legs one by one and groups longer histories into at most eight periods (months, quarters or years) with leg counts, busiest airports and the most-flown route. All four stay readable at 100+ flights. The complete report retains the same analytics and audit regardless of cover layout. Pair any layout with any palette below.

All themes use the same reviewed snapshot. Never change counts to fit a design.

- **Atlas** (default): light editorial palette, restrained blue/teal and generous whitespace. Good for a personal annual report.
- **Midnight**: dark navy, luminous route accents and large figures. Good for a presentation or screen-first recap; use a light print variant when needed.
- **Boarding Pass**: warm paper palette and ticket-inspired typography. Good for a souvenir; do not recreate real boarding pass barcodes or sensitive ticket data.
- **Executive**: compact white analytical layout, clear bars and evidence coverage. Good for comparison across years and auditing gaps.

## Flight Passport card (`scripts/passport_card.py`)

A fifth design, for sharing rather than for the report: one passport-style page at story size (1080 × 1920, saved at 2160 × 3840). It is its own script, not a `--layout` of the report, and takes the same four palettes with `--theme`. Offer it when someone wants one picture of their year; pair it with any report layout when they want both.

On the card: home airport codes, route map (each airport pair once, routes over the Pacific split at the map's edge), flags of countries visited, then after a thin bar the countries where they only changed planes, title and period, flights, distance, scheduled flight time, times around the Earth (equator, 40,075 km), the way to the Moon (mean distance, 384,400 km; "trips to the Moon" from one full way up), countries, cities, airports, airlines, and two playful code lines. The code lines are decoration: never put a real document number, booking reference or birth date there. The creator credit and one line on how time and distance are measured sit under the page. If some flights have no time or position, or rest on a booking alone, the card says for how many.

Settings, all optional, in the JSON passed with `--config` (example: `assets/example-passport-card.json`):

| Setting | What it does |
| --- | --- |
| `name` | Printed down the map's edge and in the code line. Accents are simplified; names in other scripts are set as plain text on the edge, and need `mrz_name` for the code line |
| `mrz_name` | The code-line name when the default (last word first) is wrong, for example `"VALE<<NORA"` |
| `portrait`, `portrait_focus` | PNG, JPEG or WebP, path relative to the config file. Cropped to a circle from the `center` (default) or the `top`. Without one, a small plane stamp is drawn |
| `subtitle` | List of words for the small line, for example `["PASSPORT", "PASSAPORTE", "パスポート"]`. Any language, right-to-left included. Words that do not fit on the line are dropped from the end |
| `subtitle_font` | Font file for a script the computer has no font for |
| `title` | Replaces "2025 FLIGHT PASSPORT"; otherwise the period comes from the report dates |
| `units` | `km` (default) or `mi` |
| `homes` | Airport codes for the top row; `[]` prints none. Default: the report's home airports, three at most |
| `issued` | Date in the code line; default is the report's `as_of` |
| `leave_out` | `{"countries": [], "cities": [], "airports": []}`: gone from the map, flags and place counts. Flights, distance, time and airlines still include those flights. A city left off keeps its country's flag, so list the country too when they mean the whole visit |
| `play_down` | Same shape: counted and mapped, flag shown, but no name or code printed |

Limits it was drawn for: 1 to 300 flights, 1 to 100 flags (two rows when there are many), names from two letters to very long ones (shortened to initials, then to the first name). The PNG needs Chrome, Chromium or Edge (set `FLIGHT_ATLAS_CHROME` if it is somewhere unusual) or the Playwright package; otherwise the HTML is kept and any browser can capture it.

## Four more pictures (`scripts/share_cards.py`)

Same page, palettes, `--config` settings, privacy rules and PNG step as the Flight Passport, each with its own subject:

| Card | What it shows | Good to know |
| --- | --- | --- |
| `countries` | Visited countries filled in on the world map, then each with its flag, and its cities while there is room | 1 to 100 countries, in up to five columns. Countries where they only changed planes are tinted and named in one line, never counted |
| `globe` | The Earth turned to where the airports are, with every route; the far side in a small globe when it has airports | Codes for the 26 most used airports at most; one without free space beside it is left out. The script prints which airports are on the far side, so name them in the reply |
| `trip` | A close-up map fitted to one trip, then every flight in order, with trains and ferries between them | Needs `--trip` when the summary holds several; run it without to see the list. Up to 20 flights are listed. A trip right round the world gets the flat map. Trains and ferries between two airports are dotted |
| `years` | Up to four years as small maps with flights, distance, hours and countries; from five years a table with bars | Up to 24 years. "New" countries are new within the report, not in their life. A year covered in part says so |

`leave_out` and `play_down` work the same for the PDF, the web report, its covers, the spreadsheet (`privacy.py`) and the questions from `clarify.py`: pass the same `--config` every time. There, flights to a place left off are not listed at all, cancelled and planned ones included, and the totals still count them. Notes typed into gaps and train rides are left out of a report with private places, since they can name any village.

Hiding a country hides every city and airport in it. Hiding a city hides its airports. Hiding an airport by its code hides its city too, unless the person also flew to another airport of that city. Every airline that flew to or from a private place, on a counted flight or not, becomes "Private airline" on all its flights and loses its flight numbers, because Avianca points to Bogota without naming it. So does one that carries the place in its name, like Aeromexico. `test_privacy_everywhere.py` hides each place of a made-up record in turn and searches every result for it.

What this does not do: totals, dates, flight times and the trips around a private place can still hint at it, a city left off keeps its country's flag, and a name, portrait or nickname for a place is not checked. Tell the person to look through the result before sharing it.

The trip card shows the dates of the flights, because that is the trip. It never says how long someone was in a country.

## Standard composition

Cover: period, title, the chosen geographic or chronological graphic, recorded segments and scheduled hours with timed denominator. Avoid a cover crowded with every airport label; prioritize meaningful hubs, give remaining codes in the ledger. Route direction is from origin to destination, not inferred from a curve alone; preserve an origin→destination list.

Analytics: monthly segments and known scheduled hours; airline segments; common directional routes; longest/shortest known-duration flights; airports and airport-country count including transit; annual totals for a multi-year report. If comparative years have different evidence coverage or one is YTD, call that out prominently. No percent-growth headline comparing incomplete to complete years without qualification.

Completeness section: evidence-status counts, known vs unknown durations, gaps, excluded/cancelled/missed/future segments and why. Full private source ledger is separate. Ground connectors may be shown distinctly, never added to airborne counts.

## Geographic truth

Use genuine coastlines and verified airport coordinates. Default bundled Natural Earth geometry is public domain. Compute great-circle connections and split date-line crossings; these are approximate connections, not GPS tracks. Treat airports/transit as “airports reached” or “airport countries,” not countries visited. Missing coordinates reduce mapped route coverage; disclose this count.

## Delivery and QA

The bundled renderer produces offline HTML and SVG covers with four layouts and four independent palettes. Research rationale and source links are in [design-research.md](design-research.md). Use its CSS and assets as design presets for richer requested outputs. Export covers or PDFs through available rendering tooling, inspect visual output at desktop and phone widths, and fix clipped labels/legend collisions. For hosted/interactive report requests, use the host's supported site/report components and preserve the same data definitions. Never upload personal data to a public Site merely for convenience.

Possible next modules: two-year comparison, per-trip spreads, regional map covers, calendar heatmaps, airline/cabin mix, airport visit ranking. Add spend only when a fare can be allocated without double counting refunds and multi-passenger bookings; add emissions only with an explicit methodology and estimate label; add delay analysis only with actual movement data. Unknown values stay unknown.
