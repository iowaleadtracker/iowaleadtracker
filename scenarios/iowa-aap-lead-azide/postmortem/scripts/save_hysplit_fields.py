"""Save HYSPLIT's runs as fields for maps and animation, as ``save_fields.py`` saves the tracker's.

Usage (from this folder)::

    python save_hysplit_fields.py OUT_DIR NAME=RUN[+RUN2][,HOURLY_RUN] ... > check.json

Each RUN is the folder of a HYSPLIT run whose main grid (``cdump``) holds 5-minute means in
place of hourly ones: the ``-5min`` control files in ``blast-day``, or a sensitivity run
``sens_control.py`` set up. Everything else in those runs is as in the hourly ones, with
the same 200,000 particles. ``NAME=RUN+RUN2`` saves the mean of two runs, period by
period (the split release). OUT_DIR gets ``NAME.npz`` for each, in the form of the
tracker's files there (see its README): the lowest case, 7% of the lead airborne as fine
dust, on HYSPLIT's own 0.003-degree cells, cut to where the run puts anything:

- ``lat``, ``lon``: cell centers, degrees (rows run south to north);
- ``air_hourly`` (hours, rows, columns): hourly mean lead in air in the 0-10 m layer,
  kg/m³, for the hours ending 1 to 8 hours after the blast: the mean of twelve 5-minute
  fields;
- ``air_5min_max``, ``air_15min_max``: the highest 5-minute mean, and the highest mean of
  three 5-minute means in a row. HYSPLIT's 5 minutes are fixed spans counted from the
  blast, where the tracker's are any 5 minutes on its one-minute steps;
- ``air_10min_ugm3`` (48, rows, columns): the mean of each 10 minutes in turn (two
  5-minute fields), in µg/m³, values under 0.0001 set to zero;
- ``ground``: lead on the ground at the end of the run, kg/m².

The float32 fields are rounded to about three figures (1 part in 2,000) so that each file
stays under about 5 MB; the check below is made before the rounding.

Where HOURLY_RUN is given (the same case run with hourly output), each hour's mean of
twelve is checked against that run's hourly field, and the largest difference is printed
as JSON, as a share of the hourly field's highest value in that hour.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import cdump
import numpy as np
import save_fields

LOW_CASE = 0.07  # share of the lead airborne in the case saved
AIR, GROUND = 10, 0  # the levels of the output grid: the 0-10 m layer, and deposition
PER_HOUR, PER_FRAME, PER_15 = 12, 2, 3  # 5-minute fields in an hour, a frame, 15 minutes
KEEP_BITS = 10  # of a float32's 23 fraction bits: values are kept to 1 part in 2,000


def periods(run: Path) -> tuple[cdump.Header, list[dict[int, np.ndarray]]]:
    """Return a run's header and its fields by period, scaled to the 7% case."""
    reader = cdump.Reader(run / "cdump")
    scale = LOW_CASE * 2 / reader.header.lines  # each vertical line gets the full rate
    return reader.header, [
        {z: a * scale for z, a in fields.items() if z in (AIR, GROUND)}
        for _, fields in reader.periods()
    ]


def trim(a: np.ndarray) -> np.ndarray:
    """Return ``a`` as float32 rounded to ``KEEP_BITS`` fraction bits, so that it packs smaller."""
    drop = 23 - KEEP_BITS
    bits = np.ascontiguousarray(a, dtype=np.float32).view(np.uint32)
    rounded = (bits + np.uint32(1 << (drop - 1))) & ~np.uint32((1 << drop) - 1)
    return np.asarray(rounded.view(np.float32))


def box(keep: np.ndarray) -> tuple[slice, slice]:
    """Return the rows and columns that hold any cell marked in ``keep``."""
    rows, cols = np.nonzero(keep.any(axis=1))[0], np.nonzero(keep.any(axis=0))[0]
    return slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)


def save(out: Path, name: str, runs: list[Path], hourly_run: Path | None) -> dict[str, Any]:
    """Write one file; return what was saved and, if asked, the check against hourly output."""
    header, per = periods(runs[0])
    for other in runs[1:]:  # the mean of the runs, period by period
        _, more = periods(other)
        per = [{z: (a[z] + b[z]) / len(runs) for z in a} for a, b in zip(per, more, strict=True)]
    ground = np.sum([p[GROUND] for p in per], axis=0, dtype=np.float64)
    five = np.max([p[AIR] for p in per], axis=0)
    r, c = box((five >= save_fields.KEEP_AIR) | (ground >= save_fields.KEEP_GROUND))
    steps = np.stack([p[AIR][r, c] for p in per]).astype(np.float64)
    hours = len(steps) // PER_HOUR
    hourly = steps[: hours * PER_HOUR].reshape(hours, PER_HOUR, *steps.shape[1:]).mean(axis=1)
    frames = steps.reshape(-1, PER_FRAME, *steps.shape[1:]).mean(axis=1)
    frames[frames < save_fields.KEEP_FRAME] = 0
    np.savez_compressed(
        out / f"{name}.npz",
        lat=header.lat[r],
        lon=header.lon[c],
        air_hourly=trim(hourly),
        air_5min_max=trim(five[r, c]),
        air_15min_max=trim(save_fields.running_max(steps, PER_15)),
        air_10min_ugm3=(frames * 1e9).astype(np.float16),
        ground=trim(ground[r, c]),
    )
    report: dict[str, Any] = {
        "cells": list(hourly.shape[1:]),
        "hours": hours,
        "highest_hourly_ugm3": float(np.max(hourly)) * 1e9,
        "highest_5min_ugm3": float(np.max(five)) * 1e9,
        "megabytes": (out / f"{name}.npz").stat().st_size / 1e6,
    }
    if hourly_run:
        _, ref = periods(hourly_run)
        worst = [
            float(np.max(np.abs(hourly[h] - ref[h][AIR][r, c])) / np.max(ref[h][AIR]))
            for h in range(hours)
        ]
        report["hourly_check"] = {"largest_share_of_hours_peak": max(worst), "by_hour": worst}
    return report


def main(args: list[str]) -> None:
    """Write a file per NAME=... argument; print what was saved as JSON."""
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    for arg in args[1:]:
        name, _, rest = arg.partition("=")
        runs, _, hourly = rest.partition(",")
        report[name] = save(
            out, name, [Path(p) for p in runs.split("+")], Path(hourly) if hourly else None
        )
    json.dump(report, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
