"""Put the tracker's fine-cell fields into the files the monitor-placement brief reads.

Usage (from this folder)::

    python fine_fields.py FINE_DIR ../monitor-placement-brief/data

The brief's tables first used the tracker's fields on its own map cells, about 0.66 km
across. ``fine_grid.py`` showed that those cells draw the cloud about a cell too wide, and
that this changes the value at the nearest monitor. Thus the brief reads the tracker on
cells of about 0.17 km. These are the six runs in FINE_DIR that ``step_run.py`` made with
``--grid 600 --extent-km 50`` (forecast and analyzed weather; cloud tops 251, 115 and
61 m).

This script replaces the tracker's arrays in ``model_fields.npz`` (251 m),
``top115_fields.npz`` and ``low_top_fields.npz`` (61 m). The arrays are ``forecast_*`` and
``analysis_*``: ``lat``, ``lon`` and ``air``, the highest hourly mean lead in air at the
ground, kg/m³. The script cuts them to the brief's map as before. It does not change
HYSPLIT's arrays in those files. Run it after ``low_top.py`` and ``top115.py``, which
write the tracker's coarse fields.
"""

from __future__ import annotations

import sys
from pathlib import Path

import lib
import low_top
import numpy as np

FILES = {"251": "model_fields.npz", "115": "top115_fields.npz", "61": "low_top_fields.npz"}
RUNS = {"forecast": "fc", "analysis": "an"}


def main(args: list[str]) -> None:
    """Rewrite the tracker's arrays in the three files."""
    fine, data = Path(args[0]), Path(args[1])
    for top, name in FILES.items():
        with np.load(data / name) as z:
            out = {k: z[k] for k in z.files}
        for run, prefix in RUNS.items():
            f = lib.tracker(fine / f"{prefix}_{top}.html")
            la, lo = f.mesh()
            box = (la >= low_top.WINDOW["south"]) & (la <= low_top.WINDOW["north"])
            box &= (lo >= low_top.WINDOW["west"]) & (lo <= low_top.WINDOW["east"])
            c = low_top.cut(f.lat, f.lon, low_top.worst_hour(f), box)
            out |= {f"{run}_lat": c["lat"], f"{run}_lon": c["lon"], f"{run}_air": c["field"]}
        np.savez_compressed(data / name, **out)


if __name__ == "__main__":
    main(sys.argv[1:])
