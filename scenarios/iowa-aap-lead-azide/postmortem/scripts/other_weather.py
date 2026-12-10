"""Measure the tracker's runs on other weather and with a higher cloud top, for the brief.

Usage (from this folder)::

    python other_weather.py OTHER_DIR EPA_DIR ../monitor-placement-brief/data > \
        ../data/other_weather.json

The brief's reruns use one analysis of the day's weather, the HRRR's. Two other analyses
cover the plant: NOAA's RAP (hour 0 of each hourly run) and ECMWF's ERA5 reanalysis. The
brief's lower-cloud tests also have a counterpart above the published top: Church's
(1969) height with no cut for the earth that covers the magazines, 501.8 m
(``--church-factor 1.0``; the published top is half of it).

No publicly released wind data from the plant is available at this time. So the brief
also turns each analysis to the winds that stations near the plant reported
(``turn_weather.py``). One set of stations is the three airports around the plant, and
the other adds two road stations.

OTHER_DIR holds nine runs of the lowest case (7% airborne) that ``step_run.py`` made on
the brief's fine cells (``--grid 600 --extent-km 50``; ``reproduce.sh``):

- ``rap_251``: the RAP analysis (``step_run.py rap``);
- ``era5_251``: ERA5 (``step_run.py era5``);
- ``an_502``: the HRRR analysis with the top at 501.8 m (``step_run.py analysis``);
- ``SET_KEY_251``: the HRRR analysis, the RAP or ERA5 (KEY ``hrrr``, ``rap`` or ``era5``),
  turned to the set of stations SET (``airports`` or ``five``). The weather is
  ``OTHER_DIR/turned/SET_KEY.json``.

For each run, the script prints the measures of ``short_peaks.at_site`` at EPA's sites. At
the continuous monitors it also prints the lowest and highest 5-minute mean over the 3 x 3
cells around each one. It also prints the 10 m wind at the plant at 9 and 10 a.m. CST (15
and 16 UTC) in each weather file, analyzed or turned.

It writes each run's highest hourly mean air at the ground, cut to the brief's map as
``sensitivity.py`` cuts its fields, to ``other_weather_fields.npz`` in the brief's data
folder (BRIEF_DATA). The arrays are ``NAME_lat``, ``NAME_lon`` and ``NAME_air`` (kg/m³),
with NAME as above.

References
----------
Church (1969), as given by Homann and Aluzzi (2014), HotSpot 3.0 user's guide.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import low_top
import numpy as np
import sensitivity
import short_peaks

if TYPE_CHECKING:
    import lib

HERE = Path(__file__).resolve().parent
#: The runs in OTHER_DIR: the weather they ran on and the cloud top (m).
RUNS: dict[str, dict[str, Any]] = {
    "rap_251": {"weather": "rap", "top_m": 250.9},
    "era5_251": {"weather": "era5", "top_m": 250.9},
    "an_502": {"weather": "hrrr", "top_m": 501.8},
    **{
        f"{s}_{k}_251": {"weather": f"{s}_{k}", "turned_to": s, "top_m": 250.9}
        for s in ("airports", "five")
        for k in ("hrrr", "rap", "era5")
    },
}
#: The saved weather of each analysis (the HRRR's is the brief's own)
WEATHER = {
    "hrrr": HERE.parent / "data" / "met_hrrr_asof_20261126_0051Z.json",
    "rap": HERE.parent / "data" / "met_rap_hour0.json",
    "era5": HERE.parent / "data" / "met_era5.json",
}
PLANT = "latitude=40.8255&longitude=-91.2665&"
HOURS_UTC = ("15", "16")
#: The continuous monitors, where the 5-minute mean is also given over the cells around
XACT = ("AS01", "AS02", "AS03", "AS04")


def wind_at_plant(path: Path) -> dict[str, dict[str, float]]:
    """Return the 10 m wind (direction it blows from, and m/s) at the plant at 15 and 16 UTC.

    The value is the reply to the tracker's request for the plant's point.
    """
    saved = json.loads(path.read_text(encoding="utf-8"))
    reply = next(v for k, v in saved.items() if PLANT in k)
    hourly = reply["hourly"]
    out = {}
    for hour in HOURS_UTC:
        i = hourly["time"].index(f"2026-11-25T{hour}:00")
        out[hour] = {
            "from": float(hourly["wind_direction_10m"][i]),
            "ms": float(hourly["wind_speed_10m"][i]),
        }
    return out


def five_min_around(
    f: lib.Fields, steps: np.ndarray, dt: float, lat: float, lon: float
) -> list[float]:
    """Return the lowest and highest 5-minute mean in the 3 x 3 cells around a point, µg/m³."""
    j = round((lat - f.lat[0]) / (f.lat[1] - f.lat[0]))
    i = round((lon - f.lon[0]) / (f.lon[1] - f.lon[0]))
    n = round(5 * 60 / dt)
    got = [
        short_peaks.running_max(steps[:, j + a, i + b], n) * short_peaks.UG
        for a in (-1, 0, 1)
        for b in (-1, 0, 1)
    ]
    return [min(got), max(got)]


def main(args: list[str]) -> None:
    """Print the measures as JSON and write the fields."""
    folder, epa, brief_data = Path(args[0]), Path(args[1]), Path(args[2])
    with (epa / "epa_air_stations.csv").open() as fh:
        sites = {
            r["station_id"].replace("-", ""): (float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(fh)
        }
    out: dict[str, Any] = {"step_s": None, "runs": {}}
    fields: dict[str, np.ndarray] = {}
    for name, about in RUNS.items():
        f, steps, dt = short_peaks.steps_at_sources(folder, name)
        out["step_s"] = dt
        at = {s: short_peaks.at_site(f, steps, dt, *sites[s]) for s in short_peaks.SITES}
        for s in XACT:
            at[s]["five_min_around_ugm3"] = five_min_around(f, steps, dt, *sites[s])
        out["runs"][name] = {**about, "sites": at}
        c = sensitivity.window(f, low_top.worst_hour(f))
        fields |= {f"{name}_lat": c["lat"], f"{name}_lon": c["lon"], f"{name}_air": c["field"]}
    files = WEATHER | {
        r["weather"]: folder / "turned" / f"{r['weather']}.json"
        for r in RUNS.values()
        if "turned_to" in r
    }
    out["wind_at_plant"] = {k: wind_at_plant(p) for k, p in files.items()}
    np.savez_compressed(brief_data / "other_weather_fields.npz", **fields)  # type: ignore[arg-type]
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
