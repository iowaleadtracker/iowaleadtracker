"""Save HYSPLIT's fields on the forecast weather, for the monitor-placement brief.

Usage (from this folder, ``HYSPLIT_DIR`` set)::

    python hysplit_forecast.py RUN_TOP251 RUN_TOP115 RUN_TOP61 FIELDS.npz

The brief's HYSPLIT runs use weather analyzed after the blast. These three use the weather
that was forecast before it. This is the 13Z cycle of NOAA's HRRR for Nov. 25, 2026, from
NOAA's public archive of the raw forecast on pressure levels
(``blast-day/forecast_hrrr.sh``). The forecast that the site showed at 9 a.m. matches that
cycle (``forecast_cycle.py``, ``data/forecast_cycle.json``).

It is a reconstruction. The site's own forecast came through Open-Meteo. HYSPLIT here
reads NOAA's files on pressure levels every 25 hPa, not HRRR's native levels as in NOAA
ARL's archive.

The runs are the lowest published case (7% of the lead airborne as fine dust), released
from the two magazines. The three runs have the cloud top at 250.9 m, 115.0 m and 61.0 m
(``blast-day/2026-11-25-9am-zhang-forecast*.CONTROL``). These are the archived-weather
control files with only the weather file changed.

FIELDS.npz gets each run's highest hourly mean air at the ground. The script cuts it to
the brief's map as ``low_top.py`` cuts the 61 m fields (``hysplit_forecast_fields.npz``
in the brief's ``data`` folder). The arrays are ``top251_*``, ``top115_*`` and
``top61_*``, each with ``lon``, ``lat`` and ``air``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import lib
import low_top
import numpy as np

TOPS = ("251", "115", "61")


def main(args: list[str]) -> None:
    """Write the three fields to the file named last."""
    out: dict[str, np.ndarray] = {}
    for top, run in zip(TOPS, args[:3], strict=True):
        f = lib.hysplit(Path(run), low_top.LOW_CASE)
        la, lo = f.mesh()
        box = (la >= low_top.WINDOW["south"]) & (la <= low_top.WINDOW["north"])
        box &= (lo >= low_top.WINDOW["west"]) & (lo <= low_top.WINDOW["east"])
        c = low_top.cut(f.lat, f.lon, low_top.worst_hour(f), box)
        out |= {f"top{top}_lat": c["lat"], f"top{top}_lon": c["lon"], f"top{top}_air": c["field"]}
    np.savez_compressed(args[3], **out)  # type: ignore[arg-type]


if __name__ == "__main__":
    main(sys.argv[1:])
