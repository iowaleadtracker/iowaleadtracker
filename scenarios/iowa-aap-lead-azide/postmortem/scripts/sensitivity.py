"""Save the fields of the sensitivity runs of the published case, for the brief.

Usage (from this folder, ``HYSPLIT_DIR`` set)::

    python sensitivity.py WORK FORECAST_MAPS ANALYSIS_MAPS EPA_DIR FIELDS.npz

WORK holds the published HYSPLIT run (``src_arl_zhang``) and the four-hour runs
``sens_NAME`` that ``sens_control.py`` set up (``reproduce.sh`` runs them): the lead in the
upper or lower half of the cloud's height, the sources moved 300 m each way, the blast ten
minutes early or late, half of the release spread over 30 minutes, HYSPLIT's other
turbulence and mixing-depth settings, and two runs with 5-minute output. ANALYSIS_MAPS
holds the tracker's runs with the blast at another time (``run_tracker.sh``,
``run_forecast_case.py``). All are the lowest published case, 7% of the lead airborne.

FIELDS.npz (``sensitivity_fields.npz`` in the brief's ``data`` folder) gets, cut to the
brief's map as ``low_top.py`` cuts its fields:

- ``hysplit_NAME``: each HYSPLIT run's highest hourly mean air at the ground, on
  ``hysplit_lat`` and ``hysplit_lon``. ``hysplit_split`` is half of the published run plus
  half of ``sens_slow61``, added hour by hour before the highest hour is taken. The runs
  with the blast at another time count their hours from that time.
- ``forecast_NAME`` and ``analysis_NAME``: the tracker's, on its own cells. The tracker's
  source can't be moved by rerunning it (its saved weather is for the plant's point), so
  the moved-source fields are the published field shifted 300 m, as ``lib.tracker`` moves
  it to the magazines. The tracker has no option for the lead's place in the cloud's
  height, for a release spread over time, or for HYSPLIT's settings.
- ``five_RUN``: HYSPLIT's 5-minute means in the 3 x 3 cells around each continuous lead
  monitor (step, monitor, row, column), for the published top and the 61 m one, with
  ``five_end_min`` the minutes after the blast at which each 5 minutes ends.
"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
from pathlib import Path

import lib
import low_top
import numpy as np
import sens_control
from scipy import ndimage

XACT = ("AS01", "AS02", "AS03", "AS04")
FIVE_MIN_RUNS = {"251": "sens_fivemin", "61": "sens_fivemin61"}
HOURLY = [n for n in sens_control.VARIANTS if not n.startswith("fivemin") and n != "slow61"]
TRACKER_TIMES = {"forecast": ("t0850", "t0910"), "analysis": ("t0910",)}
TRACKER_FILE = {"forecast": "fc_low_{}.html", "analysis": "an_low_{}.html"}
SPLIT = 0.5  # share of the lead in each half of the split release


def window(f: lib.Fields, field: np.ndarray) -> low_top.Cut:
    """Cut a field to the brief's map."""
    la, lo = f.mesh()
    box = (la >= low_top.WINDOW["south"]) & (la <= low_top.WINDOW["north"])
    box &= (lo >= low_top.WINDOW["west"]) & (lo <= low_top.WINDOW["east"])
    return low_top.cut(f.lat, f.lon, field, box)


def moved(f: lib.Fields, field: np.ndarray, north: int, east: int) -> np.ndarray:
    """Return a tracker field shifted ``SHIFT_M`` north and east (bilinear, as lib does)."""
    km = sens_control.SHIFT_M / 1000
    rows = north * km / ((f.lat[1] - f.lat[0]) * lib.KM_PER_DEG)
    cols = east * km / ((f.lon[1] - f.lon[0]) * lib.KM_PER_DEG * np.cos(np.radians(lib.LAT0)))
    return np.asarray(ndimage.shift(field, (rows, cols), order=1, mode="constant"))


def five_minute(run: Path, sites: dict[str, tuple[float, float]]) -> tuple[np.ndarray, ...]:
    """Return the minutes each 5-minute mean ends at, and the means around each monitor."""
    lines = (run / "CONTROL").read_text().split("\n")
    i = next(k for k, line in enumerate(lines) if line.strip() == "c5min")
    clat, clon = (float(x) for x in lines[i - 4].split())
    dx = float(lines[i - 3].split()[0])
    span = [float(x) for x in lines[i - 2].split()]
    lat0, lon0 = clat - span[0] / 2, clon - span[1] / 2
    scale = low_top.LOW_CASE * 2 / int(lines[1])  # as lib.hysplit: each line has the full rate
    for f in run.glob("c5min_*"):
        f.unlink()
    exe = Path(os.environ["HYSPLIT_DIR"]) / "exec" / "con2asc"
    dump = [str(exe), "-ic5min", "-d", "-x", "-t"]
    subprocess.run(dump, cwd=run, check=True, capture_output=True)  # noqa: S603
    files = sorted(run.glob("c5min_???_????"))
    ends, out = [], np.zeros((len(files), len(XACT), 3, 3), dtype=np.float32)
    cells = {
        (round((sites[s][0] - lat0) / dx) + dj, round((sites[s][1] - lon0) / dx) + di): (k, dj, di)
        for k, s in enumerate(XACT)
        for dj in (-1, 0, 1)
        for di in (-1, 0, 1)
    }
    for step, f in enumerate(files):
        hhmm = f.name[-4:]
        ends.append((int(hhmm[:2]) - lib.RELEASE_HOUR_UTC) * 60 + int(hhmm[2:]))
        for row in f.read_text().splitlines()[1:]:
            v = [float(x) for x in row.split(",") if x.strip()]
            at = (round((v[2] - lat0) / dx), round((v[3] - lon0) / dx))
            if at in cells:
                k, dj, di = cells[at]
                out[step, k, dj + 1, di + 1] = sum(v[4:]) * scale
    return np.array(ends), out


def main(args: list[str]) -> None:
    """Write every field to the file named last."""
    work, fc, an, epa, path = (Path(a) for a in args)
    with (epa / "epa_air_stations.csv").open() as fh:
        sites = {
            r["station_id"].replace("-", ""): (float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(fh)
        }
    out: dict[str, np.ndarray] = {}
    base = lib.hysplit(work / "src_arl_zhang", low_top.LOW_CASE)
    for name in HOURLY:
        f = lib.hysplit(work / f"sens_{name}", low_top.LOW_CASE)
        c = window(f, low_top.worst_hour(f))
        out |= {"hysplit_lat": c["lat"], "hysplit_lon": c["lon"], f"hysplit_{name}": c["field"]}
    slow = lib.hysplit(work / "sens_slow61", low_top.LOW_CASE)
    mixed = [SPLIT * base.air[h] + (1 - SPLIT) * slow.air[h] for h in sorted(slow.air)]
    out["hysplit_split"] = window(base, np.max(np.stack(mixed), axis=0))["field"]
    published = {"forecast": fc / "low-0900.html", "analysis": an / "an_low.html"}
    for wx, page in published.items():
        f = lib.tracker(page)
        air = low_top.worst_hour(f)
        c = window(f, air)
        out |= {f"{wx}_lat": c["lat"], f"{wx}_lon": c["lon"], f"{wx}_base": c["field"]}
        for name, (north, east) in sens_control.MOVES.items():
            out[f"{wx}_{name}"] = window(f, moved(f, air, north, east))["field"]
        for name in TRACKER_TIMES[wx]:
            g = lib.tracker(an / TRACKER_FILE[wx].format(name))
            out[f"{wx}_{name}"] = window(g, low_top.worst_hour(g))["field"]
    for top, run in FIVE_MIN_RUNS.items():
        out["five_end_min"], out[f"five_{top}"] = five_minute(work / run, sites)
    np.savez_compressed(path, **out)  # type: ignore[arg-type]


if __name__ == "__main__":
    main(sys.argv[1:])
