"""Save the tracker's fields with the cloud top at 115 m, for the monitor-placement brief.

Usage (from this folder)::

    python top115.py ANALYSIS_MAPS FIELDS.npz

News video of the blast has the cloud that could be seen at most about 100 to 130 m high
26 seconds afterward (the brief, "What a lower cloud would change"). This is the lowest
published case (7% of the lead airborne as fine dust) rerun in the tracker with the top at
115.0 m, between the published 250.9 m and the 61.0 m ``low_top.py`` tests, and everything
else the same: ``an_low_top115.html`` on analyzed weather (``run_tracker.sh``) and
``fc_low_top115.html`` on the 9 a.m. forecast (``run_forecast_case.py``), both made with
``--church-factor 0.22917`` (0.5 x 115.0 / 250.9). HYSPLIT was not rerun at this height.

FIELDS.npz gets each run's highest hourly mean air at the ground, cut to the brief's map
as ``low_top.py`` cuts the 61 m fields (``top115_fields.npz`` in the brief's ``data``
folder): arrays ``forecast_*`` and ``analysis_*``, each with ``lon``, ``lat`` and ``air``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import lib
import low_top
import numpy as np

MAPS = {"forecast": "fc_low_top115.html", "analysis": "an_low_top115.html"}


def main(args: list[str]) -> None:
    """Write the two fields to the file named second."""
    maps, path = Path(args[0]), Path(args[1])
    out: dict[str, np.ndarray] = {}
    for name, page in MAPS.items():
        f = lib.tracker(maps / page)
        la, lo = f.mesh()
        box = (la >= low_top.WINDOW["south"]) & (la <= low_top.WINDOW["north"])
        box &= (lo >= low_top.WINDOW["west"]) & (lo <= low_top.WINDOW["east"])
        c = low_top.cut(f.lat, f.lon, low_top.worst_hour(f), box)
        out |= {f"{name}_lat": c["lat"], f"{name}_lon": c["lon"], f"{name}_air": c["field"]}
    np.savez_compressed(path, **out)  # type: ignore[arg-type]


if __name__ == "__main__":
    main(sys.argv[1:])
