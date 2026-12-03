"""Draw the paper's figures from the runs ``runs.py`` wrote.

Usage::

    python papers/iapuff-preprint/scripts/figures.py RUNS_DIR [OUT_DIR]

``OUT_DIR`` defaults to the paper's ``figures/`` folder. Figures 3 and 4 of the paper
(tracer spread and the four-day HYSPLIT ratios) are the site's own, in
``docs/turbulence/``, and Figure 2 (the model outline) is TikZ in ``schematic.tex``;
neither is redrawn here. Every other figure is:

- ``site_map.png``: the plant, the two magazines, both release points, EPA's sites and
  nearby towns.
- ``iapuff_vs_hysplit.png``: the 5 µg/ft² line from IAPUFF and HYSPLIT, archived HRRR.
- ``monitors.png``: highest hourly air, 7% case, forecast and analyzed weather.
- ``deposition_cases.png``: deposition after 8 hours, archived HRRR, with the Army zone.
- ``air_vs_distance.png``: highest hourly air at each distance, archived HRRR.
- ``wind_profile.png``: HRRR forecast and analysis wind at the plant, 09:00 CST.
- ``sensitivity.png``: highest hourly air at AS01 in each one-at-a-time test.

Colors follow the site's: blue for IAPUFF, orange for HYSPLIT or the Army, a one-hue
blue ramp for deposition levels.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

if TYPE_CHECKING:
    from matplotlib.axes import Axes

ROOT = Path(__file__).resolve().parents[3]
SCENARIO = ROOT / "scenarios/iowa-aap-lead-azide"
BRIEF = SCENARIO / "postmortem/monitor-placement-brief"
sys.path[:0] = [str(ROOT), str(SCENARIO)]
import forecast_summary as fs  # noqa: E402 - the site's own measures
import make_map_picker as m  # noqa: E402 - the site build's release points

BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#eeeeee"
SEQ = ("#84b9f3", "#338ced", "#1b64be", "#0e3d7e")
KM_PER_DEG = 111.2
CASES = (
    ("low", "Low (7%)"),
    ("mid", "Army mitigated (26%)"),
    ("high", "High (55%)"),
    ("permit", "EPA permit (100%)"),
)
DEP_LEVELS = (54.0, 430.0, 1076.0)  # µg/m²: 5, 40 and 100 µg/ft²
PAC1 = 32.0  # µg/m³, DOE PAC-1 for lead, 60 minutes
CLOUD_TOP_M = 251
MAP_TOWNS = {"Burlington", "Keokuk", "Kahoka", "Fort Madison"}
UG = 1e9  # kg to µg

plt.rcParams.update(
    {
        "font.size": 9,
        "axes.edgecolor": "#bbbbbb",
        "axes.labelcolor": INK2,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.titlecolor": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "savefig.dpi": 200,
        "figure.facecolor": "white",
    }
)

NUMBERS = json.loads((BRIEF / "numbers.json").read_text())
SITES: dict[str, dict[str, float]] = NUMBERS["sites"]
SRC = (m.ARCHIVED_LAT, m.ARCHIVED_LON)


def xy(lat: Any, lon: Any) -> tuple[np.ndarray, np.ndarray]:  # noqa: ANN401 - scalars or arrays
    """Return km east and north of the magazine midpoint, flat-Earth."""
    east = (np.asarray(lon) - SRC[1]) * KM_PER_DEG * math.cos(math.radians(SRC[0]))
    return east, (np.asarray(lat) - SRC[0]) * KM_PER_DEG


def load(path: Path) -> dict[str, np.ndarray]:
    """Return a map's cell positions (km), final deposition (µg/m²) and hourly air max."""
    d = fs.load_map(str(path))
    g = d["grid"]
    lat = g["north"] - (np.arange(g["ny"]) + 0.5) * (g["north"] - g["south"]) / g["ny"]
    lon = g["west"] + (np.arange(g["nx"]) + 0.5) * (g["east"] - g["west"]) / g["nx"]
    x, y = xy(*np.meshgrid(lat, lon, indexing="ij"))
    out = {
        "x": x,
        "y": y,
        "dep": fs.field(d, "dep")[-1] * UG,
        "air": fs.field(d, "m60").max(axis=0) * UG,
    }
    if "hy_dep" in g:
        out["hy_dep"] = fs.field(d, "hy_dep")[-1] * UG
    return out


def towns(
    ax: Axes,
    lim: tuple[float, float, float, float],
    names: set[str],
    nudge: dict[str, tuple[int, int, str]] | None = None,
) -> None:
    """Mark the named towns inside ``lim``; ``nudge`` moves a label (points, alignment)."""
    for full, lat, lon in fs.TOWNS:
        name = full.split(",")[0]
        x, y = xy(lat, lon)
        if name in names and lim[0] < x < lim[1] and lim[2] < y < lim[3]:
            dx, dy, ha = (nudge or {}).get(name, (3, 3, "left"))
            ax.plot(x, y, ".", color=INK2, ms=3)
            ax.annotate(
                name,
                (x, y),
                xytext=(dx, dy),
                textcoords="offset points",
                fontsize=7,
                color=INK2,
                ha=ha,
            )


def monitors(ax: Axes, which: tuple[str, ...], *, label: bool = True) -> None:
    """Mark EPA's sites, labeled to the right for the filters and left for the monitors."""
    for s in which:
        x, y = xy(SITES[s]["lat"], SITES[s]["lon"])
        ax.plot(x, y, "^", color=INK, ms=5, mec="white", mew=0.8, zorder=5)
        if label:
            right = s in {"AS06", "AS12", "AS13"}
            ax.annotate(
                s,
                (x, y),
                xytext=(6, -3) if right else (-5, 4),
                textcoords="offset points",
                fontsize=7,
                color=INK,
                ha="left" if right else "right",
            )


def frame(ax: Axes, lim: tuple[float, float, float, float], title: str) -> None:
    """Mark the source and set a square km frame with a light grid."""
    ax.plot(0, 0, "*", color=INK, ms=10, mec="white", mew=0.8, zorder=7)
    ax.set_title(title, loc="left")
    ax.set_xlim(lim[0], lim[1])
    ax.set_ylim(lim[2], lim[3])
    ax.set_aspect("equal")
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def axis_labels(axs: np.ndarray) -> None:
    """Label the outer axes of a 2 x 2 panel in km from the source."""
    for ax in axs[1]:
        ax.set_xlabel("km east of source")
    for ax in axs[:, 0]:
        ax.set_ylabel("km north of source")


def site_map(out: Path) -> None:
    """Draw the plant, EPA's sites and towns, and a close-up of both release points."""
    fig, axs = plt.subplots(1, 2, figsize=(7.5, 4.0), gridspec_kw={"width_ratios": [1.15, 1]})
    plant = json.loads((SCENARIO / "plant-boundary/boundary.json").read_text())["lines"]
    fx, fy = xy(m.LAT, m.LON)
    mags = [xy(la, lo) for la, lo in NUMBERS["source"]["magazines"]]
    near = {"Middletown", "Burlington", "Danville", "Wever", "West Point"}
    wide = {*near, "Fort Madison", "Montrose", "Keokuk", "Mount Pleasant"}
    nudge = {"West Point": (-4, -10, "right"), "Middletown": (3, 5, "left")}
    for ax, lim, names, title in (
        (axs[0], (-60.0, 20.0, -50.0, 25.0), wide, "Region and EPA sites"),
        (axs[1], (-1.5, 1.5, -0.8, 2.6), near, "Release points"),
    ):
        for line in plant:
            a = np.asarray(line)
            x, y = xy(a[:, 0], a[:, 1])
            ax.fill(x, y, color="#f0f0f0", ec=INK2, lw=0.8)
        monitors(ax, tuple(sorted(SITES)))
        ax.plot(fx, fy, "o", color=INK2, ms=6, mfc="white", mew=1.2, zorder=6)
        towns(ax, lim, names, nudge)
        frame(ax, lim, title)
        ax.set_xlabel("km east of source")
    for x, y in mags:
        axs[1].plot(x, y, "s", color=INK2, ms=5, zorder=5)
    axs[0].set_ylabel("km north of source")
    axs[1].annotate(
        "forecast-run point",
        (fx, fy),
        xytext=(8, 0),
        textcoords="offset points",
        fontsize=7,
        color=INK2,
        va="center",
    )
    fig.legend(
        handles=[
            Patch(fc="#f0f0f0", ec=INK2, label="plant boundary (DoD MIRTA)"),
            Line2D([], [], marker="s", ls="", color=INK2, ms=5, label="the two magazines"),
            Line2D([], [], marker="*", ls="", color=INK, ms=9, label="magazine midpoint"),
            Line2D([], [], marker="o", ls="", color=INK2, mfc="white", label="forecast-run point"),
            Line2D([], [], marker="^", ls="", color=INK, label="EPA sites"),
        ],
        loc="lower center",
        ncol=3,
        frameon=False,
        fontsize=7.5,
    )
    fig.tight_layout(rect=(0, 0.13, 1, 1))
    fig.savefig(out / "site_map.png", bbox_inches="tight")
    plt.close(fig)


def deposition_cases(runs: Path, out: Path) -> None:
    """Draw deposition after 8 hours for each case, with the Army's 26% zone."""
    army = json.loads((SCENARIO / "army-final-maps/outlines.json").read_text())["dep"]["zones"]
    lim = (-110.0, 15.0, -110.0, 15.0)
    fig, axs = plt.subplots(2, 2, figsize=(7.5, 7.4), sharex=True, sharey=True)
    for ax, (case, name) in zip(axs.flat, CASES, strict=True):
        r = load(runs / f"arch_{case}.html")
        ax.contourf(
            r["x"], r["y"], r["dep"], levels=[*DEP_LEVELS, 1e12], colors=[SEQ[0], SEQ[1], SEQ[3]]
        )
        if case == "mid":
            for line in army[0]["lines"]:
                a = np.asarray(line)
                x, y = xy(a[:, 0], a[:, 1])
                ax.plot(x, y, "--", color=ORANGE, lw=1.6)
        monitors(ax, ("AS01", "AS02", "AS03", "AS04"), label=case == "low")
        towns(ax, lim, MAP_TOWNS)
        frame(ax, lim, name)
    axis_labels(axs)
    fig.legend(
        handles=[
            Patch(color=SEQ[0], label="≥ 54 µg/m² (5 µg/ft²)"),
            Patch(color=SEQ[1], label="≥ 430 µg/m² (40 µg/ft²)"),
            Patch(color=SEQ[3], label="≥ 1,076 µg/m² (100 µg/ft²)"),
            Line2D([], [], marker="*", ls="", color=INK, ms=9, label="source"),
            Line2D([], [], marker="^", ls="", color=INK, label="EPA continuous monitors"),
            Line2D([], [], ls="--", color=ORANGE, label="Army 5 µg/ft² zone (26% panel)"),
        ],
        loc="upper center",
        ncol=3,
        frameon=False,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(out / "deposition_cases.png")
    plt.close(fig)


def iapuff_vs_hysplit(runs: Path, out: Path) -> None:
    """Draw the 5 µg/ft² line from IAPUFF and from HYSPLIT, as the archived maps carry it."""
    lim = (-110.0, 15.0, -110.0, 15.0)
    fig, axs = plt.subplots(2, 2, figsize=(7.5, 7.4), sharex=True, sharey=True)
    for ax, (case, name) in zip(axs.flat, CASES, strict=True):
        r = load(runs / f"arch_{case}.html")
        ax.contour(r["x"], r["y"], r["dep"], levels=[DEP_LEVELS[0]], colors=[BLUE], linewidths=1.8)
        ax.contour(
            r["x"],
            r["y"],
            r["hy_dep"],
            levels=[DEP_LEVELS[0]],
            colors=[ORANGE],
            linewidths=1.6,
            linestyles="--",
        )
        towns(ax, lim, MAP_TOWNS)
        frame(ax, lim, name)
    axis_labels(axs)
    fig.legend(
        handles=[
            Line2D([], [], color=BLUE, lw=1.8, label="IAPUFF, 54 µg/m² (5 µg/ft²) line"),
            Line2D([], [], color=ORANGE, lw=1.6, ls="--", label="HYSPLIT, same level"),
            Line2D([], [], marker="*", ls="", color=INK, ms=9, label="source"),
        ],
        loc="upper center",
        ncol=3,
        frameon=False,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out / "iapuff_vs_hysplit.png")
    plt.close(fig)


def monitor_map(runs: Path, out: Path) -> None:
    """Draw the highest hourly air for the 7% case on forecast and analyzed weather."""
    fig, ax = plt.subplots(figsize=(6.6, 6.8))
    lim = (-52.0, 8.0, -48.0, 8.0)
    for tag, col, ls in (("0905", BLUE, "-"), ("arch", ORANGE, "--")):
        r = load(runs / f"{tag}_low.html")
        for level, lw in ((0.1, 1.8), (1.0, 0.9)):
            ax.contour(
                r["x"], r["y"], r["air"], levels=[level], colors=[col], linewidths=lw, linestyles=ls
            )
    monitors(ax, ("AS01", "AS02", "AS03", "AS04", "AS06", "AS12", "AS13"))
    fx, fy = xy(m.LAT, m.LON)
    ax.plot(fx, fy, "o", color=INK2, ms=5, mfc="white")
    ax.annotate(
        "forecast-run\nrelease point",
        (fx, fy),
        xytext=(6, 0),
        textcoords="offset points",
        fontsize=7,
        color=INK2,
        va="center",
    )
    towns(ax, lim, {"Fort Madison", "Montrose"})
    frame(ax, lim, "Highest hourly mean lead in air, 7% case")
    ax.set_xlabel("km east of source")
    ax.set_ylabel("km north of source")
    ax.legend(
        handles=[
            Line2D(
                [], [], color=BLUE, lw=1.8, label="forecast weather: 0.1 (thick), 1 µg/m³ (thin)"
            ),
            Line2D([], [], color=ORANGE, lw=1.8, ls="--", label="analyzed weather: same levels"),
            Line2D(
                [],
                [],
                marker="^",
                ls="",
                color=INK,
                label="EPA sites (AS01 to AS04 continuous; AS06, AS12, AS13 filters)",
            ),
            Line2D([], [], marker="*", ls="", color=INK, ms=9, label="source (magazine midpoint)"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        frameon=False,
        fontsize=7.5,
    )
    fig.tight_layout()
    fig.savefig(out / "monitors.png", bbox_inches="tight")
    plt.close(fig)


def air_vs_distance(runs: Path, out: Path) -> None:
    """Draw the highest hourly air in 2 km rings from the source, each case."""
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    rings = np.arange(1, 131, 2.0)
    for (case, name), col in zip(CASES, SEQ, strict=True):
        r = load(runs / f"arch_{case}.html")
        dist = np.hypot(r["x"], r["y"])
        # the largest value in each 2 km ring; np.max(initial=nan) would return nan for all
        peak = [np.nanmax(r["air"][(dist >= b - 1) & (dist < b + 1)], initial=0.0) for b in rings]
        ax.plot(rings, peak, color=col, lw=2)
        ax.annotate(
            name,
            (rings[-1], peak[-1]),
            xytext=(5, 0),
            textcoords="offset points",
            fontsize=7.5,
            color=INK,
            va="center",
        )
    ax.axhline(PAC1, color=INK2, lw=1, ls=":")
    ax.annotate(
        "DOE PAC-1, 32 µg/m³ (60 min)",
        (128, PAC1),
        xytext=(0, 3),
        textcoords="offset points",
        ha="right",
        fontsize=7.5,
        color=INK2,
    )
    ax.set_yscale("log")
    ax.set_ylim(0.1, 3000)
    ax.set_xlim(0, 130)
    ax.set_xlabel("distance from source, km")
    ax.set_ylabel("highest hourly mean, µg/m³")
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.set_title("Highest hourly mean lead in air at each distance, analyzed weather", loc="left")
    fig.tight_layout()
    fig.savefig(out / "air_vs_distance.png", bbox_inches="tight")
    plt.close(fig)


def wind_profile(out: Path) -> None:
    """Draw HRRR forecast and analysis wind at the plant at 15 UTC (09:00 CST)."""
    fva = json.loads((SCENARIO / "postmortem/data/forecast_vs_analysis.json").read_text())["15"]
    rows = sorted((x for x in fva if x["analysis"]), key=lambda x: x["forecast"]["agl_m"])
    h = [x["forecast"]["agl_m"] for x in rows]
    fig, axs = plt.subplots(1, 2, figsize=(6.6, 3.8), sharey=True)
    for ax, key, label in (
        (axs[0], "from", "wind direction, degrees (blowing from)"),
        (axs[1], "ms", "wind speed, m/s"),
    ):
        ax.plot([x["forecast"][key] for x in rows], h, "-o", color=BLUE, lw=2, ms=5, mec="white")
        ax.plot([x["analysis"][key] for x in rows], h, "--s", color=ORANGE, lw=2, ms=5, mec="white")
        ax.set_xlabel(label)
        ax.grid(color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.axhline(CLOUD_TOP_M, color=INK2, lw=1, ls=":")
    axs[0].set_ylabel("height above ground, m")
    axs[0].annotate(
        "cloud top, 251 m",
        (axs[0].get_xlim()[1], CLOUD_TOP_M),
        xytext=(-2, 3),
        textcoords="offset points",
        ha="right",
        fontsize=7.5,
        color=INK2,
    )
    axs[0].set_title("Wind at the plant, 09:00 CST", loc="left")
    axs[1].legend(
        handles=[
            Line2D([], [], color=BLUE, marker="o", lw=2, label="HRRR forecast"),
            Line2D([], [], color=ORANGE, marker="s", ls="--", lw=2, label="HRRR analysis"),
        ],
        frameon=False,
        fontsize=8,
        loc="lower right",
    )
    fig.tight_layout()
    fig.savefig(out / "wind_profile.png")
    plt.close(fig)


#: One-at-a-time tests of the 7% case, as the site's monitor brief ran them: row label,
#: then the brief's run name for HYSPLIT and for IAPUFF on analyzed weather (None: not run).
SENSITIVITY_ROWS: tuple[tuple[str, str | None, str | None], ...] = (
    ("As published", "published", "published"),
    ("Source 300 m north", "north", "north"),
    ("Source 300 m south", "south", "south"),
    ("Source 300 m east", "east", "east"),
    ("Source 300 m west", "west", "west"),
    ("Blast at 08:50", "t0850", None),
    ("Blast at 09:10", "t0910", "t0910"),
    ("Half released over 30 min", "split", None),
    ("Lead in upper half of cloud", "top_heavy", None),
    ("Lead in lower half of cloud", "bottom_heavy", None),
    ("Cloud top 115 m", "115", None),
    ("Cloud top 61 m", "61", None),
    ("KBLT 1 (Beljaars-Holtslag)", "kblt1", None),
    ("KBLT 3 (TKE)", "kblt3", None),
    ("KBLT 5 (Hanna)", "kblt5", None),
    ("KMIXD 1 (temperature)", "kmixd1", None),
    ("KMIXD 2 (TKE)", "kmixd2", None),
    ("KMIXD 3 (Richardson)", "kmixd3", None),
)
FLOOR = 1e-3  # µg/m³: values below are drawn at the axis floor as open markers


def sensitivity(out: Path) -> None:
    """Draw the highest hourly air at AS01 in each one-at-a-time test, log scale."""
    sens = NUMBERS["sensitivity"]
    fig, ax = plt.subplots(figsize=(6.8, 5.2))
    n = len(SENSITIVITY_ROWS)
    for i, (_, hy, tr) in enumerate(SENSITIVITY_ROWS):
        y = n - 1 - i
        for run, model, col, marker, dy in (
            (hy, "hysplit", ORANGE, "o", 0.15),
            (tr, "analysis", BLUE, "s", -0.15),
        ):
            if run is None:
                continue
            v = sens[model][run]["air_ugm3"]["AS01"]
            below = v < FLOOR
            ax.plot(
                max(v, FLOOR),
                y + dy,
                marker,
                ms=6,
                color=col,
                mfc="white" if below else col,
                mec=col,
                mew=1.4,
                zorder=4,
            )
    fc = sens["forecast"]["published"]["air_ugm3"]["AS01"]
    ax.axvline(fc, color=INK2, lw=1, ls=":")
    ax.annotate(
        f"IAPUFF on forecast\nweather, {fc:.0f} µg/m³",
        (fc, n - 0.6),
        xytext=(-4, 0),
        textcoords="offset points",
        ha="right",
        va="top",
        fontsize=7.5,
        color=INK2,
    )
    ax.set_yticks(range(n), [r[0] for r in reversed(SENSITIVITY_ROWS)])
    ax.set_xscale("log")
    ax.set_xlim(FLOOR * 0.7, 30)
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xlabel("highest hourly mean at AS01, µg/m³ (7% case, analyzed weather)")
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    ax.set_title("One-at-a-time tests at the nearest monitor", loc="left")
    ax.legend(
        handles=[
            Line2D([], [], marker="o", ls="", color=ORANGE, label="HYSPLIT"),
            Line2D([], [], marker="s", ls="", color=BLUE, label="IAPUFF"),
            Line2D(
                [], [], marker="o", ls="", color=INK2, mfc="white", label="below 0.001 (or zero)"
            ),
        ],
        loc="lower right",
        frameon=True,
        framealpha=1,
        edgecolor="white",
        fontsize=7.5,
    )
    fig.tight_layout()
    fig.savefig(out / "sensitivity.png")
    plt.close(fig)


def main(runs: Path, out: Path) -> None:
    """Draw every figure into ``out``."""
    out.mkdir(parents=True, exist_ok=True)
    site_map(out)
    iapuff_vs_hysplit(runs, out)
    monitor_map(runs, out)
    deposition_cases(runs, out)
    air_vs_distance(runs, out)
    wind_profile(out)
    sensitivity(out)
    print(f"figures in {out}")


if __name__ == "__main__":
    if len(sys.argv) not in {2, 3}:
        sys.exit(__doc__)
    main(
        Path(sys.argv[1]),
        Path(sys.argv[2])
        if len(sys.argv) == 3
        else Path(__file__).resolve().parents[1] / "figures",
    )
