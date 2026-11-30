"""Write the HYSPLIT input for one sensitivity run of the published case.

Usage::

    python sens_control.py NAME BASE_CONTROL BASE_SETUP RUN_DIR

BASE_CONTROL is the published run's control file after ``place_sources.py`` (two
magazines, each a line from 10 to 250.9 m, released at 15:00 UTC over 0.1 hour) and
BASE_SETUP its ``SETUP.CFG``. RUN_DIR gets ``CONTROL`` and ``SETUP.CFG`` for the run NAME,
which changes one thing (see ``VARIANTS``). Every run is cut to four hours: the field
within 30 miles of the source, which is all these tests read, is complete after three.

``sensitivity.py`` reads the runs.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

HOURS = 4
SHIFT_M = 300.0
M_PER_DEG = 111195.0
SPLIT_HOURS = 0.5  # the slow half of the split release lasts this long
#: name: what the run changes. Heights are m above ground; times are UTC (9 a.m. CST = 15).
VARIANTS = {
    "base": "nothing but the length: the published case, as a check",
    "top_heavy": "all of the lead between 125 and 250.9 m",
    "bottom_heavy": "all of the lead between 10 and 125 m",
    "north": "both sources 300 m north",
    "south": "both sources 300 m south",
    "east": "both sources 300 m east",
    "west": "both sources 300 m west",
    "t0850": "the blast at 8:50 a.m. (14:50 UTC)",
    "t0910": "the blast at 9:10 a.m. (15:10 UTC)",
    "slow61": "all of the lead from 10 to 61 m, spread evenly over 30 minutes from 9:00",
    "kblt1": "KBLT=1, Beljaars-Holtslag vertical turbulence",
    "kblt3": "KBLT=3, turbulence from the weather file's TKE",
    "kblt5": "KBLT=5, Hanna vertical turbulence",
    "kmixd1": "KMIXD=1, mixing depth from the temperature profile",
    "kmixd2": "KMIXD=2, mixing depth from the TKE profile",
    "kmixd3": "KMIXD=3, mixing depth from a modified Richardson number",
    "kmix0_50": "KMIX0=50, least mixing depth 50 m",
    "kmix0_250": "KMIX0=250, least mixing depth 250 m",
    "fivemin": "5-minute means at the ground around the monitors (file c5min)",
    "fivemin61": "the same with the cloud top at 61 m",
}
SETUP = {
    "kblt1": "kblt = 1",
    "kblt3": "kblt = 3",
    "kblt5": "kblt = 5",
    "kmixd1": "kmixd = 1",
    "kmixd2": "kmixd = 2",
    "kmixd3": "kmixd = 3",
    "kmix0_50": "kmix0 = 50",
    "kmix0_250": "kmix0 = 250",
}
HEIGHTS = {"top_heavy": (125.0, 250.9), "bottom_heavy": (10.0, 125.0), "slow61": (10.0, 61.0)}
HEIGHTS["fivemin61"] = (10.0, 61.0)
MOVES = {"north": (1, 0), "south": (-1, 0), "east": (0, 1), "west": (0, -1)}
START = {"t0850": "26 11 25 14 50", "t0910": "26 11 25 15 10"}
# The 5-minute grid: the brief's map area, on the same cells as the hourly grid.
FIVE_MIN = ["40.734 -91.405", "0.003 0.003", "0.567 0.729", "./", "c5min", "1", "10"]
FIVE_MIN += ["00 00 00 00 00", "00 00 00 00 00", "00 00 05"]


def control(name: str, base: str) -> str:
    """Return the control file for the run ``name``."""
    lines = base.split("\n")
    count = int(lines[1])
    starts = [line.split() for line in lines[2 : 2 + count]]
    if name in HEIGHTS:
        for k, s in enumerate(starts):
            s[2] = str(HEIGHTS[name][k % 2])  # each line is two points, bottom then top
    if name in MOVES:
        north, east = MOVES[name]
        for s in starts:
            lat = float(s[0])
            s[0] = f"{lat + north * SHIFT_M / M_PER_DEG:.4f}"
            per_deg = M_PER_DEG * math.cos(math.radians(lat))
            s[1] = f"{float(s[1]) + east * SHIFT_M / per_deg:.4f}"
    lines[2 : 2 + count] = [" ".join(s) for s in starts]
    lines[0] = START.get(name, lines[0])
    lines[2 + count] = str(HOURS)
    if name == "slow61":  # the same mass over SPLIT_HOURS: a lower rate for longer
        k0 = 6 + count + 2 * int(lines[5 + count])
        for p in range(int(lines[k0])):
            rate, hours = float(lines[k0 + 2 + 4 * p]), float(lines[k0 + 3 + 4 * p])
            lines[k0 + 2 + 4 * p] = f"{rate * hours / SPLIT_HOURS:.6g}"
            lines[k0 + 3 + 4 * p] = str(SPLIT_HOURS)
    if name.startswith("fivemin"):  # in place of the 30-minute snapshot grid
        j = next(k for k, line in enumerate(lines) if line.strip() == "csnap")
        lines[j - 4 : j + 6] = FIVE_MIN
    return "\n".join(lines)


def setup(name: str, base: str) -> str:
    """Return ``SETUP.CFG`` for the run ``name``."""
    if name not in SETUP:
        return base
    return base.replace("/", f" {SETUP[name]},\n/")


def main(args: list[str]) -> None:
    """Write the two input files into the run folder."""
    name, run = args[0], Path(args[3])
    if name not in VARIANTS:
        raise SystemExit(f"unknown run {name}; one of {', '.join(VARIANTS)}")
    run.mkdir(parents=True, exist_ok=True)
    (run / "CONTROL").write_text(control(name, Path(args[1]).read_text()))
    (run / "SETUP.CFG").write_text(setup(name, Path(args[2]).read_text()))


if __name__ == "__main__":
    main(sys.argv[1:])
