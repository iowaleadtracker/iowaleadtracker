"""The command line: help text and option resolution (no model runs)."""

import argparse
import json
from pathlib import Path
from typing import Any

import pytest

import puff_dispersal as puff
from dispersal.source_term import RELEASE_CASES


def test_help_renders(capsys: pytest.CaptureFixture[str]) -> None:
    """--help must not crash on the '%' in the release-case descriptions."""
    with pytest.raises(SystemExit) as done:
        puff.parse_args(["--help"])
    assert done.value.code == 0
    text = capsys.readouterr().out
    assert "--release-case" in text
    assert "20% respirable" in text


def test_every_release_case_is_documented() -> None:
    help_text = puff.build_parser().format_help()
    for case in RELEASE_CASES:
        assert case in help_text


def test_site_options_resolve() -> None:
    """The site's options give the documented lead mass, cloud and case range."""
    a = puff.parse_args(
        [
            *("--lat", "40.825518", "--lon", "-91.266502"),
            *("--time", "2026-11-23T12:00-06:00", "--release-case", "permit-100"),
            *("--material", "lead-azide", "--explosive-mass", "9700lb"),
            *("--specific-energy", "1.64", "--shots", "2", "--confinement", "earth-covered"),
        ]
    )
    assert a.release_mass == pytest.approx(9700 * 0.45359237 * 207.2 / 291.24)
    assert a.case_range == [pytest.approx(0.07), pytest.approx(1.0)]
    assert a.church_factor == 0.5
    assert a.zone_metric == "dep"  # lead: EPA cleanup levels are for surfaces


@pytest.mark.parametrize(
    "argv",
    [
        ["--lat", "95", "--lon", "0"],
        ["--lat", "40", "--lon", "0", "--dt", "7"],
        ["--lat", "40", "--lon", "0", "--hours", "0"],
        ["--lat", "40", "--lon", "0", "--release-case", "permit-100"],  # needs an explosion
        ["--lat", "40", "--lon", "0", "--loc", "1mg,2mg"],
        ["--lat", "40", "--lon", "0", "--wind", "fast"],
    ],
)
def test_bad_options_are_refused(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as done:
        puff.parse_args(argv)
    assert done.value.code == 2


def test_weather_at_centers_the_weather_grid_elsewhere() -> None:
    """--weather-at lets a run reuse weather saved for a nearby release point."""
    base = ["--lat", "40.8096", "--lon", "-91.2692", "--time", "2026-11-25T09:00-06:00"]
    assert puff.weather_point(puff.parse_args(base)) == (40.8096, -91.2692)
    moved = puff.parse_args([*base, "--weather-at", "40.825518,-91.266502"])
    assert puff.weather_point(moved) == (40.825518, -91.266502)
    assert (moved.lat, moved.lon) == (40.8096, -91.2692)  # the release point is untouched
    for bad in ("40.8", "north,west", "95,-91"):
        with pytest.raises(SystemExit):
            puff.weather_point(puff.parse_args([*base, "--weather-at", bad]))


def test_reference_sites_are_checked(tmp_path: Path) -> None:
    """A file of sites needs kinds with a known shape, and sites of a listed kind."""
    result = {
        "unit": "µg/m³",
        "posted": 2,
        "zero": 1,
        "max": {"v": 0.002, "t": "2026-11-25T15:10Z"},
        "maxBefore": None,
        "first": "2026-11-25T15:00Z",
        "last": {"v": 0.0, "t": "2026-11-25T15:20Z"},
    }
    good = {
        "name": "Agency sites",
        "kinds": {"lead": {"label": "Lead monitor", "shape": "diamond"}},
        "instruments": {"x": {"name": "X", "text": "Measures lead."}},
        "sites": [{"id": "A1", "kind": "lead", "lat": 40.7, "lon": -91.3, "instruments": ["x"]}],
        "unit": "µg/m³",
    }
    path = tmp_path / "sites.json"
    path.write_text(json.dumps(good), encoding="utf-8")
    ns = argparse.Namespace(reference_sites=str(path))
    out = puff._reference_sites(ns)
    assert out is not None
    assert out["name"] == "Agency sites"
    assert out["unit"] == "µg/m³"
    assert out["sites"][0]["id"] == "A1"
    site_with_result = {**good["sites"][0], "readings": {"x": result}}  # type: ignore[index]
    path.write_text(json.dumps({**good, "sites": [site_with_result]}), encoding="utf-8")
    assert puff._reference_sites(ns) is not None  # a well-formed summary passes
    limit = {"v": 0.18, "unit": "µg/m³", "url": "/#references"}  # a path on the site is fine
    path.write_text(
        json.dumps({**good, "instruments": {"x": {"name": "X", "limit": limit}}}), encoding="utf-8"
    )
    assert puff._reference_sites(ns)["instruments"]["x"]["limit"]["url"] == "/#references"  # type: ignore[index]
    site_with_none = {**good["sites"][0], "readings": {"x": None}}  # type: ignore[index]
    path.write_text(json.dumps({**good, "sites": [site_with_none]}), encoding="utf-8")
    loaded = puff._reference_sites(ns)
    assert loaded is not None
    assert loaded["sites"][0]["readings"] == {"x": None}
    path.write_text(json.dumps(good), encoding="utf-8")
    assert "instrument" not in out["kinds"]["lead"]  # optional: the site's first is described
    assert puff._reference_sites(argparse.Namespace(reference_sites=None)) is None
    site = good["sites"][0]  # type: ignore[index]
    for bad in (
        {**good, "kinds": {"lead": {"label": "L", "shape": "star"}}},  # no such shape
        {**good, "kinds": {"lead": {"label": "L", "shape": "diamond", "instrument": "y"}}},
        {**good, "sites": [{**site, "kind": "soil"}]},  # a kind that isn't listed
        {**good, "sites": [{**site, "instruments": ["y"]}]},  # an instrument not described
        {**good, "sites": [{**site, "lat": "40.7"}]},
        {**good, "instruments": {"x": {"name": "X", "shape": "star"}}},  # no such shape
        {**good, "kinds": {"lead": {"label": "L", "shape": "diamond", "fill": {"color": "red"}}}},
        {
            **good,
            "kinds": {
                "lead": {
                    "label": "L",
                    "shape": "diamond",
                    "fill": {"breaks": [{"color": "#59ff00"}]},
                }
            },
        },
        {
            **good,
            "kinds": {
                "lead": {
                    "label": "L",
                    "shape": "diamond",
                    "fill": {"breaks": [{"below": "32", "color": "#59ff00"}, {"color": "#ffee00"}]},
                }
            },
        },
        {**good, "instruments": {"x": {"name": "X", "limit": {"v": "0.18", "unit": "u"}}}},
        {**good, "instruments": {"x": {"name": "X", "limit": {"v": 0, "unit": "u"}}}},
        {**good, "sites": [{**site, "readings": {"y": None}}]},  # not an instrument there
        {**good, "sites": [{**site, "readings": {"x": 0.002}}]},  # a number, not a summary
        {**good, "sites": [{**site, "readings": {"x": {"url": "javascript:alert(1)"}}}]},
        # the summary goes into the page's markup: counts and values must be numbers
        {**good, "sites": [{**site, "readings": {"x": {**result, "posted": "<img src=x>"}}}]},
        {**good, "sites": [{**site, "readings": {"x": {**result, "zero": 9}}}]},  # > posted
        {
            **good,
            "sites": [
                {
                    **site,
                    "readings": {"x": {**result, "max": {"v": "oops", "t": "2026-11-25T15:10Z"}}},
                }
            ],
        },
        {**good, "sites": [{**site, "readings": {"x": {**result, "last": {"v": 0, "t": "<b>"}}}}]},
        {**good, "sites": [{**site, "starts": ["Nov. 22"]}]},
        {
            **good,
            "instruments": {
                "x": {"name": "X", "limit": {"v": 0.18, "unit": "u", "url": "//evil.example"}}
            },
        },
        {**good, "sites": [{**site, "readings": [None]}]},
        {**good, "links": [{"text": "x", "url": "javascript:alert(1)"}]},
        {"name": "x"},
    ):
        path.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(SystemExit, match="--reference-sites"):
            puff._reference_sites(ns)


def test_the_saved_epa_sites_load() -> None:
    """The site build's file of EPA sites passes the same checks.

    Each refresh runs this test on EPA's newest data, so the counts here are minimums: more
    results from EPA must not stop a refresh.
    """
    root = Path(__file__).resolve().parent.parent
    path = root / "scenarios" / "iowa-aap-lead-azide" / "epa_sites.json"
    out = puff._reference_sites(argparse.Namespace(reference_sites=str(path)))
    assert out is not None
    lead = [s for s in out["sites"] if s["kind"] == "lead"]
    assert [s["id"] for s in lead] == ["AS01", "AS02", "AS03", "AS04"]
    assert all(s["readings"]["xact"]["max"]["v"] < 0.1 for s in lead)  # µg/m³, as EPA posts
    # the Army's 0.18 µg/m³ beside lead-in-air results only (Xact, air cassette)
    limits = {k: i["limit"]["v"] for k, i in out["instruments"].items() if "limit" in i}
    assert limits == {"xact": 0.18, "cassette": 0.18}
    assert out["instruments"]["xact"]["limit"]["unit"] == "µg/m³"
    for s in lead:  # "Measurements collected" links to EPA's viewer, filtered to the station
        url = s["readings"]["xact"]["url"]
        assert url.startswith("https://experience.arcgis.com/experience/098661ee")
        assert f"Air_Station_ID%3D%27{s['id']}%27" in url
    posted = {"xact", "water", "water_earlier", "cassette", "soil"}
    for s in out["sites"]:  # each instrument has an entry; only the posted kinds have results
        assert set(s["readings"]) == set(s["instruments"])
        assert all(r is None for i, r in s["readings"].items() if i not in posted)
        assert all(s["readings"][i] is not None for i in {"xact", "water"} & set(s["readings"]))
    # EPA's air cassette results (Nov. 29): one per location, each a non-detect with no time
    cassettes = [s["readings"]["cassette"] for s in out["sites"] if s["readings"].get("cassette")]
    samples = [x for r in cassettes for x in r["samples"]]
    assert len(samples) >= 39
    assert all(x["status"] == "nd" and x["t"] is None and x["when"] for x in samples)
    # EPA's soil results (Nov. 30): within or below background, or pending, with no time
    soil = [s["readings"]["soil"] for s in out["sites"] if s["readings"].get("soil")]
    samples = [x for r in soil for x in r["samples"]]
    assert len(samples) >= 61
    assert {x["status"] for x in samples} <= {"background", "pending", "available"}
    assert all(x["t"] is None and x["when"] for x in samples)
    # EPA's lab results for soil (Dec. 2): a number, a flag, a date and Pre or Post for each
    # sample. The ones that EPA labels post-detonation count as since the blast.
    lab = [x for r in soil for x in r.get("lab", [])]
    assert len(lab) >= 130  # 117 on Dec. 2, and 13 more by Dec. 9
    assert {x["flag"] for x in lab} <= {"D", "U", "UJ"}
    assert {x["when"] for x in lab} == {"pre", "post"}
    assert all(r["posted"] == sum(x["when"] == "post" for x in r.get("lab", [])) for r in soil)
    assert all(r["max"] is None for r in soil)  # soil doesn't label the map
    # EPA's water lab results (Dec. 2): a number in µg/L, a flag (or none), a date, Pre or
    # Post and raw or finished for each sample. There are only the lab's results, no text ones.
    water = [s["readings"]["water"] for s in out["sites"] if s["kind"] == "water"]
    assert water
    assert all(r["unit"] == "µg/L" and r["samples"] == [] and r["lab"] for r in water)
    lab = [x for r in water for x in r["lab"]]
    assert {x["flag"] for x in lab} <= {"", "U", "UB", "UJ"}
    assert {x["activity"] for x in lab} <= {"raw", "finished"}
    assert all(r["posted"] == sum(x["when"] == "post" for x in r["lab"]) for r in water)
    assert all(r["max"] is None for r in water)  # water labels the map by aboveMax, not max
    assert "not model estimates" in out["note"]
    # Fills show only once EPA posts results, in EPA's colors: one per kind, two breaks for
    # lead. Below 32 µg/m³ the fill is a neutral gray, not EPA's green, so the map doesn't read
    # as "safe".
    fills = {k: v["fill"] for k, v in out["kinds"].items()}
    assert fills["lead"]["breaks"][0] == {
        "below": 32,
        "color": "#8f8f8f",
        "label": "below 32 µg/m³",
    }
    assert fills["lead"]["breaks"][1]["color"] == "#ffee00"  # EPA's yellow at or above
    assert fills["water"] == {"color": "#0000ff"}


def test_the_saved_epa_sites_keep_epas_earlier_water_results() -> None:
    """EPA's earlier water results stay where its current map has no location.

    They are text results with times, all after the blast.
    """
    root = Path(__file__).resolve().parent.parent
    path = root / "scenarios" / "iowa-aap-lead-azide" / "epa_sites.json"
    out = puff._reference_sites(argparse.Namespace(reference_sites=str(path)))
    assert out is not None
    earlier = [s["readings"]["water_earlier"] for s in out["sites"] if s["kind"] == "water_earlier"]
    assert earlier
    assert all(r["before"] == 0 and r["pending"] == 0 for r in earlier)
    samples = [x for r in earlier for x in r["samples"]]
    assert all(x["t"] >= "2026-11-25T15:00Z" and x["result"] for x in samples)
    assert out["kinds"]["water_earlier"]["note"]


def test_the_saved_epa_areas_are_epas_counts_as_posted() -> None:
    """EPA's residential results by area: its counts, and a phase that it lacks stays empty.

    As above, EPA can add results: the test is that they load, not how many there are.
    """
    root = Path(__file__).resolve().parent.parent
    path = root / "scenarios" / "iowa-aap-lead-azide" / "epa_sites.json"
    out = puff._reference_sites(argparse.Namespace(reference_sites=str(path)))
    assert out is not None
    areas = {x["id"]: x for x in out["areas"]["areas"]}
    assert set(areas) == {"SW_R5", "SW_R10", "SW_R15", "SW_R15UP", "NW", "SE", "NE"}
    assert sum(len(x["rows"]) for x in areas.values()) >= 29
    rows = {(k, r["sample"]): r for k, x in areas.items() for r in x["rows"]}
    for r in rows.values():  # empty, not 0, where EPA gives no number of locations
        assert all(r[p] is None or r[p]["locations"] > 0 for p in ("pre", "post", "total"))
    # one kind of sample is in EPA's table and not in its one-page summary. The refresh leaves
    # out other amounts only where EPA's counts changed after the summary, and the note says so
    without = {k for k, r in rows.items() if "amounts" not in r}
    assert ("SW_R15UP", "Garden soil") in without
    assert len(without) == 1 or "counts changed after that summary" in out["areas"]["note"]
    assert "safe" not in out["areas"]["note"].lower()


def test_areas_are_checked(tmp_path: Path) -> None:
    """Areas need closed lines, whole-number counts and amounts that are numbers or null."""
    count = {"locations": 3, "detect": 2, "exceed": 0}
    row: dict[str, Any] = {"sample": "Soil", "pre": None, "post": count, "total": count}
    ring = [[40.8, -91.3], [40.8, -91.2], [40.7, -91.2], [40.8, -91.3]]
    area: dict[str, Any] = {"id": "A", "label": "Area A", "lines": [ring], "rows": [row]}
    base = {"name": "Sites", "kinds": {}, "sites": []}
    path = tmp_path / "sites.json"
    ns = argparse.Namespace(reference_sites=str(path))

    def load(areas: list[dict[str, Any]], **more: object) -> dict[str, Any] | None:
        layer = {"name": "By area", "areas": areas, **more}
        path.write_text(json.dumps({**base, "areas": layer}), encoding="utf-8")
        return puff._reference_sites(ns)

    out = load([area])
    assert out is not None
    assert out["areas"]["areas"][0]["rows"] == [row]
    assert "cautions" not in out["areas"]["areas"][0]
    out = load([{**area, "cautions": ["Drawn farther out."]}])
    assert out is not None
    assert out["areas"]["areas"][0]["cautions"] == ["Drawn farther out."]
    amounts = {"unit": "mg/kg", "pre": None, "post": {"average": None, "min": 1, "max": 2.5}}
    assert load([{**area, "rows": [{**row, "amounts": {**amounts, "total": None}}]}])
    for bad in (
        {**area, "lines": [ring[:-1]]},  # not closed
        {**area, "rows": [{**row, "post": {**count, "detect": 4}}]},  # more than its locations
        {**area, "rows": [{**row, "post": {**count, "exceed": "<b>"}}]},
        {**area, "rows": [{k: v for k, v in row.items() if k != "pre"}]},  # a phase left out
        {**area, "rows": [{**row, "amounts": {**amounts, "total": {"average": "x"}}}]},
    ):
        with pytest.raises(SystemExit, match="--reference-sites"):
            load([bad])
    with pytest.raises(SystemExit, match="repeat an ID"):
        load([area, area])
    with pytest.raises(SystemExit, match="--reference-sites"):
        load([area], links=[{"text": "x", "url": "javascript:alert(1)"}])


def test_site_boundary_is_checked(tmp_path: Path) -> None:
    """A boundary file needs a name and closed lines of [latitude, longitude] points."""
    ring = [[40.8, -91.3], [40.8, -91.2], [40.7, -91.2], [40.8, -91.3]]
    good = {"name": "Plant", "note": "n", "lines": [ring]}
    path = tmp_path / "boundary.json"
    path.write_text(json.dumps(good), encoding="utf-8")
    ns = argparse.Namespace(site_boundary=str(path))
    assert puff._site_boundary(ns) == {"name": "Plant", "note": "n", "links": [], "lines": [ring]}
    assert puff._site_boundary(argparse.Namespace(site_boundary=None)) is None
    for bad in (
        {"name": "x"},
        {"name": "x", "lines": []},
        {"name": "x", "lines": [ring[:-1]]},  # not closed
        {"name": "x", "lines": [[["40", "-91"]] * 4]},
        {**good, "links": [{"text": "map", "url": "javascript:alert(1)"}]},
    ):
        path.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(SystemExit, match="--site-boundary"):
            puff._site_boundary(ns)


def test_reference_outlines_are_checked(tmp_path: Path) -> None:
    """A file of outlines needs a name and zones of [latitude, longitude] lines."""
    good = {
        "name": "Agency map",
        "air": {"zones": [{"label": "1 or more", "lines": [[[40, -91]]]}]},
    }
    path = tmp_path / "outlines.json"
    path.write_text(json.dumps(good), encoding="utf-8")
    ns = argparse.Namespace(reference_outlines=str(path))
    out = puff._reference_outlines(ns)
    assert out is not None
    assert out["name"] == "Agency map"
    assert out["note"] == ""
    assert out["links"] == []
    assert "dep" not in out
    assert puff._reference_outlines(argparse.Namespace(reference_outlines=None)) is None
    unsafe = {**good, "links": [{"text": "map", "url": "javascript:alert(1)"}]}
    zone = {"label": "1 or more", "lines": [[[40, -91]]]}
    mark = {"label": "T", "line": [[40, -91]]}  # one point: the page draws between two
    one_point_mark = {"name": "x", "air": {"zones": [zone], "marks": [mark]}}
    text_point = {"name": "x", "air": {"zones": [{"label": "a", "lines": [[["40", "-91"]]]}]}}
    for bad in (
        {"name": "x"},
        {"name": "x", "air": {"zones": [{"label": "", "lines": []}]}},
        unsafe,  # a link that isn't https can run in the page
        one_point_mark,  # the page draws a mark between two points
        text_point,
        [good],  # a list, not one object
    ):
        path.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(SystemExit, match="--reference-outlines"):
            puff._reference_outlines(ns)
