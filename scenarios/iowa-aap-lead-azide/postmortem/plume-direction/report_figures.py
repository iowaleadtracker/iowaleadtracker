"""The plume-direction report's four figures, drawn from its saved results.

``report.py`` calls ``draw_all``. The figures use one color for each group of weather
sources, in a fixed order. Orange is the references (the forecast at 9 a.m. and the HRRR
as Open-Meteo served it), and blue is the analyses. Aqua is the analyses turned to the
airports, and violet the analyses turned to the airports and the road stations. These four
pass the color-vision checks of the palette tool used for them. Their contrast against white
is low for two of them, so every mark also has a text label or a table.

Along the bottom of each figure, a note gives the blast and the case. Under it, a line
names the site and gives the day the figure was drawn, as on the brief's run pictures
(``monitor-placement-brief/brief_runs.py``).
"""

from __future__ import annotations

import io
import json
import math
from typing import TYPE_CHECKING, Any

import matplotlib as mpl
import numpy as np
import plume_lib as pl

mpl.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.offsetbox import AnchoredOffsetbox, HPacker, TextArea
from matplotlib.ticker import PercentFormatter
from PIL import Image

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from numpy.lib.npyio import NpzFile

FIGURES = pl.HERE / "figures"
ORANGE, BLUE, AQUA, VIOLET = "#f47230", "#257de0", "#00b894", "#6a4ce2"
TEXT, MUTED, GRID, GRAY = "#191919", "#666666", "#e5e5e5", "#999999"
COLORS = {pl.REFERENCE: ORANGE, pl.ANALYZED: BLUE, pl.AIRPORTS: AQUA, pl.ALL_STATIONS: VIOLET}
DPI = 200
#: The note along the bottom of a figure of model results, as on the brief's run pictures.
NOTE = (
    "Blast Nov. 25, 2026, 9 a.m. CST. Model estimates, not measurements. "
    "7% of the lead airborne. Unofficial."
)
CREDIT = "Iowa Lead Tracker · iowaleadtracker.com"
#: The day when the script last drew the figures from changed results or a changed design.
#: Set it by hand, not from the clock, so that a redraw without a change gives the same
#: files.
DRAWN = "Dec. 10, 2026"
FOOTER_IN = 0.36  # height of the note and the credit line, inches
#: The agreement maps' classes: one blue, light to dark. In OKLab, each step darkens the
#: blue by 12 to 14 points of lightness (86, 73, 59, 47, 34), so each class is as distinct
#: from the next as the others are.
SHARES = ("#b6d5f8", "#6aabf1", "#257de0", "#1757ac", "#073470")
SHARE_LEVELS = (0.05, 0.2, 0.4, 0.6, 0.8, 1.0001)
MAP_LON, MAP_LAT = (-91.95, -91.03), (40.35, 40.98)
COSLAT = math.cos(math.radians(pl.LAT0))
ROAD_NAMES = {"RBUI4": "US 34", "RMPI4": "US 218"}
#: A white edge that keeps a label readable on the dark fills of the maps.
HALO = [pe.withStroke(linewidth=2, foreground="white")]
#: Where each station's label sits in Figure 3, on the side the wind comes from:
#: (degrees east, degrees north, alignment across, alignment up).
WIND_LABELS = {
    "BRL": (0.012, -0.012, "left", "top"),
    "RBUI4": (0.012, 0.004, "left", "bottom"),
    "FSW": (0.012, 0.0, "left", "center"),
    "MPZ": (0.012, 0.006, "left", "bottom"),
    "RMPI4": (-0.012, 0.0, "right", "center"),
}
#: Arrow length in Figure 3 (miles for each knot).
MILES_PER_KT = 0.32


def _bearings() -> dict[str, float]:
    """Return the bearings of EPA's named sites from the modeled source (degrees)."""
    out = {}
    for name, (la, lo) in pl.epa_sites().items():
        if name in pl.XACT + pl.FILTERS:
            out[name] = pl.bl.dist_brg(la, lo)[1]
    return out


def _source_rows() -> list[tuple[str, pl.Source | None]]:
    """Return the rows of the paths figure, top first: a group's name, then its sources."""
    rows: list[tuple[str, pl.Source | None]] = []
    for group in pl.GROUPS:
        rows.append((group, None))
        rows += [(s.label, s) for s in pl.SOURCES if s.group == group]
    return rows


def _row(ax: Axes, y: float, s: pl.Source, runs: list[dict[str, Any]]) -> None:
    """Draw one source's paths at 10 miles: a small dot per run, a large one for the base."""
    color = COLORS[s.group]
    base = pl.base_option(s.key)
    paths = [
        (r["rings"]["10"]["path"], r["option"])
        for r in runs
        if r["rings"]["10"] and r["option"] not in pl.NOT_OPTIONS
    ]
    jitter = (np.arange(len(paths)) % 3 - 1) * 0.09
    xs = [p for p, _ in paths]
    face = color if s.pooled else "white"
    ax.scatter(xs, y + jitter, s=14, facecolor=face, edgecolor=color, linewidths=0.6, zorder=3)
    for p, option in paths:
        if option == base:
            # a source that the pooled numbers leave out keeps a hollow dot, as in the legend
            ax.scatter([p], [y], s=48, facecolor=face, edgecolor=color, lw=1.2, zorder=4)


def paths(by: dict[str, list[dict[str, Any]]]) -> None:
    """Draw Figure 1: each run's path at 10 miles, by weather source."""
    rows = _source_rows()
    fig, ax = plt.subplots(figsize=(9.5, 0.3 * len(rows) + 1.6), dpi=DPI)
    xlim = (200.0, 245.0)
    for i, (name, s) in enumerate(rows):
        y = len(rows) - 1 - i
        if s is None:
            ax.text(
                xlim[0] - 25.5,
                y - 0.1,
                name,
                ha="left",
                va="center",
                fontsize=8,
                fontweight="bold",
                color=TEXT,
            )
            continue
        _row(ax, y, s, by[s.key])
        shown = name if s.pooled else f"{name} †"
        ax.text(xlim[0] - 0.6, y, shown, ha="right", va="center", fontsize=7.2, color=TEXT)
    b = _bearings()
    xact = [b[k] for k in pl.XACT]
    top = len(rows) - 0.4
    ax.axvspan(min(xact), max(xact), color=GRAY, alpha=0.2, lw=0, zorder=1)
    ax.text(
        np.mean(xact),
        top,
        "EPA's continuous\nmonitors AS01–AS04",  # noqa: RUF001 - an en dash
        ha="center",
        va="bottom",
        fontsize=6.5,
        color=MUTED,
    )
    for k, ha in zip(pl.FILTERS, ("left", "right"), strict=True):
        ax.axvline(b[k], color=GRAY, lw=0.8, ls=(0, (2, 2)), zorder=1)
        ax.text(
            b[k],
            top,
            f" {k} " if ha == "left" else f"{k} ",
            ha=ha,
            va="bottom",
            fontsize=6.5,
            color=MUTED,
        )
    ax.set_xlim(*xlim)
    ax.set_ylim(-0.7, len(rows) + 0.5)
    ax.set_yticks([])
    ax.set_xlabel(
        "Path: bearing from the source of the highest modeled air, 10 miles out "
        "(degrees from north)",
        fontsize=8,
        color=TEXT,
    )
    ax.tick_params(axis="x", labelsize=7.5, colors=MUTED)
    ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    handles = [
        Line2D([], [], marker="o", ls="", color=c, label=g, markersize=5) for g, c in COLORS.items()
    ]
    handles += [
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            markerfacecolor="#888888",
            markeredgecolor="white",
            markersize=7,
            label="Run with the published settings",
        ),
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            markerfacecolor="white",
            markeredgecolor="#888888",
            markersize=5,
            label="† Not in the pooled numbers",
        ),
    ]
    ax.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.32, 1.02),
        ncol=3,
        fontsize=7,
        frameon=False,
    )
    fig.text(0.01, 0.006, "Each small dot is one model option.", fontsize=6.5, color=MUTED)
    fig.subplots_adjust(left=0.4, right=0.98, top=0.91, bottom=0.08)
    _save(fig, "paths_10mi.png")


def _point(lat: float, lon: float, miles: float, bearing: float) -> tuple[float, float]:
    """Return the (lon, lat) at a distance and bearing from a point, flat-Earth."""
    d = miles * pl.KM_PER_MI / pl.KM_PER_DEG
    b = math.radians(bearing)
    return lon + d * math.sin(b) / COSLAT, lat + d * math.cos(b)


def _rings(ax: Axes) -> None:
    """Draw the distance rings, the bearing rays and the modeled source."""
    t = np.linspace(0, 360, 361)
    for miles in (5, 10, 20, 30):
        xy = np.array([_point(pl.LAT0, pl.LON0, miles, b) for b in t])
        ax.plot(xy[:, 0], xy[:, 1], color="#bbbbbb", lw=0.5, zorder=2)
        x, y = _point(pl.LAT0, pl.LON0, miles, 160)
        ax.text(x, y, f"{miles} mi", fontsize=5.5, color=MUTED)
    for bearing in (200, 215, 230, 245):
        x, y = _point(pl.LAT0, pl.LON0, 32, bearing)
        ax.plot([pl.LON0, x], [pl.LAT0, y], color="#cccccc", lw=0.5, ls=(0, (2, 2)), zorder=2)
        x, y = _point(pl.LAT0, pl.LON0, 33, bearing)
        ax.text(
            x,
            y,
            f"{bearing}°",
            fontsize=5.5,
            color=MUTED,
            ha="center",
            va="center",
            path_effects=HALO,
        )
    ax.plot([pl.LON0], [pl.LAT0], marker="*", color=TEXT, markersize=7, zorder=5)


def _places(ax: Axes, stations: dict[str, Any]) -> None:
    """Draw EPA's named sites, the airports and the road stations."""
    for name, (la, lo) in pl.epa_sites().items():
        if name in pl.XACT + pl.FILTERS:
            mark = "s" if name in pl.XACT else "^"
            ax.plot(
                [lo],
                [la],
                marker=mark,
                markersize=4,
                markerfacecolor="white",
                markeredgecolor=TEXT,
                markeredgewidth=0.7,
                zorder=5,
            )
            ax.text(
                lo + 0.012,
                la,
                name,
                fontsize=5,
                color=TEXT,
                va="center",
                zorder=5,
                path_effects=HALO,
            )
    for name, v in stations.items():
        road = name in ROAD_NAMES
        ax.plot(
            [v["lon"]],
            [v["lat"]],
            marker="D" if road else "P",
            markersize=3.5 if road else 5,
            color=TEXT,
            zorder=5,
        )
        ax.text(
            v["lon"] + 0.012,
            v["lat"] + (0.008 if road else -0.016),
            ROAD_NAMES.get(name, name),
            fontsize=5.5,
            color=TEXT,
            zorder=5,
        )


def _share(group: str, prints: NpzFile) -> tuple[np.ndarray, int, int]:
    """Return a group's share of runs at or above the line, with its sources and runs.

    A group's pooled sources make its share. The references are not pooled, so their panel
    shows the share of the tracker's reference runs. The Army's map is a ground zone, not
    air, so it is an outline in that panel.
    """
    sources = [
        s
        for s in pl.SOURCES
        if s.group == group and (s.pooled or group == pl.REFERENCE) and s.key != "army|army_fc"
    ]
    share = np.zeros((len(prints["lat"]), len(prints["lon"])))
    count = 0
    for key, weight in pl.source_weights(sources).items():
        names = [n for n in prints.files if n.startswith(key + "|")]
        count += len(names)
        for n in names:
            share += weight / len(names) * prints[n]
    return share, len({s.same_as or s.key for s in sources}), count


def agreement(steering: dict[str, Any]) -> None:
    """Draw Figure 2: for each group, the share of runs that reach the Army's air line."""
    prints = np.load(pl.DATA / "footprints.npz")
    lon, lat = prints["lon"], prints["lat"]
    fig, axes = plt.subplots(
        2, 2, figsize=(10.5, 9.6), dpi=DPI, sharex=True, sharey=True, layout="constrained"
    )
    cmap = ListedColormap(list(SHARES))
    filled = None
    for ax, group in zip(axes.ravel(), pl.GROUPS, strict=True):
        share, sources, count = _share(group, prints)
        filled = ax.contourf(lon, lat, share, levels=SHARE_LEVELS, cmap=cmap, zorder=1)
        if group == pl.REFERENCE:
            army = prints["army|army_fc|ground5_26pct"].astype(float)
            ax.contour(lon, lat, army, levels=[0.5], colors=[ORANGE], linewidths=1.2, zorder=3)
        ax.set_title(f"{group}\n{sources} weather sources, {count} runs", fontsize=8.5, color=TEXT)
        _rings(ax)
        _places(ax, steering["stations"])
        ax.set_xlim(*MAP_LON)
        ax.set_ylim(*MAP_LAT)
        ax.set_aspect(1 / COSLAT)
        ax.tick_params(labelsize=6.5, colors=MUTED)
    bar = fig.colorbar(filled, ax=axes, shrink=0.6, pad=0.01, ticks=[0.05, 0.2, 0.4, 0.6, 0.8, 1])
    bar.set_label(
        "Share of runs with lead in air at or above 0.18 µg/m³; each weather source has "
        "the same weight",
        fontsize=7,
    )
    bar.ax.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=0))
    bar.ax.tick_params(labelsize=6.5)
    fig.supxlabel(
        "★ modeled source   □ EPA's continuous monitors   △ EPA filter sites   ✚ airports   "
        "◆ road stations   Orange outline: the Army's 5 µg/ft² ground zone (forecast, 26% "
        "case).\nModel agreement, not probability.",
        fontsize=6.5,
        color=MUTED,
        x=0.01,
        ha="left",
    )
    _save(fig, "agreement_map.png")


def _arrow(
    ax: Axes, xy: tuple[float, float], wind: list[float], color: str, *, kt: float | None = None
) -> None:
    """Draw a wind as an arrow that points downwind, its length in proportion to its speed."""
    speed = wind[1] if kt is None else kt
    x, y = _point(xy[1], xy[0], speed * MILES_PER_KT, wind[0] + 180)
    ax.annotate(
        "",
        xy=(x, y),
        xytext=xy,
        zorder=4,
        arrowprops={
            "arrowstyle": "-|>",
            "color": color,
            "lw": 1.3,
            "shrinkA": 0,
            "shrinkB": 0,
            "mutation_scale": 8,
        },
    )


def winds(n: dict[str, Any], steering: dict[str, Any]) -> None:
    """Draw Figure 3: the winds reported near the plant, and the winds at the source."""
    w = n["winds"]
    hours = list(w["at_source"]["airports"])
    fig, axes = plt.subplots(
        1, len(hours), figsize=(11, 3.9), dpi=DPI, sharey=True, layout="constrained"
    )
    estimates = (("airports", AQUA), ("all", VIOLET), ("road", GRAY))
    for ax, hour in zip(axes, hours, strict=True):
        for name, v in steering["stations"].items():
            got = w["stations"][name]["hours"][hour]
            ax.plot([v["lon"]], [v["lat"]], marker="o", markersize=3, color=TEXT, zorder=5)
            if got:
                _arrow(ax, (v["lon"], v["lat"]), got, TEXT)
                dx, dy, ha, va = WIND_LABELS[name]
                ax.text(
                    v["lon"] + dx,
                    v["lat"] + dy,
                    f"{ROAD_NAMES.get(name, name)}\n{got[0]:.0f}°, {got[1]:.0f} kt",
                    fontsize=5.5,
                    color=TEXT,
                    ha=ha,
                    va=va,
                    zorder=5,
                    path_effects=HALO,
                )
        for name, color in estimates:
            got = w["at_source"][name][hour]
            if got:
                _arrow(ax, (pl.LON0, pl.LAT0), got, color, kt=got[1] / 0.514444)
        hrrr = w["hrrr"][hour]["10m"]
        _arrow(ax, (pl.LON0, pl.LAT0), hrrr, BLUE, kt=hrrr[1] / 0.514444)
        ax.plot([pl.LON0], [pl.LAT0], marker="*", color=TEXT, markersize=7, zorder=6)
        ax.set_title(n_hour(hour), fontsize=8.5, color=TEXT)
        ax.set_xlim(-91.70, -90.98)
        ax.set_ylim(40.52, 41.02)
        ax.set_aspect(1 / COSLAT)
        ax.tick_params(labelsize=6, colors=MUTED)
    handles = [
        Line2D([], [], color=TEXT, lw=1.3, label="Station (mean within 20 minutes of the hour)"),
        Line2D([], [], color=AQUA, lw=1.3, label="At the source: three airports"),
        Line2D([], [], color=VIOLET, lw=1.3, label="At the source: airports and road stations"),
        Line2D([], [], color=GRAY, lw=1.3, label="At the source: road stations only"),
        Line2D([], [], color=BLUE, lw=1.3, label="At the source: HRRR analysis, 10 m"),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=5, fontsize=6.5, frameon=False)
    fig.suptitle(
        "Arrows point downwind; length in proportion to speed. ★ modeled source.",
        fontsize=7,
        color=MUTED,
        x=0.01,
        ha="left",
    )
    _save(
        fig,
        "station_winds.png",
        "Blast Nov. 25, 2026, 9 a.m. CST. Station winds are reports; winds at the source are "
        "model estimates. Unofficial.",
    )


def monitors(n: dict[str, Any]) -> None:
    """Draw Figure 4: what each published run puts at AS01 and AS02, against its path.

    The value is the highest 5-minute mean, the measure of the monitors' 5-minute reports.
    A dot is the value on cells of about 0.17 km where the run has them, and else on its
    own cells. A bar spans the four readings of ``plume_lib.readings_at``. AS01 is 3.6 miles
    out, so its panel uses each run's path at 3 miles; AS02's uses the path at 10 miles.
    """
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.9), dpi=DPI, sharey=True, layout="constrained")
    floor = 3e-4  # below the posted readings' labels
    top = max(v["five_min"][x] for v in n["sites"].values() if v["five_min"] for x in pl.XACT)
    line = pl.LINE * pl.UG
    for ax, site, ring in zip(axes, ("AS01", "AS02"), ("path3", "path"), strict=True):
        # the air-line label sits above its line unless a dot sits there, under the label
        above = True
        for s in pl.SOURCES:
            v = n["sites"].get(s.key)
            if v is None or not v["five_min"]:
                continue
            color = COLORS[s.group]
            got = pl.readings_at(v, site)
            value = got.get("fine", got["own"])
            if v[ring] < 222 and line < value < line * 2.5:
                above = False
            ax.plot(
                [v[ring]] * 2,
                [max(got["low"], floor), max(got["high"], floor)],
                color=color,
                lw=1.0,
                zorder=3,
            )
            ax.scatter(
                [v[ring]],
                [max(value, floor)],
                s=30,
                zorder=4,
                facecolor=color if s.pooled else "white",
                edgecolor=color,
                lw=0.9,
            )
        reading = n["epa"][site]["highest"]
        ax.axhline(reading, color=TEXT, lw=0.9, ls=(0, (4, 2)), zorder=2)
        # AS01's label goes on the right, clear of the dots at the cells' edge on the left
        x, ha = (239.5, "right") if site == "AS01" else (201, "left")
        ax.text(
            x,
            reading / 1.25,
            f"{site}'s highest posted reading, {reading:.4f} µg/m³",
            fontsize=6.5,
            color=TEXT,
            va="top",
            ha=ha,
        )
        limit = n["epa"]["limit_5min"]
        ax.axhline(limit, color=TEXT, lw=0.9, ls=(0, (6, 2, 1, 2)), zorder=2)
        ax.text(
            201,
            limit * 1.3,
            f"Maker's 5-minute detection limit, {limit} µg/m³",
            fontsize=6.5,
            color=TEXT,
        )
        ax.axhline(line, color=GRAY, lw=0.8, ls=(0, (1, 2)), zorder=2)
        ax.text(
            201,
            line * 1.3 if above else line / 1.25,
            "The Army's air line, 0.18 µg/m³",
            fontsize=6.5,
            color=MUTED,
            va="bottom" if above else "top",
        )
        b = _bearings()[site]
        ax.axvline(b, color=GRAY, lw=0.8, zorder=1)
        right = b < 232.5  # the label needs about 7 degrees of room
        ax.text(
            b + 0.4 if right else b - 0.4,
            top * 2,
            f"{site}'s bearing",
            fontsize=6.5,
            color=MUTED,
            va="top",
            ha="left" if right else "right",
        )
        ax.set_yscale("log")
        ax.set_ylim(floor * 0.7, top * 3)
        ax.set_xlim(200, 240)
        ax.set_title(
            f"{site}, {pl.bl.dist_brg(*pl.epa_sites()[site])[0]:.1f} miles out",
            fontsize=8.5,
            color=TEXT,
        )
        miles = 3 if ring == "path3" else 10
        ax.set_xlabel(f"Path at {miles} miles (degrees)", fontsize=7.5, color=TEXT)
        ax.grid(color=GRID, lw=0.6, zorder=0)
        ax.tick_params(labelsize=6.5, colors=MUTED)
    axes[0].set_ylabel(
        "Highest 5-minute mean lead in air, 7% case (µg/m³)", fontsize=7.5, color=TEXT
    )
    handles = [
        Line2D([], [], marker="o", ls="", color=c, label=g, markersize=5) for g, c in COLORS.items()
    ]
    handles.append(
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            markerfacecolor="white",
            markeredgecolor="#888888",
            markersize=5,
            label="Not in the pooled numbers",
        )
    )
    fig.legend(handles=handles, loc="outside lower center", ncol=5, fontsize=6.5, frameon=False)
    fig.suptitle(
        f"Runs with the published settings. Values under {floor} µg/m³ are drawn at {floor}.",
        fontsize=6.5,
        color=MUTED,
        x=0.01,
        ha="left",
    )
    _save(fig, "monitors.png")


def _save(fig: Figure, name: str, note: str = NOTE) -> None:
    """Save a figure into ``figures/`` with the note and the credit line below it.

    The two lines are drawn as a strip of the figure's width and joined below it. Thus they
    take no room from the plot, whatever layout the figure uses.
    """
    width = fig.get_figwidth()
    plot = io.BytesIO()
    fig.savefig(plot, dpi=DPI)
    plt.close(fig)
    foot = plt.figure(figsize=(width, FOOTER_IN), dpi=DPI)
    foot.text(0.5, 0.58, note, ha="center", va="bottom", fontsize=6.5, color=MUTED)
    line = HPacker(
        children=[
            TextArea(CREDIT, textprops={"fontsize": 7, "fontweight": "bold", "color": TEXT}),
            TextArea(f" · drawn {DRAWN}", textprops={"fontsize": 7, "color": TEXT}),
        ],
        align="baseline",
        pad=0,
        sep=0,
    )
    foot.add_artist(
        AnchoredOffsetbox(
            loc="lower center",
            child=line,
            pad=0,
            borderpad=0,
            frameon=False,
            bbox_to_anchor=(0.5, 0.14),
            bbox_transform=foot.transFigure,
        )
    )
    strip = io.BytesIO()
    foot.savefig(strip, dpi=DPI)
    plt.close(foot)
    top = Image.open(plot).convert("RGB")
    bottom = Image.open(strip).convert("RGB")
    joined = Image.new("RGB", (top.width, top.height + bottom.height), "white")
    joined.paste(top, (0, 0))
    joined.paste(bottom, (0, top.height))
    joined.save(FIGURES / name, optimize=True)


def n_hour(utc: str) -> str:
    """Return an hour (UTC) as Central time, like "9 a.m. CST"."""
    h = (int(utc[11:13]) - 6) % 24
    if h == 12:
        return "Noon CST"
    return f"{(h - 1) % 12 + 1} {'a.m.' if h < 12 else 'p.m.'} CST"


def draw_all(n: dict[str, Any], by: dict[str, list[dict[str, Any]]]) -> None:
    """Draw the four figures into ``figures/``."""
    FIGURES.mkdir(exist_ok=True)
    steering = json.loads((pl.DATA / "steering.json").read_text(encoding="utf-8"))
    paths(by)
    agreement(steering)
    winds(n, steering)
    monitors(n)
