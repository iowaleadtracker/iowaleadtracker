"""Run the tracker once and also save the air at the ground at every model step.

Usage (from the repository root)::

    python scenarios/iowa-aap-lead-azide/postmortem/scripts/step_run.py analysis OUT.html \
        STEPS.npz [puff_dispersal options]
    python scenarios/iowa-aap-lead-azide/postmortem/scripts/step_run.py forecast OUT.html \
        STEPS.npz FORECAST_WORKTREE [puff_dispersal options]
    python scenarios/iowa-aap-lead-azide/postmortem/scripts/step_run.py rap OUT.html \
        STEPS.npz [puff_dispersal options]
    python scenarios/iowa-aap-lead-azide/postmortem/scripts/step_run.py era5 OUT.html \
        STEPS.npz [puff_dispersal options]

The tracker's map pages hold hourly means. A monitor that reports every few minutes sees
the cloud pass in less than an hour. Thus a like-for-like comparison needs the model's
shorter averages (``short_peaks.py``).

This script runs the lowest case exactly as ``run_tracker.sh`` (``analysis``) or
``run_forecast_case.py`` (``forecast``) does, with any extra options added. ``rap`` and
``era5`` run the same case on two other analyses of the day's weather, saved in
``../data`` (its README.md):

- ``rap``: NOAA's RAP analysis, hour 0 of each hourly run (``met_rap_hour0.json``). The
  file answers the requests that the tracker makes for the HRRR.
- ``era5``: ECMWF's ERA5 reanalysis, from Open-Meteo's archive, with its pressure levels
  from ERA5 itself (``met_era5.json``). The tracker asks the archive for its default
  answer, so this kind names ERA5 in each archive request, as the file's addresses do.

A ``--met-cache FILE`` among the options replaces the kind's saved weather with FILE. The
kind still sets the requests that the model makes. ``turn_weather.py`` writes such files:
each analysis turned to the winds of stations near the plant.

The script writes the page as those scripts do. It also catches each model step's field of
air at the ground as the model grids it. It saves these fields in STEPS.npz: ``air``
(steps, rows north first, columns) in the model's own units, and ``dt`` in seconds. The
script changes nothing in the model, and it does not use the network.
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
#: run_tracker.sh's command for the lowest case, on the saved analyzed weather
ANALYSIS = [
    "--lat",
    "40.825518",
    "--lon",
    "-91.266502",
    "--time",
    "2026-11-25T09:00-06:00",
    "--material",
    "lead-azide",
    "--explosive-mass",
    "9700lb",
    "--specific-energy",
    "1.64",
    "--shots",
    "2",
    "--confinement",
    "earth-covered",
    "--land-use",
    "crops",
    "--spread",
    "turbulence",
    "--hours",
    "8",
    "--dt",
    "60",
    "--grid",
    "360",
    "--scale-min",
    "0.15ug",
    "--decades",
    "4",
    "--weather-model",
    "ncep_hrrr_conus",
    "--as-of",
    "2026-11-26T00:51:31+00:00",
    "--release-case",
    "ap42-floor",
]
MET = HERE.parent / "data" / "met_hrrr_asof_20261126_0051Z.json"
#: The other analyses' weather (see the module's text)
OTHER_MET = {
    "rap": HERE.parent / "data" / "met_rap_hour0.json",
    "era5": HERE.parent / "data" / "met_era5.json",
}
#: The options that name the HRRR and the time it was served; ERA5's runs leave them out.
HRRR_ONLY = ("--weather-model", "--as-of")


def without_hrrr(args: list[str]) -> list[str]:
    """Return the options without the weather model and the time it was served."""
    out: list[str] = []
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a in HRRR_ONLY:
            skip = True
        else:
            out.append(a)
    return out


def weather_of(default: Path, extra: list[str]) -> tuple[Path, list[str]]:
    """Return the weather file that ``--met-cache`` names in ``extra``, or ``default``.

    Also return ``extra`` without that option.
    """
    if "--met-cache" not in extra:
        return default, extra
    i = extra.index("--met-cache")
    return Path(extra[i + 1]).resolve(), [*extra[:i], *extra[i + 2 :]]


def name_era5() -> None:
    """Make the loaded model name ERA5 in each request to Open-Meteo's archive."""
    met: Any = importlib.import_module("dispersal.met")
    url = met._open_meteo_url  # noqa: SLF001 - the one place that builds a request

    def era5_url(base: str, base_params: dict[str, str], *args: Any, **kw: Any) -> str:  # noqa: ANN401
        if "archive" in base:
            base_params = {**base_params, "models": "era5"}
        return str(url(base, base_params, *args, **kw))

    met._open_meteo_url = era5_url  # noqa: SLF001


def run(repo: Path, args: list[str], steps: Path, *, era5: bool = False) -> None:
    """Run ``repo``'s tracker with ``args``; save every step's ground-level air field.

    With ``era5``, the model names ERA5 in its archive requests (:func:`name_era5`).
    """
    os.environ["PUFF_MET_CACHE_ONLY"] = "1"
    os.chdir(repo)
    sys.path.insert(0, str(repo))
    if era5:
        name_era5()
    grid: Any = importlib.import_module("dispersal.grid")
    model: Any = importlib.import_module("puff_dispersal")
    calls: list[list[np.ndarray]] = []
    last_hour = [10**9]
    add_step = grid._add_step  # noqa: SLF001 - the one place every step's field passes

    def catch(
        fields: dict[str, np.ndarray],
        h: int,
        step: tuple[np.ndarray, np.ndarray],
        dt_s: float,
        **kw: bool,
    ) -> None:
        if h < last_hour[0]:  # a forecast run grids its uncertainty members too
            calls.append([])
        last_hour[0] = h
        calls[-1].append((step[0] / dt_s).astype(np.float32))
        add_step(fields, h, step, dt_s, **kw)

    grid._add_step = catch  # noqa: SLF001
    model.main(args)
    dt = float(args[args.index("--dt") + 1])
    # the first pass is the run the page shows; later ones are its uncertainty members
    np.savez_compressed(steps, air=np.stack(calls[0]), dt=dt, passes=len(calls))


def main(argv: list[str]) -> None:
    """Build the command for the chosen weather and run it."""
    kind, out, steps = argv[0], Path(argv[1]).resolve(), Path(argv[2]).resolve()
    if kind == "analysis":
        repo = HERE.parents[3]
        met, extra = weather_of(MET, argv[3:])
        args = [*ANALYSIS, "--met-cache", str(met), *extra, "-o", str(out)]
    elif kind in OTHER_MET:
        repo = HERE.parents[3]
        base = without_hrrr(ANALYSIS) if kind == "era5" else ANALYSIS
        met, extra = weather_of(OTHER_MET[kind], argv[3:])
        args = [*base, "--met-cache", str(met), *extra, "-o", str(out)]
    else:
        repo = Path(argv[3]).resolve()
        sys.path.insert(0, str(HERE))
        forecast: Any = importlib.import_module("run_forecast_case")
        args = forecast.command(repo, "low", out, argv[4:])[2:]
    run(repo, args, steps, era5=kind == "era5")


if __name__ == "__main__":
    main(sys.argv[1:])
