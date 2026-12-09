"""Save the tracker runs' fields in a small form, for drawing other maps later.

Usage (from this folder)::

    python save_fields.py STEPS_DIR ../data/fields

The results files in ``../data`` hold what the brief quotes: values at sites, paths and
edges. You can't draw maps from them. This script saves the fields themselves for every
tracker run that ``step_run.py`` made (the lowest case, 7% of the lead airborne as fine
dust). It moves each run to the two magazines as ``lib.tracker`` moves them. It cuts each
run to where the run puts anything. It writes one file per run, with:

- ``lat``, ``lon``: cell centers, degrees (rows run south to north);
- ``air_hourly`` (hours, rows, columns): hourly mean lead in air at the ground, kg/m³,
  for the hours that end 1 to 8 hours after the 9 a.m. blast;
- ``air_5min_max``, ``air_15min_max``: the highest mean over any 5 and any 15 minutes;
- ``air_10min_ugm3`` (48, rows, columns): the mean of each 10 minutes in turn, for
  animation, already in µg/m³ and kept to three figures (values under 0.0001 are zero);
- ``ground``: lead on the ground eight hours after the blast, kg/m².

Multiply the other air fields by 1e9 for µg/m³. Divide ground by ``lib.UG_FT2`` for
µg/ft². The model is linear in the share airborne. Multiply by 0.26 / 0.07 for the Army's
26% case. Model estimates, not measurements.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import short_peaks

RUNS = [f"{w}_{c}" for w in ("an", "fc") for c in ("251", "115", "61", "251w35", "115w35")]
KEEP_AIR = 1e-15  # kg/m³ (0.000001 µg/m³): below this a cell is left out of the cut
KEEP_GROUND = 1e-12  # kg/m²
KEEP_FRAME = 1e-13  # kg/m³ (0.0001 µg/m³), far below the monitors' limit
FRAME_MIN = 10  # minutes in each frame of the animation series


def running_max(steps: np.ndarray, n: int) -> np.ndarray:
    """Return, for each cell, the highest mean over ``n`` steps in a row."""
    total = np.cumsum(steps, axis=0, dtype=np.float64)
    total = np.concatenate([np.zeros_like(total[:1]), total])
    return np.asarray(np.max(total[n:] - total[:-n], axis=0) / n)


def main(args: list[str]) -> None:
    """Write one compressed file per run."""
    folder, out = Path(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    for name in RUNS:
        f, steps, dt = short_peaks.steps_at_sources(folder, name)
        hourly = np.stack([f.air[h] for h in sorted(f.air)])
        ground = f.dep[max(f.dep)]
        per_min = round(60 / dt)
        five, fifteen = running_max(steps, 5 * per_min), running_max(steps, 15 * per_min)
        every = FRAME_MIN * per_min
        frames = steps.reshape(-1, every, *steps.shape[1:]).mean(axis=1)
        frames[frames < KEEP_FRAME] = 0  # trace values would only bloat the file
        keep = (five >= KEEP_AIR) | (ground >= KEEP_GROUND)
        rows, cols = np.nonzero(keep.any(axis=1))[0], np.nonzero(keep.any(axis=0))[0]
        r, c = slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)
        np.savez_compressed(
            out / f"{name}.npz",
            lat=f.lat[r],
            lon=f.lon[c],
            air_hourly=hourly[:, r, c].astype(np.float32),
            air_5min_max=five[r, c].astype(np.float32),
            air_15min_max=fifteen[r, c].astype(np.float32),
            air_10min_ugm3=(frames[:, r, c] * 1e9).astype(np.float16),
            ground=ground[r, c].astype(np.float32),
        )


if __name__ == "__main__":
    main(sys.argv[1:])
