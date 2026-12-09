"""Save the fields with the cloud top at 115 m, for the monitor-placement brief.

Usage (from this folder, ``HYSPLIT_DIR`` set)::

    python top115.py ANALYSIS_MAPS HYSPLIT_TOP115 FIELDS.npz [VERTICAL_TOP115] > top115.json

In news video of the blast, the visible cloud is at most about 100 to 130 m high 26
seconds afterward (the brief, "What a lower cloud would change"). This script uses the
lowest published case (7% of the lead airborne as fine dust), rerun with the top at
115.0 m. This top is between the published 250.9 m and the 61.0 m that ``low_top.py``
tests. Everything else is the same. The runs are:

- the tracker, ``an_low_top115.html`` on analyzed weather (``run_tracker.sh``) and
  ``fc_low_top115.html`` on the 9 a.m. forecast (``run_forecast_case.py``), both made with
  ``--church-factor 0.22917`` (0.5 x 115.0 / 250.9);
- HYSPLIT on NOAA ARL's archived HRRR, the run folder HYSPLIT_TOP115
  (``blast-day/2026-11-25-9am-zhang-top115.CONTROL``: the 61 m control file with only the
  top start height changed, released from the two magazines).

FIELDS.npz gets each run's highest hourly mean air at the ground. The script cuts it to
the brief's map as ``low_top.py`` cuts the 61 m fields (``top115_fields.npz`` in the
brief's ``data`` folder). The arrays are ``forecast_*``, ``analysis_*`` and
``hysplit_*``, each with ``lon``, ``lat`` and ``air``.

VERTICAL_TOP115, if given, is the two-hour HYSPLIT run of the same release that records
the lead in 25 m layers every five minutes (``vertical_control.py``). The script prints
its shares by height as JSON, in the form of ``hysplit_by_height`` in ``low_top.json``
(the brief's ``data/top115.json``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import lib
import low_top
import numpy as np

MAPS = {"forecast": "fc_low_top115.html", "analysis": "an_low_top115.html"}


def main(args: list[str]) -> None:
    """Write the three fields to the file named third; print the shares by height, if asked."""
    maps, run, path = Path(args[0]), Path(args[1]), Path(args[2])
    fields = {name: lib.tracker(maps / page) for name, page in MAPS.items()}
    fields["hysplit"] = lib.hysplit(run, low_top.LOW_CASE)
    out: dict[str, np.ndarray] = {}
    for name, f in fields.items():
        la, lo = f.mesh()
        box = (la >= low_top.WINDOW["south"]) & (la <= low_top.WINDOW["north"])
        box &= (lo >= low_top.WINDOW["west"]) & (lo <= low_top.WINDOW["east"])
        c = low_top.cut(f.lat, f.lon, low_top.worst_hour(f), box)
        out |= {f"{name}_lat": c["lat"], f"{name}_lon": c["lon"], f"{name}_air": c["field"]}
    np.savez_compressed(path, **out)  # type: ignore[arg-type]
    if len(args) > 3:
        json.dump(
            {"hysplit_by_height": {"115": low_top.vertical(Path(args[3]))}}, sys.stdout, indent=1
        )
        sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
