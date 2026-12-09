"""Run the tracker for each weather source and each model option of the report.

Usage (from the repository root, after ``steer.py WORK``)::

    python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/run_members.py WORK
    python3 .../run_members.py WORK --code SNAPSHOT --jobs 4 --only obs_

Each run is the blast at 9 a.m. CST on Nov. 25, 2026, in the site's lowest case (7% of
the lead airborne). It uses the site's settings, with at most one option changed. The script
reads each run's page with the postmortem's ``lib.tracker``. This moves the release to
the two magazines, as in the brief. It keeps the highest hourly mean air at the ground
and the ground field after 8 hours in ``WORK/members/WEATHER__OPTION.npz``, and then
deletes the page. A run whose file is there already is kept.

A run with the published settings (``base``) also keeps ``air5``: the highest mean air
over any 5 minutes, as the brief's ``short_peaks.py`` finds it. It also keeps ``dose``:
the sum of the air over the run times the hours, which is what a filter adds up. The run
catches the field of each one-minute model step (``../scripts/step_run.py``) for these.

The script makes no downloads. The weather comes from:

- the forecast that the site showed at 9 a.m. (``FORECAST_COMMIT``, from git);
- the HRRR that the brief uses (``../data/met_hrrr_asof_20261126_0051Z.json``);
- the analyses in ``data/weather/`` (``analyses.py`` and ``fetch.py``);
- the steered files of ``steer.py`` in ``WORK/weather/``.

``--code`` runs the model from another checkout, for example a snapshot of a commit. By
default the script runs the model of this checkout. Each run takes about 5 seconds, and
those with particles about 2 minutes. 208 runs, 4 at a time, take about 18 minutes.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import plume_lib as pl

ROOT = pl.HERE.parents[3]
sys.path.insert(0, str(pl.POSTMORTEM / "scripts"))
import lib  # noqa: E402
import save_fields  # noqa: E402
import short_peaks  # noqa: E402

#: The commit whose saved forecast the site showed at 9 a.m. (pulled 8:36 a.m. CST).
FORECAST_COMMIT = "c9f8e59"
FORECAST_FILE = "scenarios/iowa-aap-lead-azide/met_cache/map_met_all.json"
FC_ASOF = "2026-11-25T14:36:44+00:00"
AN_ASOF = "2026-11-26T00:51:31+00:00"
#: The HRRR that the brief uses: Open-Meteo's, as served at 6:51 p.m. CST on Nov. 25.
AN_FILE = "met_hrrr_asof_20261126_0051Z.json"
#: The site's settings for the lowest case (the postmortem's run_tracker.sh).
BASE = [
    *("--lat", "40.825518", "--lon", "-91.266502", "--time", "2026-11-25T09:00-06:00"),
    *("--material", "lead-azide", "--explosive-mass", "9700lb", "--specific-energy", "1.64"),
    *("--shots", "2", "--confinement", "earth-covered", "--land-use", "crops"),
    *("--spread", "turbulence", "--hours", "8", "--dt", "60", "--grid", "360"),
    *("--scale-min", "0.15ug", "--decades", "4", "--release-case", "ap42-floor"),
]
#: The weather model that each source's requests name. ``analyses.py`` answers the HRRR's
#: requests with NOAA's HRRR (``hrrr0``) and RAP (``rap0``) analyses, so these two read
#: their files as the HRRR.
MODELS = {"hrrr": "ncep_hrrr_conus", "hrrr0": "ncep_hrrr_conus", "rap0": "ncep_hrrr_conus"}
#: The analyses that Open-Meteo's archive serves, with the archive's model name. ``era5`` is
#: ERA5, named in the request.
ARCHIVE = {"era5": "era5"}
#: The analyses in ``data/weather/``, as ``now_KEY.json``.
ANALYSES = ("hrrr0", "rap0", "era5")
#: The model options. ``base`` is the site's settings; each other changes one of them.
OPTIONS: dict[str, list[str]] = {
    "base": [],
    "briggs": ["--spread", "briggs"],
    "emerson": ["--deposition", "emerson"],
    "isc3": ["--deposition", "isc3"],
    "calpuff": ["--deposition", "calpuff"],
    "aermod": ["--deposition", "aermod"],
    "lid": ["--transport-height", "lid"],
    "depth": ["--transport-height", "depth"],
    "split": ["--puff-split", "calpuff"],
    "particles": ["--vertical", "particles"],
    "mixed": ["--residual-return", "mixed"],
    "held": ["--residual-return", "held"],
    "noresid": ["--no-residual-layer"],
    "sv05": ["--sigma-v-min", "0.5"],
    # the cloud top at 115.0 and 61.0 m in place of 250.9 m (the brief's low_top.py)
    "top115": ["--church-factor", "0.22917"],
    "top61": ["--church-factor", "0.12155"],
}
#: The flag of the hidden mode that runs a changed model (see ``patched``).
PATCH_FLAG = "--run-patched"
#: The variable that names the file of a run's step fields (see ``patched``).
STEPS_ENV = "PLUME_STEPS_FILE"


def model_args(model: str | None, as_of: str) -> list[str]:
    """Return the weather-model options of a run: a named model with ``--as-of``, or none.

    A run without them is a past date for the model, so it gets the archive's weather.
    """
    if model is None or model in ARCHIVE:
        return []
    return ["--weather-model", MODELS[model], "--as-of", as_of]


def patches(weather: str, option: str) -> list[str]:
    """Return the changes that ``patched`` makes for a run (see there)."""
    out = ["briggs"] if option == "briggs" else []
    out += ["steps"] if option == "base" else []
    return [*out, "era5"] if weather.split("_")[1] == "era5" else out


def command(code: Path, weather: str, option: str) -> list[str]:
    """Return the start of the command that runs the model for one run."""
    changes = patches(weather, option)
    if changes:
        return [
            sys.executable,
            str(Path(__file__).resolve()),
            PATCH_FLAG,
            str(code),
            ",".join(changes),
        ]
    return [sys.executable, str(code / "puff_dispersal.py")]


def weather_sources(work: Path) -> dict[str, tuple[list[str], Path]]:
    """Return each weather source's options and saved weather file."""
    fc = work / "weather" / "forecast_0900.json"
    out = {"fc_hrrr": (model_args("hrrr", FC_ASOF), fc)}
    out["an_hrrr"] = (model_args("hrrr", AN_ASOF), pl.POSTMORTEM / "data" / AN_FILE)
    for k in ANALYSES:
        out[f"now_{k}"] = (model_args(k, AN_ASOF), pl.DATA / "weather" / f"now_{k}.json")
    for path in sorted((work / "weather").glob("obs*.json")):
        out[path.stem] = (model_args(path.stem.split("_")[1], AN_ASOF), path)
    return out


def forecast_file(work: Path) -> None:
    """Write the site's 9 a.m. forecast weather from git, if it is not there yet."""
    dest = work / "weather" / "forecast_0900.json"
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = subprocess.run(  # noqa: S603 - a fixed git command
            ["git", "-C", str(ROOT), "show", f"{FORECAST_COMMIT}:{FORECAST_FILE}"],  # noqa: S607
            capture_output=True,
            check=True,
        ).stdout
        dest.write_bytes(data)


def one(code: Path, work: Path, weather: str, option: str, source: tuple[list[str], Path]) -> str:
    """Run one member and save its fields; return one line for the log."""
    name = f"{weather}__{option}"
    npz = work / "members" / f"{name}.npz"
    if npz.exists():
        return f"{name}: kept"
    extra, cache = source
    # A run that keeps its steps has its own folder: short_peaks reads NAME.html and NAME.npz.
    folder = work / "members" / name if option == "base" else work / "members"
    folder.mkdir(exist_ok=True)
    page = folder / f"{name}.html"
    env = dict(os.environ, PUFF_MET_CACHE_ONLY="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    if option == "base":
        env[STEPS_ENV] = str(folder / f"{name}.npz")
    cmd = command(code, weather, option)
    cmd += [*BASE, *extra, "--met-cache", str(cache), *OPTIONS[option], "-o", str(page)]
    r = subprocess.run(cmd, cwd=code, env=env, capture_output=True, text=True, check=False)  # noqa: S603
    if r.returncode or not page.exists():
        return f"{name}: FAILED ({r.returncode}) {r.stderr.strip()[-400:]}"
    f = lib.tracker(page)
    air = np.max(np.stack([f.air[h] for h in sorted(f.air)]), axis=0)
    fields = {
        "lat": f.lat,
        "lon": f.lon,
        "air": air.astype(np.float32),
        "ground": f.dep[max(f.dep)].astype(np.float32),
        "released_kg": f.released_kg,
    }
    if option == "base":
        _, steps, dt = short_peaks.steps_at_sources(folder, name)
        fields["air5"] = save_fields.running_max(steps, 5 * round(60 / dt)).astype(np.float32)
        # the dose (the mean times the hours, kg·h/m³): what a filter adds up
        fields["dose"] = (steps.sum(axis=0) * dt / 3600).astype(np.float32)
        shutil.rmtree(folder)
    else:
        page.unlink()
    np.savez_compressed(npz, **fields)  # type: ignore[arg-type]
    return f"{name}: ok"


def patched(code: Path, changes: list[str], argv: list[str]) -> None:
    """Run the model with one or two changes to its weather requests.

    - ``briggs``: with the Briggs spread and Zhang's deposition, the model asks for no 2 m
      temperature. Its weather request is then different from the saved one, and a run
      with downloads off stops. The temperature does not change such a run. So this change
      makes the model ask for the turbulence spread's variables.
    - ``era5``: the model asks the archive for its default answer, which is ECMWF's 9 km
      IFS. This change names ERA5 in each archive request.
    - ``steps``: the run also saves the field of air at the ground of each model step, in
      the file that ``STEPS_ENV`` names, as ``../scripts/step_run.py`` does.
    """
    _apply(code, changes)
    import puff_dispersal  # noqa: PLC0415 - from the checkout given on the command line

    if "steps" not in changes:
        puff_dispersal.main(argv)
        return
    from dispersal import grid  # noqa: PLC0415

    passes: list[list[np.ndarray]] = []
    last_hour = [10**9]
    add_step = grid._add_step  # noqa: SLF001 - the one place every step's field passes

    def catch(
        F: dict[str, np.ndarray],  # noqa: N803 - the name of grid._add_step's own argument
        h: int,
        step: tuple[np.ndarray, np.ndarray],
        dt_s: float,
        *,
        last: bool,
        counts: bool,
    ) -> None:
        if h < last_hour[0]:  # a forecast run grids its uncertainty members too
            passes.append([])
        last_hour[0] = h
        passes[-1].append((step[0] / dt_s).astype(np.float32))
        add_step(F, h, step, dt_s, last=last, counts=counts)

    grid._add_step = catch  # noqa: SLF001
    puff_dispersal.main(argv)
    dt = float(argv[argv.index("--dt") + 1])
    # the first pass is the run the page shows, as in ../scripts/step_run.py
    np.savez(os.environ[STEPS_ENV], air=np.stack(passes[0]), dt=dt)


def _apply(code: Path, changes: list[str]) -> None:
    """Make the weather-request changes of ``patched`` in the loaded model."""
    sys.path.insert(0, str(code))
    import puff_dispersal  # noqa: PLC0415 - from the checkout given on the command line
    from dispersal import met  # noqa: PLC0415
    from dispersal.turbulence import WEATHER_VARS  # noqa: PLC0415

    def ask(a: object) -> tuple[str, ...]:
        return () if getattr(a, "air_temperature_c", None) is not None else WEATHER_VARS

    url = met._open_meteo_url  # noqa: SLF001 - the one place that builds a request

    def era5_url(base: str, base_params: dict[str, str], *args: Any, **kw: Any) -> str:  # noqa: ANN401
        if "archive" in base:
            base_params = {**base_params, "models": ARCHIVE["era5"] or ""}
        return url(base, base_params, *args, **kw)

    if "briggs" in changes:
        puff_dispersal.spread_weather = ask
    if "era5" in changes:
        met._open_meteo_url = era5_url  # noqa: SLF001


def main(argv: list[str] | None = None) -> None:
    """Run every member that is not there yet, a few at a time."""
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == PATCH_FLAG:
        patched(Path(argv[1]), argv[2].split(","), argv[3:])
        return
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("work", type=Path, help="work folder (steer.py's)")
    p.add_argument("--code", type=Path, default=ROOT, help="checkout whose model runs")
    p.add_argument("--jobs", type=int, default=4, help="runs at a time")
    p.add_argument("--only", default="", help="run only the weather sources with this start")
    args = p.parse_args(argv)
    work, code = args.work.resolve(), args.code.resolve()
    (work / "members").mkdir(parents=True, exist_ok=True)
    forecast_file(work)
    sources = weather_sources(work)
    jobs = [(w, o) for w in sources if w.startswith(args.only) for o in OPTIONS]
    failed = 0
    with ThreadPoolExecutor(args.jobs) as ex:
        for line in ex.map(lambda wo: one(code, work, wo[0], wo[1], sources[wo[0]]), jobs):
            print(line, flush=True)
            failed += "FAILED" in line
    if failed:
        sys.exit(f"{failed} runs failed")


if __name__ == "__main__":
    main()
