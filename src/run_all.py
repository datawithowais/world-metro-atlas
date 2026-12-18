"""Run the metrics and charts for every city whose feed has been downloaded.

Usage:  py -3 run_all.py [slug ...]
Writes output/cities/<slug>/*, docs/img/*, output/run_status.csv and output/all_cities_metrics.csv.
"""
import csv
import json
import os
import sys
import time
import traceback

import pandas as pd

from config import OUTPUT_DIR, RAW_DIR, SITE_DIR, load_cities
from metrics import analyse, FeedError
from charts import make_all

STATUS = os.path.join(OUTPUT_DIR, "run_status.csv")


def read_status():
    if not os.path.exists(STATUS):
        return {}
    with open(STATUS, encoding="utf-8") as f:
        return {r["slug"]: r for r in csv.DictReader(f)}


def write_status(st):
    with open(STATUS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["slug", "feed_id", "status", "detail", "seconds"])
        w.writeheader()
        for r in st.values():
            w.writerow(r)


def main(only=None):
    status = read_status()
    for c in load_cities():
        slug = c["slug"]
        if only and slug not in only:
            continue
        path = os.path.join(RAW_DIR, c["feed_id"] + ".zip")
        if not os.path.exists(path):
            continue
        t0 = time.time()
        try:
            summary, lines, hourly, profile = analyse(c, path, os.path.join(OUTPUT_DIR, "cities", slug))
            make_all(slug, c["city"], lines, hourly, profile, os.path.join(SITE_DIR, "img"))
            status[slug] = {"slug": slug, "feed_id": c["feed_id"], "status": "ok",
                            "detail": f"{summary['lines']} lines, {summary['weekday_trips']} weekday trips",
                            "seconds": round(time.time() - t0)}
        except FeedError as e:
            status[slug] = {"slug": slug, "feed_id": c["feed_id"], "status": "skipped", "detail": str(e)[:300],
                            "seconds": round(time.time() - t0)}
        except Exception as e:  # keep going; record the failure
            traceback.print_exc()
            status[slug] = {"slug": slug, "feed_id": c["feed_id"], "status": "error",
                            "detail": f"{type(e).__name__}: {e}"[:300], "seconds": round(time.time() - t0)}
        print(slug, status[slug]["status"], status[slug]["detail"], status[slug]["seconds"], "s", flush=True)
        write_status(status)
    collect()


def collect():
    rows = []
    for c in load_cities():
        p = os.path.join(OUTPUT_DIR, "cities", c["slug"], "summary.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                s = json.load(f)
            s.pop("quality_notes", None)
            s["route_types_in_feed"] = json.dumps(s["route_types_in_feed"])
            rows.append(s)
    if rows:
        pd.DataFrame(rows).to_csv(os.path.join(OUTPUT_DIR, "all_cities_metrics.csv"), index=False)


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
