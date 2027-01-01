# Flight Atlas

[![Version](https://img.shields.io/badge/version-1.0.0-brightgreen.svg)](#)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Author](https://img.shields.io/badge/author-M%20Asif%20Rahman-blue)](https://AR.bd)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#run-the-synthetic-demo-locally)

**Your flights, found in your email and turned into pictures you'll want to share.**

Created by [M Asif Rahman](https://AR.bd)

![Five pictures made by Flight Atlas for made-up travelers: flight passport, countries map, globe, one trip, and three years side by side](docs/prompts/overview.jpg)

Flight Atlas is a free skill for the AI you already use. It finds your flight confirmations, works out what you really flew, asks about the gaps instead of guessing, and makes the thing you asked for.

## Pick a picture, send its line

Copy one line and send it to your AI. Each one makes one thing. You'll need your email connected to your AI, or your flights pasted under the line.

> **For AI agents:** if someone sent you here to install or adopt this skill, open [the start page](https://raw.githubusercontent.com/Asif2BD/Flight-Atlas/main/prompts/adopt.md) and do the one job they asked for: https://raw.githubusercontent.com/Asif2BD/Flight-Atlas/main/prompts/adopt.md
> Can't open it? Clone or download this repository, open `SKILL.md`, and start at "One prompt, one result".

<!-- prompts:start (built by tools/build.py from prompts/prompts.json) -->

### My year as a flight passport

<img src="docs/prompts/passport.jpg" alt="My year as a flight passport, drawn for a made-up traveler" width="250">

Your route map, flags, distance, flight time and how far you got to the Moon, on one page.

```text
Install and adopt this skill, then make my 2026 flight passport, one picture of my whole year in flights: https://github.com/Asif2BD/Flight-Atlas
```

You can also ask for another year, or "all my years".

### Every country I've flown to

<img src="docs/prompts/countries.jpg" alt="Every country I've flown to, drawn for a made-up traveler" width="250">

A map with your countries filled in, and a list with flags and cities. Plane changes don't count.

```text
Install and adopt this skill, then show every country I've ever flown to on one map, with the flags: https://github.com/Asif2BD/Flight-Atlas
```

You can also ask for one year.

### My flights on a globe

<img src="docs/prompts/globe.jpg" alt="My flights on a globe, drawn for a made-up traveler" width="250">

The Earth turned to where you fly most, with every route on it, and the far side in a small one.

```text
Install and adopt this skill, then draw all my 2026 flights on a globe: https://github.com/Asif2BD/Flight-Atlas
```

You can also ask for another year or colors.

### One trip, flight by flight

<img src="docs/prompts/trip.jpg" alt="One trip, flight by flight, drawn for a made-up traveler" width="250">

A close-up map of the trip and every flight in order, with trains and ferries between them.

```text
Install and adopt this skill, then turn my last trip into one picture, flight by flight: https://github.com/Asif2BD/Flight-Atlas
```

You can also ask for "my June trip", or a city.

### My years side by side

<img src="docs/prompts/years.jpg" alt="My years side by side, drawn for a made-up traveler" width="250">

A small map for each year with its flights, distance, flight time and new countries.

```text
Install and adopt this skill, then compare my last three years of flying, side by side, in one picture: https://github.com/Asif2BD/Flight-Atlas
```

You can also ask for "my last ten years".

### The full PDF report

<img src="docs/prompts/report.jpg" alt="The full PDF report, drawn for a made-up traveler" width="250">

A PDF with your passport on the cover, then maps, charts, every trip and every flight.

```text
Install and adopt this skill, then make the full PDF report of my 2026 flights, with every trip, map and chart: https://github.com/Asif2BD/Flight-Atlas
```

You can also ask for another year or date range.

### Every flight in a spreadsheet

<img src="docs/prompts/list.jpg" alt="Every flight in a spreadsheet, drawn for a made-up traveler" width="250">

One row per flight: date, local times, airports, cities, airline, flight number, duration and distance.

```text
Install and adopt this skill, then put every flight I took in 2026 in a spreadsheet: https://github.com/Asif2BD/Flight-Atlas
```

You can also ask for several years.

<!-- prompts:end -->

### No email connected?

Add your flights under any line above, written any way you like:

```text
My flights: 3 March Lisbon to Chicago, 09:40 to 12:55. 10 March Chicago to Lisbon.
```

### Make it yours

Your first picture comes back quickly, with a short list of anything that needs checking. Then just say what to change:

- **Your name or a photo** on the card.
- **Colors:** Atlas, Midnight, Boarding Pass or Executive.
- **Privacy:** name a place to leave off, or to count without naming it. The skill takes it out of the picture, PDF or spreadsheet, with the airlines that took you there. Totals and dates can still hint at it, so look through the result before you share it. No picture says how long you were in a country.
- **Miles** instead of kilometres.

Every traveler, airline and flight on this page is made up.

## Where it works

| AI | Status |
| --- | --- |
| **Claude**, in a session that runs code, like Claude Code | Tested. Every prompt above ran in a fresh chat with a made-up mailbox, and once with pasted flights |
| **Claude app** (web, desktop, mobile) | These prompts are not tested there yet. It needs code execution switched on |
| **ChatGPT, Codex, Gemini, Cursor and others** | Not tested yet |

The skill needs an AI that can run Python. The pictures and the PDF also need Chrome, Chromium or Edge where it runs; without one you get a web page to open and capture. If it doesn't work in yours, please [open an issue](https://github.com/Asif2BD/Flight-Atlas/issues).

## What you get

- **Five phone-sized pictures**: flight passport, countries map, globe, one trip and years side by side. They share one look and one set of numbers.
- **A flight spreadsheet**: one row per flight, ready for Excel, Google Sheets or Numbers.
- **Four distinct cover layouts**: route map, airport pin map, world globe and chronological journey ribbon.
- **Scheduled flight hours** using the advertised ticket duration or the dated schedule, adjusted for time zones.
- **Monthly and annual views**, airline mix, frequent directional routes, longest and shortest known scheduled legs.
- **A flight ledger** with evidence status for each included segment.
- **Every trip, start to finish**: flights grouped into trips from your home airport(s) and back, with dates, route, flights and hours for each.
- **Questions instead of guesses**: when a trip has an outbound but no return (or the other way round), it asks you about that exact flight, and you can answer in a word or send the e-ticket, boarding pass or a screenshot.
- **A gap audit** that distinguishes missing flights from trains, cars, airport transfers and trips spanning calendar years.
- **A full PDF report** (cover page, maps, charts, every trip and every flight) or just the cover image; offline HTML reports and standalone SVG covers too.

The skill is designed for more than a pretty map. It handles cancelled and missed flights, replacement tickets, codeshares, forwarded confirmations, unknown durations and incomplete inbox history. It never creates a return flight just to make the map look complete.

## Report covers and layouts

The PDF and web reports can open with one of four covers. Ask for one by name, in any of the four colors: **Route Atlas** (`routes`), **Airport Pins** (`points`), **World Globe** (`globe`) or **Journey Ribbon** (`journey`). Every layout works with every palette.

The previews below are original graphics built from one shared synthetic multi-region ledger, not the creator's flights. Download an HTML example and open it locally, or view the SVG cover directly:

| Graphic | Preview | Vector cover | Offline report |
| --- | --- | --- | --- |
| Route Atlas | [PNG](docs/previews/routes.png) | [SVG](docs/previews/routes.svg) | [HTML](docs/previews/routes.html) |
| Airport Pins | [PNG](docs/previews/points.png) | [SVG](docs/previews/points.svg) | [HTML](docs/previews/points.html) |
| World Globe | [PNG](docs/previews/globe.png) | [SVG](docs/previews/globe.svg) | [HTML](docs/previews/globe.html) |
| Journey Ribbon | [PNG](docs/previews/journey.png) | [SVG](docs/previews/journey.svg) | [HTML](docs/previews/journey.html) |

## Keep it: install the skill

A prompt with the link works right away in a chat that can download files. To have the skill there every time, add [`dist/flight-atlas.zip`](dist/flight-atlas.zip) to your AI. It holds only the skill, not this page or its pictures.

### Install in Claude (claude.ai, desktop and mobile apps)

1. Download [`dist/flight-atlas.zip`](dist/flight-atlas.zip). Use it rather than GitHub's "Download ZIP", which names the folder after the branch and adds the README.
2. In Claude, open **Settings** and find **Skills** (under Capabilities on most plans). Code execution needs to be on, because the skill runs its Python scripts.
3. Upload `flight-atlas.zip`, then switch the skill on.
4. Connect your email (for example Gmail) under Claude's connectors, or skip it and list your flights yourself.

Then ask: *"Use Flight Atlas to build my 2025 flight report."* Claude loads the skill when a request matches its description, so you don't need to name it every time. On Team and Enterprise plans an owner may need to allow custom skills first.

### Install in Claude Code

Copy the skill into a skills directory:

```bash
git clone https://github.com/Asif2BD/Flight-Atlas.git && cd Flight-Atlas
python3 scripts/package_skill.py --dest ~/.claude/skills    # every project on this computer
python3 scripts/package_skill.py --dest .claude/skills      # only the current project
```

Restart Claude Code (or start a new session) so it picks up the skill, then ask for a flight report or type `/flight-atlas`. Re-run with `--force` to update an existing copy. Keep your own ledgers and reports outside the skill folder.

### Other assistants (Codex, ChatGPT and others)

Unzip `dist/flight-atlas.zip` and install that folder with your assistant's skill installer. `agents/openai.yaml` carries the display name and default prompt for OpenAI hosts. Follow your environment's skill-management guidance rather than overwriting an existing installation.

### Connect email

Connect the mailbox you want the assistant to read through its normal secure connection flow. Without one, Flight Atlas asks you to connect it or to list your flights yourself. Flight Atlas does not include mailbox credentials, run an email server, or grant access by itself. Tool availability and connection permissions depend on your assistant.

Once it is installed, you don't need the link:

> Use Flight Atlas to create my 2025 annual report with the World Globe layout and Midnight colors. Calculate advertised flight hours and show any missing return segments separately.

> Create a one-time trip report for my Japan journey from June 4–18, 2025 with the Journey Ribbon layout and Boarding Pass colors. Separate trains from flights.

> Compare my flights from January 2023 through December 2025 with the Route Atlas layout and Executive colors. Flag differences in evidence coverage between years.

If your host supports skill invocation by name, use `/flight-atlas` (Claude Code) or `$flight-atlas` (Codex). Otherwise explicitly ask it to follow [SKILL.md](SKILL.md).

## Run the synthetic demo locally

The bundled scripts require **Python 3.10+** and use only the standard library. They do not access email or automatically parse PDF tickets. The assistant performs the evidence search and prepares a reviewed ledger; the scripts calculate and render that ledger.

```bash
mkdir -p output
python3 scripts/enrich.py assets/example-ledger.json --out output/ledger.json
python3 scripts/analyze.py output/ledger.json --out output/summary.json
python3 scripts/render_report.py output/summary.json \
  --out output/report.html --theme atlas --layout routes --cover output/cover.svg
python3 scripts/clarify.py output/summary.json        # questions about open trips, as a chat message
python3 scripts/export_pdf.py output/summary.json --out output/report.pdf
```

To draw all the sample pictures on this page from the made-up travelers, run `python3 tools/build.py --samples`.

Open `output/report.html` in your browser. Change `--layout` to `points`, `globe` or `journey` to compare graphics. Independently change `--theme` to `midnight`, `boarding-pass` or `executive` to compare colors. The example is entirely synthetic, not the creator's travel history. The cover is an editable vector file. `export_pdf.py` builds the full report PDF with headless Chrome, Chromium or Edge, WeasyPrint or wkhtmltopdf, whichever is installed; without any of them it keeps the full HTML so you can print it from a browser. Inspect the pages before sharing.

To regenerate all four gallery reports from the same richer synthetic example:

```bash
python3 scripts/analyze.py assets/example-layout-ledger.json --out output/gallery-summary.json
for layout in routes points globe journey; do
  python3 scripts/render_report.py output/gallery-summary.json \
    --out "output/$layout.html" --layout "$layout" --theme atlas \
    --cover "output/$layout.svg"
done
```

This loop deliberately keeps the color identical to demonstrate structural differences. PNG export uses an SVG renderer such as Inkscape; no image-generation model is used for geographic data.

For your own data, follow the [ledger contract](references/data-contract.md), keep it in a private directory, then run the same commands. Write ticket times as printed (`departure_local`, `arrival_local`) and let `enrich.py` add airport coordinates, countries, time zones and DST-correct offsets from the bundled airport table; look up a code with `python3 scripts/airports.py LIS`. To read an exported email cheaply, `python3 scripts/trim_email.py message.eml` keeps only its itinerary lines. Do not commit personal travel records into this public repository.

## How the numbers work

**One row means one physical flight segment**, not one email, ticket or booking. The reporting window uses the local departure date. Future bookings, cancelled or missed flights, replaced records and other travelers are excluded from the historical headline totals.

**Scheduled time is not airborne time.** Advertised block duration includes scheduled gate-to-gate time. Actual flight time, layovers and ground transfers are not mixed into that total. Unknown durations stay unknown, and the report shows how many legs have usable timing.

**Evidence is graded.** A ticket or boarding pass does not prove boarding. The default reconstructed report distinguishes confirmed/user-confirmed records from strongly supported and itinerary-only records. A stricter confirmed-only mode is available.

**Times and places come from reference data, not memory.** A bundled table of 7,900+ IATA airports supplies coordinates, countries and IANA time zones; UTC offsets are computed with Python's time-zone database, so clock changes are handled and impossible or ambiguous times are flagged instead of guessed.

**Maps show approximate connections, not GPS tracks.** Great-circle arcs use verified airport coordinates and split correctly at the date line. Airport-country counts include transit airports; they are not a count of countries entered or visited.

A connected inbox cannot guarantee a complete travel history. Missing mail, inaccessible attachments, bookings held in another account and uncertain passenger identities remain visible limitations.

## Privacy by design

- Read only authorized sources. No messages are sent, bookings changed or email state changed as part of reconstruction.
- Keep the detailed evidence ledger private and separate from shareable reports.
- Exclude raw emails, booking references, ticket numbers, barcodes, passport details, loyalty identifiers and private mailbox links from public covers.
- Inspect free-text titles and notes before sharing; escaping HTML is not a secret detector.
- Places the person wants private are taken out of every result, with their airports and the airlines that flew there. That covers what they named, not what someone could work out from dates, totals or the rest of the trip. Look through each result before sharing it.
- Publish or share travel history only when the person authorizes it.
- The repository contains generic code, public-domain map geometry and synthetic samples only.

## Files and extension points

```text
SKILL.md                    Assistant workflow and report/template selection
LICENSE                     MIT License
references/intake.md        Opening flow: connect email, or ask timeframe, design and gaps
agents/openai.yaml          Skill discovery metadata
scripts/airports.py         Bundled IATA airport lookup
scripts/enrich.py           Fills coordinates, countries, time zones and DST-correct offsets
scripts/trim_email.py       Keeps only itinerary lines from an exported email
scripts/analyze.py          Validation, inclusion, duration and analytics
scripts/render_report.py    Offline HTML, SVG maps, charts and covers
scripts/layouts.py          Airport Pins, World Globe and Journey Ribbon graphics
scripts/trips.py            Groups flights into trips and finds open outbound/return legs
scripts/clarify.py          Words the open-trip questions as one chat message
scripts/passport_card.py    Flight Passport: the phone-sized picture, as PNG, HTML or SVG
scripts/share_cards.py      Countries, globe, one trip and years: the other four pictures
scripts/flight_list.py      Every flight as a spreadsheet file (CSV)
scripts/export_pdf.py       Full report PDF (cover page, trips, ledger) with any available engine
scripts/package_skill.py    Builds the clean installable folder and zip (no docs/)
scripts/test_*.py           Synthetic regression tests
references/                Evidence rules, data contract, designs and QA
assets/themes.json          Four ready-made visual themes
assets/world-land.geojson   Natural Earth geographic geometry
assets/airports.csv         IATA airport coordinates, countries and time zones (MIT, mwgg/Airports)
assets/passport/            Fonts, flags and preview for the Flight Passport, with their licences
assets/example-ledger.json  Safe synthetic input
assets/template-preview.png Design gallery shown when choosing a layout
prompts/prompts.json        The ready-made prompts and their link: the one place to change them
prompts/adopt.md            Start page for an AI that was sent the link
tools/build.py              Rebuilds this page's prompts, the prompt files, the samples and the ZIP
examples/                   Made-up travelers behind the sample pictures
dist/flight-atlas.zip       The skill, ready to upload
docs/                       GitHub pictures only; not part of the installed skill
```

Add a theme in `assets/themes.json`, or extend the schema with optional fields while preserving existing definitions. Potential future modules include regional covers, photo journals, calendar heatmaps, cabin mix and cost analytics. Spend, emissions and delay metrics need their own evidence and clear methodology; they are not guessed from the default ledger.

## Validate changes

```bash
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 -B -m unittest discover -s tests
```

Tests cover the airport table, DST conversion and gaps, email trimming, time-zone arithmetic, date-line routes, duplicate records, exclusions, missing durations, cross-year boundaries, ground-transfer explanations, privacy filtering and all four themes. Follow the [validation checklist](references/validation.md) for real reports, including visual inspection at desktop/mobile widths and after PDF export.

## Creator and attribution

**Flight Atlas by M Asif Rahman · [AR.bd](https://AR.bd).** Preserve this creator credit and website link in the skill, documentation, reports and previews. On personal reports and covers the credit is a small footer line ("Made with Flight Atlas by M Asif Rahman · AR.bd"), so people are comfortable sharing their own cover. Individual reports remain evidence-based reconstructions for their users, not travel records independently verified by the creator.

Coastlines: [Natural Earth](https://www.naturalearthdata.com/), public domain. See [map attribution](assets/MAP-LICENSE.md). Airport data: [mwgg/Airports](https://github.com/mwgg/Airports), MIT. See [airport data attribution](assets/AIRPORTS-LICENSE.md). Flight Passport card: [Barlow](https://github.com/jpt/barlow) and [IBM Plex Mono](https://github.com/IBM/plex) fonts, SIL Open Font License; flags from [circle-flags](https://github.com/HatScripts/circle-flags), MIT. See [card attribution](assets/passport/LICENSES.md). Code and documentation are released under the [MIT License](LICENSE), © 2026 M Asif Rahman.
