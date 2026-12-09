"""Score each weather source's 10 m wind against the area's stations at 9 and 10 a.m.

Usage::

    python station_skill.py

The reports come from the postmortem's ``../data/station_vs_hrrr.json``: 18 airports and
3 road stations within about 84 miles. Each is the vector mean of the reports within 20
minutes of 15 or 16 UTC (9 or 10 a.m. CST). The analyses' winds at each station's point
are in ``data/skill/MODEL.json``. ERA5's come from Open-Meteo (``fetch.py``). The HRRR,
RAP and RTMA analyses' come from NOAA (``analyses.py``): the grid point nearest the
station. RTMA's analysis uses the stations' own reports, so its score is not an independent
test. The script needs no network.

It writes ``data/skill.json``: each model's mean direction error (model minus report,
degrees; positive is clockwise) and mean absolute error. It gives them for all stations,
for the stations within 16 miles of the plant and for the airports alone. Reports under 3 kt are
left out, because a light wind's direction is not steady.
"""

from __future__ import annotations

import csv
import json
import urllib.parse
from typing import Any

import plume_lib as pl

OBS = pl.POSTMORTEM / "data" / "station_vs_hrrr.json"
COORDS = pl.POSTMORTEM / "data" / "obs" / "station_coords.csv"
SKILL = pl.DATA / "skill"
#: Open-Meteo's name of each analysis that ``fetch.py`` gets from it. ``era5`` comes from
#: its archive service (``run_members.ARCHIVE``).
MODELS: dict[str, str | None] = {"era5": "era5"}
#: The models that come from the archive service.
ARCHIVE_MODELS = ("era5",)
#: The analyses that ``analyses.py`` gets from NOAA.
NOAA = ("hrrr0", "rap0", "rtma")
#: Every analysis that the script scores, in the order of the report's table.
SCORED = ("hrrr0", "rap0", "era5", "rtma")
#: The lightest report (kt) that the scores use.
MIN_KT = 3.0
#: The distance (miles) of the near stations.
NEAR_MI = 16.0
#: The farthest (degrees) that Open-Meteo's point may be from the station.
MAX_OFFSET_DEG = 0.2


def stations() -> list[dict[str, Any]]:
    """Return the reports at 15 and 16 UTC, from the postmortem's file."""
    rows: list[dict[str, Any]] = json.loads(OBS.read_text(encoding="utf-8"))["stations"]
    return rows


def places() -> dict[str, tuple[float, float]]:
    """Return each station's latitude and longitude, sorted by name, as the requests use."""
    with COORDS.open(encoding="utf-8") as fh:
        coords = {r["station"]: (float(r["lat"]), float(r["lon"])) for r in csv.DictReader(fh)}
    names = sorted({r["station"] for r in stations()})
    return {n: coords[n] for n in names}


def url(model: str) -> str:
    """Return the Open-Meteo request for one model's 10 m wind at every station on Nov. 25."""
    pts = places().values()
    query: dict[str, str] = {
        "latitude": ",".join(f"{la:.4f}" for la, _ in pts),
        "longitude": ",".join(f"{lo:.4f}" for _, lo in pts),
        "start_date": "2026-11-25",
        "end_date": "2026-11-25",
        "hourly": "wind_direction_10m,wind_speed_10m",
        "wind_speed_unit": "kn",
        "timezone": "GMT",
    }
    name = MODELS[model]
    if name is not None:
        query["models"] = name
    if model in ARCHIVE_MODELS:
        return "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(
            query, safe=","
        )
    return "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(query, safe=",")


def model_winds(model: str) -> dict[str, dict[str, list[float]]]:
    """Return a model's hourly 10 m wind at each station, from its saved answer.

    Open-Meteo answers with one point for each requested point, in the same order. The
    function checks that each point is near its station.
    """
    answer = json.loads((SKILL / f"{model}.json").read_text(encoding="utf-8"))
    out = {}
    for (name, (la, lo)), point in zip(places().items(), answer, strict=True):
        if max(abs(point["latitude"] - la), abs(point["longitude"] - lo)) > MAX_OFFSET_DEG:
            msg = f"{model}: the point for {name} is not near the station"
            raise ValueError(msg)
        out[name] = point["hourly"]
    return out


def score(errors: list[float]) -> dict[str, float]:
    """Return the number, mean error and mean absolute error of direction errors."""
    n = len(errors)
    return {"n": n, "mean": sum(errors) / n, "mean_abs": sum(abs(e) for e in errors) / n}


def skill() -> dict[str, Any]:
    """Return each model's direction errors at the stations, by station set."""
    reports = [r for r in stations() if r["obs_kt"] >= MIN_KT]
    subsets = {
        "all": lambda _r: True,
        "near": lambda r: r["miles"] <= NEAR_MI,
        "airports": lambda r: not r["station"].startswith("R"),
    }
    out: dict[str, Any] = {"min_kt": MIN_KT, "near_mi": NEAR_MI, "models": {}}
    for model in SCORED:
        winds = model_winds(model)
        errors = []
        for r in reports:
            got = winds[r["station"]]["wind_direction_10m"][r["hour_utc"]]
            errors.append((r, pl.turn(got, r["obs_dir"])))
        out["models"][model] = {
            k: score([e for r, e in errors if keep(r)]) for k, keep in subsets.items()
        }
    out["stations"] = {
        k: len({r["station"] for r in reports if keep(r)}) for k, keep in subsets.items()
    }
    return out


def main() -> None:
    """Write ``data/skill.json`` and print the scores."""
    got = skill()
    pl.DATA.joinpath("skill.json").write_text(json.dumps(got, indent=1) + "\n")
    for model, sets in got["models"].items():
        line = "  ".join(
            f"{k} {v['mean']:+5.1f} ({v['mean_abs']:4.1f}, n={v['n']})" for k, v in sets.items()
        )
        print(f"{model:6s} {line}")


if __name__ == "__main__":
    main()
