"""Save HYSPLIT's 5-minute fields: every value at EPA's sites, and every frame.

Usage (from this folder)::

    python save_hysplit_5min.py sites EPA_DIR SITES.npz NAME=RUN[+RUN2] ...
    python save_hysplit_5min.py frames OUT_DIR NAME=RUN[+RUN2] ...

The runs are the ones that ``save_hysplit_fields.py`` saves. Its docstring says what they
are and how the script reads ``NAME=RUN+RUN2``. They are the lowest case, 7% of the lead
airborne, with 5-minute means on the main grid. That script keeps each run's hourly
fields, 10-minute frames and highest 5- and 15-minute means. These two keep the 5-minute
record itself.

``sites`` writes one file (``hy_sites_5min.npz`` beside the field files). For every run,
the file has the 5-minute series in the nine cells around each of seven EPA sites:

- ``sites`` (7 names), ``site_lat``, ``site_lon``; ``cell_lat`` and ``cell_lon`` (site,
  3): the centers of the three rows and three columns of cells around each site;
- ``NAME_air`` (steps, site, row, column) float32: the mean lead in air in the 0-10 m
  layer over each 5 minutes, kg/m³. ``[:, s, 1, 1]`` is the cell nearest site ``s``;
- ``NAME_ground`` (the same shape): lead on the ground at the end of each 5 minutes, kg/m²;
- ``NAME_end_min`` (steps): when each 5 minutes ends, in minutes after 9:00 a.m. CST. The
  runs with the blast at another time start ten minutes off.

``frames`` writes ``NAME_5min.npz`` for each run into OUT_DIR, on the same cells as
``NAME.npz``. Each file has ``lat``, ``lon`` and ``end_min`` as above. It also has
``air_5min_ugm3`` (steps, rows, columns) float16, the mean of each 5 minutes in µg/m³,
with values under 0.0001 set to zero. The script writes files over the repository's size
limit in parts, as for the others.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import cdump
import numpy as np
import save_fields
import save_hysplit_fields as shf

SITES = ("AS01", "AS02", "AS03", "AS04", "AS06", "AS12", "AS13")
BLAST = (15, 0)  # 9:00 a.m. CST, in UTC


def load(runs: list[Path]) -> tuple[cdump.Header, list[dict[int, np.ndarray]], np.ndarray]:
    """Return the header, the fields by period (the mean of the runs) and the end minutes."""
    header, per = shf.periods(runs[0])
    for other in runs[1:]:
        _, more = shf.periods(other)
        per = [{z: (a[z] + b[z]) / len(runs) for z in a} for a, b in zip(per, more, strict=True)]
    ends = [
        (e[3] - BLAST[0]) * 60 + e[4] - BLAST[1]
        for e, _ in cdump.Reader(runs[0] / "cdump").periods()
    ]
    return header, per, np.array(ends, dtype=np.int16)


def parse(arg: str) -> tuple[str, list[Path]]:
    """Split NAME=RUN[+RUN2]."""
    name, _, runs = arg.partition("=")
    return name, [Path(p) for p in runs.split(",")[0].split("+")]


def sites(epa: Path, out: Path, args: list[str]) -> None:
    """Write every run's 5-minute series around the sites into one file."""
    with (epa / "epa_air_stations.csv").open() as fh:
        rows = {r["station_id"].replace("-", ""): r for r in csv.DictReader(fh)}
    lat = np.array([float(rows[s]["lat"]) for s in SITES])
    lon = np.array([float(rows[s]["lon"]) for s in SITES])
    saved: dict[str, np.ndarray] = {"sites": np.array(SITES), "site_lat": lat, "site_lon": lon}
    for arg in args:
        name, runs = parse(arg)
        h, per, ends = load(runs)
        j = np.rint((lat - h.lat[0]) / (h.lat[1] - h.lat[0])).astype(int)
        i = np.rint((lon - h.lon[0]) / (h.lon[1] - h.lon[0])).astype(int)
        rr = j[:, None] + np.arange(-1, 2)  # site, 3
        cc = i[:, None] + np.arange(-1, 2)
        saved["cell_lat"], saved["cell_lon"] = h.lat[rr], h.lon[cc]
        air = np.stack([p[shf.AIR][rr[:, :, None], cc[:, None, :]] for p in per])
        fall = np.stack([p[shf.GROUND][rr[:, :, None], cc[:, None, :]] for p in per])
        saved[f"{name}_air"] = air.astype(np.float32)
        saved[f"{name}_ground"] = np.cumsum(fall, axis=0, dtype=np.float64).astype(np.float32)
        saved[f"{name}_end_min"] = ends
    np.savez_compressed(out, **saved)  # type: ignore[arg-type]


def frames(out: Path, args: list[str]) -> None:
    """Write every run's 5-minute frames, on the cells of its field file."""
    for arg in args:
        name, runs = parse(arg)
        h, per, ends = load(runs)
        ground = np.sum([p[shf.GROUND] for p in per], axis=0, dtype=np.float64)
        five = np.max([p[shf.AIR] for p in per], axis=0)
        r, c = shf.box((five >= save_fields.KEEP_AIR) | (ground >= save_fields.KEEP_GROUND))
        steps = np.stack([p[shf.AIR][r, c] for p in per]).astype(np.float64)
        steps[steps < save_fields.KEEP_FRAME] = 0
        names = shf.write(
            out / f"{name}_5min.npz",
            lat=h.lat[r],
            lon=h.lon[c],
            end_min=ends,
            air_5min_ugm3=(steps * 1e9).astype(np.float16),
        )
        size = sum((out / n).stat().st_size for n in names) / 1e6
        print(f"{name}_5min: {steps.shape}, {size:.2f} MB in {len(names)} file(s)")


def main(args: list[str]) -> None:
    """Run ``sites`` or ``frames``."""
    if args[0] == "sites":
        sites(Path(args[1]), Path(args[2]), args[3:])
    else:
        frames(Path(args[1]), args[2:])


if __name__ == "__main__":
    main(sys.argv[1:])
