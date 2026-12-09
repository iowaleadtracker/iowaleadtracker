"""The tracker's highest short averages at EPA's sites, beside its highest hourly means.

Usage (from this folder)::

    python short_peaks.py STEPS_DIR EPA_DIR > ../data/short_peaks.json

The brief's tables give each run's highest hourly mean of lead in air at the ground. EPA's
continuous monitors report every few minutes. A cloud that passes a site in less than an
hour has a short average well above its hourly mean. STEPS_DIR holds, for each run named
in ``RUNS``, the page and the field at every one-minute model step that ``step_run.py``
saved (``an_251.html`` and ``an_251.npz``, and so on).

The script moves each field to the two magazines as ``lib.tracker`` moves the hourly
ones. From the series in the cell nearest each site, it gives:

- the highest running mean over 1, 5, 15 and 60 minutes;
- the highest clock-hour mean (the tables' measure);
- when the cloud first arrives and how long it stays;
- the whole run's dose (the mean times the hours), which is what a filter sampler adds up.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import lib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import forecast_summary as fs

RUNS = {
    "forecast": {"251": "fc_251", "115": "fc_115", "61": "fc_61"},
    "analysis": {"251": "an_251", "115": "an_115", "61": "an_61"},
}
SITES = (
    "AS01",
    "AS02",
    "AS03",
    "AS04",
    "AS06",
    "AS12",
    "AS13",
    "AS14",
    "AS18",
    "AS35",
    "AS36",
    "AS37",
)
WINDOWS_MIN = (1, 5, 15, 60)
XACT_5MIN = 0.0064e-9  # kg/m³: the maker's 5-minute detection limit for lead (SCI 2024)
UG = 1e9


def steps_at_sources(folder: Path, name: str) -> tuple[lib.Fields, np.ndarray, float]:
    """Return a run's hourly fields, its step fields moved the same way (kg/m³), and dt."""
    page = folder / f"{name}.html"
    f = lib.tracker(page)
    z = np.load(folder / f"{name}.npz")
    air, dt = z["air"].astype(float), float(z["dt"])
    # the page gives lead; the steps are in the model's units: scale by the hourly means
    d = fs.load_map(page)
    hourly = fs.field(d, "conc")
    per_hour = round(3600 / dt)
    mine = air.reshape(len(hourly), per_hour, *air.shape[1:]).mean(axis=1)
    big = hourly > float(np.max(hourly)) * 1e-3
    scale = float(np.median(hourly[big] / mine[big]))
    g = d["grid"]
    dlat, dlon = (g["north"] - g["south"]) / g["ny"], (g["east"] - g["west"]) / g["nx"]
    moved = lib._to_sources(air[:, ::-1, :] * scale, dlat, dlon)  # noqa: SLF001
    return f, moved, dt


def running_max(series: np.ndarray, n: int) -> float:
    """Return the highest mean over ``n`` steps in a row."""
    total = np.cumsum(np.concatenate([[0.0], series]))
    return float(np.max(total[n:] - total[:-n]) / n)


def at_site(f: lib.Fields, steps: np.ndarray, dt: float, lat: float, lon: float) -> dict[str, Any]:
    """Return the measures of the series in the cell nearest a point."""
    j = round((lat - f.lat[0]) / (f.lat[1] - f.lat[0]))
    i = round((lon - f.lon[0]) / (f.lon[1] - f.lon[0]))
    series = steps[:, j, i]
    per_min = 60 / dt
    out: dict[str, Any] = {
        "running_max_ugm3": {
            str(m): running_max(series, round(m * per_min)) * UG for m in WINDOWS_MIN
        },
        "clock_hour_max_ugm3": float(np.max(series.reshape(-1, round(60 * per_min)).mean(axis=1)))
        * UG,
        "from_hourly_page_ugm3": float(max(f.air[h][j, i] for h in f.air)) * UG,
    }
    over = np.nonzero(series >= XACT_5MIN)[0]
    # what a filter sampler adds up over the whole run: the mean times the hours, µg·h/m³
    out["dose_ugm3_h"] = float(series.sum() * dt / 3600) * UG
    out["minutes_over_5min_limit"] = float(len(over) / per_min)
    out["first_over_min_after_blast"] = float(over[0] / per_min) if len(over) else None
    out["peak_min_after_blast"] = (
        float(np.argmax(series) / per_min) if float(np.max(series)) > 0 else None
    )
    return out


def main(args: list[str]) -> None:
    """Print the measures for every run as JSON."""
    folder, epa = Path(args[0]), Path(args[1])
    with (epa / "epa_air_stations.csv").open() as fh:
        sites = {
            r["station_id"].replace("-", ""): (float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(fh)
        }
    out: dict[str, Any] = {"windows_min": WINDOWS_MIN, "step_s": None, "runs": {}}
    for run, tops in RUNS.items():
        out["runs"][run] = {}
        for top, name in tops.items():
            f, steps, dt = steps_at_sources(folder, name)
            out["step_s"] = dt
            out["runs"][run][top] = {s: at_site(f, steps, dt, *sites[s]) for s in SITES}
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
