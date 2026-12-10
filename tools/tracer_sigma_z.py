#!/usr/bin/env python3
"""Vertical spread sigma_z against Project Prairie Grass's measured air at the ground.

    python3 tools/tracer_sigma_z.py          # Markdown tables, as in TURBULENCE.md

Prairie Grass (Barad 1958) measured each 10-minute plume across arcs at 50 to 800 m,
1.5 m above the ground, from a release at 0.46 m. For each run and arc, J. S. Irwin's
analysis gives the crosswind-integrated concentration CY and the Gaussian centerline
maximum CMAX. It gives each one divided by the release rate Q (``tests/data/tracer/``,
see its README).

CY/Q does not depend on the crosswind spread. For a plume carried at speed u, it is the
vertical profile's density at the samplers' height divided by u. Thus it checks sigma_z.
CMAX/Q = CY/Q / (sqrt(2 pi) sigma_y) checks sigma_y and sigma_z together, which is what
the maps' air shows.

The weather is each run's AERMOD surface file (as for :mod:`tools.tracer_sigma_y`). The
script grows sigma_z as the model grows it (:func:`dispersal.turbulence.grow`), from a
point (``SIZE0_Z``), over the travel time x/u. The travel time uses the wind at 10 m, the
lowest height that the model transports puffs at. The growth uses sigma_w at the release
height, which :func:`dispersal.turbulence.sigma_vw` raises to 1 m.

As in the model (:func:`dispersal.dispersion.ground_factor`), the script reflects the
vertical profile at the ground and under the mixing height. It takes the profile as
evenly mixed once sigma_z passes 1.6 times the mixing height. But it finds the profile at
the samplers' 1.5 m, not at the ground. The tracer was sulfur dioxide, which grass takes
up. Nothing in this script removes it.

References
----------
Barad (1958); J. S. Irwin's analysis of the observations, PGrassOBSAnalysis.txt,
https://harmo.org/jsirwin/Model_Evaluation-March2013.html (see tests/data/tracer/README.md).
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dispersal.dispersion import SZ_C, SZ_E, SZ_K, WELL_MIXED_SIGMA_Z, briggs
from dispersal.turbulence import SIGMA_V_MIN_DEFAULT, grow, sigma_vw
from tools import tracer_sigma_y as tracer

DATA = tracer.DATA
SAMPLER_HEIGHT = 1.5  # m (Barad 1958)
SIZE0_Z = 1e-3  # m, a point release: sigma_z then follows sigma_w t f_z(t) from t = 0
IMAGES = 6  # reflections on each side under the mixing height; enough for these runs


class Run(NamedTuple):
    """One Prairie Grass arc: the sigma_y check's case and the air measured there."""

    case: tracer.Case
    cy_q: float  # s/m2, crosswind-integrated concentration / release rate
    cmax_q: float  # s/m3, Gaussian centerline maximum / release rate
    u_1m: float  # m/s, the measured wind moved to 1 m


def load() -> list[Run]:
    """Return Prairie Grass arcs with weather, joined to Irwin's CY/Q and CMAX/Q by run and arc."""
    with (DATA / "prairie_grass_concentrations.csv").open() as f:
        air = {(r["run"], float(r["x_m"])): r for r in csv.DictReader(f)}
    with (DATA / "prairie_grass_sigma_y.csv").open() as f:
        weather = {(r["run"], float(r["x_m"])): r for r in csv.DictReader(f)}
    out = []
    for c in tracer.load_prairie_grass():
        a, w = air[(c.group, c.x)], weather[(c.group, c.x)]
        u_1m = tracer.wind_at(
            float(w["u_ms"]), float(w["z_ref_m"]), 1.0, float(w["z0_m"]), c.obukhov
        )
        out.append(Run(c, float(a["cy_q_s_m2"]), float(a["cmax_q_s_m3"]), u_1m))
    return out


def density_at(z: float, h: float, sz: np.ndarray, lid: np.ndarray) -> np.ndarray:
    """Return the vertical Gaussian density (1/m) at height ``z`` of a plume centered at ``h``.

    The function reflects the plume at the ground and under the lid, ``IMAGES`` times on
    each side. As in the model, the plume is evenly mixed (1/lid) once sigma_z > 1.6 lid.
    """
    sz, lid = np.asarray(sz, float), np.asarray(lid, float)
    total = np.zeros(np.broadcast(sz, lid).shape)
    for n in range(-IMAGES, IMAGES + 1):
        total += np.exp(-0.5 * ((z - h + 2 * n * lid) / sz) ** 2)
        total += np.exp(-0.5 * ((z + h + 2 * n * lid) / sz) ** 2)
    g = total / (math.sqrt(2 * math.pi) * sz)
    out: np.ndarray = np.where(sz > WELL_MIXED_SIGMA_Z * lid, 1.0 / lid, g)
    return out


def sigma_z_briggs(runs: list[Run]) -> np.ndarray:
    """Return sigma_z from the Briggs open-country curves for each run's class."""
    return np.array(
        [briggs(SZ_C[r.case.cls], SZ_K[r.case.cls], SZ_E[r.case.cls], r.case.x) for r in runs]
    )


def sigma_z_turbulence(runs: list[Run], wind: str = "10m") -> np.ndarray:
    """Return sigma_z from :mod:`dispersal.turbulence`, grown step by step as in the model.

    The travel time is x / u with the wind at 10 m (the model's) or, for comparison, at
    1 m. sigma_w's floor takes each run's class from L and z0, as the Briggs curves do.
    """
    c = [r.case for r in runs]

    def col(name: str) -> np.ndarray:
        return np.array([getattr(k, name) for k in c], float)

    obukhov = col("obukhov")
    sv, sw = sigma_vw(
        col("u_star"),
        obukhov,
        col("w_star"),
        col("z_release"),
        col("zi"),
        col("cls").astype(int),
        SIGMA_V_MIN_DEFAULT,
    )
    u = col("u") if wind == "10m" else np.array([r.u_1m for r in runs])
    t_total = col("x") / u
    sy, sz, t = np.ones(len(c)), np.full(len(c), SIZE0_Z), np.zeros(len(c))
    while np.any(t < t_total - 1e-9):
        dt = np.clip(t_total - t, 0.0, tracer.STEP_S)
        sy, sz = grow(sy, sz, sv, sw, obukhov > 0, dt)
        t += dt
    return sz


def cy_q(runs: list[Run], sz: np.ndarray, wind: str = "10m") -> list[float]:
    """Return the predicted CY/Q (s/m2) at the samplers for the given sigma_z."""
    u = np.array([r.case.u if wind == "10m" else r.u_1m for r in runs])
    h = runs[0].case.z_release
    lid = np.array([r.case.zi for r in runs])
    return [float(v) for v in density_at(SAMPLER_HEIGHT, h, sz, lid) / u]


def predictions_cy(runs: list[Run]) -> dict[str, list[float]]:
    """Return CY/Q from the Briggs curves, the turbulence scheme, and the scheme with a 1 m wind."""
    sz_b = sigma_z_briggs(runs)
    return {
        "Briggs (original)": cy_q(runs, sz_b),
        "Turbulence (default)": cy_q(runs, sigma_z_turbulence(runs)),
        "Turbulence, 1 m wind": cy_q(runs, sigma_z_turbulence(runs, "1m"), "1m"),
    }


def predictions_cmax(runs: list[Run]) -> dict[str, list[float]]:
    """Return CMAX/Q from the Briggs curves and the turbulence scheme on both averaging bases."""
    cases = [r.case for r in runs]
    k = math.sqrt(2 * math.pi)
    cy_b = cy_q(runs, sigma_z_briggs(runs))
    cy_t = cy_q(runs, sigma_z_turbulence(runs))
    sy_b = [tracer.sigma_y_briggs(c) for c in cases]
    out = {"Briggs (original)": [v / (k * s) for v, s in zip(cy_b, sy_b, strict=True)]}
    for label, minutes in (("Turbulence, 10-min (default)", 10.0), ("Turbulence, 60-min", 60.0)):
        sy = tracer.sigma_y_turbulence(cases, averaging_min=minutes)
        out[label] = [v / (k * s) for v, s in zip(cy_t, sy, strict=True)]
    return out


def table(runs: list[Run], preds: dict[str, list[float]], obs: list[float]) -> list[str]:
    """Return Markdown rows: all runs, each arc, then unstable and stable runs where both occur.

    Each cell is the geometric mean of predicted / measured, then the share within 2x.
    """
    rows = ["| Group | n | " + " | ".join(preds) + " |", "|---|---|" + "---|" * len(preds)]
    groups: list[tuple[str, list[int]]] = [("All", list(range(len(runs))))]
    groups += [
        (f"{x:g} m", [i for i, r in enumerate(runs) if r.case.x == x])
        for x in sorted({r.case.x for r in runs})
    ]
    unstable = [i for i, r in enumerate(runs) if r.case.obukhov < 0]
    if 0 < len(unstable) < len(runs):
        stable = [i for i in range(len(runs)) if i not in set(unstable)]
        groups += [("Unstable", unstable), ("Stable", stable)]
    for label, idx in groups:
        cells = []
        for p in preds.values():
            gm, f2 = tracer.score([p[i] for i in idx], [obs[i] for i in idx])
            cells.append(f"{gm:.2f} / {f2:.0%}")
        rows.append(f"| {label} | {len(idx)} | " + " | ".join(cells) + " |")
    return rows


def main() -> None:
    """Print the tables: geometric mean of predicted / measured, then share within 2x."""
    runs = load()
    for title, part in (
        ("all runs", runs),
        ("unstable runs", [r for r in runs if r.case.obukhov < 0]),
        ("stable runs", [r for r in runs if r.case.obukhov > 0]),
    ):
        print(f"\nCY/Q, {title} ({len(part)} values)\n")
        print("\n".join(table(part, predictions_cy(part), [r.cy_q for r in part])))
    print(f"\nCMAX/Q, all runs ({len(runs)} values)\n")
    print("\n".join(table(runs, predictions_cmax(runs), [r.cmax_q for r in runs])))


if __name__ == "__main__":
    main()
