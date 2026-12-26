"""Build the static website (docs/) from output/cities/*/summary.json.

Pages: index.html (comparison table), method.html, cities/<slug>.html, sitemap.xml, robots.txt.
All text is generated from the computed numbers; nothing is typed in by hand per city.
"""
import csv
import datetime as dt
import html
import json
import os
import statistics

import pandas as pd

from config import (OUTPUT_DIR, SITE_DIR, SITE_BASE, AUTHOR, AUTHOR_ROLE, LINKEDIN, GITHUB, REPO,
                    CATALOG_CSV, ANALYSIS_DATE, MAX_PLAUSIBLE_KMH, load_cities)

E = html.escape
BUILD_DATE = ANALYSIS_DATE

CSS = """
:root{--ink:#1f2933;--muted:#5f6b7a;--line:#e3e7ec;--accent:#1c5d99;--bg:#fbfbfc}
*{box-sizing:border-box}
body{margin:0;font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg)}
header.site{border-bottom:1px solid var(--line);background:#fff}
header.site div{max-width:980px;margin:0 auto;padding:14px 20px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
header.site a{color:var(--ink);text-decoration:none;font-weight:600}
header.site nav a{font-weight:400;color:var(--muted);margin-left:16px}
main{max-width:980px;margin:0 auto;padding:24px 20px 48px}
h1{font-size:1.9rem;line-height:1.25;margin:.2em 0 .3em}
h2{font-size:1.25rem;margin:2em 0 .6em;padding-top:.4em;border-top:1px solid var(--line)}
p.lead{font-size:1.08rem;color:#334155}
.byline{color:var(--muted);font-size:.93rem;margin-bottom:1.4em}
.byline a,main a{color:var(--accent)}
table{border-collapse:collapse;width:100%;font-size:.92rem;background:#fff}
th,td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#f3f5f7;font-weight:600;white-space:nowrap}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:6px}
table.sortable th{cursor:pointer;user-select:none}
table.sortable th:after{content:" \\2195";color:#b0b8c2;font-size:.8em}
.kpis{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px;margin:1em 0}
.kpi{background:#fff;border:1px solid var(--line);border-radius:6px;padding:10px 12px}
.kpi b{display:block;font-size:1.35rem}
.kpi span{color:var(--muted);font-size:.85rem}
figure{margin:1.2em 0;background:#fff;border:1px solid var(--line);border-radius:6px;padding:10px}
figure img{max-width:100%;height:auto;display:block}
figcaption{color:var(--muted);font-size:.88rem;margin-top:6px}
ul.obs li{margin-bottom:.55em}
.note{background:#fff8e6;border:1px solid #f1e0b0;border-radius:6px;padding:10px 14px;font-size:.93rem}
footer{border-top:1px solid var(--line);color:var(--muted);font-size:.88rem}
footer div{max-width:980px;margin:0 auto;padding:18px 20px}
.small{font-size:.88rem;color:var(--muted)}
"""

SORT_JS = """
<script>
document.querySelectorAll('table.sortable').forEach(function(t){
 t.querySelectorAll('th').forEach(function(th,i){th.addEventListener('click',function(){
  var b=t.tBodies[0],r=Array.from(b.rows),asc=th.dataset.asc!=='1';th.dataset.asc=asc?'1':'0';
  r.sort(function(x,y){var a=x.cells[i].dataset.v||x.cells[i].textContent,c=y.cells[i].dataset.v||y.cells[i].textContent;
   var na=parseFloat(a),nc=parseFloat(c);if(!isNaN(na)&&!isNaN(nc)){return asc?na-nc:nc-na}
   return asc?a.localeCompare(c):c.localeCompare(a)});r.forEach(function(x){b.appendChild(x)})})})});
</script>"""


def gtfs_time(t):
    """'24:35' -> '00:35 (next day)'."""
    if not t:
        return "n/a"
    h, m = map(int, t.split(":"))
    if h >= 24:
        return f"{h-24:02d}:{m:02d} (next day)"
    return f"{h:02d}:{m:02d}"


def fmt_int(x):
    return f"{int(round(x)):,}"


def fmt_num(x, nd=1):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "n/a"
    s = f"{x:,.{nd}f}"
    return s[:-2] if s.endswith(".0") else s


def day_label(d):
    if not d:
        return "none in window"
    return dt.date.fromisoformat(d).strftime("%a %d %b %Y")


def page(title, desc, canonical, body, rel_root, og_image=None, jsonld=None):
    img = f'<meta property="og:image" content="{E(og_image)}">\n' if og_image else ""
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>\n' if jsonld else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="author" content="{E(AUTHOR)}">
<meta name="robots" content="max-image-preview:large">
<link rel="canonical" href="{E(canonical)}">
<meta property="og:type" content="article">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{E(canonical)}">
<meta property="og:site_name" content="World Metro Atlas">
{img}<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
{ld}<style>{CSS}</style>
</head>
<body>
<header class="site"><div><a href="https://datawithowais.github.io/">Muhammad Owais</a> <a href="{SITE_BASE}">World Metro Atlas</a>
<nav><a href="{SITE_BASE}#cities">Cities</a><a href="{rel_root}method.html">Method</a><a href="{REPO}">Code and data</a></nav></div></header>
<main>
{body}
</main>
<footer><div><p><a href="https://datawithowais.github.io/london-bus-performance/">London buses</a> &nbsp; <a href="https://datawithowais.github.io/new-york-bus-performance/">New York buses</a> &nbsp; <a href="https://datawithowais.github.io/chicago-bus-performance/">Chicago buses</a> &nbsp; <a href="https://datawithowais.github.io/world-metro-atlas/">Metros in 55 cities</a> &nbsp; <a href="https://datawithowais.github.io/brt-ridership-data/">Bus rapid transit data</a> &nbsp; <a href="https://datawithowais.github.io/bus-ridership-by-route/">Bus ridership datasets</a> &nbsp; <a href="https://datawithowais.github.io/articles/">Articles</a> &nbsp; <a href="https://datawithowais.github.io/tools/">Calculators</a> &nbsp; <a href="https://datawithowais.github.io/glossary/">Glossary</a> &nbsp; <a href="https://datawithowais.github.io/about/">About</a></p>Analysis by <a href="https://datawithowais.github.io/about/">{E(AUTHOR)}</a>, {AUTHOR_ROLE}. Code: <a href="{GITHUB}">github.com/datawithowais</a>.
Built from official GTFS schedules listed in the <a href="https://mobilitydatabase.org">Mobility Database</a>. Figures describe scheduled service only, not ridership or actual operations.</div></footer>
</body>
</html>
"""


def byline():
    return (f'<p class="byline">Analysis by <a href="https://datawithowais.github.io/about/">{E(AUTHOR)}</a>, {AUTHOR_ROLE} '
            f'(<a href="{GITHUB}">GitHub</a>). Built from published schedule data.</p>')


def load_catalog():
    rows = {}
    with open(CATALOG_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows[r["id"]] = r
    return rows


def load_downloads():
    p = os.path.join(OUTPUT_DIR, "download_log.csv")
    with open(p, encoding="utf-8") as f:
        return {r["feed_id"]: r for r in csv.DictReader(f)}


# --------------------------------------------------------------------- observations
def observations(s, lines, med):
    obs = []
    wd = day_label(s["weekday_date"])
    obs.append(
        f"The {E(s['city'])} {E(s['system'])} schedule lists {s['lines']} line{'s' if s['lines'] != 1 else ''} and "
        f"{s['stations']} stations, with about {fmt_num(s['route_km'], 0)} km of route. On the sample weekday "
        f"({wd}) it schedules {fmt_int(s['weekday_trips'])} train trips.")
    top = lines.iloc[0]
    t = (f"The most frequent line is {E(str(top['line']))}, with {int(top['peak_trains_per_hour'])} trains in its "
         f"busiest hour ({top['peak_hour']}) at {E(str(top['count_point']))} {E(str(top.get('count_direction', '')))}, "
         f"about one train every "
         f"{fmt_num(top['peak_headway_min'])} minutes.")
    if s["lines"] > 1:
        t += (f" The median line runs {fmt_num(s['median_peak_tph'])} trains per hour at its peak; the median across "
              f"all cities in this atlas is {fmt_num(med['median_peak_tph'])}.")
    obs.append(t)
    peak, mid = s["peak_trains_in_service"], s["midday_in_service"]
    if peak:
        r = mid / peak
        if r >= 0.85:
            obs.append(f"Service is close to flat through the day: at midday about {r:.0%} as many trains are "
                       f"running as at the busiest moment ({peak} trains around {s['peak_in_service_time']}).")
        elif r < 0.65:
            obs.append(f"The weekday has a clear rush-hour peak: {peak} trains are scheduled to be running around "
                       f"{s['peak_in_service_time']}, against about {mid} at midday ({r:.0%} of the peak).")
        else:
            obs.append(f"The weekday peak is moderate: {peak} trains are running around {s['peak_in_service_time']} "
                       f"and about {mid} at midday ({r:.0%} of the peak).")
    wdt = s["weekday_trips"]
    if s["saturday_trips"] or s["sunday_trips"]:
        sat = s["saturday_trips"] / wdt if wdt else 0
        sun = s["sunday_trips"] / wdt if wdt else 0
        t = (f"Saturday has {sat:.0%} of the weekday trips and Sunday {sun:.0%}" if s["sunday_trips"] else
             f"Saturday has {sat:.0%} of the weekday trips; the schedule shows no Sunday service in the sample window")
        if not s["saturday_trips"]:
            t = (f"The schedule shows no Saturday service in the sample window; Sunday has {sun:.0%} of the "
                 f"weekday trips")
        t += f" (atlas medians: {med['sat_share']:.0%} and {med['sun_share']:.0%})."
        obs.append(t)
    else:
        obs.append("The feed shows no weekend service for these lines in the sample window; some feeds describe weekdays only (see the notes below).")
    if s["hours_with_service"] >= 24:
        t = ("Trains are scheduled in every hour of the weekday, including overnight, so there is no first or "
             "last train to report.")
    else:
        t = (f"The first weekday departure is at {gtfs_time(s['first_departure'])} and the last at "
             f"{gtfs_time(s['last_departure'])}.")
    if s["avg_speed_kmh"]:
        cmp = "above" if s["avg_speed_kmh"] > med["avg_speed_kmh"] else "below"
        if abs(s["avg_speed_kmh"] - med["avg_speed_kmh"]) < 1:
            cmp = "close to"
        t += (f" Average scheduled speed, end to end including station stops, is {fmt_num(s['avg_speed_kmh'])} km/h, "
              f"{cmp} the atlas median of {fmt_num(med['avg_speed_kmh'])} km/h; the average trip covers "
              f"{fmt_num(s['avg_trip_km'])} km in {fmt_num(s['avg_trip_min'], 0)} minutes.")
    obs.append(t)
    return obs


def medians(summaries):
    def m(vals):
        vals = [v for v in vals if v is not None and not (isinstance(v, float) and pd.isna(v))]
        return statistics.median(vals) if vals else 0
    return {
        "median_peak_tph": m([s["median_peak_tph"] for s in summaries]),
        "avg_speed_kmh": m([s["avg_speed_kmh"] for s in summaries]),
        "sat_share": m([s["saturday_trips"] / s["weekday_trips"] for s in summaries if s["weekday_trips"]]),
        "sun_share": m([s["sunday_trips"] / s["weekday_trips"] for s in summaries if s["weekday_trips"]]),
    }


# --------------------------------------------------------------------- city page
NIGHT_UNCLEAR = {"barcelona"}
COUNT_UNCLEAR = {"dublin": "Weekday trips on both lines look far too high beside Saturday's, so the feed probably lists them twice. Treat the weekday trip counts and frequencies on this page with caution."}
MAIN_SITE = "https://datawithowais.github.io/"


def near(s, summaries):
    """Six systems from the same continent, the closest in size, to link from each city page."""
    same = [x for x in summaries if x["continent"] == s["continent"] and x["slug"] != s["slug"]]
    if len(same) < 6:
        same += [x for x in summaries if x["continent"] != s["continent"]]
        same = same[:0] + sorted(same, key=lambda x: (x["continent"] != s["continent"], abs(x["stations"] - s["stations"])))
    else:
        same = sorted(same, key=lambda x: abs(x["stations"] - s["stations"]))
    return same[:6]


def quick_answers(s):
    name = f"{E(s['city'])} {E(s['system'])}"
    clock = lambda t: gtfs_time(t).split(" ")[0]
    out = []
    if s["slug"] in NIGHT_UNCLEAR:
        out.append(("When do trains run?", "The feed lists trains through the night on a weekday. This could not be confirmed, so check late times with the operator."))
    elif s["hours_with_service"] >= 24:
        out.append(("When do trains run?", "At least one line runs in every hour of an ordinary weekday, all night included."))
    else:
        out.append(("What time is the first train?", f"The first weekday train anywhere on the system leaves at {clock(s['first_departure'])}."))
        out.append(("What time is the last train?", f"The last weekday train sets off at {clock(s['last_departure'])}. Your own station may see its last train earlier or later, and some systems run later on Friday and Saturday nights."))
    if s["slug"] not in COUNT_UNCLEAR:
        out.append(("How often do trains run?", f"In the busiest hour, a train about every {fmt_num(s['best_peak_headway_min'])} minutes on line {E(str(s['max_peak_line']))}, the most frequent. The middle line of the system has one about every {fmt_num(s['median_peak_headway_min'])} minutes."))
    out.append(("How fast is it?", f"{fmt_num(s['avg_speed_kmh'])} km/h on average, with stops included."))
    qa = "".join(f"<p><b>{q}</b> {a}</p>" for q, a in out)
    links = (f'<p>Compare with other cities: <a href="{MAIN_SITE}articles/metro-first-last-train-times/">first and last trains</a>, '
             f'<a href="{MAIN_SITE}articles/most-frequent-metro-lines/">most frequent lines</a>, '
             f'<a href="{MAIN_SITE}articles/fastest-and-slowest-metros/">fastest and slowest</a>.</p>')
    return f"<h2>Quick answers</h2>{qa}{links}"


def size(name):
    from PIL import Image
    p = os.path.join(SITE_DIR, "img", name)
    if not os.path.exists(p):
        return ""
    w, h = Image.open(p).size
    return f'width="{w}" height="{h}"'


def city_page(s, lines, cat, dl, med, near=()):
    slug = s["slug"]
    canonical = f"{SITE_BASE}cities/{slug}.html"
    city = s["city"]
    title = f"{city} {s['system']} hours: first and last train, frequency"
    if len(title) > 62:
        title = f"{city} {s['system']} hours: first and last train"
    clock = lambda t: gtfs_time(t).split(" ")[0]
    if "(" in city:  # "Jakarta (LRT Jabodebek)" already names the system
        plain = city.split(" (")[0]
        title = title.replace(city, plain)
    if s["slug"] in NIGHT_UNCLEAR:
        desc = f"{city.split(' (')[0]} {s['system']}: how often trains run, line by line"
    elif s["hours_with_service"] >= 24:
        desc = f"{city.split(' (')[0]} {s['system']} runs all night on at least one line"
    else:
        desc = f"{city.split(' (')[0]} {s['system']}: first weekday train {clock(s['first_departure'])}, last train {clock(s['last_departure'])}"
    if s["slug"] not in COUNT_UNCLEAR:
        desc += f". A train every {fmt_num(s['best_peak_headway_min'])} minutes at the busiest time"
    desc += f". {s['lines']} line{'s' if s['lines'] != 1 else ''}, {s['stations']} stations, {fmt_num(s['avg_speed_kmh'], 0)} km/h on average."
    row = cat.get(s["feed_id"], {})
    lic = row.get("urls.license") or ""
    provider = row.get("provider") or ""
    d = dl.get(s["feed_id"], {})
    obs = observations(s, lines, med)
    k = [
        (fmt_int(s["lines"]), "lines"), (fmt_int(s["stations"]), "stations"),
        (f"{fmt_num(s['route_km'], 0)} km", "route length (estimate)"),
        (fmt_int(s["weekday_trips"]), "weekday train trips"),
        (f"{s['max_peak_tph']} / h", f"highest peak frequency (line {s['max_peak_line']})"),
        (f"{fmt_num(s['best_peak_headway_min'])} min", "shortest peak headway"),
        (("24 hours", "service on the sample weekday") if s["hours_with_service"] >= 24 else
         (f"{gtfs_time(s['first_departure']).split(' ')[0]} to {gtfs_time(s['last_departure']).split(' ')[0]}",
          "first and last departure")),
        (f"{fmt_num(s['avg_speed_kmh'])} km/h", "average scheduled speed"),
    ]
    kpis = "".join(f'<div class="kpi"><b>{E(a)}</b><span>{E(b)}</span></div>' for a, b in k)
    span_txt = ("every hour of the day" if s["hours_with_service"] >= 24 else
                f"{gtfs_time(s['first_departure'])} to {gtfs_time(s['last_departure'])} ({fmt_num(s['service_span_h'])} h)")
    key_rows = [
        ("Sample days", f"weekday {day_label(s['weekday_date'])}; Saturday {day_label(s['saturday_date'])}; "
                        f"Sunday {day_label(s['sunday_date'])}"),
        ("Train trips", f"weekday {fmt_int(s['weekday_trips'])}; Saturday {fmt_int(s['saturday_trips'])}; "
                        f"Sunday {fmt_int(s['sunday_trips'])}"),
        ("Trains in service", f"{s['peak_trains_in_service']} at the busiest moment ({s['peak_in_service_time']}); "
                              f"about {s['midday_in_service']} at midday"),
        ("Weekday service hours", span_txt),
        ("Route length", f"{fmt_num(s['route_km'])} km of network" + (
            f"; {fmt_num(s['line_km'])} km if each line is measured on its own (shared sections counted once per line)"
            if s["line_km"] - s["route_km"] >= 1 else "")),
        ("Average trip", f"{fmt_num(s['avg_trip_km'])} km in {fmt_num(s['avg_trip_min'], 0)} minutes, "
                         f"{fmt_num(s['avg_speed_kmh'])} km/h"),
        ("Peak frequency", f"highest {s['max_peak_tph']} trains per hour (line {s['max_peak_line']}); "
                           f"median line {fmt_num(s['median_peak_tph'])}; median peak headway "
                           f"{fmt_num(s['median_peak_headway_min'])} min"),
    ]
    key_table = ("<div class='scroll'><table><tbody>" +
                 "".join(f"<tr><th>{E(a)}</th><td>{E(b)}</td></tr>" for a, b in key_rows) +
                 "</tbody></table></div>")
    trs = []
    for _, r in lines.iterrows():
        name = E(str(r["line"]))
        if isinstance(r["line_name"], str) and r["line_name"] and r["line_name"] != r["line"]:
            name += f'<br><span class="small">{E(r["line_name"])}</span>'
        trs.append(
            f"<tr><td>{name}</td><td class='n'>{r['stations']}</td><td class='n'>{fmt_num(r['length_km'])}</td>"
            f"<td class='n'>{fmt_int(r['weekday_trips'])}</td><td class='n'>{fmt_int(r['saturday_trips'])}</td>"
            f"<td class='n'>{fmt_int(r['sunday_trips'])}</td><td class='n'>{r['peak_trains_per_hour']}</td>"
            f"<td class='n'>{fmt_num(r['peak_headway_min'])}</td><td>{E(gtfs_time(r['first_departure']))} to "
            f"{E(gtfs_time(r['last_departure']))}</td><td class='n'>{fmt_num(r['avg_speed_kmh'])}</td>"
            f"<td>{E(str(r['count_point']))}<br><span class='small'>{E(str(r.get('count_direction', '')))}</span></td></tr>")
    notes = (([COUNT_UNCLEAR[s["slug"]]] if s["slug"] in COUNT_UNCLEAR else []) + list(s["quality_notes"] or [])) or ["No specific issues were found with the checks used in this atlas."]
    lic_html = (f'<a href="{E(lic)}">{E(lic)}</a>' if lic else
                "not stated in the Mobility Database catalog; see the publisher's terms")
    img = "../img/"
    body = f"""
<p class="small"><a href="../">World Metro Atlas</a> / {E(s['continent'])} / {E(city)}</p>
<h1>{E(city)} {E(s['system'])}: first and last trains, frequency and speed</h1>
{byline()}
<p class="lead">A reading of the official {E(city)} {E(s['system'])} schedule ({E(s['modes'])} routes only), using the
same method as every other city in this atlas. All figures are scheduled service on sample days, not ridership and not
what actually ran.</p>
<div class="kpis">{kpis}</div>
{quick_answers(s)}
<h2>What the schedule shows</h2>
<ul class="obs">{''.join(f'<li>{o}</li>' for o in obs)}</ul>
<h2>Key numbers</h2>
{key_table}
<h2>Charts</h2>
<figure><img src="{img}{slug}-trains-in-service.png" alt="Line chart of scheduled trains in service in {E(city)} through a weekday, Saturday and Sunday" width="836" height="374" loading="lazy">
<figcaption>Trains running at each moment of the day (5-minute steps). Trips that run past midnight are shown at the start of the chart.</figcaption></figure>
<figure><img src="{img}{slug}-peak-frequency.png" alt="Bar chart of peak trains per hour by line in {E(city)}" {size(slug + "-peak-frequency.png")} loading="lazy">
<figcaption>Departures in the busiest clock hour at each line's count point, one direction, on the sample weekday.</figcaption></figure>
<figure><img src="{img}{slug}-hourly-frequency.png" alt="Weekday trains per hour by line in {E(city)}" {size(slug + "-hourly-frequency.png")} loading="lazy">
<figcaption>Departures in each clock hour of the weekday at each line's count point.</figcaption></figure>
<h2>Lines</h2>
<div class="scroll"><table class="sortable">
<thead><tr><th>Line</th><th class="n">Stations</th><th class="n">Length km</th><th class="n">Weekday trips</th><th class="n">Saturday</th><th class="n">Sunday</th><th class="n">Peak trains/h</th><th class="n">Peak headway min</th><th>First to last</th><th class="n">Speed km/h</th><th>Count point</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table></div>
<p class="small">Download: <a href="{REPO}/tree/main/output/cities/{slug}">CSV files for {E(city)}</a> (lines, trains in service, hourly departures).</p>
<h2>How to read this</h2>
<ul>
<li><b>Sample days.</b> Weekday {day_label(s['weekday_date'])}, Saturday {day_label(s['saturday_date'])}, Sunday {day_label(s['sunday_date'])}. Each is the most common schedule of its kind in an eight-week window, so one-off holidays are avoided.</li>
<li><b>Peak trains per hour</b> are counted at one platform and direction per line, the one with the most departures. Where lines share track, each line is counted on its own.</li>
<li><b>Route length</b> joins consecutive stations, corrected for curves using the feed's track shapes where available. It is an estimate and can differ from official figures, especially where lines have branches, depot tracks or parallel express tracks.</li>
<li><b>Average speed</b> is distance over time from first departure to last arrival, including time stopped at stations.</li>
<li><b>Times after midnight</b> belong to the previous service day and are shown as "next day".</li>
</ul>
<h2>Data quality notes</h2>
<ul>{''.join(f'<li>{E(n)}</li>' for n in notes)}</ul>
<h2>Other systems to compare</h2>
<p>{' &nbsp; '.join(f'<a href="{x["slug"]}.html">{E(x["city"])} {E(x["system"])}</a>' for x in near)}</p>
<h2>Source and licence</h2>
<ul>
<li>Publisher: {E(provider)}</li>
<li>Feed: <a href="https://mobilitydatabase.org/feeds/gtfs/{E(s['feed_id'])}">Mobility Database {E(s['feed_id'])}</a>, downloaded {E((d.get('downloaded_utc') or '')[:10])} (SHA-256 {E((d.get('sha256') or '')[:16])}...)</li>
<li>Calendar covered by the feed: {E(s['feed_valid_from'])} to {E(s['feed_valid_to'])}</li>
<li>Licence: {lic_html}</li>
<li>Route types in the feed: {E(', '.join(f'{k}: {v}' for k, v in s['route_types_in_feed'].items()))}; included here: {E(s['modes'])}.</li>
</ul>
<p class="small">This page is an independent analysis and is not produced or endorsed by the operator or the transport authority.
Corrections are welcome through the <a href="{REPO}/issues">project issues</a>.</p>
{SORT_JS}
"""
    jsonld = {"@context": "https://schema.org", "@type": "Article", "headline": f"{city} {s['system']}: service analysis from open schedule data",
              "description": desc, "url": canonical, "datePublished": BUILD_DATE,
              "author": {"@type": "Person", "name": AUTHOR, "jobTitle": "Transportation Data Scientist",
                         "url": LINKEDIN, "sameAs": [LINKEDIN, GITHUB]},
              "about": {"@type": "Place", "name": f"{city}, {s['country']}"}}
    return page(title, desc, canonical, body, "../", og_image=f"{SITE_BASE}img/{slug}-trains-in-service.png",
                jsonld=jsonld)


# --------------------------------------------------------------------- index + method
METHOD_ROWS = [
    ("Sample weekday", "The Tuesday, Wednesday or Thursday with the most common number of rail trips in an eight-week window from the analysis date (or the weeks the feed covers). Saturday and Sunday are chosen the same way."),
    ("Modes", "Metro (GTFS route type 1) and monorail (12). Where a city's main rapid transit is coded as light rail (0) or rail (2), those routes are used and the page says so."),
    ("Line", "Routes grouped by their public short name, or long name when there is no short name."),
    ("Station", "Parent station where the feed defines one; otherwise stops sharing a name."),
    ("Route length", "Distinct pairs of consecutive stations, straight-line distance, scaled by the ratio of track shape length to straight-line length seen on that line's trips. A section shared by two lines counts once in the network total."),
    ("Peak trains per hour", "At each line's busiest platform and direction, the largest number of departures in one clock hour on the sample weekday."),
    ("Peak headway", "60 minutes divided by peak trains per hour."),
    ("Service span", "First and last departure of any trip from its first stop on the sample weekday."),
    ("Trains in service", "Trips between first departure and last arrival, counted every five minutes on a 24-hour clock."),
    ("Average speed", "Total trip distance divided by total trip time, end to end, including dwell at stations."),
    ("Quality checks", f"Share of trips with track shapes, segments with zero scheduled time, segments implying more than {MAX_PLAUSIBLE_KMH} km/h, and whether the feed calendar covers the analysis date."),
]


def index_page(summaries, skipped):
    med = medians(summaries)
    rows = []
    for s in sorted(summaries, key=lambda x: x["city"]):
        wd = s["weekday_trips"] or 1
        span = ("<td class='n' data-v='24'>24</td>" if s["hours_with_service"] >= 24 else
                f"<td class='n' data-v='{s['service_span_h']}'>{fmt_num(s['service_span_h'])}</td>")
        rows.append(
            f"<tr><td><a href='cities/{s['slug']}.html'>{E(s['city'])}</a></td><td>{E(s['country'])}</td>"
            f"<td>{E(s['continent'])}</td><td>{E(s['system'])}</td><td class='n'>{s['lines']}</td>"
            f"<td class='n'>{s['stations']}</td><td class='n' data-v='{s['route_km']}'>{fmt_num(s['route_km'], 0)}</td>"
            f"<td class='n' data-v='{s['weekday_trips']}'>{fmt_int(s['weekday_trips'])}</td>"
            f"<td class='n'>{s['max_peak_tph']}</td><td class='n'>{fmt_num(s['best_peak_headway_min'])}</td>"
            f"{span}"
            f"<td class='n'>{fmt_num(s['avg_speed_kmh'])}</td>"
            f"<td class='n' data-v='{s['saturday_trips']/wd:.3f}'>{s['saturday_trips']/wd:.0%}</td>"
            f"<td class='n' data-v='{s['sunday_trips']/wd:.3f}'>{s['sunday_trips']/wd:.0%}</td></tr>")
    conts = sorted({s["continent"] for s in summaries})
    by_cont = "".join(
        f"<p><b>{E(c)}:</b> " + ", ".join(f"<a href='cities/{s['slug']}.html'>{E(s['city'])}</a>"
                                          for s in sorted(summaries, key=lambda x: x['city']) if s["continent"] == c) + "</p>"
        for c in conts)
    skipped_html = "".join(f"<li>{E(a)}: {E(b)}</li>" for a, b in skipped)
    n = len(summaries)
    body = f"""
<h1>World Metro Atlas: how the world's metro and rail transit systems run, from their open schedules</h1>
{byline()}
<p class="lead">{n} metro and urban rail systems in {len(conts)} world regions, read with one method from the schedules their
operators publish in GTFS format. For each city: lines, stations, route length, trains per hour at the peak, first and last
trains, weekday against weekend service, trains in service through the day, and scheduled speed.</p>
<p>Schedules say what is planned, not how many people ride or what actually ran on a given day. They are still a
good common ground for comparison: every figure here comes from a file anyone can download, and the same rules are
applied to every city. The <a href="method.html">method page</a> explains each figure in plain words.</p>
<h2 id="cities">Comparison table</h2>
<p class="small">Click a column heading to sort. Medians across the atlas: {fmt_num(med['median_peak_tph'])} trains per hour on the median line at its peak, {fmt_num(med['avg_speed_kmh'])} km/h average scheduled speed, Saturday {med['sat_share']:.0%} and Sunday {med['sun_share']:.0%} of weekday trips.</p>
<div class="scroll"><table class="sortable">
<thead><tr><th>City</th><th>Country</th><th>Region</th><th>System</th><th class="n">Lines</th><th class="n">Stations</th><th class="n">Route km</th><th class="n">Weekday trips</th><th class="n">Peak trains/h</th><th class="n">Peak headway min</th><th class="n">Span h</th><th class="n">Speed km/h</th><th class="n">Sat vs weekday</th><th class="n">Sun vs weekday</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="small">Peak trains/h and headway are for the most frequent line. Span is first to last departure on the sample weekday. The full table is in <a href="{REPO}/blob/main/output/all_cities_metrics.csv">all_cities_metrics.csv</a>.</p>
<h2>Cities by region</h2>
{by_cont}
<h2>Method in brief</h2>
<div class="scroll"><table><thead><tr><th>Figure</th><th>How it is calculated</th></tr></thead><tbody>
{''.join(f'<tr><td><b>{E(a)}</b></td><td>{E(b)}</td></tr>' for a, b in METHOD_ROWS)}
</tbody></table></div>
<h2>Not included</h2>
<p>Some systems are missing because no open GTFS feed for them is listed in the Mobility Database, the feed needs
registration, or the feed could not be read. Feeds checked and left out:</p>
<ul class="small">{skipped_html}</ul>
<h2>About</h2>
<p>The atlas is maintained by <a href="{LINKEDIN}">{E(AUTHOR)}</a>, {AUTHOR_ROLE}. The pipeline is open source
(<a href="{REPO}">{REPO.replace('https://', '')}</a>) and can be re-run whenever operators publish new schedules.
Each city page lists its data source and licence.</p>
{SORT_JS}
"""
    title = f"World Metro Atlas: {n} metro systems compared"
    desc = f"Compare {n} metro and rail systems: first and last trains, trains per hour, lines, stations, length and speed, all measured the same way from official schedules."
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": "World Metro Atlas", "description": desc,
              "url": SITE_BASE, "creator": {"@type": "Person", "name": AUTHOR, "jobTitle": "Transportation Data Scientist",
                                           "url": LINKEDIN, "sameAs": [LINKEDIN, GITHUB]},
              "license": "https://opensource.org/licenses/MIT", "isAccessibleForFree": True}
    return page(title, desc, SITE_BASE, body, "", og_image=f"{SITE_BASE}img/atlas-overview.png", jsonld=jsonld)


def method_page():
    body = f"""
<h1>Method: how the World Metro Atlas reads a schedule</h1>
{byline()}
<p class="lead">Every city is processed by the same script with the same settings. This page explains what each figure means and where it can mislead.</p>
<h2>Data</h2>
<p>Schedules come from the <a href="https://mobilitydatabase.org">Mobility Database</a>, an open catalogue of
official GTFS feeds. Each feed was downloaded once from the catalogue's stable link and recorded with its date, size and
SHA-256 checksum. Only metro and urban rail routes are kept; buses and other modes in the same feed are ignored.</p>
<h2>Definitions</h2>
<div class="scroll"><table><thead><tr><th>Figure</th><th>How it is calculated</th></tr></thead><tbody>
{''.join(f'<tr><td><b>{E(a)}</b></td><td>{E(b)}</td></tr>' for a, b in METHOD_ROWS)}
</tbody></table></div>
<h2>Limits</h2>
<ul>
<li>A schedule is a plan. Disruptions, extra trains and cancellations do not appear.</li>
<li>Feeds differ in detail. Some round times to the minute, some lack track shapes or parent stations. Each city page lists what was found.</li>
<li>Line definitions follow the feed. If an operator publishes branches as separate routes with their own names, they appear as separate lines.</li>
<li>Route length is an estimate from station positions and shapes. Published official lengths may differ, especially for lines with depots, branches or parallel express tracks.</li>
<li>Counting at one platform per line measures how often a rider at the busiest point of the line would see a train. Shared trunk sections may see more trains in total.</li>
</ul>
<h2>Reproduce</h2>
<p>The code and per-city CSV files are at <a href="{REPO}">{REPO.replace('https://', '')}</a>. Run the pipeline with Python 3, pandas, numpy and matplotlib.</p>
"""
    title = "How the World Metro Atlas compares metro schedules"
    desc = "How the World Metro Atlas measures lines, stations, route length, peak trains per hour, service span and scheduled speed from GTFS schedules."
    return page(title, desc, SITE_BASE + "method.html", body, "")


def collect_skipped(cities):
    """Feeds tried and dropped by the pipeline, plus systems with no usable feed in the catalog."""
    names = {c["slug"]: c for c in cities}
    out = []
    p = os.path.join(OUTPUT_DIR, "run_status.csv")
    done = set()
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                c = names.get(r["slug"])
                if c and r["status"] != "ok":
                    out.append((f"{c['city']} ({c['feed_id']})", REASONS.get(r["slug"], r["detail"])))
                done.add(r["slug"])
    dl = load_downloads()
    for c in cities:
        d = dl.get(c["feed_id"])
        if c["slug"] not in done and d and d["status"] != "ok":
            if d["status"].startswith("skipped"):
                why = (f"The feed in the catalog is {int(float(d['bytes'])/1e6)} MB, over the 300 MB limit used "
                       f"for this version.")
            else:
                why = "The feed could not be downloaded: " + d["status"][:80]
            out.append((f"{c['city']} ({c['feed_id']})", why))
    with open(os.path.join(os.path.dirname(__file__), "not_included.csv"), encoding="utf-8") as f:
        out += [(r["city"], r["reason"]) for r in csv.DictReader(f)]
    with open(os.path.join(OUTPUT_DIR, "skipped.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["city", "reason"])
        w.writerows(out)
    return out


# plain-language reasons for feeds the pipeline dropped (keyed by slug); default is the pipeline message
REASONS = {
    "kyiv": "The Kyiv feed in the catalog covers buses, trolleybuses and trams only; the metro is not in it.",
    "baku": "The community Baku feed in the catalog covers buses only.",
}


def main():
    cat = load_catalog()
    dl = load_downloads()
    cities = load_cities()
    summaries, tables = [], {}
    for c in cities:
        p = os.path.join(OUTPUT_DIR, "cities", c["slug"], "summary.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                s = json.load(f)
            summaries.append(s)
            tables[c["slug"]] = pd.read_csv(os.path.join(OUTPUT_DIR, "cities", c["slug"], "lines.csv"))
    skipped = collect_skipped(cities)
    med = medians(summaries)
    os.makedirs(os.path.join(SITE_DIR, "cities"), exist_ok=True)
    for s in summaries:
        with open(os.path.join(SITE_DIR, "cities", s["slug"] + ".html"), "w", encoding="utf-8") as f:
            f.write(city_page(s, tables[s["slug"]], cat, dl, med, near(s, summaries)))
    with open(os.path.join(SITE_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_page(summaries, skipped))
    with open(os.path.join(SITE_DIR, "method.html"), "w", encoding="utf-8") as f:
        f.write(method_page())
    urls = [SITE_BASE, SITE_BASE + "method.html"] + [f"{SITE_BASE}cities/{s['slug']}.html" for s in summaries]
    with open(os.path.join(SITE_DIR, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in urls:
            f.write(f"  <url><loc>{u}</loc><lastmod>2026-12-26</lastmod></url>\n")
        f.write("</urlset>\n")
    with open(os.path.join(SITE_DIR, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_BASE}sitemap.xml\n")
    open(os.path.join(SITE_DIR, ".nojekyll"), "w").close()
    write_readme(summaries, skipped, cat, dl)
    print(f"built {len(summaries)} city pages")



# --------------------------------------------------------------------- README + feeds.csv
def write_readme(summaries, skipped, cat, dl):
    from config import ROOT
    feeds = []
    for s in sorted(summaries, key=lambda x: x["city"]):
        r = cat.get(s["feed_id"], {})
        d = dl.get(s["feed_id"], {})
        feeds.append({"city": s["city"], "country": s["country"], "system": s["system"], "feed_id": s["feed_id"],
                      "publisher": r.get("provider", ""), "licence": r.get("urls.license", "") or "not stated in catalog",
                      "download_url": d.get("url", ""), "downloaded_utc": d.get("downloaded_utc", ""),
                      "bytes": d.get("bytes", ""), "sha256": d.get("sha256", ""),
                      "calendar_from": s["feed_valid_from"], "calendar_to": s["feed_valid_to"]})
    pd.DataFrame(feeds).to_csv(os.path.join(OUTPUT_DIR, "feeds.csv"), index=False)
    city_rows = "\n".join(
        f"| [{f['city']}]({SITE_BASE}cities/{s['slug']}.html) | {f['country']} | {f['system']} | {f['feed_id']} | "
        f"{f['publisher']} | {('[link](' + f['licence'] + ')') if f['licence'].startswith('http') else f['licence']} |"
        for f, s in zip(feeds, sorted(summaries, key=lambda x: x["city"])))
    method_rows = "\n".join(f"| {a} | {b} |" for a, b in METHOD_ROWS)
    skipped_rows = "\n".join(f"- {a}: {b}" for a, b in skipped)
    text = f"""# World Metro Atlas

How the world's metro and rail transit systems run, read from their open schedules.

**Live site:** {SITE_BASE}

The atlas applies one method to {len(summaries)} metro and urban rail systems in several world regions. For each city it
reports lines, stations, route length, peak trains per hour, peak headway, first and last trains, weekday against
weekend service, trains in service through the day and average scheduled speed, with notes on data quality. Every
figure comes from an official GTFS feed listed in the [Mobility Database](https://mobilitydatabase.org).

Analysis by [Muhammad Owais]({LINKEDIN}), {AUTHOR_ROLE}.

## Why

Schedules are the one transit dataset that most cities publish in the same format. Read with the same rules, they
allow a fair, repeatable comparison of how much service each system plans and when. They do not show ridership or
what actually ran on the day, and this project does not claim to.

## Method

| Figure | How it is calculated |
|---|---|
{method_rows}

More detail: [method page]({SITE_BASE}method.html) and the docstring at the top of `src/metrics.py`.

## Cities and data licences

| City | Country | System | Feed | Publisher | Licence |
|---|---|---|---|---|---|
{city_rows}

Download dates, file sizes and SHA-256 checksums are in `output/download_log.csv` and `output/feeds.csv`. Where the
catalog lists no licence, the publisher's own terms apply; only derived statistics are published here, not the feeds.

## Not included

{skipped_rows}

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
Database catalog is read from `feeds_v2.csv` ({'https://files.mobilitydatabase.org/feeds_v2.csv'}).

## Licence

Code: MIT (see `LICENSE`). Data: each feed keeps its own licence (table above).
"""
    with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
