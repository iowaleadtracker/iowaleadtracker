#!/usr/bin/env python3
"""Set how HYSPLIT settles and deposits particles in its CONTROL files.

    python3 tools/hysplit_control.py --deposition resistance CONTROL [CONTROL ...]
    python3 tools/hysplit_control.py --deposition resistance IN --out OUT

Each pollutant's deposition line (line 28 of a CONTROL file) gives a dry deposition
velocity, then a molecular weight, a surface reactivity ratio, a diffusivity ratio and an
effective Henry's constant. For particles, HYSPLIT also uses a nonzero velocity there as
the settling velocity. It uses it in place of the velocity that it otherwise works out
from the particle's diameter, density and shape. For particles, the molecular weight is a
switch. A value of 1.0 turns on HYSPLIT's resistance scheme for dry deposition. With 0.0,
settling alone deposits the particles (NOAA ARL 2025, S314).

All the inputs in this repository set a velocity: the site model's deposition speed at
its 5 m/s reference wind. Thus HYSPLIT's particles settled at that speed. The modes are:

- ``resistance``: ``0.0 1.0 0.0 0.0 0.0``. Settling worked out from the particle, and dry
  deposition by HYSPLIT's resistance scheme.
- ``settling``: ``0.0 0.0 0.0 0.0 0.0``. Settling worked out from the particle, and dry
  deposition by settling alone, as ``puff_dispersal.py --hysplit`` writes.
- ``fixed``: the file as it is.

The script changes the file in place, unless you give ``--out``. Only the deposition
lines change.

References
----------
NOAA ARL (2025), HYSPLIT User's Guide, version 5.4, S314.
"""

from __future__ import annotations

import argparse
from pathlib import Path

#: Each mode's deposition line; ``fixed`` keeps the file's own.
DEPOSITION = {"resistance": "0.0 1.0 0.0 0.0 0.0", "settling": "0.0 0.0 0.0 0.0 0.0"}
MODES = ("fixed", *DEPOSITION)


def deposition_lines(lines: list[str]) -> list[int]:
    """Return the index of each pollutant's deposition line in a CONTROL file's lines.

    The file ends with its deposition block. This block gives the number of pollutants,
    then five lines for each pollutant. These lines are the particle (diameter, density,
    shape), the deposition line, wet removal, radioactive decay and resuspension.
    """
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    for n in range(1, len(lines) // 5 + 1):
        k = len(lines) - 5 * n - 1
        if lines[k].strip() == str(n) and all(
            len(lines[k + 1 + 5 * p].split()) == 3 and len(lines[k + 2 + 5 * p].split()) == 5
            for p in range(n)
        ):
            return [k + 2 + 5 * p for p in range(n)]
    msg = "no deposition block at the end of the CONTROL file"
    raise ValueError(msg)


def set_deposition(text: str, mode: str) -> str:
    """Return a CONTROL file's text with every pollutant's deposition line set by ``mode``."""
    if mode not in MODES:
        msg = f"unknown mode {mode!r}; one of {', '.join(MODES)}"
        raise ValueError(msg)
    lines = text.split("\n")
    rows = deposition_lines(lines)
    if mode in DEPOSITION:
        for k in rows:
            lines[k] = DEPOSITION[mode]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    """Rewrite the files named on the command line."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--deposition", choices=MODES, required=True)
    p.add_argument("control", nargs="+", type=Path)
    p.add_argument("--out", type=Path, help="write here instead (one input only)")
    a = p.parse_args(argv)
    if a.out and len(a.control) != 1:
        p.error("--out takes one input file")
    for path in a.control:
        (a.out or path).write_text(set_deposition(path.read_text(), a.deposition))


if __name__ == "__main__":
    main()
