"""Save the Department of Defense's boundary of the Iowa Army Ammunition Plant for the maps.

Usage::

    python3 make_boundary.py            # downloads; needs the network
    python3 make_boundary.py --check    # prints what would change, writes nothing

The boundary is the plant's polygon in DoD's Military Installations, Ranges, and Training
Areas (MIRTA) data set, a National Geospatial Data Asset. This data set has the boundaries
of DoD sites. The Defense Installations Spatial Data Infrastructure (DISDI) Program
compiled them from the Military Services' real property records. The script reads the
polygon from the copy that the U.S. Army Corps of Engineers hosts (its "DoD Sites -
Boundary" layer), which is the DoD-hosted copy. Esri's U.S. federal data copy of MIRTA has
the same polygon.

DoD says that the boundaries are "intended for planning purposes only, and do not
represent the legal or surveyed land parcel boundaries". It also says that they take in
land that is "federally owned or otherwise managed". Thus the outline covers about 21,500
acres. This is more than the 19,011 acres of the Army and EPA's April 2026 proposed plan
for Operable Unit 11. It is also more than the 19,127 acres of EPA's Superfund site
narrative (both are in the scenario README's plant history).

The script writes ``boundary.json``, which ``make_map_picker.py`` gives to every map
(``--site-boundary``). A refresh of this file is a deliberate step, as for the saved
forecasts. A build with it makes the same maps on any machine.
"""

from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import math
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
OUT = HERE / "boundary.json"
UTC = dt.timezone.utc

#: The U.S. Army Corps of Engineers' MIRTA service: layer 1 is "DoD Sites - Boundary".
SERVICE = "https://services7.arcgis.com/n1YM8pTrFmm7L4hs/arcgis/rest/services/mirta/FeatureServer"
LAYER = f"{SERVICE}/1"
ITEM = "https://www.arcgis.com/home/item.html?id=fc0f38c5a19a46dbacd92f2fb823ef8c"
#: The plant's site ID in MIRTA (SDSID), checked against its name.
SDSID = "9a813200-ca0d-4c52-b8ca-e7badfbf0162"
SITE_NAME = "Iowa Army Ammunition Plant"
#: The plant point the site uses (make_map_picker.LAT, LON): it must fall inside.
LAT0, LON0 = 40.825518, -91.266502
DIGITS = 5  # about 1 m: far finer than the data's planning-level accuracy

NAME = "Plant boundary (DoD)"
NOTE = (
    "The Iowa Army Ammunition Plant as the Department of Defense maps it (MIRTA): federally "
    "owned or managed land, for planning only, not a surveyed property line."
)
LINKS = [{"text": "DoD MIRTA, hosted by the Army Corps of Engineers", "url": ITEM}]


def get(url: str, params: dict[str, str]) -> Any:  # noqa: ANN401 - JSON
    """Return the JSON at ``url`` with ``params``."""
    with urllib.request.urlopen(f"{url}?{urllib.parse.urlencode(params)}", timeout=60) as r:  # noqa: S310
        return json.load(r)


def ring_acres(ring: list[list[float]]) -> float:
    """Return the area inside a ring of [longitude, latitude] points, in acres."""
    r = 6371008.8
    s = sum(
        math.radians(x2 - x1) * (2 + math.sin(math.radians(y1)) + math.sin(math.radians(y2)))
        for (x1, y1), (x2, y2) in itertools.pairwise(ring)
    )
    return abs(s * r * r / 2) / 4046.8564224


def inside(lat: float, lon: float, ring: list[list[float]]) -> bool:
    """Return whether a point is inside a ring of [longitude, latitude] points."""
    c = False
    for (x1, y1), (x2, y2) in itertools.pairwise(ring):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def boundary(feature: dict[str, Any], edited: str) -> dict[str, Any]:
    """Return the file the maps read, from MIRTA's GeoJSON feature for the plant."""
    props, geom = feature["properties"], feature["geometry"]
    if props.get("SDSID") != SDSID or props.get("SITENAME") != SITE_NAME:
        msg = f"MIRTA's feature is not the plant: {props}"
        raise SystemExit(msg)
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    if not any(
        inside(LAT0, LON0, p[0]) and not any(inside(LAT0, LON0, h) for h in p[1:]) for p in polys
    ):
        msg = "the site's plant point is outside MIRTA's boundary"
        raise SystemExit(msg)
    acres = sum(ring_acres(p[0]) - sum(ring_acres(h) for h in p[1:]) for p in polys)
    lines = []
    for ring in (r for p in polys for r in p):  # holes too: they are edges of the land
        pts = [[round(y, DIGITS), round(x, DIGITS)] for x, y in ring]
        line = [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]]
        if len(line) < 4 or line[0] != line[-1]:  # what --site-boundary requires
            msg = f"a MIRTA ring has too few points once rounded: {line}"
            raise SystemExit(msg)
        lines.append(line)
    return {
        "name": NAME,
        "note": NOTE,
        "links": LINKS,
        "site": SITE_NAME,
        "sdsid": SDSID,
        "component": "U.S. Army",
        "acres": round(acres),
        "source": LAYER,
        "edited": edited,
        "retrieved": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ"),
        "lines": lines,
    }


def download() -> dict[str, Any]:
    """Return the plant's boundary file, from the Corps of Engineers' MIRTA service."""
    info = get(LAYER, {"f": "json"})
    if info.get("name") != "DoD Sites - Boundary":
        msg = f"{LAYER} is no longer MIRTA's boundary layer: {info.get('name')!r}"
        raise SystemExit(msg)
    ms = info.get("editingInfo", {}).get("dataLastEditDate")
    edited = dt.datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d") if ms else ""
    data = get(
        f"{LAYER}/query",
        {"where": f"SDSID='{SDSID}'", "outFields": "*", "outSR": "4326", "f": "geojson"},
    )
    if len(data.get("features", [])) != 1:
        msg = f"expected one MIRTA feature for the plant, got {len(data.get('features', []))}"
        raise SystemExit(msg)
    return boundary(data["features"][0], edited)


def main(argv: list[str] | None = None) -> None:
    """Download the boundary and save it, or with --check say what would change."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--check", action="store_true", help="print what changed; write nothing")
    a = p.parse_args(argv)
    new = download()
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    same = {k: v for k, v in old.items() if k != "retrieved"} == {
        k: v for k, v in new.items() if k != "retrieved"
    }
    points = sum(len(ln) for ln in new["lines"])
    summary = f"{points} points, {new['acres']:,} acres"
    print(f"MIRTA (edited {new['edited']}): {summary}", file=sys.stderr)
    print("unchanged" if same else "changed", file=sys.stderr)
    if not a.check and not same:  # an unchanged boundary keeps its file and retrieval time
        OUT.write_text(json.dumps(new, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"wrote {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
