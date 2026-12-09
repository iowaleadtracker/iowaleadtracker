"""The plume-direction report (scenarios/.../postmortem/plume-direction).

The report is a draft for review. It is not part of the site. These tests check that the
site's build leaves it out, and that its page keeps the site's warnings and loads nothing
from another site. They also check its wind arithmetic and its measure of a path. Last,
they check that its tables, numbers and page are what its code makes from its saved data.

The report's code reads the monitor-placement brief's library, which needs matplotlib and
Pillow. Where they are not installed, the tests of the code are skipped.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import sys
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest

from . import ROOT, SCENARIO

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

FOLDER = SCENARIO / "postmortem" / "plume-direction"
PAGE = FOLDER / "plume_direction.html"
README = FOLDER / "README.md"
#: The files that build and publish the site.
SITE_BUILD = (
    SCENARIO / "make_map_picker.py",
    SCENARIO / "brief_page.py",
    SCENARIO / "mirror.py",
    SCENARIO / "staged.py",
    ROOT / ".github" / "workflows" / "deploy.yml",
)
SCRIPTS = ("steer.py", "run_members.py", "measure.py", "station_skill.py", "report.py")


def flat(text: str) -> str:
    """Return text with its runs of white space made single spaces."""
    return " ".join(text.split())


# ---------------------------------------------------------------- with no extra packages


def test_the_site_build_leaves_the_report_out() -> None:
    for path in SITE_BUILD:
        text = path.read_text(encoding="utf-8")
        assert "plume-direction" not in text, path
        assert "plume_direction" not in text, path


def test_the_page_is_a_draft_with_the_sites_warnings() -> None:
    page = PAGE.read_text(encoding="utf-8")
    text = flat(page)
    assert "This is an unofficial estimate, not from the Army or any government agency." in text
    assert "<b>Draft for review.</b> This page is not on the site yet." in text
    assert text.index("unofficial estimate") < text.index("<h1>")
    assert text.index("Draft for review") < text.index("<h1>")
    assert "<b>Official Updates:</b>" in text.split("</header>")[0]
    assert '<meta name="robots" content="noindex, nofollow">' in page
    csp = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    assert f'content="{csp}"' in page
    assert "<script" not in page
    # no build time, so a rebuild with the same data gives the same page
    assert not re.search(r"\b20\d\d-\d\d-\d\dT\d\d:\d\d", page)


def test_the_page_loads_only_its_own_figures() -> None:
    page = PAGE.read_text(encoding="utf-8")
    sources = re.findall(r'\bsrc="([^"]+)"', page)
    assert len(sources) == 4
    for src in sources:
        assert src.startswith("figures/"), src
        assert (FOLDER / src).is_file(), src
    assert not re.search(r"<link\b|@import|url\(", page)


def test_every_figure_in_the_folder_is_on_the_page() -> None:
    page = PAGE.read_text(encoding="utf-8")
    for path in sorted((FOLDER / "figures").glob("*")):
        assert f'src="figures/{path.name}"' in page, path.name


def test_reproduce_sh_runs_the_scripts_in_order() -> None:
    script = FOLDER / "reproduce.sh"
    assert os.access(script, os.X_OK)
    text = script.read_text(encoding="utf-8")
    assert "set -euo pipefail" in text
    places = [text.index(f'python3 "$D/{name}"') for name in SCRIPTS]
    assert places == sorted(places)
    for name in SCRIPTS:
        assert (FOLDER / name).is_file()


def test_the_data_readme_names_every_data_file() -> None:
    notes = (FOLDER / "data" / "README.md").read_text(encoding="utf-8")
    for path in sorted((FOLDER / "data").iterdir()):
        if path.name != "README.md":
            assert f"`{path.name}" in notes, path.name


# ---------------------------------------------------------------- the report's code


@pytest.fixture(scope="module")
def code() -> dict[str, ModuleType]:
    """Import the report's modules from their folder."""
    for package in ("scipy", "matplotlib", "PIL"):
        pytest.importorskip(package)
    sys.path.insert(0, str(FOLDER))
    try:
        import measure  # noqa: PLC0415
        import plume_lib  # noqa: PLC0415
        import report  # noqa: PLC0415
        import report_page  # noqa: PLC0415
        import run_members  # noqa: PLC0415
        import station_skill  # noqa: PLC0415
        import steer  # noqa: PLC0415
    finally:
        sys.path.remove(str(FOLDER))
    return {
        "pl": plume_lib,
        "steer": steer,
        "measure": measure,
        "skill": station_skill,
        "report": report,
        "page": report_page,
        "runs": run_members,
    }


def test_wind_arithmetic(code: dict[str, ModuleType]) -> None:
    pl = code["pl"]
    u, v = pl.uv(270.0, 5.0)  # a west wind blows toward the east
    assert u == pytest.approx(5.0)
    assert v == pytest.approx(0.0, abs=1e-12)
    for d in (0.0, 45.0, 181.5, 359.0):
        got = pl.direction_speed(*pl.uv(d, 3.0))
        assert got[0] == pytest.approx(d % 360)
        assert got[1] == pytest.approx(3.0)
    assert pl.turn(10.0, 350.0) == pytest.approx(20.0)
    assert pl.turn(350.0, 10.0) == pytest.approx(-20.0)
    assert pl.turn(180.0, 0.0) == pytest.approx(-180.0)


def test_triangle_weights_give_the_source(code: dict[str, ModuleType]) -> None:
    pl = code["pl"]
    points = [
        (pl.LAT0 + 0.1, pl.LON0),
        (pl.LAT0 - 0.05, pl.LON0 + 0.1),
        (pl.LAT0 - 0.05, pl.LON0 - 0.2),
    ]
    w = pl.barycentric(points)
    assert sum(w) == pytest.approx(1.0)
    assert min(w) > 0
    xy = [pl.flat_km(*p) for p in points]
    assert sum(wi * x for wi, (x, _) in zip(w, xy, strict=True)) == pytest.approx(0.0, abs=1e-9)
    assert sum(wi * y for wi, (_, y) in zip(w, xy, strict=True)) == pytest.approx(0.0, abs=1e-9)


def test_inverse_square_weights(code: dict[str, ModuleType]) -> None:
    pl = code["pl"]
    near, far = (pl.LAT0 + 0.05, pl.LON0), (pl.LAT0 - 0.15, pl.LON0)
    w = pl.inverse_square([near, far])
    assert sum(w) == pytest.approx(1.0)
    assert w[0] / w[1] == pytest.approx(9.0)


def test_hourly_winds_are_vector_means_within_20_minutes(code: dict[str, ModuleType]) -> None:
    pl, steer = code["pl"], code["steer"]
    lat, lon = pl.LAT0, pl.LON0

    def report(utc: str, direction: float, kt: float) -> Any:
        return pl.Report("X", utc, lat, lon, direction, kt)

    reports = [
        report("2026-11-25 14:50", 350.0, 10.0),
        report("2026-11-25 15:10", 10.0, 10.0),
        report("2026-11-25 15:25", 90.0, 10.0),  # 25 minutes after the hour: left out
    ]
    got = steer.hourly_winds(reports, "X")
    assert list(got) == ["2026-11-25T15:00"]  # 15:25 is 25 minutes from 15:00, 35 from 16:00
    direction, speed = got["2026-11-25T15:00"]
    assert pl.turn(direction, 0.0) == pytest.approx(0.0, abs=1e-9)
    assert speed == pytest.approx(10.0 * math.cos(math.radians(10)) * steer.KT)


def weather_file() -> dict[str, Any]:
    """Return a small weather file: a point answer and a grid answer, three hours."""
    times = ["2026-11-25T14:00", "2026-11-25T15:00", "2026-11-25T16:00"]
    point = {
        "hourly": {
            "time": times,
            "wind_direction_10m": [200.0, 30.0, None],
            "wind_speed_10m": [3.0, 4.0, None],
            "wind_direction_80m": [210.0, 40.0, 50.0],
            "wind_speed_80m": [5.0, 6.0, 7.0],
        }
    }
    grid = [
        {
            "hourly": {
                "time": times,
                "wind_direction_10m": [1.0, 2.0, 3.0],
                "wind_direction_850hPa": [300.0, 350.0, 5.0],
            }
        }
    ]
    return {"__fetched__": {"a": "2026-12-09T10:00:00+00:00"}, "point": point, "grid": grid}


def test_steer_turns_every_level_or_only_the_near_ground(code: dict[str, ModuleType]) -> None:
    steer = code["steer"]
    turned = weather_file()
    steer.steer(turned, {1: 20.0}, "turn")
    assert turned["point"]["hourly"]["wind_direction_10m"] == [200.0, 50.0, None]
    assert turned["point"]["hourly"]["wind_direction_80m"] == [210.0, 60.0, 50.0]
    assert turned["grid"][0]["hourly"]["wind_direction_850hPa"] == [300.0, 10.0, 5.0]
    assert turned["point"]["hourly"]["wind_speed_10m"] == [3.0, 4.0, None]
    surface = weather_file()
    steer.steer(surface, {1: 20.0}, "surface")
    assert surface["point"]["hourly"]["wind_direction_80m"] == [210.0, 60.0, 50.0]
    assert surface["grid"][0]["hourly"]["wind_direction_850hPa"] == [300.0, 350.0, 5.0]


def test_steer_one_matches_the_stations_at_the_plant(
    code: dict[str, ModuleType], tmp_path: Path
) -> None:
    steer = code["steer"]
    base = tmp_path / "base.json"
    base.write_text(json.dumps(weather_file()), encoding="utf-8")
    observed = {"2026-11-25T15:00": (10.0, 5.0), "2026-11-25T16:00": (90.0, 5.0)}
    data, table = steer.steer_one(base, observed, "turn")
    hourly = data["point"]["hourly"]
    assert hourly["wind_direction_10m"][1] == pytest.approx(10.0)
    assert hourly["wind_direction_80m"][1] == pytest.approx(20.0)
    assert hourly["wind_direction_10m"][0] == 200.0  # no report: the analysis stays
    assert hourly["wind_direction_80m"][2] == 50.0  # no analyzed 10 m wind: no turn
    assert [row["utc"] for row in table] == ["2026-11-25T15:00"]
    assert table[0]["turn"] == pytest.approx(-20.0)


def test_steering_json_comes_from_the_station_files(code: dict[str, ModuleType]) -> None:
    pl, steer = code["pl"], code["steer"]
    saved = json.loads((pl.DATA / "steering.json").read_text(encoding="utf-8"))
    reports = pl.read_reports(pl.DATA / "stations" / "asos.csv", pl.DATA / "stations" / "rwis.csv")
    places = {r.station: (r.lat, r.lon) for r in reports}
    winds = {s: steer.hourly_winds(reports, s) for s in (*steer.AIRPORT_IDS, *steer.ROAD_IDS)}
    for s, hours in winds.items():
        got = {h: [round(d, 1), round(v / steer.KT, 1)] for h, (d, v) in hours.items()}
        assert got == saved["stations"][s]["hourly_kt"], s
    for name, ids in steer.STATION_SETS.items():
        w = steer.weights(places, ids)
        assert {s: round(x, 4) for s, x in zip(ids, w, strict=True)} == saved["sets"][name][
            "weights"
        ]
        at = {h: [round(d, 1), round(v, 2)] for h, (d, v) in steer.at_source(winds, ids, w).items()}
        assert at == saved["sets"][name]["at_source"], name
    assert sorted(saved["sources"]) == sorted(steer.STEERED)


#: The tracker's map cells for these runs (degrees of latitude and longitude, about 0.66 km).
TRACKER_CELL = (0.005927, 0.007832)
#: How close the measure finds a test plume's path (degrees), by ring: the README's numbers.
PATH_WITHIN = {"3": 2.7, "5": 2.7, "10": 0.9, "20": 0.9}


def plume(pl: ModuleType, bearing: float, offset: float) -> tuple[np.ndarray, ...]:
    """Return a plume on the tracker's cells that runs out from the source along a bearing.

    The plume widens with distance, to a standard deviation of 2 km at 10 miles.
    ``offset`` moves the cells by that share of a cell, so that the source sits in a new
    place in its cell.
    """
    dlat, dlon = TRACKER_CELL
    lat = np.arange(pl.LAT0 - 0.6 + offset * dlat, pl.LAT0 + 0.6, dlat)
    lon = np.arange(pl.LON0 - 0.9 + offset * dlon, pl.LON0 + 0.9, dlon)
    glon, glat = np.meshgrid(lon, lat)
    east = (glon - pl.LON0) * pl.KM_PER_DEG * math.cos(math.radians(pl.LAT0))
    north = (glat - pl.LAT0) * pl.KM_PER_DEG
    b = math.radians(bearing)
    along = east * math.sin(b) + north * math.cos(b)
    across = east * math.cos(b) - north * math.sin(b)
    width = np.maximum(2.0 * along / (10 * pl.KM_PER_MI), 0.05)
    field = np.where(along > 0.1, np.exp(-0.5 * (across / width) ** 2), 0.0)
    return lon, lat, field


@pytest.mark.parametrize(
    ("bearing", "offset"), [(205.0, 0.0), (217.3, 0.3), (225.0, 0.5), (231.6, 0.8)]
)
def test_the_path_of_a_known_plume(
    code: dict[str, ModuleType], bearing: float, offset: float
) -> None:
    pl = code["pl"]
    lon, lat, field = plume(pl, bearing, offset)
    rings = pl.measure(lon, lat, field, 0.5)
    for miles, ring in rings.items():
        assert ring is not None, miles
        assert ring["path"] == pytest.approx(bearing, abs=PATH_WITHIN[miles]), miles
        assert ring["center"] == pytest.approx(bearing, abs=0.3), miles
        assert ring["from"] < bearing < ring["to"]
    assert pl.measure(lon, lat, field * 0.4, 0.5) == dict.fromkeys(("3", "5", "10", "20"))


def test_the_readme_gives_the_measures_resolution() -> None:
    text = flat(README.read_text(encoding="utf-8"))
    assert (
        "finds the path within 0.9° at 10 and 20 miles. At 3 and 5 miles it finds it within 2.7°."
        in text
    )
    assert "The arc's center is within 0.3° at every distance" in text


def test_pooled_numbers_weigh_each_weather_source_once(code: dict[str, ModuleType]) -> None:
    pl = code["pl"]
    a = pl.Source("m|a", "A", "g", True, "same")
    b = pl.Source("m|b", "B", "g", True, "same")
    c = pl.Source("m|c", "C", "g")
    assert pl.source_weights([a, b, c]) == {"m|a": 0.25, "m|b": 0.25, "m|c": 0.5}

    def runs(*paths: float) -> list[dict[str, Any]]:
        return [{"rings": {"10": {"path": p}}} for p in paths]

    # c's one run has half the weight; a's and b's four runs share the other half
    got = pl.pool({"m|a": runs(200, 202), "m|b": runs(204, 206), "m|c": runs(230)}, [a, b, c])
    assert got is not None
    assert (got["sources"], got["runs"], got["p50"], got["p90"]) == (2, 5, 206, 230)
    assert (got["lowest"], got["highest"]) == (200, 230)
    # a source with no path at the ring adds no runs
    got = pl.pool({"m|a": runs(200), "m|c": [{"rings": {"10": None}}]}, [a, c])
    assert got is not None
    assert got["runs"] == 1


def test_measure_json_has_the_saved_runs(code: dict[str, ModuleType]) -> None:
    pl, measure = code["pl"], code["measure"]
    saved = json.loads((pl.DATA / "measure.json").read_text(encoding="utf-8"))
    by_name = {(r["model"], r["weather"], r["option"]): r["rings"] for r in saved}
    assert len(saved) == len(by_name) == 535
    runs = [*measure.saved_runs(), measure.army_run()]
    assert len(runs) == 39
    for run in runs:
        line = measure.ARMY_LINE if run.model == "army" else pl.LINE
        got = json.loads(json.dumps(pl.measure(run.lon, run.lat, run.field, line)))
        assert got == by_name[run.model, run.weather, run.option], run[:3]
    with np.load(pl.DATA / "footprints.npz") as prints:
        assert sorted(prints.files) == sorted(["lat", "lon", *("|".join(k) for k in by_name)])


def test_skill_json_comes_from_the_saved_winds(code: dict[str, ModuleType]) -> None:
    pl, skill = code["pl"], code["skill"]
    saved = json.loads((pl.DATA / "skill.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(skill.skill())) == saved
    assert saved["stations"] == {"all": 21, "near": 5, "airports": 18}


def test_era5_is_asked_for_by_name(code: dict[str, ModuleType]) -> None:
    runs, skill = code["runs"], code["skill"]
    weather = FOLDER / "data" / "weather"
    for name, model in (("now_era5", "models=era5&"), ("now_ifs9", None)):
        data = json.loads((weather / f"{name}.json").read_text(encoding="utf-8"))
        asks = [k for k in data if not k.startswith("__")]
        assert len(asks) == 2, name  # the point at the source and the 5 by 5 grid
        for ask in asks:
            assert ask.startswith("https://archive-api.open-meteo.com/v1/archive?"), name
            assert ("models=" in ask) == (model is not None), name
            assert model is None or model in ask, name
    # ERA5's point at the source is on its 0.25° grid
    era5 = json.loads((weather / "now_era5.json").read_text(encoding="utf-8"))
    point = next(v for k, v in era5.items() if "latitude=40.8255&" in k)
    assert (point["latitude"], point["longitude"]) == (40.75, -91.25)
    assert runs.patches("now_era5", "base") == ["era5"]
    assert runs.patches("obsall_era5_turn", "briggs") == ["briggs", "era5"]
    assert runs.patches("now_ifs9", "base") == []
    assert skill.url("era5").startswith("https://archive-api.open-meteo.com/v1/archive?")
    assert skill.url("era5").endswith("&models=era5")
    assert "models=" not in skill.url("ifs9")


def test_the_data_hold_no_key() -> None:
    for path in sorted((FOLDER / "data").rglob("*")):
        if path.is_file():
            body = path.read_bytes().lower()
            for word in (b"apikey", b"api_key", b"x-api-key", b"proxy-injected"):
                assert word not in body, (path.name, word)


@pytest.fixture(scope="module")
def numbers(code: dict[str, ModuleType]) -> dict[str, Any]:
    """Return the report's numbers as its code makes them, through JSON."""
    out: dict[str, Any] = json.loads(json.dumps(code["report"].numbers(), ensure_ascii=False))
    return out


def test_the_archive_default_is_the_9_km_ifs(numbers: dict[str, Any]) -> None:
    # with no model name, Open-Meteo's archive gives the 9 km IFS's mixing height at every
    # hour, at the same model point: so the report calls it the 9 km IFS, not ERA5
    assert numbers["archive_check"] == {
        "hours": 48,
        "same_hours": 48,
        "same_point": True,
        "point": [40.808434, -91.27841],
    }


def test_the_readme_states_the_levels_and_the_skill(numbers: dict[str, Any]) -> None:
    text = flat(README.read_text(encoding="utf-8"))
    levels = numbers["levels"]
    assert [m for m, v in levels.items() if 975 not in v["levels"]] == [
        "ecmwf",
        "ifs9",
        "era5",
        "gem",
    ]
    assert "The 0.25° and 9 km ECMWF IFS, ERA5 and GEM have no wind at 975 hPa" in text
    assert [m for m, v in levels.items() if not v["levels"]] == ["ifs9", "era5"]
    assert "The 9 km IFS and ERA5 have no pressure levels at all (Table 3)." in text
    assert [m for m, v in levels.items() if not v["mixing_height"]] == ["icon", "gem"]
    assert "ICON and GEM have no mixing height." in text
    assert [m for m, v in levels.items() if v["borrowed"]] == ["ecmwf"]
    airports = {m: v["airports"] for m, v in numbers["skill"]["models"].items()}
    within = [m for m, v in airports.items() if abs(v["mean"]) <= 3.1]
    assert sorted(set(airports) - set(within)) == ["gfs"]
    assert round(airports["gfs"]["mean"]) == 12
    low = min(v["mean_abs"] for m, v in airports.items() if m in within)
    high = max(v["mean_abs"] for m, v in airports.items() if m in within)
    assert f"{low:.1f}° to {high:.1f}°" == "7.5° to 10.5°"
    assert (
        "At the 18 airports, seven analyses are within 3.1° of the reports on average, with "
        "mean absolute errors of 7.5° to 10.5°."
    ) in text
    assert "The other seven analyses are within 3.1° (Table 2)." in text


def test_numbers_json_is_what_the_code_makes(numbers: dict[str, Any]) -> None:
    saved = json.loads((FOLDER / "numbers.json").read_text(encoding="utf-8"))
    assert numbers == saved


def test_the_readme_tables_are_what_the_code_makes(
    code: dict[str, ModuleType], numbers: dict[str, Any]
) -> None:
    report = code["report"]
    text = README.read_text(encoding="utf-8")
    assert report.fill(text, report.tables(numbers)) == text


def test_the_page_is_what_the_code_makes(code: dict[str, ModuleType]) -> None:
    page = code["page"]
    assert page.render() == PAGE.read_text(encoding="utf-8")
    text = html.unescape(re.sub(r"<[^>]+>", " ", page.render())).replace("\u2019", "'")
    for heading in re.findall(r"^#{1,3} (.+)$", README.read_text(encoding="utf-8"), re.MULTILINE):
        assert flat(heading.replace("**", "").replace("*", "")) in flat(text), heading


def test_the_readme_states_the_numbers(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    deg = code["report"].deg
    text = flat(README.read_text(encoding="utf-8"))
    runs = numbers["runs"]
    assert f"A comparison of {runs['all']} model runs" in text
    assert (
        f"runs the tracker on {runs['tracker_sources']} weather sources with "
        f"{runs['options']} model options each. It adds {runs['hysplit']} HYSPLIT runs, "
        f"{runs['tracker_saved']} saved tracker runs and the Army's map"
    ) in text
    fc, an = numbers["pooled"]["forecast"], numbers["pooled"]["analyzed"]
    assert (
        f"Six forecast sources give a median of {deg(fc['p50'])}, and {deg(fc['p10'])} to "
        f"{deg(fc['p90'])} from the 10th to the 90th percentile"
    ) in text
    assert (fc["sources"], an["sources"]) == (6, 8)
    no_gfs = numbers["pooled"]["analyzed_no_gfs"]
    assert f"Eight analyses give a median of {deg(an['p50'])}." in text
    assert f"Without GFS, their range is {deg(no_gfs['p10'])} to {deg(no_gfs['p90'])}." in text
    army = numbers["sources"]["army|army_fc"]["base"]["10"]
    assert f"lies along about {deg(army)}" in text


def test_the_readme_states_the_monitor_check(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    ugm3 = code["report"].ugm3
    text = flat(README.read_text(encoding="utf-8"))
    m = numbers["monitors"]
    north, south = m["north"], m["south"]
    assert m["between"] == 0
    assert m["limit_5min"] == numbers["epa"]["limit_5min"] == 0.0064
    assert f"All {north['runs']} runs at 225° or more" in text
    assert f"The {south['runs']} runs at 222° or less" in text
    assert north["paths"][0] >= 224.5
    assert south["paths"][1] <= 222.0
    assert [ugm3(x) for x in north["as01"]] == ["6.7", "19"]
    assert [round(x, -3) for x in north["ratio"]] == [1000, 3000]
    assert [round(south["ratio"][0]), round(south["ratio"][1], -1)] == [4, 480]
    assert [ugm3(x) for x in south["as01"]] == ["0.026", "3.1"]
    assert ugm3(south["as02_04"]) == "0.33"
    assert [ugm3(x) for x in south["AS06"]] == ["6.1", "15"]
    assert [ugm3(x) for x in south["AS12"]] == ["0.41", "9.0"]
    assert ugm3(north["AS06"][1]) == "1.5"
    for words in (
        "put 6.7 to 19 µg/m³ at AS01",
        "about 1,000 to 3,000 times the maker's 5-minute detection limit",
        "0.026 to 3.1 µg/m³ at AS01, 4 to 480 times the limit",
        "0.33 µg/m³ or less at AS02 to AS04",
        "AS06 gets 6.1 to 15 µg/m³, and AS12 gets 0.41 to 9.0",
        "AS06 gets 1.5 µg/m³ or less",
    ):
        assert words in text, words
