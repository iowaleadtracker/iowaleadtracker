"""Find which HRRR cycle the forecast the site showed at 9 a.m. came from.

Usage::

    HYSPLIT_DIR=/path/to/hysplit python forecast_cycle.py MET_CACHE ARL_DIR ARL_FILE... \
        > ../data/forecast_cycle.json

MET_CACHE is the tracker's saved forecast at the commit the site showed at 9 a.m.
(``met_cache/map_met_all.json`` at ``c9f8e59``, pulled from Open-Meteo at 8:36 a.m. CST).
Open-Meteo doesn't say which HRRR cycle it served. Each ARL_FILE is one cycle of NOAA's
archived HRRR forecast, converted by ``blast-day/forecast_hrrr.sh``
(``hrrr_forecast_20261125_tCCz.arl``). For each, the wind at the plant at 10 m and on the
pressure levels below 1 km is compared with the saved forecast, hour by hour from 9 a.m.
to 5 p.m. CST, with ``forecast_vs_analysis.py``'s readers. The cycle with the smaller
differences is the one to run HYSPLIT on.

The two can't agree exactly even for the right cycle: Open-Meteo serves values
interpolated to the point and rounded, and HYSPLIT's ``profile`` gives the nearest grid
point of the converted file.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import forecast_vs_analysis as fva

HOURS = range(15, 24)  # 9 a.m. to 5 p.m. CST, UTC


def summary(rows: dict[str, Any]) -> dict[str, Any]:
    """Return how far a converted cycle is from the saved forecast, over hours and levels."""
    d_dir, d_ms = [], []
    by_hour = {}
    for hour in HOURS:
        pairs = [r for r in rows[str(hour)] if r.get("analysis")]
        d_dir += [r["dir_error"] for r in pairs]
        d_ms += [r["speed_error_ms"] for r in pairs]
        ten = next(r for r in pairs if r["level"] == "10 m")
        by_hour[str(hour)] = {
            "saved_10m": [ten["forecast"]["from"], ten["forecast"]["ms"]],
            "converted_10m": [ten["analysis"]["from"], ten["analysis"]["ms"]],
            "largest_direction_difference": max(abs(r["dir_error"]) for r in pairs),
        }
    return {
        "pairs": len(d_dir),
        "mean_abs_direction_difference": sum(abs(x) for x in d_dir) / len(d_dir),
        "largest_direction_difference": max(abs(x) for x in d_dir),
        "rms_speed_difference_ms": math.sqrt(sum(x * x for x in d_ms) / len(d_ms)),
        "by_hour": by_hour,
    }


def main(args: list[str]) -> None:
    """Print each cycle's differences from the saved forecast, and the closer cycle."""
    cache, arl_dir = Path(args[0]), args[1]
    out: dict[str, Any] = {"cycles": {}}
    for arl in args[2:]:
        cycle = arl.split("_t")[-1].split("z")[0] + "Z"
        out["cycles"][cycle] = summary(fva.compare(cache, arl_dir, arl))
    out["closest"] = min(
        out["cycles"], key=lambda c: out["cycles"][c]["mean_abs_direction_difference"]
    )
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
