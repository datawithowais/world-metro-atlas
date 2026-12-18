"""Download GTFS feeds listed in src/cities.csv from the Mobility Database mirror.

Each feed is saved outside the repository (RAW_DIR) and logged in
output/download_log.csv with URL, date, size and SHA-256.
Downloaded files are treated as data only; nothing inside them is executed.
"""
import csv
import datetime as dt
import hashlib
import os
import sys
import urllib.request

from config import RAW_DIR, CATALOG_CSV, OUTPUT_DIR, MAX_FEED_MB, load_cities

UA = {"User-Agent": "world-metro-atlas/1.0 (open data research)"}


def head_size(url):
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=60) as r:
            return int(r.headers.get("Content-Length") or 0)
    except Exception:
        return -1


def catalog_rows():
    rows = {}
    with open(CATALOG_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows[r["id"]] = r
    return rows


def download(url, dest):
    req = urllib.request.Request(url, headers=UA)
    h = hashlib.sha256()
    size = 0
    tmp = dest + ".part"
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as out:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            out.write(chunk)
            size += len(chunk)
    os.replace(tmp, dest)
    return size, h.hexdigest()


def read_log(log_path):
    """Latest record per feed (the log is append-only, so several runs can share it)."""
    done = {}
    if os.path.exists(log_path):
        with open(log_path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                done[r["feed_id"]] = r
    return done


FIELDS = ["feed_id", "url", "downloaded_utc", "bytes", "sha256", "status"]


def main(only=None):
    os.makedirs(RAW_DIR, exist_ok=True)
    cat = catalog_rows()
    log_path = os.path.join(OUTPUT_DIR, "download_log.csv")
    if not os.path.exists(log_path):
        with open(log_path, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=FIELDS).writeheader()
    cities = load_cities()
    if only:
        order = {s: i for i, s in enumerate(only)}
        cities = sorted([c for c in cities if c["slug"] in order], key=lambda c: order[c["slug"]])
    for c in cities:
        fid = c["feed_id"]
        dest = os.path.join(RAW_DIR, fid + ".zip")
        prev = read_log(log_path).get(fid)
        if prev and prev["status"] == "ok" and os.path.exists(dest):
            continue
        row = cat.get(fid, {})
        url = row.get("urls.latest") or f"https://files.mobilitydatabase.org/{fid}/latest.zip"
        size = head_size(url)
        rec = {"feed_id": fid, "url": url, "downloaded_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
               "bytes": size, "sha256": "", "status": ""}
        if size > MAX_FEED_MB * 1e6:
            rec["status"] = f"skipped: {size/1e6:.0f} MB over limit"
        else:
            for attempt in range(3):
                try:
                    n, sha = download(url, dest)
                    rec.update(bytes=n, sha256=sha, status="ok")
                    break
                except Exception as e:
                    rec["status"] = f"failed: {type(e).__name__}: {e}"[:200]
        print(c["slug"], fid, rec["bytes"], rec["status"], flush=True)
        with open(log_path, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=FIELDS).writerow(rec)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
