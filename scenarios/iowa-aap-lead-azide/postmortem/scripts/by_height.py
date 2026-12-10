"""Show how a HYSPLIT release spreads by height over its first two hours.

Usage (from this folder, ``HYSPLIT_DIR`` set)::

    python by_height.py NAME=VERTICAL_RUN ... > by_height.json

Each VERTICAL_RUN is a two-hour run that records the lead in 25 m layers every five
minutes (``vertical_control.py`` writes its control file from another run's). For each
NAME, the script prints the share of the lead below 100 m and above 150 m, and the median
height, at times after the blast. The output has the form of ``hysplit_by_height`` in
``low_top.json`` (``low_top.vertical`` reads the runs).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import low_top


def main(args: list[str]) -> None:
    """Print the shares by height for each NAME=RUN."""
    runs = dict(a.split("=", 1) for a in args)
    out = {"hysplit_by_height": {name: low_top.vertical(Path(run)) for name, run in runs.items()}}
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
