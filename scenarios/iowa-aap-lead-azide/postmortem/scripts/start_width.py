"""What changes if the tracker's cloud starts as wide as news video shows.

Usage (from this folder)::

    python start_width.py STEPS_DIR EPA_DIR > ../data/start_width.json

The tracker starts each blast's cloud with a horizontal spread (sigma) set from its top.
The forecast runs come from the code that the site ran at 9 a.m. on Nov. 25. In that
code, sigma is a quarter of the top (63 m for the published 250.9 m top, 29 m for 115 m).
Since Dec. 7, 2026, sigma is a tenth of the top (25 m and 11.5 m). The reruns on analyzed
weather use this value. Each run records its own sigma under ``start``.

News video has each visible cloud about 110 to 200 m across in its first half minute.
That is a sigma of very roughly 35 m (the brief, "What a lower cloud would change").
STEPS_DIR holds the lowest case that ``step_run.py`` reran with that width and with
nothing else changed. It holds these runs for the published top
(``--cloud-radius-frac 0.1395``: ``an_251w35.html``, ``fc_251w35.html``) and for a 115 m
top (``--church-factor 0.22917 --cloud-radius-frac 0.3043``: ``an_115w35.html``,
``fc_115w35.html``). It also holds the same runs with the tracker's own width.

The script measures each run as ``low_top.py`` measures its runs.
``air_between_cells_ugm3`` adds each site's value read between the four nearest cell
centers. On the model's own grid, which it fits to the cloud, a change of width moved the
grid by part of a cell. This changed some nearest-cell values severalfold. ``reproduce.sh``
now runs this on the fixed fine grid, where that can't happen.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import lib
import low_top
import numpy as np
from scipy.ndimage import map_coordinates

RUNS = {"forecast": "fc", "analysis": "an"}
CASES = {"251": "251", "251, video width": "251w35", "115": "115", "115, video width": "115w35"}


def main(args: list[str]) -> None:
    """Print the comparison as JSON."""
    folder, epa = Path(args[0]), Path(args[1])
    with (epa / "epa_air_stations.csv").open() as fh:
        sites = {
            r["station_id"].replace("-", ""): (float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(fh)
        }
    out: dict[str, Any] = {"case": low_top.LOW_CASE, "runs": {}, "start": {}}
    for run, prefix in RUNS.items():
        out["runs"][run] = {}
        out["start"][run] = {}
        for label, name in CASES.items():
            page = folder / f"{prefix}_{name}.html"
            f = lib.tracker(page)
            got = low_top.measure(f, sites, averaged=False)
            air = low_top.worst_hour(f)
            dlat, dlon = f.lat[1] - f.lat[0], f.lon[1] - f.lon[0]
            got["air_between_cells_ugm3"] = {
                s: float(
                    map_coordinates(
                        air,
                        np.array(
                            [[(sites[s][0] - f.lat[0]) / dlat], [(sites[s][1] - f.lon[0]) / dlon]]
                        ),
                        order=1,
                    )[0]
                )
                * 1e9
                for s in low_top.SITES
            }
            out["runs"][run][label] = got
            out["start"][run][label] = low_top.tracker_layers(page)
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
