#!/usr/bin/env python3
"""Score a HYSPLIT run of TURBULENCE.md's Check 2 in the same way as the model's maps.

    python3 tools/score_hysplit.py MAP.html RUN_DIR [RUN_DIR ...] [--into SCORES.json]

Each RUN_DIR holds a run's ``CONTROL`` and its ``cdump``. MAP.html is one of the model's
maps of the same case (``tools/four_day_hysplit.py`` writes them). The script samples
HYSPLIT on the grid of that map. It adds HYSPLIT's concentrations over the particle sizes.
At the center of each map cell, it takes the value of the HYSPLIT cell that the center
falls in. Air is HYSPLIT's 0-10 m layer.

The script prints a JSON object of each run's numbers, by the name of the run's folder, or
adds it to the object in ``--into``. The numbers are in the order of
``four_day_hysplit.METRICS``:

- the highest hourly mean on the map in hours 1, 2, 3 and 5 (ug/m3);
- the farthest an hourly mean in hours 1-5 reached DOE PAC-1 (mi);
- the farthest the ground reached 100, 40 and 5 ug/ft2 after 5 hours (mi);
- the lead deposited in 5 hours over HYSPLIT's whole grid (lb).

HYSPLIT writes each hour's deposition, so the ground is their sum. It gives each vertical
line source (two release points) the full emission rate. Thus the script divides its
fields by the number of lines. The monitor-placement analysis's ``cdump.py`` reads the
file format.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "scenarios" / "iowa-aap-lead-azide"
sys.path[:0] = [str(SCENARIO), str(SCENARIO / "postmortem" / "scripts")]

import cdump  # noqa: E402
import forecast_summary as fs  # noqa: E402

if TYPE_CHECKING:
    from dispersal.types import FloatArray

#: HYSPLIT's level for the air near the ground: the 0-10 m layer.
AIR_LEVEL = 10
#: The hours whose peak air is scored, and the hours of the run.
PEAK_HOURS = (1, 2, 3, 5)
HOURS = 5
#: Earth's radius as this script measures HYSPLIT's cells (km per degree of latitude).
KM_PER_DEG = fs.KM_PER_DEG_LAT


def release(control: str) -> tuple[datetime, int]:
    """Return a CONTROL file's start time (UTC) and number of release points."""
    lines = control.split("\n")
    yy, mo, dd, hh, mi = (int(x) for x in lines[0].split())
    return datetime(2000 + yy, mo, dd, hh, mi, tzinfo=timezone.utc), int(lines[1])


def hourly(run: Path) -> tuple[cdump.Header, dict[int, FloatArray], dict[int, FloatArray]]:
    """Return a run's header, and its air (kg/m3) and ground (kg/m2) after each hour."""
    start, points = release((run / "CONTROL").read_text())
    scale = 2 / points  # HYSPLIT gives every vertical line source the full emission rate
    reader = cdump.Reader(run / "cdump")
    h = reader.header
    air: dict[int, FloatArray] = {}
    ground: dict[int, FloatArray] = {}
    total = np.zeros((len(h.lat), len(h.lon)))
    for end, fields in reader.periods():
        yy, mo, dd, hh, mi = end
        t = datetime(2000 + yy, mo, dd, hh, mi, tzinfo=timezone.utc)
        hour = round((t - start).total_seconds() / 3600)
        total = total + fields[0] * scale
        air[hour] = fields[AIR_LEVEL].astype(float) * scale
        ground[hour] = total
    return h, air, ground


def on_map(d: dict[str, Any], h: cdump.Header, field: FloatArray) -> FloatArray:
    """Return a HYSPLIT field at the center of each map cell (ny, nx; north first)."""
    g = d["grid"]
    lat = g["north"] - (np.arange(g["ny"]) + 0.5) / g["ny"] * (g["north"] - g["south"])
    lon = g["west"] + (np.arange(g["nx"]) + 0.5) / g["nx"] * (g["east"] - g["west"])
    j = np.rint((lat - h.lat[0]) / (h.lat[1] - h.lat[0])).astype(int)
    i = np.rint((lon - h.lon[0]) / (h.lon[1] - h.lon[0])).astype(int)
    jj, ii = np.meshgrid(j, i, indexing="ij")
    inside = (jj >= 0) & (jj < len(h.lat)) & (ii >= 0) & (ii < len(h.lon))
    out = np.zeros(jj.shape)
    out[inside] = field[jj[inside], ii[inside]]
    return out


def deposited_kg(h: cdump.Header, ground: FloatArray) -> float:
    """Return the lead on HYSPLIT's whole grid (kg) from its ground field (kg/m2)."""
    dy = (h.lat[1] - h.lat[0]) * KM_PER_DEG * 1000
    dx = (h.lon[1] - h.lon[0]) * KM_PER_DEG * 1000 * np.cos(np.radians(h.lat))
    return float((ground * (dx * dy)[:, None]).sum())


def metrics(d: dict[str, Any], run: Path) -> list[float]:
    """Return a run's numbers, scored on map ``d``'s grid."""
    h, air, ground = hourly(run)
    on = {k: on_map(d, h, v) for k, v in air.items() if 1 <= k <= HOURS}
    peak = [float(np.max(on[k])) * 1e9 for k in PEAK_HOURS]
    highest: FloatArray = np.stack(list(on.values())).max(axis=0)
    pac = fs.zone_stats(d, highest, fs.PAC1_KG_M3)[0] / fs.MI
    dep = on_map(d, h, ground[HOURS])
    zones = [fs.zone_stats(d, dep, u * fs.KG_M2_PER_UG_FT2)[0] / fs.MI for u in (100, 40, 5)]
    return [*peak, pac, *zones, deposited_kg(h, ground[HOURS]) / fs.KG_PER_LB]


def main(argv: list[str] | None = None) -> None:
    """Score the runs named on the command line and print them as JSON."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("map", type=Path)
    p.add_argument("runs", nargs="+", type=Path)
    p.add_argument("--into", type=Path, help="add the scores to this JSON file")
    a = p.parse_args(argv)
    d = fs.load_map(a.map)
    scores = {r.name: metrics(d, r) for r in a.runs}
    if a.into:
        old = json.loads(a.into.read_text()) if a.into.exists() else {}
        a.into.write_text(json.dumps(old | scores, indent=1) + "\n")
    else:
        print(json.dumps(scores, indent=1))


if __name__ == "__main__":
    main()
