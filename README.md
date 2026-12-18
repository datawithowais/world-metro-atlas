# World Metro Atlas

How the world's metro and rail transit systems run, read from their open timetables.

**Live site:** https://datawithowais.github.io/world-metro-atlas/

The atlas applies one method to 55 metro and urban rail systems in several world regions. For each city it
reports lines, stations, route length, peak trains per hour, peak headway, first and last trains, weekday against
weekend service, trains in service through the day and average scheduled speed, with notes on data quality. Every
figure comes from an official GTFS feed listed in the [Mobility Database](https://mobilitydatabase.org).

Analysis by [Muhammad Owais](https://www.linkedin.com/in/muhammad-owais-data-scientist/), transportation data scientist.

## Why

Timetables are the one transit dataset that most cities publish in the same format. Read with the same rules, they
allow a fair, repeatable comparison of how much service each system plans and when. They do not show ridership or
what actually ran on the day, and this project does not claim to.

## Method

| Figure | How it is calculated |
|---|---|
| Sample weekday | The Tuesday, Wednesday or Thursday with the most common number of rail trips in an eight-week window from the analysis date (or the weeks the feed covers). Saturday and Sunday are chosen the same way. |
| Modes | Metro (GTFS route type 1) and monorail (12). Where a city's main rapid transit is coded as light rail (0) or rail (2), those routes are used and the page says so. |
| Line | Routes grouped by their public short name, or long name when there is no short name. |
| Station | Parent station where the feed defines one; otherwise stops sharing a name. |
| Route length | Distinct pairs of consecutive stations, straight-line distance, scaled by the ratio of track shape length to straight-line length seen on that line's trips. A section shared by two lines counts once in the network total. |
| Peak trains per hour | At each line's busiest platform and direction, the largest number of departures in one clock hour on the sample weekday. |
| Peak headway | 60 minutes divided by peak trains per hour. |
| Service span | First and last departure of any trip from its first stop on the sample weekday. |
| Trains in service | Trips between first departure and last arrival, counted every five minutes on a 24-hour clock. |
| Average speed | Total trip distance divided by total trip time, end to end, including dwell at stations. |
| Quality checks | Share of trips with track shapes, segments with zero scheduled time, segments implying more than 130 km/h, and whether the feed calendar covers the analysis date. |

More detail: [method page](https://datawithowais.github.io/world-metro-atlas/method.html) and the docstring at the top of `src/metrics.py`.

## Cities and data licences

| City | Country | System | Feed | Publisher | Licence |
|---|---|---|---|---|---|
| [Adelaide](https://datawithowais.github.io/world-metro-atlas/cities/adelaide.html) | Australia | Adelaide Metro trains | mdb-660 | Adelaide Metro | not stated in catalog |
| [Auckland](https://datawithowais.github.io/world-metro-atlas/cities/auckland.html) | New Zealand | AT Metro trains | mdb-1029 | Auckland Transport | not stated in catalog |
| [Baltimore](https://datawithowais.github.io/world-metro-atlas/cities/baltimore.html) | United States | Metro SubwayLink | mdb-470 | Maryland Transit Administration Metro Subway | not stated in catalog |
| [Bangkok](https://datawithowais.github.io/world-metro-atlas/cities/bangkok.html) | Thailand | rail transit | mdb-1831 | Office of Transport and Traffic Policy and Planning | [link](https://creativecommons.org/licenses/by/4.0/) |
| [Barcelona](https://datawithowais.github.io/world-metro-atlas/cities/barcelona.html) | Spain | Metro | mdb-2359 | Transports Metropolitans de Barcelona (TMB) | [link](https://developer.tmb.cat/) |
| [Bengaluru](https://datawithowais.github.io/world-metro-atlas/cities/bengaluru.html) | India | Namma Metro | mdb-3634 | Namma Metro | not stated in catalog |
| [Berlin](https://datawithowais.github.io/world-metro-atlas/cities/berlin.html) | Germany | U-Bahn | mdb-3233 | Verkehrsverbund Berlin-Brandenburg (VBB) | [link](https://creativecommons.org/licenses/by/4.0/deed.en) |
| [Bilbao](https://datawithowais.github.io/world-metro-atlas/cities/bilbao.html) | Spain | Metro | mdb-3052 | Metro Bilbao | [link](https://data.ctb.eus/en/pages/legal-notice) |
| [Boston](https://datawithowais.github.io/world-metro-atlas/cities/boston.html) | United States | Subway | mdb-437 | Massachusetts Bay Transportation Authority (MBTA) | [link](https://www.mass.gov/files/documents/2017/10/27/develop_license_agree_0.pdf) |
| [Brussels](https://datawithowais.github.io/world-metro-atlas/cities/brussels.html) | Belgium | Metro | mdb-3675 | Société des Transports Intercommunaux de Bruxelles/Maatschappij voor het Intercommunaal Vervoer te Brussel (STIB / MIVB) | [link](https://data.belgianmobility.io/en/terms.html) |
| [Bucharest](https://datawithowais.github.io/world-metro-atlas/cities/bucharest.html) | Romania | Metro | mdb-2098 | Asociația de Dezvoltare Intercomunitară pentru Transport Public București – Ilfov (TPBI) | not stated in catalog |
| [Budapest](https://datawithowais.github.io/world-metro-atlas/cities/budapest.html) | Hungary | Metro | mdb-990 | Budapesti Közlekedési Központ (BKK) | not stated in catalog |
| [Cairo](https://datawithowais.github.io/world-metro-atlas/cities/cairo.html) | Egypt | Metro | mdb-3354 | Cairo Metro | [link](https://creativecommons.org/licenses/by-nc-sa/2.0/) |
| [Canberra](https://datawithowais.github.io/world-metro-atlas/cities/canberra.html) | Australia | Light Rail | mdb-935 | Canberra Metro Operations | [link](https://creativecommons.org/licenses/by/4.0/legalcode) |
| [Chicago](https://datawithowais.github.io/world-metro-atlas/cities/chicago.html) | United States | L | mdb-389 | Chicago Transit Authority (CTA) | not stated in catalog |
| [Dubai](https://datawithowais.github.io/world-metro-atlas/cities/dubai.html) | United Arab Emirates | Metro | mdb-3359 | Road and Transport Authority (RTA) | [link](https://data.dubai/documents/20117/0/Open+Data+License+-+English+%284%29.pdf/b4116590-0abb-ee75-5d74-ca33eca79b64) |
| [Dublin](https://datawithowais.github.io/world-metro-atlas/cities/dublin.html) | Ireland | Luas | mdb-2638 | LUAS | [link](https://www.transportforireland.ie/transitData/PT_Data.html) |
| [Guadalajara](https://datawithowais.github.io/world-metro-atlas/cities/guadalajara.html) | Mexico | Mi Tren | mdb-3632 | Secretaría de Transporte del Estado de Jalisco (SETRAN) | not stated in catalog |
| [Helsinki](https://datawithowais.github.io/world-metro-atlas/cities/helsinki.html) | Finland | Metro | mdb-865 | Helsingin seudun liikenne (HSL) | [link](http://developer.reittiopas.fi/pages/en/home.php) |
| [Hyderabad](https://datawithowais.github.io/world-metro-atlas/cities/hyderabad.html) | India | Metro | mdb-2457 | Hyderabad Metro Rail Ltd. | [link](https://hmrl.co.in/open-data.html) |
| [Izmir](https://datawithowais.github.io/world-metro-atlas/cities/izmir.html) | Turkiye | Metro | mdb-1824 | METRO İZMİR | [link](https://acikveri.bizizmir.com/dataset/toplu-ulasim-gtfs-verileri/resource/c2995cbe-2e89-451b-86e7-2cc2a4f4a94a) |
| [Jakarta](https://datawithowais.github.io/world-metro-atlas/cities/jakarta-mrt.html) | Indonesia | MRT | mdb-3723 | PT MRT Jakarta | not stated in catalog |
| [Jakarta (LRT Jabodebek)](https://datawithowais.github.io/world-metro-atlas/cities/jakarta-lrt-jabodebek.html) | Indonesia | LRT Jabodebek | mdb-3693 | LRT Jabodebek | not stated in catalog |
| [Kuala Lumpur](https://datawithowais.github.io/world-metro-atlas/cities/kuala-lumpur.html) | Malaysia | Rapid KL rail | tld-6771 | Prasarana Malaysia | not stated in catalog |
| [Lille](https://datawithowais.github.io/world-metro-atlas/cities/lille.html) | France | Metro | tdg-81995 | Métropole Européenne de Lille  | [link](https://www.data.gouv.fr/pages/legal/licences/etalab-2.0) |
| [Lisbon](https://datawithowais.github.io/world-metro-atlas/cities/lisbon.html) | Portugal | Metro | tld-716 | Metro de Lisboa (Metro) | not stated in catalog |
| [Los Angeles](https://datawithowais.github.io/world-metro-atlas/cities/los-angeles.html) | United States | Metro Rail | mdb-30 | Los Angeles County Metropolitan Transportation Authority (LA Metro) | [link](https://developer.metro.net/terms-conditions/) |
| [Lyon](https://datawithowais.github.io/world-metro-atlas/cities/lyon.html) | France | Metro | tdg-81943 | SYTRAL Mobilités | [link](https://wiki.lafabriquedesmobilites.fr/wiki/Licence_Mobilit%C3%A9s) |
| [Madrid](https://datawithowais.github.io/world-metro-atlas/cities/madrid.html) | Spain | Metro | mdb-794 | Metro de Madrid | [link](http://www.crtm.es/licencia-de-uso) |
| [Marseille](https://datawithowais.github.io/world-metro-atlas/cities/marseille.html) | France | Metro | tdg-39589 | Métropole d'Aix-Marseille-Provence | [link](https://www.data.gouv.fr/pages/legal/licences/etalab-2.0) |
| [Miami](https://datawithowais.github.io/world-metro-atlas/cities/miami.html) | United States | Metrorail | mdb-331 | Miami-Dade Transit | not stated in catalog |
| [Milan](https://datawithowais.github.io/world-metro-atlas/cities/milan.html) | Italy | Metro | mdb-2666 | Azienda Trasporti MIlanesi (ATM) | [link](https://dati.comune.milano.it/dataset/ds929-orari-del-trasporto-pubblico-locale-nel-comune-di-milano-in-formato-gtfs) |
| [Montreal](https://datawithowais.github.io/world-metro-atlas/cities/montreal.html) | Canada | Metro | mdb-2126 | Société de transport de Montréal (STM) | [link](https://www.stm.info/en/about/developers/terms-use) |
| [Munich](https://datawithowais.github.io/world-metro-atlas/cities/munich.html) | Germany | U-Bahn | mdb-2333 | Münchner Verkehrsgesellschaft (MVG) | [link](https://www.mvg.de/verbindungen/Fahrplandaten.html) |
| [New York](https://datawithowais.github.io/world-metro-atlas/cities/new-york.html) | United States | Subway | mdb-516 | Metropolitan Transit Authority (MTA) | not stated in catalog |
| [Paris](https://datawithowais.github.io/world-metro-atlas/cities/paris.html) | France | Metro | tdg-80921 | Île-de-France Mobilités | [link](https://wiki.lafabriquedesmobilites.fr/wiki/Licence_Mobilit%C3%A9s) |
| [Perth](https://datawithowais.github.io/world-metro-atlas/cities/perth.html) | Australia | Transperth Trains | mdb-1086 | Transperth | [link](https://www.transperth.wa.gov.au/About/Spatial-Data-Access) |
| [Prague](https://datawithowais.github.io/world-metro-atlas/cities/prague.html) | Czechia | Metro | mdb-767 | Prazska integrovana doprava (PID) | [link](https://pid.cz/o-systemu/opendata/) |
| [Rennes](https://datawithowais.github.io/world-metro-atlas/cities/rennes.html) | France | Metro | tdg-83281 | STAR | [link](https://opendatacommons.org/licenses/odbl/1.0/) |
| [Rome](https://datawithowais.github.io/world-metro-atlas/cities/rome.html) | Italy | Metro | mdb-1294 | Roma Servizi per la Mobilità | [link](https://romamobilita.it/it/tecnologie/open-data/dataset) |
| [San Francisco Bay Area](https://datawithowais.github.io/world-metro-atlas/cities/san-francisco-bay-area.html) | United States | BART | mdb-53 | Bay Area Rapid Transit (BART) | [link](http://www.bart.gov/schedules/developers/developer-license-agreement) |
| [Santiago](https://datawithowais.github.io/world-metro-atlas/cities/santiago.html) | Chile | Metro | mdb-3357 | Red Metropolitana de Movilida, EFE Trenes de Chile, Bus de Acercamiento Aeropuerto, Metro de Santiago | [link](https://www.dtpm.cl/index.php/gtfs-vigente) |
| [Seattle](https://datawithowais.github.io/world-metro-atlas/cities/seattle.html) | United States | Link light rail | mdb-3728 | Sound Transit | not stated in catalog |
| [Seville](https://datawithowais.github.io/world-metro-atlas/cities/seville.html) | Spain | Metro | mdb-2781 | Metro de Sevilla | [link](https://nap.transportes.gob.es/licencia-datos) |
| [Sofia](https://datawithowais.github.io/world-metro-atlas/cities/sofia.html) | Bulgaria | Metro | mdb-2848 | Urban Mobility Center - Sofia Traffic | [link](https://www.sofiatraffic.bg/bg/info-center/gtfs-danni) |
| [Tokyo (Toei)](https://datawithowais.github.io/world-metro-atlas/cities/tokyo-toei.html) | Japan | Toei Subway | mdb-3176 | Tokyo Metropolitan Bureau of Transportation - Toei Train | [link](https://creativecommons.org/licenses/by/4.0/) |
| [Toronto](https://datawithowais.github.io/world-metro-atlas/cities/toronto.html) | Canada | Subway | mdb-732 | Toronto Transit Commission (TTC) | [link](https://open.toronto.ca/dataset/ttc-routes-and-schedules/) |
| [Toulouse](https://datawithowais.github.io/world-metro-atlas/cities/toulouse.html) | France | Metro | tdg-81678 | Toulouse métropole | [link](https://opendatacommons.org/licenses/odbl/1.0/) |
| [Turin](https://datawithowais.github.io/world-metro-atlas/cities/turin.html) | Italy | Metro | mdb-3587 | Gruppo Torinese Trasporti (GTT) | [link](https://proxy.busone.app/gtt/readme) |
| [Valencia](https://datawithowais.github.io/world-metro-atlas/cities/valencia.html) | Spain | Metrovalencia | mdb-2830 | FGV - Generalitat Valenciana Metro de Valencia | [link](https://nap.transportes.gob.es/licencia-datos) |
| [Vancouver](https://datawithowais.github.io/world-metro-atlas/cities/vancouver.html) | Canada | SkyTrain | mdb-696 | TransLink Vancouver | [link](https://www.translink.ca/about-us/doing-business-with-translink/app-developer-resources/gtfs/gtfs-data) |
| [Vienna](https://datawithowais.github.io/world-metro-atlas/cities/vienna.html) | Austria | U-Bahn | mdb-648 | Wiener Lokalbahnen (WLB), Wiener Linien | not stated in catalog |
| [Warsaw](https://datawithowais.github.io/world-metro-atlas/cities/warsaw.html) | Poland | Metro | mdb-2092 | Warszawski Transport Publiczny (ZTM Warszawa) | [link](http://creativecommons.org/publicdomain/zero/1.0/) |
| [Washington DC](https://datawithowais.github.io/world-metro-atlas/cities/washington-dc.html) | United States | Metrorail | mdb-1847 | Washington Metropolitan Area Transit Authority (WMATA) | [link](https://developer.wmata.com/license) |
| [Wellington](https://datawithowais.github.io/world-metro-atlas/cities/wellington.html) | New Zealand | Metlink rail | mdb-1132 | Metlink | [link](http://www.metlink.org.nz/customer-services/general-transit-feed-specification/) |

Download dates, file sizes and SHA-256 checksums are in `output/download_log.csv` and `output/feeds.csv`. Where the
catalog lists no licence, the publisher's own terms apply; only derived statistics are published here, not the feeds.

## Not included

- Kyiv (mdb-3230): The Kyiv feed in the catalog covers buses, trolleybuses and trams only; the metro is not in it.
- Baku (mdb-3629): The community Baku feed in the catalog covers buses only.
- Melbourne (mdb-3670): The feed in the catalog is 309 MB, over the 300 MB limit used for this version.
- London: No GTFS feed for the Underground was found in the Mobility Database catalog (checked 18 Dec 2026).
- Tokyo Metro: Only the Toei subway lines have an open GTFS feed in the catalog; Tokyo Metro lines are not covered.
- Seoul: No GTFS feed found in the Mobility Database catalog.
- Beijing and Shanghai: No GTFS feed found in the Mobility Database catalog.
- Hong Kong: The catalog's Hong Kong feed is described as aggregate headway information rather than a full timetable; it was not used.
- Taipei: No GTFS feed found in the Mobility Database catalog.
- Stockholm: No separate metro GTFS feed in the catalog; the regional Trafiklab feeds need an API key.
- Oslo and Copenhagen: Only large national aggregate feeds are listed; left for a later version.
- Athens: The catalog lists the OASA rail feed as inactive.
- Porto: The Metro do Porto feeds in the catalog are deprecated.
- Istanbul: The catalog entry has no download link.
- Mexico City: The catalog entry is deprecated and has no download link.
- Philadelphia: The SEPTA feeds in the catalog are marked future and were not checked.
- Atlanta: The MARTA feed in the catalog is marked inactive.
- Sydney: The open feed needs an API key; the catalog copy is deprecated.
- Tel Aviv: The national Israeli feed mixes the Tel Aviv and Jerusalem light rail lines under route numbers and Hebrew-only names that could not be separated reliably in this version.
- Sao Paulo: The SPTrans feed lists the Metro and CPTM lines as hourly frequencies that are the same on every day of the week (down to one train a minute at peak), which does not match the day-to-day pattern of an operating timetable; left out.
- Delhi NCR (Namo Bharat RRTS): The catalog feed (mdb-3665) contains only two bus routes, not the rail service.
- Manila: The latest feed in the catalog (mdb-1106) ended in June 2020, during pandemic service changes, so it was not used.
- Singapore: The only openly licensed feed in the catalog (mdb-3409) is community-built, weekday-only, and its frequency tables give peak values that could not be checked against an official timetable.
- Algiers: The catalog feed (mdb-1199) is a 2019 national rail timetable (SNTF) and does not include the Algiers Metro.
- Nairobi: The Kenya Railways feed (mdb-3712) has malformed files (semicolon-separated trips) and covers intercity trains, not urban rail.
- Casablanca: The tramway feed in the catalog (mdb-3462, not marked official) has no Saturday trips and running times that imply about 41 km/h end to end, much faster than street tramways usually run, so the times look schematic; left out.
- Brisbane: The Translink SEQ feed publishes rail routes as origin and destination pairs (57 of them on a weekday), which this method cannot group into lines without hand-made rules; left for a later version.

## Outputs

- `docs/` static website for GitHub Pages (index, method, one page per city, charts, sitemap).
- `output/all_cities_metrics.csv` one row per city.
- `output/cities/<city>/` `summary.json`, `lines.csv`, `trains_in_service.csv`, `hourly_departures_count_point.csv`.
- `output/feeds.csv`, `output/download_log.csv`, `output/run_status.csv`, `output/skipped.csv`.

## How to run

Python 3.10 or newer with pandas, numpy and matplotlib (`pip install -r requirements.txt`).

```
cd src
python download.py            # fetch feeds listed in cities.csv (raw files stay outside the repo, see config.py)
python run_all.py             # metrics, CSV files and charts for every downloaded feed
python build_site.py          # HTML pages, sitemap, README and feeds.csv
```

Settings (data folder, analysis date, window length, speed threshold) are at the top of `src/config.py`. The list
of cities, the GTFS route types used for each and any per-city adjustments are in `src/cities.csv`. The Mobility
Database catalog is read from `feeds_v2.csv` (https://files.mobilitydatabase.org/feeds_v2.csv).

## Licence

Code: MIT (see `LICENSE`). Data: each feed keeps its own licence (table above).
