#!/usr/bin/env python3
"""The night ERA5 check of ``validate_explosion.py`` on several map windows.

    python3 tools/era5_night_windows.py                    # saved weather, dt 60 s
    python3 tools/era5_night_windows.py --without-settled-in-air

The run is check 3's night case: 5 t at 1.4 MJ/kg, released at 1 a.m. on June 2, 2024,
over Denver, for 24 hours on ERA5 weather. The site steps the model every 60 s, so this
script does too (``validate_explosion.py`` uses the default of 120 s). The weather is the
saved answer in ``validation/era5-night/weather.json``, so the runs need no download.

The script grids the same run on the automatic window (the records' extent, as in
``validate_explosion.py``) and on square windows of fixed half-width around the source,
always 260 cells across. For each window it prints the highest hourly mean at the ground,
the area at or above 150 µg/m³ (hourly mean), and the farthest cell at or above it. The
cell size moves the highest value and the farthest cell, so the spread over the windows is
a measure of what the cells do, not of what the model does.

``--without-settled-in-air`` leaves out the air from lead that settled into the mixed
layer from above (:func:`dispersal.model._deposit_settled_in`). It is a test of how much
that air adds, not a model option. Older checkouts don't have that function.

The script also runs on an older checkout of the model: give that checkout's folder with
``--repo``.
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
WEATHER = HERE / "validation" / "era5-night" / "weather.json"
HALF_WIDTHS_KM = (100, 120, 140, 150, 160)
LEVEL = 150e-9  # kg/m3, 150 µg/m³
SIZES = "1pg:0.25,30pg:0.25,1ng:0.25,30ng:0.25"  # as in validate_explosion.py


def _args(energy: str, dt: int, extra: list[str]) -> list[str]:
    return [
        *("--lat", "39.74", "--lon", "-104.99", "--time", "2024-06-02T01:00-06:00"),
        *("--explosive-mass", "5t", "--specific-energy", energy),
        *("--particle-mass", SIZES, "--density", "1720", "--hours", "24"),
        *("--dt", str(dt), "--met-cache", str(WEATHER)),
        *extra,
    ]


def main() -> None:
    """Run the night case on each window and print one row for each."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dt", type=int, default=60, help="model step, s (default 60, as the site)")
    ap.add_argument("--specific-energy", default="1.4", help="MJ/kg (default 1.4)")
    ap.add_argument("--repo", type=Path, default=HERE, help="checkout of the model to run")
    ap.add_argument("--without-settled-in-air", action="store_true")
    a = ap.parse_args()
    os.environ["PUFF_MET_CACHE_ONLY"] = "1"
    sys.path.insert(0, str(a.repo.resolve()))
    import puff_dispersal as puff  # noqa: PLC0415 (the checkout chosen above)
    from dispersal import model  # noqa: PLC0415

    if a.without_settled_in_air:
        real = model._deposit_settled_in  # noqa: SLF001 (a test of one term)

        def no_air(*args: object) -> tuple[object, object]:
            dep, air = real(*args)  # type: ignore[arg-type]
            return dep, air * 0.0

        model._deposit_settled_in = no_air  # type: ignore[assignment]  # noqa: SLF001

    print("| Window (cell size) | Highest hourly mean | Area ≥150 µg/m³ |", end="")
    print(" Farthest cell ≥150 µg/m³ |")
    print("|---|---|---|---|")
    for half in (None, *HALF_WIDTHS_KM):
        extra = [] if half is None else ["--extent-km", str(half)]
        p = puff.parse_args(_args(a.specific_energy, a.dt, extra))
        t0 = time.time()
        out = puff.simulate(p, log=io.StringIO())
        arr = out["_arrays"]
        xc = 0.5 * (arr["xe"][1:] + arr["xe"][:-1])
        yc = 0.5 * (arr["ye"][1:] + arr["ye"][:-1])
        r_km = np.hypot(*np.meshgrid(xc, yc)) / 1000
        cmax = arr["conc"].max(0)
        over = cmax >= LEVEL
        area = over.sum() * (arr["dx"] / 1000) ** 2
        far = r_km[over].max() if over.any() else 0.0
        name = "Automatic" if half is None else f"Half-width {half} km"
        print(
            f"| {name} ({arr['dx'] / 1000:.2f} km) | {cmax.max() * 1e9:.1f} µg/m³ | "
            f"{area:.1f} km² | {far:.1f} km |",
            flush=True,
        )
        print(f"<!-- {time.time() - t0:.0f} s -->", file=sys.stderr)


if __name__ == "__main__":
    main()
