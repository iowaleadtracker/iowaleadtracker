"""Shared pieces of the plume-direction report.

They are the model runs and their labels, the wind arithmetic of the station steering,
and the measure of a run's path. The modeled source, distances and the Army's map come
from the monitor-placement brief's ``brief_lib``, so both reports measure from the same
point.
"""

from __future__ import annotations

import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

HERE = Path(__file__).resolve().parent
POSTMORTEM = HERE.parent
BRIEF = POSTMORTEM / "monitor-placement-brief"
sys.path.insert(0, str(BRIEF))

import brief_lib as bl  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Sequence

DATA = HERE / "data"
LAT0, LON0 = bl.LAT0, bl.LON0
KM_PER_DEG, KM_PER_MI = bl.KM_PER_DEG, bl.KM_PER_MI
#: The Army's air line (kg/m³). The brief draws it for the 7% case, and so does this report.
LINE = bl.ARMY_AIR
UG = bl.UG
#: Lead airborne in the 7% case (kg), as the tracker reports it for ``ap42-floor``.
KG_7PCT = 219.11607685914024
#: Distances (miles) at which the report reads each run's path.
RINGS = (3, 5, 10, 20)
#: Bearings (degrees) searched for the path: every quarter degree from 150° to 300°.
BEARINGS = np.arange(150.0, 300.0, 0.25)
#: The common grid of the agreement maps (degrees).
GRID_LAT = np.arange(40.35, 40.95, 0.004)
GRID_LON = np.arange(-91.95, -91.10, 0.004)
#: EPA's sites that the report names: the continuous monitors and two filter sites.
XACT = ("AS01", "AS02", "AS03", "AS04")
FILTERS = ("AS06", "AS12")

# The groups of weather sources, in the order of the tables and figures.
REFERENCE = "References, not pooled"
ANALYZED = "Analyzed afterward"
AIRPORTS = "Turned to three airports"
ALL_STATIONS = "Turned to airports and road stations"
GROUPS = (REFERENCE, ANALYZED, AIRPORTS, ALL_STATIONS)


@dataclass(frozen=True)
class Source:
    """One weather source of the report: its key in ``measure.json``, label and group.

    ``pooled`` is False for a source that the pooled numbers and the agreement maps leave
    out. These are the references (the two maps as published and the HRRR as Open-Meteo
    served it) and the single tests of the steering.
    """

    key: str
    label: str
    group: str
    pooled: bool = True
    #: Sources that share a value count as one weather source in the pooled numbers.
    same_as: str = ""
    #: The one model option that the report keeps for a source, or "" for all of them.
    only: str = ""


#: The value of ``same_as`` for the sources on the HRRR: they share its errors.
HRRR = "hrrr"
SOURCES: tuple[Source, ...] = (
    Source(
        "army|army_fc",
        "Army's final ground map (5 µg/ft², 26% case), as published",
        REFERENCE,
        False,
    ),
    Source(
        "tracker|saved_fc_site",
        "Site's 9 a.m. map, as published (code of Nov. 25)",
        REFERENCE,
        False,
        only="251",
    ),
    Source("tracker|saved_an_hrrr", "Tracker, brief's run (Open-Meteo HRRR)", REFERENCE, False),
    Source(
        "tracker|an_hrrr", "Tracker, Open-Meteo HRRR (served Nov. 25, 6:51 p.m.)", REFERENCE, False
    ),
    Source("hysplit|hy_an", "HYSPLIT, NOAA ARL's archived HRRR", ANALYZED, same_as=HRRR),
    Source("tracker|now_hrrr0", "Tracker, HRRR analysis", ANALYZED, same_as=HRRR),
    Source("tracker|now_rap0", "Tracker, RAP analysis", ANALYZED),
    Source("tracker|now_era5", "Tracker, ERA5 reanalysis", ANALYZED),
    Source("tracker|obs_hrrr0_surface", "Tracker, HRRR, near-ground wind only", AIRPORTS, False),
    Source("tracker|obstri_hrrr0_turn", "Tracker, HRRR, triangle weights", AIRPORTS, False),
    Source("tracker|obs_hrrr0_turn", "Tracker, HRRR", AIRPORTS),
    Source("tracker|obs_rap0_turn", "Tracker, RAP", AIRPORTS),
    Source("tracker|obs_era5_turn", "Tracker, ERA5", AIRPORTS),
    Source("tracker|obsroad_hrrr0_turn", "Tracker, HRRR, road stations only", ALL_STATIONS, False),
    Source("tracker|obsnormpi_hrrr0_turn", "Tracker, HRRR, without RMPI4", ALL_STATIONS, False),
    Source("tracker|obsall_hrrr0_turn", "Tracker, HRRR", ALL_STATIONS),
    Source("tracker|obsall_rap0_turn", "Tracker, RAP", ALL_STATIONS),
    Source("tracker|obsall_era5_turn", "Tracker, ERA5", ALL_STATIONS),
)
#: Runs that the pooled numbers, the source ranges and the figures leave out: ``fine`` is
#: the run with the published settings again, on cells of about 0.17 km, for the values at
#: EPA's sites. The option shifts (Table 4) keep it, as the shift that the finer cells give.
NOT_OPTIONS = ("fine",)
#: Each model's run with the published settings, by model and by saved-field weather.
BASE_OPTION = {"tracker": "base", "hysplit": "251", "army": "ground5_26pct"}
BASE_SAVED = {"saved_fc_site": "251", "saved_an_hrrr": "251"}


def base_option(key: str) -> str:
    """Return the option name of a source's run with the published settings."""
    model, weather = key.split("|")
    return BASE_SAVED.get(weather, BASE_OPTION[model])


# ---------------------------------------------------------------- wind arithmetic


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


def flat_km(lat: float, lon: float) -> tuple[float, float]:
    """Return a point's kilometers east and north of the modeled source, flat-Earth."""
    east = (lon - LON0) * KM_PER_DEG * math.cos(math.radians(LAT0))
    return east, (lat - LAT0) * KM_PER_DEG


def barycentric(points: Sequence[tuple[float, float]]) -> list[float]:
    """Return the weights of three points (lat, lon) that give the modeled source.

    These are linear interpolation weights in a triangle. They add to one, and each is
    positive if the source is inside the triangle.
    """
    (x1, y1), (x2, y2), (x3, y3) = (flat_km(*p) for p in points)
    det = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
    w1 = ((y2 - y3) * (0 - x3) + (x3 - x2) * (0 - y3)) / det
    w2 = ((y3 - y1) * (0 - x3) + (x1 - x3) * (0 - y3)) / det
    return [w1, w2, 1 - w1 - w2]


def inverse_square(points: Sequence[tuple[float, float]]) -> list[float]:
    """Return weights in proportion to 1 / distance² from the modeled source, adding to one."""
    inv = [1 / math.hypot(*flat_km(*p)) ** 2 for p in points]
    return [x / sum(inv) for x in inv]


@dataclass(frozen=True)
class Report:
    """One wind report: station, time (UTC), place, direction (degrees) and speed (kt)."""

    station: str
    utc: str
    lat: float
    lon: float
    direction: float
    knots: float


def read_reports(asos: Path, rwis: Path) -> list[Report]:
    """Return the airports' and road stations' wind reports, without missing values.

    ``asos`` is the Iowa Environmental Mesonet's ASOS download (columns ``station``,
    ``valid``, ``lat``, ``lon``, ``drct``, ``sknt``). ``rwis`` is its road-weather
    download (``station``, ``obtime``, ``latitude``, ``longitude``, ``drct``, ``sknt``).
    """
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


# ---------------------------------------------------------------- the measure of a path


def ring_profile(lon: np.ndarray, lat: np.ndarray, field: np.ndarray, miles: float) -> np.ndarray:
    """Return a field along a circle around the modeled source, at each of ``BEARINGS``.

    The field is first smoothed by a Gaussian of one cell. It is then read by bilinear
    interpolation, as the brief's ``ring_peak`` reads it. Points off the field read 0.
    """
    d = miles * KM_PER_MI
    la = LAT0 + d * np.cos(np.radians(BEARINGS)) / KM_PER_DEG
    lo = LON0 + d * np.sin(np.radians(BEARINGS)) / (KM_PER_DEG * math.cos(math.radians(LAT0)))
    rows = (la - lat[0]) / (lat[1] - lat[0])
    cols = (lo - lon[0]) / (lon[1] - lon[0])
    out: np.ndarray = map_coordinates(gaussian_filter(field, 1.0), [rows, cols], order=1, cval=0.0)
    return out


def measure(
    lon: np.ndarray, lat: np.ndarray, field: np.ndarray, line: float
) -> dict[str, dict[str, float] | None]:
    """Return a run's path and its arc above ``line`` at each of ``RINGS``.

    ``path`` is the bearing of the highest value on the ring. ``from`` and ``to`` bound
    the run of bearings, through the path, where the value is at or above ``line``.
    ``center`` is the mean bearing of that arc, weighted by the value. A ring where the
    field stays under the line gives None.
    """
    out: dict[str, dict[str, float] | None] = {}
    for miles in RINGS:
        v = ring_profile(lon, lat, field, miles)
        if v.max() < line:
            out[str(miles)] = None
            continue
        i = int(np.argmax(v))
        above = v >= line
        lo_i = hi_i = i
        while lo_i > 0 and above[lo_i - 1]:
            lo_i -= 1
        while hi_i < len(v) - 1 and above[hi_i + 1]:
            hi_i += 1
        w = np.where(above, v, 0.0)
        s, c = (w * np.sin(np.radians(BEARINGS))).sum(), (w * np.cos(np.radians(BEARINGS))).sum()
        out[str(miles)] = {
            "path": float(BEARINGS[i]),
            "from": float(BEARINGS[lo_i]),
            "to": float(BEARINGS[hi_i]),
            "center": float(np.degrees(np.arctan2(s, c)) % 360),
        }
    return out


def footprint(lon: np.ndarray, lat: np.ndarray, field: np.ndarray, line: float) -> np.ndarray:
    """Return where a field is at or above ``line`` on the common grid, by bilinear reading."""
    glon, glat = np.meshgrid(GRID_LON, GRID_LAT)
    rows = (glat - lat[0]) / (lat[1] - lat[0])
    cols = (glon - lon[0]) / (lon[1] - lon[0])
    inside: np.ndarray = map_coordinates(field, [rows, cols], order=1, cval=0.0) >= line
    return inside


def value_at(lon: np.ndarray, lat: np.ndarray, field: np.ndarray, la: float, lo: float) -> float:
    """Return a field's value at one place, by bilinear reading."""
    rows, cols = [(la - lat[0]) / (lat[1] - lat[0])], [(lo - lon[0]) / (lon[1] - lon[0])]
    return float(map_coordinates(field, [rows, cols], order=1, cval=0.0)[0])


def cells_at(
    lon: np.ndarray, lat: np.ndarray, field: np.ndarray, la: float, lo: float
) -> dict[str, float]:
    """Return a field's value in the cell nearest to a place, and its 3 by 3 cells' range.

    At the edge of a cloud, the value at a place depends on the cells' size and on how the
    field is read. These values, with ``value_at``'s, show by how much.
    """
    i = int(np.clip(round((la - lat[0]) / (lat[1] - lat[0])), 0, len(lat) - 1))
    j = int(np.clip(round((lo - lon[0]) / (lon[1] - lon[0])), 0, len(lon) - 1))
    box = field[max(i - 1, 0) : i + 2, max(j - 1, 0) : j + 2]
    return {"nearest": float(field[i, j]), "low": float(box.min()), "high": float(box.max())}


def readings_at(v: dict[str, Any], site: str) -> dict[str, Any]:
    """Return a published run's highest 5-minute means at a site (µg/m³), read four ways.

    ``own`` and ``own_nearest`` are a bilinear reading and the nearest cell on the run's own
    cells (about 0.66 km for the tracker). ``fine`` and ``fine_nearest`` are the same on
    cells of about 0.17 km, where the run has them. ``low`` and ``high`` bound these four.
    ``fine_box`` (or ``own_box``, without fine cells) is the range of the 3 by 3 cells
    around the site: how much the value changes within about one cell.
    """
    cells = v["five_min_cells"][site]
    out: dict[str, Any] = {
        "own": v["five_min"][site],
        "own_nearest": cells["nearest"],
        "own_box": [cells["low"], cells["high"]],
    }
    if v["fine"]:
        fine = v["fine"]["five_min_cells"][site]
        out["fine"] = v["fine"]["five_min"][site]
        out["fine_nearest"] = fine["nearest"]
        out["fine_box"] = [fine["low"], fine["high"]]
    reads = [out[k] for k in ("own", "own_nearest", "fine", "fine_nearest") if k in out]
    out["low"], out["high"] = min(reads), max(reads)
    return out


def epa_sites() -> dict[str, tuple[float, float]]:
    """Return the latitude and longitude of EPA's sampling sites, from the brief's copy."""
    out = {}
    with (bl.DATA / "epa" / "epa_air_stations.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out[r["station_id"].replace("-", "")] = (float(r["lat"]), float(r["lon"]))
    return out


# ---------------------------------------------------------------- pooled numbers


def source_weights(sources: Sequence[Source]) -> dict[str, float]:
    """Return each source's share of a set of sources' pooled numbers. The shares add to 1.

    Each weather source has the same share. Sources with the same ``same_as`` split one
    share between them.
    """
    groups: dict[str, list[Source]] = {}
    for s in sources:
        groups.setdefault(s.same_as or s.key, []).append(s)
    return {s.key: 1 / len(groups) / len(group) for group in groups.values() for s in group}


def pool(
    runs: dict[str, list[dict[str, Any]]], sources: Sequence[Source], ring: str = "10"
) -> dict[str, Any] | None:
    """Return the paths of a set of sources at a ring: each published run's, and the range.

    ``published`` is each source's path with the published settings. ``lowest`` and
    ``highest`` are over all the sources' option runs. ``sources`` counts the sources with
    the same ``same_as`` as one. Runs with no path at the ring are left out. With three or
    four sources, the report gives these values and their range, not percentiles.
    """
    published: dict[str, float] = {}
    values: list[float] = []
    for s in sources:
        for r in runs.get(s.key, []):
            got = r["rings"][ring]
            if not got or r["option"] in NOT_OPTIONS:
                continue
            values.append(got["path"])
            if r["option"] == base_option(s.key):
                published[s.key] = got["path"]
    if not values:
        return None
    return {
        "sources": len({s.same_as or s.key for s in sources}),
        "runs": len(values),
        "published": published,
        "lowest": min(values),
        "highest": max(values),
    }
