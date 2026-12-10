"""Turn the analyzed winds to the winds that stations near the plant reported.

Usage (from the repository root)::

    python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/steer.py WORK

No publicly released data gives the wind at the plant, or aloft near it, at this time.
The tracker also needs much more than a wind at one point. It needs winds at 10 m, near
100 m and on eight pressure levels, on a grid of 5 by 5 points. It also needs cloud,
sunshine, rain, mixing height and temperature. So this script keeps an analysis for all
of that, and changes only the direction of its winds:

1. For each station and each hour, it averages the wind vectors of the reports within
   20 minutes of the hour.
2. It interpolates the stations' hourly winds to the modeled source. Each station gets a
   weight in proportion to 1 / distance². The three airports (Burlington BRL, Fort
   Madison FSW and Mount Pleasant MPZ) also make a triangle around the plant. So one
   single test gives them linear (barycentric) weights instead. The two Iowa DOT road
   stations are on US 34 at Burlington (RBUI4) and US 218 at Mount Pleasant (RMPI4).
   RMPI4's direction differs from MPZ's by much more than the other pair's, so one single
   test leaves it out.
3. ``turn``: it turns the wind at every level and every grid point by one angle. This is
   the angle from the analysis' 10 m wind at the source to the stations' wind. The speeds
   stay as analyzed,
   and so does the analysis' turn of the wind with height. ``surface``: it turns only the
   winds at 10 m and near 100 m (80, 100 or 120 m), not the pressure levels.

An hour with no report from one of the stations keeps the analysis. The script writes
``WORK/weather/NAME.json``, one file for each steered source. Each keeps the request
addresses of its base file, so the tracker reads it with downloads off and the base's
``--as-of``. It also writes ``data/steering.json``: the stations' hourly winds, the
weights, and the turn at each hour.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

import plume_lib as pl

#: The base analyses: the files of data/weather. ``hrrr0`` and ``rap0`` are NOAA's HRRR and
#: RAP analyses (``analyses.py``); ``era5`` is ERA5 from Open-Meteo's archive.
BASES = {k: pl.DATA / "weather" / f"now_{k}.json" for k in ("hrrr0", "rap0", "era5")}
AIRPORT_IDS = ("BRL", "FSW", "MPZ")
ROAD_IDS = ("RBUI4", "RMPI4")
#: The station sets: name -> (stations, weights). ``linear`` is the triangle's weights;
#: ``inverse_square`` is 1 / distance².
STATION_SETS = {
    "airports": (AIRPORT_IDS, "inverse_square"),
    "triangle": (AIRPORT_IDS, "linear"),
    "all": ((*AIRPORT_IDS, *ROAD_IDS), "inverse_square"),
    "no_rmpi4": ((*AIRPORT_IDS, "RBUI4"), "inverse_square"),
    "road": (ROAD_IDS, "inverse_square"),
}
#: The steered sources: name -> (base, station set, mode).
STEERED = {
    **{f"obs_{k}_turn": (k, "airports", "turn") for k in BASES},
    "obs_hrrr0_surface": ("hrrr0", "airports", "surface"),
    "obstri_hrrr0_turn": ("hrrr0", "triangle", "turn"),
    **{f"obsall_{k}_turn": (k, "all", "turn") for k in BASES},
    "obsroad_hrrr0_turn": ("hrrr0", "road", "turn"),
    "obsnormpi_hrrr0_turn": ("hrrr0", "no_rmpi4", "turn"),
}
NEAR_GROUND = (
    "wind_direction_10m",
    "wind_direction_80m",
    "wind_direction_100m",
    "wind_direction_120m",
)
WINDOW = dt.timedelta(minutes=20)
KT = 0.514444  # m/s per knot
#: The hours (UTC) that the script steers: 6 a.m. to 7 p.m. CST on Nov. 25.
FIRST_HOUR = dt.datetime(2026, 11, 25, 12)  # noqa: DTZ001 - the reports are in UTC
HOURS = 14


def hourly_winds(reports: list[pl.Report], station: str) -> dict[str, tuple[float, float]]:
    """Return a station's vector-mean wind (degrees, m/s) for each hour, by UTC hour."""
    out = {}
    for h in range(HOURS):
        hour = FIRST_HOUR + dt.timedelta(hours=h)
        parts = [
            pl.uv(r.direction, r.knots * KT)
            for r in reports
            if r.station == station
            and abs(dt.datetime.strptime(r.utc, "%Y-%m-%d %H:%M") - hour) <= WINDOW  # noqa: DTZ007
        ]
        if parts:
            u = sum(p[0] for p in parts) / len(parts)
            v = sum(p[1] for p in parts) / len(parts)
            out[hour.isoformat(timespec="minutes")] = pl.direction_speed(u, v)
    return out


def weights(
    places: dict[str, tuple[float, float]], ids: tuple[str, ...], scheme: str
) -> list[float]:
    """Return the interpolation weights of a station set at the modeled source."""
    points = [places[s] for s in ids]
    if scheme == "linear":
        w = pl.barycentric(points)
        if min(w) <= 0:
            raise ValueError("the modeled source is outside the airports' triangle")
        return w
    return pl.inverse_square(points)


def at_source(
    winds: dict[str, dict[str, tuple[float, float]]], ids: tuple[str, ...], w: list[float]
) -> dict[str, tuple[float, float]]:
    """Return the stations' wind at the modeled source for each hour that all of them report."""
    out = {}
    for hour in winds[ids[0]]:
        if all(hour in winds[s] for s in ids):
            parts = [pl.uv(*winds[s][hour]) for s in ids]
            u = sum(wi * p[0] for wi, p in zip(w, parts, strict=True))
            v = sum(wi * p[1] for wi, p in zip(w, parts, strict=True))
            out[hour] = pl.direction_speed(u, v)
    return out


def plant_point(data: dict[str, Any]) -> dict[str, Any]:
    """Return the single-point answer of a weather file, the one that has the 10 m wind."""
    for key, value in data.items():
        if (
            not key.startswith("__")
            and isinstance(value, dict)
            and "wind_direction_10m" in value["hourly"]
        ):
            return value
    raise ValueError("no single-point answer with a 10 m wind")


def steer(data: dict[str, Any], turns: dict[int, float], mode: str) -> None:
    """Turn the wind directions of every answer in a weather file, at the given hours."""
    for key, value in data.items():
        if key.startswith("__"):  # the notes: __fetched__ and __levels_from__
            continue
        for point in value if isinstance(value, list) else [value]:
            hourly = point["hourly"]
            for name in [n for n in hourly if n.startswith("wind_direction_")]:
                if mode == "surface" and name not in NEAR_GROUND:
                    continue
                for i, angle in turns.items():
                    if hourly[name][i] is not None:
                        hourly[name][i] = round((hourly[name][i] + angle) % 360, 2)


def steer_one(
    base: Path, observed: dict[str, tuple[float, float]], mode: str
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return a steered copy of a weather file and the table of its hours."""
    data = json.loads(base.read_text(encoding="utf-8"))
    point = plant_point(data)
    hourly = point["hourly"]
    turns: dict[int, float] = {}
    table = []
    for i, t in enumerate(hourly["time"]):
        if t not in observed or hourly["wind_direction_10m"][i] is None:
            continue
        d10, s10 = hourly["wind_direction_10m"][i], hourly["wind_speed_10m"][i]
        turns[i] = pl.turn(observed[t][0], d10)
        row = {
            "utc": t,
            "stations": [round(observed[t][0], 1), round(observed[t][1], 2)],
            "analysis_10m": [d10, s10],
            "turn": round(turns[i], 1),
        }
        if "wind_direction_80m" in hourly:
            row["analysis_80m"] = [hourly["wind_direction_80m"][i], hourly["wind_speed_80m"][i]]
        table.append(row)
    steer(data, turns, mode)
    return data, table


def main(argv: list[str] | None = None) -> None:
    """Write every steered weather file, and the steering table."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("work", type=Path, help="work folder; the files go in WORK/weather")
    args = p.parse_args(argv)
    out = args.work / "weather"
    out.mkdir(parents=True, exist_ok=True)
    reports = pl.read_reports(pl.DATA / "stations" / "asos.csv", pl.DATA / "stations" / "rwis.csv")
    places = {r.station: (r.lat, r.lon) for r in reports}
    winds = {s: hourly_winds(reports, s) for s in (*AIRPORT_IDS, *ROAD_IDS)}
    sets: dict[str, dict[str, Any]] = {}
    for name, (ids, scheme) in STATION_SETS.items():
        w = weights(places, ids, scheme)
        sets[name] = {
            "scheme": scheme,
            "weights": dict(zip(ids, w, strict=True)),
            "at_source": at_source(winds, ids, w),
        }
    sources = {}
    for name, (base, station_set, mode) in STEERED.items():
        data, table = steer_one(BASES[base], sets[station_set]["at_source"], mode)
        (out / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        sources[name] = {"base": base, "stations": station_set, "mode": mode, "hours": table}
        print(f"{name}: {len(table)} hours turned", flush=True)
    stations = {
        s: {
            "lat": places[s][0],
            "lon": places[s][1],
            "miles": math.hypot(*pl.flat_km(*places[s])) / pl.KM_PER_MI,
            "hourly_kt": {h: [round(d, 1), round(v / KT, 1)] for h, (d, v) in winds[s].items()},
        }
        for s in winds
    }
    saved = {
        "note": "Directions in degrees (from). Speeds in m/s, or in knots (kt). Hours in UTC.",
        "stations": stations,
        "sets": {
            k: {
                "scheme": v["scheme"],
                "weights": {s: round(x, 4) for s, x in v["weights"].items()},
                "at_source": {
                    h: [round(d, 1), round(s, 2)] for h, (d, s) in v["at_source"].items()
                },
            }
            for k, v in sets.items()
        },
        "sources": sources,
    }
    (pl.DATA / "steering.json").write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
