"""Small, plain PNG charts for each city page."""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

INK = "#1f2933"
MUTED = "#6b7785"
GRID = "#e4e7eb"
DAY_COLORS = {"weekday": "#1c5d99", "saturday": "#d1822b", "sunday": "#7a9e3d"}
FALLBACK = ["#1c5d99", "#c0392b", "#2e8b57", "#d1822b", "#6c4f9e", "#008b8b", "#8b5a2b", "#b03a7a",
            "#4f6d7a", "#9a8c00", "#3b7dd8", "#7f7f7f"]


def _style(ax):
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color("#9aa5b1")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _save(fig, path):
    fig.savefig(path, dpi=110, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def service_profile(profile, city, path):
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    x = np.arange(len(profile)) * 5 / 60
    for k in ["weekday", "saturday", "sunday"]:
        if profile[k].sum() > 0:
            ax.plot(x, profile[k], color=DAY_COLORS[k], lw=2 if k == "weekday" else 1.4, label=k.capitalize())
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 3))
    ax.set_xticklabels([f"{h:02d}:00" for h in range(0, 25, 3)])
    ax.set_ylim(0, None)
    ax.set_ylabel("Trains in service", color=MUTED, fontsize=9)
    ax.set_title(f"{city}: scheduled trains in service through the day", loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, fontsize=9, ncol=3, loc="upper left")
    _style(ax)
    _save(fig, path)


def peak_tph(lines, city, path):
    d = lines.sort_values("peak_trains_per_hour").tail(20)
    fig, ax = plt.subplots(figsize=(7.6, max(2.2, 0.32 * len(d) + 1.0)))
    cols = [c if isinstance(c, str) and c.startswith("#") and c.upper() not in ("#FFFFFF",) else
            FALLBACK[i % len(FALLBACK)] for i, c in enumerate(d["color"])]
    ax.barh(d["line"].astype(str), d["peak_trains_per_hour"], color=cols, edgecolor="#55606e", linewidth=0.4)
    for y, (v, h) in enumerate(zip(d["peak_trains_per_hour"], d["peak_headway_min"])):
        ax.text(v + 0.2, y, f"{v}  (every {h:g} min)", va="center", fontsize=8, color=MUTED)
    ax.set_xlabel("Trains per hour, busiest hour, one direction", color=MUTED, fontsize=9)
    extra = f" (20 most frequent of {len(lines)} lines)" if len(lines) > 20 else ""
    ax.set_title(f"{city}: peak frequency by line{extra}", loc="left", fontsize=11, color=INK)
    ax.set_xlim(0, d["peak_trains_per_hour"].max() * 1.35 + 1)
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID)
    _save(fig, path)


def hourly_lines(hourly, lines, city, path, top=6):
    keep = list(lines.sort_values("weekday_trips", ascending=False)["line"].head(top))
    colors = dict(zip(lines["line"], lines["color"]))
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    for i, ln in enumerate(keep):
        h = hourly[hourly["line"] == ln].sort_values("hour")
        h = pd.concat([h, h.tail(1).assign(hour=24)])
        c = colors.get(ln)
        if not (isinstance(c, str) and c.startswith("#")) or c.upper() == "#FFFFFF":
            c = FALLBACK[i % len(FALLBACK)]
        ax.step(h["hour"], h["departures"], where="post", color=c, lw=1.6, label=str(ln))
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 3))
    ax.set_xticklabels([f"{h:02d}:00" for h in range(0, 25, 3)])
    ax.set_ylim(0, None)
    ax.set_ylabel("Departures per hour", color=MUTED, fontsize=9)
    title = "busiest lines" if len(lines) > top else "each line"
    ax.set_title(f"{city}: weekday trains per hour at the count point, {title}", loc="left", fontsize=11,
                 color=INK)
    ax.legend(frameon=False, fontsize=8, ncol=min(6, len(keep)), loc="upper left", bbox_to_anchor=(0, -0.12))
    _style(ax)
    _save(fig, path)


def make_all(slug, city, lines, hourly, profile, img_dir):
    os.makedirs(img_dir, exist_ok=True)
    out = {}
    out["profile"] = f"{slug}-trains-in-service.png"
    service_profile(profile, city, os.path.join(img_dir, out["profile"]))
    out["tph"] = f"{slug}-peak-frequency.png"
    peak_tph(lines, city, os.path.join(img_dir, out["tph"]))
    out["hourly"] = f"{slug}-hourly-frequency.png"
    hourly_lines(hourly, lines, city, os.path.join(img_dir, out["hourly"]))
    return out
