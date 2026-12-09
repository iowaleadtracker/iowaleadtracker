"""Draw the saved fields in ``../data/fields``: side-by-side maps, an animation, a series.

Usage (from this folder; needs matplotlib, and Pillow for the animation)::

    python draw_fields.py side OUT.png RUN [RUN ...] [--field air_5min_max] [--miles 15]
    python draw_fields.py animate OUT.gif RUN [RUN ...] [--miles 15]
    python draw_fields.py series OUT.png SITE RUN [RUN ...]

RUN is a file name in ``../data/fields`` without ``.npz`` (``an_251``, ``fc_115`` ...).
``side`` draws one field of each run on a shared map extent and color scale. The field is
the highest hourly mean (``air_hourly``, the default), ``air_5min_max``, ``air_15min_max``
or ``ground``. ``animate`` plays the 10-minute frames of each run side by side. ``series``
plots the 10-minute values in the cell nearest an EPA site (``AS01`` ...). ``--miles N``
draws only the square that reaches N miles from the source, where the monitors are, in
place of the whole cloud.

These are examples to copy from, kept short. Every picture carries "Model estimates, not
measurements". Keep that line on anything made from these files.
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import animation
from matplotlib.colors import LogNorm

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.collections import QuadMesh
    from numpy.lib.npyio import NpzFile

HERE = Path(__file__).resolve().parent
FIELDS = HERE.parent / "data" / "fields"
SOURCE = (40.8096, -91.2692)  # midway between the two magazines (data/source.json)
UG = 1e9  # µg per kg
UG_FT2 = 1.0763910416709723e-08  # kg/m² per µg/ft²
FRAME_MIN = 10
NOTE = "Model estimates, not measurements. 7% of the lead airborne. Unofficial."
#: What each field is, its unit, and the lowest value drawn. 0.0064 µg/m³ is the maker's
#: 5-minute limit for EPA's continuous monitors; 0.1 µg/ft² is the brief's ground floor.
KINDS = {
    "air_hourly": ("Highest hourly mean lead in air", "µg/m³", 0.0064),
    "air_5min_max": ("Highest 5-minute mean lead in air", "µg/m³", 0.0064),
    "air_15min_max": ("Highest 15-minute mean lead in air", "µg/m³", 0.0064),
    "ground": ("Lead on the ground after 8 hours", "µg/ft²", 0.1),
}


def load(run: str) -> NpzFile:
    """Open one run's file."""
    path = FIELDS / f"{run}.npz"
    if path.exists():
        return cast("NpzFile", np.load(path))
    # some HYSPLIT files are stored in parts (the folder's README.md)
    parts = sorted(FIELDS.glob(f"{run}.npz.part*"), key=lambda p: int(p.suffix[5:]))
    return cast("NpzFile", np.load(io.BytesIO(b"".join(p.read_bytes() for p in parts))))


def label(run: str) -> str:
    """Return a panel's title: the model, then the file's name."""
    return f"{'HYSPLIT' if run.startswith('hy_') else 'Tracker'}: {run}"


def field(z: NpzFile, name: str) -> np.ndarray:
    """Return a field in its display unit; ``air_hourly`` becomes the highest of the hours."""
    if name == "ground":
        return np.asarray(z[name] / UG_FT2)
    a = z[name].max(axis=0) if name == "air_hourly" else z[name]
    return np.asarray(a * UG)


def extent(runs: list[NpzFile], miles: float | None) -> tuple[float, float, float, float]:
    """Return west, east, south, north: every run (their grids differ), or a square."""
    if miles:
        north = miles * 1.609344 / 111.195
        east = north / np.cos(np.radians(SOURCE[0]))
        return (SOURCE[1] - east, SOURCE[1] + east, SOURCE[0] - north, SOURCE[0] + north)
    return (
        min(float(z["lon"][0]) for z in runs),
        max(float(z["lon"][-1]) for z in runs),
        min(float(z["lat"][0]) for z in runs),
        max(float(z["lat"][-1]) for z in runs),
    )


def panel(ax: Axes, z: NpzFile, a: np.ndarray, norm: LogNorm, box: tuple[float, ...]) -> QuadMesh:
    """Draw one field on one axis, with the source marked; return the image."""
    shown = np.ma.masked_less(a, norm.vmin)  # below the floor is left blank, not colored
    img = ax.pcolormesh(z["lon"], z["lat"], shown, norm=norm, cmap="magma_r", shading="nearest")
    ax.plot(SOURCE[1], SOURCE[0], marker="*", color="k", markersize=9)
    ax.set_xlim(box[0], box[1])
    ax.set_ylim(box[2], box[3])
    ax.set_aspect(1 / np.cos(np.radians(SOURCE[0])))  # true shape at this latitude
    return img


def side(out: str, names: list[str], kind: str, miles: float | None) -> None:
    """Draw one field of several runs side by side, with the same extent and color scale."""
    runs = [load(n) for n in names]
    title, unit, floor = KINDS[kind]
    got = [field(z, kind) for z in runs]
    norm = LogNorm(vmin=floor, vmax=max(float(a.max()) for a in got))
    box = extent(runs, miles)
    fig, axes = plt.subplots(1, len(runs), figsize=(4.2 * len(runs), 5), squeeze=False)
    for ax, name, z, a in zip(axes[0], names, runs, got, strict=True):
        img = panel(ax, z, a, norm, box)
        ax.set_title(label(name))
    fig.colorbar(img, ax=axes[0].tolist(), label=f"{title}, {unit}", shrink=0.8)
    fig.suptitle(NOTE, fontsize=9)
    fig.savefig(out, dpi=150)


def animate(out: str, names: list[str], miles: float | None) -> None:
    """Play each run's 10-minute frames side by side."""
    runs = [load(n) for n in names]
    frames = [z["air_10min_ugm3"].astype(float) for z in runs]
    norm = LogNorm(vmin=0.0064, vmax=max(float(f.max()) for f in frames))
    box = extent(runs, miles)
    fig, axes = plt.subplots(1, len(runs), figsize=(4.2 * len(runs), 5), squeeze=False)
    imgs = [panel(ax, z, f[0], norm, box) for ax, z, f in zip(axes[0], runs, frames, strict=True)]
    for ax, name in zip(axes[0], names, strict=True):
        ax.set_title(label(name))
    fig.colorbar(imgs[0], ax=axes[0].tolist(), label="Lead in air, 10-minute mean, µg/m³")

    def step(i: int) -> list[Any]:
        for img, f in zip(imgs, frames, strict=True):
            img.set_array(np.ma.masked_less(f[i], norm.vmin).ravel())
        start = i * FRAME_MIN
        fig.suptitle(f"{start} to {start + FRAME_MIN} minutes after the blast\n{NOTE}", fontsize=9)
        return imgs

    movie = animation.FuncAnimation(fig, step, frames=len(frames[0]), interval=250)
    movie.save(out, writer=animation.PillowWriter(fps=4))


def series(out: str, site: str, names: list[str]) -> None:
    """Plot the 10-minute values in the cell nearest an EPA site, for each run."""
    with (HERE.parent / "data" / "epa" / "epa_air_stations.csv").open() as fh:
        where = {r["station_id"].replace("-", ""): r for r in csv.DictReader(fh)}
    lat, lon = float(where[site]["lat"]), float(where[site]["lon"])
    fig, ax = plt.subplots(figsize=(7, 4))
    for name in names:
        z = load(name)
        j, i = np.abs(z["lat"] - lat).argmin(), np.abs(z["lon"] - lon).argmin()
        values = z["air_10min_ugm3"][:, j, i].astype(float)
        ax.step(np.arange(len(values)) * FRAME_MIN, values, where="post", label=label(name))
    ax.axhline(0.0064, color="gray", linestyle=":", label="monitor's 5-minute limit")
    ax.set_yscale("symlog", linthresh=0.001)
    ax.set_xlabel("Minutes after the blast")
    ax.set_ylabel(f"Lead in air at {site}, 10-minute mean, µg/m³")
    ax.set_title(NOTE, fontsize=9)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out, dpi=150)


def main(args: list[str]) -> None:
    """Run one of the three examples."""
    kind = "air_hourly"
    if "--field" in args:
        at = args.index("--field")
        kind = args[at + 1]
        args = args[:at] + args[at + 2 :]
    miles = None
    if "--miles" in args:
        at = args.index("--miles")
        miles = float(args[at + 1])
        args = args[:at] + args[at + 2 :]
    what, out, rest = args[0], args[1], args[2:]
    if what == "side":
        side(out, rest, kind, miles)
    elif what == "animate":
        animate(out, rest, miles)
    else:
        series(out, rest[0], rest[1:])


if __name__ == "__main__":
    main(sys.argv[1:])
