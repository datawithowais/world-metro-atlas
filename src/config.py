"""Settings for the World Metro Atlas pipeline. Edit here, not inside the scripts."""
import csv
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "src")
OUTPUT_DIR = os.path.join(ROOT, "output")
SITE_DIR = os.path.join(ROOT, "docs")

# Raw feeds live outside the repository (they are large and carry their own licences).
DATA_ROOT = os.environ.get("WMA_DATA", r"D:\portfolio-data\world-metro-atlas")
RAW_DIR = os.path.join(DATA_ROOT, "raw")
CATALOG_CSV = os.path.join(DATA_ROOT, "catalog", "feeds_v2.csv")
CATALOG_URL = "https://files.mobilitydatabase.org/feeds_v2.csv"

MAX_FEED_MB = 300          # skip feeds larger than this
ANALYSIS_DATE = "2026-12-18"  # reference date used to choose sample days
WINDOW_DAYS = 56           # days scanned to pick typical weekday / Saturday / Sunday
BIN_MINUTES = 5            # resolution of the trains-in-service curve
MAX_PLAUSIBLE_KMH = 130    # stop-to-stop speeds above this are flagged as implausible

SITE_BASE = "https://datawithowais.github.io/world-metro-atlas/"
AUTHOR = "Muhammad Owais"
AUTHOR_ROLE = "transportation data scientist"
LINKEDIN = "https://www.linkedin.com/in/muhammad-owais-data-scientist/"
GITHUB = "https://github.com/datawithowais"
REPO = "https://github.com/datawithowais/world-metro-atlas"

# GTFS extended route types mapped to the basic ones.
def basic_route_type(t):
    t = int(t)
    if t < 100:
        return t
    if 100 <= t < 200:
        return 2      # railway service
    if 400 <= t < 405:
        return 1      # metro / underground / urban railway
    if t == 405:
        return 12     # monorail
    if 900 <= t < 1000:
        return 0      # tram
    if 1400 <= t < 1500:
        return 7      # funicular
    return t


MODE_NAMES = {0: "tram / light rail", 1: "metro", 2: "rail", 12: "monorail", 7: "funicular"}


def load_cities(path=os.path.join(SRC_DIR, "cities.csv")):
    with open(path, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["slug"] and not r["slug"].startswith("#")]
