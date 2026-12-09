"""Turn NOAA's HRRR and RAP analyses into weather files that the tracker reads.

Usage (from the repository root; needs the network)::

    python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/analyses.py OUT_DIR
    python3 .../analyses.py OUT_DIR --only rap0

The tracker gets its weather from Open-Meteo. For past days, Open-Meteo serves most models
as the first hours of each forecast run, put one after the other. Those hours are short
forecasts. This script uses hour 0 of each run, the analysis: the state that the model
fits to the measurements of that hour. NOAA keeps these files on Amazon's open data
service:

- HRRR, 3 km (``hrrr0``): the file ``wrfprsf00``, which has the surface fields and the
  pressure levels;
- RAP, 13 km (``rap0``): the files ``awp130pgrbf00`` and, for the sunshine,
  ``awp130bgrbf00``;
- MRMS: the hourly rain total from radar and rain gauges (pass 2). Hour 0 of a model run
  has no rain total, so both analyses take their rain from MRMS. Each grid point gets
  the mean of MRMS's 1 km cells within half a model grid step;
- RTMA, 2.5 km (``rtma``): the analysis of the 10 m wind, for the station check only.

For each hour of Nov. 25 and 26 (UTC), the script gets only the fields that it needs, by
their byte ranges in each file's ``.idx`` list. It takes each field at the grid point
nearest to each point that the tracker asks for. It turns the winds from the grid's axes
to east and north. The ground height of each point is the model's own (``HGT`` at the
surface), so the pressure levels' heights above ground agree with the model.

The tracker makes the requests itself, in one run with the site's settings
(``run_members.BASE``) and ``--weather-model ncep_hrrr_conus``. The script answers each
request from the analysis. Thus the weather file has the request addresses of the
tracker's HRRR requests, and the tracker reads it with downloads off. The size of the
tracker's wind grid comes from the 10 m wind at the plant, so a first pass gets that wind.

The script writes, under ``OUT_DIR``:

- ``weather/now_KEY.json``: the tracker's weather file of each analysis;
- ``skill/KEY.json``: the 10 m wind at the stations of ``station_skill.py``, in knots,
  for ``hrrr0``, ``rap0`` and ``rtma``.

It keeps no GRIB files. It takes about 10 minutes and downloads about 2.5 GB.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import math
import os
import sys
import tempfile
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import grib2
import run_members as rm
import station_skill

sys.path.insert(0, str(rm.ROOT))
from dispersal import met

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

AGENT = {"User-Agent": "plume-direction-report/1.0"}
#: The hours of the weather files (UTC): Nov. 25 and 26, as the tracker asks for them.
FIRST = dt.datetime(2026, 11, 25, tzinfo=dt.timezone.utc)
HOURS = tuple(FIRST + dt.timedelta(hours=h) for h in range(48))
#: The hours that the first pass needs: the run, 9 a.m. to 6 p.m. CST.
RUN_HOURS = HOURS[15:25]
#: The hours of the station files: Nov. 25 (UTC), as ``station_skill.url`` asks.
SKILL_HOURS = HOURS[:24]
#: The pressure levels (hPa) that the analyses give.
LEVELS = (1000, 975, 950, 925, 900, 850, 800, 700)
KT = 0.514444  # m/s per knot
#: The tracker's name of the weather model whose requests the files answer.
REQUEST_MODEL = "ncep_hrrr_conus"
MRMS = (
    "https://noaa-mrms-pds.s3.amazonaws.com/CONUS/MultiSensor_QPE_01H_Pass2_00.00/"
    "{t:%Y%m%d}/MRMS_MultiSensor_QPE_01H_Pass2_00.00_{t:%Y%m%d-%H%M%S}.grib2.gz"
)
#: The fields of each analysis: the tracker's short name, then the field in the .idx list.
SURFACE = {
    "u10": "UGRD:10 m above ground",
    "v10": "VGRD:10 m above ground",
    "u80": "UGRD:80 m above ground",
    "v80": "VGRD:80 m above ground",
    "t2": "TMP:2 m above ground",
    "cloud": "TCDC:entire atmosphere",
    "blh": "HPBL:surface",
    "ground": "HGT:surface",
}
ALOFT = {
    **{f"u{p}": f"UGRD:{p} mb" for p in LEVELS},
    **{f"v{p}": f"VGRD:{p} mb" for p in LEVELS},
    **{f"z{p}": f"HGT:{p} mb" for p in LEVELS},
}
SUN = {"sw": "DSWRF:surface"}
WIND_10M = {k: SURFACE[k] for k in ("u10", "v10")}


@dataclass(frozen=True)
class Analysis:
    """One analysis: its files (address of each, by hour) and the fields from each file."""

    key: str
    label: str
    files: tuple[tuple[str, dict[str, str]], ...]
    #: The model's grid step (km), for the rain mean.
    step_km: float


def _hrrr(t: dt.datetime) -> str:
    return f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{t:%Y%m%d}/conus/hrrr.t{t:%H}z.wrfprsf00.grib2"


def _rap(kind: str) -> Callable[[dt.datetime], str]:
    def url(t: dt.datetime) -> str:
        return f"https://noaa-rap-pds.s3.amazonaws.com/rap.{t:%Y%m%d}/rap.t{t:%H}z.awp130{kind}grbf00.grib2"

    return url


def _rtma(t: dt.datetime) -> str:
    return f"https://noaa-rtma-pds.s3.amazonaws.com/rtma2p5.{t:%Y%m%d}/rtma2p5.t{t:%H}z.2dvaranl_ndfd.grb2_wexp"


URLS: dict[str, Callable[[dt.datetime], str]] = {
    "hrrr": _hrrr,
    "rap_p": _rap("p"),
    "rap_b": _rap("b"),
    "rtma": _rtma,
}
ANALYSES = {
    "hrrr0": Analysis("hrrr0", "HRRR analysis", (("hrrr", {**SURFACE, **ALOFT, **SUN}),), 3.0),
    "rap0": Analysis(
        "rap0", "RAP analysis", (("rap_p", {**SURFACE, **ALOFT}), ("rap_b", SUN)), 13.5
    ),
}
RTMA = Analysis("rtma", "RTMA", (("rtma", WIND_10M),), 2.5)


def get(url: str, first: int | None = None, last: int | None = None) -> bytes:
    """Return a file, or its bytes from ``first`` to ``last`` (both counted; None: to the end)."""
    headers = dict(AGENT)
    if first is not None:
        headers["Range"] = f"bytes={first}-{'' if last is None else last}"
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 - fixed https URLs
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=120) as r:  # noqa: S310
                data: bytes = r.read()
        except OSError:  # noqa: PERF203 - a retry needs the try in the loop
            if attempt == 3:
                raise
        else:
            return data
    raise RuntimeError(url)  # pragma: no cover - the loop returns or raises


def byte_ranges(index: str, wanted: Iterable[str]) -> dict[str, tuple[int, int | None, int]]:
    """Return each wanted field's message: its first and last byte, and its place in it.

    ``index`` is a file's ``.idx`` list. A line is ``N:OFFSET:d=DATE:NAME:LEVEL:anl:``. Two
    fields can share a message (``N.1`` and ``N.2``), so the place is 0 or 1.
    """
    rows = [line.split(":") for line in index.splitlines() if line.strip()]
    offsets = sorted({int(r[1]) for r in rows})
    out = {}
    for want in wanted:
        hits = [r for r in rows if f"{r[3]}:{r[4]}" == want and r[5] == "anl"]
        if len(hits) != 1:
            raise ValueError(f"{want}: {len(hits)} analysis fields in the list")
        r = hits[0]
        start = int(r[1])
        after = [o for o in offsets if o > start]
        part = int(r[0].split(".")[1]) - 1 if "." in r[0] else 0
        out[want] = (start, after[0] - 1 if after else None, part)
    return out


@dataclass(frozen=True)
class Point:
    """A point that the tracker asks for, as its request writes it, and its grid cell."""

    lat: float
    lon: float


def _hour_values(analysis: Analysis, t: dt.datetime, points: list[Point]) -> dict[str, list[float]]:
    """Return each field of one hour at every point; winds turned to east and north."""
    out: dict[str, list[float]] = {}
    for tag, fields in analysis.files:
        url = URLS[tag](t)
        ranges = byte_ranges(get(url + ".idx").decode(), fields.values())
        for name, want in fields.items():
            first, last, part = ranges[want]
            field = grib2.fields(get(url, first, last))[part]
            if want.startswith(("UGRD", "VGRD")):
                expect = 2 if want.startswith("UGRD") else 3
                if (field.category, field.number) != (2, expect):
                    raise ValueError(f"{url}: {want} is not a wind field")
            cells = [field.grid.index(p.lat, p.lon) for p in points]
            out[name] = [float(field.values[c]) for c in cells]
            if name == "u10":
                out["_turn"] = [field.grid.turn(p.lon) for p in points]
                out["_lat"] = [field.grid.latlon(*c)[0] for c in cells]
                out["_lon"] = [field.grid.latlon(*c)[1] for c in cells]
    for u_name in [n for n in out if n.startswith("u")]:
        v_name = "v" + u_name[1:]
        pairs = zip(out[u_name], out[v_name], out["_turn"], strict=True)
        east_north = [grib2.earth_wind(u, v, a) for u, v, a in pairs]
        out[u_name] = [e for e, _ in east_north]
        out[v_name] = [n for _, n in east_north]
    return out


def _rain(t: dt.datetime, points: list[Point], half_deg: float) -> list[float]:
    """Return MRMS's rain total (mm) of the hour that ends at ``t`` at each point."""
    field = grib2.fields(gzip.decompress(get(MRMS.format(t=t))))[0]
    if (field.category, field.number) != (6, 37):
        raise ValueError("the MRMS file is not the hourly rain total")
    field.values[field.values < 0] = math.nan  # -3: no radar coverage
    return [field.box_mean(p.lat, p.lon, half_deg) for p in points]


def extract(
    analysis: Analysis, points: list[Point], hours: tuple[dt.datetime, ...], *, rain: bool
) -> dict[str, Any]:
    """Return every field of an analysis at the points, by hour; NaN where it is missing."""

    def one(t: dt.datetime) -> dict[str, list[float]]:
        values = _hour_values(analysis, t, points)
        if rain:
            values["rain"] = _rain(t, points, 0.5 * analysis.step_km / 111.2)
        print(f"{analysis.key} {t:%Y-%m-%d %H} UTC", flush=True)
        return values

    with ThreadPoolExecutor(4) as ex:
        by_hour = dict(zip(hours, ex.map(one, hours), strict=True))
    return {"hours": by_hour, "points": points}


def _direction(u: float, v: float) -> float:
    """Return the direction (degrees, from) of a wind with east and north components."""
    return round(math.degrees(math.atan2(-u, -v)) % 360.0, 1)


def _clean(x: float, digits: int) -> float | None:
    return None if x is None or math.isnan(x) else round(x, digits)


def _series(table: dict[str, Any], name: str, i: int) -> list[float | None]:
    """Return one tracker variable of point ``i`` for the 48 hours, in its units."""
    out: list[float | None] = []
    for t in HOURS:
        row = table["hours"].get(t)
        if row is None:
            out.append(None)
            continue
        out.append(_variable(row, name, i))
    return out


def _variable(row: dict[str, list[float]], name: str, i: int) -> float | None:
    """Return one tracker variable of point ``i`` from one hour's fields."""
    if name.startswith(("wind_speed_", "wind_direction_")):
        level = name.rsplit("_", 1)[1]
        key = level.removesuffix("hPa").removesuffix("m")
        if f"u{key}" not in row:
            return None
        u, v = row[f"u{key}"][i], row[f"v{key}"][i]
        if name.startswith("wind_speed_"):
            return _clean(math.hypot(u, v), 2)
        return None if math.isnan(u + v) else _direction(u, v)
    if name.startswith("geopotential_height_"):
        key = "z" + name.rsplit("_", 1)[1].removesuffix("hPa")
        return _clean(row[key][i], 1) if key in row else None
    simple = {
        "temperature_2m": ("t2", -273.15, 2),
        "cloud_cover": ("cloud", 0.0, 1),
        "shortwave_radiation": ("sw", 0.0, 1),
        "boundary_layer_height": ("blh", 0.0, 1),
        "precipitation": ("rain", 0.0, 2),
    }
    if name not in simple:
        raise KeyError(f"the analysis has no {name}")
    field, add, digits = simple[name]
    if field not in row:
        return None
    return _clean(row[field][i] + add, digits)


UNITS = {
    "time": "iso8601",
    "wind_speed": "m/s",
    "wind_direction": "°",
    "geopotential_height": "m",
    "temperature_2m": "°C",
    "cloud_cover": "%",
    "shortwave_radiation": "W/m²",
    "boundary_layer_height": "m",
    "precipitation": "mm",
}


def _unit(name: str) -> str:
    for prefix, unit in UNITS.items():
        if name.startswith(prefix):
            return unit
    raise KeyError(name)


def answer(url: str, table: dict[str, Any]) -> dict[str, Any] | list[dict[str, Any]]:
    """Return the reply to one of the tracker's requests, in Open-Meteo's layout."""
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    lats = [float(x) for x in query["latitude"].split(",")]
    lons = [float(x) for x in query["longitude"].split(",")]
    if query.get("wind_speed_unit") != "ms" or query.get("timezone") != "GMT":
        raise ValueError(f"unexpected request: {url}")
    if (query["start_date"], query["end_date"]) != ("2026-11-25", "2026-11-26"):
        raise ValueError(f"unexpected dates: {url}")
    index = {(round(p.lat, 4), round(p.lon, 4)): i for i, p in enumerate(table["points"])}
    names = query["hourly"].split(",")
    replies = []
    for la, lo in zip(lats, lons, strict=True):
        i = index.get((round(la, 4), round(lo, 4)))
        if i is None:
            raise LookupError(f"{la}, {lo} was not extracted")
        first = table["hours"][min(table["hours"])]
        hourly: dict[str, list[Any]] = {"time": [f"{t:%Y-%m-%dT%H:%M}" for t in HOURS]}
        hourly.update({n: _series(table, n, i) for n in names})
        replies.append(
            {
                "latitude": round(first["_lat"][i], 5),
                "longitude": round(first["_lon"][i], 5),
                "generationtime_ms": 0.0,
                "utc_offset_seconds": 0,
                "timezone": "GMT",
                "timezone_abbreviation": "GMT",
                "elevation": round(first["ground"][i], 1),
                "hourly_units": {"time": "iso8601", **{n: _unit(n) for n in names}},
                "hourly": hourly,
            }
        )
    return replies[0] if len(replies) == 1 else replies


class _Stop(BaseException):
    """Stop the tracker's run.

    The tracker tries a request again with fewer variables, or another source, after an
    ``Exception``. So a problem in an answer must not be one: the run must stop.
    """


class _GridAsked(_Stop):
    """The tracker asked for its grid; the first pass stops there."""

    def __init__(self, url: str) -> None:
        super().__init__(url)
        self.url = url


def _points_of(url: str) -> list[Point]:
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    lats = [float(x) for x in query["latitude"].split(",")]
    lons = [float(x) for x in query["longitude"].split(",")]
    return [Point(a, b) for a, b in zip(lats, lons, strict=True)]


def run_tracker(fetch: Callable[[str], Any], cache: Path) -> None:
    """Run the tracker with the site's settings; ``fetch`` answers its weather requests."""
    import puff_dispersal  # noqa: PLC0415 - from the checkout, after its path is set

    def http_json(url: str, timeout: float = 60, tries: int = 4) -> Any:  # noqa: ANN401, ARG001
        try:
            data = fetch(url)
        except Exception as e:
            raise _Stop(f"{e} ({url})") from e
        if met.MET_CACHE["path"]:
            met._cache_lookup(url)  # noqa: SLF001 - loads the file once
            met._cache_store(url, data)  # noqa: SLF001
        return data

    saved = met.http_json, met.MET_CACHE["path"], met.MET_CACHE["data"]
    met.http_json = http_json
    met.MET_CACHE["path"] = met.MET_CACHE["data"] = None
    env = os.environ.pop(met.CACHE_ONLY_ENV, None)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "run.html"
            argv = [*rm.BASE, *rm.model_args("hrrr", rm.AN_ASOF), "--met-cache", str(cache)]
            puff_dispersal.main([*argv, "-o", str(page)])
    finally:
        met.http_json, met.MET_CACHE["path"], met.MET_CACHE["data"] = saved
        if env is not None:
            os.environ[met.CACHE_ONLY_ENV] = env


def grid_points(analysis: Analysis) -> list[Point]:
    """Return the points of the tracker's grid request for an analysis (the first pass)."""
    plant = Point(*(float(x) for x in rm.BASE[1:4:2]))
    probe = extract(
        Analysis(analysis.key, analysis.label, _with_ground(analysis), analysis.step_km),
        [plant],
        RUN_HOURS,
        rain=False,
    )

    def fetch(url: str) -> Any:  # noqa: ANN401
        if len(_points_of(url)) > 1:
            raise _GridAsked(url)
        return answer(url, probe)

    with tempfile.TemporaryDirectory() as tmp:
        try:
            run_tracker(fetch, Path(tmp) / "probe.json")
        except _GridAsked as asked:
            return [plant, *_points_of(asked.url)]
    raise RuntimeError("the tracker made no grid request")


def _with_ground(analysis: Analysis) -> tuple[tuple[str, dict[str, str]], ...]:
    """Return the first file of an analysis with only the 10 m wind and ground height."""
    tag, _ = analysis.files[0]
    return ((tag, {**WIND_10M, "ground": SURFACE["ground"]}),)


def mark(analysis: Analysis, dest: Path) -> None:
    """Add a note to a weather file on where its values come from.

    The file's addresses are Open-Meteo's, because the tracker asks with them. So the note
    says that every answer is this script's, from NOAA's archive.
    """
    data = json.loads(dest.read_text(encoding="utf-8"))
    data["__made_from__"] = {
        "values": (
            f"NOAA's {analysis.label}: hour 0 of each hourly run, from NOAA's archive on "
            "Amazon's open data service. The hourly rain is MRMS's (pass 2)."
        ),
        "by": "analyses.py",
        "addresses": "Open-Meteo's, as the tracker asks; no answer comes from Open-Meteo.",
    }
    dest.write_text(json.dumps(data) + "\n", encoding="utf-8")


def weather(analysis: Analysis, dest: Path) -> dict[str, Any]:
    """Write an analysis' weather file for the tracker; return the extracted table."""
    points = grid_points(analysis)
    points += [Point(*p) for p in station_skill.places().values()]
    table = extract(analysis, points, HOURS, rain=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    run_tracker(lambda url: answer(url, table), dest)
    mark(analysis, dest)
    print(f"{dest}: {dest.stat().st_size:,} bytes")
    return table


def skill(table: dict[str, Any], dest: Path) -> None:
    """Write the 10 m wind (knots) at the stations, as ``station_skill`` reads it."""
    index = {(round(p.lat, 4), round(p.lon, 4)): i for i, p in enumerate(table["points"])}
    out = []
    for la, lo in station_skill.places().values():
        i = index[(round(la, 4), round(lo, 4))]
        speed, direction = [], []
        for t in SKILL_HOURS:
            row = table["hours"][t]
            u, v = row["u10"][i], row["v10"][i]
            speed.append(_clean(math.hypot(u, v) / KT, 1))
            direction.append(None if math.isnan(u + v) else round(_direction(u, v)))
        first = table["hours"][SKILL_HOURS[0]]
        out.append(
            {
                "latitude": round(first["_lat"][i], 5),
                "longitude": round(first["_lon"][i], 5),
                "hourly_units": {
                    "time": "iso8601",
                    "wind_direction_10m": "°",
                    "wind_speed_10m": "kn",
                },
                "hourly": {
                    "time": [f"{t:%Y-%m-%dT%H:%M}" for t in SKILL_HOURS],
                    "wind_direction_10m": direction,
                    "wind_speed_10m": speed,
                },
            }
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out) + "\n", encoding="utf-8")
    print(f"{dest}: {dest.stat().st_size:,} bytes")


def main(argv: list[str] | None = None) -> None:
    """Write the weather and station files of the analyses into the folder given."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", type=Path, help="a new folder")
    p.add_argument("--only", default="", help="analyses to get (hrrr0, rap0, rtma), with commas")
    args = p.parse_args(argv)
    only = [k for k in args.only.split(",") if k]
    out = args.out.resolve()
    for key, analysis in ANALYSES.items():
        if not only or key in only:
            table = weather(analysis, out / "weather" / f"now_{key}.json")
            skill(table, out / "skill" / f"{key}.json")
    if not only or RTMA.key in only:
        stations = [Point(*p) for p in station_skill.places().values()]
        skill(extract(RTMA, stations, SKILL_HOURS, rain=False), out / "skill" / "rtma.json")


if __name__ == "__main__":
    main()
