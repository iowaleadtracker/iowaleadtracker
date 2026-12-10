"""Redraw the monitor-placement map and recompute every number in this folder's README.

Usage (from anywhere; needs the network for the aerial imagery only)::

    python scenarios/iowa-aap-lead-azide/postmortem/monitor-placement-brief/brief.py

The script reads these from ``data/`` (see ``data/README.md``) and from the wider
analysis's saved results in ``../data``:

- the three modeled fields that the map is drawn from;
- the same fields with a lower cloud top;
- the modeled lead on the ground;
- EPA's public site list and real-time readings;
- where the models put the release;
- the Army's final ground map, with where it sits on the ground.

It writes ``monitor_placement_map.png`` (and a smaller ``.jpg`` copy for the site's page)
and ``numbers.json``. It rewrites the tables between the ``<!-- table:NAME -->`` markers in
``README.md``. Pass ``--no-map`` to skip the map (then the script does not need the
network).
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import brief_lib as lib
import brief_map
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

if TYPE_CHECKING:
    from collections.abc import Mapping

HERE = Path(__file__).resolve().parent
RELEASE_UTC = "2026-11-25 15:00"
XACT = ("AS01", "AS02", "AS03", "AS04")
FILTER = ("AS06", "AS12", "AS13")
RUNS = {
    "forecast": "Tracker, forecast",
    "analysis": "Tracker, analyzed weather",
    "hysplit": "HYSPLIT, archived weather",
}
RINGS_MI = (5, 10, 20)
PIXEL_MI = 0.6  # one pixel of the Army's map
UG = lib.UG
SMALL = 0.001
# Lead on the ground, for "What is needed now": what a sample could show.
GROUND_RUNS = {
    "tracker": "Tracker, the site's archived-weather map",
    "hysplit": "HYSPLIT, archived weather",
}
UG_FT2 = 1e9 * 0.09290304  # kg/m2 to µg/ft2
KG_PER_LB = 0.45359237
ACTION_LEVEL = 5.0  # µg/ft2: EPA's lowest dust-lead action level, for floors (EPA 2024a)
WIPE_LIMIT = 0.8 * ACTION_LEVEL  # µg/ft2 an accredited lab must be able to measure (EPA 2024b)
GROUND_LEVELS = (ACTION_LEVEL, 1.0)  # µg/ft2
SOIL_DEPTH_M, SOIL_KG_M3 = 0.0254, 1300.0  # the top inch of soil at 1.3 g/cm3 (assumed)
# Lead in Iowa's soil, mg/kg: 91 samples of USGS's 2007-2010 background survey (EPA undated).
IOWA_SOIL = {"samples": 91, "median": 21.7, "lowest": 8.4, "highest": 48.5}
LOW_CASE = 0.07  # share of the lead airborne in the case the fields are for
# The maker's detection limits for lead on its Xact 625i, µg/m3, by sampling time in minutes:
# one standard deviation, free of interference (SCI 2024). EPA ran 5-minute samples from
# 7 a.m. to 2 p.m. on the day of the detonation and hourly ones otherwise (EPA 2026d).
XACT_LIMIT = {5: 6.4e-3, 15: 1.0e-3, 30: 0.36e-3, 60: 0.13e-3}
# The cloud-top test: the published runs' top and the lower one, m above the ground.
TOPS_M = {"251": 250.9, "115": 115.0, "61": 61.0}
# Table 4 also has HYSPLIT on the weather that was forecast (data/README.md).
LOW_TOP_RUNS = {**RUNS, "hysplit_forecast": "HYSPLIT, forecast weather"}
# The sites Table 4 lists: the four continuous lead monitors, then the filter sites of Table 2.
LOW_TOP_SITES = (*XACT, *FILTER)


def nearest(grid: lib.Grid, lat: float, lon: float) -> float:
    """Return a field's value in the cell nearest a point (0 outside the saved area)."""
    glon, glat, air = grid
    j = round((lat - glat[0]) / (glat[1] - glat[0]))
    i = round((lon - glon[0]) / (glon[1] - glon[0]))
    return float(air[j, i]) if 0 <= j < len(glat) and 0 <= i < len(glon) else 0.0


def ring_peak(grid: lib.Grid, miles: float) -> float | None:
    """Return the bearing from the source at which a field is highest, at a distance."""
    glon, glat, air = grid
    brg = np.arange(150.0, 300.0, 0.25)
    d = miles * lib.KM_PER_MI
    lat = lib.LAT0 + d * np.cos(np.radians(brg)) / lib.KM_PER_DEG
    lon = lib.LON0 + d * np.sin(np.radians(brg)) / (
        lib.KM_PER_DEG * math.cos(math.radians(lib.LAT0))
    )
    rows = (lat - glat[0]) / (glat[1] - glat[0])
    cols = (lon - glon[0]) / (glon[1] - glon[0])
    v = map_coordinates(gaussian_filter(air, 1.0), [rows, cols], order=1, cval=0.0)
    return float(brg[int(np.argmax(v))]) if v.max() >= lib.ARMY_AIR else None


def on_army_map(lat: float, lon: float) -> dict[str, Any]:
    """Say where a point falls on the Army's final ground map.

    The function returns the miles to the nearest traced pixel of the 5 µg/ft² zone. It also
    returns whether the point is under the magenta plant marker, which hides whatever the
    map shows there.
    """
    ref = lib.army_placement()
    zones = lib.army_zones()
    x, y = (float(v) for v in lib.to_pixel(ref, np.array(lon), np.array(lat)))
    ys, xs = np.nonzero(zones["dep5"])
    px_per_mi = ref["k"] / (lib.KM_PER_DEG * math.cos(math.radians(lat)) / lib.KM_PER_MI)
    return {
        "miles_to_zone": float(np.hypot(xs - x, ys - y).min() / px_per_mi),
        "under_marker": bool(zones["marker"][round(y), round(x)]),
    }


def sites() -> dict[str, dict[str, Any]]:
    """Return EPA's sites of interest with distance and bearing from the modeled source."""
    out = {}
    with (HERE / "data/epa/epa_air_stations.csv").open() as fh:
        for r in csv.DictReader(fh):
            name = r["station_id"].replace("-", "")
            if name in XACT + FILTER:
                la, lo = float(r["lat"]), float(r["lon"])
                d, b = lib.dist_brg(la, lo)
                out[name] = {"lat": la, "lon": lo, "miles": float(d), "bearing": float(b)}
    return dict(sorted(out.items()))


def in_rerun_path(grids: dict[str, lib.Grid]) -> dict[str, dict[str, Any]]:
    """Return EPA's sites where either rerun on analyzed weather reaches the Army's air line.

    The function covers only the saved area, about 30 miles from the source. Values are for
    the 7% case.
    """
    found: list[tuple[float, str, dict[str, Any]]] = []
    with (HERE / "data/epa/epa_air_stations.csv").open() as fh:
        for r in csv.DictReader(fh):
            la, lo = float(r["lat"]), float(r["lon"])
            air = {k: nearest(grids[k], la, lo) * UG for k in ("analysis", "hysplit")}
            if max(air.values()) >= lib.ARMY_AIR * UG:
                d, b = lib.dist_brg(la, lo)
                site = {
                    "lat": la,
                    "lon": lo,
                    "miles": float(d),
                    "bearing": float(b),
                    "air_ugm3": air,
                    "instruments": r["instruments"],
                }
                found.append((float(d), r["station_id"].replace("-", ""), site))
    return {name: site for _, name, site in sorted(found, key=lambda f: f[0])}


def readings() -> dict[str, dict[str, Any]]:
    """Summarize EPA's posted real-time readings, by station, from the detonation on."""
    with (HERE / "data/epa/epa_xact_public_viewer.csv").open() as fh:
        rows = list(csv.DictReader(fh))
    out: dict[str, dict[str, Any]] = {}
    for name in (*XACT, "all"):
        mine = [r for r in rows if name in ("all", r["station_id"])]
        after = [float(r["concentration"]) for r in mine if r["time_utc"] >= RELEASE_UTC]
        before = [float(r["concentration"]) for r in mine if r["time_utc"] < RELEASE_UTC]
        out[name] = {
            "posted": len(after),
            "zero": sum(v == 0 for v in after),
            "highest": max(after),
            "highest_before": max(before, default=0.0),
            "last_utc": max(r["time_utc"] for r in mine),
        }
    return out


#: EPA's data as saved for the site's map (tools/refresh_epa.py) on Nov. 30, 2026. This is a
#: dated copy, newer than the rest of data/epa. The site pulls its own file again every few
#: hours. This copy changes only when someone copies a newer one here and updates the text.
MAP_EPA = HERE / "data" / "epa" / "epa_sites_2026-11-30.json"


def central(utc: str) -> str:
    """Return a time like 2026-11-29T20:58Z as "Nov. 29, 2:58 p.m. CST"."""
    cst = dt.timezone(dt.timedelta(hours=-6))
    t = dt.datetime.strptime(utc, "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc).astimezone(cst)
    half = "a.m." if t.hour < 12 else "p.m."
    return f"{t:%b}. {t.day}, {(t.hour - 1) % 12 + 1}:{t:%M} {half} CST"


def latest_readings() -> dict[str, Any]:
    """Return each continuous monitor's readings since the blast in the map's saved copy."""
    saved = json.loads(MAP_EPA.read_text(encoding="utf-8"))
    monitors: dict[str, Any] = {}
    for site in saved["sites"]:
        if site.get("id") in XACT:
            x = site["readings"]["xact"]
            monitors[site["id"]] = {
                "posted": x["posted"],
                "zero": x["zero"],
                "highest": x["max"]["v"],
                "highest_at": central(x["max"]["t"]),
                "last": central(x["last"]["t"]),
            }
    return {
        "saved": central(saved["retrieved"]),
        "posted": sum(m["posted"] for m in monitors.values()),
        "zero": sum(m["zero"] for m in monitors.values()),
        "monitors": {k: monitors[k] for k in XACT},
    }


#: The pump flows that the filter table uses, in liters a minute. EPA did not publish its
#: own.
FLOWS_LPM = (2.0, 10.0)
M3_PER_HOUR_PER_LPM = 0.06


def cassettes() -> dict[str, Any]:
    """Return EPA's posted air cassette (filter) results in the map's saved copy, by site."""
    saved = json.loads(MAP_EPA.read_text(encoding="utf-8"))
    by_site: dict[str, Any] = {}
    for site in saved["sites"]:
        got = (site.get("readings") or {}).get("cassette")
        if site.get("id") and got and got["posted"]:
            by_site[site["id"]] = {
                "posted": got["posted"],
                "nondetect": got["nondetect"],
                "results": sorted({x["result"] for x in got["samples"]}),
                "timed": sum(x["t"] is not None for x in got["samples"]),
            }
    return {
        "saved": central(saved["retrieved"]),
        "sites": len(by_site),
        "posted": sum(v["posted"] for v in by_site.values()),
        "nondetect": sum(v["nondetect"] for v in by_site.values()),
        "timed": sum(v["timed"] for v in by_site.values()),
        "by_site": by_site,
    }


def filters(path: dict[str, dict[str, Any]], posted: dict[str, Any]) -> dict[str, Any]:
    """Return what a filter at each site in the analyzed path would collect, 7% case.

    A filter adds up what passes. Thus what it holds is the air's dose (the mean times the
    hours, µg·h/m³) times the pump's flow. This is true for any sampling period, if the
    filter ran while the cloud passed. The tracker's dose is in ``../data/short_peaks.json``
    (fine cells). HYSPLIT's dose is the sum of its hourly fields saved for maps
    (``hy_an_251``), in the cell nearest each site. Per liter a minute of flow, a filter
    holds the dose times 0.06 m³.
    """
    tracker = json.loads((WIDER / "short_peaks.json").read_text())["runs"]["analysis"]["251"]
    z = lib.open_fields("hy_an_251")
    out: dict[str, Any] = {}
    for name, s in path.items():
        dose = {
            "tracker": tracker[name]["dose_ugm3_h"],
            "hysplit": cell_dose(z, s["lat"], s["lon"]),
        }
        per_lpm = sorted(v * M3_PER_HOUR_PER_LPM for v in dose.values())
        out[name] = {
            "miles": s["miles"],
            "bearing": s["bearing"],
            "dose_ugm3_h": dose,
            "ug_per_lpm": per_lpm,
            "ug_at_flow": {f"{f:g}": [v * f for v in per_lpm] for f in FLOWS_LPM},
            "epa": posted["by_site"].get(name),
        }
    return {"flows_lpm": FLOWS_LPM, "sites": out}


def cell_dose(z: dict[str, np.ndarray], lat: float, lon: float) -> float:
    """Return the sum of a saved run's hourly air in the cell nearest a point, µg·h/m³."""
    j = round((lat - z["lat"][0]) / (z["lat"][1] - z["lat"][0]))
    i = round((lon - z["lon"][0]) / (z["lon"][1] - z["lon"][0]))
    if not (0 <= j < len(z["lat"]) and 0 <= i < len(z["lon"])):
        return 0.0
    return float(z["air_hourly"][:, j, i].astype(float).sum()) * UG


def ground() -> dict[str, Any]:
    """Return what the two models put on the ground, and what that adds to soil."""
    z = np.load(HERE / "data" / "ground_fields.npz")
    out: dict[str, Any] = {
        "wipe_limit_ugft2": WIPE_LIMIT,
        "soil": {**IOWA_SOIL, "depth_m": SOIL_DEPTH_M, "kg_m3": SOIL_KG_M3},
        "runs": {},
    }
    for run in GROUND_RUNS:
        out["runs"][run] = ground_run(z, run)
    return out


def ground_run(z: Mapping[str, np.ndarray], run: str) -> dict[str, Any]:
    """Return one run's lead on the ground in Table A: its highest, its levels, and soil."""
    lat, lon, dep = z[f"{run}_lat"], z[f"{run}_lon"], z[f"{run}_dep"].astype(float)
    peak = float(np.max(dep))
    soil = peak / (SOIL_DEPTH_M * SOIL_KG_M3) * 1e6  # mg of lead per kg of soil
    return {
        "highest_ugft2": peak * UG_FT2,
        "levels": ground_levels(lat, lon, dep),
        "soil_added_mgkg": soil,
        "soil_added_mgkg_all_airborne": soil / LOW_CASE,
    }


def ground_levels(lat: np.ndarray, lon: np.ndarray, dep: np.ndarray) -> dict[str, Any]:
    """Return the area and the reach of each ground level in a field of lead on the ground.

    ``miles_out`` is the farthest cell at the level. A few stray far cells can set it, so
    ``miles_999`` gives the distance within which 99.9% of the level's area lies.
    """
    # each cell's area in square kilometers, and its distance from the modeled source
    km2 = (
        abs(lat[1] - lat[0])
        * abs(lon[1] - lon[0])
        * lib.KM_PER_DEG**2
        * np.cos(np.radians(lat))[:, None]
    )
    miles = np.array([[lib.dist_brg(la, lo)[0] for lo in lon] for la in lat])
    levels = {}
    for level in GROUND_LEVELS:
        at = dep * UG_FT2 >= level
        order = np.argsort(miles[at])
        share = np.cumsum(np.broadcast_to(km2, at.shape)[at][order])
        levels[f"{level:g}"] = {
            "square_miles": float(np.sum(np.where(at, km2, 0.0))) / lib.KM_PER_MI**2,
            "miles_out": float(np.max(miles[at])) if at.any() else 0.0,
            "miles_999": float(miles[at][order][np.searchsorted(share, 0.999 * share[-1])])
            if at.any()
            else 0.0,
        }
    return levels


def north_edge(grid: lib.Grid, miles: float, level: float) -> float | None:
    """Return the highest bearing from the source at which a field reaches a level."""
    glon, glat, air = grid
    brg = np.arange(150.0, 300.0, 0.25)
    d = miles * lib.KM_PER_MI
    lat = lib.LAT0 + d * np.cos(np.radians(brg)) / lib.KM_PER_DEG
    lon = lib.LON0 + d * np.sin(np.radians(brg)) / (
        lib.KM_PER_DEG * math.cos(math.radians(lib.LAT0))
    )
    rows = (lat - glat[0]) / (glat[1] - glat[0])
    cols = (lon - glon[0]) / (glon[1] - glon[0])
    at = brg[map_coordinates(air, [rows, cols], order=1, cval=0.0) >= level]
    return float(at.max()) if len(at) else None


def cells_around(grid: lib.Grid, lat: float, lon: float) -> list[float]:
    """Return the lowest and highest value in the 3 x 3 cells around a point, µg/m³."""
    glon, glat, air = grid
    j = round((lat - glat[0]) / (glat[1] - glat[0]))
    i = round((lon - glon[0]) / (glon[1] - glon[0]))
    if not (1 <= j < air.shape[0] - 1 and 1 <= i < air.shape[1] - 1):
        msg = "the point is at the edge of the saved field: no 3 x 3 cells around it"
        raise ValueError(msg)
    near = air[j - 1 : j + 2, i - 1 : i + 2] * UG
    return [float(np.min(near)), float(np.max(near))]


def low_top(grids: dict[str, lib.Grid], site_list: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return the brief's measures with the cloud top at 61 m, beside the published runs.

    The 61 m fields are in ``data/low_top_fields.npz`` and the 115 m ones in
    ``data/top115_fields.npz``. The fields at the ground can't show how HYSPLIT's releases
    spread by height over time. The function reads this from ``data/low_top.json`` and
    ``data/top115.json``, which the full analysis's ``low_top.py`` and ``top115.py`` wrote.
    """
    low = lib.load_low_top()
    mid = lib.load_top115()
    saved = json.loads((HERE / "data" / "low_top.json").read_text())
    saved115 = json.loads((HERE / "data" / "top115.json").read_text())
    by_height = saved["hysplit_by_height"] | saved115["hysplit_by_height"]
    kblt1 = json.loads((HERE / "data" / "turbulence_by_height.json").read_text())
    as01 = site_list[XACT[0]]
    runs: dict[str, Any] = {}
    forecast = lib.load_hysplit_forecast()
    for run in LOW_TOP_RUNS:
        runs[run] = {}
        by_top = {"251": grids.get(run), "115": mid.get(run), "61": low.get(run)}
        if run == "hysplit_forecast":
            by_top = {top: forecast.get(top) for top in TOPS_M}
        for top, g in by_top.items():
            if g is None:
                continue
            runs[run][top] = {
                "path": {str(m): ring_peak(g, m) for m in RINGS_MI},
                "air_ugm3": {k: nearest(g, s["lat"], s["lon"]) * UG for k, s in site_list.items()},
                "highest_air_ugm3": float(np.max(g[2])) * UG,
                "as01_cells_around_ugm3": cells_around(g, as01["lat"], as01["lon"]),
                "north_edge_at_as01": north_edge(g, as01["miles"], lib.ARMY_AIR),
            }
    # HYSPLIT's lead on the ground with the lower top, measured as in ground()
    lon, lat, dep = low["hysplit_dep"]
    return {
        "tops_m": TOPS_M,
        "runs": runs,
        "hysplit_ground_61": {
            "highest_ugft2": float(np.max(dep)) * UG_FT2,
            "levels": ground_levels(lat, lon, dep),
        },
        "hysplit_by_height": {top: by_height[top] for top in TOPS_M},
        "kblt1_by_height": kblt1["hysplit_by_height"],
        "start": saved["start"],
    }


#: The wider analysis's saved results (the folder beside this one), made by its scripts.
WIDER = HERE.parent / "data"
SHARES = {"7%": LOW_CASE, "1%": 0.01}
COVERAGE_RUNS = {
    "forecast": "tracker forecast",
    "analysis": "tracker analysis",
    "hysplit": "hysplit analysis",
}


def spread_deg(directions: list[float]) -> float:
    """Return the smallest arc, in degrees, that holds every direction."""
    d = sorted(x % 360 for x in directions)
    gaps = [b - a for a, b in zip(d, [*d[1:], d[0] + 360], strict=True)]
    return 360 - max(gaps)


def wider_checks() -> dict[str, Any]:
    """Return the figures the brief quotes from the wider analysis, from its saved results.

    ``../data/monitor_coverage.json`` (``../scripts/monitor_coverage.py``): each run's cloud
    turned about the source in 1° steps and moved half a kilometer in 24 directions, and a
    HYSPLIT run released above the modeled top. ``../data/station_vs_hrrr.json`` and
    ``../data/forecast_vs_analysis.json``: surface winds at stations and at the plant.
    """
    cov = json.loads((WIDER / "monitor_coverage.json").read_text())["runs"]
    line = lib.ARMY_AIR * UG
    windows: dict[str, Any] = {}
    shift: dict[str, Any] = {}
    for run, key in COVERAGE_RUNS.items():
        windows[run] = {}
        for label, share in SHARES.items():
            seen = [
                x["cloud_bearing"]
                for x in cov[key]["sweep"]
                if x["air_100pct_ugm3"] * share >= line
            ]
            windows[run][label] = {"from": min(seen), "to": max(seen), "arc": max(seen) - min(seen)}
        half_km = next(x for x in cov[key]["source_shift"] if x["shift_km"] == 0.5)
        caught = half_km["directions_caught"]
        shift[run] = {
            "directions": half_km["directions"],
            "caught": {"7%": caught[f"{LOW_CASE:g}"], "1%": caught["0.01"]},
        }
    stations = json.loads((WIDER / "station_vs_hrrr.json").read_text())
    plant = json.loads((WIDER / "forecast_vs_analysis.json").read_text())
    winds: dict[str, Any] = {}
    for hour in ("15", "16"):
        near = [x for x in stations["stations"] if x["miles"] <= 16 and str(x["hour_utc"]) == hour]
        at_10m = next(x for x in plant[hour] if x["level"] == "10 m")
        winds[hour] = {
            "stations": {x["station"]: x["obs_dir"] for x in near},
            "mean": stations["summary"][f"{hour} UTC, within 16 miles"]["observed_vector_mean_dir"],
            "spread": spread_deg([x["obs_dir"] for x in near]),
            "forecast": at_10m["forecast"]["from"],
            "analysis": at_10m["analysis"]["from"],
        }
    return {
        "windows": windows,
        "source_shift_half_km": shift,
        "first_hour_bearing": {
            "hysplit": cov["hysplit analysis"]["cloud_bearing_hour1"],
            "hysplit_lofted": cov["hysplit lofted"]["cloud_bearing_hour1"],
        },
        "winds_within_16_miles": winds,
    }


def video_height() -> dict[str, Any]:
    """Measure the visible cloud's height in one news clip, from ``data/cloud_height_video.json``.

    The function takes the two clouds' feet to be over the two magazines. Thus the
    magazines' spacing over the feet's spacing in pixels is the most that a pixel can span.
    A pixel spans less if the camera looked along the line between them. Heights are in
    meters above the feet.
    """
    read = json.loads((HERE / "data" / "cloud_height_video.json").read_text())
    (lat_a, lon_a), (lat_b, lon_b) = lib.source_coordinates()
    north = (lat_a - lat_b) * lib.KM_PER_DEG
    east = (lon_a - lon_b) * lib.KM_PER_DEG * math.cos(math.radians(lib.LAT0))
    spacing_m = math.hypot(east, north) * 1000
    first = read["frames"][0]["clouds"]
    feet_px = abs(first[0]["foot_x"] - first[1]["foot_x"])
    scale = spacing_m / feet_px
    frames = []
    for frame in read["frames"]:
        tops = {c["name"]: (c["foot_y"] - c["top_y"]) * scale for c in frame["clouds"]}
        entry: dict[str, Any] = {
            "seconds_after_blast": frame["clip_s"] - read["blast_first_visible_s"],
            "top_m": tops,
            "width_m": {c["name"]: (c["right_x"] - c["left_x"]) * scale for c in frame["clouds"]},
        }
        if streak := frame.get("debris_streak"):
            entry["debris_streak_m"] = (streak["foot_y"] - streak["top_y"]) * scale
        frames.append(entry)
    early, late = frames[0], frames[-1]
    highest = max(late["top_m"].values())
    rise = (highest - max(early["top_m"].values())) / (
        late["seconds_after_blast"] - early["seconds_after_blast"]
    )
    return {
        "magazine_spacing_m": spacing_m,
        "feet_spacing_px": feet_px,
        "m_per_px_at_most": scale,
        "read_to_m": read["read_to_px"] * scale,
        "frames": frames,
        "rise_m_per_s": rise,
        "share_of_model_top": highest / TOPS_M["251"],
        "seconds_more_to_model_top": (TOPS_M["251"] - highest) / rise,
    }


#: Tops of the tracker runs whose every step was saved, and the labels of the width runs
STEP_TOPS = ("251", "115", "61")
WIDTH_CASES = ("251", "251, video width", "115", "115, video width")
WIDTH_RUN_M = 35.0  # the starting spread (sigma) run in place of the tracker's own


def short_peaks() -> dict[str, Any]:
    """Return the tracker's short averages at the continuous monitors, by run and top.

    The values come from ``../data/short_peaks.json`` (``../scripts/short_peaks.py``), in
    µg/m³. They are the highest hourly mean and the highest 15- and 5-minute means. They
    also give when the modeled air first passes the maker's 5-minute limit (minutes after
    the blast), and for how many minutes it is above that limit.
    """
    saved = json.loads((WIDER / "short_peaks.json").read_text())
    runs: dict[str, Any] = {}
    ratios = []
    for run in ("forecast", "analysis"):
        runs[run] = {}
        for top in STEP_TOPS:
            runs[run][top] = {}
            for name in XACT:
                v = saved["runs"][run][top][name]
                hourly, five = v["clock_hour_max_ugm3"], v["running_max_ugm3"]["5"]
                runs[run][top][name] = {
                    "hourly": hourly,
                    "min15": v["running_max_ugm3"]["15"],
                    "min5": five,
                    "first_over_min": v["first_over_min_after_blast"],
                    "minutes_over": v["minutes_over_5min_limit"],
                }
                if hourly >= lib.ARMY_AIR * UG:  # where the hourly map has the site in the cloud
                    ratios.append(five / hourly)
    return {
        "step_s": saved["step_s"],
        "runs": runs,
        "five_min_over_hourly": [min(ratios), max(ratios)],
    }


def start_width() -> dict[str, Any]:
    """Return the tracker's runs with its own starting width and with the video's.

    From ``../data/start_width.json`` (``../scripts/start_width.py``).
    """
    saved = json.loads((WIDER / "start_width.json").read_text())
    runs: dict[str, Any] = {}
    change = []
    for run in ("forecast", "analysis"):
        runs[run] = {}
        for case in WIDTH_CASES:
            m = saved["runs"][run][case]
            runs[run][case] = {
                "sigma_m": saved["start"][run][case]["sigma_y_m"],
                "path_5": m["path"]["5"],
                "air_ugm3": {k: m["air_ugm3"][k] for k in LOW_TOP_SITES},
                "between_cells_ugm3": {k: m["air_between_cells_ugm3"][k] for k in LOW_TOP_SITES},
                "highest_air_ugm3": m["highest_air_ugm3"],
            }
        for own, video in (WIDTH_CASES[:2], WIDTH_CASES[2:]):
            a, b = (runs[run][c]["between_cells_ugm3"] for c in (own, video))
            change += [b[k] / a[k] - 1 for k in LOW_TOP_SITES if a[k] >= lib.ARMY_AIR * UG]
    return {"runs": runs, "between_cells_change": [min(change), max(change)]}


#: The sensitivity runs of the published case: table name, then (model, run, row label).
#: "published" is the brief's own field for that model.
SENS_TABLES: dict[str, list[tuple[str, str, str]]] = {
    "sens_height": [
        ("hysplit", "published", "HYSPLIT, published: even from 10 to 251 m"),
        ("hysplit", "top_heavy", "HYSPLIT, upper half only: 125 to 251 m"),
        ("hysplit", "bottom_heavy", "HYSPLIT, lower half only: 10 to 125 m"),
    ],
    "sens_source": [
        (model, run, f"{label}, {where}")
        for model, label in (
            ("hysplit", "HYSPLIT"),
            ("analysis", "Tracker, analyzed weather"),
            ("forecast", "Tracker, forecast"),
        )
        for run, where in (
            ("published", "published"),
            ("north", "300 m north"),
            ("south", "300 m south"),
            ("east", "300 m east"),
            ("west", "300 m west"),
        )
    ],
    "sens_time": [
        ("hysplit", "published", "HYSPLIT, published: 9:00, at once"),
        ("hysplit", "t0850", "HYSPLIT, blast at 8:50"),
        ("hysplit", "t0910", "HYSPLIT, blast at 9:10"),
        ("hysplit", "split", "HYSPLIT, half at 9:00, half over 30 minutes from 10 to 61 m"),
        ("analysis", "published", "Tracker, analyzed weather, published"),
        ("analysis", "t0910", "Tracker, analyzed weather, blast at 9:10"),
        ("forecast", "published", "Tracker, forecast, published"),
        ("forecast", "t0850", "Tracker, forecast, blast at 8:50"),
        ("forecast", "t0910", "Tracker, forecast, blast at 9:10"),
    ],
    "sens_mixing": [
        ("hysplit", "published", "Published: KBLT 2 (Kantha-Clayson), KMIXD 0, KMIX0 150"),
        ("hysplit", "kblt1", "KBLT 1: Beljaars-Holtslag turbulence"),
        ("hysplit", "kblt3", "KBLT 3: turbulence from the weather file's TKE"),
        ("hysplit", "kblt5", "KBLT 5: Hanna turbulence"),
        ("hysplit", "kmixd1", "KMIXD 1: mixing depth from the temperature profile"),
        ("hysplit", "kmixd2", "KMIXD 2: mixing depth from the TKE profile"),
        ("hysplit", "kmixd3", "KMIXD 3: mixing depth from a modified Richardson number"),
        ("hysplit", "kmix0_50", "KMIX0 50: least mixing depth 50 m"),
        ("hysplit", "kmix0_250", "KMIX0 250: least mixing depth 250 m"),
    ],
}
FRAME_MIN = 10  # minutes in each frame of the fields saved for maps
#: Every HYSPLIT run on archived weather that is saved with 5-minute fields, for Table 13
RANK_LABELS = {
    "251": "Published (top 251 m)",
    "115": "Top at 115 m",
    "61": "Top at 61 m",
    "top_heavy": "Lead in the upper half, 125 to 251 m",
    "bottom_heavy": "Lead in the lower half, 10 to 125 m",
    "north": "Sources 300 m north",
    "south": "Sources 300 m south",
    "east": "Sources 300 m east",
    "west": "Sources 300 m west",
    "t0850": "Blast at 8:50",
    "t0910": "Blast at 9:10",
    "split": "Half at 9:00, half over 30 minutes from 10 to 61 m",
    "slow61": "All of the lead over 30 minutes from 10 to 61 m",
    "kblt1": "KBLT 1",
    "kblt3": "KBLT 3",
    "kblt5": "KBLT 5",
    "kmixd1": "KMIXD 1",
    "kmixd2": "KMIXD 2",
    "kmixd3": "KMIXD 3",
    "kmix0_50": "KMIX0 50",
    "kmix0_250": "KMIX0 250",
    "kblt1_top115": "KBLT 1 with the top at 115 m",
    "kblt3_top115": "KBLT 3 with the top at 115 m",
}


def around(grid: lib.Grid, lat: float, lon: float) -> list[float]:
    """Return the lowest and highest of the 3 x 3 cells around a point, µg/m³.

    Cells outside the saved field count as 0: the fields are cut to where a run puts lead.
    """
    glon, glat, air = grid
    j = round((lat - glat[0]) / (glat[1] - glat[0]))
    i = round((lon - glon[0]) / (glon[1] - glon[0]))
    padded = np.pad(air, 2)
    if not (-1 <= j <= air.shape[0] and -1 <= i <= air.shape[1]):
        return [0.0, 0.0]
    near = padded[j + 1 : j + 4, i + 1 : i + 4] * UG
    return [float(np.min(near)), float(np.max(near))]


def measure(grid: lib.Grid, site_list: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return one field's path, north edge at AS01's distance, and value at each site.

    Each site has the value in its nearest cell and the lowest and highest of the 3 x 3
    cells around it, µg/m³.
    """
    as01 = site_list[XACT[0]]
    return {
        "path": {str(m): ring_peak(grid, m) for m in RINGS_MI},
        "north_edge_at_as01": north_edge(grid, as01["miles"], lib.ARMY_AIR),
        "air_ugm3": {k: nearest(grid, s["lat"], s["lon"]) * UG for k, s in site_list.items()},
        "around_ugm3": {k: around(grid, s["lat"], s["lon"]) for k, s in site_list.items()},
    }


def five_minute(five: dict[str, Any], site_list: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return HYSPLIT's short means at the continuous monitors, and when its cloud arrives.

    The values come from the files saved for maps. For each monitor, they are:

    - the highest hourly, 15-minute and 5-minute means in the cell nearest the monitor;
    - the range of the 5-minute mean over the 3 x 3 cells around it;
    - from the 10-minute frames, when the air is first above the maker's 5-minute limit
      (the start of that frame, minutes after the blast) and for how long.

    HYSPLIT's spans are fixed ones counted from the blast.
    """
    limit = XACT_LIMIT[5]
    out: dict[str, Any] = {}
    for top, z in five.items():
        lon, lat = z["lon"], z["lat"]
        out[top] = {}
        for name in XACT:
            s = site_list[name]
            j = round((s["lat"] - lat[0]) / (lat[1] - lat[0]))
            i = round((s["lon"] - lon[0]) / (lon[1] - lon[0]))
            frames = z["air_10min_ugm3"][:, j, i].astype(float)
            over = [FRAME_MIN * k for k, v in enumerate(frames) if v >= limit]
            out[top][name] = {
                "hourly": float(z["air_hourly"][:, j, i].max()) * UG,
                "min15": float(z["air_15min_max"][j, i]) * UG,
                "min5": float(z["air_5min_max"][j, i]) * UG,
                "min5_around": around((lon, lat, z["air_5min_max"]), s["lat"], s["lon"]),
                "first_over_min": over[0] if over else None,
                "minutes_over": FRAME_MIN * len(over),
            }
    return out


def ranking(short: dict[str, lib.Grid], site_list: dict[str, dict[str, Any]]) -> list[Any]:
    """Return HYSPLIT's runs ordered by their highest 5-minute mean at any continuous monitor.

    For each run, it gives the highest 5-minute mean in the cell nearest each monitor,
    µg/m³, and the highest of those. It also gives the highest in any of the 3 x 3 cells
    around any monitor. The function orders ties by that last figure.
    """
    rows = []
    for run, grid in short.items():
        at = {k: nearest(grid, site_list[k]["lat"], site_list[k]["lon"]) * UG for k in XACT}
        near = max(around(grid, site_list[k]["lat"], site_list[k]["lon"])[1] for k in XACT)
        rows.append({"run": run, "min5": at, "worst": max(at.values()), "worst_around": near})
    return sorted(rows, key=lambda r: (r["worst"], r["worst_around"], r["run"]))


def sensitivity(grids: dict[str, lib.Grid], site_list: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return the brief's measures of every sensitivity run, beside the published runs."""
    saved = lib.load_sensitivity()
    out: dict[str, Any] = {}
    for model in RUNS:
        out[model] = {"published": measure(grids[model], site_list)}
        out[model] |= {run: measure(g, site_list) for run, g in saved[model].items()}
    out["five_minute"] = five_minute(saved["five"], site_list)
    out["ranking"] = ranking(saved["short"], site_list)
    # what the HYSPLIT runs of the tables span, the published run left out
    names = {run for rows in SENS_TABLES.values() for model, run, _ in rows if model == "hysplit"}
    runs = {n: out["hysplit"][n] for n in sorted(names - {"published"})}
    line = lib.ARMY_AIR * UG
    out["hysplit_span"] = {
        "runs": len(runs),
        "as01_ugm3": [f(r["air_ugm3"]["AS01"] for r in runs.values()) for f in (min, max)],
        "north_edge": [f(r["north_edge_at_as01"] for r in runs.values()) for f in (min, max)],
        "as01_inside": sorted(n for n, r in runs.items() if r["air_ugm3"]["AS01"] >= line),
        "as01_outside": sorted(n for n, r in runs.items() if r["air_ugm3"]["AS01"] < line),
        "as06_least": min(r["air_ugm3"]["AS06"] for r in runs.values()),
        "as12_least": min(r["air_ugm3"]["AS12"] for r in runs.values()),
        "far_monitors_most": max(r["air_ugm3"][s] for r in runs.values() for s in XACT[2:]),
    }
    forecast = [r["air_ugm3"]["AS01"] for r in out["forecast"].values()]
    out["tracker_forecast_as01"] = [min(forecast), max(forecast)]
    return out


def fine_grid() -> dict[str, Any]:
    """Return the tracker's runs on its own map cells and on cells four times finer.

    The values come from ``../data/fine_grid.json`` (``../scripts/fine_grid.py``). For
    each run, they are the cell size, the nearest monitor's value and the range of the
    3 x 3 cells around it. They also include the cloud's north edge at that monitor's
    distance, the path at 5 miles and the highest value anywhere.
    """
    saved = json.loads((WIDER / "fine_grid.json").read_text())
    name = XACT[0]
    runs: dict[str, Any] = {}
    for run in ("forecast", "analysis"):
        runs[run] = {}
        for top in STEP_TOPS:
            runs[run][top] = {}
            for grid in ("own_grid", "fine_grid"):
                m = saved["runs"][run][top][grid]
                runs[run][top][grid] = {
                    "cell_km": m["cell_km"],
                    "as01_ugm3": m["air_ugm3"][name],
                    "as01_cells_around_ugm3": m["cells_around_ugm3"][name],
                    "north_edge_at_as01": m["as01"]["edges_at_army_line"][1],
                    "path_5": m["path"]["5"],
                    "highest_air_ugm3": m["highest_air_ugm3"],
                    "air_ugm3": {k: m["air_ugm3"][k] for k in LOW_TOP_SITES},
                }
    return {"runs": runs}


#: Table 19's runs, all the tracker's on its fine cells, 7% case: the weather and the top
OTHER_RUNS = {
    "rap_251": "RAP analysis, top 251 m",
    "era5_251": "ERA5 reanalysis, top 251 m",
    "an_502": "HRRR analysis, top 502 m",
    "airports_hrrr_251": "HRRR analysis turned to three airports",
    "airports_rap_251": "RAP analysis turned to three airports",
    "airports_era5_251": "ERA5 reanalysis turned to three airports",
    "five_hrrr_251": "HRRR analysis turned to five stations",
    "five_rap_251": "RAP analysis turned to five stations",
    "five_era5_251": "ERA5 reanalysis turned to five stations",
}
OTHER_HOURS = ("15", "16")  # 9 and 10 a.m. CST, as UTC hours


def other_weather(site_list: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return the tracker on other weather of the day and with a higher top.

    The other weather is two other analyses, and the three analyses turned to the winds of
    stations near the plant (``../scripts/turn_weather.py``). ``../data/other_weather.json``
    (``../scripts/other_weather.py``) gives each run's short means at the continuous
    monitors, and the 10 m wind at the plant in each weather file.
    ``data/other_weather_fields.npz`` gives each run's highest hourly mean at the ground,
    which :func:`measure` reads as it reads the published fields.
    """
    saved = json.loads((WIDER / "other_weather.json").read_text())
    z = np.load(HERE / "data" / "other_weather_fields.npz")
    limit = XACT_LIMIT[5]
    runs: dict[str, Any] = {}
    for run in OTHER_RUNS:
        about = saved["runs"][run]
        grid = (z[f"{run}_lon"], z[f"{run}_lat"], z[f"{run}_air"])
        runs[run] = {
            "weather": about["weather"],
            "turned_to": about.get("turned_to"),
            "top_m": about["top_m"],
        }
        runs[run] |= measure(grid, site_list)
        runs[run]["min5"] = {}
        for name in XACT:
            v = about["sites"][name]
            runs[run]["min5"][name] = {
                "ugm3": v["running_max_ugm3"]["5"],
                "around_ugm3": v["five_min_around_ugm3"],
                "over_limit": v["running_max_ugm3"]["5"] / limit,
                "first_over_min": v["first_over_min_after_blast"],
                "minutes_over": v["minutes_over_5min_limit"],
            }
    winds = {
        wx: {h: saved["wind_at_plant"][wx][h]["from"] for h in OTHER_HOURS}
        for wx in saved["wind_at_plant"]
    }
    return {"step_s": saved["step_s"], "runs": runs, "wind_at_plant": winds}


# The University of Iowa team's sites (data/iowa_team_sites.json), against the saved fields
# of lead on the ground eight hours after the blast, 7% case (the fields' README).
IOWA_RUNS = {
    "an_251": "Tracker, analyzed weather",
    "hy_an_251": "HYSPLIT, archived weather",
    "hy_an_kblt1_top115": "HYSPLIT, KBLT 1 and top 115 m",
    "hy_fc_251": "HYSPLIT, forecast weather",
}
IOWA_RERUNS = ("an_251", "hy_an_251")  # the two reruns on analyzed weather of Tables 1 and 2

# HYSPLIT's runs again with its own settling and deposition ("HYSPLIT with its own
# deposition scheme"): the files in ../hysplit-resistance/, beside the published ones.
RESISTANCE = HERE.parent / "hysplit-resistance"
RESISTANCE_FIELDS = RESISTANCE / "data" / "fields"
#: Table A's HYSPLIT field from the run in this mode (``ground_fields.py --hysplit``)
RESISTANCE_GROUND = RESISTANCE / "monitor-placement-brief" / "data" / "ground_fields.npz"
#: The HYSPLIT runs of Tables 17 and 18, by saved file.
MODE_RUNS = {
    "hy_an_251": "Archived weather, top 251 m (the map's run)",
    "hy_an_115": "Archived weather, top 115 m",
    "hy_an_61": "Archived weather, top 61 m",
    "hy_fc_251": "Forecast weather, top 251 m",
}
#: How each set of runs settles and deposits the lead (``tools/hysplit_control.py``).
MODES = {"fixed": "Fixed speeds, as published", "resistance": "HYSPLIT's own scheme"}
MODE_SITES = ("AS01", "AS06", "AS12")


def team_point(d: dict[str, Any], name: str) -> tuple[float, float]:
    """Return the latitude and longitude of one of the Iowa team's sites, from its map."""
    (bx, by), per_mile = d["blast_px"], d["px_per_10_miles"] / 10
    s = d["sites"][name]
    east = (s["px"][0] - bx) / per_mile * lib.KM_PER_MI
    south = (s["px"][1] - by) / per_mile * lib.KM_PER_MI
    lon_km = lib.KM_PER_DEG * math.cos(math.radians(lib.LAT0))
    return lib.LAT0 - south / lib.KM_PER_DEG, lib.LON0 + east / lon_km


def km_from(f: dict[str, np.ndarray], lat: float, lon: float) -> np.ndarray:
    """Return the distance in km from a point to each cell of a saved field."""
    lon_km = lib.KM_PER_DEG * math.cos(math.radians(lib.LAT0))
    la, lo = np.meshgrid(f["lat"], f["lon"], indexing="ij")
    km: np.ndarray = np.hypot((la - lat) * lib.KM_PER_DEG, (lo - lon) * lon_km)
    return km


def iowa_team() -> dict[str, Any]:
    """Return what each run puts on the ground at the University of Iowa team's sites.

    The function places the sites from the team's map, which is approximate by its own
    account. Thus each value comes with the lowest and highest within ``uncertain_km`` of the
    point.
    """
    d = json.loads((HERE / "data" / "iowa_team_sites.json").read_text())
    fields = {run: lib.open_fields(run) for run in IOWA_RUNS}
    out: dict[str, Any] = {k: v for k, v in d.items() if k != "sites"}
    out["sites"] = {}
    for name, s in d["sites"].items():
        lat, lon = team_point(d, name)
        miles, bearing = lib.dist_brg(lat, lon)
        ground = {}
        for run, f in fields.items():
            km = km_from(f, lat, lon)
            near = f["ground"][km <= d["uncertain_km"]].astype(float) * UG_FT2
            here = float(f["ground"][np.unravel_index(np.argmin(km), km.shape)]) * UG_FT2
            wide = f["ground"][km <= 2 * d["uncertain_km"]].astype(float) * UG_FT2
            ground[run] = {
                "at": here,
                "lowest": float(near.min()),
                "highest": float(near.max()),
                "lowest_twice_as_far": float(wide.min()),
            }
        # the highest 5-minute mean lead in air at the point, in the two reruns
        air = {}
        for run in IOWA_RERUNS:
            f = fields[run]
            j = (np.argmin(np.abs(f["lat"] - lat)), np.argmin(np.abs(f["lon"] - lon)))
            air[run] = float(f["air_5min_max"][j]) * UG
        out["sites"][name] = {
            **{k: v for k, v in s.items() if k != "px"},
            "miles": miles,
            "bearing": bearing,
            "ground_ugft2": ground,
            "air_5min_peak_ugm3": air,
        }
    # the plate site where HYSPLIT's rerun puts the most lead (chosen by amount, not by
    # bearing), and how far under the reruns its wipe was
    plates = {k: v for k, v in out["sites"].items() if v["plates"]}
    in_path = max(plates, key=lambda k: plates[k]["ground_ugft2"]["hy_an_251"]["at"])
    there = plates[in_path]["ground_ugft2"]
    low = min(there[r]["at"] for r in IOWA_RERUNS)
    limit = d["wipe_limit_ugft2"]
    out["in_path"] = {
        "site": in_path,
        "reruns_over_wipe_limit": low / limit,
        "reruns_lowest_nearby_over_wipe_limit": min(there[r]["lowest"] for r in IOWA_RERUNS)
        / limit,
        "reruns_lowest_twice_as_far_over_wipe_limit": {
            r: there[r]["lowest_twice_as_far"] / limit for r in IOWA_RERUNS
        },
        "share_airborne_if_at_wipe_limit": LOW_CASE * limit / low,
    }
    # how long each dish was out, from the team's own amount and daily rate
    for s in plates.values():
        s["dish_hours"] = 24 * s["dish_ugft2"] / s["dish_ugft2_day"]
    return out


def deposit_measures(f: dict[str, np.ndarray], plate: tuple[float, float]) -> dict[str, Any]:
    """Return a saved run's lead on the ground: in all, at a point, and by level."""
    lat, lon, dep = f["lat"], f["lon"], f["ground"].astype(float)
    km2 = (
        abs(lat[1] - lat[0])
        * abs(lon[1] - lon[0])
        * lib.KM_PER_DEG**2
        * np.cos(np.radians(lat))[:, None]
    )
    km = km_from(f, *plate)
    # ground_levels() on the rows and columns with any cell at the lowest level or more
    rows, cols = np.nonzero(dep * UG_FT2 >= min(GROUND_LEVELS))
    r = slice(int(np.min(rows)), int(np.max(rows)) + 1)
    c = slice(int(np.min(cols)), int(np.max(cols)) + 1)
    return {
        "deposited_kg": float(np.sum(dep * km2)) * 1e6,
        "plate_ugft2": float(dep[np.unravel_index(np.argmin(km), km.shape)]) * UG_FT2,
        "levels": ground_levels(lat[r], lon[c], dep[r, c]),
    }


def hysplit_modes(
    site_list: dict[str, dict[str, Any]], path: dict[str, dict[str, Any]], team: dict[str, Any]
) -> dict[str, Any]:
    """Return HYSPLIT's measures with the published fixed speeds and with its own scheme.

    In the published runs, each particle size settles and deposits at a fixed speed: the
    tracker's deposition speed for that size at its 5 m/s reference wind. In the other
    runs, HYSPLIT works out each size's settling speed from its diameter, density and
    shape. It deposits the lead by its resistance scheme for particles (NOAA ARL 2025,
    S314). These runs are in ``../hysplit-resistance/``, and nothing else in them changed.
    Both sets are for the 7% case. For the map's run, ``dose_ratio`` is the dose at each
    site of Table 15 (``path``) in HYSPLIT's own scheme over the dose with fixed speeds.

    References
    ----------
    NOAA ARL (2025), HYSPLIT User's Guide, version 5.4, S314.
    """
    d = json.loads((HERE / "data" / "iowa_team_sites.json").read_text())
    plate = team["in_path"]["site"]
    as01 = site_list[XACT[0]]
    released = json.loads((WIDER / "compare.json").read_text())["runs"]["hysplit analysis 7%"]
    out: dict[str, Any] = {
        "released_kg": released["released_lb"] * KG_PER_LB,
        "plate_site": plate,
        "runs": {},
    }
    # Table A's HYSPLIT column with the run in this mode, on the same 0.006° cells
    with np.load(RESISTANCE_GROUND) as z:
        out["table_a_resistance"] = ground_run(z, "hysplit")
    for run in MODE_RUNS:
        out["runs"][run] = {}
        for mode, folder in (("fixed", lib.FIELDS), ("resistance", RESISTANCE_FIELDS)):
            f = lib.open_fields(run, folder)
            air = (f["lon"], f["lat"], f["air_hourly"].astype(float).max(axis=0))
            five = (f["lon"], f["lat"], f["air_5min_max"].astype(float))
            out["runs"][run][mode] = {
                "path": {str(m): ring_peak(air, m) for m in (5, 10)},
                "north_edge_at_as01": north_edge(air, as01["miles"], lib.ARMY_AIR),
                "air_ugm3": {
                    s: nearest(air, site_list[s]["lat"], site_list[s]["lon"]) * UG
                    for s in MODE_SITES
                },
                "as01_5min_ugm3": nearest(five, as01["lat"], as01["lon"]) * UG,
                "filter_dose_ugm3_h": {
                    s: cell_dose(f, site_list[s]["lat"], site_list[s]["lon"])
                    for s in MODE_SITES[1:]
                },
                **deposit_measures(f, team_point(d, plate)),
            }
    fixed, own = lib.open_fields("hy_an_251"), lib.open_fields("hy_an_251", RESISTANCE_FIELDS)
    out["dose_ratio"] = {}
    for name, s in path.items():
        was = cell_dose(fixed, s["lat"], s["lon"])
        out["dose_ratio"][name] = cell_dose(own, s["lat"], s["lon"]) / was if was > 0 else None
    return out


def degrees(x: float | None) -> str:
    """Return a bearing to the nearest half degree, or that the field is below the line."""
    return f"{round(2 * x) / 2:g}°" if x is not None else "below 0.18"


def modes_tables(m: dict[str, Any], as01_bearing: float) -> dict[str, str]:
    """Tables 17 and 18: HYSPLIT's runs with the published fixed speeds and its own scheme."""
    air = [
        (
            "| HYSPLIT run | Deposition | Path at 5 and 10 mi | North edge of the 0.18 line at "
            f"AS01's distance (AS01 is at {as01_bearing:.0f}°) | AS01, hourly | AS01, 5-minute "
            "| AS06, hourly | AS12, hourly |"
        ),
        "|---|---|---|---|---|---|---|---|",
    ]
    level = " | ".join(f"{v:g} µg/ft² or more" for v in GROUND_LEVELS)
    ground = [
        (
            "| HYSPLIT run | Deposition | Lead on the ground | Share of the lead released to "
            f"the air | {level} | At plate site {m['plate_site']} |"
        ),
        "|---|---|---|---|---|---|---|",
    ]
    for run, label in MODE_RUNS.items():
        for mode, how in MODES.items():
            r = m["runs"][run][mode]
            cells = [
                ", ".join(degrees(r["path"][k]) for k in ("5", "10")),
                degrees(r["north_edge_at_as01"]),
                num(r["air_ugm3"]["AS01"]),
                num(r["as01_5min_ugm3"]),
                *(num(r["air_ugm3"][s]) for s in MODE_SITES[1:]),
            ]
            air.append(f"| {label} | {how} | " + " | ".join(cells) + " |")
            lv = [r["levels"][f"{v:g}"] for v in GROUND_LEVELS]
            reach = " | ".join(
                f"out to {x['miles_out']:.0f} mi, {x['square_miles']:.0f} sq mi" for x in lv
            )
            ground.append(
                f"| {label} | {how} | {r['deposited_kg']:.0f} kg | "
                f"{100 * r['deposited_kg'] / m['released_kg']:.0f}% | {reach} | "
                f"{r['plate_ugft2']:.1f} µg/ft² |"
            )
    return {"modes_air": "\n".join(air), "modes_ground": "\n".join(ground)}


def two(x: float) -> str:
    """Format a value to two significant figures, as num(), without "10.0" for 9.96."""
    return num(float(f"{x:.2g}"))


def iowa_team_table(got: dict[str, Any]) -> str:
    """Table 16: the Iowa team's plate sites, what the runs put there and what was found."""
    rows = [
        "| Team's site | About | "
        + " | ".join(IOWA_RUNS.values())
        + " | Measured: wipe after the blast | Measured: dish |",
        "|---" * (len(IOWA_RUNS) + 4) + "|",
    ]
    order = sorted(
        (k for k, v in got["sites"].items() if v["plates"]),
        key=lambda k: got["sites"][k]["miles"],
    )
    for name in order:
        s = got["sites"][name]
        cells = [
            f"{two(g['at'])} ({two(g['lowest'])} to {two(g['highest'])})"
            for g in (s["ground_ugft2"][r] for r in IOWA_RUNS)
        ]
        flag = " (approximate)" if s["dish_flag"] else ""
        dish = f"{s['dish_ugft2']:.3f}" if s["dish_ugft2"] >= 0.01 else f"{s['dish_ugft2']:g}"
        rows.append(
            f"| {name} | {s['miles']:.1f} mi at {s['bearing']:.0f}° | "
            + " | ".join(cells)
            + f" | {s['wipe_after']} | {dish}{flag} |"
        )
    return "\n".join(rows)


def numbers(grids: dict[str, lib.Grid]) -> dict[str, Any]:
    """Compute everything the README quotes."""
    out: dict[str, Any] = {
        "source": {"lat": lib.LAT0, "lon": lib.LON0, "magazines": lib.source_coordinates()},
        "sites": sites(),
        "paths": {k: {str(m): ring_peak(g, m) for m in RINGS_MI} for k, g in grids.items()},
        "in_rerun_path": in_rerun_path(grids),
        "readings": readings(),
        "readings_latest": latest_readings(),
        "cassettes": cassettes(),
        "army_map": lib.army_placement(),
        "ground": ground(),
    }
    limit = XACT_LIMIT[5]
    out["monitor"] = {
        "lead_limit_ugm3": {str(k): v for k, v in XACT_LIMIT.items()},
        "map_line_over_5min_limit": lib.ARMY_AIR * UG / limit,
    }
    for s in out["sites"].values():
        s["air_ugm3"] = {k: nearest(g, s["lat"], s["lon"]) * UG for k, g in grids.items()}
        s["army_map"] = on_army_map(s["lat"], s["lon"])
    # how far above that 5-minute limit the reruns' values at the nearest monitor are
    nearest_monitor = out["sites"][XACT[0]]["air_ugm3"]
    out["monitor"]["as01_over_5min_limit"] = {
        k: nearest_monitor[k] / limit for k in ("analysis", "hysplit")
    }
    out["low_top"] = low_top(grids, out["sites"])
    out["wider"] = wider_checks()
    out["video"] = video_height()
    out["short_peaks"] = short_peaks()
    out["start_width"] = start_width()
    out["filters"] = filters(out["in_rerun_path"], out["cassettes"])
    out["fine_grid"] = fine_grid()
    out["other_weather"] = other_weather(out["sites"])
    out["blast_time"] = json.loads((WIDER / "blast_time.json").read_text())
    out["iowa_team"] = iowa_team()
    out["hysplit_modes"] = hysplit_modes(out["sites"], out["in_rerun_path"], out["iowa_team"])
    if (lib.DATA / "sensitivity_fields.npz").exists():
        out["sensitivity"] = sensitivity(grids, out["sites"])
    return out


def num(x: float) -> str:
    """Format a value to two significant figures; show a value below 0.001 µg/m³ as 0."""
    if x >= 10:
        return f"{x:.0f}"
    if x >= 1:
        return f"{x:.1f}"
    return f"{x:.2g}" if x >= SMALL else "0"


#: Heading of Table 4's last column, the only one that is not a model's
MEASURED = "Measured: EPA's highest posted reading after the blast, as of {}"


def low_top_table(low: dict[str, Any], latest: dict[str, Any], filtered: dict[str, Any]) -> str:
    """Build Table 4: each run by cloud top, and EPA's highest posted reading at each site."""
    runs = [by_top[top] for by_top in low["runs"].values() for top in by_top]
    head = " | ".join(
        f"{LOW_TOP_RUNS[run]}, top {top} m" for run, by_top in low["runs"].items() for top in by_top
    )
    measured = latest["monitors"]
    rows = [f"| | {head} | {MEASURED.format(latest['saved'])} |", "|---" * (len(runs) + 2) + "|"]
    for m in RINGS_MI:
        cells = [f"{r['path'][str(m)]:.0f}°" for r in runs]
        rows.append(f"| Path at {m} miles | " + " | ".join(cells) + " | |")
    for name in LOW_TOP_SITES:
        cells = [num(r["air_ugm3"][name]) for r in runs]
        got = cassette_text(name, filtered, "none posted")
        if name in measured:
            got = np.format_float_positional(
                measured[name]["highest"], precision=2, fractional=False, min_digits=2
            )
        rows.append(f"| {name}, µg/m³ | " + " | ".join(cells) + f" | {got} |")
    cells = [num(r["highest_air_ugm3"]) for r in runs]
    rows.append("| Highest anywhere, µg/m³ | " + " | ".join(cells) + " | |")
    return "\n".join(rows)


SHORT_HEAD = "Highest 5-minute mean | First above the 5-minute limit | Minutes above it"


def short_peaks_table(short: dict[str, Any]) -> str:
    """Build Table 5: the nearest monitor's hourly, 15- and 5-minute values in each run."""
    name = XACT[0]
    rows = [
        f"| Tracker run | {name}, highest hourly mean | Highest 15-minute mean | {SHORT_HEAD} |",
        "|---|---|---|---|---|---|",
    ]
    labels = {"forecast": "Forecast", "analysis": "Analyzed weather"}
    for run, label in labels.items():
        for top in STEP_TOPS:
            v = short["runs"][run][top][name]
            if v["first_over_min"] is None:
                when, stay = "never", "0"
            else:
                when, stay = (
                    f"{v['first_over_min']:.0f} min after the blast",
                    f"{v['minutes_over']:.0f}",
                )
            cells = [num(v[k]) for k in ("hourly", "min15", "min5")]
            rows.append(f"| {label}, top {top} m | " + " | ".join(cells) + f" | {when} | {stay} |")
    return "\n".join(rows)


def start_width_table(width: dict[str, Any]) -> str:
    """Build Table 6: each run with the tracker's own starting width and the video's."""
    labels = {"forecast": "Forecast", "analysis": "Analyzed weather"}
    cols = [(run, case) for run in labels for case in WIDTH_CASES]
    head = " | ".join(
        f"{labels[run]}, top {case[:3]} m" + (", video width" if "video" in case else "")
        for run, case in cols
    )
    got = [width["runs"][run][case] for run, case in cols]
    rows = [f"| | {head} |", "|---" * (len(cols) + 1) + "|"]
    rows.append("| Starting spread, m | " + " | ".join(f"{g['sigma_m']:.0f}" for g in got) + " |")
    rows.append("| Path at 5 miles | " + " | ".join(f"{g['path_5']:.0f}°" for g in got) + " |")
    for name in XACT:
        cells = [num(g["air_ugm3"][name]) for g in got]
        rows.append(f"| {name}, µg/m³ | " + " | ".join(cells) + " |")
    cells = [num(g["highest_air_ugm3"]) for g in got]
    rows.append("| Highest anywhere, µg/m³ | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def sens_table(sens: dict[str, Any], rows: list[tuple[str, str, str]]) -> str:
    """Build one sensitivity table: a row per run, each site with its 3 x 3 range."""
    head = ["Run", *(f"Path at {m} mi" for m in RINGS_MI), "North edge at AS01's distance"]
    head += [f"{name}, µg/m³" for name in LOW_TOP_SITES]
    out = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
    for model, run, label in rows:
        r = sens[model][run]
        cells = [f"{b:.0f}°" if b is not None else "below 0.18" for b in r["path"].values()]
        edge = r["north_edge_at_as01"]
        cells.append(f"{edge:.0f}°" if edge is not None else "below 0.18")
        for name in LOW_TOP_SITES:
            low, high = r["around_ugm3"][name]
            cells.append(f"{num(r['air_ugm3'][name])} ({num(low)} to {num(high)})")
        out.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def ranking_table(rows: list[Any], latest: dict[str, Any]) -> str:
    """Build Table 13: HYSPLIT's runs by their highest 5-minute mean at the monitors."""
    head = "| HYSPLIT run | " + " | ".join(XACT) + " | Highest in the 9 cells around any monitor |"
    out = [head, "|---" * (len(XACT) + 2) + "|"]
    for r in rows:
        cells = " | ".join(num(r["min5"][k]) for k in XACT)
        out.append(f"| {RANK_LABELS[r['run']]} | {cells} | {num(r['worst_around'])} |")
    got = [
        np.format_float_positional(
            latest["monitors"][k]["highest"], precision=2, fractional=False, min_digits=2
        )
        for k in XACT
    ]
    out.append("| Measured: EPA's highest posted reading | " + " | ".join(got) + " | |")
    return "\n".join(out)


COMBO_TIMES = ("5", "15", "30", "60", "120")  # minutes after the blast
COMBO_RUNS = {
    "251": "Published: KBLT 2, top 251 m",
    "115": "KBLT 2, top 115 m",
    "kblt1": "KBLT 1, top 251 m",
    "kblt1_top115": "KBLT 1, top 115 m",
    "kblt3": "KBLT 3, top 251 m",
    "kblt3_top115": "KBLT 3, top 115 m",
}


def combo_table(low: dict[str, Any]) -> str:
    """Build Table 14: how four HYSPLIT releases spread by height over two hours."""
    by_run = low["hysplit_by_height"] | low["kblt1_by_height"]
    head = "| HYSPLIT run | " + " | ".join(f"{m} min" for m in COMBO_TIMES) + " |"
    out = [head, "|---" * (len(COMBO_TIMES) + 1) + "|"]
    for run, label in COMBO_RUNS.items():
        cells = [
            f"{by_run[run][m]['share_below_100m'] * 100:.0f}% below 100 m, "
            f"half below {by_run[run][m]['median_m']:.0f} m"
            for m in COMBO_TIMES
        ]
        out.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def five_minute_table(five: dict[str, Any]) -> str:
    """Build the table of HYSPLIT's short means at the continuous monitors."""
    head = "| HYSPLIT run | Monitor | Highest hourly mean | Highest 15-minute mean | "
    head += (
        "Highest 5-minute mean (3 x 3 cells) | First above the 5-minute limit | Minutes above it |"
    )
    out = [head, "|---|---|---|---|---|---|---|"]
    for top, by_site in five.items():
        for name, v in by_site.items():
            low, high = v["min5_around"]
            first = v["first_over_min"]
            when = "never"
            if first is not None:
                when = f"{first} to {first + FRAME_MIN} min after the blast"
            out.append(
                f"| Top {top} m | {name} | {num(v['hourly'])} | {num(v['min15'])} | "
                f"{num(v['min5'])} ({num(low)} to {num(high)}) | {when} | {v['minutes_over']} |"
            )
    return "\n".join(out)


def fine_grid_table(fine: dict[str, Any]) -> str:
    """Build Table 7: the nearest monitor on the tracker's own cells and on finer ones."""
    name = XACT[0]
    head = (
        f"| Tracker run | {name}, own cells | {name}, fine cells | Fine cells around {name} | "
        "North edge, own cells | North edge, fine cells | Highest anywhere, own cells | "
        "Highest anywhere, fine cells |"
    )
    rows = [head, "|---" * 8 + "|"]
    labels = {"forecast": "Forecast", "analysis": "Analyzed weather"}
    for run, label in labels.items():
        for top in STEP_TOPS:
            own, small = (fine["runs"][run][top][g] for g in ("own_grid", "fine_grid"))
            low, high = small["as01_cells_around_ugm3"]
            cells = [
                num(own["as01_ugm3"]),
                num(small["as01_ugm3"]),
                f"{num(low)} to {num(high)}",
                f"{own['north_edge_at_as01']:.0f}°",
                f"{small['north_edge_at_as01']:.0f}°",
                num(own["highest_air_ugm3"]),
                num(small["highest_air_ugm3"]),
            ]
            rows.append(f"| {label}, top {top} m | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def other_weather_table(n: dict[str, Any]) -> str:
    """Build Table 19: the published rerun beside the tracker on other weather and a higher top.

    The first row is the tracker's published rerun on the HRRR's analysis, as in Tables 1, 2
    and 5. Each other row is one run of ``OTHER_RUNS``.
    """
    other = n["other_weather"]
    name = XACT[0]
    short = n["short_peaks"]["runs"]["analysis"]["251"]
    published = {
        "weather": "hrrr",
        "path": n["paths"]["analysis"],
        "north_edge_at_as01": n["low_top"]["runs"]["analysis"]["251"]["north_edge_at_as01"],
        "air_ugm3": {k: s["air_ugm3"]["analysis"] for k, s in n["sites"].items()},
        "min5": {k: {"ugm3": short[k]["min5"], "around_ugm3": None} for k in XACT},
    }
    runs = [published, *(other["runs"][r] for r in OTHER_RUNS)]
    labels = ["HRRR analysis, top 251 m (published)", *OTHER_RUNS.values()]
    heads = [
        "Weather",
        "Wind at the plant at 9 and 10 a.m., from",
        "Path at 5, 10 and 20 miles",
        f"North edge at {name}'s distance",
        *(f"{k}, 5 min" for k in XACT),
        *(f"{k}, 1 h" for k in (name, *FILTER)),
    ]
    rows = ["| " + " | ".join(heads) + " |", "|---" * len(heads) + "|"]
    winds = other["wind_at_plant"]
    for label, r in zip(labels, runs, strict=True):
        cells = [
            label,
            " and ".join(f"{winds[r['weather']][h]:.0f}°" for h in OTHER_HOURS),
            ", ".join(degrees(r["path"][str(m)]) for m in RINGS_MI),
            degrees(r["north_edge_at_as01"]),
        ]
        for k in XACT:
            v = r["min5"][k]
            text = num(v["ugm3"])
            if v["around_ugm3"] is not None:
                low, high = v["around_ugm3"]
                text += f" ({num(low)} to {num(high)})"
            cells.append(text)
        cells += [num(r["air_ugm3"][k]) for k in (name, *FILTER)]
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)


def filters_table(got: dict[str, Any]) -> str:
    """Build Table 8: what a filter in the analyzed path would collect, beside EPA's result."""
    low, high = (f"{f:g}" for f in got["flows_lpm"])
    head = (
        "| Site | From the modeled source | Tracker, dose | HYSPLIT, dose | "
        f"On the filter per L/min of flow | At {low} L/min | At {high} L/min | "
        "EPA's posted result |"
    )
    rows = [head, "|---" * 8 + "|"]

    def span(pair: list[float]) -> str:
        a, b = (num(v) for v in pair)
        return a if a == b else f"{a} to {b}"

    for name, s in got["sites"].items():
        epa = "none posted"
        if s["epa"]:
            epa = ", ".join(
                r.lower().replace("non detect", "non-detect") for r in s["epa"]["results"]
            )
        rows.append(
            f"| {name} | {s['miles']:.1f} mi at {s['bearing']:.0f}° | "
            f"{num(s['dose_ugm3_h']['tracker'])} | {num(s['dose_ugm3_h']['hysplit'])} | "
            f"{span(s['ug_per_lpm'])} µg | {span(s['ug_at_flow'][low])} µg | "
            f"{span(s['ug_at_flow'][high])} µg | {epa} |"
        )
    return "\n".join(rows)


def cassette_text(name: str, by_site: dict[str, Any], missing: str) -> str:
    """Return a site's posted air cassette result as words, whatever EPA posted.

    The function returns "cassette: non-detect" for a non-detect, and the result itself
    for anything else. A detection must never read as nothing posted. It returns
    ``missing`` where EPA posted no result.
    """
    got = by_site.get(name)
    if not got or not got["posted"]:
        return missing
    results = ", ".join(r.lower().replace("non detect", "non-detect") for r in got["results"])
    return f"cassette: {results}"


def results_public(name: str, by_site: dict[str, Any]) -> str:
    """Return what EPA posted for a site: its cassette result, and continuous lead."""
    public = cassette_text(name, by_site, "none").replace("cassette:", "air cassette:")
    return f"continuous lead; {public}" if name in XACT else public


def tables(n: dict[str, Any]) -> dict[str, str]:
    """Build the README's tables."""
    by_site = n["cassettes"]["by_site"]
    head = "| Site | Kind | From the modeled source | " + " | ".join(RUNS.values())
    rows = [head + " | On the Army's ground map |", "|---" * (len(RUNS) + 4) + "|"]
    for name, s in n["sites"].items():
        kind = (
            "continuous lead monitor (Xact)"
            if name in XACT
            else cassette_text(name, by_site, "no result posted").replace(
                "cassette:", "filter sampler,"
            )
        )
        gap = s["army_map"]["miles_to_zone"]
        zone = "in the zone" if gap <= PIXEL_MI / 2 else f"{gap:.1f} mi outside the zone"
        if s["army_map"]["under_marker"]:
            zone = "under the plant marker"
        air = " | ".join(num(s["air_ugm3"][k]) for k in RUNS)
        rows.append(
            f"| {name} | {kind} | {s['miles']:.1f} mi at {s['bearing']:.0f}° | {air} | {zone} |"
        )
    paths = ["| Run | " + " | ".join(f"{m} miles out" for m in RINGS_MI) + " |"]
    paths.append("|---" * (len(RINGS_MI) + 1) + "|")
    for k, label in RUNS.items():
        cells = [f"{b:.0f}°" if b is not None else "below 0.18" for b in n["paths"][k].values()]
        paths.append(f"| {label} | " + " | ".join(cells) + " |")
    near = []  # the continuous lead monitor nearest each distance
    for m in RINGS_MI:
        name, s = min(
            ((k, s) for k, s in n["sites"].items() if k in XACT),
            key=lambda ks: abs(ks[1]["miles"] - m),
        )
        near.append(f"{s['bearing']:.0f}° ({name}, {s['miles']:.1f} mi)")
    paths.append(
        "| EPA's continuous lead monitor nearest that distance | " + " | ".join(near) + " |"
    )
    read = ["| Monitor | Readings posted | Zero | Highest, µg/m³ | Highest before, µg/m³ |"]
    read.append("|---|---|---|---|---|")
    for name, r in n["readings"].items():
        label = "All four" if name == "all" else name
        read.append(
            f"| {label} | {r['posted']} | {r['zero']} | {r['highest']:.3f} | "
            f"{r['highest_before']:.3f} |"
        )
    head = (
        "| Site | From the modeled source | Tracker, analyzed weather | HYSPLIT, archived weather"
    )
    need = [head + " | Instruments EPA lists there | Results public |", "|---|---|---|---|---|---|"]
    for name, s in n["in_rerun_path"].items():
        air = " | ".join(num(s["air_ugm3"][k]) for k in ("analysis", "hysplit"))
        kit = s["instruments"].replace("Dust Trak", "DustTrak").replace("Cannister", "canister")
        if name in XACT:
            kit = "Xact continuous lead monitor, " + kit
        public = results_public(name, by_site)
        need.append(
            f"| {name} | {s['miles']:.1f} mi at {s['bearing']:.0f}° | {air} | {kit} | {public} |"
        )
    runs = [n["ground"]["runs"][k] for k in GROUND_RUNS]
    grd = ["| Modeled for the 7% case | " + " | ".join(GROUND_RUNS.values()) + " |"]
    grd.append("|---" * (len(GROUND_RUNS) + 1) + "|")
    line = " | ".join(f"{r['highest_ugft2']:.0f} µg/ft²" for r in runs)
    grd.append(f"| Highest lead on the ground | {line} |")
    for level in GROUND_LEVELS:
        line = " | ".join(
            f"out to {r['levels'][f'{level:g}']['miles_out']:.0f} mi, "
            f"{r['levels'][f'{level:g}']['square_miles']:.0f} sq mi"
            for r in runs
        )
        grd.append(f"| {level:g} µg/ft² or more | {line} |")
    line = " | ".join(f"{r['soil_added_mgkg']:.2f} mg/kg" for r in runs)
    grd.append(f"| Added to the top inch of soil at the highest point | {line} |")
    line = " | ".join(f"{r['soil_added_mgkg_all_airborne']:.1f} mg/kg" for r in runs)
    grd.append(f"| The same if all of the lead became airborne | {line} |")
    more = {}
    if sens := n.get("sensitivity"):
        more = {k: sens_table(sens, listed) for k, listed in SENS_TABLES.items()}
        more["sens_five"] = five_minute_table(sens["five_minute"])
        more["sens_rank"] = ranking_table(sens["ranking"], n["readings_latest"])
        more["combo_height"] = combo_table(n["low_top"])
    return {
        **more,
        "ground": "\n".join(grd),
        "low_top": low_top_table(n["low_top"], n["readings_latest"], by_site),
        "short_peaks": short_peaks_table(n["short_peaks"]),
        "start_width": start_width_table(n["start_width"]),
        "fine_grid": fine_grid_table(n["fine_grid"]),
        "other_weather": other_weather_table(n),
        "filters": filters_table(n["filters"]),
        "iowa_team": iowa_team_table(n["iowa_team"]),
        **modes_tables(n["hysplit_modes"], n["sites"][XACT[0]]["bearing"]),
        "sites": "\n".join(rows),
        "paths": "\n".join(paths),
        "readings": "\n".join(read),
        "needed": "\n".join(need),
    }


def main(args: list[str]) -> None:
    """Recompute the numbers, rewrite the README's tables and redraw the map."""
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return
    grids = lib.load_fields()
    n = numbers(grids)
    (HERE / "numbers.json").write_text(json.dumps(n, indent=1) + "\n")
    path = HERE / "README.md"
    text = path.read_text()
    for name, body in tables(n).items():
        start, end = f"<!-- table:{name} -->\n", f"\n<!-- /table:{name} -->"
        i = text.index(start) + len(start)
        text = text[:i] + body + text[text.index(end, i) :]
    path.write_text(text)
    if "--no-map" not in args:
        brief_map.draw(grids, HERE / "monitor_placement_map.png")


if __name__ == "__main__":
    main(sys.argv[1:])
