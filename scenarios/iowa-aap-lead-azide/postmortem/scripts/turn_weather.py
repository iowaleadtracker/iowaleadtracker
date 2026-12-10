"""Turn the brief's three analyses to the winds that stations near the plant reported.

Usage (from this folder)::

    python turn_weather.py OUT_DIR

No publicly released data gives the wind at the plant, or aloft near it, at this time.
The tracker also needs much more than a wind at one point. It needs winds at 10 m, near
100 m and on eight pressure levels, on a grid of 5 by 5 points. It also needs cloud,
sunshine, rain, mixing height and temperature. So this script keeps an analysis for all
of that, and changes only the direction of its winds:

1. For each station and each hour, it averages the wind vectors of the reports within
   20 minutes of the hour.
2. It interpolates the stations' hourly winds to the modeled source. Each station gets a
   weight in proportion to 1 / distance².
3. At each hour it turns the wind at every level and every grid point by one angle. This
   is the angle from the analysis' 10 m wind at the source to the stations' wind. The
   speeds stay as analyzed, and so does the analysis' turn of the wind with height.

An hour with no report from one of the stations keeps the analysis. There are two sets of
stations:

- ``airports``: Burlington (BRL), Fort Madison (FSW) and Mount Pleasant (MPZ);
- ``five``: the three airports and two Iowa DOT road stations, on US 34 at Burlington
  (RBUI4) and on US 218 at Mount Pleasant (RMPI4).

The analyses are the three in ``../data`` that ``step_run.py`` reads: the brief's HRRR
(``analysis``), NOAA's RAP and ECMWF's ERA5. The script writes ``OUT_DIR/SET_KEY.json``
for each set and analysis, with KEY ``hrrr``, ``rap`` or ``era5``. Each file keeps the
request addresses of its analysis, so ``step_run.py`` reads it with ``--met-cache``. The
script prints the stations' wind at the source and the turn at each hour, as JSON.

The station reports are copies of the plume-direction report's downloads from the Iowa
Environmental Mesonet (Iowa State University), for 12 UTC on Nov. 25, 2026 to 02 UTC on
Nov. 26: ``../data/obs/asos_BRL_FSW_MPZ_day_20261125.csv`` (its ASOS service) and
``../data/obs/rwis_RBUI4_RMPI4_RARI4_day_20261125.csv`` (its road-weather network). That
report's ``steer.py`` turns the same way. On the RAP and ERA5, this script writes the same
files as it does.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import sys
from pathlib import Path
from typing import Any, NamedTuple

import lib

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
OBS = DATA / "obs"
ASOS = OBS / "asos_BRL_FSW_MPZ_day_20261125.csv"
RWIS = OBS / "rwis_RBUI4_RMPI4_RARI4_day_20261125.csv"
#: The analyses that ``step_run.py`` reads, by key
BASES = {
    "hrrr": DATA / "met_hrrr_asof_20261126_0051Z.json",
    "rap": DATA / "met_rap_hour0.json",
    "era5": DATA / "met_era5.json",
}
AIRPORTS = ("BRL", "FSW", "MPZ")
ROAD = ("RBUI4", "RMPI4")
#: The sets of stations
SETS = {"airports": AIRPORTS, "five": (*AIRPORTS, *ROAD)}
WINDOW = dt.timedelta(minutes=20)
KT = 0.514444  # m/s per knot
#: The hours (UTC) that the script turns: 6 a.m. to 7 p.m. CST on Nov. 25.
FIRST_HOUR = dt.datetime(2026, 11, 25, 12)  # noqa: DTZ001 - the reports are in UTC
HOURS = 14


class Report(NamedTuple):
    """One wind report: station, time (UTC), place, direction (degrees) and speed (kt)."""

    station: str
    utc: str
    lat: float
    lon: float
    direction: float
    knots: float


def read_reports(asos: Path, rwis: Path) -> list[Report]:
    """Return the airports' and road stations' wind reports, without missing values."""
    with asos.open(encoding="utf-8") as fh:
        out = [
            Report(
                r["station"],
                r["valid"],
                float(r["lat"]),
                float(r["lon"]),
                float(r["drct"]),
                float(r["sknt"]),
            )
            for r in csv.DictReader(fh)
            if "M" not in (r["drct"], r["sknt"])
        ]
    with rwis.open(encoding="utf-8") as fh:
        out += [
            Report(
                r["station"],
                r["obtime"][:16],
                float(r["latitude"]),
                float(r["longitude"]),
                float(r["drct"]),
                float(r["sknt"]),
            )
            for r in csv.DictReader(fh)
            if r["drct"] and r["sknt"]
        ]
    return out


def uv(direction: float, speed: float) -> tuple[float, float]:
    """Return the east and north parts of a wind that blows from ``direction`` (degrees)."""
    r = math.radians(direction)
    return -speed * math.sin(r), -speed * math.cos(r)


def direction_speed(u: float, v: float) -> tuple[float, float]:
    """Return the direction that a wind blows from (degrees, 0 to 360) and its speed."""
    return math.degrees(math.atan2(-u, -v)) % 360, math.hypot(u, v)


def turn(a: float, b: float) -> float:
    """Return the angle from direction ``b`` to direction ``a``, from -180° to 180°."""
    return (a - b + 180) % 360 - 180


def inverse_square(points: list[tuple[float, float]]) -> list[float]:
    """Return weights in proportion to 1 / distance² from the modeled source, adding to one."""
    east = [
        (lon - lib.LON0) * lib.KM_PER_DEG * math.cos(math.radians(lib.LAT0)) for _, lon in points
    ]
    north = [(lat - lib.LAT0) * lib.KM_PER_DEG for lat, _ in points]
    inv = [1 / math.hypot(e, n) ** 2 for e, n in zip(east, north, strict=True)]
    return [x / sum(inv) for x in inv]


def hourly_winds(reports: list[Report], station: str) -> dict[str, tuple[float, float]]:
    """Return a station's vector-mean wind (degrees, m/s) for each hour, by UTC hour."""
    out = {}
    for h in range(HOURS):
        hour = FIRST_HOUR + dt.timedelta(hours=h)
        parts = [
            uv(r.direction, r.knots * KT)
            for r in reports
            if r.station == station
            and abs(dt.datetime.strptime(r.utc, "%Y-%m-%d %H:%M") - hour) <= WINDOW  # noqa: DTZ007
        ]
        if parts:
            u = sum(p[0] for p in parts) / len(parts)
            v = sum(p[1] for p in parts) / len(parts)
            out[hour.isoformat(timespec="minutes")] = direction_speed(u, v)
    return out


def at_source(
    winds: dict[str, dict[str, tuple[float, float]]], ids: tuple[str, ...], w: list[float]
) -> dict[str, tuple[float, float]]:
    """Return the stations' wind at the modeled source for each hour that all of them report."""
    out = {}
    for hour in winds[ids[0]]:
        if all(hour in winds[s] for s in ids):
            parts = [uv(*winds[s][hour]) for s in ids]
            u = sum(wi * p[0] for wi, p in zip(w, parts, strict=True))
            v = sum(wi * p[1] for wi, p in zip(w, parts, strict=True))
            out[hour] = direction_speed(u, v)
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


def turn_file(
    base: Path, observed: dict[str, tuple[float, float]]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return a turned copy of a weather file and the table of its hours."""
    data = json.loads(base.read_text(encoding="utf-8"))
    hourly = plant_point(data)["hourly"]
    turns: dict[int, float] = {}
    table = []
    for i, t in enumerate(hourly["time"]):
        if t not in observed or hourly["wind_direction_10m"][i] is None:
            continue
        turns[i] = turn(observed[t][0], hourly["wind_direction_10m"][i])
        table.append(
            {
                "utc": t,
                "stations": [round(observed[t][0], 1), round(observed[t][1], 2)],
                "analysis_10m": [hourly["wind_direction_10m"][i], hourly["wind_speed_10m"][i]],
                "turn": round(turns[i], 1),
            }
        )
    for key, value in data.items():
        if key.startswith("__"):  # the notes, such as __fetched__ and __levels_from__
            continue
        for point in value if isinstance(value, list) else [value]:
            for name in [n for n in point["hourly"] if n.startswith("wind_direction_")]:
                series = point["hourly"][name]
                for i, angle in turns.items():
                    if series[i] is not None:
                        series[i] = round((series[i] + angle) % 360, 2)
    return data, table


def main(argv: list[str]) -> None:
    """Write each turned weather file, and print the turns."""
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    reports = read_reports(ASOS, RWIS)
    places = {r.station: (r.lat, r.lon) for r in reports}
    winds = {s: hourly_winds(reports, s) for s in (*AIRPORTS, *ROAD)}
    printed: dict[str, Any] = {"weights": {}, "files": {}}
    for set_name, ids in SETS.items():
        w = inverse_square([places[s] for s in ids])
        printed["weights"][set_name] = {s: round(x, 4) for s, x in zip(ids, w, strict=True)}
        observed = at_source(winds, ids, w)
        for key, base in BASES.items():
            data, table = turn_file(base, observed)
            (out / f"{set_name}_{key}.json").write_text(json.dumps(data), encoding="utf-8")
            printed["files"][f"{set_name}_{key}"] = table
    json.dump(printed, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
