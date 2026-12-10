"""Measure where each model run of the plume-direction report sends the plume.

Usage (after ``run_members.py``)::

    python measure.py WORK

``WORK`` is the folder that ``run_members.py`` filled. The script reads four kinds of runs:

- the tracker's runs in ``WORK/members`` (one weather source and one model option each);
- the tracker's and HYSPLIT's fields that the postmortem saved for maps
  (``../data/fields``);
- the two HYSPLIT overlays that the site archived for the 9 a.m. release
  (``../../hysplit-archived``);
- the Army's final ground map, as the monitor-placement brief places it.

It keeps only the runs of the sources in ``plume_lib.SOURCES``. For a source with an
``only`` option, as the two maps as published, it keeps only that run.

Each field is the highest hourly mean lead in air at the ground for the 7% case (219 kg of
lead airborne). The Army's map is its 5 µg/ft² ground zone for its 26% case. The script
writes three files in ``data/``:

- ``measure.json``: each run's path and arc at 3, 5, 10 and 20 miles;
- ``footprints.npz``: where each run reaches the Army's air line, on one common grid;
- ``sites.json``: what each weather source's run with the published settings puts at
  EPA's sites. ``hour`` is the highest hourly mean. ``five_min`` is the highest mean over
  5 minutes: for the tracker, the highest running mean of its one-minute steps (``air5``
  of ``run_members.py``); for a saved field, its ``air_5min_max``. For HYSPLIT, that is
  the highest of its 5-minute means. ``dose`` is the run's dose at each of EPA's 43 air
  sites (µg·h/m³): the air added up over the run, times the hours. A filter that ran
  while the cloud passed holds this dose times its flow. These values come from a
  bilinear reading of the field. ``hour_cells`` and ``five_min_cells`` give, for the
  same sites, the value in the nearest cell and the range of the 3 by 3 cells around it.
  ``fine`` holds the same values from the tracker's run on cells of about 0.17 km.

The ``fine`` runs go only in ``sites.json``, and in ``measure.json`` for their paths. They
are not in ``footprints.npz``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

import numpy as np
import plume_lib as pl

if TYPE_CHECKING:
    from collections.abc import Iterator

FIELDS = pl.POSTMORTEM / "data" / "fields"
OVERLAYS = pl.POSTMORTEM.parent / "hysplit-archived"
#: The site's archived HYSPLIT overlays, by file stem and option name.
OVERLAY_OPTIONS = {"overlay_0900": "site_overlay", "overlay_0900_resistance": "site_resistance"}
#: The postmortem's saved tracker fields, by the stem's first part.
SAVED_WEATHER = {"an": "saved_an_hrrr", "fc": "saved_fc_site"}
#: The Army map's grid (degrees). Its pixels are about 0.6 miles, so 0.002° is fine enough.
ARMY_LAT = np.arange(40.30, 40.95, 0.002)
ARMY_LON = np.arange(-91.95, -91.15, 0.002)
#: The level that marks the Army's zone on its 0/1 field.
ARMY_LINE = 0.5
#: EPA's sites at which the report reads each run.
SITES = pl.XACT + pl.FILTERS
#: The hours in each frame of a saved field or an overlay.
HOURS_PER_FRAME = 1.0


class Run(NamedTuple):
    """One model run: its names and its field of lead in air (kg/m³) on a lat/lon grid.

    ``five`` is the highest 5-minute mean of a run with the published settings, on the
    same grid, or None. ``dose`` is the air added up over the run times the hours
    (kg·h/m³), or None.
    """

    model: str
    weather: str
    option: str
    lon: np.ndarray
    lat: np.ndarray
    field: np.ndarray
    five: np.ndarray | None = None
    dose: np.ndarray | None = None


def tracker_runs(members: Path) -> Iterator[Run]:
    """Yield the tracker's runs of ``run_members.py``, scaled to the 7% case."""
    for path in sorted(members.glob("*.npz")):
        weather, option = path.stem.split("__")
        z = np.load(path)
        scale = pl.KG_7PCT / float(z["released_kg"])
        five = z["air5"].astype(float) * scale if "air5" in z.files else None
        dose = z["dose"].astype(float) * scale if "dose" in z.files else None
        air = z["air"].astype(float) * scale
        yield Run("tracker", weather, option, z["lon"], z["lat"], air, five, dose)


def saved_runs() -> Iterator[Run]:
    """Yield the postmortem's saved fields and the site's archived HYSPLIT overlays.

    The saved fields are already for the 7% case. The files that end in ``_5min`` hold
    5-minute frames of the same runs, so the function leaves them out. Each frame of
    ``air_hourly`` and of an overlay is an hourly mean, so a run's dose is their sum times
    one hour.
    """
    stems = {p.name.split(".npz")[0] for p in FIELDS.glob("*.npz*")}
    for stem in sorted(s for s in stems if not s.endswith("_5min")):
        z = pl.bl.open_fields(stem)
        hourly = z["air_hourly"].astype(float)
        air, dose = hourly.max(axis=0), hourly.sum(axis=0) * HOURS_PER_FRAME
        if stem.startswith("hy_"):
            model, weather, option = "hysplit", stem[:5], stem[6:]
        else:
            first, option = stem.split("_", 1)
            model, weather = "tracker", SAVED_WEATHER[first]
        five = z["air_5min_max"].astype(float) if "air_5min_max" in z else None
        yield Run(model, weather, option, z["lon"], z["lat"], air, five, dose)
    for stem, option in OVERLAY_OPTIONS.items():
        z = np.load(OVERLAYS / f"{stem}.npz")
        scale = pl.KG_7PCT / float(z["released_kg"])
        hourly = z["air"].astype(float) * scale
        air, dose = hourly.max(axis=0), hourly.sum(axis=0) * HOURS_PER_FRAME
        yield Run("hysplit", "hy_an", option, z["lon"], z["lat"], air, dose=dose)


def army_run() -> Run:
    """Return the Army's final ground map: its 5 µg/ft² zone as a 0/1 field on lat/lon.

    The county names printed over the zone leave gaps in it. The function closes them as the
    site's outline of the zone does (``brief_lib.solid``). The plant marker on the Army's map
    hides what lies under it, so the marker is left out.
    """
    ref = pl.bl.army_placement()
    zones = pl.bl.army_zones()
    zone = pl.bl.solid(zones["dep5"], pl.bl.ZONE_BRIDGE_PX["dep5"])
    mask = zone & ~zones["marker"]
    glon, glat = np.meshgrid(ARMY_LON, ARMY_LAT)
    x, y = pl.bl.to_pixel(ref, glon, glat)
    xi, yi = np.rint(x).astype(int), np.rint(y).astype(int)
    ok = (yi >= 0) & (yi < mask.shape[0]) & (xi >= 0) & (xi < mask.shape[1])
    field = np.zeros(glon.shape)
    field[ok] = mask[yi[ok], xi[ok]]
    return Run("army", "army_fc", "ground5_26pct", ARMY_LON, ARMY_LAT, field)


def site_values(run: Run, places: dict[str, tuple[float, float]]) -> dict[str, dict[str, Any]]:
    """Return a run's lead in air at EPA's sites, 7% case.

    ``hour`` and ``five_min`` are µg/m³ at the sites of ``SITES``, and so are their
    ``_cells`` values (see the module's text). ``dose`` is µg·h/m³ at every site of
    ``places``.
    """
    out: dict[str, dict[str, Any]] = {}
    for name, field in (("hour", run.field), ("five_min", run.five)):
        if field is None:
            continue
        out[name] = {s: pl.value_at(run.lon, run.lat, field, *places[s]) * pl.UG for s in SITES}
        out[f"{name}_cells"] = {
            s: {k: v * pl.UG for k, v in pl.cells_at(run.lon, run.lat, field, *places[s]).items()}
            for s in SITES
        }
    if run.dose is not None:
        out["dose"] = {
            s: pl.value_at(run.lon, run.lat, run.dose, *xy) * pl.UG for s, xy in places.items()
        }
    return out


def main(argv: list[str]) -> None:
    """Measure every run and write the three files in ``data/``."""
    if len(argv) != 1:
        raise SystemExit(__doc__)
    members = Path(argv[0]).resolve() / "members"
    places = pl.epa_sites()
    base = {s.key: pl.base_option(s.key) for s in pl.SOURCES}
    out, prints = [], {}
    sites: dict[str, dict[str, Any]] = {}
    only = {s.key: s.only for s in pl.SOURCES}
    # the saved fields also hold HYSPLIT on the 13Z HRRR forecast, which is not a source here
    runs = [
        r
        for r in (*tracker_runs(members), *saved_runs(), army_run())
        if f"{r.model}|{r.weather}" in only and only[f"{r.model}|{r.weather}"] in ("", r.option)
    ]
    for run in runs:
        key = f"{run.model}|{run.weather}"
        line = ARMY_LINE if run.model == "army" else pl.LINE
        rings = pl.measure(run.lon, run.lat, run.field, line)
        out.append(
            {"model": run.model, "weather": run.weather, "option": run.option, "rings": rings}
        )
        if run.option in pl.NOT_OPTIONS:
            sites.setdefault(key, {})[run.option] = site_values(run, places)
            continue
        prints[f"{key}|{run.option}"] = pl.footprint(run.lon, run.lat, run.field, line)
        if run.model != "army" and base.get(key) == run.option:
            sites.setdefault(key, {}).update(site_values(run, places))
    pl.DATA.joinpath("measure.json").write_text(json.dumps(out, indent=1) + "\n")
    np.savez_compressed(pl.DATA / "footprints.npz", lat=pl.GRID_LAT, lon=pl.GRID_LON, **prints)  # type: ignore[arg-type]
    pl.DATA.joinpath("sites.json").write_text(json.dumps(sites, indent=1) + "\n")
    print(f"{len(out)} runs measured; {len(sites)} weather sources read at EPA's sites")


if __name__ == "__main__":
    main(sys.argv[1:])
