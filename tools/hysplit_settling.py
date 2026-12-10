#!/usr/bin/env python3
"""Measure how much HYSPLIT's settling at its fixed deposition speeds moves Check 2's numbers.

    python3 tools/hysplit_settling.py OUT_DIR
    python3 tools/hysplit_settling.py OUT_DIR evening-zhang overcast-emerson

HYSPLIT's runs in TURBULENCE.md's Check 2 gave each particle size a fixed dry deposition
speed. HYSPLIT then also takes that speed as the size's settling speed. It uses it in place
of the speed that it otherwise works out from the size and density (NOAA ARL 2025, S314).
Their 0.3 and 1 um lead fell 3 to 40 times faster than it settles.

This script does not run HYSPLIT. Instead, the model runs each case twice with
``--vertical particles``, HYSPLIT's particles in the vertical. In the first run, each size
settles at its own speed. In the second run, each size settles at the speed that the
case's ``validation/hysplit-backtest/inputs/*.CONTROL`` gives it. Dry deposition is the
model's in both runs, so only the settling is different.

The script writes the maps and ``OUT_DIR/settling.json``. It prints the second run's
numbers divided by the first run's numbers as a Markdown table. Each run takes a few
minutes, and four runs go at a time, on the saved weather with downloads off.

References
----------
NOAA ARL (2025), HYSPLIT User's Guide, version 5.4, S314.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]

import four_day_hysplit as fd  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dispersal.met import MetField
    from dispersal.types import Bin, FloatArray, Json, Record

    Turbulence = tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]

#: Each case's HYSPLIT inputs, ``INPUTS/<name>-<deposition>.CONTROL``.
INPUTS = ROOT / "validation" / "hysplit-backtest" / "inputs"
CONTROL_NAMES = {
    "overcast": "2026-11-23-noon",
    "sunny": "2026-11-19-noon",
    "windy": "2026-11-22-noon",
    "evening": "2026-11-19-6pm",
}
SETTLING = ("own", "hysplit")


def hysplit_speeds(control: Path) -> list[float]:
    """Return the dry deposition speed (m/s) that a CONTROL file gives each size, smallest first.

    Each pollutant's deposition lines start with its diameter, density and shape, then the
    deposition speed and four more numbers (NOAA ARL 2025, S314).

    References
    ----------
    NOAA ARL (2025), HYSPLIT User's Guide, version 5.4, S314.
    """
    lines = control.read_text().splitlines()
    pairs = []
    for here, after in itertools.pairwise(lines):
        size, dep = here.split(), after.split()
        if len(size) == 3 and len(dep) == 5 and float(size[0]) > 0 and float(size[1]) > 0:
            pairs.append((float(size[0]), float(dep[0])))
    return [speed for _, speed in sorted(pairs)]


def settle_at(speeds: list[float]) -> None:
    """Make particles settle at ``speeds``, smallest size first, in this process.

    The function wraps :func:`dispersal.hybrid.move_vertically` and puts each size's entry
    in ``speeds`` in place of its own settling speed. It does not change deposition.
    """
    from dispersal import hybrid, model  # noqa: PLC0415 - patched in the child process only

    own: list[float] = []
    run, move = model.run_particles, hybrid.move_vertically

    def run_particles(
        a: argparse.Namespace, met: MetField, bins: Sequence[Bin], lat0: float, lon0: float
    ) -> tuple[list[Record], list[Json]]:
        own[:] = sorted({float(b[2]) for b in bins})
        if len(own) != len(speeds):
            msg = f"{len(own)} sizes in the run, {len(speeds)} in the CONTROL file"
            raise ValueError(msg)
        return run(a, met, bins, lat0, lon0)

    def move_vertically(
        z: FloatArray,
        wn: FloatArray,
        wp: FloatArray,
        turbulence: Turbulence,
        dt_s: float,
        rng: np.random.Generator,
    ) -> None:
        zi, nodes, sw_min, tl, vs = turbulence
        k = np.searchsorted(np.asarray(own), vs * (1.0 - 1e-12))
        move(z, wn, wp, (zi, nodes, sw_min, tl, np.asarray(speeds)[k]), dt_s, rng)

    model.run_particles = run_particles
    hybrid.move_vertically = move_vertically


def model_args(case: str, dep: str, html: Path) -> list[str]:
    """Return the command-line options of one case's particle run, which writes ``html``."""
    argv = [*fd.MODEL_ARGS, "--time", fd.CASES[case], "--spread", "turbulence"]
    argv += ["--met-cache", str(fd.WEATHER / f"{case}.json"), "-o", str(html)]
    argv += ["--vertical", "particles"]
    return argv + (["--deposition", "emerson"] if dep == "emerson" else [])


def run_one(case: str, dep: str, settling: str, html: Path) -> None:
    """Run one case in this process, settling at its own or at HYSPLIT's speeds."""
    os.environ["PUFF_MET_CACHE_ONLY"] = "1"
    if settling == "hysplit":
        settle_at(hysplit_speeds(INPUTS / f"{CONTROL_NAMES[case]}-{dep}.CONTROL"))
    import puff_dispersal  # noqa: PLC0415 - after the patch

    puff_dispersal.main(model_args(case, dep, html))


def run_all(out: Path, pairs: list[tuple[str, str]]) -> dict[str, dict[str, list[float]]]:
    """Run every case both ways, four at a time; return each run's numbers."""
    env = dict(os.environ, **fd.mmp.ONE_THREAD)
    jobs = [(c, d, s) for (c, d) in pairs for s in SETTLING]

    def one(job: tuple[str, str, str]) -> None:
        case, dep, settling = job
        html = out / f"{case}-{dep}-{settling}.html"
        html.unlink(missing_ok=True)
        cmd = [sys.executable, __file__, str(out), "--one", case, dep, settling]
        subprocess.run(cmd, check=True, env=env, cwd=ROOT, capture_output=True)  # noqa: S603

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, jobs))
    scores: dict[str, dict[str, list[float]]] = {}
    for case, dep in pairs:
        scores[f"{case}-{dep}"] = {s: fd.metrics(out / f"{case}-{dep}-{s}.html") for s in SETTLING}
    return scores


def main(argv: list[str] | None = None) -> None:
    """Run the cases, write ``settling.json`` and print HYSPLIT's settling ÷ own."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", type=Path)
    p.add_argument("cases", nargs="*", help="CASE-DEPOSITION, e.g. evening-zhang (all)")
    p.add_argument("--one", nargs=3, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    if a.one:
        case, dep, settling = a.one
        run_one(case, dep, settling, a.out / f"{case}-{dep}-{settling}.html")
        return
    pairs = [tuple(c.split("-")) for c in a.cases] or list(
        itertools.product(fd.CASES, fd.DEPOSITION)
    )
    scores = run_all(a.out, [(c, d) for c, d in pairs])
    (a.out / "settling.json").write_text(json.dumps(scores, indent=1))
    print("| Case | " + " | ".join(fd.METRICS) + " |")
    print("|---|" + "---|" * len(fd.METRICS))
    for key, s in scores.items():
        ratio = [h / o if o else float("nan") for h, o in zip(s["hysplit"], s["own"], strict=True)]
        print(f"| {key} | " + " | ".join(f"{r:.2f}" for r in ratio) + " |")


if __name__ == "__main__":
    main()
