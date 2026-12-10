#!/usr/bin/env python3
"""Check 2 of TURBULENCE.md, offline: the model against NOAA's HYSPLIT on four past days.

    python3 tools/four_day_hysplit.py OUT_DIR
    python3 tools/four_day_hysplit.py OUT_DIR --figure docs/turbulence/four_day_ratios.png
    python3 tools/four_day_hysplit.py OUT_DIR --deposition isc3,calpuff,aermod

The script runs the site's EPA permit release (9,700 lb of lead azide, all of its lead
airborne) for 5 hours from each of the four release times. It runs each one with each
deposition scheme of ``--deposition`` (by default Zhang's and Emerson's), and with the
turbulence spread (the site's maps) and with the Briggs curves. The runs use the HRRR
weather saved in ``validation/hysplit-backtest/weather/``, with downloads off.

The script writes ``OUT_DIR/<case>-<deposition>-<spread>.html`` (it replaces any from an
earlier run) and ``OUT_DIR/scores.json``. It prints each run's numbers and ours / HYSPLIT
as Markdown tables, and a summary of each set of ratios. Each run takes seconds, and four
runs go at a time. ``--score-only`` scores the maps already in OUT_DIR.

The Briggs runs read the same weather. With Zhang's or Emerson's deposition, they ask
Open-Meteo for the same variables except ``temperature_2m``. Only the turbulence spread
and the regulatory deposition schemes use it. Thus the request is different, and so is the
key of the saved answer. ``OUT_DIR/weather-briggs/`` holds a copy of each file without
that variable.

This script does not run HYSPLIT. It compares each run with two sets of HYSPLIT 5.4.2
numbers, both on NOAA ARL's archived HRRR, with 3D particles:

- HYSPLIT with the same fixed deposition speeds as the run (``same_speeds``). HYSPLIT
  also took these speeds as the particles' settling speeds. For Zhang's and Emerson's
  speeds, the numbers are the ones in TURBULENCE.md (``HYSPLIT``). For the regulatory
  schemes' speeds, they come from ``HYSPLIT_RUNS``, if it has them.
- HYSPLIT in resistance mode, from ``HYSPLIT_RUNS``. This mode works out settling from
  each size and density, and dry deposition by HYSPLIT's resistance scheme. Every run
  has these.

``tools/hysplit_settling.py`` estimates what the settling speeds change. ``--figure`` (it
needs matplotlib) draws ours / HYSPLIT with Zhang's speeds for both spreads.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Any

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "scenarios" / "iowa-aap-lead-azide"
WEATHER = ROOT / "validation" / "hysplit-backtest" / "weather"
sys.path[:0] = [str(ROOT), str(SCENARIO)]

import forecast_summary as fs  # noqa: E402
import make_map_picker as mmp  # noqa: E402

from dispersal.deposition import DEPOSITION_SCHEMES, REGULATORY_SCHEMES  # noqa: E402
from dispersal.turbulence import spread_weather  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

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
#: The default deposition schemes: the two that HYSPLIT's published runs used.
DEPOSITION = ("zhang", "emerson")
#: The spread methods run (``--spread``): the site's maps use the turbulence spread.
SPREADS = ("turbulence", "briggs")
#: The hourly variable that only ``--spread turbulence`` and the regulatory deposition
#: schemes ask Open-Meteo for.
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
#: HYSPLIT's numbers from ``validation/hysplit-backtest/run_backtest.sh``, in the order of
#: ``METRICS``. ``<case>-resistance`` is its resistance mode. ``<case>-zhang`` and
#: ``<case>-emerson`` are the published inputs again, unrounded. ``<case>-isc3``,
#: ``<case>-calpuff`` and ``<case>-aermod`` have each regulatory scheme's fixed speeds.
HYSPLIT_RUNS = ROOT / "validation" / "hysplit-backtest" / "hysplit_scores.json"
#: The numbers that the summaries leave out. On the windy day, ours in hour 5 is under
#: 0.02 ug/m3, and HYSPLIT's is about 1 (TURBULENCE.md).
SKIP = frozenset({("windy", "peak air h5")})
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
    """Copy a saved weather file without ``TURBULENCE_ONLY``, for the Briggs runs that skip it.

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


def run_all(out: Path, jobs: int, deposition: Sequence[str] = DEPOSITION) -> None:
    """Make the runs of each case, scheme and spread, ``jobs`` at a time, with downloads off."""
    env = dict(os.environ, PUFF_MET_CACHE_ONLY="1", **mmp.ONE_THREAD)
    (out / "weather-briggs").mkdir(exist_ok=True)
    todo = []
    for case, time in CASES.items():
        full, briggs = WEATHER / f"{case}.json", out / "weather-briggs" / f"{case}.json"
        briggs_weather(full, briggs)
        for dep, spread in itertools.product(deposition, SPREADS):
            html = out / f"{case}-{dep}-{spread}.html"
            html.unlink(missing_ok=True)  # never score a map left from an older run
            # the run asks for TURBULENCE_ONLY if its spread or deposition scheme needs it
            asks = spread_weather(argparse.Namespace(spread=spread, deposition=dep))
            weather = full if TURBULENCE_ONLY in asks else briggs
            cmd = [sys.executable, str(ROOT / "puff_dispersal.py"), "--time", time, *MODEL_ARGS]
            cmd += ["--spread", spread, "--met-cache", str(weather), "-o", str(html)]
            cmd += ["--deposition", dep]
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


def resistance(path: Path = HYSPLIT_RUNS) -> dict[str, list[float]]:
    """Return HYSPLIT's numbers in resistance mode for each case, in the order of ``METRICS``."""
    runs = json.loads(path.read_text(encoding="utf-8"))
    return {case: runs[f"{case}-resistance"] for case in CASES}


def same_speeds(path: Path = HYSPLIT_RUNS) -> dict[tuple[str, str], Sequence[float]]:
    """Return HYSPLIT's numbers with the same fixed speeds as each run, by case and scheme.

    Zhang's and Emerson's come from ``HYSPLIT``. The regulatory schemes' come from
    ``path``, for each ``<case>-<scheme>`` that it has.
    """
    runs = json.loads(path.read_text(encoding="utf-8"))
    refs: dict[tuple[str, str], Sequence[float]] = dict(HYSPLIT)
    for case, dep in itertools.product(CASES, REGULATORY_SCHEMES):
        if f"{case}-{dep}" in runs:
            refs[case, dep] = runs[f"{case}-{dep}"]
    return refs


def score(
    ours: list[float], res: Sequence[float], same: Sequence[float] | None = None
) -> dict[str, Any]:
    """Score one run against HYSPLIT in resistance mode, and with the same speeds if it ran them.

    The keys are ``ours``, ``resistance`` (HYSPLIT's numbers in that mode) and
    ``resistance_ratio``. With ``same``, HYSPLIT's numbers with the run's speeds, there are
    also ``hysplit`` and ``ratio``.
    """
    out: dict[str, Any] = {"ours": ours, "resistance": list(res)}
    out["resistance_ratio"] = [x / r for x, r in zip(ours, res, strict=True)]
    if same is not None:
        out["hysplit"] = list(same)
        out["ratio"] = [x / r for x, r in zip(ours, same, strict=True)]
    return out


def spread_factor(runs: Iterable[tuple[str, Sequence[float]]]) -> tuple[float, int, int]:
    """Return how far a set of ratios is from 1: the typical factor, and how many are within 2x.

    Each item of ``runs`` is a case and its ratios, in the order of ``METRICS``. The factor
    of a ratio r is the larger of r and 1/r. The function returns the geometric mean of the
    factors, the number of ratios within 2x and the number of ratios. A ratio is within 2x
    if it shows as 0.50x to 2.00x with two decimals, as in the tables. ``SKIP`` stays out.
    """
    kept = [
        r
        for case, ratios in runs
        for metric, r in zip(METRICS, ratios, strict=True)
        if (case, metric) not in SKIP
    ]
    factor = math.exp(sum(abs(math.log(r)) for r in kept) / len(kept))
    return factor, sum(0.5 <= round(r, 2) <= 2 for r in kept), len(kept)


def score_all(out: Path, deposition: Sequence[str]) -> dict[str, Any]:
    """Score the maps in ``out`` of each case, scheme and spread."""
    res, same = resistance(), same_speeds()
    return {
        f"{case}-{dep}-{spread}": score(
            metrics(out / f"{case}-{dep}-{spread}.html"), res[case], same.get((case, dep))
        )
        for case, dep, spread in itertools.product(CASES, deposition, SPREADS)
    }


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
    for ratio, title in (
        ("ratio", "Ours / HYSPLIT, same deposition speeds"),
        ("resistance_ratio", "Ours / HYSPLIT in resistance mode"),
    ):
        print(f"\n{title}:\n")
        print("| Case | Deposition | Spread | Peak air h1 / h2 / h3 / h5 | Air >= PAC-1 |", end="")
        print(" Ground >=100 / >=40 / >=5 | Lead deposited |")
        print("|---" * 7 + "|")
        for key, s in scores.items():
            if ratio in s:
                r = [f"{x:.2f}x" for x in s[ratio]]
                print(f"| {' | '.join(key.split('-'))} | {' / '.join(r[:4])} | {r[4]} |", end="")
                print(f" {' / '.join(r[5:8])} | {r[8]} |")
    summary(scores)


def summary(scores: dict[str, Any]) -> None:
    """Print how far each set of ratios is from 1 (see ``spread_factor``)."""
    print("\nThe typical factor off HYSPLIT (geometric mean), without the windy day's hour 5:\n")
    print("| Spread | Deposition | HYSPLIT | Factor | Within 2x |")
    print("|---|---|---|---|---|")
    runs = [key.split("-") for key in scores]
    deps = list(dict.fromkeys(dep for _, dep, _ in runs))
    groups: list[tuple[str, ...]] = [(dep,) for dep in deps]
    groups += [DEPOSITION] if set(DEPOSITION) <= set(deps) else []
    for spread, group, (ratio, ref) in itertools.product(
        SPREADS, groups, (("ratio", "same speeds"), ("resistance_ratio", "resistance mode"))
    ):
        found = [(c, scores[f"{c}-{d}-{sp}"]) for c, d, sp in runs if d in group and sp == spread]
        if any(ratio in run for _, run in found):
            factor, near, n = spread_factor((c, run[ratio]) for c, run in found)
            print(f"| {spread} | {' + '.join(group)} | {ref} | {factor:.2f} | {near} of {n} |")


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


def schemes(text: str) -> tuple[str, ...]:
    """Parse ``--deposition``: deposition schemes of the model, separated by commas."""
    names = tuple(dict.fromkeys(t.strip() for t in text.split(",") if t.strip()))
    if not names or not set(names) <= set(DEPOSITION_SCHEMES):
        msg = f"give one or more of {', '.join(DEPOSITION_SCHEMES)}, separated by commas"
        raise argparse.ArgumentTypeError(msg)
    return names


def main(argv: list[str] | None = None) -> None:
    """Run the four days (unless ``--score-only``), then score, print and draw."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", type=Path, help="directory for the maps and scores.json")
    p.add_argument("--score-only", action="store_true", help="score the maps already in OUT")
    p.add_argument("--figure", type=Path, help="also draw ours / HYSPLIT to this PNG")
    p.add_argument("--jobs", type=int, default=mmp.PARALLEL_RUNS, help="runs at a time")
    p.add_argument(
        "--deposition",
        type=schemes,
        default=DEPOSITION,
        help="deposition schemes to run, separated by commas (default: zhang,emerson)",
    )
    a = p.parse_args(argv)
    if a.figure and "zhang" not in a.deposition:
        p.error("--figure needs the zhang runs")
    out = a.out.resolve()  # the runs start in the repo root
    out.mkdir(parents=True, exist_ok=True)
    if not a.score_only:
        run_all(out, a.jobs, a.deposition)
    scores = score_all(out, a.deposition)
    (out / "scores.json").write_text(
        json.dumps({"metrics": METRICS, "runs": scores}, indent=1), encoding="utf-8"
    )
    report(scores)
    if a.figure:
        figure(scores, a.figure)
        print(f"\nwrote {a.figure}")


if __name__ == "__main__":
    main()
