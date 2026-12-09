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
#: The pressure levels (hPa) that the tracker asks for.
LEVELS = (1000, 975, 950, 925, 900, 850, 800, 700)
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
    assert len(saved) == len(by_name) == 244
    keys = {s.key for s in pl.SOURCES}
    runs = [
        r for r in (*measure.saved_runs(), measure.army_run()) if f"{r.model}|{r.weather}" in keys
    ]
    assert len(runs) == 36  # 25 HYSPLIT runs, 10 saved tracker runs and the Army's map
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
    era5 = json.loads((FOLDER / "data" / "weather" / "now_era5.json").read_text("utf-8"))
    asks = [k for k in era5 if not k.startswith("__")]
    assert len(asks) == 2  # the point at the source and the 5 by 5 grid
    for ask in asks:
        assert ask.startswith("https://archive-api.open-meteo.com/v1/archive?")
        assert "&models=era5&" in ask
    # ERA5's point at the source is on its 0.25° grid
    point = next(v for k, v in era5.items() if "latitude=40.8255&" in k)
    assert (point["latitude"], point["longitude"]) == (40.75, -91.25)
    # a run with the site's settings also catches its one-minute steps, for the 5-minute peak
    assert runs.patches("now_era5", "base") == ["steps", "era5"]
    assert runs.patches("obsall_era5_turn", "briggs") == ["briggs", "era5"]
    assert runs.patches("now_hrrr0", "base") == ["steps"]
    assert runs.patches("now_hrrr0", "briggs") == ["briggs"]
    assert skill.url("era5").startswith("https://archive-api.open-meteo.com/v1/archive?")
    assert skill.url("era5").endswith("&models=era5")


def test_the_noaa_analyses_answer_the_trackers_hrrr_requests() -> None:
    # analyses.py answers the tracker's own HRRR requests from NOAA's hour-0 files: so the
    # addresses are Open-Meteo's, and every reply is analyses.py's, not Open-Meteo's
    for key in ("hrrr0", "rap0"):
        data = json.loads((FOLDER / "data" / "weather" / f"now_{key}.json").read_text("utf-8"))
        asks = [k for k in data if not k.startswith("__")]
        assert sorted(asks) == sorted(data["__fetched__"]), key
        assert len(asks) == 2, key  # the point at the source and the 5 by 5 grid
        for ask in asks:
            assert ask.startswith("https://api.open-meteo.com/v1/forecast?"), key
            assert "&models=ncep_hrrr_conus&" in ask, key
            assert "start_date=2026-11-25&end_date=2026-11-26" in ask, key
            replies = data[ask] if isinstance(data[ask], list) else [data[ask]]
            for reply in replies:
                assert reply["generationtime_ms"] == 0.0, key
                hourly = reply["hourly"]
                assert len(hourly["time"]) == 48, key
                # every hour of the run has its wind, mixing height and rain
                run = slice(15, 25)
                for name in ("wind_direction_10m", "boundary_layer_height", "precipitation"):
                    assert None not in hourly[name][run], (key, name)
    skill_files = sorted(p.stem for p in (FOLDER / "data" / "skill").glob("*.json"))
    assert skill_files == ["era5", "hrrr0", "rap0", "rtma"]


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


def test_the_hrrr_analysis_matches_the_briefs_hrrr(numbers: dict[str, Any]) -> None:
    # Open-Meteo's HRRR is hour 0 of each run: its winds and mixing height match NOAA's
    # analysis up to 4 p.m. CST (22 UTC). The brief's file was served at 6:51 p.m., when
    # 5 and 6 p.m. were still forecasts. The sunshine is the value at the hour in the
    # analysis, and the mean of the hour before in Open-Meteo's.
    check = numbers["hour0_check"]
    assert len(check) == 10
    early = [v for t, v in check.items() if t <= "2026-11-25T22:00"]
    late = [v for t, v in check.items() if t > "2026-11-25T22:00"]
    assert len(early) == 8
    assert round(max(v["direction"] for v in early), 1) == 0.8
    assert round(max(v["speed"] for v in early), 2) == 0.05
    assert round(max(v["mixing_height"] for v in early), 1) == 1.4
    assert round(max(v["mixing_height"] for v in late)) == 115
    assert round(max(v["direction"] for v in late), 1) == 5.4
    noon = [check[f"2026-11-25T{h}:00"]["sunshine"] for h in (16, 17, 18)]
    assert [round(a) for a, _ in noon] == [115, 170, 193]
    assert [round(b) for _, b in noon] == [264, 288, 350]
    text = flat(README.read_text(encoding="utf-8"))
    for words in (
        "the two agree within 0.8° in 10 m wind direction, 0.05 m/s in speed and 1.4 m",
        "differs by up to 115 m in mixing height and 5.4° in direction",
        "the analysis has 115 to 193 W/m², and the brief's HRRR 264 to 350 W/m²",
    ):
        assert words in text, words


def test_the_readme_states_the_levels_and_the_skill(numbers: dict[str, Any]) -> None:
    text = flat(README.read_text(encoding="utf-8"))
    levels = numbers["levels"]
    assert list(levels) == ["hrrr0", "rap0", "era5"]
    for model in ("hrrr0", "rap0"):
        assert levels[model] == {"levels": [*LEVELS], "near_ground_m": [80], "mixing_height": True}
    assert levels["era5"] == {"levels": [], "near_ground_m": [100], "mixing_height": True}
    assert "The HRRR and RAP analyses have all eight levels and a mixing height." in text
    assert "ERA5, as Open-Meteo's archive serves it, has no pressure levels." in text
    models = numbers["skill"]["models"]
    analyses = {m: models[m] for m in ("hrrr0", "rap0", "era5")}
    airports = {m: v["airports"] for m, v in analyses.items()}
    assert round(max(abs(v["mean"]) for v in airports.values()), 1) == 2.8
    low = min(v["mean_abs"] for v in airports.values())
    high = max(v["mean_abs"] for v in airports.values())
    assert f"{low:.1f}° to {high:.1f}°" == "8.1° to 9.3°"
    assert f"{models['rtma']['airports']['mean_abs']:.1f}°" == "7.5°"
    near = [v["near"]["mean"] for v in analyses.values()]
    assert min(near) > 0
    assert (round(min(near)), round(max(near))) == (6, 14)
    assert round(models["rtma"]["near"]["mean"]) == 9
    assert (
        "At the 18 airports, the three analyses are within 2.8° of the reports on average, with "
        "mean absolute errors of 8.1° to 9.3°. RTMA's mean absolute error is 7.5°. At the five "
        "stations within 16 miles, every analysis is clockwise of the reports, by 6° to 14° on "
        "average. RTMA is clockwise by 9°."
    ) in text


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
    assert (runs["all"], runs["tracker"], runs["tracker_sources"]) == (244, 208, 13)
    assert (
        f"This report runs the tracker on {runs['tracker_sources']} weather sources with "
        f"{runs['options']} model options each. It adds {runs['hysplit']} HYSPLIT runs, "
        f"{runs['tracker_saved']} saved tracker runs and the Army's map"
    ) in text
    sources = {k: deg(v["base"]["10"]) for k, v in numbers["sources"].items()}
    assert sources["tracker|fc_hrrr"] == "228°"
    assert sources["tracker|saved_fc_site"] == "229°"
    assert sources["army|army_fc"] == "236°"
    analyses = ("tracker|now_hrrr0", "hysplit|hy_an", "tracker|now_era5", "tracker|now_rap0")
    assert [sources[k] for k in analyses] == ["213°", "216°", "219°", "227°"]
    assert (
        "The HRRR analysis gives 213°, HYSPLIT on NOAA's archived HRRR 216°, ERA5 219° and the "
        "RAP analysis 227°."
    ) in text
    pooled = numbers["pooled"]
    an, air, alls = pooled["analyzed"], pooled["airports"], pooled["all_stations"]
    assert (an["sources"], air["sources"], alls["sources"]) == (4, 3, 3)
    assert (
        f"Their runs give a median of {deg(an['p50'])}, and {deg(an['p10'])} to "
        f"{deg(an['p90'])} from the 10th to the 90th percentile"
    ) in text
    assert f"Turned to the three airports, they give a median of {deg(air['p50'])}." in text
    assert (
        f"Turned to the airports and the two road stations, they give {deg(alls['p50'])}." in text
    )
    road = sources["tracker|obsroad_hrrr0_turn"]
    assert f"The road stations alone give {road}." in text
    shifts = numbers["options"]
    biggest = max(shifts.values(), key=lambda v: abs(v["median"]))
    assert biggest == shifts["briggs"]
    assert f"by more than {abs(biggest['median']):.1f}°" in text
    still = ("emerson", "isc3", "calpuff", "aermod", "lid", "mixed", "held", "noresid")
    assert all(shifts[o]["lowest"] == shifts[o]["highest"] == 0 for o in still)
    # the HRRR analysis and the brief's HRRR differ only in sunshine at these hours
    a = numbers["sources"]["tracker|now_hrrr0"]["base"]["10"]
    b = numbers["sources"]["tracker|an_hrrr"]["base"]["10"]
    assert abs(a - b) == pytest.approx(0.25)
    assert "The HRRR analysis and the brief's HRRR differ by 0.3° at 10 miles." in text


def test_the_readme_states_the_monitor_check(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    report = code["report"]
    ugm3, deg = report.ugm3, report.deg
    text = flat(README.read_text(encoding="utf-8"))
    m = numbers["monitors"]
    north, south = m["north"], m["south"]
    assert m["between"] == 0
    assert m["limit_5min"] == numbers["epa"]["limit_5min"] == 0.0064
    assert (north["runs"], south["runs"]) == (4, 6)
    assert north["paths"][0] > report.SOUTH
    assert south["paths"][1] < report.NORTH
    assert [deg(x) for x in (south["paths"][1], north["paths"][0])] == ["221°", "226°"]
    assert "with no path between 221° and 226°" in text
    assert f"All {north['runs']} runs at 226° or more" in text
    assert f"The {south['runs']} runs at 221° or less" in text
    assert [ugm3(x) for x in north["as01"]] == ["99", "184"]
    assert [round(x, -3) for x in north["ratio"]] == [15000, 29000]
    assert [round(south["ratio"][0]), round(south["ratio"][1], -2)] == [47, 4300]
    assert [ugm3(x) for x in south["as01"]] == ["0.30", "27"]
    assert ugm3(south["as02_04"]) == "0.17"
    assert [ugm3(x) for x in south["AS06"]] == ["6.1", "14"]
    assert [ugm3(x) for x in south["AS12"]] == ["1.1", "8.9"]
    assert ugm3(north["AS06"][1]) == "0.60"
    assert [round(x) for x in m["five_over_hour"]] == [8, 12]
    for words in (
        "put 99 to 184 µg/m³ at AS01 as a 5-minute mean",
        "about 15,000 to 29,000 times the maker's 5-minute detection limit",
        "0.30 to 27 µg/m³ at AS01, 47 to 4,300 times the limit",
        "0.17 µg/m³ or less at AS02 to AS04",
        "AS06 gets 6.1 to 14 µg/m³ as an hourly mean, and AS12 gets 1.1 to 8.9",
        "AS06 gets 0.60 µg/m³ or less",
        "the highest 5-minute mean is 8 to 12 times the highest hourly mean",
        "So every pooled run needs a release at least 47 times smaller than the 7% case",
    ):
        assert words in text, words


#: The tracker's page packs each field in 254 steps over 9 decades. So a page's hourly
#: mean can differ from the model's own by up to one step, a factor of 1.085.
PAGE_STEP = 10 ** (9 / 254)


def test_sites_json_has_the_dose_at_every_air_site(code: dict[str, ModuleType]) -> None:
    pl = code["pl"]
    saved = json.loads((pl.DATA / "sites.json").read_text(encoding="utf-8"))
    places = set(pl.epa_sites())
    assert len(places) == 43
    pooled = {s.key for s in pl.SOURCES if s.pooled}
    assert pooled <= set(saved)
    for key, got in saved.items():
        assert set(got["dose"]) == places, key
        # A run's dose is at least its highest hourly mean times one hour. The tracker's
        # dose comes from its one-minute steps, and its hourly means from its page.
        page = key.startswith("tracker|") and not key.startswith("tracker|saved_")
        floor = 1 / PAGE_STEP if page else 1.0
        for site, hour in got["hour"].items():
            assert got["dose"][site] >= hour * floor, (key, site)


def test_the_readme_states_the_filter_check(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    ugm3 = code["report"].ugm3
    text = flat(README.read_text(encoding="utf-8"))
    f = numbers["filters"]
    assert f["posted"] == {"sites": 39, "posted": 39, "nondetect": 39, "timed": 0}
    assert (f["m3_per_hour_per_lpm"], f["flows_lpm"], f["row_min"]) == (0.06, [2.0, 10.0], 0.1)
    sites, top = f["sites"], f["top"]
    # each pooled source's published run: the 6 southern ones at AS06, the 4 northern at AS01
    assert sorted(t["site"] for t in top.values()) == ["AS01"] * 4 + ["AS06"] * 6
    assert all(sites[t["site"]]["posted"] == ["NON DETECT"] for t in top.values())
    low, high = (ugm3(x) for x in f["top_range"])
    south = [ugm3(x) for x in sites["AS06"]["south"]]
    north = [ugm3(x) for x in sites["AS01"]["north"]]
    assert (low, high, south, north) == ("0.37", "1.0", ["0.37", "0.84"], ["0.59", "1.0"])
    two = [ugm3(x * 2) for x in f["top_range"]]
    ten = [ugm3(x * 10) for x in f["top_range"]]
    assert (two, ten) == (["0.74", "2.0"], ["3.7", "10"])
    most = {side: sorted(sites, key=lambda s: -sites[s][side][1]) for side in ("south", "north")}
    assert most["south"][:2] == ["AS06", "AS12"]
    assert most["north"][:4] == ["AS01", "AS02", "AS11", "AS09"]
    as13 = [ugm3(sites["AS13"][side][1]) for side in ("south", "north")]
    assert as13 == ["0.35", "0.28"]
    assert sites["AS14"]["posted"] is None
    five = numbers["monitors"]["south"]["five"]
    assert [ugm3(x) for x in five["AS06"]] == ["35", "148"]
    assert [ugm3(x) for x in five["AS12"]] == ["9.3", "89"]
    for words in (
        f'EPA\'s air filters at {f["posted"]["sites"]} sites all read "non-detect" for lead.',
        f"puts {low} to {high} µg of lead on one of them for each liter a minute of pump flow",
        (
            f"The 6 southern runs put {south[0]} to {south[1]} µg at AS06, and the 4 northern "
            f"runs put {north[0]} to {north[1]} µg at AS01."
        ),
        (
            f"At 2 L/min that is {two[0]} to {two[1]} µg on one filter, and at 10 L/min "
            f"{ten[0]} to {ten[1]} µg."
        ),
        "On the southern paths, AS06 and AS12 get the most lead.",
        "On the northern paths, AS01, AS02, AS11 and AS09 get the most.",
        f"gets up to {as13[0]} µg on the southern paths and {as13[1]} µg on the northern ones",
        "EPA posted no filter result for AS14.",
        "As 5-minute means, they get 35 to 148 and 9.3 to 89 µg/m³.",
        "The sites are those where a run puts 0.1 µg or more on a filter, nearest first.",
        "Thus the filters can't choose between the paths, but they can test the release",
    ):
        assert words in text, words
