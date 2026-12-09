"""Draw one small map per model run, for the side-by-side viewer on the brief's page.

Usage (from this folder; needs matplotlib and Pillow)::

    python brief_runs.py

The script writes ``runs/NAME.jpg`` for the twelve runs of Table 4. These are the tracker
and HYSPLIT, each on the forecast and on the weather analyzed afterward, with the cloud
top at 251, 115 and 61 m.

Every picture shows the same 24-mile square around the plant on the same color scale. It
shows the highest hourly mean lead in air at the ground for the 7% case. The values come
from the fields in ``data`` that ``brief.py`` reads (the tracker on its fine cells,
HYSPLIT on its own).

Cells under the maker's 5-minute limit for EPA's continuous monitors stay blank. The
dashed line is 0.18 µg/m³, the line on the brief's map. The pictures use no background
imagery, so the script downloads nothing. ``runs.json`` lists the pictures for the page.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import brief
import brief_lib as lib
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm
from PIL import Image

if TYPE_CHECKING:
    from matplotlib.axes import Axes

HERE = Path(__file__).resolve().parent
OUT = HERE / "runs"
FLOOR = brief.XACT_LIMIT[5]  # µg/m³: below this a cell is left blank
CEILING = 1000.0
WEST_MI, EAST_MI, SOUTH_MI, NORTH_MI = 20.0, 4.0, 18.0, 6.0
PIXELS = 900
MODELS = {"tracker": "Tracker", "hysplit": "HYSPLIT"}
WEATHER = {"forecast": "forecast weather", "analyzed": "weather analyzed afterward"}
TOPS = {"251": "251 m (published)", "115": "115 m", "61": "61 m"}
#: The day when the script last drew these pictures from changed fields. Set it by hand
#: when the fields change, not from the clock. Thus if you draw them again without a change,
#: the files stay alike.
DRAWN = "Dec. 8, 2026"
NOTE = (
    "Blast Nov. 25, 2026, 9 a.m. CST. Model estimates, not measurements. "
    "7% of the lead airborne. Unofficial."
)
CREDIT = "Iowa Lead Tracker · iowaleadtracker.com"


def grids() -> dict[str, lib.Grid]:
    """Return the twelve fields, keyed like ``tracker-forecast-251``."""
    by_top = {"251": lib.load_fields(), "115": lib.load_top115(), "61": lib.load_low_top()}
    forecast = lib.load_hysplit_forecast()
    out: dict[str, lib.Grid] = {}
    for top, saved in by_top.items():
        out[f"tracker-forecast-{top}"] = saved["forecast"]
        out[f"tracker-analyzed-{top}"] = saved["analysis"]
        out[f"hysplit-analyzed-{top}"] = saved["hysplit"]
        out[f"hysplit-forecast-{top}"] = forecast[top]
    return out


def miles(lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return miles east and north of the modeled source."""
    north = (lat - lib.LAT0) * lib.KM_PER_DEG / lib.KM_PER_MI
    east = (lon - lib.LON0) * lib.KM_PER_DEG * np.cos(np.radians(lib.LAT0)) / lib.KM_PER_MI
    return east, north


def mark_sites(ax: Axes) -> None:
    """Mark the source and EPA's sites of interest."""
    for name, s in brief.sites().items():
        east, north = miles(np.array(s["lat"]), np.array(s["lon"]))
        if not (-WEST_MI < east < EAST_MI and -SOUTH_MI < north < NORTH_MI):
            continue
        monitor = name in brief.XACT
        ax.plot(
            east,
            north,
            marker="D" if monitor else "s",
            markersize=9 if monitor else 6,
            markerfacecolor="white",
            markeredgecolor="black",
            markeredgewidth=1.5,
            linestyle="none",
        )
        ax.annotate(
            name,
            (float(east), float(north)),
            xytext=(7, 6),
            textcoords="offset points",
            fontsize=10,
            fontweight="bold" if monitor else "normal",
            bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "none", "pad": 1},
        )
    ax.plot(0, 0, marker="*", markersize=18, markerfacecolor="#ffd400", markeredgecolor="black")


def draw(key: str, grid: lib.Grid) -> str:
    """Draw one run; return its title."""
    model, weather, top = key.split("-")
    title = f"{MODELS[model]}, {WEATHER[weather]}, cloud top {TOPS[top]}"
    lon, lat, air = grid
    east, north = miles(lat, lon)
    shown = np.ma.masked_less(air * brief.UG, FLOOR)
    fig, ax = plt.subplots(figsize=(6, 7.1), dpi=PIXELS / 6)
    norm = LogNorm(vmin=FLOOR, vmax=CEILING)
    img = ax.pcolormesh(east, north, shown, norm=norm, cmap="magma_r", shading="nearest")
    ax.contour(
        east,
        north,
        air * brief.UG,
        levels=[lib.ARMY_AIR * brief.UG],
        colors="#0b3d91",
        linewidths=1.6,
        linestyles="dashed",
    )
    mark_sites(ax)
    ax.set_xlim(-WEST_MI, EAST_MI)
    ax.set_ylim(-SOUTH_MI, NORTH_MI)
    ax.set_aspect("equal")
    ax.set_facecolor("#f1f1ee")
    ax.grid(color="white", linewidth=0.8)
    ax.set_xlabel("Miles east of the modeled source")
    ax.set_ylabel("Miles north")
    ax.set_title(title, fontsize=11, fontweight="bold")
    bar = fig.colorbar(img, ax=ax, orientation="horizontal", pad=0.11, fraction=0.045)
    bar.set_label("Highest hourly mean lead in air, µg/m³ (dashed line: 0.18)", fontsize=9)
    fig.subplots_adjust(left=0.12, right=0.97, top=0.955, bottom=0.14)
    fig.text(0.5, 0.036, NOTE, ha="center", fontsize=7.6)
    join = 0.61  # where the bold credit ends and the date begins, so the pair sits centered
    fig.text(join, 0.01, CREDIT, ha="right", fontsize=8.5, fontweight="bold")
    fig.text(join, 0.01, f" · drawn {DRAWN}", ha="left", fontsize=8.5)
    png = OUT / f"{key}.png"
    fig.savefig(png)
    plt.close(fig)
    Image.open(png).convert("RGB").save(OUT / f"{key}.jpg", quality=82, optimize=True)
    png.unlink()
    return title


def short(key: str) -> str:
    """Return a run's label for a button, like "Tracker, forecast, 251 m"."""
    model, weather, top = key.split("-")
    return f"{MODELS[model]}, {weather}, {top} m"


def main() -> None:
    """Draw every run and list them."""
    OUT.mkdir(exist_ok=True)
    listed = {key: draw(key, grid) for key, grid in grids().items()}
    order = [f"{m}-{w}-{t}" for m in MODELS for w in WEATHER for t in TOPS]
    runs = [
        {"key": k, "title": listed[k], "short": short(k), "file": f"runs/{k}.jpg", "drawn": DRAWN}
        for k in order
    ]
    (HERE / "runs.json").write_text(json.dumps(runs, indent=1) + "\n")


if __name__ == "__main__":
    main()
