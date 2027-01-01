# Travel-sharing visual patterns

Flight Atlas by **M Asif Rahman** · [AR.bd](https://AR.bd)

Research checked 2026-11-10. These are established product examples, not a quantitative popularity ranking. Flight Atlas implements original graphics based on broad conventions; it does not copy screenshots, branded assets, typography systems, logos or proprietary code.

| Source | Observed convention | Flight Atlas adaptation |
| --- | --- | --- |
| Flight-history and flight-tracking apps in general | Personal flight history on a global map, route statistics and shareable formats | Route Atlas: real coastlines, airport-to-airport arcs, concise numbers and honest duration coverage |
| [Pin Traveler](https://pintraveler.net/) and [official app listing](https://apps.apple.com/us/app/pin-traveler-track-travel-map/id1335839375) | Pin maps, personal place collections, statistics and ready-made sharing cards | Airport Pins: point-only geographic footprint and airport key, not a claim that a transit passenger visited a city |
| [TravelBoast](https://travelboast.com/) | Globe/3D route maps and travel-video sharing | World Globe: original static orthographic hemispheres with clipped routes, covering both sides of the world; no animation or video export is claimed |
| [Polarsteps Unpacked](https://www.polarsteps.com/news/polarsteps-unpacked-and-2025-travel-report-the-year-in-travel) | Story-driven yearly recap with personal travel statistics | Journey Ribbon: chronological flight chapters and summary figures rather than another recolored map |
| [Skratch](https://www.skratch.world/) | Personalized place maps and a timeline of trips | Explicit separation between geographic footprint and chronological narrative |

## Data and design boundaries

- All four graphics render the **same analyzed snapshot**. Layout choice cannot change totals or include excluded flights.
- Routes show approximate great-circle connections, not actual flown tracks or aircraft position.
- Points mean airports in included records, including transit. Countries are filled only where the record shows a stay (the rules in `places.py`), never for an airport used to change planes.
- Globe views must hide far-side features and disclose the projection. Multiple hemispheres avoid silently losing a distant region.
- Journey lines represent order, not a flight between every adjacent airport. Missing links and ground transfers remain explicit in the audit, not invented connectors.
- The Flight Passport card takes its look from real passport pages (guilloche lines, a perforated name, two code lines) and is drawn with openly licensed fonts, flags and map data. It uses no other product's name, logo or assets.
- No passport imagery implies an actual border stamp; no boarding-card barcode or ticket identifier is generated.
- Use the same synthetic ledger for the gallery so readers can compare composition independently of data.
- Keep credit **M Asif Rahman** and website **https://AR.bd** on each delivered graphic, as a small footer line on personal covers so people are comfortable sharing them. The creator is not the person whose travel is depicted.

## Future options, not implemented claims

Animated globe reels, photo journals, maps centred on the Pacific and region-specific covers could extend this system. They require suitable input evidence, rendering support and privacy review. A style being common in a third-party app does not mean Flight Atlas already provides that app's features.
