"""Save EPA's public sampling sites and lead readings for the map (``epa_sites.json``).

Usage::

    python3 tools/refresh_epa.py            # downloads; needs the network
    python3 tools/refresh_epa.py --check    # prints what changed, writes nothing

It reads the public layers behind EPA's Iowa Army Ammunition Plant response data viewer
(the brief's ``epa_fetch.py`` reads two of them):

- the air sampling sites and the instruments that EPA lists at each;
- the real-time readings of the four continuous lead monitors (Xact, AS01 to AS04);
- the soil sampling locations (private since December: see SOIL_STARTS_PRIVATE);
- the water sampling locations and the lab's lead result for each water sample (two
  layers added Dec. 2, which replaced EPA's earlier water results layer on its map);
- that earlier layer, for the spots that the new ones leave out (also private now);
- the air cassette (filter) results (added Nov. 29), each shown at its air site;
- the soil results (added Nov. 30), each shown at its soil sampling spot;
- the lab's lead result for each soil sample (a table added Dec. 1), listed at its
  location's spot;
- the residential sampling areas and EPA's counts for each (added Dec. 23).

With those counts, it saves the amounts from EPA's one-page residential summary. Only a PDF
has them, so ``epa_residential_summary.json`` is a transcription of it.

It also lists EPA's other IAAAP layers. It warns about any layer that it doesn't know,
because EPA adds them without notice. It writes
``scenarios/iowa-aap-lead-azide/epa_sites.json``, which the site build gives to the map as
``--reference-sites``. A refresh of this file is a deliberate step, as for the saved
forecasts. The file is the record of what EPA posted at the time of the download. A build
with it makes the same maps on any machine.

The values are EPA's preliminary data as posted. The lead layer does not name the
substance or give a detection limit. EPA calls the stations "Xact stations monitoring for
lead" (the brief's EPA 2026b).

The water table gives each sample's lead result in µg/L and a flag (none, U, UB or UJ,
which EPA's map doesn't define). Each sample also has its date without a time, and whether
EPA counts it as before or after the blast. The table also tells whether the water was
"Raw" or "Finished". EPA gives the water locations to two decimal places of latitude and
longitude.

The air cassette layer gives one result per location as text ("NON DETECT"), with no unit,
time, method or detection limit. The soil results layer said until December only whether
each location is below background or pending. It now says only that a result is available. The
soil table gives each sample's lead result in mg/kg and a flag (D, U or UJ, which EPA's map
doesn't define). It also gives the sample's date without a time, and whether EPA counts it
as before or after the blast.

References
----------
EPA (2026b) in the monitor-placement brief's list: U.S. EPA Heartland Region, Facebook
post on the equipment used for the detonation, Nov. 25, 2026.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import math
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = ROOT / "scenarios" / "iowa-aap-lead-azide"
BRIEF = SCENARIO / "postmortem" / "monitor-placement-brief"
OUT = SCENARIO / "epa_sites.json"
UTC = dt.timezone.utc
# The plant point the site uses (as epa_fetch.py), for distances.
LAT0, LON0 = 40.825518, -91.266502
#: The detonation, 9 a.m. CST Nov. 25, 2026 (as the brief's RELEASE_UTC): readings at or
#: after it are "since the blast", earlier ones are the baseline.
EVENT = dt.datetime(2026, 11, 25, 15, 0, tzinfo=UTC)
#: EPA's earlier water results layer (EARLIER_WATER) marks its Date_Collected field as UTC,
#: but its times are the clock time in Iowa (CST, UTC-6). Read as UTC, 35 of its 64 results
#: (6:00 a.m. to 8:50 a.m. CST Nov. 25) come before the 9 a.m. blast. But EPA says that all
#: 64 are "post-detonation water samples" with results on this map (EPA Press Office 2026b
#: in works_cited). And its pre-blast baseline found lead at four places (EPA Press Office
#: 2026a) where this layer has no detection. Read as CST, they run from noon to 7:37 p.m.,
#: all after the blast. water_sites() warns if a result still comes before the blast.
#:
#: The Xact layer's times are UTC: its monitors stop near 21:00Z Nov. 26, the 3 p.m. CST
#: switch-off that EPA gives.
WATER_CLOCK = dt.timedelta(hours=6)
# EPA's public viewer, "Iowa Army Ammunition Plant Response Data Viewer". It shows the app
# with the map ("Response Sample Data Viewer v8", VIEWER_MAP) inside it.
VIEWER = "https://experience.arcgis.com/experience/1ddcf8b9d8314971b00dac8893ae9cd6"
ITEMS = "https://www.arcgis.com/sharing/rest/content/items"
VIEWER_ITEM = f"{ITEMS}/1ddcf8b9d8314971b00dac8893ae9cd6"
# The app inside the viewer. Links to one station go to it, because the viewer around it does
# not pass a filter on (read in a browser on Dec. 23). Its map is the web map WEB_MAP.
VIEWER_MAP_ID = "098661ee8a4a4a7c8c5cd3cb2a43aa11"
VIEWER_MAP = f"https://experience.arcgis.com/experience/{VIEWER_MAP_ID}"
WEB_MAP = "ef0aa7afce004f7ab17231c5991f1144"
# The app's data source for the Xact lead layer: its source for WEB_MAP, then the layer's ID
# in that map. A link with ?data_filter=<this>:<where> opens the app with that layer filtered
# to one station (Experience Builder's URL parameters). download() checks that the app and
# the map still have them, because EPA rebuilds its apps. The app also names
# dataSource_2-1a21f236460-layer-8, -1a21f2446d1-layer-9 and -1a21fd25e89-layer-10. Those are
# left over from an older version, for water samples, and the app has no dataSource_2.
XACT_MAP_SOURCE, XACT_LAYER = "dataSource_8", "1a214a59c41-layer-7"
XACT_SOURCE = f"{XACT_MAP_SOURCE}-{XACT_LAYER}"
XACT_SERVICE = "IAAAP_Xact_Data_Public_Viewer"


def viewer_link(station_id: str) -> str:
    """Return EPA's map app with its lead layer filtered to one station, as EPA spells it."""
    where = urllib.parse.quote(f"Air_Station_ID='{station_id}'", safe="")
    return f"{VIEWER_MAP}/?data_filter={XACT_SOURCE}:{where}"


def viewer_problem(viewer: dict[str, Any], app: dict[str, Any], web_map: dict[str, Any]) -> str:
    """Return what is wrong with EPA's viewer for the links, or "" if they still work.

    ``viewer``, ``app`` and ``web_map`` are the data of VIEWER, VIEWER_MAP and WEB_MAP. The
    viewer must still show the app. The app must still use WEB_MAP under the name that the
    links give, and that map must still have the lead layer under the ID that they give.
    """
    if VIEWER_MAP_ID not in json.dumps(viewer):
        return f"EPA's viewer no longer shows the app {VIEWER_MAP_ID}; find its new one"
    source = app.get("dataSources", {}).get(XACT_MAP_SOURCE) or {}
    used = {
        u.get("dataSourceId")
        for w in app.get("widgets", {}).values()
        for u in (w.get("useDataSources") or [])
    }
    layers = {x.get("id"): x.get("url") or "" for x in web_map.get("operationalLayers", [])}
    if (
        source.get("itemId") != WEB_MAP
        or XACT_MAP_SOURCE not in used
        or f"/{XACT_SERVICE}/" not in layers.get(XACT_LAYER, "")
    ):
        return f"EPA's viewer no longer uses {XACT_SOURCE}; find its Xact layer's id again"
    return ""


def check_viewer() -> None:
    """Stop if EPA's viewer is gone, or no longer has the Xact data source the links filter."""
    data = []
    for item in (VIEWER_ITEM, f"{ITEMS}/{VIEWER_MAP_ID}", f"{ITEMS}/{WEB_MAP}"):
        with urllib.request.urlopen(f"{item}/data?f=json", timeout=60) as r:  # noqa: S310
            data.append(json.load(r))
    problem = viewer_problem(*data)
    if problem:
        raise SystemExit(problem)


BRIEF_URL = "https://iowaleadtracker.com/monitor-placement/"

#: What each instrument is, for the map's detail view, with the symbol beside its results.
#: The symbol is the shape of the kind of site that the instrument stands for. The Summa
#: canister stands for no kind, and its symbol is a circle. Whether an instrument has posted
#: results comes from the data (``readings``), not from this table.
#:
#: Keep these to what the sources say. Don't say what an instrument can't measure unless its
#: source says so. The sources are:
#:
#: - Xact and the air cassette: the monitor-placement brief (EPA 2026a, 2026b there);
#: - the Xact's inlets: EPA's Nov. 28 news release (EPA Press Office 2026a in works_cited);
#: - DustTrak: TSI's DustTrak II 8530 page;
#: - AreaRAE: Honeywell's AreaRAE Pro RAEMet sensor page;
#: - the Summa canister: EPA Compendium Method TO-15 (EPA/625/R-96/010b, 1999).
#:
#: The last three are in works_cited.py (checked 28 November 2026).
#: The detection limit shown beside lead-in-air results. It is the only one published: the
#: Army's, from the legend of its 3 p.m. air map ("0.18 ug/m3 - Lead Air Sampling Method
#: Detection Limit"; McFate 2026d in works_cited.py). It is for the Army's sampling method.
#: EPA did not publish the Xact monitors' own limit.
AIR_LIMIT = {
    "v": 0.18,
    "unit": "µg/m³",
    "label": "the Army's lead air sampling method, from its 3 p.m. maps of Nov. 25 (McFate 2026d)",
    # the site's Methodology and References, where McFate 2026d is listed: a path on the
    # site, so the mirror and local builds open their own copy
    "url": "/#references",
}
INSTRUMENTS: dict[str, dict[str, Any]] = {
    "xact": {
        "name": "Xact continuous lead monitor",
        "shape": "diamond",
        "limit": AIR_LIMIT,
        "text": "Collects particles from the air on a filter tape and measures their metals "
        "by X-ray fluorescence as it runs, so its readings post without a lab. EPA says it "
        "used total suspended particulate (TSP) inlets, to catch larger particles too; it "
        "hasn't published the model or detection limit. EPA also says they read 0.0 µg/m³ for "
        "30 hours after the blast, though its feed shows some small nonzero readings in that "
        "time, and that it switched them off at 3 p.m. Nov. 26, though its feed shows AS03 "
        "readings until 7:21 a.m. Nov. 27 (EPA, Nov. 28).",
    },
    "cassette": {
        "name": "Air cassette",
        "shape": "square",
        "limit": AIR_LIMIT,
        # What EPA said about them: its Nov. 29 release (EPA Press Office 2026c in
        # works_cited, read in full Nov. 30): "61 lab results from all air cassettes which
        # were placed at 39 locations", taken "prior to, during and up to eight hours after
        # the controlled detonation", "All air cassette samples came back as non-detect for
        # lead". Its layer (Air_Cassette_Sample_Results, posted Nov. 29) gives one result per
        # location, in a field named During_Event_Sample_Result, with no time or unit. Neither
        # gives the method, filter, flow rate, sampling periods or detection limit.
        "text": "A filter that collects particles from the air. A lab measures the lead on it. "
        "EPA says it has lab results for 61 air cassette samples from 39 locations, taken at "
        "different times before, during and up to eight hours after the detonation, and that "
        "all were non-detect for lead (EPA, Nov. 29). Its map gives one result per location, "
        "labeled \u201cduring event,\u201d without a sampling time. EPA hasn't published the "
        "sampling method, filter type, air flow rate, sampling periods or detection limit, so a "
        "non-detect doesn't show how little was there.",
    },
    "dusttrak": {
        "name": "DustTrak",
        "shape": "square-dot",
        "text": "A light-scattering laser photometer that gives real-time readings of the "
        "mass of particles in the air (TSI).",
    },
    "arearae": {
        "name": "AreaRAE",
        "shape": "square-dot",
        "text": "A wireless monitor for up to seven hazards, including gamma radiation, "
        "volatile organic compounds, combustible and toxic gases, and oxygen (Honeywell).",
    },
    "summa": {
        "name": "Summa canister",
        "text": "A specially prepared stainless steel canister that takes in a sample of "
        "air for a lab to test for volatile organic compounds (EPA Method TO-15).",
    },
    "water": {
        "name": "Water sample",
        "shape": "circle",
        # What EPA tested for comes from its Nov. 28 release (EPA Press Office 2026a): "All
        # water and dust wipe sampling will be analyzed for total lead only." Neither it nor
        # EPA's water layers (WATER_TYPES) give a detection limit or define the flags.
        # summarize() adds what the data say, from the data (water_text).
        "text": "Water collected for a lab to test for total lead (EPA, Nov. 28). EPA hasn't "
        "published a detection limit or said what its flags mean, so a flagged number may "
        "not be an amount the lab found.",
    },
    "water_earlier": {
        "name": "Water sample, EPA's earlier results",
        "shape": "circle",
        # EARLIER_WATER. What EPA tested for is as for "water" above. summarize() adds what its
        # results are, from the data (earlier_water_text).
        "text": "Water collected for a lab to test for total lead (EPA, Nov. 28). These "
        "results are from EPA's earlier water layer, which its map showed until Dec. 2. Its "
        "current map leaves these locations out, and EPA hasn't said why. EPA posted each "
        "result as text, with the time the water was collected, and hasn't published a "
        "detection limit, so a non-detect doesn't show how little was there.",
    },
    "soil": {
        "name": "Soil sample",
        "shape": "triangle",
        "text": "EPA lists where and when it started sampling soil.",
    },
}
#: EPA's spellings in ``Instrument_Type``.
ALIASES = {
    "dust trak": "dusttrak",
    "dusttrak": "dusttrak",
    "arearae": "arearae",
    "air cassette": "cassette",
    "summa cannister": "summa",
    "summa canister": "summa",
}
#: One symbol for each kind of site, by what it can say about lead. No common standard
#: exists for these. The diamond and square follow the monitor-placement brief's map. A
#: site's details describe the kind's own instrument (the sample that says something about
#: lead) and only name the other instruments there.
#:
#: "fill" is the color of a site's symbol once there are posted results from it since the
#: blast. Until then, the symbol is only an outline. The fill colors are the ones that EPA's
#: own map uses for each layer (its web map 4ac8e3f8e6f94a209292e5992aba5d5f, read Nov. 28,
#: 2026).
#:
#: EPA colors each lead reading by one break, 32 µg/m³. "breaks" fill a monitor by its
#: highest result since the blast. The color is that of the first break that the result is
#: below, else the last. Below the break, EPA uses green. The site uses a neutral gray
#: instead, so that the map never seems to say that a place is safe (AGENTS.md). At or above
#: the break, the site uses EPA's yellow.
KINDS: dict[str, dict[str, Any]] = {
    "lead": {
        "label": "Continuous lead monitor (Xact)",
        "shape": "diamond",
        "instrument": "xact",
        "fill": {
            "breaks": [
                {"below": 32, "color": "#8f8f8f", "label": "below 32 µg/m³"},
                {"color": "#ffee00", "label": "32 µg/m³ or more"},
            ]
        },
    },
    "realtime": {
        "label": "Air filter, with dust and gas monitors",
        "shape": "square-dot",
        "instrument": "cassette",
        "fill": {"color": "#149ece"},
    },
    "filter": {
        "label": "Air filter and gas canister",
        "shape": "square",
        "instrument": "cassette",
        "fill": {"color": "#e500ff"},
    },
    "soil": {
        "label": "Soil sampling location",
        "shape": "triangle",
        "instrument": "soil",
        "fill": {"color": "#966400"},
    },
    # EPA's own map draws its water sites as circles too
    "water": {
        "label": "Water sampling location",
        "shape": "circle",
        "instrument": "water",
        "fill": {"color": "#0000ff"},
    },
    # EARLIER_WATER: EPA's map no longer shows them, so they have no EPA color now (it drew
    # them in the same blue as "water"). The site uses a paler blue, and the map's key says
    # that this color is the site's.
    "water_earlier": {
        "label": "Water sampling location, EPA's earlier results",
        "shape": "circle",
        "instrument": "water_earlier",
        "fill": {"color": "#a9b4f5"},
        "note": "pale blue: not shown on EPA's map since Dec. 2",
    },
}
#: EPA's own totals, from its Dec. 2 release (EPA Press Office 2026e in works_cited, read in
#: full Dec. 2): "a total of over 3,300 samples of air, water, soil, and dust", "1,634 samples
#: were collected pre-detonation. 1,743 post-detonation samples have been collected as of
#: yesterday at 5:30 pm CT". Its Dec. 23 release (2026h) gives no new total. It says that EPA
#: "is publishing all data for air, water, soil, and dust that has been rigorously reviewed
#: and validated". It gives results at homes only as totals for each area. Update this with
#: EPA's next release.
EPA_TOTALS = (
    "EPA says it has collected over 3,300 samples of air, water, soil and dust: 1,634 before "
    "the detonation and 1,743 after it, as of 5:30 p.m. Dec. 1 (EPA, Dec. 2). Since Dec. 23, "
    "it gives results for homes as counts by area, not by home (EPA, Dec. 23)."
)
#: EPA's PDF of its soil results at 27 community properties (PH-01 to PH-27). It gives no
#: address or position for any of them.
COMMUNITY_PDF = "https://response.epa.gov/sites/17211/files/Community%20Property%20Data.pdf"
NOTE = (
    "EPA's preliminary data as posted, saved {when}. {which} {totals} EPA also posts "
    "soil results for 27 community properties, all from Nov. 26, after the blast. This map "
    "leaves them out for privacy. EPA's PDF lists them by number, without places. A reading "
    "near zero doesn't show whether a cloud missed the monitor or little lead got out. "
    "Measurements, not model estimates."
)


def iso(ms: float) -> str:
    """Return an ESRI time (ms since 1970, UTC) as ``YYYY-MM-DDTHH:MMZ``."""
    return dt.datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%dT%H:%MZ")


def station(sid: str) -> str:
    """Return EPA's station ID without its hyphen: the two layers spell them differently."""
    return sid.replace("-", "").strip().upper()


def instrument_keys(text: str) -> list[str]:
    """Return the instruments named in an ``Instrument_Type``, as keys of INSTRUMENTS."""
    out = []
    for part in text.split(","):
        word = part.strip()
        key = ALIASES.get(word.lower())
        if key and key not in out:
            out.append(key)
        elif not key and word:
            raise ValueError(f"unknown instrument {word!r}: add it to ALIASES and INSTRUMENTS")
    return out


def summarize_readings(recs: list[dict[str, Any]], unit: str) -> dict[str, Any]:
    """Summarize one instrument's results: since the blast, before it, and the last one."""
    # a record without a time or a value is not a measurement: leave it out
    rows = sorted(
        (r["Mon_Date_Time"], float(r["Mon_Results"]))
        for r in recs
        if r.get("Mon_Date_Time") is not None and r.get("Mon_Results") is not None
    )
    if not rows:
        msg = "a station has records but no measurements"
        raise ValueError(msg)
    event_ms = EVENT.timestamp() * 1000
    after = [(t, v) for t, v in rows if t >= event_ms]
    before = [(t, v) for t, v in rows if t < event_ms]

    def peak(rs: list[tuple[float, float]]) -> dict[str, Any] | None:
        if not rs:
            return None
        t, v = max(rs, key=lambda r: (r[1], -r[0]))  # the first time it reached the highest
        return {"v": v, "t": iso(t)}

    t_last, v_last = rows[-1]
    return {
        "unit": unit,
        "posted": len(after),
        "zero": sum(v == 0 for _, v in after),
        "max": peak(after),
        "maxBefore": peak(before),
        "first": iso(rows[0][0]),
        "last": {"v": v_last, "t": iso(t_last)},
    }


#: The script leaves out sample locations farther than this from the plant. EPA's first
#: water layer put five samples at one point in the Atlantic, about 960 miles away. That
#: point can't be a site of this response. download() reports how many it left out.
MAX_MILES = 300.0


def miles_from_plant(lat: float, lon: float) -> float:
    """Return the distance from the plant point the site uses, in miles."""
    dy = (lat - LAT0) * 111.195
    dx = (lon - LON0) * 111.195 * math.cos(math.radians(LAT0))
    return math.hypot(dx, dy) / 1.609344


def sample_spots(features: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    """Return one site per spot for a layer of sample locations with start times.

    EPA lists some spots several times, with different start times. Each spot is one
    place on the map, with every start time. The function leaves out spots beyond MAX_MILES.
    """
    spots: dict[tuple[float, float], list[str]] = {}
    for ft in features:
        if ft.get("geometry") and ft["attributes"].get("Sample_Start_Date_Time"):
            key = (round(ft["geometry"]["y"], 5), round(ft["geometry"]["x"], 5))
            spots.setdefault(key, []).append(iso(ft["attributes"]["Sample_Start_Date_Time"]))
    return sorted(
        (
            {
                "lat": lat,
                "lon": lon,
                "kind": kind,
                "instruments": [kind],
                "readings": {kind: None},
                "start": min(starts),
                "starts": sorted(starts),
            }
            for (lat, lon), starts in spots.items()
            if miles_from_plant(lat, lon) <= MAX_MILES
        ),
        key=lambda s: (s["start"], s["lat"], s["lon"]),
    )


#: EPA's words for a lab result that found nothing (``Results_Text``), upper case.
NON_DETECT = {"NON DETECT", "NON-DETECT", "NONDETECT", "ND"}


#: EPA's water data, posted Dec. 2 on its v6 web map (e4ba31040dbf402c8129cad4d82370da).
#: This map replaced EPA's water results layer (IAAAP_Water_Sampling_Locations, text results
#: with times) with two layers. The two layers, read Dec. 4 and again Dec. 6 after EPA's
#: Dec. 5 update, are:
#:
#: - Water_Sampling_Locations, "Water Sampling Locations (Initial Results Available,
#:   Remaining Data Pending)" on the map. It has one point for each location, with:
#:
#:   - Location_ID;
#:   - LocationType ("SW" or "PW", which its map's legend calls "Recreational Water" and
#:     "Public Water Supply");
#:   - LocationDescription: the name of a public water system for most "PW" locations.
#:     From Dec. 5, it is the lake's name for most "SW" ones, else empty;
#:   - Latitude and Longitude, given to two decimal places until Dec. 5 (50 locations),
#:     and to four or more since then (77 locations).
#:
#: - Priority_Water_Sample_Results_V2, "Water Sample Analytical Results" on the map. EPA's
#:   v8 web map has it in place of Prioirty_Water_Sample_Results (EPA's spelling). On Dec. 23
#:   it had the 241 rows of that table, unchanged, and 122 more. It has one row for each
#:   sample, with the soil table's columns (lab_row) and Activity ("Raw" or "Finished"; EPA's
#:   map doesn't define them). Qualifier is empty for most results above the lab's limit, or
#:   "U", "UB" or "UJ". EPA's map doesn't say what they mean. Units is "ug/L", and Matrix is
#:   "Water".
#:
#: Any other location type, activity, matrix, unit, flag or Pre/Post value stops the
#: refresh. Thus the map never shows a kind of result that its wording does not cover. A
#: result for a location that the locations layer doesn't list has no position. The script
#: leaves it off the map with a warning. The water description counts it (Dec. 6: three
#: results for location 47, one of them 7.54 µg/L before the blast, which EPA's Dec. 4 table
#: gave to Ottumwa; Dec. 23: 125 results for 100 locations). EPA's v6 map's legend names the
#: location types.
WATER_TYPES = {"SW": "recreational water", "PW": "public water supply"}
WATER_LAB_FLAGS = ("", "U", "UB", "UJ")
WATER_LAB_UNIT = "ug/L"
WATER_ACTIVITY = {"RAW": "raw", "FINISHED": "finished"}
#: The flags whose results set the line that a site is noted above. EPA's table gives every
#: result flagged U or UJ as 1 µg/L (Dec. 4: 136 of them). Every other result is above that.
#: EPA doesn't define the flags. Its Dec. 3 release says that a non-detect "represents the
#: lowest level at which the testing can reliably measure and report lead" and that "only
#: four samples from three locations registered detectable levels of lead" (EPA Press Office
#: 2026f in works_cited). It does not say which. Thus the map notes every result above that
#: line, with its flag, and calls none of them detections.
WATER_FLOOR_FLAGS = ("U", "UJ")


def water_location(ft: dict[str, Any]) -> tuple[str, float, float, str]:
    """Return one water location's ID, latitude, longitude and name.

    The name is EPA's (a public water system's) where it gives one, else what its map's
    legend calls the location's type.

    A location without an ID or a position, or of a type the map doesn't know, stops the
    refresh.
    """
    a, g = ft["attributes"], ft.get("geometry") or {}
    loc = (a.get("Location_ID") or "").strip()
    lat, lon = a.get("Latitude", g.get("y")), a.get("Longitude", g.get("x"))
    if not loc or lat is None or lon is None:
        msg = f"water location {loc or '?'} has no ID or no position"
        raise ValueError(msg)
    kind = (a.get("LocationType") or "").strip().upper()
    if kind not in WATER_TYPES:
        msg = f"water location {loc}: unknown LocationType {a.get('LocationType')!r}"
        raise ValueError(msg)
    name = (a.get("LocationDescription") or "").strip() or WATER_TYPES[kind]
    return loc, float(lat), float(lon), name


def water_lab_sample(a: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Return one row of EPA's water table as (location ID, the sample as the map lists it).

    This is as lab_row, with EPA's word for the water (``activity``: "raw" or "finished").
    """
    loc, sample = lab_row(a, "water", WATER_LAB_UNIT, WATER_LAB_FLAGS)
    if (a.get("Matrix") or "").strip().upper() != "WATER":
        raise ValueError(f"water lab result {sample['id']} at {loc}: matrix {a.get('Matrix')!r}")
    activity = WATER_ACTIVITY.get((a.get("Activity") or "").strip().upper())
    if activity is None:
        msg = f"water lab result {sample['id']} at {loc}: unknown Activity {a.get('Activity')!r}"
        raise ValueError(msg)
    return loc, sample | {"activity": activity}


def water_sites(
    locations: list[dict[str, Any]], rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Return one site per spot of EPA's water locations, with each sample's lab result.

    Locations EPA puts at the same point share one spot, named by their IDs and names
    (water_location). ``readings["water"]`` has the counts of lab_counts (a result with no
    flag counts toward ``labMax``). ``samples`` is empty, because EPA's table has no text
    results. The function leaves out a row for a location that EPA doesn't list, with a
    warning (unplaced_water counts them for the description). It also leaves out locations
    beyond MAX_MILES, and their rows.
    """
    spots: dict[tuple[float, float], list[tuple[str, str]]] = {}
    ids = []
    nowhere: list[tuple[str, str]] = []
    for ft in locations:
        loc, lat, lon, name = water_location(ft)
        ids.append(loc)
        if miles_from_plant(lat, lon) > MAX_MILES:
            warn(f"left out water location {loc}, more than {MAX_MILES:.0f} miles away")
            continue
        spots.setdefault((round(lat, 5), round(lon, 5)), []).append((loc, name))
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        msg = f"EPA's water locations repeat IDs: {dup}"
        raise ValueError(msg)
    lab: dict[str, list[dict[str, Any]]] = {}
    for ft in rows:
        loc, sample = water_lab_sample(ft["attributes"])
        if loc not in ids:
            nowhere.append((sample["id"], loc))
            continue
        lab.setdefault(loc, []).append(sample)
    if len(nowhere) > MAX_NAMED:
        warn(
            f"left out {len(nowhere)} water lab results: their {len({x for _, x in nowhere})} "
            "locations aren't on EPA's list"
        )
    else:
        for sid, loc in nowhere:
            warn(f"left out water lab result {sid}: location {loc} isn't on EPA's list")
    floors = {x["v"] for xs in lab.values() for x in xs if x["flag"] in WATER_FLOOR_FLAGS}
    if len(floors) > 1:  # the text and key say EPA gives them all one value
        msg = f"water results flagged U or UJ differ ({sorted(floors)}): check WATER_FLOOR_FLAGS"
        raise ValueError(msg)
    floor = max(floors) if floors else None
    out = []
    for (lat, lon), found in spots.items():
        here = sorted(found)
        samples = [x for loc, _ in here for x in lab.get(loc, [])]
        out.append(
            {
                "id": ", ".join(f"{name} ({loc})" for loc, name in here),
                "lat": lat,
                "lon": lon,
                "kind": "water",
                "instruments": ["water"],
                "readings": {
                    "water": {
                        "unit": WATER_LAB_UNIT.replace("ug/", "µg/"),
                        "zero": 0,
                        "pending": 0,
                        "max": None,
                        "maxBefore": None,
                        "last": None,
                        "samples": [],
                    }
                    | lab_counts(samples, WATER_LAB_FLAGS, "")
                    | above_floor(samples, floor)
                },
            }
        )
    return sorted(out, key=lambda s: (-s["readings"]["water"]["posted"], s["id"]))


#: The water description and the warnings name up to this many locations that EPA's list
#: doesn't place. For more, they give the count.
MAX_NAMED = 5


def unplaced_water(
    locations: list[dict[str, Any]], rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Return the water lab results for locations that EPA's locations layer doesn't list.

    Each is a sample as water_lab_sample gives it, with ``at`` as its location ID.
    """
    ids = {water_location(ft)[0] for ft in locations}
    out = []
    for ft in rows:
        loc, sample = water_lab_sample(ft["attributes"])
        if loc not in ids:
            out.append(sample)
    return out


def above_floor(samples: list[dict[str, Any]], floor: float | None) -> dict[str, Any]:
    """Return how many of a spot's results are above ``floor``, and the highest of them.

    ``floor`` is the value that EPA's table gives its U- and UJ-flagged results
    (WATER_FLOOR_FLAGS). With no ``floor``, the function returns nothing. ``aboveMax`` gives
    the highest result that EPA counts as after the blast, else the highest before it (the
    first, if tied). It gives the result's amount, date, flag and whether it is before or
    after the blast. A higher result from before the blast never hides a result from after
    it.
    """
    if floor is None:
        return {}
    above = sorted(
        (x for x in samples if x["v"] > floor),
        key=lambda x: (x["when"] != "post", -x["v"], x["date"], x["id"]),
    )
    top = above[0] if above else None
    return {
        "floor": floor,
        "above": len(above),
        "aboveMax": {k: top[k] for k in ("v", "date", "when", "flag")} if top else None,
    }


def water_text(
    water: list[dict[str, Any]],
    locations: list[dict[str, Any]],
    unplaced: list[dict[str, Any]] | None = None,
) -> str:
    """Return what EPA's water data say and don't, in words, from the saved spots.

    The flags named are the ones in the data. The sentence on rounded positions is there
    only while every location that EPA gives is rounded to two decimal places. ``unplaced``
    are the results for locations that EPA doesn't list (unplaced_water), which the map
    can't show.
    """
    lab = [x for s in water for x in s["readings"]["water"]["lab"]]
    if not lab:
        return ""
    flags = [f for f in WATER_LAB_FLAGS if f and any(x["flag"] == f for x in lab)]
    named = ", ".join(flags[:-1]) + f" or {flags[-1]}" if len(flags) > 1 else "".join(flags)
    text = (
        " EPA's data set (Dec. 2, with more added by Dec. 8) lists the lab's lead result for "
        "each sample, in micrograms per liter (µg/L), with its date and whether EPA counts "
        "it as before or after the blast; the dates have no times. EPA labels each sample "
        "\u201craw\u201d or \u201cfinished\u201d water without saying more."
    )
    if flags:
        unflagged = any(x["flag"] == "" for x in lab)
        text += f" It flags {'some' if unflagged else 'its'} results {named}"
        text += " and leaves others without a flag." if unflagged else "."
    rs = [s["readings"]["water"] for s in water if s["readings"]["water"].get("floor")]
    if rs:
        floor = f"{rs[0]['floor']:g} µg/L"
        n, places = sum(r["above"] for r in rs), sum(r["above"] > 0 for r in rs)
        text += (
            f" It gives every result it flags U or UJ as {floor}. {n} result"
            f"{'s are' if n != 1 else ' is'} above that, at {places} location"
            f"{'s' * (places != 1)}; on the map each such location is labeled with its "
            "highest from after the blast, or, where none is, its highest from before it, "
            "marked \u201cbefore\u201d. EPA said on Dec. 3 that "
            "only four samples from three locations in its data set then had detectable lead, "
            "all well below its action level of 15 parts per billion (15 µg/L) for drinking "
            "water, and that where lead was found it came from levels already in the "
            "environment before the blast and from differences between samples, not from the "
            "blast; it hasn't said which samples it counted (EPA, Dec. 3). On Dec. 5 it added "
            "results from 17 public water systems and 13 recreational water locations. It says "
            "all were non-detect or well below that action level: one system had an intake "
            "sample from after the blast slightly above non-detect, and three recreational "
            "locations a sample from before it. It puts these down to normal variation in "
            "sampling and says the blast did not raise lead in water (EPA, Dec. 5)."
        )
    if unplaced:
        n, at = len(unplaced), sorted({x["at"] for x in unplaced})
        many = len(at) > MAX_NAMED
        where = f"{len(at)} other locations" if many else f"location{'s' * (len(at) != 1)} "
        where += "" if many else ", ".join(at)
        text += (
            f" EPA's table also has {n} result{'s' * (n != 1)} for {where}, which its "
            f"list of locations doesn't place, so {'they are' if n != 1 else 'it is'} not "
            "on this map"
        )
        # as for placed results (above_floor): only a result above the U/UJ value counts
        line = rs[0]["floor"] if rs else None
        above = [x for x in unplaced if line is not None and x["v"] > line]
        if above:
            top = max(above, key=lambda x: (x["v"], x["when"] == "post"))
            flag = f", flagged {top['flag']}" if top["flag"] else ""
            text += (
                f"; {len(above)} {'is' if len(above) == 1 else 'are'} above {line:g} µg/L, "
                f"the highest {top['v']:g} µg/L, from "
                f"{'after' if top['when'] == 'post' else 'before'} the blast{flag}."
            )
            # a higher result from before the blast never hides the ones from after it
            post = [x["v"] for x in above if x["when"] == "post"]
            if post and top["when"] != "post":
                text += (
                    f" Of these, {len(post)} {'is' if len(post) == 1 else 'are'} from after the "
                    f"blast, the highest {max(post):g} µg/L."
                )
        else:
            text += "."
    rounded = all(
        round(v, 2) == v
        for ft in locations
        for v in (ft["attributes"].get("Latitude"), ft["attributes"].get("Longitude"))
        if v is not None
    )
    if rounded:
        text += (
            " EPA gives each location to two decimal places of latitude and longitude, so a "
            "circle can be up to about half a mile from where the water was taken."
        )
    return text


def water_result(text: str | None) -> tuple[str, float | None]:
    """Return ``("nd" | "pending" | "value", number)`` for one ``Results_Text``.

    Anything else stops the refresh, so that a person reads a new kind of result before the
    map shows it.
    """
    t = (text or "").strip()
    if t.upper() in NON_DETECT:
        return "nd", None
    if not t or t.lower().startswith("pending"):
        return "pending", None
    msg = f"unknown water result {t!r}: decide how the map shows it in water_result()"
    try:
        v = float(t)
    except ValueError:
        raise ValueError(msg) from None
    if not math.isfinite(v):  # "nan", "inf": not a measurement
        raise ValueError(msg)
    return "value", v


def water_sample(a: dict[str, Any]) -> dict[str, Any]:
    """Return one sample of EPA's water layer: its number, time, result as posted, status."""
    status, v = water_result(a.get("Results_Text"))
    when = a.get("Date_Collected")
    if when is not None:  # CST clock time stored as UTC (WATER_CLOCK)
        when += WATER_CLOCK.total_seconds() * 1000
    if status != "pending" and when is None:
        msg = f"water sample {a.get('External_Sample_Number')!r} has a result but no time"
        raise ValueError(msg)
    sample: dict[str, Any] = {
        "id": (a.get("External_Sample_Number") or "").strip().rstrip("-"),
        "t": iso(when) if when is not None else None,
        "result": (a.get("Results_Text") or "").strip(),
        "status": status,
        "_ms": when,
    }
    if v is not None:
        sample["v"] = v
    return sample


def water_summary(samples: list[dict[str, Any]], unit: str) -> dict[str, Any]:
    """Summarize one spot's samples like the Xact monitors' results, with each sample listed."""
    samples = sorted(samples, key=lambda x: (x["_ms"] is None, x["_ms"] or 0, x["id"]))
    event_ms = EVENT.timestamp() * 1000
    done = [x for x in samples if x["status"] != "pending"]
    after = [x for x in done if x["_ms"] >= event_ms]
    before = [x for x in done if x["_ms"] < event_ms]

    def peak(xs: list[dict[str, Any]]) -> dict[str, Any] | None:
        vs = [x for x in xs if "v" in x]
        if not vs:
            return None
        top = max(vs, key=lambda x: (x["v"], -x["_ms"]))  # the first time it got there
        return {"v": top["v"], "t": top["t"]}

    valued = [x for x in done if "v" in x]
    r: dict[str, Any] = {
        "unit": unit,
        "posted": len(after),
        "zero": sum(x.get("v") == 0 for x in after),
        "before": len(before),
        "nondetect": sum(x["status"] == "nd" for x in done),
        "pending": len(samples) - len(done),
        "max": peak(after),
        "maxBefore": peak(before),
        "last": {"v": valued[-1]["v"], "t": valued[-1]["t"]} if valued else None,
        "samples": [{k: v for k, v in x.items() if k != "_ms"} for x in samples],
    }
    if done:
        r["first"] = done[0]["t"]
    return r


#: EPA's earlier water results layer (IAAAP_Water_Sampling_Locations). It was on EPA's map
#: from its v2 web map (Nov. 27) to v5. EPA left it off its v6 map (Dec. 2) and used
#: Water_Sampling_Locations and Prioirty_Water_Sample_Results in its place.
#:
#: Its sample numbers name their locations ("SW-146-" is location 146). 23 of its 57 spots
#: have a location in the new layers, and the new results stand for them. The other 34 (38
#: results, all "NON DETECT" and taken after the blast, and five "Pending Sampling on
#: 11/28/26" placeholders) are not on EPA's v6 map. EPA did not say why. The map keeps their
#: results as EPA's earlier results, as their own kind. It leaves out the placeholders,
#: which have no results.
EARLIER_WATER = "IAAAP_Water_Sampling_Locations"


def earlier_location(sample_id: str) -> str:
    """Return the location an earlier water sample number names: "SW-146-FD" is "146"."""
    parts = sample_id.split("-")
    return parts[1].strip() if len(parts) > 1 else ""


def earlier_water_sites(features: list[dict[str, Any]], current: set[str]) -> list[dict[str, Any]]:
    """Return EPA's earlier water results at spots its current layers don't have.

    The function returns one site for each spot of the earlier layer, as the map showed it
    until Dec. 2, of kind ``water_earlier``. Each site lists its samples with their times
    and results as posted (text). The function leaves out samples whose number names a
    location in ``current``. It also leaves out a spot with no other result (only
    placeholders for samples still to be taken), or beyond MAX_MILES.
    """
    spots: dict[tuple[float, float], list[dict[str, Any]]] = {}
    units = set()
    nowhere = []
    for ft in features:
        a = ft["attributes"]
        if a.get("Latitude") is None or a.get("Longitude") is None:
            nowhere.append(a.get("External_Sample_Number") or "?")
            continue
        sample = water_sample(a)
        if sample["status"] != "pending":
            units.add((a.get("Result_Units") or "").strip())
        spots.setdefault((round(a["Latitude"], 5), round(a["Longitude"], 5)), []).append(sample)
    if nowhere:
        warn(f"left out {len(nowhere)} earlier water samples, no location: {', '.join(nowhere)}")
    if len(units) > 1:
        raise ValueError(f"the earlier water layer mixes units: {sorted(units)}")
    unit = (units.pop() if units else "ug/L").replace("ug/", "µg/")
    event_ms = EVENT.timestamp() * 1000
    out = []
    for (lat, lon), found in spots.items():
        samples = [x for x in found if earlier_location(x["id"]) not in current]
        done = [x for x in samples if x["status"] != "pending"]
        if not done:
            continue
        if miles_from_plant(lat, lon) > MAX_MILES:
            ids = ", ".join(x["id"] or "?" for x in done)
            warn(f"left out earlier water results {ids}, more than {MAX_MILES:.0f} miles away")
            continue
        early = [x["id"] for x in done if x["_ms"] < event_ms]
        if early:  # EPA said every result in this layer is post-detonation
            warn(f"earlier water results before the blast, check WATER_CLOCK: {', '.join(early)}")
        r = water_summary(done, unit)
        out.append(
            {
                "id": ", ".join(dict.fromkeys(x["id"] for x in r["samples"] if x["id"])),
                "lat": lat,
                "lon": lon,
                "kind": "water_earlier",
                "instruments": ["water_earlier"],
                "readings": {"water_earlier": r},
            }
        )
    return sorted(out, key=lambda s: (s["readings"]["water_earlier"]["first"], s["id"]))


#: Since Dec. 5, EPA's earlier water layer asks for a login ("Token Required"): it is no
#: longer public. download() then keeps the spots as this site last saved them from it
#: (Dec. 4, 1:12 a.m. CST), and their description says so.
EARLIER_WATER_PRIVATE = (
    " EPA has since made that layer private (by Dec. 6), so these are its results as this "
    "site saved them on Dec. 4."
)


def layer_private(query_url: str) -> bool:
    """Return whether an ArcGIS layer answers that it needs a login ("Token Required").

    A layer that EPA removed or renamed answers otherwise (or not at all): then the
    function returns False.
    """
    q = urllib.parse.urlencode({"where": "1=1", "returnCountOnly": "true", "f": "json"})
    try:
        with urllib.request.urlopen(f"{query_url}?{q}", timeout=60) as r:  # noqa: S310
            err = json.load(r).get("error") or {}
    except (OSError, ValueError):
        return False
    return err.get("code") == TOKEN_REQUIRED or err.get("messageCode") == "GWM_0003"


#: The code that ArcGIS gives in its answer for a layer that needs a login ("Token
#: Required").
TOKEN_REQUIRED = 499


def keep_earlier(
    saved: list[dict[str, Any]],
    *,
    private: bool,
    layer: str = EARLIER_WATER,
    what: str = "earlier water",
) -> list[dict[str, Any]]:
    """Return the saved spots of a layer to keep now that it gives none, or stop the refresh.

    ``layer`` is EPA's name for it, and ``what`` is the name in the messages. The function
    calls the layer private (EARLIER_WATER_PRIVATE, SOIL_STARTS_PRIVATE) only if it answers that it
    needs a login. A layer that is gone or renamed stops the refresh, and so do no saved
    spots to keep. Thus the map never says what the script did not check, and it never
    drops the spots without notice.
    """
    if not private:
        msg = f"EPA's {layer} layer came back empty but isn't private: check it (READ)"
        raise SystemExit(msg)
    if not saved:
        msg = f"EPA's {layer} layer is private and no saved spots were found in {OUT.name}"
        raise SystemExit(msg)
    warn(f"EPA's {what} layer is private: kept {len(saved)} saved spots from {OUT.name}")
    return saved


def saved_earlier_sites(path: Path, current: set[str]) -> list[dict[str, Any]]:
    """Return the earlier water spots saved in ``path`` (``water_earlier``).

    Use this when the script can no longer read EPA's layer (EARLIER_WATER_PRIVATE). The
    function leaves out, with a warning, a spot with a sample whose number names a location
    in ``current`` (EPA's current water locations). This is as earlier_water_sites leaves
    out those samples.
    """
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for s in saved.get("sites", []):
        if s.get("kind") != "water_earlier":
            continue
        ids = [x["id"] for x in s["readings"]["water_earlier"]["samples"]]
        if any(earlier_location(i) in current for i in ids):
            warn(f"left out saved earlier water spot {s['id']}: EPA now lists its location")
            continue
        out.append(s)
    return out


#: EPA's list of soil sampling places and start times. It asks for a login since December
#: (Dec. 23: "Token Required"), and EPA's v8 web map does not use it. download() then keeps the
#: spots as this site last saved them from it (Dec. 6), and their description says so.
SOIL_STARTS = "IAAAP_Soil_Sampling_Location"
SOIL_STARTS_PRIVATE = (
    " EPA has since made its list of soil sampling times private (by Dec. 23), so the start "
    "times are the ones this site saved on Dec. 6."
)


def saved_soil_spots(path: Path) -> list[dict[str, Any]]:
    """Return the soil spots with start times saved in ``path``, without their results.

    Use this when the script can no longer read EPA's layer (SOIL_STARTS_PRIVATE). The spots
    are as sample_spots gives them, and the refresh adds the results that EPA posts now.
    """
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [
        {k: v for k, v in s.items() if k != "id"} | {"readings": {"soil": None}}
        for s in saved.get("sites", [])
        if s.get("kind") == "soil" and s.get("starts")
    ]


def earlier_water_text(earlier: list[dict[str, Any]]) -> str:
    """Return what EPA's earlier water results are, in words, from the saved spots."""
    seen = {x["status"] for s in earlier for x in s["readings"]["water_earlier"]["samples"]}
    if not seen:
        return ""
    kinds = [w for st, w in (("nd", "\u201cNON DETECT\u201d"), ("value", "a number")) if st in seen]
    return f" Results are in micrograms per liter (µg/L); each is {' or '.join(kinds)}."


def posted_text(
    air: list[dict[str, Any]],
    water: list[dict[str, Any]],
    soil: list[dict[str, Any]] | None = None,
    earlier: list[dict[str, Any]] | None = None,
) -> str:
    """Return which sites have posted results, for the note: "the four continuous ..."."""
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
    lead = sum(s["kind"] == "lead" for s in air)
    which = (
        [f"the {words.get(lead, lead)} continuous lead monitor{'s' * (lead != 1)}"] if lead else []
    )
    filters = sum(bool(s["readings"].get("cassette")) for s in air)
    if filters:
        which.append(f"the air cassettes at {filters} air site{'s' * (filters != 1)}")
    done = [s for s in water if s["readings"]["water"]["posted"] + s["readings"]["water"]["before"]]
    if done:
        which.append(f"{len(done)} water sampling spot{'s' * (len(done) != 1)}")
    ground = sum(bool((s["readings"].get("soil") or {}).get("untimed")) for s in soil or [])
    if ground:
        which.append(f"{ground} soil sampling spot{'s' * (ground != 1)}")
    n = len(earlier or [])
    also = (
        f" This map also keeps EPA's earlier results at {n} water sampling "
        f"spot{'s' * (n != 1)} that EPA's map no longer shows."
        if n
        else ""
    )
    if not which:
        return "None of the sites on EPA's map have posted results." + also
    listed = which[0] if len(which) == 1 else f"{', '.join(which[:-1])} and {which[-1]}"
    return f"Of the sites on EPA's map, only {listed} have posted results." + also


#: The map shows an air cassette result at the air site nearest it, if that site is within
#: this many meters. A result farther from every air site stops the refresh, so that a
#: person places it by hand. EPA's points for AS-5 and AS-8 (Nov. 29) are 690 and 1,108 m
#: from those stations. No other station is within 1.4 km of either. The rest are within
#: 7 m.
CASSETTE_MATCH_M = 1500.0
#: A result more than this far from its site says so in the site's details.
CASSETTE_NOTE_M = 100.0
#: Where a cassette result's time would be: EPA's layer gives none, and names its field
#: During_Event_Sample_Result.
CASSETTE_WHEN = "\u201cduring event,\u201d no time given"


def meters_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the distance between two nearby points, in meters (as miles_from_plant)."""
    dy = (lat1 - lat2) * 111_195.0
    dx = (lon1 - lon2) * 111_195.0 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(dx, dy)


def _station_number(sid: str) -> str:
    """Return the number in a station ID: "AS-1", "AS-01" and "AS01" are all "1"."""
    digits = "".join(c for c in sid if c.isdigit())
    return digits.lstrip("0") or digits


def cassette_record(ft: dict[str, Any]) -> tuple[str, float, float, str]:
    """Return one air cassette record's name, latitude, longitude and result text.

    A record without a location, or with a result other than "NON DETECT" (EPA's layer has
    no unit or time to show a number with), stops the refresh.
    """
    a, g = ft["attributes"], ft.get("geometry") or {}
    name = (a.get("Sample_Location") or "").strip()
    lat, lon = a.get("Lat", g.get("y")), a.get("Long", g.get("x"))
    if lat is None or lon is None:
        msg = f"air cassette result {name!r} has no location"
        raise ValueError(msg)
    text = (a.get("During_Event_Sample_Result") or "").strip()
    if text.upper() not in NON_DETECT:
        msg = f"unknown air cassette result {text!r}: decide how the map shows it"
        raise ValueError(msg)
    return name, float(lat), float(lon), text


def add_cassettes(air: list[dict[str, Any]], features: list[dict[str, Any]]) -> None:
    """Put EPA's air cassette results into the air sites' ``readings["cassette"]``."""
    for sid, samples in cassette_results(features, air).items():
        site = next(s for s in air if s["id"] == sid)
        if "cassette" not in site["instruments"]:
            msg = f"an air cassette result is nearest {sid}, which EPA doesn't list a cassette at"
            raise ValueError(msg)
        site["readings"]["cassette"] = cassette_summary(samples)


def cassette_results(
    features: list[dict[str, Any]], air: list[dict[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    """Return EPA's air cassette results by the ID of the air site each is shown at.

    Each result goes to the air site nearest its own point (by coordinates, not by name),
    if one is within CASSETTE_MATCH_M. A result farther from every site stops the refresh.
    The function reports a result whose name is different from its site's name, but does
    not stop.
    """
    out: dict[str, list[dict[str, Any]]] = {}
    for ft in features:
        name, lat, lon, text = cassette_record(ft)
        d, k = min((meters_between(lat, lon, s["lat"], s["lon"]), k) for k, s in enumerate(air))
        near = air[k]
        if d > CASSETTE_MATCH_M:
            msg = (
                f"air cassette result {name!r} is {d:.0f} m from the nearest air site "
                f"({near['id']}): decide where the map shows it"
            )
            raise ValueError(msg)
        if _station_number(name) != _station_number(near["id"]):
            warn(f"air cassette result {name} is nearest air site {near['id']} ({d:.0f} m)")
        sample: dict[str, Any] = {
            "id": name,
            "t": None,
            "when": CASSETTE_WHEN,
            "result": text,
            "status": "nd",
        }
        if d > CASSETTE_NOTE_M:
            sample["note"] = f"EPA\u2019s map puts this result {d / 1609.344:.1f} mi from the site"
        out.setdefault(near["id"], []).append(sample)
    return out


def cassette_summary(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize one air site's cassette results like a water spot's, with no times.

    EPA labels each "during event", so each counts as posted since the blast (``during``
    says how many have no time). No result is a number, so there is no highest or latest.
    """
    samples = sorted(samples, key=lambda x: x["id"])
    n = len(samples)
    return {
        "unit": "",
        "posted": n,
        "during": n,
        "zero": 0,
        "before": 0,
        "nondetect": sum(x["status"] == "nd" for x in samples),
        "pending": 0,
        "max": None,
        "maxBefore": None,
        "last": None,
        "samples": samples,
    }


#: EPA's soil results (Non_Structures_Soils_Locations, "Lead Non-Structure Soil Sampling
#: Locations" on its v4 web map c4907d58346248a6803ca1f4a2ea1249, posted Nov. 30, read
#: Dec. 1). The fields are Location_ID, Latitude, Longitude, Result_Available ("Yes"/"No")
#: and Below_Background ("Yes"/"Pending"). EPA's map pops up "Yes" as "Within or below
#: background." and "Pending" as "Result is pending.". It gives no value, unit, time,
#: background level, method or detection limit. Any other value stops the refresh. A "No"
#: means above background, and the map must not show that until its wording is decided. The
#: lab's results have the same limit: see SOIL_BACKGROUND_MAX.
#:
#: EPA's v8 web map has Non_Structures_Soils_Locations_v3 in its place (read Dec. 23), with
#: the same 61 locations. Below_Background is empty for each one, and Result_Available is
#: "Yes". Its popup lists the lab's results instead. Thus an empty Below_Background says only
#: that EPA has results there ("available"), or, with Result_Available "No", that it doesn't
#: have them yet ("pending").
SOIL_RESULT = {
    "": ("available", "Lab results posted"),
    "YES": ("background", "Within or below background"),
    "PENDING": ("pending", "Pending"),
}
#: A soil result goes to the soil spot nearest it if one is within this many meters, else
#: it is a spot of its own. On Dec. 1, 55 of 61 were within 10 m of a listed spot. Four
#: (SS-D-1-T1 to SS-D-4-T1) sit on points that EPA's soil location layer lists without a
#: start time, and sample_spots() leaves those points out. Two (SS-D-1-03, SS-D-1-T5) are
#: 7.5 and 17.8 km from any point that it lists. These are six spots of their own.
SOIL_MATCH_M = 50.0
#: Where a soil result's time would be: EPA's layer gives none.
SOIL_WHEN = "no time given"
#: What EPA's Nov. 30 release adds (EPA Press Office 2026d in works_cited, read in full
#: Dec. 1): "lab results from 114 pre- and post-detonation samples from 57 locations of soil
#: from non-structures, all of which have come back within or below background lead levels
#: for the area", "four additional locations that have pre-detonation results, with
#: post-detonation results pending", and "background amounts of lead in soil in Iowa range
#: between 8.4 to 38.2 mg/kg" (from the U.S. Geological Survey). Neither the release nor the
#: map says which results, or how many, are from after the blast.
SOIL_RESULTS_TEXT = (
    " EPA's soil results map (Nov. 30) gives each location's result only as \u201cwithin or "
    "below background\u201d or pending, without a sampling time. EPA says the results are from "
    "114 samples taken before and after the blast at 57 locations, and that four more "
    "locations have results from before the blast, with those from after it pending (EPA, "
    "Nov. 30). It gives Iowa's background as 8.4 to 38.2 mg/kg, from the U.S. Geological "
    "Survey. EPA hasn't published the amounts of lead, the method or a detection limit, and "
    "its map doesn't say which results are from samples taken after the blast, so a result "
    "doesn't show how much lead is there or whether any came from the blast."
)
#: The same, once EPA's table of lab results is read too (SOIL_LAB_TEXT follows it).
SOIL_VERDICT_TEXT = (
    " EPA's soil results map (Nov. 30) gives each location's result as \u201cwithin or below "
    "background\u201d or pending. It gives Iowa's background as 8.4 to 38.2 mg/kg, from the "
    "U.S. Geological Survey."
)
#: The same, once EPA's locations layer no longer says how a result compares with background.
SOIL_AVAILABLE_TEXT = (
    " EPA's map gave each location's result as \u201cwithin or below background\u201d or "
    "pending until December. It now gives the lab's results instead. EPA gives Iowa's "
    "background as 8.4 to 38.2 mg/kg, from the U.S. Geological Survey (EPA, Nov. 30)."
)
#: EPA's table of lab results for soil. EPA's v8 web map has Non_Structures_Soils_Table_v4 in
#: place of the first table. On Dec. 23 it had the 117 rows of that table, unchanged, and 13
#: more (last edited Dec. 9). The first table was Non_Structures_Soils_Table2, "Lead
#: Non-Structure Soil Analytical Results" on its v5 web map 3d24278714c8436ea2296db21c73727a
#: (last edited Dec. 1, 8:06 p.m. CST, read Dec. 2). Each has one row for each sample, with
#: these fields: Location_ID, Sample_ID, Analyte ("Lead"), Result, Qualifier ("D", "U" or
#: "UJ"), Units ("mg/kg"), Matrix ("Soil", or "Solid" for four rows of v4),
#: Pre_Post_Detonation ("Pre" or "Post"), Latitude, Longitude and Date (month/day/year, no
#: time). Neither the table nor EPA's viewer says what the qualifiers mean, or gives a method
#: or a detection limit. Any other analyte, unit, qualifier or Pre/Post value stops the
#: refresh. Thus the map never shows a kind of result that its wording does not cover.
SOIL_LAB_FLAGS = ("D", "U", "UJ")
SOIL_LAB_WHEN = {"PRE": "pre", "POST": "post"}
SOIL_LAB_UNIT = "mg/kg"
#: The brief says that the amounts that the models put on the ground are too small for soil
#: to show ("What testing could show it", Table A: under 0.1 mg/kg at the highest point).
#: EPA's Dec. 2 release (EPA Press Office 2026e in works_cited, read in full Dec. 2) says a
#: "not detected" result means lead "was not found at or above the established 'reporting
#: limit'", and that "marginal increases or decreases" between pre- and post-samples are
#: "sampling variability". It doesn't tie "not detected" to a flag, or name a method.
SOIL_LAB_TEXT = (
    " EPA's data set (Dec. 2, with more added by Dec. 9) also lists the lab's lead result for "
    "each sample, in milligrams "
    "per kilogram (mg/kg), with its date and whether EPA counts it as before or after the "
    "blast. The dates have no times. EPA flags each result D, U or UJ and its map doesn't "
    "say what the flags mean; it says some results are \u201cnot detected,\u201d meaning no "
    "lead was found at or above the lab's reporting limit, and that small rises or falls at "
    "a location are likely differences between samples (EPA, Dec. 2). It hasn't published "
    "the method. A result near background doesn't show whether any lead came from the "
    "blast: the amounts this site's models put on the ground would add less than 0.1 mg/kg "
    "to soil."
)


def soil_sample(ft: dict[str, Any]) -> tuple[float, float, dict[str, Any]]:
    """Return one soil result's latitude, longitude and sample, as the map lists it.

    A record without a location, or with a result the map doesn't know, stops the refresh.
    """
    a, g = ft["attributes"], ft.get("geometry") or {}
    name = (a.get("Location_ID") or "").strip()
    lat, lon = a.get("Latitude", g.get("y")), a.get("Longitude", g.get("x"))
    if lat is None or lon is None:
        msg = f"soil result {name!r} has no location"
        raise ValueError(msg)
    flag = (a.get("Below_Background") or "").strip().upper()
    # the December layer leaves this empty, so there only Result_Available says "pending"
    if not flag and (a.get("Result_Available") or "").strip().upper() == "NO":
        flag = "PENDING"
    if flag not in SOIL_RESULT:
        msg = f"unknown soil result {a.get('Below_Background')!r} at {name}: decide how to show it"
        raise ValueError(msg)
    status, text = SOIL_RESULT[flag]
    if not flag and (a.get("Result_Available") or "").strip().upper() != "YES":
        msg = f"unknown soil result at {name}: neither available nor compared with background"
        raise ValueError(msg)
    if (status == "pending") != ((a.get("Result_Available") or "").strip().upper() == "NO"):
        msg = f"soil result {name}: Result_Available and Below_Background disagree"
        raise ValueError(msg)
    sample = {"id": name, "t": None, "when": SOIL_WHEN, "result": text, "status": status}
    return float(lat), float(lon), sample


def lab_row(
    a: dict[str, Any], what: str, unit: str, flags: tuple[str, ...]
) -> tuple[str, dict[str, Any]]:
    """Return one row of an EPA lab table as (location ID, the sample as the map lists it).

    EPA's soil and water tables share their columns: Location_ID, Sample_ID, Analyte,
    Result, Qualifier, Units, Pre_Post_Detonation and Date (month/day/year, no time). A row
    that the map's wording does not cover (another analyte, unit, flag or Pre/Post value, no
    result, or a date that disagrees with Pre/Post) stops the refresh. ``what`` names the
    table in the message.
    """
    loc, sid = (a.get("Location_ID") or "").strip(), (a.get("Sample_ID") or "").strip()

    def stop(why: str) -> ValueError:
        return ValueError(f"{what} lab result {sid or '?'} at {loc or '?'}: {why}")

    if not loc:
        raise stop("no location ID")
    if (a.get("Analyte") or "").strip().upper() != "LEAD":
        raise stop(f"analyte {a.get('Analyte')!r}: decide how to show it")
    if (a.get("Units") or "").strip() != unit:
        raise stop(f"units {a.get('Units')!r}")
    flag = (a.get("Qualifier") or "").strip().upper()
    if flag not in flags:
        raise stop(f"unknown flag {a.get('Qualifier')!r}: decide how to show it")
    when = SOIL_LAB_WHEN.get((a.get("Pre_Post_Detonation") or "").strip().upper())
    if when is None:
        raise stop(f"Pre_Post_Detonation is {a.get('Pre_Post_Detonation')!r}")
    if not isinstance(a.get("Result"), (int, float)) or not math.isfinite(a["Result"]):
        raise stop(f"result {a.get('Result')!r} is not a number")
    try:
        day = dt.datetime.strptime((a.get("Date") or "").strip(), "%m/%d/%Y").date()  # noqa: DTZ007
    except ValueError:
        raise stop(f"date {a.get('Date')!r}") from None
    blast = EVENT.astimezone(dt.timezone(dt.timedelta(hours=-6))).date()
    # "Pre" on the day itself can be a sample from before 9 a.m. (two water rows since Dec. 8)
    if (when == "pre" and day > blast) or (when == "post" and day < blast):
        raise stop(f"dated {day} but labeled {a.get('Pre_Post_Detonation')}")
    return loc, {
        "id": sid,
        "at": loc,
        "date": day.isoformat(),
        "when": when,
        "v": float(a["Result"]),
        "flag": flag,
    }


#: The highest lead in Iowa's soil that EPA calls background, in mg/kg (EPA, Nov. 30). The
#: map's words are for results within it. EPA's December layer no longer says "No" for a result
#: above it, so soil_lab_sample compares each result.
SOIL_BACKGROUND_MAX = 38.2


def soil_lab_sample(a: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Return one row of EPA's soil table as (location ID, the sample as the map lists it).

    A result above background stops the refresh, until someone decides the map's wording.
    """
    loc, x = lab_row(a, "soil", SOIL_LAB_UNIT, SOIL_LAB_FLAGS)
    if x["v"] > SOIL_BACKGROUND_MAX:
        msg = (
            f"soil lab result {x['id']} at {loc}: {x['v']:g} mg/kg is above EPA's background "
            f"({SOIL_BACKGROUND_MAX:g} mg/kg). Decide the map's wording first: see SOIL_RESULT"
        )
        raise ValueError(msg)
    return loc, x


def lab_counts(lab: list[dict[str, Any]], flags: tuple[str, ...], seen: str) -> dict[str, Any]:
    """Return the counts the map shows for a spot's lab results (``lab``, oldest first).

    ``posted`` and ``before`` count the ones that EPA labels post- and pre-detonation. Thus
    the map fills a spot with a post-detonation result. ``flagged`` counts the results with
    a flag other than ``seen`` (``flagNames`` lists those flags, from ``flags``). ``labMax``
    is the highest post-detonation result flagged ``seen``. ``max`` stays empty elsewhere:
    the map labels sites by it, in the air monitors' unit.
    """
    lab = sorted(lab, key=lambda x: (x["date"], x["at"], x["id"]))
    post = [x for x in lab if x["when"] == "post"]
    found = [x for x in post if x["flag"] == seen]
    top = max(found, key=lambda x: x["v"]) if found else None
    return {
        "posted": len(post),
        "before": len(lab) - len(post),
        "flagged": sum(x["flag"] != seen for x in lab),
        "flagNames": [f for f in flags if f != seen],
        "labMax": {"v": top["v"], "date": top["date"]} if top else None,
        "lab": lab,
    }


def add_soil_lab(spots: list[dict[str, Any]], rows: list[dict[str, Any]]) -> None:
    """Put EPA's lab results for soil into the spots' ``readings["soil"]``, by location ID.

    Each row goes to the spot that lists its Location_ID among its soil results. See
    lab_counts for what the function adds (a result flagged D counts toward ``labMax``). A
    row for a location with no spot stops the refresh, unless the location is beyond
    MAX_MILES, where the function keeps no spot.
    """
    where = {
        x["id"]: s for s in spots for x in (s["readings"].get("soil") or {}).get("samples", [])
    }
    found: dict[int, list[dict[str, Any]]] = {}
    for ft in rows:
        a = ft["attributes"]
        loc, sample = soil_lab_sample(a)
        spot = where.get(loc)
        if spot is None:
            lat, lon = a.get("Latitude"), a.get("Longitude")
            if lat is not None and lon is not None and miles_from_plant(lat, lon) > MAX_MILES:
                warn(
                    f"left out soil lab result {sample['id']}, more than {MAX_MILES:.0f} miles away"
                )
                continue
            msg = f"soil lab result {sample['id']} is for {loc}, which has no soil spot"
            raise ValueError(msg)
        found.setdefault(id(spot), []).append(sample)
    for s in spots:
        if found.get(id(s)):
            r = s["readings"]["soil"]
            r.update(unit=SOIL_LAB_UNIT, **lab_counts(found[id(s)], SOIL_LAB_FLAGS, "D"))


def soil_summary(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize one spot's soil results, with no times: none counts as since the blast.

    ``untimed`` counts the results posted without a time. ``background`` counts those within
    or below background. ``available`` counts those of which EPA says only that it has
    results. No result is a number, so there is no highest or latest.
    """
    samples = sorted(samples, key=lambda x: x["id"])
    done = [x for x in samples if x["status"] != "pending"]
    return {
        "unit": "",
        "posted": 0,
        "untimed": len(done),
        "zero": 0,
        "before": 0,
        "background": sum(x["status"] == "background" for x in done),
        "available": sum(x["status"] == "available" for x in done),
        "pending": len(samples) - len(done),
        "max": None,
        "maxBefore": None,
        "last": None,
        "samples": samples,
    }


def add_soil_results(
    spots: list[dict[str, Any]], features: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Return the soil spots with EPA's soil results in ``readings["soil"]``.

    Each result goes to the spot nearest it (by coordinates) within SOIL_MATCH_M, or to a
    spot of its own. The function leaves out results beyond MAX_MILES. A spot with results
    takes its name from EPA's location IDs there.
    """
    found: dict[int, list[dict[str, Any]]] = {}
    out = [copy.deepcopy(s) for s in spots]
    for ft in features:
        lat, lon, sample = soil_sample(ft)
        # the nearest spot, with the ones made for earlier results too: results within
        # SOIL_MATCH_M of each other share one spot, as at the listed ones
        d, k = min(
            ((meters_between(lat, lon, s["lat"], s["lon"]), k) for k, s in enumerate(out)),
            default=(math.inf, -1),
        )
        if d <= SOIL_MATCH_M:
            found.setdefault(k, []).append(sample)
        elif miles_from_plant(lat, lon) <= MAX_MILES:
            found[len(out)] = [sample]
            out.append(
                {
                    "lat": round(lat, 5),
                    "lon": round(lon, 5),
                    "kind": "soil",
                    "instruments": ["soil"],
                    "readings": {},
                }
            )
        else:
            warn(f"left out soil result {sample['id']}, more than {MAX_MILES:.0f} miles away")
    for k, samples in found.items():
        out[k]["readings"]["soil"] = soil_summary(samples)
        out[k]["id"] = ", ".join(x["id"] for x in out[k]["readings"]["soil"]["samples"])
    return out


def soil_texts(spots: list[dict[str, Any]], *, starts_saved: bool = False) -> tuple[str, str]:
    """Return what to add to the soil kind's label and its description, from the spots.

    Every soil start time that EPA lists so far is before the blast. Until EPA posts soil
    results, say that the samples are from before it. Once it posts results that give no
    time, say that instead. The start times are still before the blast, but the results may
    not be from those samples. A later start time drops both. ``starts_saved`` says that the
    start times are the ones that this site saved (SOIL_STARTS_PRIVATE).
    """
    event = EVENT.strftime("%Y-%m-%dT%H:%MZ")
    starts = [t for s in spots for t in s.get("starts", [])]
    early = bool(starts) and all(t < event for t in starts)
    if any(s["readings"].get("soil") for s in spots):
        lead = " Every start time EPA lists for its soil sampling is before the blast." * early
        lead += SOIL_STARTS_PRIVATE * starts_saved
        if any((s["readings"].get("soil") or {}).get("lab") for s in spots):
            told = any((s["readings"].get("soil") or {}).get("background") for s in spots)
            return "", lead + (SOIL_VERDICT_TEXT if told else SOIL_AVAILABLE_TEXT) + SOIL_LAB_TEXT
        return "", lead + SOIL_RESULTS_TEXT
    if early:
        return " (before the blast)", (
            " Every soil sample EPA lists here was started before the blast; EPA hasn't "
            "posted locations or results for its soil samples taken after it."
        )
    return "", ""


#: EPA's residential results (IA_AAP_Res_Quad, "Iowa AAP Residential Quadrants", ArcGIS item
#: 0aeedd7793be431abf9b27af9eb13c57, on its v8 web map; read Dec. 23). Layer 1 has the areas'
#: outlines, with the field Quad. Table 12 (quad_res_tbl_pub_1211) has one row for each area
#: (Location), kind of sample (Matrix) and place (Sub_Location). It gives how many locations
#: and samples EPA tested, how many had lead detected ("detect") and how many exceeded a level
#: ("exc"). Each count is there for before the blast (pre_), after it (post_) and both
#: (total_). The total_ fields are numbers, and the others are text. They are empty where EPA
#: has no samples from that phase. NE has an outline and no rows.
#:
#: The table does not say which level a result exceeded. EPA's Dec. 23 release (EPA Press
#: Office 2026h in works_cited) gives its screening levels: 5 µg/ft² for dust indoors, 100
#: µg/ft² for dust outdoors and 200 mg/kg for soil. The counts for dust agree with those
#: levels and the highest results in EPA's one-page summary. The count for soil does not: the
#: summary has a soil result of 1,300 mg/kg in SW_R15, and the table counts none that exceed.
#: The release also says that 51 locations had soil above 200 mg/kg. The map gives the counts
#: as posted and says so.
RES_AREAS = "IA_AAP_Res_Quad"
#: EPA's labels for the areas (the popup titles on its map), in the order of the map's list.
#: The labels and EPA's outlines disagree (read Dec. 23, in the layer's own coordinates).
#: From the center of the areas (they leave a gap of a few miles around it), the arcs of
#: SW_R5, SW_R10 and SW_R15 are 10, 20 and 30 miles out, and the labels say 5, 10 and 15.
#: area_note measures them and says so.
AREA_LABELS = {
    "SW_R5": "Southwest of Detonation <5 miles",
    "SW_R10": "Southwest of Detonation 5-10 miles",
    "SW_R15": "Southwest of Detonation 10-15 miles",
    "SW_R15UP": "Southwest of Detonation >15 miles",
    "NW": "Northwest",
    "SE": "Southeast",
    "NE": "Northeast",
}
#: What each (Matrix, Sub_Location) is called on the map, in the order of its rows.
AREA_SAMPLES = {
    ("Dust Wipe", "Interior"): "Dust, inside",
    ("Dust Wipe", "Exterior"): "Dust, outside",
    ("Soil", "Soil"): "Soil",
    ("Soil", "Garden"): "Garden soil",
    ("Tap Water", "Tap Water"): "Tap water",
    ("Tap Water", "Well Water"): "Well water",
    ("Tap Water", "Spigot Water"): "Spigot water",
    ("Tap Water", "Outdoor Spigot"): "Outdoor spigot",
    ("Tap Water", "Hose Water"): "Hose water",
}
AREA_PHASES = ("pre", "post", "total")
#: The map's names for the counts, and the table's (after the phase).
AREA_COUNTS = {
    "locations": "total_locations",
    "detect": "detect_locations",
    "exceed": "exc_locations",
    "samples": "total_samples",
    "detectSamples": "detect_samples",
    "exceedSamples": "exc_samples",
}
#: EPA's one-page PDF of the lowest, highest and average results in each area, transcribed.
RES_SUMMARY = SCENARIO / "epa_residential_summary.json"
AREA_NOTE = (
    "EPA's counts for the residential locations it sampled in each area, {when}: "
    "locations where the lab detected lead, and locations above a level "
    "(\u201cexceedances\u201d). EPA's table doesn't name the levels. Its Dec. 23 news "
    "release gives screening levels of 5 µg/ft² for dust inside, 100 µg/ft² for dust outside and "
    "200 mg/kg for soil. {soil} says 51 locations had soil above 200 mg/kg. It counts 67 "
    "samples above that from before the blast and 64 from after it. The averages and ranges are "
    "from EPA's one-page summary of {pdf}, which counts a non-detect as the lab's reporting "
    "limit.{below}{changed} EPA did not sample every location both before and "
    "after the blast, and one high result can come from old paint.{drawn} An area is too wide to "
    "show where the cloud went. Measurements, not model estimates."
)


def area_count(row: dict[str, Any], phase: str) -> dict[str, int] | None:
    """Return one phase's counts from a row of EPA's residential table, or None if it has none.

    A count that is not a whole number, a phase with only some of its counts, or more
    detections than samples stops the refresh.
    """
    raw = {k: row.get(f"{phase}_{name}") for k, name in AREA_COUNTS.items()}
    if all(v is None or not str(v).strip() for v in raw.values()):
        return None
    try:
        n = {k: int(str(v).strip()) for k, v in raw.items()}
    except ValueError:  # one is missing, or is not a whole number
        n = {}
    if (
        not n
        or min(n.values()) < 0
        or max(n["detect"], n["exceed"]) > n["locations"]
        or max(n["detectSamples"], n["exceedSamples"]) > n["samples"]
    ):
        at = f"{row.get('Location')}, {row.get('Matrix')}, {row.get('Sub_Location')}"
        msg = f"EPA's residential table: the {phase} counts for {at} are odd: {raw}"
        raise ValueError(msg)
    return n


def pdf_counts(summary: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    """Return EPA's counts from when its PDF was transcribed, by area and kind of sample."""
    return {
        (x["area"], x["sample"]): {p: x[p] for p in AREA_PHASES} for x in summary.get("counts", [])
    }


def area_reach(areas: list[dict[str, Any]]) -> list[int]:
    """Return how far out EPA draws the areas it labels to 5, 10 and 15 miles, in whole miles.

    The distance is from the center of the areas: SW_R5's north edge and its east edge point
    to it, but the outline cuts that corner off. The list is empty if an area is missing.
    """
    points = {a["id"]: [p for line in a["lines"] for p in line] for a in areas}
    rings = ("SW_R5", "SW_R10", "SW_R15")
    if not all(points.get(k) for k in rings):
        return []
    lat, lon = (max(p[i] for p in points["SW_R5"]) for i in (0, 1))
    return [round(max(meters_between(lat, lon, *p) for p in points[k]) / 1609.344) for k in rings]


def summary_days(summary: dict[str, Any]) -> tuple[str, str]:
    """Return the day of EPA's PDF and the day of the counts saved with it, as "Dec. 23"."""
    iowa = dt.timezone(dt.timedelta(hours=-6))
    created = summary["source"]["created"].replace("Z", "+00:00")  # Python 3.10 needs this
    pdf = dt.datetime.fromisoformat(created).astimezone(iowa)
    return f"{pdf:%b. %-d}", f"{dt.date.fromisoformat(summary['counts_date']):%b. %-d}"


def area_note(areas: list[dict[str, Any]], summary: dict[str, Any], when: str) -> str:
    """Return the note for the areas, with the dates and the limits that fit these counts.

    The dates and the sentence on soil ranges come from the transcription of EPA's PDF, so
    they stay true when someone transcribes a newer one.
    """
    pdf, counted = summary_days(summary)
    ranges = [x["pre"]["max"] for x in summary["rows"] if x["matrix"] == "Soil" and x["pre"]]
    now = {(a["id"], r["sample"]): {p: r[p] for p in AREA_PHASES} for a in areas for r in a["rows"]}
    same = now == pdf_counts(summary)
    soil = [r["total"] for a in areas for r in a["rows"] if "soil" in r["sample"].lower()]
    reach = area_reach(areas)
    none = bool(soil) and not any(n and n["exceed"] for n in soil)
    return AREA_NOTE.format(
        when=f"as posted {counted}" if same else f"as posted when this site saved them, {when}",
        soil="The table counts no soil exceedances, yet the release" if none else "The release",
        pdf=pdf,
        below=" Its soil ranges from before the blast all end below 200 mg/kg, and the release "
        "doesn't explain why."
        if ranges and max(ranges) < 200
        else "",
        changed=""
        if same
        else " EPA's counts changed after that summary, so rows with new counts don't have them.",
        drawn=""
        if reach in ([], [5, 10, 15])
        else (
            " EPA's names for the southwest areas give distances of 5, 10 and 15 miles, but EPA "
            f"draws them out to about {reach[0]}, {reach[1]} and {reach[2]} miles from the "
            "center of its areas. It doesn't say which is right, so a place can be in a "
            "different area than its distance suggests."
        ),
    )


def area_sites(
    outlines: list[dict[str, Any]],
    rows: list[dict[str, Any]],
    summary: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return EPA's residential sampling areas: their outlines, and its counts for each.

    ``summary`` is the transcription of EPA's PDF (RES_SUMMARY). Its amounts go with the
    counts for the same area and sample. An area or a kind of sample that the map has no name
    for stops the refresh. So does an amount that has no row in the table. The amounts are
    only as new as the PDF. Thus, if EPA's counts for a row are not the ones that the PDF was
    transcribed with, the row has no amounts, and the refresh warns.
    """
    lines: dict[str, list[list[list[float]]]] = {}
    for ft in outlines:
        quad = (ft["attributes"].get("Quad") or "").strip()
        if quad not in AREA_LABELS or quad in lines:
            msg = f"unknown or repeated residential area {quad!r}: see AREA_LABELS"
            raise ValueError(msg)
        lines[quad] = [
            [[round(y, 5), round(x, 5)] for x, y, *_ in ring] for ring in ft["geometry"]["rings"]
        ]
    amounts = {(x["area"], x["matrix"], x["sub"]): x for x in (summary or {}).get("rows", [])}
    counts = pdf_counts(summary or {})
    found: dict[str, dict[tuple[str, str], dict[str, Any]]] = {q: {} for q in lines}
    for ft in rows:
        a = ft["attributes"]
        quad, *kind = ((a.get(k) or "").strip() for k in ("Location", "Matrix", "Sub_Location"))
        key = (kind[0], kind[1])
        if quad not in found or key not in AREA_SAMPLES or key in found[quad]:
            msg = f"unknown or repeated residential result {quad!r}, {key}: see AREA_SAMPLES"
            raise ValueError(msg)
        row: dict[str, Any] = {"sample": AREA_SAMPLES[key]}
        row |= {phase: area_count(a, phase) for phase in AREA_PHASES}
        got = amounts.pop((quad, *key), None)
        if got and counts.get((quad, row["sample"])) != {p: row[p] for p in AREA_PHASES}:
            warn(
                f"EPA's counts for {quad}, {row['sample']} changed since its one-page PDF: left "
                f"out the averages and ranges. See if EPA posted a new PDF ({RES_SUMMARY.name})"
            )
        elif got:
            row["amounts"] = {"unit": got["unit"].replace("ug/", "µg/").replace("ft2", "ft²")} | {
                phase: got[phase] for phase in AREA_PHASES
            }
        found[quad][key] = row
    if amounts:
        msg = f"{RES_SUMMARY.name} has amounts with no counts in EPA's table: {sorted(amounts)}"
        raise ValueError(msg)
    return [
        {
            "id": quad,
            "label": label,
            "lines": lines[quad],
            "rows": [found[quad][k] for k in AREA_SAMPLES if k in found[quad]],
        }
        for quad, label in AREA_LABELS.items()
        if quad in lines
    ]


#: EPA's screening level for soil at homes, mg/kg (its Dec. 23 release).
SOIL_SCREENING = 200


def area_cautions(area: dict[str, Any], reach: list[int], summary: dict[str, Any]) -> list[str]:
    """Return what a reader must know to read this area's table, to show beside it.

    They are where EPA draws the area, if that isn't the distance in its name (``reach``, from
    area_reach), and a high soil result that EPA's count of exceedances doesn't include. That
    result is from the transcription of EPA's PDF (``summary``). Thus it stays when EPA's
    counts change and the row has no amounts (area_sites).
    """
    out = []
    if reach not in ([], [5, 10, 15]):
        near, middle, far = reach
        drawn = {
            "SW_R5": f"out to about {near} miles",
            "SW_R10": f"from about {near} to {middle} miles out",
            "SW_R15": f"from about {middle} to {far} miles out",
            "SW_R15UP": f"from about {far} miles out",
        }.get(area["id"])
        if drawn:
            out.append(f"EPA draws this area {drawn}, not at the distance in its name.")
    soils = [
        x["total"]["max"]
        for x in summary["rows"]
        if (x["area"], x["matrix"], x["sub"]) == (area["id"], "Soil", "Soil")
    ]
    exceed = [r["total"]["exceed"] for r in area["rows"] if r["sample"] == "Soil" and r["total"]]
    if soils and max(soils) > SOIL_SCREENING and exceed == [0]:
        out.append(
            "EPA's table counts no soil exceedances here, but its one-page summary of "
            f"{summary_days(summary)[0]} gives a soil result here of {max(soils):,g} mg/kg. "
            f"EPA's release gives a screening level of {SOIL_SCREENING}."
        )
    return out


def areas_layer(areas: list[dict[str, Any]], when: str) -> dict[str, Any]:
    """Return the map's ``areas`` entry for the areas (area_sites), or nothing without them.

    ``when`` is the time of the download, in words.
    """
    if not areas:
        return {}
    summary = json.loads(RES_SUMMARY.read_text(encoding="utf-8"))
    pdf = summary["source"]["url"]
    reach = area_reach(areas)
    cautions = [area_cautions(a, reach, summary) for a in areas]
    return {
        "areas": {
            "name": "EPA residential results by area",
            "note": area_note(areas, summary, when),
            "links": [
                {"text": "EPA's one-page summary (PDF)", "url": pdf},
                {"text": "EPA's response data viewer", "url": VIEWER},
            ],
            "areas": [
                {**a, "cautions": c} if c else a for a, c in zip(areas, cautions, strict=True)
            ],
        }
    }


def summarize(  # noqa: PLR0913, PLR0917 - one argument per EPA layer
    sites: list[dict[str, Any]],
    recs: list[dict[str, Any]],
    soil: list[dict[str, Any]],
    retrieved: dt.datetime,
    water: list[dict[str, Any]] | None = None,
    cassette: list[dict[str, Any]] | None = None,
    soil_results: list[dict[str, Any]] | None = None,
    soil_lab: list[dict[str, Any]] | None = None,
    water_lab: list[dict[str, Any]] | None = None,
    water_earlier: list[dict[str, Any]] | None = None,
    earlier_saved: list[dict[str, Any]] | None = None,
    soil_saved: list[dict[str, Any]] | None = None,
    areas: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return the map's ``--reference-sites`` data from the layers' features.

    ``water_earlier`` is EPA's earlier water results layer (EARLIER_WATER). With none,
    ``earlier_saved`` are its spots as last saved (saved_earlier_sites), kept as they are.
    In the same way, ``soil_saved`` are the soil spots as last saved (saved_soil_spots), for
    use with no ``soil``. ``areas`` are the residential sampling areas (area_sites).

    The other layers are:

    - ``water``: EPA's water locations (``Water_Sampling_Locations``);
    - ``water_lab``: its table of lab results for water (``Priority_Water_Sample_Results_V2``);
    - ``cassette``: its air cassette results (``Air_Cassette_Sample_Results``);
    - ``soil_results``: its soil results (``Non_Structures_Soils_Locations_v3``);
    - ``soil_lab``: its table of lab results for soil (``Non_Structures_Soils_Table_v4``).
    """
    by_station: dict[str, list[dict[str, Any]]] = {}
    units = set()
    for r in recs:
        by_station.setdefault(station(r["Air_Station_ID"]), []).append(r)
        units.add(r["Mon_Units"])
    if len(units) > 1:
        raise ValueError(f"the lead layer mixes units: {sorted(units)}")
    unit = (units.pop() if units else "µg/m3").replace("m3", "m³")
    out_sites = []
    ids = [station(ft["attributes"]["Station_ID"]) for ft in sites]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        msg = f"the site list repeats station IDs: {dup}"
        raise ValueError(msg)
    for ft in sites:
        a, g = ft["attributes"], ft["geometry"]
        sid = station(a["Station_ID"])
        keys = instrument_keys(a["Instrument_Type"] or "")
        site: dict[str, Any] = {"id": sid, "lat": round(g["y"], 5), "lon": round(g["x"], 5)}
        if sid in by_station:
            site |= {"kind": "lead", "instruments": ["xact", *keys]}
        else:
            site |= {
                "kind": "realtime" if {"dusttrak", "arearae"} & set(keys) else "filter",
                "instruments": keys,
            }
        # one entry per instrument there: its results, or null until EPA posts some
        site["readings"] = dict.fromkeys(site["instruments"])
        if sid in by_station:
            recs_here = by_station.pop(sid)
            site["readings"]["xact"] = summarize_readings(recs_here, unit) | {
                "url": viewer_link(recs_here[0]["Air_Station_ID"])
            }
        out_sites.append(site)
    if by_station:
        raise ValueError(f"readings for stations not in the site list: {sorted(by_station)}")
    out_sites.sort(key=lambda s: s["id"])
    add_cassettes(out_sites, cassette or [])
    spots = sample_spots(soil, "soil") if soil else soil_saved or []
    soil_out = add_soil_results(spots, soil_results or [])
    add_soil_lab(soil_out, soil_lab or [])
    water_out = water_sites(water or [], water_lab or [])
    kinds, instruments = copy.deepcopy(KINDS), copy.deepcopy(INSTRUMENTS)
    unplaced = unplaced_water(water or [], water_lab or [])
    instruments["water"]["text"] += water_text(water_out, water or [], unplaced)
    current = {water_location(ft)[0] for ft in water or []}
    earlier_out = earlier_water_sites(water_earlier or [], current)
    if not water_earlier and earlier_saved:
        earlier_out = earlier_saved
        instruments["water_earlier"]["text"] += EARLIER_WATER_PRIVATE
    instruments["water_earlier"]["text"] += earlier_water_text(earlier_out)
    # what the soil spots can and can't say about when
    label, text = soil_texts(soil_out, starts_saved=not soil and bool(soil_saved))
    kinds["soil"]["label"] += label
    instruments["soil"]["text"] += text
    when = retrieved.astimezone(dt.timezone(dt.timedelta(hours=-6)))
    when_text = f"{when:%b. %-d, %Y, %-I:%M} {'a.m.' if when.hour < 12 else 'p.m.'} CST"
    return areas_layer(areas or [], when_text) | {
        "name": "EPA sampling sites",
        "note": NOTE.format(
            when=when_text,
            which=posted_text(out_sites, water_out, soil_out, earlier_out),
            totals=EPA_TOTALS,
        ),
        "links": [
            {"text": "EPA's response data viewer", "url": VIEWER},
            {"text": "EPA's soil results for community properties (PDF)", "url": COMMUNITY_PDF},
            {"text": "the monitor-placement analysis", "url": BRIEF_URL},
        ],
        "retrieved": retrieved.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ"),
        "event": EVENT.strftime("%Y-%m-%dT%H:%MZ"),
        "kinds": kinds,
        "instruments": instruments,
        "sites": out_sites + soil_out + water_out + earlier_out,
    }


#: EPA's IAAAP feature services (the names in their URLs): the ones that this script reads,
#: and the ones that it leaves out on purpose. Any other is new, and download() warns about
#: it.
READ = {
    "Air_Sampling_and_Monitoring_Location",
    "IAAAP_Xact_Data_Public_Viewer",
    # start times; private since December (SOIL_STARTS_PRIVATE)
    SOIL_STARTS,
    # water locations, "Water Sampling Locations (Initial Results Available, Remaining Data
    # Pending)" on EPA's v6 web map (e4ba31040dbf402c8129cad4d82370da), posted Dec. 2
    "Water_Sampling_Locations",
    # the lab's lead result for each water sample, "Water Sample Analytical Results" on the
    # v8 web map (WEB_MAP), last edited Dec. 8
    "Priority_Water_Sample_Results_V2",
    # EPA's earlier water results, left off its v6 map: read for the spots the new layers
    # don't have (EARLIER_WATER); private since Dec. 5 (EARLIER_WATER_PRIVATE)
    EARLIER_WATER,
    # one result per air site, "Lead Air Cassette Sampling Locations" on EPA's v3 web map
    # (13b2a59d0dc741a6a158d0131c21d0e9), posted Nov. 29
    "Air_Cassette_Sample_Results",
    # which locations have results, "Lead Non-Structure Soil Sampling Locations" on the v8 web
    # map, last edited Dec. 8
    "Non_Structures_Soils_Locations_v3",
    # the lab's lead result for each soil sample, "Lead Non-Structure Soil Analytical
    # Results" on the v8 web map, last edited Dec. 9
    "Non_Structures_Soils_Table_v4",
    # residential results by area, "Residential Summaries by direction" and "Residential
    # Summary" on the v8 web map, posted Dec. 23
    RES_AREAS,
}
SKIPPED = {
    # water locations and start times only, replaced on EPA's map (its v2 web map,
    # c1e0b1616cf14059aca2647ed1d587bd) by IAAAP_Water_Sampling_Locations, with results
    "IAAAP_Water_Sampling_Location",
    # empty points for results to come (dust or wipe, tap water); private since December.
    # IA_AAP_Res_Quad has the results
    "IAAAP_Dust_and_Tap_Water_Placeholders",
    # replaced on EPA's v8 web map (WEB_MAP) by the three services with "v3", "v4" and "V2" in
    # READ, which have the same rows and more
    "Non_Structures_Soils_Locations",
    "Non_Structures_Soils_Table2",
    "Prioirty_Water_Sample_Results",
    # soil at 27 community properties (PH-01 to PH-27, Nov. 26, all after the blast): lead and
    # five other substances. Its lead results agree with EPA's PDF "Community Property Data".
    # The map leaves it out, for privacy. The map's note
    # says so and links the PDF (COMMUNITY_PDF)
    "Priority_Community_Soil_Results",
}
#: The ArcGIS search for EPA Region 7's items about the plant.
SEARCH = "https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode(
    {
        "q": 'owner:Region7.Start_EPAEXT AND (IAAAP OR "Iowa Army Ammunition" OR "Iowa AAP")',
        "num": "100",
        "f": "json",
    }
)


def unread_layers(items: list[dict[str, Any]]) -> list[str]:
    """Return EPA's IAAAP feature services, from an ArcGIS search, that this script doesn't know."""
    names = set()
    for it in items:
        url = it.get("url") or ""
        if it.get("type") == "Feature Service" and "/services/" in url:
            names.add(url.split("/services/", 1)[1].split("/", 1)[0])
    return sorted(names - READ - SKIPPED)


def warn(text: str) -> None:
    """Report something to look at, but do not stop: GitHub shows it as a warning."""
    sys.stderr.write(f"warning: {text}\n")


def check_layers() -> None:
    """Warn about EPA layers that this script doesn't know."""
    with urllib.request.urlopen(SEARCH, timeout=60) as r:
        items = json.load(r).get("results", [])
    new = unread_layers(items)
    if new:
        warn(f"EPA has IAAAP layers this doesn't read: {', '.join(new)} (see READ, SKIPPED)")


def check_layers_safely() -> None:
    """Run check_layers; any failure in it is only a warning, and the refresh goes on."""
    try:
        check_layers()
    except Exception as e:  # noqa: BLE001 - advisory: the lead readings must still refresh
        warn(f"couldn't check EPA's list of layers: {e!r}")


def require_records(layers: dict[str, list[Any]]) -> None:
    """Stop if a layer came back with no records.

    A layer that EPA renamed or removed answers with an error, which reads as no records. If
    the script saves that, the layer's sites go off the map, as if EPA withdrew them.
    """
    empty = [name for name, got in layers.items() if not got]
    if empty:
        msg = f"EPA's {', '.join(empty)} layer came back empty: check it still exists (READ)"
        raise SystemExit(msg)


def download() -> dict[str, Any]:
    """Download the layers now and return the summary."""
    sys.path.insert(0, str(BRIEF))
    import epa_fetch  # noqa: PLC0415 - the brief's module, found through the path above

    check_viewer()
    check_layers_safely()
    now = dt.datetime.now(UTC)
    sites = epa_fetch.query(epa_fetch.SITES, orderByFields="Station_ID")
    recs = [
        ft["attributes"]
        for ft in epa_fetch.query(epa_fetch.XACT, orderByFields="objectid", returnGeometry="false")
    ]
    soil = epa_fetch.query(
        f"{epa_fetch.SERVICES}/{SOIL_STARTS}/FeatureServer/0/query",
        orderByFields="OBJECTID_1",
    )
    water = epa_fetch.query(
        f"{epa_fetch.SERVICES}/Water_Sampling_Locations/FeatureServer/0/query",
        orderByFields="OBJECTID",  # its ID field went with EPA's Dec. 5 update
    )
    water_earlier = epa_fetch.query(
        f"{epa_fetch.SERVICES}/{EARLIER_WATER}/FeatureServer/0/query",
        orderByFields="RN",
    )
    water_lab = epa_fetch.query(
        f"{epa_fetch.SERVICES}/Priority_Water_Sample_Results_V2/FeatureServer/0/query",
        orderByFields="ID",  # it has no OBJECTID
        returnGeometry="false",
    )
    cassette = epa_fetch.query(
        f"{epa_fetch.SERVICES}/Air_Cassette_Sample_Results/FeatureServer/0/query",
        orderByFields="OBJECTID",
    )
    soil_results = epa_fetch.query(
        f"{epa_fetch.SERVICES}/Non_Structures_Soils_Locations_v3/FeatureServer/0/query",
        orderByFields="OBJECTID",
    )
    soil_lab = epa_fetch.query(
        f"{epa_fetch.SERVICES}/Non_Structures_Soils_Table_v4/FeatureServer/0/query",
        orderByFields="OBJECTID",
        returnGeometry="false",
    )
    outlines = epa_fetch.query(
        f"{epa_fetch.SERVICES}/{RES_AREAS}/FeatureServer/1/query", orderByFields="OBJECTID"
    )
    residential = epa_fetch.query(
        f"{epa_fetch.SERVICES}/{RES_AREAS}/FeatureServer/12/query",
        orderByFields="OBJECTID",
        returnGeometry="false",
    )
    far = [
        ft
        for ft in soil
        if ft.get("geometry")
        and miles_from_plant(ft["geometry"]["y"], ft["geometry"]["x"]) > MAX_MILES
    ]
    if far:
        sys.stdout.write(
            f"left out {len(far)} sample records more than {MAX_MILES:.0f} miles away\n"
        )
    require_records(
        {
            "air sampling sites": sites,
            "Xact readings": recs,
            "water locations": water,
            "water lab results": water_lab,
            "air cassette results": cassette,
            "soil results": soil_results,
            "soil lab results": soil_lab,
            "residential areas": outlines,
            "residential results": residential,
        }
    )
    saved = []
    if not water_earlier:  # private since Dec. 5 (EARLIER_WATER_PRIVATE)
        url = f"{epa_fetch.SERVICES}/{EARLIER_WATER}/FeatureServer/0/query"
        current = {water_location(ft)[0] for ft in water}
        saved = keep_earlier(saved_earlier_sites(OUT, current), private=layer_private(url))
    soil_saved = []
    if not soil:  # private since December (SOIL_STARTS_PRIVATE)
        url = f"{epa_fetch.SERVICES}/{SOIL_STARTS}/FeatureServer/0/query"
        soil_saved = keep_earlier(
            saved_soil_spots(OUT),
            private=layer_private(url),
            layer=SOIL_STARTS,
            what="soil start times",
        )
    summary = json.loads(RES_SUMMARY.read_text(encoding="utf-8"))
    return summarize(
        sites,
        recs,
        soil,
        now,
        water,
        cassette,
        soil_results,
        soil_lab,
        water_lab,
        water_earlier,
        earlier_saved=saved,
        soil_saved=soil_saved,
        areas=area_sites(outlines, residential, summary),
    )


def dumps(data: dict[str, Any]) -> str:
    """Return the file's text: sorted keys, one site per line, so a refresh diffs well."""
    head = {k: v for k, v in data.items() if k != "sites"}
    body = json.dumps(head, ensure_ascii=False, indent=1, sort_keys=True)
    rows = ",\n".join(
        "  " + json.dumps(s, ensure_ascii=False, sort_keys=True) for s in data["sites"]
    )
    return body[:-2] + ',\n "sites": [\n' + rows + "\n ]\n}\n"


def main(argv: list[str] | None = None) -> None:
    """Download and write (or, with --check, compare) the file."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="print what was found; write nothing")
    ap.add_argument("-o", "--out", type=Path, default=OUT, help=f"default: {OUT.relative_to(ROOT)}")
    a = ap.parse_args(argv)
    data = download()
    lead = [s for s in data["sites"] if s["kind"] == "lead"]
    n = sum(s["readings"]["xact"]["posted"] for s in lead)
    sys.stdout.write(
        f"{data['retrieved']}: {len(data['sites'])} air sites and soil and water spots, "
        f"{len(lead)} lead monitors, {n} readings since the blast\n"
    )
    for s in lead:
        r = s["readings"]["xact"]
        top = f"highest {r['max']['v']} at {r['max']['t']}" if r["max"] else "none since the blast"
        sys.stdout.write(f"  {s['id']}: {top}, last {r['last']['t']}\n")
    if a.check:
        return
    a.out.write_text(dumps(data), encoding="utf-8")
    sys.stdout.write(f"wrote {a.out}\n")


if __name__ == "__main__":
    main()
