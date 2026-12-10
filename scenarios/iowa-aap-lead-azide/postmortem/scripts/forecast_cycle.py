"""Find which HRRR cycle the forecast the site showed at 9 a.m. came from.

Usage::

    HYSPLIT_DIR=/path/to/hysplit python forecast_cycle.py MET_CACHE ARL_DIR ARL_FILE... \
        [--pull LABEL=MET_CACHE ...] > ../data/forecast_cycle.json

MET_CACHE is the tracker's saved forecast at the commit that the site showed at 9 a.m.
(``met_cache/map_met_all.json`` at ``c9f8e59``, pulled from Open-Meteo at 8:36 a.m. CST).
Open-Meteo doesn't say which HRRR cycle it served. Each ARL_FILE is one cycle of NOAA's
archived HRRR forecast, converted by ``blast-day/forecast_hrrr.sh``
(``hrrr_forecast_20261125_tCCz.arl``). For each file, the script compares the wind at the
plant at 10 m and on the pressure levels below 1 km with the saved forecast. It does this
hour by hour from 9 a.m. to 5 p.m. CST, with ``forecast_vs_analysis.py``'s readers. The
cycle with the smaller differences is the one to run HYSPLIT on.

The two can't agree exactly, even for the right cycle. Open-Meteo serves values
interpolated to the point and rounded. HYSPLIT's ``profile`` gives the nearest grid point
of the converted file.

The script pools the differences over hours and levels. It also gives them level by level
(``by_level``, ``closest_by_level``). This is because Open-Meteo can serve one variable
from a newer cycle than the rest while it takes a cycle in. Each
``--pull LABEL=MET_CACHE`` adds the same comparison for another saved pull, under
``pulls``. An example is the 9:05 a.m. pull at ``182e5e9``: only its 950 hPa wind is
different from the 8:36 a.m. pull's. The 80 m wind has no counterpart in the converted
files, so the script leaves it out.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import forecast_vs_analysis as fva

HOURS = range(15, 24)  # 9 a.m. to 5 p.m. CST, UTC


def _stats(d_dir: list[float], d_ms: list[float]) -> dict[str, Any]:
    """Return the pair count and the direction and speed differences of matched pairs."""
    return {
        "pairs": len(d_dir),
        "mean_abs_direction_difference": sum(abs(x) for x in d_dir) / len(d_dir),
        "largest_direction_difference": max(abs(x) for x in d_dir),
        "rms_speed_difference_ms": math.sqrt(sum(x * x for x in d_ms) / len(d_ms)),
    }


def summary(rows: dict[str, Any]) -> dict[str, Any]:
    """Return how far a converted cycle is from the saved forecast, over hours and levels."""
    d_dir, d_ms = [], []
    by_hour = {}
    levels: dict[str, tuple[list[float], list[float]]] = {}
    for hour in HOURS:
        pairs = [r for r in rows[str(hour)] if r.get("analysis")]
        d_dir += [r["dir_error"] for r in pairs]
        d_ms += [r["speed_error_ms"] for r in pairs]
        for r in pairs:
            one = levels.setdefault(r["level"], ([], []))
            one[0].append(r["dir_error"])
            one[1].append(r["speed_error_ms"])
        ten = next(r for r in pairs if r["level"] == "10 m")
        by_hour[str(hour)] = {
            "saved_10m": [ten["forecast"]["from"], ten["forecast"]["ms"]],
            "converted_10m": [ten["analysis"]["from"], ten["analysis"]["ms"]],
            "largest_direction_difference": max(abs(r["dir_error"]) for r in pairs),
        }
    return {
        **_stats(d_dir, d_ms),
        "by_hour": by_hour,
        "by_level": {level: _stats(*one) for level, one in levels.items()},
    }


def cycles(cache: Path, arl_dir: str, arls: list[str]) -> dict[str, Any]:
    """Return every cycle's differences from one saved pull, and the closest, by level too."""
    out: dict[str, Any] = {"cycles": {}}
    for arl in arls:
        cycle = arl.split("_t")[-1].split("z")[0] + "Z"
        out["cycles"][cycle] = summary(fva.compare(cache, arl_dir, arl))
    found = out["cycles"]

    def mean(c: str, level: str | None = None) -> float:
        one = found[c] if level is None else found[c]["by_level"][level]
        return float(one["mean_abs_direction_difference"])

    out["closest"] = min(found, key=mean)
    out["closest_by_level"] = {
        level: min(found, key=lambda c: mean(c, level))
        for level in next(iter(found.values()))["by_level"]
    }
    return out


def main(args: list[str]) -> None:
    """Print each cycle's differences from the saved forecast, and the closer cycle."""
    pulls = [args[i + 1] for i, a in enumerate(args) if a == "--pull"]
    args = args[: args.index("--pull")] if "--pull" in args else args
    arl_dir, arls = args[1], args[2:]
    out = cycles(Path(args[0]), arl_dir, arls)
    if pulls:
        out["pulls"] = {
            label: cycles(Path(cache), arl_dir, arls)
            for label, cache in (p.split("=", 1) for p in pulls)
        }
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])
