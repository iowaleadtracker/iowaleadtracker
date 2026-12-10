"""What changes at EPA's sites when the tracker's map cells are four times finer.

Usage (from this folder)::

    python fine_grid.py STEPS_DIR FINE_DIR EPA_DIR > ../data/fine_grid.json

The tracker fits its map to the whole cloud. It uses 360 cells along the longer side,
about 0.66 km each for these runs. The grid moves by part of a cell from run to run.
``start_width.py`` showed that such a move alone can change the value in the cell nearest
a site up to about threefold.

FINE_DIR holds the six runs of the lowest case (forecast and analyzed weather; cloud tops
251, 115 and 61 m), made again with ``--grid 600 --extent-km 50``. This grid is a fixed
square that reaches 50 km from the plant point, in cells of about 0.17 km. It is the same
for every run. Nothing else in the model changes. The puffs are the same, and only the
cells that the model sums them into are smaller.

STEPS_DIR holds the same six runs on the model's own grid (``step_run.py``). The script
measures each run as ``low_top.py`` measures its runs. It adds the value between cell
centers and the range of the 3 x 3 cells around each site.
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
TOPS = ("251", "115", "61")
UG = 1e9


def measures(page: Path, sites: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Return one run's measures on its own cells."""
    f = lib.tracker(page)
    out = low_top.measure(f, sites, averaged=False)
    air = low_top.worst_hour(f)
    dlat, dlon = f.lat[1] - f.lat[0], f.lon[1] - f.lon[0]
    out["cell_km"] = float(dlat * lib.KM_PER_DEG)
    out["between_cells_ugm3"] = {}
    out["cells_around_ugm3"] = {}
    for name in low_top.SITES:
        y, x = (sites[name][0] - f.lat[0]) / dlat, (sites[name][1] - f.lon[0]) / dlon
        between = map_coordinates(air, np.array([[y], [x]]), order=1)[0]
        out["between_cells_ugm3"][name] = float(between) * UG
        j, i = round(y), round(x)
        near = air[j - 1 : j + 2, i - 1 : i + 2] * UG
        out["cells_around_ugm3"][name] = [float(np.min(near)), float(np.max(near))]
    return out


def main(args: list[str]) -> None:
    """Print both grids' measures for every run as JSON."""
    own, fine, epa = (Path(a) for a in args[:3])
    with (epa / "epa_air_stations.csv").open() as fh:
        sites = {
            r["station_id"].replace("-", ""): (float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(fh)
        }
    out: dict[str, Any] = {"case": low_top.LOW_CASE, "runs": {}}
    for run, prefix in RUNS.items():
        out["runs"][run] = {
            top: {
                "own_grid": measures(own / f"{prefix}_{top}.html", sites),
                "fine_grid": measures(fine / f"{prefix}_{top}.html", sites),
            }
            for top in TOPS
        }
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
