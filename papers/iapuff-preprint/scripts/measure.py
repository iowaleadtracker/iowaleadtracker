"""Print the paper's modeled numbers, in SI and US units, from the maps ``runs.py`` made.

Usage::

    python papers/iapuff-preprint/scripts/measure.py RUNS_DIR [OUT.json]

Reach and area use the site's own measures (``forecast_summary.zone_stats``): the
farthest cell, and the total area, at or above a level after 8 hours. The HYSPLIT reach
is the saved HYSPLIT run on archived HRRR weather as the archived map carries it (on the
map's grid, scaled to the case), measured without the stray cells past its edge, as the
site measures it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
SCENARIO = ROOT / "scenarios/iowa-aap-lead-azide"
sys.path[:0] = [str(ROOT), str(SCENARIO)]
import forecast_summary as fs  # noqa: E402

CASES = ("low", "mid", "high", "permit")
LEVELS = {"1": 1.0, "5": 5.0, "40": 40.0, "100": 100.0}  # µg/ft²


def both(km: float, km2: float | None = None) -> dict[str, float]:
    """Return a distance (and an area) in SI and US units."""
    out = {"km": km, "mi": km / fs.MI}
    if km2 is not None:
        out |= {"km2": km2, "sqmi": km2 / fs.MI**2}
    return out


def one_map(path: Path, *, with_hysplit: bool = False) -> dict[str, Any]:
    """Return reach, area, peak air, PAC-1 reach and bearing for one map."""
    d = fs.load_map(path)
    dep = fs.field(d, "dep")[-1]
    m60 = fs.field(d, "m60").max(axis=0)
    out: dict[str, Any] = {
        "bearing": fs.center_bearing(d, dep),
        "air_max_ugm3": float(m60.max()) * 1e9,
        "pac1": both(fs.zone_stats(d, m60, fs.PAC1_KG_M3)[0]),
        "dep_max_ugm2": float(dep.max()) * 1e9,
    }
    for key, ugft2 in LEVELS.items():
        out[f"dep{key}"] = both(*fs.zone_stats(d, dep, ugft2 * fs.KG_M2_PER_UG_FT2))
    if with_hysplit:
        hy_dep = fs.field(d, "hy_dep")[-1]
        out["hysplit_dep_max_ugm2"] = float(hy_dep.max()) * 1e9
        for key in ("1", "5"):
            level = int(key) * fs.KG_M2_PER_UG_FT2
            hy = fs.joined_to_peak(hy_dep, level)
            out[f"hysplit_dep{key}"] = both(*fs.zone_stats(d, hy, level))
    return out


def main(runs: Path, out_json: Path | None) -> None:
    """Measure every run and print the tables."""
    found: dict[str, Any] = {}
    for case in CASES:
        found[f"arch_{case}"] = one_map(runs / f"arch_{case}.html", with_hysplit=True)
        for tag in ("archem", "0836", "0905"):
            found[f"{tag}_{case}"] = one_map(runs / f"{tag}_{case}.html")
    print("Archived HRRR: reach of 5 µg/ft² (Zhang, Emerson, HYSPLIT), peak air, PAC-1, bearing")
    for case in CASES:
        r, e = found[f"arch_{case}"], found[f"archem_{case}"]
        print(
            f"  {case:7s} {r['dep5']['km']:6.1f} km ({r['dep5']['mi']:5.1f} mi)"
            f"  {e['dep5']['km']:6.1f} km ({e['dep5']['mi']:5.1f} mi)"
            f"  {r['hysplit_dep5']['km']:6.1f} km ({r['hysplit_dep5']['mi']:5.1f} mi)"
            f"  {r['air_max_ugm3']:7.1f} µg/m³"
            f"  {r['pac1']['km']:5.1f} km ({r['pac1']['mi']:4.1f} mi)"
            f"  {r['bearing']:.0f}°"
        )
    print("Forecast, 8:36 / 9:05 pulls: reach and area of 5 µg/ft², peak air, PAC-1, bearing")
    for case in CASES:
        a, b = found[f"0836_{case}"], found[f"0905_{case}"]
        print(
            f"  {case:7s} {a['dep5']['km']:5.1f} / {b['dep5']['km']:5.1f} km"
            f"  {a['dep5']['km2']:6.1f} / {b['dep5']['km2']:6.1f} km²"
            f"  {a['air_max_ugm3']:7.1f} / {b['air_max_ugm3']:7.1f} µg/m³"
            f"  {a['pac1']['km']:5.1f} / {b['pac1']['km']:5.1f} km"
            f"  {a['bearing']:.0f}° / {b['bearing']:.0f}°"
        )
    if out_json:
        out_json.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else None)
