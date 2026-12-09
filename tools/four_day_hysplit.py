#!/usr/bin/env python3
"""Check 2 of TURBULENCE.md, offline: the model against NOAA's HYSPLIT on four past days.

    python3 tools/four_day_hysplit.py OUT_DIR
    python3 tools/four_day_hysplit.py OUT_DIR --figure docs/turbulence/four_day_ratios.png

The script runs the site's EPA permit release (9,700 lb of lead azide, all of its lead
airborne) for 5 hours from each of the four release times. It runs each one with Zhang's
and with Emerson's deposition speeds, and with the turbulence spread (the site's maps) and
with the Briggs curves. The runs use the HRRR weather saved in
``validation/hysplit-backtest/weather/``, with downloads off.

The script writes ``OUT_DIR/<case>-<deposition>-<spread>.html`` (it replaces any from an
earlier run) and ``OUT_DIR/scores.json``. It prints each run's numbers and ours / HYSPLIT
as Markdown tables. Each run takes seconds, and four runs go at a time. ``--score-only``
scores the maps already in OUT_DIR.

The Briggs runs read the same weather. They ask Open-Meteo for the same variables except
``temperature_2m``, which only the turbulence spread uses. Thus the request is different,
and so is the key of the saved answer. ``OUT_DIR/weather-briggs/`` holds a copy of each
file without that variable.

This script does not run HYSPLIT. Its numbers are the ones in TURBULENCE.md. They come
from HYSPLIT 5.4.2 on NOAA ARL's archived HRRR, with 3D particles and with this model's
deposition speeds. HYSPLIT also took these speeds as the particles' settling speeds.
``tools/hysplit_settling.py`` measures what that changes. ``--figure`` (it needs
matplotlib) draws ours / HYSPLIT with Zhang's speeds for both spreads.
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
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "scenarios" / "iowa-aap-lead-azide"
WEATHER = ROOT / "validation" / "hysplit-backtest" / "weather"
sys.path[:0] = [str(ROOT), str(SCENARIO)]

import forecast_summary as fs  # noqa: E402
import make_map_picker as mmp  # noqa: E402

#: Release time (CST) of each case, and the weather saved for it (``WEATHER/<case>.json``).
CASES = {
    "overcast": "2026-11-23T12:00-06:00",
    "sunny": "2026-11-19T12:00-06:00",
    "windy": "2026-11-22T12:00-06:00",
    "evening": "2026-11-19T18:00-06:00",
}
CASE_LABELS = {
    "overcast": "Overcast\n(class D)",
    "sunny": "Sunny\n(B–C)",  # noqa: RUF001 - an en dash, as in the tables
    "windy": "Windy\n(D)",
    "evening": "Stable evening\n(F)",
}
DEPOSITION = ("zhang", "emerson")
#: The spread methods run (``--spread``): the site's maps use the turbulence spread.
SPREADS = ("turbulence", "briggs")
#: The hourly variable that only ``--spread turbulence`` asks Open-Meteo for.
TURBULENCE_ONLY = "temperature_2m"
#: The first runs were on Nov. 25, 2026. As of that time, the model asks Open-Meteo's
#: forecast API for these days. The saved weather holds its answers to those requests
#: (fetched again on Dec. 7, 2026).
AS_OF = "2026-11-25T18:00:00+00:00"
#: The site's settings for its EPA permit case (make_map_picker.py), on a 120 km test map.
MODEL_ARGS = [
    *("--lat", "40.825518", "--lon", "-91.266502"),
    *("--material", "lead-azide", "--explosive-mass", "9700lb", "--specific-energy", "1.64"),
    *("--shots", "2", "--confinement", "earth-covered", "--land-use", "crops"),
    *("--hours", "5", "--dt", "60", "--grid", "360", "--release-case", "permit-100"),
    *("--weather-model", "ncep_hrrr_conus", "--extent-km", "120", "--as-of", AS_OF),
]

#: Each run's numbers, in this order.
METRICS = (
    "peak air h1",
    "peak air h2",
    "peak air h3",
    "peak air h5",
    "air >= PAC-1",
    "ground >= 100",
    "ground >= 40",
    "ground >= 5",
    "lead deposited",
)
#: HYSPLIT 5.4.2 on NOAA ARL's archived HRRR, with this model's deposition speeds as its
#: settling speeds too (TURBULENCE.md, Check 2). The numbers are:
#:
#: - the highest hourly mean in its 0-10 m layer in hours 1, 2, 3 and 5 (ug/m3);
#: - the farthest an hourly mean reached PAC-1 (mi);
#: - the farthest the ground reached 100, 40 and 5 ug/ft2 after 5 hours (mi);
#: - lead deposited (lb).
HYSPLIT: dict[tuple[str, str], tuple[float, ...]] = {
    ("overcast", "zhang"): (1000, 21, 13, 9, 12, 5.9, 14, 69, 595),
    ("overcast", "emerson"): (1007, 20, 13, 7, 11, 8.0, 15, 70, 778),
    ("sunny", "zhang"): (801, 15, 8, 9, 8.2, 5.3, 11, 87, 677),
    ("sunny", "emerson"): (803, 14, 8, 9, 8.8, 6.2, 17, 90, 886),
    ("windy", "zhang"): (636, 15, 8, 1, 14, 11, 16, 84, 507),
    ("windy", "emerson"): (641, 15, 8, 1, 15, 12, 20, 84, 662),
    ("evening", "zhang"): (1742, 554, 495, 97, 45, 23, 38, 53, 1662),
    ("evening", "emerson"): (1863, 622, 544, 106, 39, 26, 40, 56, 2377),
}
#: The figure's panels: (metric, title).
PANELS = (
    ("air >= PAC-1", "Air ≥ PAC-1"),
    ("ground >= 100", "Ground ≥100 µg/ft²"),
    ("ground >= 40", "Ground ≥40 µg/ft²"),
    ("peak air h3", "Peak air, hour 3"),
)
#: The figure's series, one per spread, and each one's legend label.
SERIES = {"briggs": "Briggs curves", "turbulence": "Turbulence (the site's maps)"}
#: Marker and color of each series (categorical slots 1-2, checked for color-blind
#: separation; the shapes differ too).
STYLE = {
    "briggs": ("o", "#257de0"),
    "turbulence": ("s", "#f47230"),
}
INK, MUTED, GRID, PAPER = "#191919", "#666666", "#dddddd", "#fcfcfa"


def briggs_weather(src: Path, dst: Path) -> None:
    """Copy a saved weather file without ``TURBULENCE_ONLY``, as the Briggs runs ask for it.

    The request URLs are the file's keys (also under ``__fetched__``). Thus the variable
    comes out of each URL's list of hourly variables, and also out of each answer.
    """
    tag = "," + TURBULENCE_ONLY

    def drop(point: dict[str, Any]) -> dict[str, Any]:
        for part in ("hourly", "hourly_units"):
            point.get(part, {}).pop(TURBULENCE_ONLY, None)
        return point

    out: dict[str, Any] = {}
    for key, value in json.loads(src.read_text(encoding="utf-8")).items():
        if key == "__fetched__":
            out[key] = {k.replace(tag, ""): v for k, v in value.items()}
        elif isinstance(value, list):
            out[key.replace(tag, "")] = [drop(p) for p in value]
        else:
            out[key.replace(tag, "")] = drop(value)
    dst.write_text(json.dumps(out), encoding="utf-8")


def run_all(out: Path, jobs: int) -> None:
    """Make the sixteen runs, ``jobs`` at a time, with downloads off."""
    env = dict(os.environ, PUFF_MET_CACHE_ONLY="1", **mmp.ONE_THREAD)
    (out / "weather-briggs").mkdir(exist_ok=True)
    todo = []
    for case, time in CASES.items():
        weather = {"turbulence": WEATHER / f"{case}.json"}
        weather["briggs"] = out / "weather-briggs" / f"{case}.json"
        briggs_weather(weather["turbulence"], weather["briggs"])
        for dep, spread in itertools.product(DEPOSITION, SPREADS):
            html = out / f"{case}-{dep}-{spread}.html"
            html.unlink(missing_ok=True)  # never score a map left from an older run
            cmd = [sys.executable, str(ROOT / "puff_dispersal.py"), "--time", time, *MODEL_ARGS]
            cmd += ["--spread", spread, "--met-cache", str(weather[spread]), "-o", str(html)]
            cmd += ["--deposition", "emerson"] if dep == "emerson" else []
            todo.append((f"{case} {dep} {spread}", cmd))

    def run(job: tuple[str, list[str]]) -> str:
        name, cmd = job
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False, cwd=ROOT)  # noqa: S603
        tail = r.stderr.strip().splitlines()[-1:] if r.returncode else []
        return f"{name}: " + ("ok" if not r.returncode else f"FAILED {tail}")

    with ThreadPoolExecutor(jobs) as ex:
        for line in ex.map(run, todo):
            print(line, flush=True)


def metrics(path: Path) -> list[float]:
    """Return a map's numbers in the order of ``METRICS`` (ug/m3, mi and lb)."""
    d = fs.load_map(path)
    hours = d["hours"]
    peak = [hours[h - 1]["cmax"] * 1e9 for h in (1, 2, 3, 5)]
    pac = fs.zone_stats(d, fs.field(d, "conc").max(axis=0), fs.PAC1_KG_M3)[0] / fs.MI
    dep = fs.field(d, "dep")[-1]
    ground = [fs.zone_stats(d, dep, u * fs.KG_M2_PER_UG_FT2)[0] / fs.MI for u in (100, 40, 5)]
    lb = (hours[-1]["dry"] + hours[-1]["wet"]) / fs.KG_PER_LB
    return [*peak, pac, *ground, lb]


def _mi(x: float) -> str:
    return f"{x:.1f}" if x < 10 else f"{x:.0f}"


def report(scores: dict[str, Any]) -> None:
    """Print each run's numbers and ours / HYSPLIT as Markdown tables."""
    print("| Case | Deposition | Spread | Peak air h1 / h2 / h3 / h5 (ug/m3) |", end="")
    print(" Air >= PAC-1 | Ground >=100 / >=40 / >=5 ug/ft2 | Lead deposited |")
    print("|---|---|---|---|---|---|---|")
    for key, s in scores.items():
        v = s["ours"]
        print(
            f"| {' | '.join(key.split('-'))} | {' / '.join(f'{x:,.0f}' for x in v[:4])} | "
            f"{_mi(v[4])} mi | {' / '.join(_mi(x) for x in v[5:8])} mi | {v[8]:,.0f} lb |"
        )
    cols = (4, 5, 6, 7, 0, 1, 2)
    print("\nOurs / HYSPLIT, same deposition speeds:\n")
    print("| Case | Deposition | Spread | Air >= PAC-1 | Ground >=100 | Ground >=40 |", end="")
    print(" Ground >=5 | Peak air h1 | Peak air h2 | Peak air h3 |")
    print("|---" * 10 + "|")
    for key, s in scores.items():
        cells = " | ".join(f"{s['ratio'][i]:.1f}x" for i in cols)
        print(f"| {' | '.join(key.split('-'))} | {cells} |")


def figure(scores: dict[str, Any], path: Path) -> None:
    """Draw ours / HYSPLIT with Zhang's speeds for both spreads."""
    import matplotlib as mpl  # noqa: PLC0415 - only the figure needs matplotlib

    mpl.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415
    from matplotlib.lines import Line2D  # noqa: PLC0415

    mpl.rcParams["font.family"] = ["Inter", "DejaVu Sans"]
    index = {m: i for i, m in enumerate(METRICS)}
    ratios = {
        spread: {
            case: [scores[f"{case}-zhang-{spread}"]["ratio"][index[m]] for m, _ in PANELS]
            for case in CASES
        }
        for spread in SERIES
    }
    fig, axes = plt.subplots(1, len(PANELS), figsize=(13.2, 4.1), sharey=True, facecolor=PAPER)
    ticks = [0.5, 1, 2, 4]
    for k, (ax, (_, title)) in enumerate(zip(axes, PANELS, strict=True)):
        ax.set_facecolor(PAPER)
        for t in ticks:
            ax.axvline(t, color=MUTED if t == 1 else GRID, lw=1, ls="--" if t == 1 else "-")
        for j, (name, rows) in enumerate(ratios.items()):
            marker, color = STYLE[name]
            for i, case in enumerate(CASES):
                y = i + (j - (len(ratios) - 1) / 2) * 0.3
                ax.plot(rows[case][k], y, marker, color=color, ms=8, mec=PAPER, mew=1.5)
        ax.set_xscale("log")
        ax.set_xlim(0.35, 7)
        ax.set_xticks(ticks, [f"{t:g}×" for t in ticks])  # noqa: RUF001 - a times sign
        ax.minorticks_off()
        ax.set_title(title, loc="left", fontsize=11, color=INK)
        ax.tick_params(colors=MUTED, length=0, labelsize=10)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(MUTED)
    axes[0].set_yticks(range(len(CASES)), [CASE_LABELS[c] for c in CASES])
    axes[0].set_ylim(len(CASES) - 0.5, -0.5)
    handles = [
        Line2D([], [], marker=m, color=c, ls="", ms=8, label=SERIES[n])
        for n, (m, c) in STYLE.items()
    ]
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.09, 0.85),
        ncol=len(STYLE),
        frameon=False,
        fontsize=10,
        labelcolor=INK,
    )
    fig.suptitle(
        "Ours ÷ HYSPLIT on four archived days, with Zhang's deposition speeds; "
        "1 = agreement, above 1 = higher than HYSPLIT\n"
        "Both series: the same code, weather and starting cloud (HYSPLIT starts from its own)",
        x=0.09,
        y=0.98,
        ha="left",
        fontsize=12,
        color=INK,
        linespacing=1.5,
    )
    fig.subplots_adjust(left=0.09, right=0.99, top=0.68, bottom=0.1, wspace=0.08)
    fig.savefig(path, dpi=200, facecolor=PAPER, metadata={"Software": None})
    plt.close(fig)


def main(argv: list[str] | None = None) -> None:
    """Run the four days (unless ``--score-only``), then score, print and draw."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", type=Path, help="directory for the maps and scores.json")
    p.add_argument("--score-only", action="store_true", help="score the maps already in OUT")
    p.add_argument("--figure", type=Path, help="also draw ours / HYSPLIT to this PNG")
    p.add_argument("--jobs", type=int, default=mmp.PARALLEL_RUNS, help="runs at a time")
    a = p.parse_args(argv)
    out = a.out.resolve()  # the runs start in the repo root
    out.mkdir(parents=True, exist_ok=True)
    if not a.score_only:
        run_all(out, a.jobs)
    scores: dict[str, Any] = {}
    for case, dep, spread in itertools.product(CASES, DEPOSITION, SPREADS):
        ours = metrics(out / f"{case}-{dep}-{spread}.html")
        ref = HYSPLIT[case, dep]
        ratio = [x / r for x, r in zip(ours, ref, strict=True)]
        scores[f"{case}-{dep}-{spread}"] = {"ours": ours, "hysplit": list(ref), "ratio": ratio}
    (out / "scores.json").write_text(
        json.dumps({"metrics": METRICS, "runs": scores}, indent=1), encoding="utf-8"
    )
    report(scores)
    if a.figure:
        figure(scores, a.figure)
        print(f"\nwrote {a.figure}")


if __name__ == "__main__":
    main()
