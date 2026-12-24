"""How tools/refresh_epa.py summarizes EPA's public layers for the map, without the network."""

from __future__ import annotations

import argparse
import datetime as dt
import io
import json
from typing import TYPE_CHECKING

import pytest

import puff_dispersal as puff
from tools import refresh_epa as epa

if TYPE_CHECKING:
    from pathlib import Path

UTC = dt.timezone.utc


def _ms(text: str) -> float:
    return dt.datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp() * 1000


def _site(sid: str, instruments: str, lat: float = 40.7) -> dict[str, object]:
    return {
        "attributes": {"Station_ID": sid, "Instrument_Type": instruments},
        "geometry": {"x": -91.3, "y": lat},
    }


def _reading(sid: str, when: str, value: float) -> dict[str, object]:
    return {
        "Air_Station_ID": sid,
        "Mon_Date_Time": _ms(when),
        "Mon_Results": value,
        "Mon_Units": "µg/m3",
    }


SITES = [
    _site("AS-01", "Dust Trak, AreaRAE, Air Cassette, Summa Cannister"),
    _site("AS-02", "Air Cassette, Summa Cannister", 40.6),
]
READINGS = [
    _reading("AS01", "2026-11-25 14:00", 0.006),  # before the blast
    _reading("AS01", "2026-11-25 15:10", 0.002),
    _reading("AS01", "2026-11-25 16:00", 0.004),
    _reading("AS01", "2026-11-25 17:00", 0.004),  # the same highest again, later
    _reading("AS01", "2026-11-26 21:00", 0.0),
]
SOIL = [
    # two samples at one spot (EPA lists some spots more than once): one place on the map
    {
        "attributes": {"Sample_Start_Date_Time": _ms("2026-11-23 12:30")},
        "geometry": {"x": -91.2, "y": 40.8},
    },
    {
        "attributes": {"Sample_Start_Date_Time": _ms("2026-11-23 10:00")},
        "geometry": {"x": -91.2, "y": 40.8},
    },
]
NOW = dt.datetime(2026, 11, 28, 7, 12, tzinfo=UTC)


def test_sites_get_a_kind_by_what_they_can_say_about_lead() -> None:
    out = epa.summarize(SITES, READINGS, SOIL, NOW)
    by_id = {s.get("id", s["kind"]): s for s in out["sites"]}
    assert by_id["AS01"]["kind"] == "lead"  # the layers spell it AS-01 and AS01
    assert by_id["AS01"]["instruments"] == ["xact", "dusttrak", "arearae", "cassette", "summa"]
    assert by_id["AS02"]["kind"] == "filter"
    assert by_id["soil"]["start"] == "2026-11-23T10:00Z"
    assert by_id["soil"]["starts"] == ["2026-11-23T10:00Z", "2026-11-23T12:30Z"]
    assert sum(s["kind"] == "soil" for s in out["sites"]) == 1
    # one entry per instrument there: results where EPA posted some, null where it hasn't
    assert by_id["AS01"]["readings"]["xact"]["unit"] == "µg/m³"
    assert {i: r for i, r in by_id["AS01"]["readings"].items() if i != "xact"} == dict.fromkeys(
        ["dusttrak", "arearae", "cassette", "summa"]
    )
    assert by_id["AS02"]["readings"] == {"cassette": None, "summa": None}
    assert by_id["soil"]["readings"] == {"soil": None}
    assert "unit" not in out  # each summary carries its own
    assert {s["shape"] for s in out["kinds"].values()} == {
        "diamond",
        "square-dot",
        "square",
        "triangle",
        "circle",
    }
    # each kind's details describe the sample that says something about lead; its sites have it
    assert {k: v["instrument"] for k, v in out["kinds"].items()} == {
        "lead": "xact",
        "realtime": "cassette",
        "filter": "cassette",
        "soil": "soil",
        "water": "water",
        "water_earlier": "water_earlier",
    }
    for s in out["sites"]:
        assert out["kinds"][s["kind"]]["instrument"] in s["instruments"]
    assert out["retrieved"] == "2026-11-28T07:12Z"
    assert "Nov. 28, 2026, 1:12 a.m. CST" in out["note"]


def test_readings_split_at_the_blast() -> None:
    r = epa.summarize(SITES, READINGS, [], NOW)["sites"][0]["readings"]["xact"]
    # a link to EPA's viewer with its lead layer filtered to this station, as EPA spells it
    assert r["url"] == (
        f"{epa.VIEWER_MAP}/?data_filter={epa.XACT_SOURCE}:Air_Station_ID%3D%27AS01%27"
    )
    assert r["posted"] == 4  # from 9 a.m. CST on
    assert r["zero"] == 1
    assert r["max"] == {"v": 0.004, "t": "2026-11-25T16:00Z"}  # the first time it got there
    assert r["maxBefore"] == {"v": 0.006, "t": "2026-11-25T14:00Z"}
    assert r["last"] == {"v": 0.0, "t": "2026-11-26T21:00Z"}


def test_surprises_in_the_layers_stop_the_refresh() -> None:
    with pytest.raises(ValueError, match="unknown instrument"):
        epa.summarize([_site("AS-03", "Gamma Meter")], [], [], NOW)
    with pytest.raises(ValueError, match="not in the site list"):
        epa.summarize(SITES, [_reading("AS09", "2026-11-25 16:00", 0.0)], [], NOW)
    with pytest.raises(ValueError, match="mixes units"):
        epa.summarize(SITES, [*READINGS, {**READINGS[1], "Mon_Units": "ng/m3"}], [], NOW)
    with pytest.raises(ValueError, match="repeats station IDs"):  # AS-01 and AS01 are one station
        epa.summarize([*SITES, _site("AS01", "Air Cassette")], READINGS, [], NOW)


def test_a_record_without_a_value_is_left_out() -> None:
    """EPA's layer may hold a record with no result; it isn't a measurement of zero."""
    blank = {**READINGS[1], "Mon_Results": None}
    r = epa.summarize(SITES, [*READINGS, blank], [], NOW)["sites"][0]["readings"]["xact"]
    assert r["posted"] == 4


def test_the_file_is_json_with_a_site_per_line() -> None:
    data = epa.summarize(SITES, READINGS, SOIL, NOW)
    text = epa.dumps(data)
    assert json.loads(text) == data
    assert text.count('\n  {"') == len(data["sites"])


def _water(loc: str, lat: float, lon: float, kind: str = "SW", name: str | None = None) -> dict:
    """Return a record of EPA's water locations (Water_Sampling_Locations)."""
    return {
        "attributes": {
            "Location_ID": loc,
            "LocationType": kind,
            "LocationDescription": name,
            "Latitude": lat,
            "Longitude": lon,
        },
        "geometry": {"x": lon, "y": lat},
    }


def _water_lab(
    loc: str,
    sample: str,
    day: str,
    when: str,
    v: float,
    flag: str = "U",
    activity: str = "Raw",
) -> dict:
    """Return a row of EPA's water lab table (Priority_Water_Sample_Results_V2)."""
    return {
        "attributes": {
            "Location_ID": loc,
            "Activity": activity,
            "Sample_ID": sample,
            "Analyte": "Lead",
            "Result": v,
            "Qualifier": flag,
            "Units": "ug/L",
            "Matrix": "Water",
            "Pre_Post_Detonation": when,
            "Date": day,
        }
    }


# As EPA gives them (Dec. 2): positions to two decimal places, two locations at one point
WATER = [
    _water("143", 40.63, -92.52),
    _water("IA5640019", 40.83, -91.38, "PW", "Keokuk Municipal Water Works"),
    _water("206", 40.83, -91.38),  # the same point as IA5640019: one spot
    _water("MO9", 34.38, -74.99),  # in the Atlantic
]
WATER_LAB = [
    _water_lab("143", "W-1", "11/22/2026", "Pre", 1),
    _water_lab("143", "W-2", "11/25/2026", "Post", 1),
    _water_lab("IA5640019", "W-3", "11/26/2026", "Post", 2.54, ""),
    _water_lab("IA5640019", "W-4", "11/25/2026", "Post", 1.1, "", "Finished"),
    _water_lab("206", "W-5", "11/21/2026", "Pre", 1.62, ""),
    _water_lab("206", "W-6", "11/25/2026", "Post", 7.5, "UB"),  # flagged: not the highest
]


def test_water_sites_are_circles_one_per_spot_with_each_lab_result(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """EPA's water locations: one circle per spot, each sample's lab result listed."""
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=WATER_LAB)
    w = {s["id"]: s for s in out["sites"] if s["kind"] == "water"}
    spot = "recreational water (206), Keokuk Municipal Water Works (IA5640019)"
    assert sorted(w) == ["recreational water (143)", spot]  # none in the Atlantic
    assert "left out water location MO9" in capsys.readouterr().err
    r = w[spot]["readings"]["water"]
    assert r["unit"] == "µg/L"
    assert (r["posted"], r["before"], r["flagged"], r["pending"]) == (3, 1, 1, 0)
    assert r["flagNames"] == ["U", "UB", "UJ"]
    assert r["labMax"] == {"v": 2.54, "date": "2026-11-26"}  # the highest without a flag
    assert r["max"] is None  # water doesn't label the map
    assert r["samples"] == []
    assert [
        (x["id"], x["at"], x["date"], x["when"], x["flag"], x["activity"]) for x in r["lab"]
    ] == [
        ("W-5", "206", "2026-11-21", "pre", "", "raw"),
        ("W-6", "206", "2026-11-25", "post", "UB", "raw"),
        ("W-4", "IA5640019", "2026-11-25", "post", "", "finished"),
        ("W-3", "IA5640019", "2026-11-26", "post", "", "raw"),
    ]
    # the refresh counts every result above the 1 µg/L EPA gives U-flagged ones, flagged or
    # not. The label is the highest after the blast (W-6, 7.5, flagged UB), and a result from
    # before never hides it.
    assert (r["floor"], r["above"]) == (1, 4)
    assert r["aboveMax"] == {"v": 7.5, "date": "2026-11-25", "when": "post", "flag": "UB"}
    r = w["recreational water (143)"]["readings"]["water"]
    assert (r["above"], r["aboveMax"]) == (0, None)
    assert (r["posted"], r["before"], r["flagged"], r["labMax"]) == (1, 1, 2, None)
    assert out["kinds"]["water"]["shape"] == "circle"
    assert out["kinds"]["water"]["label"] == "Water sampling location"
    # the circle is water's alone: no instrument in another kind's details uses it
    circles = [k for k, i in out["instruments"].items() if i.get("shape") == "circle"]
    assert circles == ["water", "water_earlier"]
    # the details say what was tested for (EPA's release) and that no detection limit is given
    assert "total lead" in out["instruments"]["water"]["text"]
    assert "detection limit" in out["instruments"]["water"]["text"]
    assert "only the one continuous lead monitor and 2 water sampling spots have" in out["note"]


def test_a_water_site_is_labeled_by_its_highest_after_the_blast_else_before(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A result from after the blast is never hidden behind a higher one from before it."""
    lab = [
        _water_lab("143", "W-1", "11/22/2026", "Pre", 7.54, ""),
        _water_lab("143", "W-2", "11/26/2026", "Post", 1.02, ""),
        _water_lab("IA5640019", "W-3", "11/22/2026", "Pre", 1.62, ""),
        _water_lab("IA5640019", "W-4", "11/26/2026", "Post", 1, "U"),
    ]
    out = epa.summarize(SITES, READINGS, [], NOW, WATER[:2], water_lab=lab)
    w = {s["id"]: s["readings"]["water"] for s in out["sites"] if s["kind"] == "water"}
    assert w["recreational water (143)"]["aboveMax"]["v"] == 1.02  # after, though 7.54 before
    keokuk = w["Keokuk Municipal Water Works (IA5640019)"]
    assert keokuk["aboveMax"] == {"v": 1.62, "date": "2026-11-22", "when": "pre", "flag": ""}
    assert "U or UJ differ" not in capsys.readouterr().err
    lab.append(_water_lab("143", "W-5", "11/26/2026", "Post", 0.5, "UJ"))
    # the text and key say EPA gives every U or UJ result one value: stop if it doesn't
    with pytest.raises(ValueError, match=r"flagged U or UJ differ \(\[0.5, 1.0\]\)"):
        epa.summarize(SITES, READINGS, [], NOW, WATER[:2], water_lab=lab)


def test_earlier_water_results_at_a_spot_keep_those_for_locations_the_new_layers_lack() -> None:
    spot = [
        _earlier("SW-137", "2026-11-25 12:00", 40.7, -91.4, "NON DETECT"),
        _earlier("SW-78", "2026-11-25 12:30", 40.7, -91.4, "NON DETECT"),
    ]
    [e] = epa.earlier_water_sites(spot, {"137"})
    assert e["id"] == "SW-78"
    assert not epa.earlier_water_sites(spot, {"137", "78"})


def test_the_water_description_says_unflagged_only_when_some_are() -> None:
    lab = [_water_lab("143", "W-1", "11/26/2026", "Post", 1, "U")]
    out = epa.summarize(SITES, READINGS, [], NOW, WATER[:2], water_lab=lab)
    text = out["instruments"]["water"]["text"]
    assert "It flags its results U." in text
    assert "without a flag" not in text


def test_water_results_the_map_cant_show_stop_the_refresh() -> None:
    def summarize(water: list[dict], lab: list[dict]) -> None:
        epa.summarize(SITES, READINGS, [], NOW, water, water_lab=lab)

    row = WATER_LAB[0]["attributes"]
    for change, match in (
        ({"Qualifier": "J"}, "unknown flag"),
        ({"Units": "mg/L"}, "units"),
        ({"Analyte": "Copper"}, "analyte"),
        ({"Matrix": "Sediment"}, "matrix"),
        ({"Activity": "Tap"}, "unknown Activity"),
        ({"Result": None}, "not a number"),
        ({"Result": float("nan")}, "not a number"),
        ({"Pre_Post_Detonation": "Post"}, "labeled Post"),  # dated Nov. 22
    ):
        with pytest.raises(ValueError, match=match):
            summarize(WATER, [{"attributes": row | change}])
    with pytest.raises(ValueError, match="unknown LocationType"):
        summarize([_water("1", 40.7, -91.4, "XX")], [])
    with pytest.raises(ValueError, match="repeat IDs"):
        summarize([_water("1", 40.7, -91.4), _water("1", 40.6, -91.4)], [])


def test_water_results_for_a_location_epa_doesnt_list_are_left_off_and_counted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """EPA's Dec. 5 table has results for location 47, which its locations layer lacks."""
    lab = [
        *WATER_LAB,
        _water_lab("47", "W-7", "11/22/2026", "Pre", 7.54, ""),
        _water_lab("47", "W-8", "11/25/2026", "Post", 1),
    ]
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=lab)
    assert "left out water lab result W-7: location 47 isn't on EPA's list" in (
        capsys.readouterr().err
    )
    placed = {
        x["id"] for s in out["sites"] if s["kind"] == "water" for x in s["readings"]["water"]["lab"]
    }
    assert not placed & {"W-7", "W-8"}
    assert (
        "EPA's table also has 2 results for location 47, which its list of locations doesn't "
        "place, so they are not on this map; 1 is above 1 µg/L, the highest 7.54 µg/L, from "
        "before the blast." in out["instruments"]["water"]["text"]
    )
    # only results above the U/UJ value count as a highest. An unplaced row's own U value
    # doesn't stop the refresh, as the map never shows it.
    flagged = [*WATER_LAB, _water_lab("47", "W-9", "11/25/2026", "Post", 0.5, "U")]
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=flagged)
    text = out["instruments"]["water"]["text"]
    assert "1 result for location 47, which its list of locations doesn't place, so it is" in text
    assert "not on this map." in text
    assert "the highest 0.5" not in text
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=WATER_LAB)
    assert "doesn't place" not in out["instruments"]["water"]["text"]


def test_many_unplaced_water_results_are_counted_not_named(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """EPA's December table has results for 100 locations that its locations layer lacks."""
    lab = [
        *WATER_LAB,
        *(_water_lab(f"9{k}", f"W-9{k}", "11/25/2026", "Post", 2 + k, "") for k in range(6)),
    ]
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=lab)
    err = capsys.readouterr().err
    assert "left out 6 water lab results: their 6 locations aren't on EPA's list" in err
    assert "W-90" not in err
    text = out["instruments"]["water"]["text"]
    assert "6 results for 6 other locations, which its list of locations doesn't place" in text
    assert "the highest 7 µg/L, from after the blast." in text
    # "the highest" is the highest of all of them, also when it is from before the blast
    lab.append(_water_lab("47", "W-47", "11/22/2026", "Pre", 7.54, ""))
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=lab)
    text = out["instruments"]["water"]["text"]
    assert "the highest 7.54 µg/L, from before the blast." in text
    # but it doesn't hide the ones from after it
    assert "Of these, 6 are from after the blast, the highest 7 µg/L." in text


def test_the_saved_file_passes_the_maps_checks_with_water_results(tmp_path: Path) -> None:
    """The page's own checks (puff_dispersal) accept the water results."""
    data = epa.summarize(SITES, READINGS, SOIL, NOW, WATER, water_lab=WATER_LAB)
    path = tmp_path / "sites.json"
    path.write_text(epa.dumps(data), encoding="utf-8")
    ns = argparse.Namespace(reference_sites=str(path))
    assert puff._reference_sites(ns) is not None


def _earlier(sample: str, when: str | None, lat: float, lon: float, result: str) -> dict:
    """Return a record of EPA's earlier water layer (IAAAP_Water_Sampling_Locations)."""
    return {
        "attributes": {
            "External_Sample_Number": sample,
            "Latitude": lat,
            "Longitude": lon,
            "Date_Collected": _ms(when) if when else None,
            "Results_Text": result,
            "Result_Units": "ug/L" if when else None,
        },
        "geometry": {"x": lon, "y": lat},
    }


# The layer's times are Iowa clock times (CST) that EPA stores as UTC (epa.WATER_CLOCK). So
# these records give them as EPA stores them: "12:00" is noon CST, 18:00Z, after the 9 a.m.
# blast.
EARLIER = [
    _earlier("SW-72-", "2026-11-25 12:00", 39.51, -91.84, "NON DETECT"),  # not in the new layers
    _earlier("SW-72-FD", "2026-11-25 12:30", 39.51, -91.84, "NON DETECT"),  # same spot
    _earlier("SW-143-", "2026-11-25 13:00", 40.70, -92.40, "NON DETECT"),  # location 143: new
    _earlier("", None, 40.80, -91.20, "Pending Sampling on 11/28/26"),  # no result: left out
    _earlier("SW-99-", "2026-11-25 14:00", 34.3798, -74.9871, "NON DETECT"),  # in the Atlantic
]


def test_earlier_water_results_stay_where_the_new_layers_have_no_location(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """EPA's earlier water results stay, as their own kind, at spots EPA's map dropped."""
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=WATER_LAB, water_earlier=EARLIER)
    [e] = [s for s in out["sites"] if s["kind"] == "water_earlier"]
    assert e["id"] == "SW-72, SW-72-FD"
    assert e["instruments"] == ["water_earlier"]
    r = e["readings"]["water_earlier"]
    counts = (r["unit"], r["posted"], r["before"], r["nondetect"], r["pending"])
    assert counts == ("µg/L", 2, 0, 2, 0)
    assert [(x["id"], x["t"], x["result"]) for x in r["samples"]] == [
        ("SW-72", "2026-11-25T18:00Z", "NON DETECT"),  # CST clock time, read as such
        ("SW-72-FD", "2026-11-25T18:30Z", "NON DETECT"),
    ]
    assert "earlier water results before the blast" not in capsys.readouterr().err
    kind, inst = out["kinds"]["water_earlier"], out["instruments"]["water_earlier"]
    assert kind["label"] == "Water sampling location, EPA's earlier results"
    assert kind["fill"]["color"] != out["kinds"]["water"]["fill"]["color"]
    assert "not shown on EPA's map since Dec. 2" in kind["note"]
    assert "EPA's earlier water layer, which its map showed until Dec. 2" in inst["text"]
    assert "EPA hasn't said why" in inst["text"]
    assert "detection limit" in inst["text"]
    assert "each is \u201cNON DETECT\u201d" in inst["text"]
    assert (
        "This map also keeps EPA's earlier results at 1 water sampling spot that EPA's map no "
        "longer shows." in out["note"]
    )
    # without the earlier layer, nothing about it
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=WATER_LAB)
    assert not any(s["kind"] == "water_earlier" for s in out["sites"])
    assert "earlier results" not in out["note"]


def test_earlier_water_results_are_kept_as_saved_once_epa_makes_the_layer_private(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Since Dec. 5 EPA's earlier water layer asks for a login: keep the spots as saved."""
    before = epa.summarize(
        SITES, READINGS, [], NOW, WATER, water_lab=WATER_LAB, water_earlier=EARLIER
    )
    path = tmp_path / "sites.json"
    path.write_text(epa.dumps(before), encoding="utf-8")
    saved = epa.saved_earlier_sites(path, {"143"})
    assert [s["id"] for s in saved] == ["SW-72, SW-72-FD"]
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=WATER_LAB, earlier_saved=saved)
    [e] = [s for s in out["sites"] if s["kind"] == "water_earlier"]
    assert e == saved[0]
    text = out["instruments"]["water_earlier"]["text"]
    assert "EPA has since made that layer private (by Dec. 6)" in text
    assert "as this site saved them on Dec. 4" in text
    assert "each is \u201cNON DETECT\u201d" in text
    assert (
        "EPA has since made that layer private"
        not in before["instruments"]["water_earlier"]["text"]
    )
    # the refresh leaves out a saved spot whose location EPA now lists, and warns
    assert not epa.saved_earlier_sites(path, {"72"})
    assert "left out saved earlier water spot SW-72, SW-72-FD" in capsys.readouterr().err
    assert epa.saved_earlier_sites(tmp_path / "missing.json", set()) == []


def test_the_earlier_layer_is_called_private_only_when_epa_says_so(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty earlier layer is private only if EPA answers "Token Required"."""
    saved = [{"id": "SW-72", "kind": "water_earlier"}]
    assert epa.keep_earlier(saved, private=True) == saved
    assert "earlier water layer is private: kept 1 saved spots" in capsys.readouterr().err
    with pytest.raises(SystemExit, match="came back empty but isn't private"):
        epa.keep_earlier(saved, private=False)  # gone or renamed: not "private"
    with pytest.raises(SystemExit, match="no saved spots were found"):
        epa.keep_earlier([], private=True)

    for body, private in (
        (b'{"error": {"code": 499, "message": "Token Required"}}', True),
        (b'{"error": {"code": 400, "message": "Invalid URL"}}', False),
        (b'{"count": 0}', False),
    ):
        monkeypatch.setattr(epa.urllib.request, "urlopen", lambda *_a, b=body, **_k: io.BytesIO(b))
        assert epa.layer_private("https://example.test/query") is private

    def offline(*_a: object, **_k: object) -> None:
        raise OSError("offline")

    monkeypatch.setattr(epa.urllib.request, "urlopen", offline)
    assert epa.layer_private("https://example.test/query") is False


def test_earlier_water_results_the_map_cant_show_stop_the_refresh(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(ValueError, match="unknown water result"):
        epa.earlier_water_sites([_earlier("SW-1-", "2026-11-25 16:00", 40.7, -91.4, "lab")], set())
    with pytest.raises(ValueError, match="no time"):
        epa.earlier_water_sites([_earlier("SW-1-", None, 40.7, -91.4, "NON DETECT")], set())
    for text in ("nan", "inf"):
        with pytest.raises(ValueError, match="unknown water result"):
            epa.water_result(text)
    # 8 a.m. CST comes before the blast, which EPA says none of these do: the refresh warns
    epa.earlier_water_sites([_earlier("SW-1-", "2026-11-25 08:00", 40.7, -91.4, "ND")], set())
    assert "earlier water results before the blast, check WATER_CLOCK: SW-1" in (
        capsys.readouterr().err
    )
    assert epa.earlier_location("SW-146-FD") == "146"
    assert epa.earlier_location("") == ""


def test_the_saved_file_passes_the_maps_checks_with_earlier_water_results(
    tmp_path: Path,
) -> None:
    data = epa.summarize(
        SITES, READINGS, SOIL, NOW, WATER, water_lab=WATER_LAB, water_earlier=EARLIER
    )
    path = tmp_path / "sites.json"
    path.write_text(epa.dumps(data), encoding="utf-8")
    ns = argparse.Namespace(reference_sites=str(path))
    out = puff._reference_sites(ns)
    assert out is not None
    assert out["kinds"]["water_earlier"]["note"] == data["kinds"]["water_earlier"]["note"]


def test_soil_says_before_the_blast_until_a_later_sample() -> None:
    out = epa.summarize(SITES, READINGS, SOIL, NOW)
    assert out["kinds"]["soil"]["label"] == "Soil sampling location (before the blast)"
    assert "taken after it" in out["instruments"]["soil"]["text"]
    assert epa.KINDS["soil"]["label"] == "Soil sampling location"  # the module's own untouched
    later = [*SOIL, {**SOIL[0], "attributes": {"Sample_Start_Date_Time": _ms("2026-11-26 10:00")}}]
    out = epa.summarize(SITES, READINGS, later, NOW)
    assert out["kinds"]["soil"]["label"] == "Soil sampling location"


def test_new_epa_layers_are_reported() -> None:
    """EPA adds layers without notice: the refresh names any IAAAP service it doesn't know."""
    base = "https://services.arcgis.com/x/arcgis/rest/services"
    items = [
        {"type": "Feature Service", "url": f"{base}/{name}/FeatureServer"}
        for name in [*sorted(epa.READ), *sorted(epa.SKIPPED), "IAAAP_Dust_Results"]
    ] + [{"type": "Web Map", "url": None}]
    assert epa.unread_layers(items) == ["IAAAP_Dust_Results"]


def test_an_empty_layer_stops_the_refresh_instead_of_emptying_the_map() -> None:
    """A renamed or removed layer reads as no records: that must not save an empty map."""
    epa.require_records({"water locations": WATER, "soil sampling": SOIL})
    with pytest.raises(SystemExit, match="water locations layer came back empty"):
        epa.require_records({"water locations": [], "soil sampling": SOIL})


def test_the_layer_check_only_warns(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A failure to list EPA's layers is a warning; the refresh itself goes on."""

    def offline(*_a: object, **_k: object) -> None:
        raise OSError("offline")

    monkeypatch.setattr(epa.urllib.request, "urlopen", offline)
    epa.check_layers_safely()  # no exception
    assert "warning: couldn't check EPA's list of layers" in capsys.readouterr().err


def test_the_water_description_and_note_follow_the_data() -> None:
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, water_lab=WATER_LAB)
    text = out["instruments"]["water"]["text"]
    assert "micrograms per liter (µg/L)" in text
    assert "\u201craw\u201d or \u201cfinished\u201d" in text
    assert "flags some results U or UB and leaves others without a flag" in text  # as posted
    assert "up to about half a mile from where the water was taken" in text  # two decimals
    # the text gives the line above which it counts results, how many are above it, and what
    # EPA says, attributed
    assert "flags U or UJ as 1 µg/L. 4 results are above that, at 1 location;" in text
    assert "only four samples from three locations in its data set then had detectable lead" in text
    assert "it hasn't said which samples it counted (EPA, Dec. 3)" in text
    # EPA's Dec. 5 release: its words, attributed
    assert "On Dec. 5 it added results from 17 public water systems and 13 recreational" in text
    assert "says the blast did not raise lead in water (EPA, Dec. 5)" in text
    assert "safe" not in text.lower()
    exact = [_water("143", 40.6312, -92.5201)]
    text = epa.summarize(SITES, READINGS, [], NOW, exact, water_lab=WATER_LAB[:2])
    text = text["instruments"]["water"]["text"]
    assert "half a mile" not in text
    assert "It flags its results U." in text  # EPA flags every result there
    # with nothing posted anywhere, the note says so plainly
    assert epa.posted_text([], []) == "None of the sites on EPA's map have posted results."
    note = epa.summarize(SITES, [], [], NOW)["note"]
    assert "None of the sites on EPA's map have posted results." in note


def _cassette(name: str, lat: float, lon: float, result: str = "NON DETECT") -> dict:
    """Return a record of EPA's air cassette layer (Air_Cassette_Sample_Results)."""
    return {
        "attributes": {
            "Sample_Location": name,
            "During_Event_Sample_Result": result,
            "Lat": lat,
            "Long": lon,
        },
        "geometry": {"x": lon, "y": lat},
    }


# AS-1 at its station (AS-01, the lead monitor); AS-2 about 0.4 mi north of AS-02, as EPA
# put AS-5 and AS-8 on Nov. 29
CASSETTES = [_cassette("AS-1", 40.70001, -91.3), _cassette("AS-2", 40.606, -91.3)]


def test_air_cassette_results_go_to_the_nearest_air_site_one_per_location() -> None:
    """The refresh puts EPA's air cassette results at their air sites, matched by coordinates."""
    out = epa.summarize(SITES, READINGS, [], NOW, WATER, CASSETTES, water_lab=WATER_LAB)
    by_id = {s["id"]: s for s in out["sites"] if s["kind"] in {"lead", "filter"}}
    assert sum(s["kind"] in {"lead", "filter", "realtime"} for s in out["sites"]) == 2  # none added
    r = by_id["AS02"]["readings"]["cassette"]
    assert (r["posted"], r["during"], r["before"], r["nondetect"], r["pending"]) == (1, 1, 0, 1, 0)
    assert r["max"] is None  # "NON DETECT" is not a number, and not 0
    assert r["zero"] == 0
    [x] = r["samples"]
    assert (x["id"], x["t"], x["result"], x["status"]) == ("AS-2", None, "NON DETECT", "nd")
    assert x["when"] == epa.CASSETTE_WHEN  # EPA gives no time; its field says "during event"
    assert x["note"] == "EPA\u2019s map puts this result 0.4 mi from the site"
    # at the lead monitor, beside its Xact results; within a few meters, no note
    [x] = by_id["AS01"]["readings"]["cassette"]["samples"]
    assert x["id"] == "AS-1"
    assert "note" not in x
    assert by_id["AS01"]["readings"]["xact"]["posted"] == 4
    assert by_id["AS01"]["readings"]["summa"] is None
    # the note counts the air sites with results; the details say what EPA has and hasn't said
    assert (
        "only the one continuous lead monitor, the air cassettes at 2 air sites and 2 water "
        "sampling spots have posted results" in out["note"]
    )
    text = out["instruments"]["cassette"]["text"]
    assert "61 air cassette samples from 39 locations" in text
    assert "before, during and up to eight hours after the detonation" in text
    assert "hasn't published the sampling method, filter type, air flow rate" in text
    assert "detection limit" in text
    assert "(EPA, Nov. 29)" in text


def test_air_cassette_results_are_matched_by_place_not_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A result named for one station but at another goes where it is; the refresh reports it."""
    out = epa.summarize(SITES, READINGS, [], NOW, None, [_cassette("AS-7", 40.6, -91.3)])
    as02 = next(s for s in out["sites"] if s.get("id") == "AS02")
    assert as02["readings"]["cassette"]["samples"][0]["id"] == "AS-7"
    assert "air cassette result AS-7 is nearest air site AS02 (0 m)" in capsys.readouterr().err
    epa.summarize(SITES, READINGS, [], NOW, None, [_cassette("AS-02", 40.6, -91.3)])
    assert "air cassette" not in capsys.readouterr().err  # AS-02, AS02 and AS-2 are one


def test_air_cassette_results_the_map_cant_place_or_show_stop_the_refresh() -> None:
    with pytest.raises(ValueError, match="m from the nearest air site"):
        epa.summarize(SITES, READINGS, [], NOW, None, [_cassette("AS-50", 40.9, -91.3)])
    with pytest.raises(ValueError, match="unknown air cassette result"):
        epa.summarize(SITES, READINGS, [], NOW, None, [_cassette("AS-1", 40.7, -91.3, "0.02")])
    with pytest.raises(ValueError, match="doesn't list a cassette"):
        epa.summarize([_site("AS-01", "Dust Trak")], [], [], NOW, None, CASSETTES[:1])


def test_the_note_gives_epas_totals_and_how_it_gives_results_for_homes() -> None:
    """EPA's own totals (its Dec. 2 release), and what its Dec. 23 release gives by area."""
    note = epa.summarize(SITES, READINGS, [], NOW)["note"]
    assert "over 3,300 samples" in note
    assert "1,634 before the detonation and 1,743 after it, as of 5:30 p.m. Dec. 1" in note
    assert "(EPA, Dec. 2)" in note
    assert "it gives results for homes as counts by area, not by home (EPA, Dec. 23)" in note
    assert note.endswith("Measurements, not model estimates.")


def test_the_saved_file_passes_the_maps_checks_with_air_cassette_results(
    tmp_path: Path,
) -> None:
    """The page's own checks accept results without a time only with what stands for one."""
    data = epa.summarize(SITES, READINGS, SOIL, NOW, WATER, CASSETTES, water_lab=WATER_LAB)
    path = tmp_path / "sites.json"
    path.write_text(epa.dumps(data), encoding="utf-8")
    ns = argparse.Namespace(reference_sites=str(path))
    assert puff._reference_sites(ns) is not None
    s = next(x for x in data["sites"] if x.get("id") == "AS02")
    del s["readings"]["cassette"]["samples"][0]["when"]  # a result with no time and no label
    path.write_text(epa.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit, match="results summary"):
        puff._reference_sites(ns)


def test_the_air_cassette_layer_is_read() -> None:
    assert "Air_Cassette_Sample_Results" in epa.READ
    epa.require_records({"air cassette results": CASSETTES})
    with pytest.raises(SystemExit, match="air cassette results layer came back empty"):
        epa.require_records({"air cassette results": []})


def _soil_result(name: str, lat: float, lon: float, flag: str = "Yes") -> dict:
    """Return a record of EPA's soil results layer (Non_Structures_Soils_Locations_v3)."""
    available = "No" if flag == "Pending" else "Yes"
    return {
        "attributes": {
            "Location_ID": name,
            "Latitude": lat,
            "Longitude": lon,
            "Result_Available": available,
            "Below_Background": flag,
        },
        "geometry": {"x": lon, "y": lat},
    }


# two results at the soil spot (40.8, -91.2), one 5 m off and pending; one about 11 km away
SOIL_RESULTS = [
    _soil_result("SS-01-A", 40.8, -91.2),
    _soil_result("SS-D-1-T5", 40.80004, -91.2, "Pending"),
    _soil_result("SS-D-1-03", 40.9, -91.2),
]


def test_soil_results_go_to_the_nearest_soil_spot_or_their_own() -> None:
    """EPA's soil results: at the spot within 50 m, by coordinates; else a spot of their own."""
    out = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, SOIL_RESULTS)
    soil = {s.get("id"): s for s in out["sites"] if s["kind"] == "soil"}
    assert sorted(soil) == ["SS-01-A, SS-D-1-T5", "SS-D-1-03"]
    here = soil["SS-01-A, SS-D-1-T5"]
    assert here["starts"] == ["2026-11-23T10:00Z", "2026-11-23T12:30Z"]  # the spot's own times
    r = here["readings"]["soil"]
    assert (r["untimed"], r["background"], r["pending"]) == (1, 1, 1)
    assert (r["posted"], r["before"], r["zero"]) == (0, 0, 0)  # not counted as since the blast
    assert r["max"] is None
    assert [(x["id"], x["t"], x["when"], x["result"], x["status"]) for x in r["samples"]] == [
        ("SS-01-A", None, "no time given", "Within or below background", "background"),
        ("SS-D-1-T5", None, "no time given", "Pending", "pending"),
    ]
    alone = soil["SS-D-1-03"]
    assert "start" not in alone
    assert alone["readings"]["soil"]["samples"][0]["id"] == "SS-D-1-03"
    # the soil sites without results stay as they were, and the module's own list stays untouched
    assert epa.sample_spots(SOIL, "soil")[0]["readings"] == {"soil": None}


def test_soil_results_change_what_the_soil_details_say() -> None:
    """With results, the label drops "before the blast" and the text says what EPA hasn't."""
    out = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, SOIL_RESULTS)
    assert out["kinds"]["soil"]["label"] == "Soil sampling location"
    text = out["instruments"]["soil"]["text"]
    assert "Every start time EPA lists for its soil sampling is before the blast." in text
    assert "“within or below background” or pending" in text
    # what EPA's Nov. 30 release says of them, and what it and the map still leave out
    assert "114 samples taken before and after the blast at 57 locations" in text
    assert "four more locations have results from before the blast" in text
    assert "8.4 to 38.2 mg/kg, from the U.S. Geological Survey" in text
    assert "hasn't published the amounts of lead, the method or a detection limit" in text
    assert "doesn't say which results are from samples taken after the blast" in text
    assert "doesn't say whether these samples were taken before or after" not in text
    assert "hasn't posted locations or results" not in text
    assert "lab's lead result" not in text  # the refresh read no table of lab results
    assert "2 soil sampling spots have posted results" in out["note"]


def _soil_lab(loc: str, sample: str, result: float, flag: str, when: str, date: str) -> dict:
    """Return a row of EPA's table of lab results for soil (Non_Structures_Soils_Table_v4)."""
    return {
        "attributes": {
            "Location_ID": loc,
            "Sample_ID": sample,
            "Analyte": "Lead",
            "Result": result,
            "Qualifier": flag,
            "Units": "mg/kg",
            "Matrix": "Soil",
            "Pre_Post_Detonation": when,
            "Latitude": 40.8,
            "Longitude": -91.2,
            "Date": date,
        }
    }


# at SS-01-A: one before the blast, two after (one flagged U); at SS-D-1-03: one before
SOIL_LAB = [
    _soil_lab("SS-01-A", "L-02", 9.5, "D", "Post", "11/25/2026"),
    _soil_lab("SS-01-A", "L-01", 8.25, "D", "Pre", "11/23/2026"),
    _soil_lab("SS-01-A", "L-03", 4.9, "U", "Post", "11/26/2026"),
    _soil_lab("SS-D-1-03", "L-04", 5.1, "UJ", "Pre", "11/22/2026"),
]


def test_soil_lab_results_are_listed_at_their_locations_spot() -> None:
    """EPA's lab results for soil: by location ID, oldest first, counted before and after."""
    out = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, SOIL_RESULTS, SOIL_LAB)
    soil = {s.get("id"): s["readings"]["soil"] for s in out["sites"] if s["kind"] == "soil"}
    r = soil["SS-01-A, SS-D-1-T5"]
    assert [(x["id"], x["at"], x["date"], x["when"], x["v"], x["flag"]) for x in r["lab"]] == [
        ("L-01", "SS-01-A", "2026-11-23", "pre", 8.25, "D"),
        ("L-02", "SS-01-A", "2026-11-25", "post", 9.5, "D"),
        ("L-03", "SS-01-A", "2026-11-26", "post", 4.9, "U"),
    ]
    # the two that EPA labels post-detonation count as since the blast, so the map fills the site
    assert (r["posted"], r["before"], r["flagged"], r["unit"]) == (2, 1, 1, "mg/kg")
    assert r["labMax"] == {"v": 9.5, "date": "2026-11-25"}  # the flagged one is not a highest
    assert r["max"] is None  # the map labels sites by it, in the air monitors' unit
    # EPA's own verdict for the location stays as it was
    assert (r["untimed"], r["background"], r["pending"]) == (1, 1, 1)
    assert [x["id"] for x in r["samples"]] == ["SS-01-A", "SS-D-1-T5"]
    alone = soil["SS-D-1-03"]
    assert (alone["posted"], alone["before"], alone["flagged"]) == (0, 1, 1)
    assert alone["labMax"] is None
    # without the table the summary is as before
    plain = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, SOIL_RESULTS)
    assert all("lab" not in s["readings"]["soil"] for s in plain["sites"] if s["kind"] == "soil")


def test_soil_lab_results_change_what_the_soil_details_say() -> None:
    """With the table, the text says what it holds, what EPA says of it and what is missing."""
    out = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, SOIL_RESULTS, SOIL_LAB)
    text = out["instruments"]["soil"]["text"]
    assert "“within or below background” or pending" in text
    assert "8.4 to 38.2 mg/kg, from the U.S. Geological Survey" in text
    assert "lab's lead result for each sample, in milligrams per kilogram (mg/kg)" in text
    assert "The dates have no times." in text
    assert "flags each result D, U or UJ and its map doesn't say what the flags mean" in text
    assert "no lead was found at or above the lab's reporting limit" in text
    assert "(EPA, Dec. 2)" in text
    assert "It hasn't published the method." in text
    assert "would add less than 0.1 mg/kg to soil" in text
    assert "hasn't published the amounts of lead" not in text
    assert "safe" not in text.lower()


def test_a_soil_lab_row_the_wording_was_not_written_for_stops_the_refresh() -> None:
    """Another analyte, unit, flag or label, a missing number, or a date that disagrees."""
    good = SOIL_LAB[0]["attributes"]
    for change, match in (
        ({"Analyte": "Arsenic"}, "analyte"),
        ({"Units": "ug/kg"}, "units"),
        ({"Qualifier": "J"}, "unknown flag"),
        ({"Pre_Post_Detonation": "During"}, "Pre_Post_Detonation"),
        ({"Result": None}, "not a number"),
        ({"Date": "Nov. 25"}, "date"),
        ({"Date": "11/23/2026"}, "labeled Post"),
        ({"Location_ID": ""}, "no location ID"),
        ({"Location_ID": "SS-99"}, "has no soil spot"),
    ):
        rows = [{"attributes": {**good, **change}}]
        with pytest.raises(ValueError, match=match):
            epa.summarize(SITES, READINGS, SOIL, NOW, None, None, SOIL_RESULTS, rows)
    # labeled "Pre" on the day of the blast: it can be from before 9 a.m., so it stays as posted
    _, x = epa.soil_lab_sample({**good, "Date": "11/25/2026", "Pre_Post_Detonation": "Pre"})
    assert (x["date"], x["when"]) == ("2026-11-25", "pre")
    with pytest.raises(ValueError, match="labeled Pre"):
        epa.soil_lab_sample({**good, "Date": "11/26/2026", "Pre_Post_Detonation": "Pre"})
    assert "Non_Structures_Soils_Table_v4" in epa.READ
    with pytest.raises(SystemExit, match="soil lab results layer came back empty"):
        epa.require_records({"soil lab results": []})
    # without results, as before
    assert epa.summarize(SITES, READINGS, SOIL, NOW)["kinds"]["soil"]["label"].endswith(
        "(before the blast)"
    )


def test_soil_results_the_map_cant_show_stop_the_refresh() -> None:
    """A result above background ("No"), or one that contradicts itself, is read first."""
    for flag in ("No", "Above"):
        with pytest.raises(ValueError, match="unknown soil result"):
            epa.summarize(
                SITES, READINGS, SOIL, NOW, None, None, [_soil_result("S", 40.8, -91.2, flag)]
            )
    odd = _soil_result("S", 40.8, -91.2)
    odd["attributes"]["Result_Available"] = "No"
    with pytest.raises(ValueError, match="disagree"):
        epa.summarize(SITES, READINGS, SOIL, NOW, None, None, [odd])


def test_the_saved_file_passes_the_maps_checks_with_soil_results(tmp_path: Path) -> None:
    data = epa.summarize(
        SITES, READINGS, SOIL, NOW, WATER, CASSETTES, SOIL_RESULTS, water_lab=WATER_LAB
    )
    path = tmp_path / "sites.json"
    path.write_text(epa.dumps(data), encoding="utf-8")
    ns = argparse.Namespace(reference_sites=str(path))
    assert puff._reference_sites(ns) is not None
    s = next(x for x in data["sites"] if x.get("id") == "SS-D-1-03")
    s["readings"]["soil"]["samples"][0]["status"] = "below"  # a status the page doesn't know
    path.write_text(epa.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit, match="results summary"):
        puff._reference_sites(ns)


def test_the_soil_results_layer_is_read() -> None:
    assert "Non_Structures_Soils_Locations_v3" in epa.READ
    with pytest.raises(SystemExit, match="soil results layer came back empty"):
        epa.require_records({"soil results": []})


def test_soil_results_away_from_listed_spots_share_a_spot_within_50_m() -> None:
    """Two results a few meters apart, far from any listed spot, are one place on the map."""
    near = [_soil_result("SS-X-03", 40.9, -91.2), _soil_result("SS-X-T5", 40.90002, -91.2)]
    out = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, near)
    soil = [s for s in out["sites"] if s["kind"] == "soil" and s["readings"].get("soil")]
    assert [s["id"] for s in soil] == ["SS-X-03, SS-X-T5"]
    assert soil[0]["readings"]["soil"]["untimed"] == 2


def test_soil_locations_that_only_have_results_available() -> None:
    """EPA's December layer says only that results are available: the lab's results say more."""
    results = [_soil_result("SS-01-A", 40.8, -91.2), _soil_result("SS-D-1-03", 40.9, -91.2)]
    for ft in results:
        ft["attributes"]["Below_Background"] = None
    out = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, results, SOIL_LAB)
    soil = {s.get("id"): s["readings"]["soil"] for s in out["sites"] if s["kind"] == "soil"}
    r = soil["SS-01-A"]
    assert (r["untimed"], r["available"], r["background"], r["pending"]) == (1, 1, 0, 0)
    assert (r["posted"], r["before"]) == (2, 1)
    text = out["instruments"]["soil"]["text"]
    assert "It now gives the lab's results instead." in text
    assert "8.4 to 38.2 mg/kg, from the U.S. Geological Survey" in text
    assert "safe" not in text.lower()
    # a location that still waits for its result is pending, and doesn't stop the refresh
    results[1]["attributes"]["Result_Available"] = "No"
    out = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, results, SOIL_LAB)
    soil = {s.get("id"): s["readings"]["soil"] for s in out["sites"] if s["kind"] == "soil"}
    assert (soil["SS-D-1-03"]["pending"], soil["SS-D-1-03"]["available"]) == (1, 0)
    results[0]["attributes"]["Result_Available"] = None  # says nothing at all
    with pytest.raises(ValueError, match="unknown soil result"):
        epa.summarize(SITES, READINGS, SOIL, NOW, None, None, results, SOIL_LAB)


def test_soil_start_times_are_kept_as_saved_once_epa_makes_the_layer_private(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The spots keep their places and start times, and take the results EPA posts now."""
    before = epa.summarize(SITES, READINGS, SOIL, NOW, None, None, SOIL_RESULTS, SOIL_LAB)
    path = tmp_path / "sites.json"
    path.write_text(epa.dumps(before), encoding="utf-8")
    saved = epa.saved_soil_spots(path)
    assert saved == epa.sample_spots(SOIL, "soil")  # no results, and no spot without a time
    out = epa.summarize(
        SITES, READINGS, [], NOW, None, None, SOIL_RESULTS, SOIL_LAB, soil_saved=saved
    )
    assert out["sites"] == before["sites"]
    text = out["instruments"]["soil"]["text"]
    assert "the start times are the ones this site saved on Dec. 6" in text
    assert "saved on Dec. 6" not in before["instruments"]["soil"]["text"]
    assert epa.keep_earlier(saved, private=True, layer=epa.SOIL_STARTS, what="soil start times")
    assert "EPA's soil start times layer is private: kept" in capsys.readouterr().err
    with pytest.raises(SystemExit, match="IAAAP_Soil_Sampling_Location layer came back empty"):
        epa.keep_earlier(saved, private=False, layer=epa.SOIL_STARTS)
    assert epa.saved_soil_spots(tmp_path / "missing.json") == []


def test_the_viewer_must_still_have_the_lead_layer_that_the_links_filter() -> None:
    """The links name EPA's map app, its data source and a layer: each is checked."""
    viewer = {"widgets": {"w": {"config": {"url": epa.VIEWER_MAP}}}}
    app = {
        "dataSources": {"dataSource_8": {"itemId": epa.WEB_MAP}},
        "widgets": {"m": {"useDataSources": [{"dataSourceId": "dataSource_8"}]}, "t": {}},
    }
    url = "https://services.arcgis.com/x/arcgis/rest/services/{}/FeatureServer/0"
    layer = {"id": epa.XACT_LAYER, "url": url.format(epa.XACT_SERVICE)}
    web_map = {"operationalLayers": [layer]}
    assert epa.viewer_problem(viewer, app, web_map) == ""
    assert "no longer shows the app" in epa.viewer_problem({"widgets": {}}, app, web_map)
    for bad_app, bad_map in (
        ({**app, "dataSources": {}}, web_map),
        ({**app, "dataSources": {"dataSource_8": {"itemId": "another"}}}, web_map),
        ({**app, "widgets": {}}, web_map),
        (app, {"operationalLayers": []}),
        (app, {"operationalLayers": [{**layer, "url": url.format("Water_Sampling_Locations")}]}),
    ):
        assert "no longer uses" in epa.viewer_problem(viewer, bad_app, bad_map)


def _outline(quad: str) -> dict:
    """Return one of EPA's residential sampling areas (IA_AAP_Res_Quad, layer 1)."""
    ring = [[-91.3, 40.8], [-91.2, 40.8], [-91.2, 40.7], [-91.3, 40.8]]
    return {"attributes": {"Quad": quad}, "geometry": {"rings": [ring]}}


def _residential(quad: str, matrix: str, sub: str, pre: str | None, post: str | None) -> dict:
    """Return a row of EPA's residential table: "detected/tested" for each phase, or None."""
    a: dict[str, object] = {"Location": quad, "Matrix": matrix, "Sub_Location": sub}
    for phase, text in (("pre", pre), ("post", post), ("total", "4/9")):
        detect, tested = text.split("/") if text else (None, None)
        for what in ("locations", "samples"):
            # EPA gives the totals as numbers and the phases as text
            total = phase == "total"
            a[f"{phase}_total_{what}"] = int(tested or 0) if total else tested
            a[f"{phase}_detect_{what}"] = int(detect or 0) if total else detect
            a[f"{phase}_exc_{what}"] = 0 if total else (None if text is None else "0")
    return {"attributes": a}


RESIDENTIAL = [
    _residential("SW_R5", "Soil", "Soil", "3/9", "4/8"),
    _residential("SW_R5", "Dust Wipe", "Interior", "1/9", None),
]


def test_residential_areas_give_epas_counts_as_posted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The counts are numbers, a phase without samples stays empty, and the PDF's amounts join."""
    amount = {"average": 2, "min": 0.25, "max": 9.5}
    row = {"area": "SW_R5", "matrix": "Dust Wipe", "sub": "Interior", "unit": "ug/ft2"}
    outlines = [_outline("NE"), _outline("SW_R5")]
    counts = [
        {"area": a["id"], **{k: r[k] for k in ("sample", "pre", "post", "total")}}
        for a in epa.area_sites(outlines, RESIDENTIAL)
        for r in a["rows"]
    ]
    summary = {
        "source": {"created": "2026-12-23T21:56:19Z"},
        "rows": [{**row, "pre": amount, "post": None, "total": amount}],
        "counts_date": "2026-12-23",
        "counts": counts,
    }
    areas = epa.area_sites(outlines, RESIDENTIAL, summary)
    assert [(x["id"], len(x["rows"])) for x in areas] == [("SW_R5", 2), ("NE", 0)]
    assert areas[0]["label"] == "Southwest of Detonation <5 miles"  # EPA's label
    assert areas[0]["lines"][0][0] == [40.8, -91.3]
    dust, soil = areas[0]["rows"]
    assert (dust["sample"], soil["sample"]) == ("Dust, inside", "Soil")
    assert dust["post"] is None  # EPA has no samples: not 0
    assert (soil["pre"]["detect"], soil["pre"]["locations"], soil["pre"]["exceed"]) == (3, 9, 0)
    assert dust["amounts"] == {"unit": "µg/ft²", "pre": amount, "post": None, "total": amount}
    assert "amounts" not in soil
    out = epa.summarize(SITES, READINGS, SOIL, NOW, areas=areas)
    path = tmp_path / "sites.json"
    path.write_text(epa.dumps(out), encoding="utf-8")
    loaded = puff._reference_sites(argparse.Namespace(reference_sites=str(path)))
    assert loaded is not None
    assert loaded["areas"]["areas"] == areas
    assert "doesn't name the levels" in out["areas"]["note"]
    assert "areas" not in epa.summarize(SITES, READINGS, SOIL, NOW)
    # the date and the limits in the note fit the counts
    note = epa.area_note(areas, summary, "Jan. 5")
    assert "in each area, as posted Dec. 23: " in note
    assert "The table counts no soil exceedances, yet the release says" in note
    assert "67 samples above that from before the blast and 64 from after it" in note
    assert "one-page summary of Dec. 23, which" in note
    assert "soil ranges" not in note  # this summary has none
    # a newer PDF, transcribed: the note has its dates, and its soil ranges if they are low
    soils = [{**row, "matrix": "Soil", "sub": "Soil", "pre": {**amount, "max": 199}}]
    newer = {
        "source": {"created": "2027-01-08T03:00:00Z"},  # Jan. 7 in Iowa
        "rows": soils,
        "counts_date": "2027-01-08",
        "counts": counts,
    }
    note = epa.area_note(areas, newer, "Jan. 9")
    assert "in each area, as posted Jan. 8: " in note
    assert "one-page summary of Jan. 7, which" in note
    assert "soil ranges from before the blast all end below 200 mg/kg" in note
    soils[0]["pre"] = {**amount, "max": 201}
    assert "soil ranges" not in epa.area_note(areas, newer, "Jan. 9")
    assert capsys.readouterr().err == ""
    # EPA changes a count: the PDF's amounts are older than it, so that row leaves them out
    changed = [RESIDENTIAL[0], _residential("SW_R5", "Dust Wipe", "Interior", "2/9", None)]
    changed[0] = _residential("SW_R5", "Soil", "Soil", "3/9", "5/8")
    changed[0]["attributes"]["total_exc_locations"] = 1
    areas = epa.area_sites(outlines, changed, summary)
    assert all("amounts" not in r for r in areas[0]["rows"])
    err = capsys.readouterr().err
    assert "EPA's counts for SW_R5, Dust, inside changed since its one-page PDF" in err
    note = epa.area_note(areas, summary, "Jan. 5")
    assert "as posted when this site saved them, Jan. 5: " in note
    assert "rows with new counts don't have them" in note
    assert "no soil exceedances" not in note


def test_an_area_has_cautions_beside_its_table() -> None:
    """Where EPA draws an area, if not as named, and soil results that its count leaves out."""
    count = {"locations": 9, "detect": 9, "exceed": 0}
    # no "amounts": the high result stays when EPA's counts change after its PDF
    soil = {"sample": "Soil", "total": count}
    area: dict = {"id": "SW_R15", "rows": [soil]}
    summary = json.loads(epa.RES_SUMMARY.read_text(encoding="utf-8"))
    drawn, high = epa.area_cautions(area, [10, 20, 30], summary)
    assert "from about 20 to 30 miles out, not at the distance in its name" in drawn
    assert "counts no soil exceedances here, but its one-page summary of Dec. 23" in high
    assert "gives a soil result here of 1,300 mg/kg" in high
    assert "screening level of 200." in high
    assert epa.area_cautions(area, [5, 10, 15], summary) == [high]
    assert epa.area_cautions({**area, "id": "NW"}, [10, 20, 30], summary) == []
    soil["total"] = {**count, "exceed": 1}  # EPA counts it
    assert epa.area_cautions(area, [5, 10, 15], summary) == []
    # the saved file has them for each southwest area
    saved = json.loads(epa.OUT.read_text(encoding="utf-8"))["areas"]["areas"]
    reach = epa.area_reach(saved)
    assert all(a.get("cautions", []) == epa.area_cautions(a, reach, summary) for a in saved)


def test_the_areas_note_says_when_epas_outlines_and_names_disagree() -> None:
    """EPA draws the areas that it names to 5, 10 and 15 miles about twice as far out."""

    def note(scale: float) -> str:
        areas = []
        for quad, miles in (("SW_R5", 5), ("SW_R10", 10), ("SW_R15", 15)):
            south = 40.8 - scale * miles * 1609.344 / 111_195.0
            # the corner at the center, 40.8, -91.2, is cut off, as in EPA's outline
            line = [[40.79, -91.2], [south, -91.2], [40.8, -91.25], [40.8, -91.21], [40.79, -91.2]]
            areas.append({"id": quad, "lines": [line], "rows": []})
        source = {"created": "2026-12-23T21:56:19Z"}
        summary = {"source": source, "rows": [], "counts_date": "2026-12-23"}
        return epa.area_note(areas, summary, "Jan. 5")

    assert "draws them out to about 10, 20 and 30 miles from the center of its areas" in note(2)
    assert "It doesn't say which is right" in note(2)
    assert "draws them" not in note(1)  # if EPA corrects them


def test_a_soil_result_above_background_stops_the_refresh() -> None:
    """EPA's December layer doesn't flag one, so the lab's value is compared."""
    lab = _soil_lab("SS-01-A", "L-09", 38.2, "D", "Post", "11/25/2026")
    assert epa.soil_lab_sample(lab["attributes"])[1]["v"] == 38.2
    lab["attributes"]["Result"] = 38.3
    with pytest.raises(ValueError, match=r"38\.3 mg/kg is above EPA's background"):
        epa.soil_lab_sample(lab["attributes"])


def test_the_note_says_which_public_soil_results_the_map_leaves_out() -> None:
    out = epa.summarize(SITES, READINGS, [], NOW)
    assert "soil results for 27 community properties" in out["note"]
    assert "leaves them out for privacy" in out["note"]
    assert epa.COMMUNITY_PDF in [x["url"] for x in out["links"]]


def test_residential_rows_the_map_has_no_words_for_stop_the_refresh() -> None:
    outlines = [_outline("SW_R5")]
    odd = _residential("SW_R5", "Soil", "Soil", "3/9", "4/8")
    odd["attributes"]["pre_detect_locations"] = None  # only some of the counts
    for rows, match in (
        ([_residential("SW_R5", "Paint", "Interior", "1/2", "1/2")], "unknown or repeated"),
        ([_residential("NW", "Soil", "Soil", "1/2", "1/2")], "unknown or repeated"),
        ([RESIDENTIAL[0], RESIDENTIAL[0]], "unknown or repeated"),
        ([_residential("SW_R5", "Soil", "Soil", "9/3", "1/2")], "counts for SW_R5"),
        ([_residential("SW_R5", "Soil", "Soil", "x/3", "1/2")], "counts for SW_R5"),
        ([odd], "counts for SW_R5"),
    ):
        with pytest.raises(ValueError, match=match):
            epa.area_sites(outlines, rows)
    with pytest.raises(ValueError, match="unknown or repeated residential area"):
        epa.area_sites([_outline("SW_R20")], [])
    lost = {"rows": [{"area": "SW_R5", "matrix": "Soil", "sub": "Garden"}]}
    with pytest.raises(ValueError, match="no counts in EPA's table"):
        epa.area_sites(outlines, RESIDENTIAL, lost)


def test_the_transcribed_residential_summary_is_consistent() -> None:
    """EPA's one-page PDF, transcribed: 28 rows whose own numbers agree with each other."""
    data = json.loads(epa.RES_SUMMARY.read_text(encoding="utf-8"))
    assert data["source"]["url"].startswith("https://response.epa.gov/sites/17211/files/")
    assert data["source"]["created"] == "2026-12-23T21:56:19Z"  # 3:56 p.m. CST
    rows = {(r["area"], r["sub"]): r for r in data["rows"]}
    assert len(rows) == len(data["rows"]) == 28
    # each row has the counts that went with it; the 29th, garden soil, isn't in the PDF
    counts = epa.pdf_counts(data)
    samples = {(r["area"], epa.AREA_SAMPLES[r["matrix"], r["sub"]]) for r in data["rows"]}
    assert set(counts) - samples == {("SW_R15UP", "Garden soil")}
    assert len(counts) == len(data["counts"]) == 29
    assert {r["area"] for r in data["rows"]} == set(epa.AREA_LABELS) - {"NE"}
    assert {(r["matrix"], r["sub"]) for r in data["rows"]} <= set(epa.AREA_SAMPLES)
    units = {"Soil": "mg/kg", "Tap Water": "ug/L", "Dust Wipe": "ug/ft2"}
    for key, r in rows.items():
        assert r["unit"] == units[r["matrix"]], key
        there = [r[p] for p in ("pre", "post") if r[p]]
        assert there, key
        if key != ("SW_R15UP", "Hose Water"):
            assert r["total"]["min"] == min(p["min"] for p in there), key
        assert r["total"]["max"] == max(p["max"] for p in there), key
        for p in (*there, r["total"]):
            # the averages before and after the blast are rounded to whole numbers
            assert p["average"] is None or p["min"] - 0.5 <= p["average"] <= p["max"] + 0.5, key
    # as in the PDF: blank after the blast, though the lowest and highest are there
    assert rows["SE", "Interior"]["post"] == {"average": None, "min": 0.25, "max": 1.4}
    assert [k for k, r in rows.items() if r["post"] and r["post"]["average"] is None] == [
        ("SE", "Interior")
    ]
    # the values that the page's text gives
    assert (
        rows["SW_R15", "Exterior"]["pre"]["max"],
        rows["SW_R15", "Exterior"]["post"]["max"],
    ) == (
        11.6,
        255,
    )
    assert (rows["SW_R15", "Soil"]["pre"]["max"], rows["SW_R15", "Soil"]["post"]["max"]) == (
        199,
        1300,
    )
    hose = rows["SW_R15UP", "Hose Water"]
    assert (hose["pre"]["max"], hose["post"]["max"]) == (551, 116)
    assert rows["NW", "Tap Water"]["post"]["max"] == 2.28
