"""Save the tracker's fields for the sensitivity tests of the published case, for the brief.

Usage (from this folder)::

    python sensitivity.py FINE_DIR FIELDS.npz

``save_hysplit_fields.py`` saves HYSPLIT's sensitivity runs (``sens_control.py``) whole
(``../data/fields/hy_an_*.npz``). The tracker has only two of those tests:

- the blast at another time: ``fc_t0850.html`` and ``fc_t0910.html`` on the 9 a.m.
  forecast and ``an_t0910.html`` on analyzed weather. The saved analyzed weather can't
  serve an 8:50 start. That run ends before midnight UTC and asks for one day of weather.
  The file holds only the two-day request that the 9:00 run made;
- the sources moved 300 m. The tracker's saved weather is for the plant's point, so a
  rerun can't move its source. The script shifts the published field 300 m each way, as
  ``lib.tracker`` moves it to the magazines.

The tracker has no option for where the lead sits in the cloud's height, for a release
spread over time, or for HYSPLIT's turbulence settings. All are the lowest published case,
7% of the lead airborne, on the fine cells that the brief reads the tracker on
(``fine_grid.py``). FINE_DIR holds the published runs ``fc_251.html`` and ``an_251.html``
and the three above. All were made with ``--grid 600 --extent-km 50`` (``reproduce.sh``).

FIELDS.npz (``sensitivity_fields.npz`` in the brief's ``data`` folder) gets each run's
highest hourly mean air at the ground. The script cuts it to the brief's map as
``low_top.py`` cuts its fields. The arrays are ``forecast_NAME`` and ``analysis_NAME`` on
``forecast_lat``/``lon`` and ``analysis_lat``/``lon``. NAME is one of ``base`` (the
published run), ``north``, ``south``, ``east``, ``west``, ``t0850`` and ``t0910``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import lib
import low_top
import numpy as np
import sens_control
from scipy import ndimage

TRACKER_TIMES = {"forecast": ("t0850", "t0910"), "analysis": ("t0910",)}
TRACKER_FILE = {"forecast": "fc_{}.html", "analysis": "an_{}.html"}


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


def main(args: list[str]) -> None:
    """Write every field to the file named last."""
    fine, path = (Path(a) for a in args)
    out: dict[str, np.ndarray] = {}
    for wx, times in TRACKER_TIMES.items():
        f = lib.tracker(fine / TRACKER_FILE[wx].format("251"))
        air = low_top.worst_hour(f)
        c = window(f, air)
        out |= {f"{wx}_lat": c["lat"], f"{wx}_lon": c["lon"], f"{wx}_base": c["field"]}
        for name, (north, east) in sens_control.MOVES.items():
            out[f"{wx}_{name}"] = window(f, moved(f, air, north, east))["field"]
        for name in times:
            g = lib.tracker(fine / TRACKER_FILE[wx].format(name))
            out[f"{wx}_{name}"] = window(g, low_top.worst_hour(g))["field"]
    np.savez_compressed(path, **out)  # type: ignore[arg-type]


if __name__ == "__main__":
    main(sys.argv[1:])
