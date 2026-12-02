"""Rewrite the generated tables in the comparison's README from the data files.

Usage (from the repository root)::

    python scenarios/iowa-aap-lead-azide/postmortem/scripts/tables.py

Each generated table sits between ``<!-- table:NAME -->`` and ``<!-- /table:NAME -->``
in ``README.md``. The numbers come from ``data/compare.json``, ``data/army_map.json`` and
``data/forecast_vs_analysis.json``, ``data/monitor_coverage.json``, ``data/snapshots.json``
and ``data/coarse.json`` (written by ``reproduce.sh``), so the tables can't drift from the
data. Captions and prose are written by hand.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parents[1]
ARMY_PRINTED = {"100": 29, "5": 186}  # sq mi, printed on the Army's final map
TEN = 10
MINUS = "\u2212"
DASH = "\u2013"
HUNDRED = 100
NOON = 12
LOW = 0.07  # the lowest release case
ARMY_LINE = 0.18  # µg/m³
NOISE = 0.01  # µg/m³, the highest reading any real-time monitor posted
# Aerodynamic diameter: the size of a water-density sphere that settles at the same speed.
WATER = 1000.0  # kg/m3
ONE_PCT_FILTERS = ("AS06", "AS12", "AS13", "AS14", "AS18")  # filter sites on the analyzed path
SOIL_MAX = 3000  # kg/m3; particle densities above this are the lead compound, below it soil


def num(x: float) -> str:
    """Format a value the way the text does: 2 significant figures or whole numbers."""
    if x == 0:
        return "0"
    if abs(x) >= HUNDRED:
        return f"{x:,.0f}"
    if abs(x) >= TEN:
        return f"{x:.0f}"
    if abs(x) >= 1:
        return f"{x:.1f}"
    if abs(x) >= 0.1:
        return f"{x:.2f}"
    return f"{x:.4f}".rstrip("0") if abs(x) >= 0.0001 else "0"


def zone(z: dict[str, float]) -> str:
    """Area / farthest distance / bearing of a zone."""
    return f"{num(z['area_mi2'])} sq mi / {num(z['reach_mi'])} mi / {z['far_bearing']:.0f}°"


def table(head: list[str], rows: list[list[str]]) -> str:
    """Return a Markdown table."""
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def wind(fva: dict[str, Any], hours: list[str]) -> str:
    """Tables 1 and 2: forecast against analysis at the plant, by level and hour."""
    levels = {
        "10 m": "10 m",
        "1000 hPa": "about 40 m (1000 hPa)",
        "975 hPa": "about 240 m (975 hPa)",
        "950 hPa": "about 450 m (950 hPa)",
        "925 hPa": "about 660 m (925 hPa)",
        "900 hPa": "about 870 m (900 hPa)",
    }
    rows = []
    for key, label in levels.items():
        row = [label]
        for h in hours:
            r = next(x for x in fva[h] if x["level"] == key)
            f, a = r["forecast"], r["analysis"]
            e = round(r["dir_error"])
            err = "0°" if e == 0 else f"{e:+d}°".replace("-", MINUS)
            row.append(f"{f['ms']:.1f}, {f['from']:.0f}° / {a['ms']:.1f}, {a['from']:.0f}° ({err})")
        rows.append(row)
    return table(["Level", *[clock(h) for h in hours]], rows)


def clock(hour_utc: str) -> str:
    """Return a UTC hour as CST clock text."""
    h = int(hour_utc) - 6
    if h == NOON:
        return "Noon"
    return f"{h} a.m." if h < NOON else f"{h - NOON} p.m."


def models(d: dict[str, Any]) -> str:
    """Table 4: the 26% case after the reference runs' last hour."""
    cols = {
        "Tracker, forecast": "tracker forecast 26%",
        "Tracker, analyzed weather": "tracker analysis 26%",
        "HYSPLIT, ARL archive": "hysplit analysis 26%",
        "HYSPLIT, ARL archive, Emerson speeds": "hysplit analysis emerson 26%",
        "HYSPLIT, pressure-level analyses": "hysplit pressure levels 26%",
    }
    last = str(max(int(h) for h in d["runs"]["hysplit analysis 26%"]["hours"]))
    runs = {k: d["runs"][v]["hours"] for k, v in cols.items()}
    rows = [
        [f"Ground ≥ {u} µg/ft²", *[zone(r[last]["dep"][u]) for r in runs.values()]]
        for u in ("100", "40", "5")
    ]
    rows.append(
        ["Lead on the ground", *[f"{num(r[last]['deposited_lb'])} lb" for r in runs.values()]]
    )
    arcs = list(runs["Tracker, forecast"]["1"]["air_arc_max_ugm3"])
    rows += [
        [
            f"Highest hourly air, hour 1: {arc.replace('-', DASH)}",
            *[num(r["1"]["air_arc_max_ugm3"][arc]) for r in runs.values()],
        ]
        for arc in arcs
    ]
    rows.append(
        [
            "Hourly air ≥ 32 µg/m³ (PAC-1), farthest",
            *[f"{num(r['1']['pac1']['reach_mi'])} mi" for r in runs.values()],
        ]
    )
    for h in ("1", "2"):
        rows.append(
            [
                f"Center of hourly mean air, hour {h}",
                *[
                    f"{num(r[h]['mean']['center_mi'])} mi at {r[h]['mean']['center_bearing']:.0f}°"
                    for r in runs.values()
                ],
            ]
        )
    return table(["", *cols], rows)


def overlap(d: dict[str, Any]) -> str:
    """Table 5: overlap of the ground zones."""
    names = {
        "tracker forecast vs tracker analysis": "Tracker forecast vs tracker on analyzed weather",
        "tracker analysis vs hysplit analysis": (
            "Tracker on analyzed weather vs HYSPLIT (ARL archive)"
        ),
        "tracker forecast vs hysplit analysis": "Tracker forecast vs HYSPLIT (ARL archive)",
    }
    rows = []
    for key, label in names.items():
        for case in ("26%", "100%"):
            k = next(x for x in d["overlap"] if x.startswith(f"{key}, {case},"))
            o = d["overlap"][k]
            rows.append(
                [
                    label if case == "26%" else "",
                    case,
                    *[f"{o[u]['iou']:.2f}" for u in ("100", "40", "5")],
                ]
            )
    return table(["Pair", "Case", "≥ 100", "≥ 40", "≥ 5 µg/ft²"], rows)


def monitors(d: dict[str, Any]) -> str:
    """Table 6: EPA's readings and the lowest case's hourly means at each monitor."""
    cols = {
        "Tracker, forecast": "tracker forecast 7%",
        "Tracker, analyzed": "tracker analysis 7%",
        "HYSPLIT, ARL archive": "hysplit analysis 7%",
    }
    rows = []
    for name, s in sorted(d["epa_monitors"].items()):
        row = [
            name,
            f"{s['miles']:.1f} mi at {s['bearing']:.0f}°",
            str(s["n_after"]),
            str(s["nonzero_after"]),
        ]
        row += [
            f"{s['max_after_ugm3']:.4f}",
            f"{s['max_before_ugm3']:.4f}" if s["max_before_ugm3"] else "0",
        ]
        for key in cols.values():
            m = d["at_monitors"][key][name]
            row.append(" / ".join(num(m[h]["at"]) for h in ("1", "2")))
        rows.append(row)
    head = [
        "Monitor",
        "From the modeled source",
        "Readings after 9 a.m.",
        "Not zero",
        "Highest (µg/m³)",
        "Highest before 9 a.m.",
    ]
    return table([*head, *[f"{c} (h1 / h2)" for c in cols]], rows)


def army(d: dict[str, Any], a: dict[str, Any]) -> str:
    """Table 7: the Army's final map against the tracker's 26% case."""
    f = a["final"]
    tip, box = f["anchors"]["tip"], f["anchors"]["box"]
    tr = {k: d["runs"][f"tracker {k} 26%"]["hours"] for k in ("forecast", "analysis")}
    rows = []
    for u in ("100", "5"):
        g = f"ground_{u}"
        rows.append(
            [
                f"Ground ≥ {u} µg/ft²: area",
                f"{ARMY_PRINTED[u]} sq mi (printed)",
                *[f"{num(t['8']['dep'][u]['area_mi2'])} sq mi" for t in tr.values()],
            ]
        )
        t_, b_ = tip[g], box[g]
        army_cell = (
            f"{t_['far_mi']:.0f} mi ({b_['far_mi']:.0f}), "
            f"{t_['far_bearing']:.0f}° ({b_['far_bearing']:.0f}°)"
        )
        rows.append(
            [
                "farthest, bearing",
                army_cell,
                *[
                    f"{num(z_['reach_mi'])} mi, {z_['far_bearing']:.0f}°"
                    for z_ in (t["8"]["dep"][u] for t in tr.values())
                ],
            ]
        )
    axes = f"{f['ground_axis_bearing']:.0f}° on the ground, "
    axes += f"{f['air_path']['axis_bearing']:.0f}° in air"
    rows.append(["Plume axis", axes, "", ""])
    ov = []
    for k in tr:
        t_iou = tip["overlap_ground_5"][f"tracker {k}"]["iou"]
        b_iou = box["overlap_ground_5"][f"tracker {k}"]["iou"]
        ov.append(f"{t_iou:.2f} ({b_iou:.2f})")
    rows.append(["Overlap of the 5 µg/ft² zones with the Army's", "", *ov])
    return table(["", "Army, final map", "Tracker, forecast", "Tracker, analyzed weather"], rows)


def marks(a: dict[str, Any], sn: dict[str, Any]) -> str:
    """Table 8: the cloud at the Army map's time marks, snapshots at 0.18 µg/m³ or more."""
    cols = {
        "Tracker, forecast": "tracker forecast",
        "Tracker, analyzed weather": "tracker analysis",
        "HYSPLIT, ARL archive": "hysplit archive",
        "HYSPLIT, pressure-level analyses": "hysplit pressure levels",
    }
    rows = []
    for h, cut in a["final"]["air_cuts"].items():
        row = [f"T+{h} h", f"{cut['miles']:.0f} mi"]
        for key in cols.values():
            s = sn[key].get(h)
            if s is None:
                row.append("not yet run")
                continue
            ext = f"{s['near_mi']:.0f}{DASH}{s['reach_mi']:.0f} mi"
            row.append(f"{ext}, center {s['center_mi']:.0f} mi at {s['center_bearing']:.0f}°")
        rows.append(row)
    axis = a["final"]["air_path"]["axis_bearing"]
    return table(["Time", f"Army mark (path {axis:.0f}°)", *cols], rows)


def sensitivity(d: dict[str, Any], a: dict[str, Any]) -> str:
    """Table 8: the tracker under other assumptions, with the Army's map."""
    labels = {
        "baseline (fine sizes, Zhang)": "As published: fine sizes (0.3–10 µm), Zhang deposition",  # noqa: RUF001
        "sizes 1-30 µm (mixed)": "Sizes 1–30 µm (`mixed`)",  # noqa: RUF001
        "sizes 10-100 µm (soil-bound)": "Sizes 10–100 µm (`soil-bound`)",  # noqa: RUF001
        "half fine, half 30 and 100 µm": "Half fine, half 30 and 100 µm",
        "fine sizes, deposition speed +1 cm/s": "Fine sizes, deposition speed +1 cm/s",
        "fine sizes, Emerson deposition": "Fine sizes, Emerson deposition",
        "fine sizes, cloud top 151 m": "Fine sizes, cloud top 151 m instead of 251 m",
    }
    rows = []
    for key, label in labels.items():
        v = d["sensitivity_26pct_8h"][key]
        z = v["dep"]
        rows.append(
            [
                label,
                *[
                    f"{num(z[u]['area_mi2'])} sq mi, {num(z[u]['reach_mi'])} mi"
                    for u in ("100", "5")
                ],
                f"{num(v['deposited_within_15mi_lb'])} lb",
            ]
        )
    tip = a["final"]["anchors"]["tip"]
    cells = [
        f"**{ARMY_PRINTED[u]} sq mi, {tip[f'ground_{u}']['far_mi']:.0f} mi**" for u in ("100", "5")
    ]
    rows.append(["**Army, final map**", *cells, "not given"])
    return table(["Run", "≥ 100 µg/ft²", "≥ 5 µg/ft²", "Lead on the ground within 15 mi"], rows)


def sites(c: dict[str, Any]) -> str:
    """Table 9: EPA sites inside the modeled cloud, 7% case."""
    runs = {"Tracker, forecast": "tracker forecast", "Tracker, analyzed": "tracker analysis"}
    runs["HYSPLIT, ARL archive"] = "hysplit analysis"
    by = {k: {s["site"]: s for s in c["runs"][v]["sites"]} for k, v in runs.items()}
    info = by["Tracker, analyzed"]
    keep = [
        n
        for n, s in info.items()
        if s["real_time_lead"]
        or any(
            b.get(n, {}).get("air_100pct_ugm3", 0) * LOW >= ARMY_LINE
            for k, b in by.items()
            if "forecast" not in k
        )
    ]
    keep.sort(key=lambda n: (not info[n]["real_time_lead"], info[n]["miles"]))
    rows = []
    for n in keep:
        s = info[n]
        kind = (
            "**real-time lead**"
            if s["real_time_lead"]
            else ("filter, dust monitor" if "Dust" in s["instruments"] else "filter")
        )
        air = [num(b[n]["air_100pct_ugm3"] * LOW) if n in b else "not reached" for b in by.values()]
        rows.append([n, f"{s['miles']:.1f} mi at {s['bearing']:.0f}°", kind, *air])
    return table(["Site", "From the modeled source", "Instruments", *runs], rows)


def windows(c: dict[str, Any]) -> str:
    """Table 10: cloud directions the real-time monitors would catch, by share of the lead."""
    runs = {"Tracker, forecast": "tracker forecast", "Tracker, analyzed": "tracker analysis"}
    runs["HYSPLIT, ARL archive"] = "hysplit analysis"
    rows = []
    for share in (0.07, 0.01, 0.001):
        for level, label in ((ARMY_LINE, "0.18"), (NOISE, "0.01")):
            row = [f"{share:.1%}".replace(".0%", "%"), f"{label} µg/m³"]
            for key in runs.values():
                ok = [
                    x["cloud_bearing"]
                    for x in c["runs"][key]["sweep"]
                    if x["air_100pct_ugm3"] * share >= level
                ]
                row.append(f"{min(ok):.0f}°{DASH}{max(ok):.0f}°" if ok else "none")
            rows.append(row)
    return table(
        ["Share of the lead airborne", "Hourly mean at a monitor of at least", *runs], rows
    )


def one_percent(c: dict[str, Any], d: dict[str, Any]) -> str:
    """Table 12: a release of 1% of the lead, at EPA's sites and on the ground."""
    runs = {
        "Tracker, forecast": "tracker forecast",
        "Tracker, analyzed weather": "tracker analysis",
        "HYSPLIT, ARL archive": "hysplit analysis",
    }
    by = {k: {s["site"]: s for s in c["runs"][v]["sites"]} for k, v in runs.items()}
    small = {k: c["runs"][v]["case_1pct"] for k, v in runs.items()}
    share = next(iter(small.values()))["share"]
    rows = []
    for n in (*d["epa_monitors"], *ONE_PCT_FILTERS):
        s = by["Tracker, analyzed weather"][n]
        seen = d["epa_monitors"].get(n)
        rows.append(
            [
                f"Air at {n}, {s['miles']:.1f} mi at {s['bearing']:.0f}°",
                *[num(b[n]["air_100pct_ugm3"] * share) for b in by.values()],
                num(seen["max_after_ugm3"]) if seen else "filter, no result posted",
            ]
        )
    rows += [
        [
            f"Ground ≥ {u} µg/ft²",
            *[
                zone(r["dep"][str(u)]) if r["dep"][str(u)]["area_mi2"] else "none"
                for r in small.values()
            ],
            "",
        ]
        for u in (100, 40, 5)
    ]
    rows.append(
        ["Lead on the ground", *[f"{num(r['deposited_lb'])} lb" for r in small.values()], ""]
    )
    reach = []
    for r in small.values():
        z = r["air_army_line"]
        reach.append(f"{num(z['area_mi2'])} sq mi / {num(z['reach_mi'])} mi")
    rows.append(["Hourly air ≥ 0.18 µg/m³, area / farthest", *reach, ""])
    head = ["", *runs, "Highest EPA reading after the detonation"]
    return table(head, rows)


def _runs(deg: list[int], step: int = 15) -> str:
    """Return directions as runs, single or first to last, never a range with a gap."""
    out: list[list[int]] = []
    for d in deg:
        if out and d - out[-1][-1] == step:
            out[-1].append(d)
        else:
            out.append([d])
    return ", ".join(f"{r[0]}°" if len(r) == 1 else f"{r[0]}°{DASH}{r[-1]}°" for r in out)


def source_shift(c: dict[str, Any]) -> str:
    """Table 13: what the monitors read if the source is not at the assumed point."""
    runs = {
        "Tracker, forecast": "tracker forecast",
        "Tracker, analyzed weather": "tracker analysis",
        "HYSPLIT, ARL archive": "hysplit analysis",
    }
    rows = []
    for k in range(len(c["runs"]["tracker analysis"]["source_shift"])):
        first = c["runs"]["tracker analysis"]["source_shift"][k]
        for share, label in (("0.07", "7%"), ("0.01", "1%")):
            cells = []
            for run in runs.values():
                s = c["runs"][run]["source_shift"][k]
                missed = s["missed_toward"][share]
                where = f"; missed toward {_runs(missed)}" if missed else ""
                cells.append(f"{s['directions_caught'][share]} of {s['directions']}{where}")
            rows.append([f"{first['shift_km']:g} km", label, *cells])
    return table(["Source moved by", "Share of the lead airborne", *runs], rows)


def lofted(c: dict[str, Any]) -> str:
    """Table 14: HYSPLIT with the cloud released above the modeled top, 7% case."""
    as_modeled = f"Released at 10{DASH}251 m (as modeled)"
    higher = f"Released at 251{DASH}502 m"
    runs = {as_modeled: "hysplit analysis", higher: "hysplit lofted"}
    by = {k: {s["site"]: s for s in c["runs"][v]["sites"]} for k, v in runs.items()}
    rows = []
    for n in ("AS01", "AS02", "AS03", "AS04", *ONE_PCT_FILTERS):
        s = by[higher][n]
        kind = "real-time lead" if s["real_time_lead"] else "filter"
        air = [num(b[n]["air_100pct_ugm3"] * LOW) for b in by.values()]
        rows.append([n, f"{s['miles']:.1f} mi at {s['bearing']:.0f}°", kind, *air])
    return table(["Site", "From the modeled source", "Instrument", *runs], rows)


def coarse(c: dict[str, Any]) -> str:
    """Table 11: one particle size at a time, air at two sites and the lead left on the ground."""
    hy = {(r["diameter_um"], r["density_kg_m3"]): r for r in c["hysplit"]}
    near = c["sites_miles_bearing"]["AS01"][0]

    def pct(x: float) -> str:
        return f"{min(x, 1) * HUNDRED:.0f}%"

    def small(x: float) -> str:
        return num(x) if num(x) != "0" else "under 0.0001"

    def air(r: dict[str, Any], h: dict[str, Any] | None, site: str) -> str:
        mine = small(r["air_100pct_ugm3"][site] / HUNDRED)  # per 1% of the lead
        return mine + (f" / {small(h['air_100pct_ugm3'][site] / HUNDRED)}" if h else "")

    def both(r: dict[str, Any], h: dict[str, Any] | None, key: str) -> str:
        return pct(r[key]) + (f" / {pct(h[key])}" if h else "")

    rows = []
    for r in c["tracker"]:
        h = hy.get((r["diameter_um"], r["density_kg_m3"]))
        kind = "lead" if r["density_kg_m3"] > SOIL_MAX else "soil"
        rows.append(
            [
                f"{r['diameter_um']:g} µm, {kind} density",
                f"{num(r['diameter_um'] * (r['density_kg_m3'] / WATER) ** 0.5)} µm",
                f"{num(r['settling_cm_s'])} cm/s",
                air(r, h, "AS06"),
                air(r, h, "AS01"),
                both(r, h, "share_on_ground_within_as01_distance"),
                both(r, h, "share_on_ground_within_15mi"),
            ]
        )
    head = [
        "Particle size",
        "Aerodynamic diameter",
        "Settling speed",
        "Air at AS06 per 1% of the lead (µg/m³)",
        "Air at AS01 per 1% of the lead (µg/m³)",
        f"On the ground within {near:.1f} mi",
        "On the ground within 15 mi",
    ]
    return table(head, rows)


def main() -> None:
    """Rewrite every marked table in README.md."""
    d = json.loads((HERE / "data/compare.json").read_text())
    a = json.loads((HERE / "data/army_map.json").read_text())
    fva = json.loads((HERE / "data/forecast_vs_analysis.json").read_text())
    cov = json.loads((HERE / "data/monitor_coverage.json").read_text())
    snaps = json.loads((HERE / "data/snapshots.json").read_text())
    sizes = json.loads((HERE / "data/coarse.json").read_text())
    blocks = {
        "wind": wind(fva, [h for h in sorted(fva, key=int) if int(h) <= NOON + 6]),
        "wind_pm": wind(fva, [h for h in sorted(fva, key=int) if int(h) > NOON + 6]),
        "models": models(d),
        "overlap": overlap(d),
        "monitors": monitors(d),
        "army": army(d, a),
        "marks": marks(a, snaps),
        "sensitivity": sensitivity(d, a),
        "sites": sites(cov),
        "windows": windows(cov),
        "coarse": coarse(sizes),
        "one_percent": one_percent(cov, d),
        "source_shift": source_shift(cov),
        "lofted": lofted(cov),
    }
    path = HERE / "README.md"
    text = path.read_text()
    for name, body in blocks.items():
        start, end = f"<!-- table:{name} -->\n", f"\n<!-- /table:{name} -->"
        if start not in text or end not in text:
            msg = f"marker for table '{name}' not found in README.md"
            raise SystemExit(msg)
        i = text.index(start) + len(start)
        text = text[:i] + body + text[text.index(end, i) :]
    path.write_text(text)


if __name__ == "__main__":
    main()
