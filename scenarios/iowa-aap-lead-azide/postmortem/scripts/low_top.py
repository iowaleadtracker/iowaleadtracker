"""What changes if the cloud top was about 200 ft (61 m) and not about 820 ft (251 m).

Usage (from this folder, ``HYSPLIT_DIR`` set)::

    python low_top.py FORECAST_MAPS ANALYSIS_MAPS HYSPLIT_RUN HYSPLIT_TOP61 EPA_DIR \
        VERTICAL_RUN VERTICAL_TOP61 [FIELDS.npz] > ../data/low_top.json

Both models spread the lead along a vertical line from the ground (the tracker) or 10 m
(HYSPLIT) up to a cloud top of 250.9 m, half the Church (1969) open-air height. This is
an assumption that no one checked against the blast. This script reruns the lowest
published case (7% of the lead airborne as fine dust) with the top at 61.0 m. Everything
else is the same. The runs are:

- the tracker on the 9 a.m. forecast and on analyzed weather (``fc_low_top61.html`` and
  ``an_low_top61.html`` in ANALYSIS_MAPS; ``run_forecast_case.py`` and ``run_tracker.sh``
  make them with ``--church-factor``), against ``low-0900.html`` in FORECAST_MAPS and
  ``an_low.html`` in ANALYSIS_MAPS;
- HYSPLIT on NOAA ARL's archived HRRR (``blast-day/2026-11-25-9am-zhang-top61.CONTROL``,
  the published control file with only the top start height changed), against the
  published run.

Each run releases the lead from the two magazines (``data/source.json``). The script
measures each run in the same way as the monitor-placement brief measures its fields. It
finds the bearing from the source at which the highest hourly mean air value peaks at 5,
10 and 20 miles (smoothed by one cell). It also finds the value in the cell nearest each
EPA site. The ground measures are on each model's own cells. The script averages
HYSPLIT's cells 2 x 2 to 0.006 degrees, as for the brief's ground field.

VERTICAL_RUN and VERTICAL_TOP61 are two-hour HYSPLIT runs of the same two releases. They
record the lead in 25 m layers every five minutes over the whole cloud
(``vertical_control.py`` writes their control files). They show how the model spreads
each release by height at the start, and how fast it mixes it.

FIELDS.npz, if given, gets the 61 m fields in the form that the brief's code reads
(``low_top_fields.npz`` in the brief's ``data`` folder).

References
----------
Church (1969).
"""

from __future__ import annotations

import csv
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import lib
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

LOW_CASE = 0.07  # share of the lead airborne in the case the brief's fields are for
TOPS = {"251": "the published top, 250.9 m", "61": "the lower top, 61.0 m"}
RINGS_MI = (5, 10, 20)
SITES = ("AS01", "AS02", "AS03", "AS04", "AS06", "AS12", "AS13")
GROUND_LEVELS = (5.0, 1.0)  # µg/ft²
XACT_5MIN = 0.0064e-9  # kg/m³: the maker's 5-minute detection limit for lead (SCI 2024)
BLOCK = 2  # HYSPLIT output cells averaged each way for the ground measures
LAYER_M = 25  # depth of each layer in the vertical runs
VERTICAL_TIMES = (5, 10, 15, 20, 30, 45, 60, 90, 120)  # minutes after the release
# The area the brief's saved fields cover: the map's area plus a margin.
WINDOW = {"south": 40.45, "north": 41.02, "west": -91.77, "east": -91.04}
GROUND_KEEP = 0.1 * lib.UG_FT2  # ground fields are cut to where they hold this or more
Cut = dict[str, np.ndarray]


def worst_hour(f: lib.Fields) -> np.ndarray:
    """Return the highest hourly mean air in each cell over the run."""
    return np.asarray(np.max(np.stack([f.air[h] for h in sorted(f.air)]), axis=0))


def nearest(f: lib.Fields, field: np.ndarray, lat: float, lon: float) -> float:
    """Return a field's value in the cell nearest a point (the brief's ``nearest``)."""
    j = round((lat - f.lat[0]) / (f.lat[1] - f.lat[0]))
    i = round((lon - f.lon[0]) / (f.lon[1] - f.lon[0]))
    return float(field[j, i]) if 0 <= j < len(f.lat) and 0 <= i < len(f.lon) else 0.0


def on_ring(f: lib.Fields, field: np.ndarray, miles: float) -> tuple[np.ndarray, np.ndarray]:
    """Return bearings from the source and the field at them, at a distance (bilinear)."""
    brg = np.arange(150.0, 300.0, 0.25)
    d = miles * lib.KM_PER_MI
    lat = lib.LAT0 + d * np.cos(np.radians(brg)) / lib.KM_PER_DEG
    lon = lib.LON0 + d * np.sin(np.radians(brg)) / (
        lib.KM_PER_DEG * math.cos(math.radians(lib.LAT0))
    )
    rows = (lat - f.lat[0]) / (f.lat[1] - f.lat[0])
    cols = (lon - f.lon[0]) / (f.lon[1] - f.lon[0])
    return brg, map_coordinates(field, [rows, cols], order=1, cval=0.0)


def ring_peak(f: lib.Fields, field: np.ndarray, miles: float) -> float | None:
    """Return the bearing at which a field is highest at a distance (the brief's measure)."""
    brg, v = on_ring(f, gaussian_filter(field, 1.0), miles)
    return float(brg[int(np.argmax(v))]) if v.max() >= lib.ARMY_AIR else None


def edges(f: lib.Fields, field: np.ndarray, miles: float, level: float) -> list[float] | None:
    """Return the lowest and highest bearing at which a field reaches a level, at a distance."""
    brg, v = on_ring(f, field, miles)
    at = brg[v >= level]
    return [float(at.min()), float(at.max())] if len(at) else None


def ground(lat: np.ndarray, lon: np.ndarray, dep: np.ndarray) -> dict[str, Any]:
    """Return the highest lead on the ground and how far out it reaches each level."""
    la, lo = np.meshgrid(lat, lon, indexing="ij")
    miles, _ = lib.dist_brg(la, lo)
    out: dict[str, Any] = {"highest_ugft2": float(dep.max()) / lib.UG_FT2, "miles_out": {}}
    for level in GROUND_LEVELS:
        at = dep >= level * lib.UG_FT2
        out["miles_out"][f"{level:g}"] = float(miles[at].max()) if at.any() else 0.0
    return out


def coarsen(lat: np.ndarray, lon: np.ndarray, a: np.ndarray) -> tuple[np.ndarray, ...]:
    """Average BLOCK x BLOCK cells, as the site's ``hysplit-archived/make_overlay.py`` does."""
    nlat, nlon = a.shape[0] // BLOCK * BLOCK, a.shape[1] // BLOCK * BLOCK
    mean = a[:nlat, :nlon].reshape(nlat // BLOCK, BLOCK, nlon // BLOCK, BLOCK).mean(axis=(1, 3))
    mid = (BLOCK - 1) / 2
    return (
        lat[:nlat:BLOCK] + mid * (lat[1] - lat[0]),
        lon[:nlon:BLOCK] + mid * (lon[1] - lon[0]),
        mean,
    )


def measure(
    f: lib.Fields, sites: dict[str, tuple[float, float]], *, averaged: bool
) -> dict[str, Any]:
    """Return the brief's measures of one run, and the ones this test adds."""
    air = worst_hour(f)
    dep = f.dep[max(f.dep)]
    glat, glon, gdep = coarsen(f.lat, f.lon, dep) if averaged else (f.lat, f.lon, dep)
    as01 = lib.dist_brg(*sites["AS01"])
    j = round((sites["AS01"][0] - f.lat[0]) / (f.lat[1] - f.lat[0]))
    i = round((sites["AS01"][1] - f.lon[0]) / (f.lon[1] - f.lon[0]))
    around = air[j - 1 : j + 2, i - 1 : i + 2] * 1e9
    return {
        "path": {str(m): ring_peak(f, air, m) for m in RINGS_MI},
        "air_ugm3": {s: nearest(f, air, *sites[s]) * 1e9 for s in SITES},
        "highest_air_ugm3": float(air.max()) * 1e9,
        "ground": ground(glat, glon, gdep),
        "ground_own_cells_ugft2": float(dep.max()) / lib.UG_FT2,
        "square_miles_at_army_line": float(((air >= lib.ARMY_AIR) * f.cell_mi2[:, None]).sum()),
        "as01": {
            "miles": float(as01[0]),
            "bearing": float(as01[1]),
            "cells_around_ugm3": [float(np.min(around)), float(np.max(around))],
            "edges_at_army_line": edges(f, air, float(as01[0]), lib.ARMY_AIR),
            "edges_at_5min_limit": edges(f, air, float(as01[0]), XACT_5MIN),
        },
    }


def vertical(run: Path) -> dict[str, Any]:
    """Return HYSPLIT's lead by height over time from a vertical run (see the module text)."""
    lines = (run / "CONTROL").read_text().split("\n")
    i = next(k for k, line in enumerate(lines) if line.strip() == "cvert")
    tops = [int(x) for x in lines[i + 2].split()]
    for f in run.glob("cvert_*"):
        f.unlink()
    exe = Path(os.environ["HYSPLIT_DIR"]) / "exec" / "con2asc"
    dump = [str(exe), "-icvert", "-d", "-x", "-t"]  # comma-separated, a file per 5 minutes
    subprocess.run(dump, cwd=run, check=True, capture_output=True)  # noqa: S603
    out: dict[str, Any] = {}
    for minutes in VERTICAL_TIMES:
        hhmm = f"{lib.RELEASE_HOUR_UTC + minutes // 60:02d}{minutes % 60:02d}"
        rows = next(run.glob(f"cvert_???_{hhmm}")).read_text().split("\n")
        head = [
            c.strip() for r in rows if r and not r[0].isdigit() for c in r.split(",") if c.strip()
        ]
        mass = np.zeros(len(tops))
        for row in (r for r in rows if r[:1].isdigit()):
            # con2asc cuts long rows: the top layer of the coarsest size is lost (it is empty)
            vals = [float(x) for x in row.split(",") if x.strip()]
            for k, top in enumerate(tops):
                mass[k] += sum(
                    v for c, v in zip(head, vals, strict=False) if c.endswith(f"{top:05d}")
                )
        share = mass / mass.sum()
        cum = np.concatenate([[0.0], np.cumsum(share)])
        out[str(minutes)] = {
            "share_below_100m": float(share[: 100 // LAYER_M].sum()),
            "share_above_150m": float(share[150 // LAYER_M :].sum()),
            "median_m": float(np.interp(0.5, cum, [0, *tops])),
        }
    return out


def tracker_layers(path: Path) -> dict[str, Any]:
    """Return how the tracker starts its cloud: the layers' heights and sizes (model.py).

    Maps made since Dec. 7, 2026 start it as HotSpot does, and record its layers. Older
    maps, which are these scripts' own, spread the material evenly over ``layers`` layers.
    """
    meta = lib.fs.load_map(path)["meta"]
    e = meta["explosionOpts"]
    top, n = float(meta["explosion"]["cloudTop"]), int(e["layers"])
    if "layerShares" in e:
        return {
            "cloud_top_m": top,
            "layer_heights_m": [float(f) * top for f in e["layerHeights"]],
            "layer_shares": [float(s) for s in e["layerShares"]],
            "layer_sigma_z_m": float(e["sigmaZFrac"]) * top,
            "sigma_y_m": float(e["radiusFrac"]) * top,
        }
    return {
        "cloud_top_m": top,
        "layer_heights_m": [(k + 0.5) / n * top for k in range(n)],
        "layer_sigma_z_m": top / (2 * n),
        "sigma_y_m": float(e["radiusFrac"]) * top,
    }


def cut(lat: np.ndarray, lon: np.ndarray, a: np.ndarray, keep: np.ndarray) -> Cut:
    """Keep the rows and columns marked in ``keep`` (a mask on the grid)."""
    rows, cols = np.nonzero(keep.any(axis=1))[0], np.nonzero(keep.any(axis=0))[0]
    r, c = slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)
    return {"lat": lat[r], "lon": lon[c], "field": a[r, c].astype(np.float32)}


def save_fields(path: Path, low: dict[str, lib.Fields]) -> None:
    """Write the 61 m fields the brief's code reads: air for each run, HYSPLIT's ground."""
    out: dict[str, np.ndarray] = {}
    for name, f in low.items():
        la, lo = f.mesh()
        box = (la >= WINDOW["south"]) & (la <= WINDOW["north"])
        box &= (lo >= WINDOW["west"]) & (lo <= WINDOW["east"])
        c = cut(f.lat, f.lon, worst_hour(f), box)
        out |= {f"{name}_lat": c["lat"], f"{name}_lon": c["lon"], f"{name}_air": c["field"]}
    # lead on the ground at the end, averaged as the brief's own HYSPLIT ground field is
    f = low["hysplit"]
    glat, glon, gdep = coarsen(f.lat, f.lon, f.dep[max(f.dep)])
    c = cut(glat, glon, gdep, gdep >= GROUND_KEEP)
    out |= {"hysplit_dep_lat": c["lat"], "hysplit_dep_lon": c["lon"], "hysplit_dep": c["field"]}
    np.savez_compressed(path, **out)  # type: ignore[arg-type]


def main(args: list[str]) -> None:
    """Print the comparison as JSON; write the brief's fields if a path is given."""
    fc, an, hy, hy61, epa, vert, vert61 = (Path(a) for a in args[:7])
    with (epa / "epa_air_stations.csv").open() as fh:
        sites = {
            r["station_id"].replace("-", ""): (float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(fh)
        }
    runs = {
        "forecast": {
            "251": lib.tracker(fc / "low-0900.html"),
            "61": lib.tracker(an / "fc_low_top61.html"),
        },
        "analysis": {
            "251": lib.tracker(an / "an_low.html"),
            "61": lib.tracker(an / "an_low_top61.html"),
        },
        "hysplit": {"251": lib.hysplit(hy, LOW_CASE), "61": lib.hysplit(hy61, LOW_CASE)},
    }
    out: dict[str, Any] = {
        "case": LOW_CASE,
        "tops": TOPS,
        "source": {"lat": lib.LAT0, "lon": lib.LON0},
        "runs": {
            name: {top: measure(f, sites, averaged=name == "hysplit") for top, f in by_top.items()}
            for name, by_top in runs.items()
        },
        "start": {
            "tracker": {
                "251": tracker_layers(an / "an_low.html"),
                "61": tracker_layers(an / "an_low_top61.html"),
            },
            "hysplit_line_m": {"251": [10.0, 250.9], "61": [10.0, 61.0]},
        },
        "hysplit_by_height": {"251": vertical(vert), "61": vertical(vert61)},
    }
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")
    if len(args) > 7:
        save_fields(Path(args[7]), {name: by_top["61"] for name, by_top in runs.items()})


if __name__ == "__main__":
    main(sys.argv[1:])
