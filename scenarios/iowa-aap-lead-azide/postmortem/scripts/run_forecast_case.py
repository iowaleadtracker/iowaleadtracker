"""Rerun one of the site's 9 a.m. forecast maps, with extra model options.

Usage::

    python run_forecast_case.py FORECAST_WORKTREE CASE OUT.html [puff_dispersal options]

FORECAST_WORKTREE is the repository checked out at the commit of the forecast that the
site showed at 9 a.m. (``reproduce.sh`` makes it as ``WORK/forecast``). CASE is one of the
site's case ids (``low``, ``mid``, ``high``, ``permit``). The command is the one that the
``make_map_picker.py --build`` of that commit runs for the 9 a.m. blast on the blast day,
from its own saved forecast (no network). The script adds the extra options at the end.
With no extra options, OUT.html holds the same fields as the site's map.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

TIME = "09:00"


def command(worktree: Path, case: str, out: Path, extra: list[str]) -> list[str]:
    """Return the forecast commit's own model command for ``case``, plus ``extra``."""
    sys.path.insert(0, str(worktree / "scenarios/iowa-aap-lead-azide"))
    import make_map_picker as m  # noqa: PLC0415 - the forecast commit's copy

    pulled = m.retrieved_at()
    if pulled is None:
        raise SystemExit(f"no saved forecast in {worktree}")
    args = list(m.MODEL_ARGS) + m.temperature_args()
    args[args.index("--weather-model") + 1] = m.weather_for_day(m.DATE, pulled)
    release_case, name = next((r, n) for c, r, n in m.CASES if c == case)
    blast, pulled_at = m.blast_label(TIME, m.DATE), m.pulled_label(pulled)
    note = f"{name} case, blast {blast}, forecast from {pulled_at}"
    return [
        sys.executable,
        str(worktree / "puff_dispersal.py"),
        *("--lat", str(m.LAT)),
        *("--lon", str(m.LON)),
        *("--time", f"{m.DATE}T{TIME}-06:00"),
        *("--release-case", release_case),
        *args,
        *("--as-of", pulled.isoformat()),
        *m.sky_grid_args(),
        *("--home-url", m.SITE_URL),
        *("--legend-note", note),
        *extra,
        *("-o", str(out)),
    ]


def main(args: list[str]) -> None:
    """Run the model once, from the saved forecast only."""
    worktree, case, out = Path(args[0]).resolve(), args[1], Path(args[2]).resolve()
    cmd = command(worktree, case, out, args[3:])
    env = {**os.environ, "PUFF_MET_CACHE_ONLY": "1"}
    subprocess.run(cmd, cwd=worktree, env=env, check=True)  # noqa: S603


if __name__ == "__main__":
    main(sys.argv[1:])
