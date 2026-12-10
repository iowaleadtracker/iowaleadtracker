"""Shared pieces of the monitor-placement brief.

They are the modeled source, distances and bearings from it, the saved model fields, and
the Army's final ground map. For the Army's map, this module picks the shaded zones out
of the picture and finds where the picture sits on the ground.
"""

from __future__ import annotations

import io
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.colors import rgb_to_hsv
from PIL import Image
from scipy.ndimage import binary_closing, binary_dilation, binary_fill_holes, label

DATA = Path(__file__).resolve().parent / "data"
KM_PER_DEG = 111.195
KM_PER_MI = 1.609344
ARMY_AIR = 0.18e-9  # kg/m³, the line on the Army's air map
UG = 1e9  # kg/m³ to µg/m³

# The models release the lead from the sources in data/source.json: two magazines, half
# of the lead each. The file gives them as offsets from the point that the site used for
# the whole plant. LAT0, LON0 is their share-weighted midpoint. The scripts measure every
# distance and bearing from it.
_SRC = json.loads((DATA / "source.json").read_text())
_NOMINAL_LAT, _NOMINAL_LON = _SRC["nominal_point"]["lat"], _SRC["nominal_point"]["lon"]
_KM_PER_DEG_LON = KM_PER_DEG * math.cos(math.radians(_NOMINAL_LAT))
_SOURCES = [(s["north_km"], s["east_km"], s["share"]) for s in _SRC["sources"]]
LAT0 = _NOMINAL_LAT + sum(n * w for n, _, w in _SOURCES) / KM_PER_DEG
LON0 = _NOMINAL_LON + sum(e * w for _, e, w in _SOURCES) / _KM_PER_DEG_LON

Grid = tuple[np.ndarray, np.ndarray, np.ndarray]  # lon, lat, field on (lat, lon)
RUNS = ("forecast", "analysis", "hysplit")

# The Army's final "Mitigated 0.26" ground map, a 1200 x 675 picture.
ARMY_GROUND_MAP = DATA / "army/army_mitigated026_ground_a-o_250700NOV26.jpg"
MAP_WINDOW = (slice(0, 560), slice(230, 950))  # the map itself, without legend and text
MIN_BLOB_PX = 15
PLUME_TIP = (761.5, 69.5)  # pixel where the plume comes out from under the plant marker
MARKER_HUE, MARKER_SAT = (285, 340), 0.35  # the magenta plant marker
# The widest gap (pixels) that the county names printed over each ground zone leave
ZONE_BRIDGE_PX = {"dep5": 4, "dep100": 1}


def source_coordinates() -> list[tuple[float, float]]:
    """Return the latitude and longitude of each modeled source."""
    return [
        (_NOMINAL_LAT + n / KM_PER_DEG, _NOMINAL_LON + e / _KM_PER_DEG_LON) for n, e, _ in _SOURCES
    ]


def dist_brg(lat: float, lon: float) -> tuple[float, float]:
    """Return miles and bearing (degrees from north) from the modeled source, flat-Earth."""
    dy = (lat - LAT0) * KM_PER_DEG
    dx = (lon - LON0) * KM_PER_DEG * math.cos(math.radians(LAT0))
    return math.hypot(dx, dy) / KM_PER_MI, (math.degrees(math.atan2(dx, dy)) + 360) % 360


def load_fields() -> dict[str, Grid]:
    """Read the three modeled fields that the map is drawn from (see data/README.md)."""
    z = np.load(DATA / "model_fields.npz")
    return {k: (z[f"{k}_lon"], z[f"{k}_lat"], z[f"{k}_air"].astype(float)) for k in RUNS}


def load_low_top() -> dict[str, Grid]:
    """Read the same three fields with the cloud top at 61 m, and HYSPLIT's ground field.

    The ground field is under ``hysplit_dep`` (lon, lat, kg/m²); see data/README.md.
    """
    z = np.load(DATA / "low_top_fields.npz")
    out = {k: (z[f"{k}_lon"], z[f"{k}_lat"], z[f"{k}_air"].astype(float)) for k in RUNS}
    out["hysplit_dep"] = (
        z["hysplit_dep_lon"],
        z["hysplit_dep_lat"],
        z["hysplit_dep"].astype(float),
    )
    return out


def load_top115() -> dict[str, Grid]:
    """Read the three fields with the cloud top at 115 m."""
    z = np.load(DATA / "top115_fields.npz")
    runs = [k for k in RUNS if f"{k}_air" in z]
    return {k: (z[f"{k}_lon"], z[f"{k}_lat"], z[f"{k}_air"].astype(float)) for k in runs}


def load_hysplit_forecast() -> dict[str, Grid]:
    """Read HYSPLIT's fields on the forecast weather, by cloud top ("251", "115", "61")."""
    path = DATA / "hysplit_forecast_fields.npz"
    if not path.exists():
        return {}
    z = np.load(path)
    tops = [k[3:-4] for k in z.files if k.endswith("_air")]
    return {t: (z[f"top{t}_lon"], z[f"top{t}_lat"], z[f"top{t}_air"].astype(float)) for t in tops}


FIELDS = DATA.parent.parent / "data" / "fields"  # the runs saved for maps (its README.md)


def open_fields(stem: str, folder: Path = FIELDS) -> dict[str, np.ndarray]:
    """Open one of the field files saved for maps, whole or in parts (its README.md).

    ``folder`` is ``FIELDS`` unless given. HYSPLIT's runs in its resistance mode are in
    ``../hysplit-resistance/data/fields``.
    """
    path = folder / f"{stem}.npz"
    if path.exists():
        return dict(np.load(path))
    parts = sorted(folder.glob(f"{stem}.npz.part*"), key=lambda p: int(p.suffix[5:]))
    return dict(np.load(io.BytesIO(b"".join(p.read_bytes() for p in parts))))


def load_sensitivity() -> dict[str, Any]:
    """Read the sensitivity runs' fields: highest hourly mean air at the ground, by run.

    The function returns ``{model: {run: Grid}}``. HYSPLIT's fields are the files
    ``hy_an_NAME.npz`` saved for maps, each on its own cut of HYSPLIT's cells. The tracker's
    two models' fields are in ``sensitivity_fields.npz`` (data/README.md). Under ``five``,
    it gives HYSPLIT's saved file itself for the published top and the 61 m one, for its
    short means.
    """
    out: dict[str, Any] = {"hysplit": {}}
    short: dict[str, Grid] = {}
    stems = {p.name.split(".npz")[0] for p in FIELDS.glob("hy_an_*.npz*")}
    for stem in sorted(s for s in stems if not s.endswith("_5min")):  # not the frame files
        z = open_fields(stem)
        air = z["air_hourly"].astype(float).max(axis=0)
        out["hysplit"][stem[len("hy_an_") :]] = (z["lon"], z["lat"], air)
        short[stem[len("hy_an_") :]] = (z["lon"], z["lat"], z["air_5min_max"].astype(float))
    z = np.load(DATA / "sensitivity_fields.npz")
    for model in ("forecast", "analysis"):
        lon, lat = z[f"{model}_lon"], z[f"{model}_lat"]
        names = [k[len(model) + 1 :] for k in z.files if k.startswith(f"{model}_")]
        out[model] = {
            n: (lon, lat, z[f"{model}_{n}"].astype(float)) for n in names if n not in ("lon", "lat")
        }
    out["five"] = {top: open_fields(f"hy_an_{top}") for top in ("251", "61")}
    out["short"] = short  # each HYSPLIT run's highest 5-minute mean
    return out


def _nearest_piece(mask: np.ndarray) -> np.ndarray:
    """Return the connected piece of a mask that starts nearest the plume tip.

    The function drops other map features of the same color (rivers and lakes are blue).
    """
    lab, n = label(mask, structure=np.ones((3, 3)))
    best, best_d = mask, math.inf
    for k in range(1, n + 1):
        ys, xs = np.nonzero(lab == k)
        if len(xs) < MIN_BLOB_PX:
            continue
        d = float(np.hypot(xs - PLUME_TIP[0], ys - PLUME_TIP[1]).min())
        if d < best_d:
            best, best_d = lab == k, d
    return best


def army_zones() -> dict[str, np.ndarray]:
    """Return pixel masks of the Army map's ground zones and its plant marker.

    Along the plume, the 100 µg/ft² wedge is blue (hue 195-270). It turns purple (270-298)
    where it lies over the magenta marker. The 5 µg/ft² zone is green (92-135) and contains
    the 100 zone. The marker hides whatever the map shows under it.
    """
    rgb = np.asarray(Image.open(ARMY_GROUND_MAP).convert("RGB")).astype(float) / 255
    hsv = rgb_to_hsv(rgb)
    hue, sat = hsv[..., 0] * 360, hsv[..., 1]
    keep = np.zeros(hue.shape, dtype=bool)
    keep[MAP_WINDOW] = True
    green = (hue >= 92) & (hue <= 135) & (sat >= 0.26)
    blue = (hue >= 195) & (hue <= 270) & (sat >= 0.25)
    purple = (hue > 270) & (hue <= 298) & (sat >= 0.35)
    wedge = _nearest_piece(binary_closing((blue | purple) & keep, iterations=1))
    dep5 = _nearest_piece(binary_closing((green & keep) | wedge, iterations=1))
    magenta = (hue > MARKER_HUE[0]) & (hue < MARKER_HUE[1]) & (sat > MARKER_SAT)
    marker = binary_fill_holes(binary_dilation(magenta))
    return {"dep5": dep5, "dep100": wedge, "marker": marker}


def solid(mask: np.ndarray, bridge: int) -> np.ndarray:
    """Close the gaps that county names and lines leave in a zone, and keep its largest piece.

    The function closes gaps up to ``bridge`` pixels wide and fills the holes. The site's
    outlines of the Army's maps and the plume-direction report use it, so they show the same
    zones.
    """
    grown = np.pad(mask, bridge)
    closed = binary_closing(grown, iterations=bridge)[bridge:-bridge, bridge:-bridge]
    lab, n = label(binary_fill_holes(closed))
    sizes = [(int((lab == k).sum()), k) for k in range(1, n + 1)]
    size, best = max(sizes)
    if size < MIN_BLOB_PX:
        raise SystemExit("no shaded zone found")
    return np.asarray(lab == best)


def mercator(lat: np.ndarray | float) -> np.ndarray:
    """Return the Mercator ordinate of a latitude, in degrees."""
    return np.asarray(np.degrees(np.arcsinh(np.tan(np.radians(lat)))))


def army_placement() -> dict[str, float]:
    """Return where the Army's map sits on the ground (written by place_army_map.py)."""
    placed: dict[str, float] = json.loads((DATA / "army_georef.json").read_text())["ground"]
    return placed


def to_pixel(ref: dict[str, float], lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, ...]:
    """Return the Army map's pixel coordinates (x, y) of longitudes and latitudes."""
    x = ref["x0"] + ref["k"] * (np.asarray(lon) - ref["ref_lon"])
    y = ref["y0"] - ref["k"] * (mercator(lat) - mercator(ref["ref_lat"]))
    return x, y
