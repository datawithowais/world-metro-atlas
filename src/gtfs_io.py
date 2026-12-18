"""Minimal, memory-aware GTFS reading helpers (pandas only)."""
import io
import zipfile

import numpy as np
import pandas as pd


class Feed:
    def __init__(self, path, inner=None):
        z = zipfile.ZipFile(path)
        if inner:
            z = zipfile.ZipFile(io.BytesIO(z.read(inner)))
        self.z = z
        self.files = {}
        for n in z.namelist():
            base = n.rsplit("/", 1)[-1].lower()
            if base.endswith(".txt") and base not in self.files:
                self.files[base] = n

    def has(self, name):
        return name in self.files

    def columns(self, name):
        with self.z.open(self.files[name]) as f:
            head = f.readline().decode("utf-8-sig", errors="replace")
        return [c.strip().strip('"') for c in head.strip().split(",")]

    def read(self, name, cols=None, chunksize=None):
        """Read a GTFS table as strings. `cols` keeps only those columns that exist."""
        if not self.has(name):
            return None
        present = self.columns(name)
        use = None
        if cols is not None:
            use = [c for c in cols if c in present]
        f = self.z.open(self.files[name])
        kw = dict(dtype=str, keep_default_na=False, na_values=[""], encoding="utf-8-sig",
                  skipinitialspace=True, on_bad_lines="skip")
        if use is not None:
            wanted = set(use)
            kw["usecols"] = lambda c: c.strip().strip('"') in wanted
        if chunksize:
            kw["chunksize"] = chunksize
            reader = pd.read_csv(f, **kw)
            return (_clean(df) for df in reader)
        return _clean(pd.read_csv(f, **kw))


def _clean(df):
    df.columns = [c.strip().strip('"') for c in df.columns]
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].str.strip()
    return df


def to_seconds(s):
    """'HH:MM:SS' (hours may exceed 24) -> float seconds; blanks -> NaN."""
    s = s.fillna("").astype(str).str.strip()
    parts = s.str.split(":", expand=True)
    if parts.shape[1] < 3:
        return pd.Series(np.nan, index=s.index)
    h = pd.to_numeric(parts[0], errors="coerce")
    m = pd.to_numeric(parts[1], errors="coerce")
    sec = pd.to_numeric(parts[2], errors="coerce")
    return h * 3600 + m * 60 + sec


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
