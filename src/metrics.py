"""Per-city service metrics from a GTFS feed, using one identical method for every city.

Definitions (also printed on the website):
- Sample days: within an 8-week window starting at the analysis date (or the window
  the feed covers, if it starts later or has already ended), the typical weekday is the
  Tuesday, Wednesday or Thursday whose rail trip count is the most common one in that
  window (ties go to the higher count, then the earliest date). Saturday and Sunday are
  chosen the same way.
- Line: routes grouped by their public short name (or long name if there is none).
- Station: parent station where the feed defines one; otherwise stops with the same name.
- Line length: every distinct pair of consecutive stations served by the line, measured
  in a straight line, then scaled by the ratio of shape length to straight-line length
  observed on the line's trips (1.0 when the feed has no shapes).
- Network route-km: the same, but over distinct station pairs of the whole network, so
  a section shared by two lines is counted once.
- Peak trains per hour: for each line, the platform (stop and direction) with the most
  weekday departures; the highest count of departures in a single clock hour there.
- Peak headway: 60 divided by peak trains per hour.
- Service span: first and last departure of any trip from its origin on the weekday.
- Trains in service: trips between their first departure and last arrival, counted every
  5 minutes and folded onto a 24-hour clock.
- Average scheduled speed: total trip distance divided by total trip time, end to end,
  including dwell time at stations.
"""
import datetime as dt
import json
import os
import re

import numpy as np
import pandas as pd

from config import (ANALYSIS_DATE, WINDOW_DAYS, BIN_MINUTES, MAX_PLAUSIBLE_KMH, MODE_NAMES,
                    basic_route_type)
from gtfs_io import Feed, to_seconds, haversine_km

DAY = 86400
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


# platform suffixes removed before matching stop names, e.g. "Central 2", "Central (Platform 1)"
PLATFORM_SUFFIX = (r"(\s*[\(\[]?\s*(platform|plataforma|quai|gleis|track|via|and[eé]n|binario|voie)\s*\w{0,3}\s*[\)\]]?$)"
                   r"|(\s+\d{1,2}[a-z]?$)"
                   r"|(\s*[-\u2013,]\s*[^-\u2013,]*\bplatform\b[^-\u2013,]*$)"
                   r"|(\s+(rail\s+)?(north|south|east|west)bound$)")


def prune_parallel(pairs, tol=1.25):
    """Drop station pairs that skip intermediate stations (express runs).

    A pair is dropped when another path made of the remaining pairs links the same two stations
    within `tol` times its straight-line length. Longest pairs are tested first.
    """
    import heapq
    pairs = pairs.sort_values("d", ascending=False).reset_index(drop=True)
    adj = {}
    for i, r in pairs.iterrows():
        adj.setdefault(r["a"], {})[r["b"]] = (r["d"], i)
        adj.setdefault(r["b"], {})[r["a"]] = (r["d"], i)
    removed = set()
    for i, r in pairs.iterrows():
        limit = r["d"] * tol
        dist = {r["a"]: 0.0}
        heap = [(0.0, r["a"])]
        found = False
        while heap:
            d0, u = heapq.heappop(heap)
            if u == r["b"]:
                found = True
                break
            if d0 > dist.get(u, 1e18):
                continue
            for v, (w, j) in adj.get(u, {}).items():
                if j == i or j in removed:
                    continue
                nd = d0 + w
                if nd <= limit and nd < dist.get(v, 1e18):
                    dist[v] = nd
                    heapq.heappush(heap, (nd, v))
        if found:
            removed.add(i)
    return pairs.drop(index=list(removed))


def latin_part(v):
    """Bilingual names written 'local;English' keep the English part."""
    if isinstance(v, str) and ";" in v:
        parts = [p.strip() for p in v.split(";") if p.strip()]
        latin = [p for p in parts if re.search(r"[A-Za-z]", p) and not re.search(r"[\u0E00-\u0E7F\u0600-\u06FF\u3040-\u30FF\u4E00-\u9FFF]", p)]
        if latin and len(latin[-1]) >= 5:
            return latin[-1]
    return v


class FeedError(Exception):
    pass


# ----------------------------------------------------------------- routes / trips
def english(feed, table, field):
    """Map of original value -> English translation from translations.txt (GTFS-style), if any."""
    tr = feed.read("translations.txt")
    if tr is None or tr.empty or not {"table_name", "field_name", "language", "translation"} <= set(tr.columns):
        return {}
    if "field_value" not in tr:
        return {}
    t = tr[(tr["table_name"] == table) & (tr["field_name"] == field) & (tr["language"].str.lower() == "en")]
    return dict(zip(t["field_value"], t["translation"]))


def rail_routes(feed, modes, route_filter, line_strip=""):
    routes = feed.read("routes.txt")
    for fld in ["route_long_name", "route_short_name"]:
        m = english(feed, "routes", fld)
        if m and fld in routes:
            routes[fld] = routes[fld].map(lambda v: m.get(v, v))
    if routes is None or routes.empty:
        raise FeedError("routes.txt missing or empty")
    for c in ["route_short_name", "route_long_name", "route_color", "agency_id", "route_desc"]:
        if c not in routes:
            routes[c] = np.nan
    routes["rt"] = pd.to_numeric(routes["route_type"], errors="coerce").fillna(-1).astype(int).map(basic_route_type)
    inventory = routes["rt"].value_counts().to_dict()
    sel = routes[routes["rt"].isin(modes)].copy()
    if route_filter:
        txt = (sel["route_short_name"].fillna("") + " | " + sel["route_long_name"].fillna("") + " | "
               + sel["agency_id"].fillna("") + " | " + sel["route_id"].fillna(""))
        sel = sel[txt.str.contains(route_filter, flags=re.I, regex=True)]
    if sel.empty:
        raise FeedError(f"no routes of type {modes}; route types present: {inventory}")
    short = sel["route_short_name"].fillna("").str.strip()
    long_ = sel["route_long_name"].fillna("").str.strip()
    sel["line"] = np.where(short != "", short, np.where(long_ != "", long_, sel["route_id"]))
    if line_strip:
        # merge routes that the feed splits by direction or branch (configured per city)
        sel["line"] = sel["line"].str.replace(line_strip, "", regex=True).str.strip()
    sel["line_long"] = long_.map(latin_part)
    col = sel["route_color"].fillna("").str.strip().str.lstrip("#")
    sel["color"] = np.where(col.str.fullmatch(r"[0-9A-Fa-f]{6}"), "#" + col, "")
    return sel, inventory


def calendar_counts(feed, trip_service_counts):
    """Return a DataFrame date -> rail trip count, and feed validity (start, end)."""
    cal = feed.read("calendar.txt")
    cd = feed.read("calendar_dates.txt")
    dates = []
    if cal is not None and not cal.empty:
        cal = cal[cal["service_id"].isin(trip_service_counts.index)]
        dates += list(pd.to_datetime(cal["start_date"], format="%Y%m%d", errors="coerce"))
        dates += list(pd.to_datetime(cal["end_date"], format="%Y%m%d", errors="coerce"))
    if cd is not None and not cd.empty:
        cd = cd[cd["service_id"].isin(trip_service_counts.index)].copy()
        cd["d"] = pd.to_datetime(cd["date"], format="%Y%m%d", errors="coerce")
        dates += list(cd["d"])
    dates = [d for d in dates if pd.notna(d)]
    if not dates:
        raise FeedError("no calendar information for rail services")
    start, end = min(dates), max(dates)
    ref = pd.Timestamp(ANALYSIS_DATE)
    if start <= ref <= end:
        ws = ref
    elif ref < start:
        ws = start
    else:
        ws = end - pd.Timedelta(days=WINDOW_DAYS - 1)
    we = min(end, ws + pd.Timedelta(days=WINDOW_DAYS - 1))
    if (we - ws).days < 27:
        ws = max(start, we - pd.Timedelta(days=WINDOW_DAYS - 1))
    days = pd.date_range(max(ws, start), we, freq="D")
    active = {d: set() for d in days}
    if cal is not None and not cal.empty:
        cal = cal.copy()
        cal["s"] = pd.to_datetime(cal["start_date"], format="%Y%m%d", errors="coerce")
        cal["e"] = pd.to_datetime(cal["end_date"], format="%Y%m%d", errors="coerce")
        for _, r in cal.iterrows():
            for d in days:
                if r["s"] <= d <= r["e"] and str(r.get(WEEKDAYS[d.weekday()], "0")).strip() == "1":
                    active[d].add(r["service_id"])
    if cd is not None and not cd.empty:
        for _, r in cd.iterrows():
            d = r["d"]
            if d in active:
                if str(r["exception_type"]).strip() == "1":
                    active[d].add(r["service_id"])
                elif str(r["exception_type"]).strip() == "2":
                    active[d].discard(r["service_id"])
    rows = []
    for d, sids in active.items():
        rows.append((d, int(sum(trip_service_counts.get(s, 0) for s in sids)), sids))
    out = pd.DataFrame(rows, columns=["date", "trips", "services"])
    return out, start, end


def pick_day(cc, weekdays):
    """Most common timetable (identical set of active services) among the given weekdays."""
    sub = cc[cc["date"].dt.weekday.isin(weekdays) & (cc["trips"] > 0)].copy()
    if sub.empty:
        return None
    sub["key"] = sub["services"].map(lambda x: "|".join(sorted(x)))
    if sub["key"].value_counts().max() == 1:
        # every date has its own service ids (calendar_dates-only feeds): compare trip counts instead
        sub["key"] = sub["trips"].astype(str)
    freq = sub["key"].map(sub["key"].value_counts())
    sub = sub.assign(freq=freq).sort_values(["freq", "trips", "date"], ascending=[False, False, True])
    best = sub[sub["key"] == sub.iloc[0]["key"]].sort_values("date")
    ordinary = best[~best["date"].dt.strftime("%m-%d").isin(["12-24", "12-25", "12-26", "12-31", "01-01"])]
    if len(ordinary):
        best = ordinary
    return best.iloc[(len(best) - 1) // 2]   # middle date of the most common timetable


def service_clock(t):
    """Place times on a 03:00-27:00 service clock, so 00:30 is read as 24:30."""
    t = np.asarray(t, dtype=float)
    return np.where(t < 3 * 3600, t + DAY, t)


# ----------------------------------------------------------------- stop times
def load_stop_times(feed, trip_ids):
    cols = ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"]
    parts = []
    for ch in feed.read("stop_times.txt", cols=cols, chunksize=1_000_000):
        ch = ch[ch["trip_id"].isin(trip_ids)]
        if not ch.empty:
            parts.append(ch)
    if not parts:
        raise FeedError("no stop_times for the selected rail trips")
    st = pd.concat(parts, ignore_index=True)
    st["arr"] = to_seconds(st["arrival_time"]) if "arrival_time" in st else np.nan
    st["dep"] = to_seconds(st["departure_time"]) if "departure_time" in st else np.nan
    st["arr"] = st["arr"].fillna(st["dep"])
    st["dep"] = st["dep"].fillna(st["arr"])
    st["seq"] = pd.to_numeric(st["stop_sequence"], errors="coerce")
    st = st.drop(columns=[c for c in ["arrival_time", "departure_time", "stop_sequence"] if c in st])
    st = st.sort_values(["trip_id", "seq"]).reset_index(drop=True)
    if st["dep"].isna().any():
        # untimed intermediate stops: interpolate within each trip by position
        st["dep"] = st.groupby("trip_id")["dep"].transform(lambda s: s.interpolate(limit_area="inside"))
        st["arr"] = st["arr"].fillna(st["dep"])
    return st


def expand_frequencies(feed, st, trips):
    fr = feed.read("frequencies.txt")
    if fr is None or fr.empty:
        return st, trips, False
    fr = fr[fr["trip_id"].isin(trips["trip_id"])]
    if fr.empty:
        return st, trips, False
    fr = fr.copy()
    fr["s"] = to_seconds(fr["start_time"])
    fr["e"] = to_seconds(fr["end_time"])
    fr["h"] = pd.to_numeric(fr["headway_secs"], errors="coerce")
    fr = fr.dropna(subset=["s", "e", "h"])
    fr = fr[fr["h"] > 0]
    freq_ids = set(fr["trip_id"])
    base = st[~st["trip_id"].isin(freq_ids)]
    new_st, new_trips = [base], [trips[~trips["trip_id"].isin(freq_ids)]]
    tmpl = st[st["trip_id"].isin(freq_ids)]
    t0 = tmpl.groupby("trip_id")["dep"].min()
    trip_rows = trips.set_index("trip_id")
    for tid, g in fr.groupby("trip_id"):
        rows = tmpl[tmpl["trip_id"] == tid]
        if rows.empty:
            continue
        rel_arr = rows["arr"].values - t0[tid]
        rel_dep = rows["dep"].values - t0[tid]
        k = 0
        for _, f in g.iterrows():
            starts = np.arange(f["s"], f["e"], f["h"])
            for s0 in starts:
                nid = f"{tid}#f{k}"
                k += 1
                r = rows.copy()
                r["trip_id"] = nid
                r["arr"] = rel_arr + s0
                r["dep"] = rel_dep + s0
                new_st.append(r)
                tr = trip_rows.loc[[tid]].reset_index()
                tr["trip_id"] = nid
                new_trips.append(tr)
    return (pd.concat(new_st, ignore_index=True), pd.concat(new_trips, ignore_index=True), True)


# ----------------------------------------------------------------- geometry
def shape_lengths(feed, shape_ids):
    if not feed.has("shapes.txt") or not shape_ids:
        return {}
    cols = ["shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"]
    parts = []
    for ch in feed.read("shapes.txt", cols=cols, chunksize=1_000_000):
        ch = ch[ch["shape_id"].isin(shape_ids)]
        if not ch.empty:
            parts.append(ch)
    if not parts:
        return {}
    sh = pd.concat(parts, ignore_index=True)
    sh["lat"] = pd.to_numeric(sh["shape_pt_lat"], errors="coerce")
    sh["lon"] = pd.to_numeric(sh["shape_pt_lon"], errors="coerce")
    sh["seq"] = pd.to_numeric(sh["shape_pt_sequence"], errors="coerce")
    sh = sh.dropna(subset=["lat", "lon", "seq"]).sort_values(["shape_id", "seq"])
    same = sh["shape_id"].eq(sh["shape_id"].shift())
    d = haversine_km(sh["lat"].shift().values, sh["lon"].shift().values, sh["lat"].values, sh["lon"].values)
    sh["d"] = np.where(same, d, 0.0)
    return sh.groupby("shape_id")["d"].sum().to_dict()


def fmt_time(sec):
    if sec is None or pd.isna(sec):
        return ""
    sec = int(round(sec))
    h, m = divmod(sec // 60, 60)
    return f"{h:02d}:{m:02d}"


# ----------------------------------------------------------------- main per-city analysis
def analyse(city, feed_path, out_dir):
    modes = [int(x) for x in str(city["modes"]).split(",") if x.strip() != ""]
    feed = Feed(feed_path, inner=city.get("inner") or None)
    for req in ["routes.txt", "trips.txt", "stop_times.txt", "stops.txt"]:
        if not feed.has(req):
            raise FeedError(f"{req} missing")
    routes, inventory = rail_routes(feed, modes, city.get("route_filter") or "", city.get("line_strip") or "")
    trips = feed.read("trips.txt", cols=["route_id", "service_id", "trip_id", "direction_id", "shape_id",
                                         "trip_headsign"])
    trips = trips[trips["route_id"].isin(routes["route_id"])].copy()
    if trips.empty:
        raise FeedError("no trips for the selected rail routes")
    for c in ["direction_id", "shape_id", "trip_headsign"]:
        if c not in trips:
            trips[c] = np.nan
    trips = trips.drop_duplicates("trip_id")

    # count trips per service (frequency-based trips weighted by number of runs)
    weight = pd.Series(1.0, index=trips["trip_id"])
    fr = feed.read("frequencies.txt")
    if fr is not None and not fr.empty:
        fr = fr[fr["trip_id"].isin(trips["trip_id"])].copy()
        if not fr.empty:
            fr["n"] = np.ceil((to_seconds(fr["end_time"]) - to_seconds(fr["start_time"]))
                              / pd.to_numeric(fr["headway_secs"], errors="coerce"))
            w = fr.groupby("trip_id")["n"].sum()
            weight.loc[w.index] = w.values
    trips["w"] = trips["trip_id"].map(weight)
    svc_counts = trips.groupby("service_id")["w"].sum()
    cc, vstart, vend = calendar_counts(feed, svc_counts)

    wd = pick_day(cc, [1, 2, 3])
    sa = pick_day(cc, [5])
    su = pick_day(cc, [6])
    if wd is None:
        wd = pick_day(cc, [0, 1, 2, 3, 4])
    if wd is None:
        raise FeedError("no weekday rail service found in the window")
    days = {"weekday": wd, "saturday": sa, "sunday": su}
    day_trip_ids = {}
    for k, d in days.items():
        if d is None:
            day_trip_ids[k] = set()
        else:
            day_trip_ids[k] = set(trips.loc[trips["service_id"].isin(d["services"]), "trip_id"])
    all_ids = set().union(*day_trip_ids.values())
    st = load_stop_times(feed, all_ids)
    used_trips = trips[trips["trip_id"].isin(all_ids)].copy()
    st, used_trips, has_freq = expand_frequencies(feed, st, used_trips)
    if has_freq:
        base_of = used_trips["trip_id"].str.replace(r"#f\d+$", "", regex=True)
        for k in day_trip_ids:
            ids = day_trip_ids[k]
            day_trip_ids[k] = set(used_trips.loc[base_of.isin(ids), "trip_id"])

    # stops and stations
    stops = feed.read("stops.txt", cols=["stop_id", "stop_name", "stop_lat", "stop_lon", "parent_station",
                                         "location_type"])
    if "parent_station" not in stops:
        stops["parent_station"] = np.nan
    m = english(feed, "stops", "stop_name")
    if m:
        stops["stop_name"] = stops["stop_name"].map(lambda v: m.get(v, v))
    stops["stop_name"] = stops["stop_name"].map(latin_part)
    stops["lat"] = pd.to_numeric(stops["stop_lat"], errors="coerce")
    stops["lon"] = pd.to_numeric(stops["stop_lon"], errors="coerce")
    sinfo = stops.set_index("stop_id")
    used_stop_ids = st["stop_id"].unique()
    used = sinfo.reindex(used_stop_ids)
    parent_share = used["parent_station"].notna().mean() if len(used) else 0
    station_method = "parent stations" if parent_share >= 0.8 else "stop names"
    if station_method == "parent stations":
        station_of = used["parent_station"].fillna(pd.Series(used.index, index=used.index))
        names = sinfo["stop_name"].reindex(station_of.values).values
        station_name = pd.Series(np.where(pd.isna(names), used["stop_name"].values, names), index=used.index)
    else:
        norm0 = used["stop_name"].fillna("").str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
        norm = norm0.str.replace(PLATFORM_SUFFIX, "", regex=True).str.strip()
        # only merge stops whose shortened names match when they are close together (platforms of one
        # station); "SS 15" and "SS 18" a kilometre apart stay separate
        cen = pd.DataFrame({"k": norm, "lat": used["lat"], "lon": used["lon"]}).groupby("k")[["lat", "lon"]].transform("mean")
        spread = pd.Series(haversine_km(used["lat"].values, used["lon"].values, cen["lat"].values, cen["lon"].values),
                           index=used.index).groupby(norm).transform("max")
        norm = pd.Series(np.where(spread > 0.25, norm0, norm), index=used.index)
        station_of = pd.Series(np.where(norm == "", used.index, "name:" + norm), index=used.index)
        short = used["stop_name"].fillna("").str.replace(PLATFORM_SUFFIX, "", regex=True, case=False).str.strip()
        station_name = pd.Series(np.where(spread > 0.25, used["stop_name"].fillna(""), short), index=used.index)
    st["station"] = st["stop_id"].map(station_of)
    # station coordinates: mean of member stop coordinates (falls back to parent coords)
    coord = pd.DataFrame({"station": station_of, "lat": used["lat"], "lon": used["lon"]})
    scoord = coord.groupby("station")[["lat", "lon"]].mean()
    station_name = pd.Series(station_name, index=used.index).fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    sname = pd.Series(station_name.values, index=station_of.values)
    sname = sname[~sname.index.duplicated()]

    tinfo = used_trips.merge(routes[["route_id", "line", "line_long", "color", "rt"]], on="route_id", how="left")
    tinfo = tinfo.set_index("trip_id")
    st["line"] = st["trip_id"].map(tinfo["line"])
    st["dir"] = st["trip_id"].map(tinfo["direction_id"]).fillna("na")

    # per-trip geometry: straight-line distance along the stop sequence
    st = st.sort_values(["trip_id", "seq"]).reset_index(drop=True)
    st["lat"] = st["station"].map(scoord["lat"])
    st["lon"] = st["station"].map(scoord["lon"])
    same = st["trip_id"].eq(st["trip_id"].shift())
    segd = haversine_km(st["lat"].shift().values, st["lon"].shift().values, st["lat"].values, st["lon"].values)
    st["segd"] = np.where(same, segd, np.nan)
    st["segt"] = np.where(same, st["arr"] - st["dep"].shift(), np.nan)
    st["prev_station"] = np.where(same, st["station"].shift(), None)

    g = st.groupby("trip_id")
    trip = pd.DataFrame({
        "start": g["dep"].min(), "end": g["arr"].max(), "straight_km": g["segd"].sum(min_count=1),
        "n_stops": g.size(),
    })
    trip["line"] = tinfo["line"].reindex(trip.index)
    # identical trips listed twice on the same day (e.g. overlapping service ids) are counted once
    trip["sig"] = (trip["line"].astype(str) + "|" + g["station"].first().astype(str) + "|" + trip["start"].astype(str)
                   + "|" + g["station"].last().astype(str) + "|" + trip["end"].astype(str))
    dup_share = {}
    for k in list(day_trip_ids):
        sub = trip[trip.index.isin(day_trip_ids[k])]
        keep = sub.drop_duplicates("sig")
        dup_share[k] = 1 - len(keep) / len(sub) if len(sub) else 0.0
        day_trip_ids[k] = set(keep.index)
    trip["shape_id"] = tinfo["shape_id"].reindex(trip.index)
    lengths = shape_lengths(feed, set(trip["shape_id"].dropna()))
    trip["shape_km"] = trip["shape_id"].map(lengths)
    ok_shape = trip["shape_km"].notna() & (trip["shape_km"] >= 0.9 * trip["straight_km"]) & \
        (trip["shape_km"] <= 2.0 * trip["straight_km"])
    trip["km"] = np.where(ok_shape, trip["shape_km"], trip["straight_km"])
    trip["dur_h"] = (trip["end"] - trip["start"]) / 3600
    shape_share = float(trip["shape_km"].notna().mean())
    shape_used_share = float(ok_shape.mean())

    # ------------------------------------------------------------- per-day indicators
    def day_frame(k):
        return trip[trip.index.isin(day_trip_ids[k])]

    T = day_frame("weekday")
    if T.empty:
        raise FeedError("no stop_times for weekday trips")
    st_wd = st[st["trip_id"].isin(day_trip_ids["weekday"])]

    # curvature factor per line (shape length / straight length), 1.0 when no shapes
    ratio_df = T[ok_shape.reindex(T.index).fillna(False)]
    line_factor = (ratio_df.groupby("line")["shape_km"].sum() / ratio_df.groupby("line")["straight_km"].sum())
    net_factor = (ratio_df["shape_km"].sum() / ratio_df["straight_km"].sum()) if len(ratio_df) else 1.0

    seg = st_wd.dropna(subset=["prev_station"])
    seg = seg[seg["prev_station"] != seg["station"]]
    pair = pd.DataFrame({
        "a": np.where(seg["prev_station"] < seg["station"], seg["prev_station"], seg["station"]),
        "b": np.where(seg["prev_station"] < seg["station"], seg["station"], seg["prev_station"]),
        "d": seg["segd"].values, "line": seg["line"].values,
    })
    line_pairs = pair.drop_duplicates(["line", "a", "b"])
    line_pairs = pd.concat([prune_parallel(g) for _, g in line_pairs.groupby("line")], ignore_index=True)
    line_len = line_pairs.groupby("line")["d"].sum() * line_factor.reindex(
        line_pairs["line"].unique()).fillna(1.0).clip(1.0, 1.6)
    net_pairs = prune_parallel(pair.drop_duplicates(["a", "b"]))
    route_km = float(net_pairs["d"].sum() * min(max(net_factor, 1.0), 1.6))

    # peak trains per hour per line at its busiest platform+direction
    deps = st_wd.copy()
    deps["next_station"] = deps.groupby("trip_id")["station"].shift(-1)
    deps = deps[deps["next_station"].notna()]
    deps = deps.dropna(subset=["dep"])
    deps["hour"] = (deps["dep"] // 3600).astype(int) % 24
    line_rows = []
    hourly_rows = []
    for line, d in deps.groupby("line"):
        key = d.groupby(["station", "next_station"]).size().idxmax()
        dd = d[(d["station"] == key[0]) & (d["next_station"] == key[1])]
        hc = dd.groupby("hour").size().reindex(range(24), fill_value=0)
        peak = int(hc.max())
        for h, v in hc.items():
            hourly_rows.append({"line": line, "hour": h, "departures": int(v)})
        lt = T[T["line"] == line]
        good = lt[(lt["dur_h"] > 0) & (lt["km"] > 0)]
        nst = st_wd.loc[st_wd["line"] == line, "station"].nunique()
        mid = hc.loc[[11, 12, 13]].mean()
        line_rows.append({
            "line": line,
            "line_name": str(routes.loc[routes["line"] == line, "line_long"].iloc[0] or ""),
            "color": routes.loc[routes["line"] == line, "color"].iloc[0],
            "mode": MODE_NAMES.get(int(routes.loc[routes["line"] == line, "rt"].iloc[0]), "rail"),
            "stations": int(nst),
            "length_km": round(float(line_len.get(line, np.nan)), 1),
            "weekday_trips": int(len(lt)),
            "saturday_trips": int(day_frame("saturday")["line"].eq(line).sum()),
            "sunday_trips": int(day_frame("sunday")["line"].eq(line).sum()),
            "peak_trains_per_hour": peak,
            "peak_hour": f"{int(hc.idxmax()):02d}:00",
            "peak_headway_min": round(60 / peak, 1) if peak else np.nan,
            "midday_trains_per_hour": round(float(mid), 1),
            "count_point": str(sname.get(key[0], key[0])),
            "count_direction": "towards " + str(sname.get(key[1], key[1])),
            "first_departure": fmt_time(service_clock(lt["start"]).min()),
            "last_departure": fmt_time(service_clock(lt["start"]).max()),
            "avg_speed_kmh": round(float(good["km"].sum() / good["dur_h"].sum()), 1) if len(good) else np.nan,
        })
    lines = pd.DataFrame(line_rows).sort_values(["peak_trains_per_hour", "weekday_trips"], ascending=False)
    hourly = pd.DataFrame(hourly_rows)

    # trains in service on a 24-hour clock
    nb = DAY // (BIN_MINUTES * 60)
    prof = {}
    for k in ["weekday", "saturday", "sunday"]:
        D = day_frame(k).dropna(subset=["start", "end"])
        arr = np.zeros(nb)
        if not D.empty:
            s = (D["start"].values // (BIN_MINUTES * 60)).astype(int)
            e = np.maximum(s + 1, np.ceil(D["end"].values / (BIN_MINUTES * 60)).astype(int))
            diff = np.zeros(int(e.max()) + 2)
            np.add.at(diff, s, 1)
            np.add.at(diff, e, -1)
            run = np.cumsum(diff)[:-1]
            for i in range(len(run)):
                arr[i % nb] += run[i]
        prof[k] = arr
    profile = pd.DataFrame({"time": [fmt_time(i * BIN_MINUTES * 60) for i in range(nb)],
                            "weekday": prof["weekday"].astype(int), "saturday": prof["saturday"].astype(int),
                            "sunday": prof["sunday"].astype(int)})

    # data quality
    segs = st_wd.dropna(subset=["segd", "segt"])
    segs = segs[segs["segd"] > 0.05]
    zero_t = float((segs["segt"] <= 0).mean()) if len(segs) else 0.0
    sp = segs[segs["segt"] > 0]
    fast = float(((sp["segd"] / (sp["segt"] / 3600)) > MAX_PLAUSIBLE_KMH).mean()) if len(sp) else 0.0
    good = T[(T["dur_h"] > 0) & (T["km"] > 0)]
    avg_speed = float(good["km"].sum() / good["dur_h"].sum()) if len(good) else np.nan
    wd_hours = set(deps["hour"].unique())
    ref = pd.Timestamp(ANALYSIS_DATE)
    notes = []
    if vend < ref:
        notes.append(f"The feed's calendar ended on {vend:%d %b %Y}; the sample days come from the last weeks "
                     f"it covers, so the timetable may have changed since.")
    if vstart > ref:
        notes.append(f"The feed's calendar starts on {vstart:%d %b %Y}, after the analysis date.")
    if shape_share < 0.5:
        notes.append("Most trips have no shape (track geometry), so distances use straight lines between "
                     "stations and understate the real length.")
    elif shape_used_share < shape_share - 0.05:
        notes.append("Some shapes did not match their stop sequence and were replaced by straight-line distances.")
    if zero_t > 0.02:
        notes.append(f"{zero_t:.0%} of station-to-station segments have the same departure and arrival minute "
                     f"(times rounded to the minute), so segment speeds are not reliable; whole-trip figures are.")
    if fast > 0.01:
        notes.append(f"{fast:.1%} of segments imply speeds above {MAX_PLAUSIBLE_KMH} km/h, which points to "
                     f"rounded times or misplaced stops.")
    if dup_share.get("weekday", 0) > 0.005:
        notes.append(f"{dup_share['weekday']:.0%} of weekday trips appeared twice in the feed (same line, times and "
                     f"terminals) and were counted once.")
    if has_freq:
        notes.append("Part of the service is published as frequencies (a train every N minutes) and was "
                     "expanded into individual trips.")
    if station_method == "stop names":
        notes.append("The feed has no parent stations, so stations were counted by unique stop name.")

    if city.get("notes"):
        notes.append(city["notes"])

    def dstr(d):
        return None if d is None else d["date"].strftime("%Y-%m-%d")

    summary = {
        "slug": city["slug"], "city": city["city"], "country": city["country"],
        "continent": city["continent"], "system": city["system"], "feed_id": city["feed_id"],
        "modes": ", ".join(MODE_NAMES.get(m, str(m)) for m in modes),
        "route_types_in_feed": {str(k): int(v) for k, v in inventory.items()},
        "feed_valid_from": vstart.strftime("%Y-%m-%d"), "feed_valid_to": vend.strftime("%Y-%m-%d"),
        "weekday_date": dstr(wd), "saturday_date": dstr(sa), "sunday_date": dstr(su),
        "lines": int(lines.shape[0]),
        "stations": int(st_wd["station"].nunique()),
        "route_km": round(route_km, 1),
        "line_km": round(float(lines["length_km"].sum()), 1),
        "weekday_trips": int(len(T)),
        "saturday_trips": int(len(day_frame("saturday"))),
        "sunday_trips": int(len(day_frame("sunday"))),
        "max_peak_tph": int(lines["peak_trains_per_hour"].max()),
        "max_peak_line": str(lines.iloc[0]["line"]),
        "median_peak_tph": float(lines["peak_trains_per_hour"].median()),
        "best_peak_headway_min": round(60 / lines["peak_trains_per_hour"].max(), 1),
        "median_peak_headway_min": round(float(lines["peak_headway_min"].median()), 1),
        "first_departure": fmt_time(service_clock(T["start"]).min()),
        "last_departure": fmt_time(service_clock(T["start"]).max()),
        "service_span_h": round(float((service_clock(T["start"]).max() - service_clock(T["start"]).min()) / 3600), 1),
        "hours_with_service": int(len(wd_hours)),
        "peak_trains_in_service": int(profile["weekday"].max()),
        "peak_in_service_time": profile.loc[profile["weekday"].idxmax(), "time"],
        "midday_in_service": int(profile.loc[(profile["time"] >= "11:00") & (profile["time"] < "14:00"),
                                             "weekday"].mean()),
        "avg_speed_kmh": round(avg_speed, 1) if not np.isnan(avg_speed) else None,
        "avg_trip_km": round(float(T["km"].mean()), 1),
        "avg_trip_min": round(float(T["dur_h"].mean() * 60), 1),
        "shape_share": round(shape_share, 3),
        "zero_time_segment_share": round(zero_t, 3),
        "implausible_speed_share": round(fast, 4),
        "station_method": station_method,
        "frequencies_expanded": bool(has_freq),
        "duplicate_trip_share": round(dup_share.get("weekday", 0), 3),
        "quality_notes": notes,
    }
    os.makedirs(out_dir, exist_ok=True)
    lines.to_csv(os.path.join(out_dir, "lines.csv"), index=False)
    hourly.to_csv(os.path.join(out_dir, "hourly_departures_count_point.csv"), index=False)
    profile.to_csv(os.path.join(out_dir, "trains_in_service.csv"), index=False)
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
    return summary, lines, hourly, profile
