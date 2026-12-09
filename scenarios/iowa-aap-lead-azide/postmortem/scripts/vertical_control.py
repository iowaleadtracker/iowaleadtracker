"""Write the control file of a short HYSPLIT run that records the lead by height.

Usage::

    python vertical_control.py CONTROL OUT_CONTROL

CONTROL is a run's control file (after ``place_sources.py``). OUT_CONTROL is the same
release and weather, run for two hours, with one output grid in place of the run's two.
This grid has 2-degree cells around the plant, wide enough to hold the whole cloud for
those two hours. It has 25 m layers from the ground to 1,000 m, averaged over every five
minutes (``cvert``). ``low_top.py`` reads it to see how HYSPLIT spreads the release by
height at the start, and how fast HYSPLIT mixes it.
"""

from __future__ import annotations

import sys
from pathlib import Path

HOURS = 2
LAYER_M, TOP_M = 25, 1000
GRID = ("40.81 -91.27", "2.0 2.0", "2.0 2.0")  # center, cell size and span, degrees


def main(src: Path, out: Path) -> None:
    """Write ``out`` from ``src``: a shorter run with the one layered grid."""
    lines = src.read_text().split("\n")
    count = int(lines[1])
    lines[2 + count] = str(HOURS)
    first = next(k for k, line in enumerate(lines) if line.strip() == "cdump") - 5
    last = next(k for k, line in enumerate(lines) if line.strip() == "csnap") + 5
    tops = " ".join(str(z) for z in range(LAYER_M, TOP_M + LAYER_M, LAYER_M))
    grid = [*GRID, "./", "cvert", str(TOP_M // LAYER_M), tops]
    grid += ["00 00 00 00 00", "00 00 00 00 00", "00 00 05"]  # from the start; 5-minute means
    lines[first : last + 1] = ["1", *grid]
    out.write_text("\n".join(lines))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
