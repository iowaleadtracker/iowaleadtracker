"""Rebuild the plume-direction report's numbers, tables, figures and page.

Usage (from anywhere; needs no network)::

    python scenarios/iowa-aap-lead-azide/postmortem/plume-direction/report.py
    python .../report.py --no-figures

The script reads the saved results in ``data/`` (see ``data/README.md``):

- ``measure.json`` and ``footprints.npz`` (``measure.py``): each run's path, and where
  each run reaches the Army's air line;
- ``sites.json`` (``measure.py``): what each weather source's run with the published
  settings puts at EPA's sites, as the highest hourly and 5-minute means, and the dose
  at all of EPA's air sites;
- ``skill.json`` (``station_skill.py``) and ``steering.json`` (``steer.py``).

It also reads EPA's real-time readings and posted filter results from the
monitor-placement brief's ``data/epa`` (``brief.cassettes()`` for the filters).
It writes ``numbers.json`` and the tables between the ``<!-- table:NAME -->`` markers in
``README.md``. Then it draws the figures in ``figures/`` (``report_figures.py``) and
writes the page ``plume_direction.html`` (``report_page.py``). ``--no-figures`` skips the
figures.
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from typing import TYPE_CHECKING, Any

import plume_lib as pl
import report_page
import run_members as rm

if TYPE_CHECKING:
    from pathlib import Path

README = pl.HERE / "README.md"
NUMBERS = pl.HERE / "numbers.json"
#: The ring (miles) of the pooled numbers, the option shifts and the figures.
RING = "10"
#: The hours (UTC) of the winds table: 9 a.m. to noon CST, while the cloud crossed the area.
HOURS = {
    "2026-11-25T15:00": "9 a.m.",
    "2026-11-25T16:00": "10 a.m.",
    "2026-11-25T17:00": "11 a.m.",
    "2026-11-25T18:00": "Noon",
}
STATIONS = {
    "BRL": "Burlington airport (BRL)",
    "FSW": "Fort Madison airport (FSW)",
    "MPZ": "Mount Pleasant airport (MPZ)",
    "RBUI4": "Road station, US 34 (RBUI4)",
    "RMPI4": "Road station, US 218 (RMPI4)",
}
#: Each road station and the airport nearest to it.
PAIRS = (("BRL", "RBUI4"), ("MPZ", "RMPI4"))
STATION_SETS = {
    "airports": "At the source: the three airports",
    "all": "At the source: airports and road stations",
    "road": "At the source: road stations only",
}
KT_PER_MS = 1 / 0.514444
#: What each model option changes, in the order of ``run_members.OPTIONS``.
OPTION_LABELS = {
    "briggs": "Spread: Briggs's curves, not the turbulence scheme",
    "emerson": "Deposition: Emerson et al., not Zhang et al.",
    "isc3": "Deposition: ISC3's scheme",
    "calpuff": "Deposition: CALPUFF's scheme",
    "aermod": "Deposition: AERMOD's scheme",
    "lid": "Transport wind: no higher than the mixing height",
    "depth": "Transport wind: the mean over the puff's depth",
    "split": "CALPUFF's puff split (with the depth wind)",
    "particles": "Vertical: HYSPLIT-style particles",
    "mixed": "Residual layer: returned lead mixed at once",
    "held": "Residual layer: returned lead held aloft",
    "noresid": "No residual layer",
    "sv05": "Lowest crosswind turbulence 0.5 m/s",
    "top115": "Cloud top 115 m, not 251 m",
    "top61": "Cloud top 61 m, not 251 m",
}
SKILL_MODELS = {
    "hrrr0": "HRRR analysis",
    "rap0": "RAP analysis",
    "era5": "ERA5",
    "rtma": "RTMA (made from the stations' reports)",
}
#: The analyses that the tracker runs on, as in ``run_members.ANALYSES``.
LEVEL_MODELS = {k: SKILL_MODELS[k] for k in ("hrrr0", "rap0", "era5")}
SKILL_SETS = ("airports", "all", "near")
#: The pressure levels (hPa) that the tracker asks for at the plant, lowest first.
LEVELS = (1000, 975, 950, 925, 900, 850, 800, 700)
#: The hours (UTC) of the levels table: 9 to 11 a.m. CST.
LEVEL_HOURS = ("2026-11-25T15:00", "2026-11-25T16:00", "2026-11-25T17:00")
#: The pooled sets: name -> (group, label).
POOLS = {
    "analyzed": (pl.ANALYZED, "Analyzed afterward"),
    "airports": (pl.AIRPORTS, "Turned to three airports"),
    "all_stations": (pl.ALL_STATIONS, "Turned to airports and road stations"),
}
#: The hours (UTC) of the hour-0 check: the run, 9 a.m. to 6 p.m. CST.
RUN_HOURS = tuple(
    f"2026-11-{d}T{h:02d}:00" for d, h in [*((25, h) for h in range(15, 24)), (26, 0)]
)
#: Below this (µg/m³) the sites table shows 0.
SMALL = 0.001
#: A site goes in the filter table if a pooled run puts this much lead or more on a filter
#: there (µg per L/min of flow).
FILTER_ROW = 0.1
#: The dash of a range or an empty cell, and the minus sign of a change, as in the tables.
DASH, MINUS = "\u2013", "\u2212"
#: The published runs of the pooled sources fall on either side of these paths (degrees):
#: none lies between them. Runs at or above ``NORTH`` pass over EPA's continuous monitors.
NORTH, SOUTH = 224.5, 222.0

Runs = dict[str, list[dict[str, Any]]]


def runs_by_source() -> Runs:
    """Return the runs of ``measure.json``, by source key (``model|weather``)."""
    by: Runs = defaultdict(list)
    for r in json.loads((pl.DATA / "measure.json").read_text(encoding="utf-8")):
        by[f"{r['model']}|{r['weather']}"].append(r)
    return dict(by)


def path(run: dict[str, Any], ring: str = RING) -> float | None:
    """Return a run's path (degrees) at a ring, or None if it stays under the line there."""
    got = run["rings"][ring]
    return None if got is None else float(got["path"])


def base_run(key: str, runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Return a source's run with the published settings."""
    option = pl.base_option(key)
    return next(r for r in runs if r["option"] == option)


def source_numbers(by: Runs) -> dict[str, Any]:
    """Return each source's paths: its published run's, and the range over its options."""
    out = {}
    for s in pl.SOURCES:
        base = base_run(s.key, by[s.key])
        paths = [p for r in by[s.key] if (p := path(r)) is not None]
        arc = base["rings"][RING]
        out[s.key] = {
            "label": s.label,
            "group": s.group,
            "pooled": s.pooled,
            "runs": len(by[s.key]),
            "base": {str(m): path(base, str(m)) for m in pl.RINGS},
            "range": [min(paths), max(paths)],
            "arc": None if arc is None else [arc["from"], arc["to"]],
        }
    return out


def option_shifts(by: Runs) -> dict[str, Any]:
    """Return how far each model option moves the path, against the same weather's base run.

    Only the tracker's sources of ``run_members.py`` have the base run and every option.
    """
    shifts: dict[str, list[float]] = defaultdict(list)
    for s in pl.SOURCES:
        runs = {r["option"]: r for r in by[s.key]}
        base = path(runs["base"]) if "base" in runs else None
        if base is None:
            continue
        for option, r in runs.items():
            p = path(r)
            if option != "base" and p is not None:
                shifts[option].append(p - base)
    return {
        option: {
            "sources": len(shifts[option]),
            "median": statistics.median(shifts[option]),
            "lowest": min(shifts[option]),
            "highest": max(shifts[option]),
        }
        for option in OPTION_LABELS
    }


def pool_sources(name: str) -> list[pl.Source]:
    """Return the sources of one pooled set."""
    group, _ = POOLS[name]
    return [s for s in pl.SOURCES if s.group == group and s.pooled]


def pooled(by: Runs) -> dict[str, Any]:
    """Return the pooled paths of each set of ``POOLS``."""
    out = {}
    for name, (_, label) in POOLS.items():
        got = pl.pool(by, pool_sources(name), RING)
        if got is not None:
            out[name] = {"label": label, **got}
    return out


def miles_apart(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Return the miles between two stations of ``steering.json``."""
    (xa, ya), (xb, yb) = pl.flat_km(a["lat"], a["lon"]), pl.flat_km(b["lat"], b["lon"])
    return float(((xa - xb) ** 2 + (ya - yb) ** 2) ** 0.5 / pl.KM_PER_MI)


def winds() -> dict[str, Any]:
    """Return the winds near the plant from 9 a.m. to noon, from ``steering.json``.

    Station winds are [direction, kt]. The winds at the modeled source are [direction,
    m/s], as the steering keeps them.
    """
    steering = json.loads((pl.DATA / "steering.json").read_text(encoding="utf-8"))
    stations = steering["stations"]
    hrrr = {row["utc"]: row for row in steering["sources"]["obs_hrrr0_turn"]["hours"]}
    pairs = {}
    for a, b in PAIRS:
        diffs = [
            abs(pl.turn(stations[a]["hourly_kt"][h][0], stations[b]["hourly_kt"][h][0]))
            for h in HOURS
        ]
        pairs[f"{a}-{b}"] = {
            "miles": miles_apart(stations[a], stations[b]),
            "lowest": min(diffs),
            "highest": max(diffs),
        }
    turns: dict[str, list[float]] = {}
    for name, source in steering["sources"].items():
        turns[name] = [row["turn"] for row in source["hours"] if row["utc"] in HOURS]
    return {
        "stations": {
            k: {"miles": v["miles"], "hours": {h: v["hourly_kt"].get(h) for h in HOURS}}
            for k, v in stations.items()
        },
        "at_source": {
            k: {h: v["at_source"].get(h) for h in HOURS} for k, v in steering["sets"].items()
        },
        "weights": {k: v["weights"] for k, v in steering["sets"].items()},
        "hrrr": {
            h: {"10m": hrrr[h]["analysis_10m"], "80m": hrrr[h]["analysis_80m"]} for h in HOURS
        },
        "pairs": pairs,
        "turns": turns,
    }


def epa() -> dict[str, Any]:
    """Return EPA's real-time readings from the detonation on, as the brief counts them.

    ``limit_5min`` is the maker's detection limit for lead in a 5-minute sample (µg/m³),
    as the brief gives it.
    """
    import brief  # noqa: PLC0415 - the brief's folder is on the path once plume_lib loads

    readings: dict[str, Any] = brief.readings()
    return {**readings, "limit_5min": brief.XACT_LIMIT[5]}


def sites(sources: dict[str, Any]) -> dict[str, Any]:
    """Return what each source's published run puts at EPA's sites, and its path.

    ``ugm3`` is the highest hourly mean. ``five_min`` is the highest 5-minute mean, where
    the run has it (all but the Army's map). ``dose`` is the run's dose at each of EPA's
    air sites (µg·h/m³).
    """
    values = json.loads((pl.DATA / "sites.json").read_text(encoding="utf-8"))
    return {
        key: {
            "path": sources[key]["base"][RING],
            "ugm3": got["hour"],
            "five_min": got.get("five_min"),
            "dose": got.get("dose"),
        }
        for key, got in values.items()
    }


def monitor_check(found: dict[str, Any], readings: dict[str, Any]) -> dict[str, Any]:
    """Compare the published runs at AS01 with the monitor's detection limit.

    The function splits the pooled sources' published runs at ``NORTH`` and ``SOUTH``. For
    each side it gives the paths and the modeled air at the continuous monitors: at AS01,
    and the most at AS02 to AS04. These are the highest 5-minute means, as the monitors
    measure. At the filter sites AS06 and AS12 it gives the highest hourly means, and in
    ``five`` the highest 5-minute means, which a filter does not measure. ``ratio``
    is the modeled air at AS01 over the maker's 5-minute detection limit. It is the factor
    by which the release must be smaller for AS01 to see nothing. The model's air is
    proportional to the release. ``five_over_hour`` is the range, over all the runs, of the
    highest 5-minute mean at AS01 over the highest hourly mean there.
    """
    limit = readings["limit_5min"]
    runs = [found[s.key] for s in pl.SOURCES if s.pooled and s.key in found]
    sides = {
        "north": [v for v in runs if v["path"] >= NORTH],
        "south": [v for v in runs if v["path"] <= SOUTH],
    }
    peaks = [v["five_min"]["AS01"] / v["ugm3"]["AS01"] for v in runs]
    out: dict[str, Any] = {
        "as01_reading": readings["AS01"]["highest"],
        "limit_5min": limit,
        "between": sum(SOUTH < v["path"] < NORTH for v in runs),
        "five_over_hour": [min(peaks), max(peaks)],
    }
    for side, got in sides.items():
        if not got:
            out[side] = {"runs": 0}
            continue
        as01 = [v["five_min"]["AS01"] for v in got]
        out[side] = {
            "runs": len(got),
            "paths": [min(v["path"] for v in got), max(v["path"] for v in got)],
            "as01": [min(as01), max(as01)],
            "ratio": [min(as01) / limit, max(as01) / limit],
            "as02_04": max(v["five_min"][s] for v in got for s in pl.XACT[1:]),
            **{
                s: [min(v["ugm3"][s] for v in got), max(v["ugm3"][s] for v in got)]
                for s in pl.FILTERS
            },
            "five": {
                s: [min(v["five_min"][s] for v in got), max(v["five_min"][s] for v in got)]
                for s in pl.FILTERS
            },
        }
    return out


def filter_check(found: dict[str, Any]) -> dict[str, Any]:
    """Return what a filter at each of EPA's air sites would hold, 7% case.

    A filter adds up the lead that passes it. So it holds the run's dose at its site
    (µg·h/m³) times its flow, and each liter a minute of flow takes in 0.06 m³ an hour.
    This holds for any sampling period, if the filter ran while the cloud passed. The
    values are µg per L/min of flow, from the pooled sources' published runs on each side
    of ``NORTH`` and ``SOUTH``. ``top`` gives, for each of those runs, the filter with a
    posted result that would hold the most lead. ``rows`` are the sites of the README's
    table, nearest first: those where a run puts ``FILTER_ROW`` or more on a filter.
    """
    import brief  # noqa: PLC0415 - the brief's folder is on the path once plume_lib loads

    posted = brief.cassettes()
    per = brief.M3_PER_HOUR_PER_LPM
    runs = {
        s.key: found[s.key]
        for s in pl.SOURCES
        if s.pooled and s.key in found and found[s.key]["dose"]
    }
    sides = {
        "south": [v["dose"] for v in runs.values() if v["path"] <= SOUTH],
        "north": [v["dose"] for v in runs.values() if v["path"] >= NORTH],
    }
    sites: dict[str, Any] = {}
    for site, place in pl.epa_sites().items():
        miles, bearing = pl.bl.dist_brg(*place)
        got = posted["by_site"].get(site)
        sites[site] = {
            "miles": miles,
            "bearing": bearing,
            "posted": got["results"] if got else None,
            **{side: _held(doses, site, per) for side, doses in sides.items()},
        }
    top = {key: _most_held(v["dose"], posted["by_site"], per) for key, v in runs.items()}
    held = [t["ug_per_lpm"] for t in top.values()]
    return {
        "m3_per_hour_per_lpm": per,
        "flows_lpm": list(brief.FLOWS_LPM),
        "posted": {k: posted[k] for k in ("sites", "posted", "nondetect", "timed")},
        "row_min": FILTER_ROW,
        "rows": sorted(
            (s for s, v in sites.items() if max(v["south"][1], v["north"][1]) >= FILTER_ROW),
            key=lambda s: sites[s]["miles"],
        ),
        "sites": sites,
        "top": top,
        "top_range": [min(held), max(held)],
    }


def _held(doses: list[dict[str, float]], site: str, per: float) -> list[float]:
    """Return the least and the most that a set of runs puts on a filter at a site."""
    got = [d[site] * per for d in doses] or [0.0]
    return [min(got), max(got)]


def _most_held(dose: dict[str, float], posted: dict[str, Any], per: float) -> dict[str, Any]:
    """Return the filter with a posted result that a run puts the most lead on."""
    site = max(posted, key=lambda s: dose[s])
    return {"site": site, "ug_per_lpm": dose[site] * per}


def has_values(hourly: dict[str, Any], name: str) -> bool:
    """Return True if a variable has a value at any hour of ``LEVEL_HOURS``."""
    rows = [hourly["time"].index(t) for t in LEVEL_HOURS]
    values = hourly.get(name) or []
    return any(i < len(values) and values[i] is not None for i in rows)


def levels() -> dict[str, Any]:
    """Return what each analysis gives at the plant from 9 to 11 a.m.: winds and mixing height.

    The values come from each saved file's request on the 5 by 5 grid, at its center point.
    """
    out = {}
    for model in LEVEL_MODELS:
        saved = json.loads((pl.DATA / "weather" / f"now_{model}.json").read_text("utf-8"))
        grid = next(v for k, v in saved.items() if k != "__fetched__" and isinstance(v, list))
        hourly = grid[len(grid) // 2]["hourly"]
        near = [
            int(x.removeprefix("wind_direction_").removesuffix("m"))
            for x in hourly
            if x.startswith("wind_direction_") and x.endswith("m") and x != "wind_direction_10m"
            if has_values(hourly, x)
        ]
        out[model] = {
            "levels": [p for p in LEVELS if has_values(hourly, f"wind_direction_{p}hPa")],
            "near_ground_m": near,
            "mixing_height": has_values(hourly, "boundary_layer_height"),
        }
    return out


def _plant(path: Path) -> dict[str, Any]:
    """Return the hourly values of a weather file's single-point request at the plant."""
    saved = json.loads(path.read_text("utf-8"))
    point = next(v for k, v in saved.items() if k != "__fetched__" and isinstance(v, dict))
    hourly: dict[str, Any] = point["hourly"]
    return hourly


def hour0_check() -> dict[str, Any]:
    """Compare the HRRR analysis with the HRRR that Open-Meteo served for the brief.

    For each hour of the run, the function gives the largest difference at the plant in
    the 10 m wind's direction (degrees) and speed (m/s), and in the mixing height (m). It
    also gives the hours where the shortwave radiation differs by more than 10 W/m².
    """
    ours = _plant(pl.DATA / "weather" / "now_hrrr0.json")
    served = _plant(pl.POSTMORTEM / "data" / rm.AN_FILE)
    out: dict[str, Any] = {}
    for t in RUN_HOURS:
        i, j = ours["time"].index(t), served["time"].index(t)
        out[t] = {
            "direction": abs(
                pl.turn(ours["wind_direction_10m"][i], served["wind_direction_10m"][j])
            ),
            "speed": abs(ours["wind_speed_10m"][i] - served["wind_speed_10m"][j]),
            "mixing_height": abs(
                ours["boundary_layer_height"][i] - served["boundary_layer_height"][j]
            ),
            "sunshine": [ours["shortwave_radiation"][i], served["shortwave_radiation"][j]],
        }
    return out


def numbers() -> dict[str, Any]:
    """Return every number of the report."""
    by = runs_by_source()
    sources = source_numbers(by)
    found = sites(sources)
    readings = epa()
    fresh = [k for k in by if k.startswith("tracker|") and "|saved_" not in k]
    return {
        "runs": {
            "all": sum(len(v) for v in by.values()),
            "tracker": sum(len(by[k]) for k in fresh),
            "tracker_saved": sum(len(v) for k, v in by.items() if "|saved_" in k),
            "hysplit": sum(len(v) for k, v in by.items() if k.startswith("hysplit|")),
            "army": len(by["army|army_fc"]),
            "tracker_sources": len(fresh),
            "options": len(OPTION_LABELS) + 1,
        },
        "sources": sources,
        "options": option_shifts(by),
        "pooled": pooled(by),
        "winds": winds(),
        "skill": json.loads((pl.DATA / "skill.json").read_text(encoding="utf-8")),
        "levels": levels(),
        "hour0_check": hour0_check(),
        "sites": found,
        "epa": readings,
        "monitors": monitor_check(found, readings),
        "filters": filter_check(found),
    }


# ---------------------------------------------------------------- tables


def deg(x: float | None) -> str:
    """Return a bearing as whole degrees, or a dash."""
    return DASH if x is None else f"{x:.0f}°"


def signed(x: float) -> str:
    """Return a change in degrees with its sign and one decimal; no sign for no change."""
    if f"{abs(x):.1f}" == "0.0":
        return "0.0°"
    return f"{x:+.1f}°".replace("-", MINUS)


def span(pair: list[float] | None) -> str:
    """Return a range of bearings, or a dash."""
    return DASH if pair is None else f"{pair[0]:.0f}{DASH}{pair[1]:.0f}°"


def ugm3(x: float) -> str:
    """Return lead in air (µg/m³) to two figures; under ``SMALL`` it is 0."""
    if x < SMALL:
        return "0"
    return f"{x:.0f}" if x >= 10 else f"{x:#.2g}"


def label(s: pl.Source) -> str:
    """Return a source's label, marked if the pooled numbers leave it out."""
    return s.label if s.pooled else f"{s.label} †"


def group_row(group: str, columns: int) -> str:
    """Return a table row that names a group of sources."""
    return f"| **{group}** |" + " |" * (columns - 1)


def options_table(n: dict[str, Any]) -> str:
    """Return the table of the model options' shifts of the path at 10 miles."""
    rows = sorted(n["options"].items(), key=lambda kv: -abs(kv[1]["median"]))
    lines = [
        "| Option | Weather sources | Median shift | Smallest to largest |",
        "|---|---|---|---|",
    ]
    for option, v in rows:
        lines.append(
            f"| {OPTION_LABELS[option]} | {v['sources']} | {signed(v['median'])} | "
            f"{signed(v['lowest'])} to {signed(v['highest'])} |"
        )
    return "\n".join(lines)


def sources_table(n: dict[str, Any]) -> str:
    """Return the table of each weather source's path."""
    lines = [
        "| Weather source | Runs | 5 mi | 10 mi | 20 mi | 10 mi, over the options | Arc at 10 mi |",
        "|---|---|---|---|---|---|---|",
    ]
    for group in pl.GROUPS:
        lines.append(group_row(group, 7))
        for s in (s for s in pl.SOURCES if s.group == group):
            v = n["sources"][s.key]
            b = v["base"]
            lines.append(
                f"| {label(s)} | {v['runs']} | {deg(b['5'])} | {deg(b['10'])} | "
                f"{deg(b['20'])} | {span(v['range'])} | {span(v['arc'])} |"
            )
    return "\n".join(lines)


def wind(pair: list[float] | None, *, ms: bool = False) -> str:
    """Return a wind as direction and speed (kt); ``ms`` says the speed is in m/s."""
    if pair is None:
        return DASH
    kt = pair[1] * KT_PER_MS if ms else pair[1]
    return f"{pair[0]:.0f}° at {kt:.0f} kt"


def winds_table(n: dict[str, Any]) -> str:
    """Return the table of the winds near the plant, 9 a.m. to noon."""
    w = n["winds"]
    lines = [
        "| Station or estimate | Miles from the source | " + " | ".join(HOURS.values()) + " |",
        "|---|---|" + "---|" * len(HOURS),
    ]
    for k, name in STATIONS.items():
        v = w["stations"][k]
        cells = " | ".join(wind(v["hours"][h]) for h in HOURS)
        lines.append(f"| {name} | {v['miles']:.1f} | {cells} |")
    for k, name in STATION_SETS.items():
        cells = " | ".join(wind(w["at_source"][k][h], ms=True) for h in HOURS)
        lines.append(f"| {name} | 0 | {cells} |")
    for height in ("10m", "80m"):
        cells = " | ".join(wind(w["hrrr"][h][height], ms=True) for h in HOURS)
        lines.append(f"| At the source: HRRR analysis, {height[:-1]} m | 0 | {cells} |")
    return "\n".join(lines)


def skill_table(n: dict[str, Any]) -> str:
    """Return the table of each analysis' direction errors at the stations."""
    sk = n["skill"]
    heads = {
        "airports": f"{sk['stations']['airports']} airports",
        "all": f"All {sk['stations']['all']} stations",
        "near": f"{sk['stations']['near']} stations within {sk['near_mi']:.0f} mi",
    }
    lines = [
        "| Model | " + " | ".join(f"{heads[s]}: mean | mean absolute" for s in SKILL_SETS) + " |",
        "|---|" + "---|---|" * len(SKILL_SETS),
    ]
    for model, name in SKILL_MODELS.items():
        v = sk["models"][model]
        cells = " | ".join(f"{signed(v[s]['mean'])} | {v[s]['mean_abs']:.1f}°" for s in SKILL_SETS)
        lines.append(f"| {name} | {cells} |")
    return "\n".join(lines)


def levels_table(n: dict[str, Any]) -> str:
    """Return the table of what each analysis gives at the plant from 9 to 11 a.m."""
    lines = [
        (
            "| Model | Pressure levels with wind (of 8) | 975 hPa (near 250 m) | Wind near 100 m"
            " | Mixing height |"
        ),
        "|---|---|---|---|---|",
    ]
    for model, name in LEVEL_MODELS.items():
        v = n["levels"][model]
        have = v["levels"]
        missing = [p for p in LEVELS if p not in have]
        count = f"{len(have)}" + (
            f" (none at {', '.join(map(str, missing))} hPa)" if 0 < len(missing) < 8 else ""
        )
        near = ", ".join(f"{m} m" for m in v["near_ground_m"]) or "none"
        mix = "yes" if v["mixing_height"] else "no"
        lines.append(f"| {name} | {count} | {'yes' if 975 in have else 'no'} | {near} | {mix} |")
    return "\n".join(lines)


def pooled_table(n: dict[str, Any]) -> str:
    """Return the table of the pooled paths at 10 miles."""
    head = (
        "| Weather sources pooled | Sources | Runs | 10th percentile | Median "
        f"| 90th percentile | Lowest{DASH}highest |"
    )
    lines = [head, "|---|---|---|---|---|---|---|"]
    lines += [
        f"| {v['label']} | {v['sources']} | {v['runs']} | {deg(v['p10'])} | "
        f"{deg(v['p50'])} | {deg(v['p90'])} | {span([v['lowest'], v['highest']])} |"
        for v in n["pooled"].values()
    ]
    return "\n".join(lines)


def sites_table(n: dict[str, Any]) -> str:
    """Return the table of what each published run puts at EPA's sites.

    The continuous monitors get the highest 5-minute mean. The filter sites get the
    highest hourly mean, and then the highest 5-minute mean for reference: a filter
    measures neither (``filters_table``).
    """
    heads = [f"{x}, 5 min" for x in pl.XACT] + [f"{x}, 1 h" for x in pl.FILTERS]
    heads += [f"{x}, 5 min" for x in pl.FILTERS]
    lines = [
        "| Run with the published settings | Path at 10 mi | " + " | ".join(heads) + " |",
        "|---|---|" + "---|" * len(heads),
    ]
    for group in pl.GROUPS:
        lines.append(group_row(group, len(heads) + 2))
        for s in (s for s in pl.SOURCES if s.group == group and s.key in n["sites"]):
            v = n["sites"][s.key]
            five = v["five_min"] or {}
            cells = [ugm3(five[x]) if x in five else DASH for x in pl.XACT]
            cells += [ugm3(v["ugm3"][x]) for x in pl.FILTERS]
            cells += [ugm3(five[x]) if x in five else DASH for x in pl.FILTERS]
            lines.append(f"| {label(s)} | {deg(v['path'])} | {' | '.join(cells)} |")
    return "\n".join(lines)


def filters_table(n: dict[str, Any]) -> str:
    """Return the table of what the pooled runs put on EPA's air filters (µg per L/min)."""
    f, m = n["filters"], n["monitors"]
    head = (
        f"| Site | From the modeled source | Southern runs ({m['south']['runs']}) | "
        f"Northern runs ({m['north']['runs']}) | EPA's posted result |"
    )
    lines = [head, "|---|---|---|---|---|"]
    for site in f["rows"]:
        v = f["sites"][site]
        result = ", ".join(posted(x) for x in v["posted"]) if v["posted"] else "none posted"
        lines.append(
            f"| {site} | {v['miles']:.1f} mi at {deg(v['bearing'])} | {held(v['south'])} | "
            f"{held(v['north'])} | {result} |"
        )
    return "\n".join(lines)


def held(pair: list[float]) -> str:
    """Return a range of lead on a filter (µg per L/min) to two figures, or one value."""
    low, high = ugm3(pair[0]), ugm3(pair[1])
    return low if low == high else f"{low}{DASH}{high}"


def posted(result: str) -> str:
    """Return one of EPA's posted lab results as the README writes it."""
    return result.lower().replace("non detect", "non-detect")


def tables(n: dict[str, Any]) -> dict[str, str]:
    """Return every table of the README, by its marker's name."""
    return {
        "options": options_table(n),
        "sources": sources_table(n),
        "winds": winds_table(n),
        "skill": skill_table(n),
        "levels": levels_table(n),
        "pooled": pooled_table(n),
        "sites": sites_table(n),
        "filters": filters_table(n),
    }


def fill(text: str, bodies: dict[str, str]) -> str:
    """Return the README text with each table between its markers replaced."""
    for name, body in bodies.items():
        start, end = f"<!-- table:{name} -->\n", f"\n<!-- /table:{name} -->"
        i = text.index(start) + len(start)
        text = text[:i] + body + text[text.index(end, i) :]
    return text


def main(args: list[str]) -> None:
    """Recompute the numbers, rewrite the README's tables, the figures and the page."""
    n = numbers()
    NUMBERS.write_text(json.dumps(n, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    README.write_text(fill(README.read_text(encoding="utf-8"), tables(n)), encoding="utf-8")
    if "--no-figures" not in args:
        import report_figures  # noqa: PLC0415 - matplotlib only when the figures are drawn

        report_figures.draw_all(n, runs_by_source())
    report_page.write()


if __name__ == "__main__":
    main(sys.argv[1:])
