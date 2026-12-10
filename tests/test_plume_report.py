"""The plume-direction report (scenarios/.../postmortem/plume-direction).

These tests check the report's wind arithmetic and its measure of a path. They also check
that its tables and numbers are what its code makes from its saved data, and that its
README states those numbers. The site's page of the report has its own tests
(test_plume_page.py).

The report's code reads the monitor-placement brief's library, which needs matplotlib and
Pillow. Where they are not installed, the tests of the code are skipped.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import re
import sys
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest

from . import SCENARIO

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

FOLDER = SCENARIO / "postmortem" / "plume-direction"
#: The pressure levels (hPa) that the tracker asks for.
LEVELS = (1000, 975, 950, 925, 900, 850, 800, 700)
README = FOLDER / "README.md"
SCRIPTS = ("steer.py", "run_members.py", "measure.py", "station_skill.py", "report.py")


def flat(text: str) -> str:
    """Return text with its runs of white space made single spaces."""
    return " ".join(text.split())


# ---------------------------------------------------------------- with no extra packages


def test_reproduce_sh_runs_the_scripts_in_order() -> None:
    script = FOLDER / "reproduce.sh"
    assert os.access(script, os.X_OK)
    text = script.read_text(encoding="utf-8")
    assert "set -euo pipefail" in text
    places = [text.index(f'python3 "$D/{name}"') for name in SCRIPTS]
    assert places == sorted(places)
    for name in SCRIPTS:
        assert (FOLDER / name).is_file()


def test_the_readme_names_every_code_file() -> None:
    text = README.read_text(encoding="utf-8")
    names = sorted(p.name for p in FOLDER.glob("*.py"))
    assert len(names) == 11
    assert "The code is in eleven short files:" in text
    for name in names:
        assert f"\n- `{name}`: " in text, name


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
        import report_figures  # noqa: PLC0415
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
        "runs": run_members,
        "figures": report_figures,
    }


def _oklab_lightness(color: str) -> float:
    """Return the OKLab lightness, 0 to 100, of an sRGB color such as "#257de0".

    The matrices are those of the definition of OKLab (Ottosson 2020).

    References
    ----------
    Ottosson, B. (2020). A perceptual color space for image processing.
    https://bottosson.github.io/posts/oklab/
    """
    linear = []
    for i in (1, 3, 5):
        c = int(color[i : i + 2], 16) / 255
        linear.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = linear
    lms = (
        0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
        0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
        0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b,
    )
    l_, m_, s_ = (float(x ** (1 / 3)) for x in lms)
    return float(100 * (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_))


def test_the_agreement_classes_darken_in_even_steps(code: dict[str, ModuleType]) -> None:
    """Each blue of Figure 3 is about as distinct from the next as the others are (Dec. 10).

    Before, the top two classes differed by 9.7 points of lightness, and the others by 12
    to 14. So the 60% to 80% class and the 80% to 100% class were hard to tell apart.
    """
    lightness = [_oklab_lightness(c) for c in code["figures"].SHARES]
    steps = [a - b for a, b in itertools.pairwise(lightness)]
    assert all(12 <= step <= 14 for step in steps), steps


def test_every_figure_names_the_site_and_the_day_drawn(code: dict[str, ModuleType]) -> None:
    """The report's figures carry the note and credit line of the brief's (Dec. 10)."""
    figures = code["figures"]
    import brief_map  # noqa: PLC0415 - in the brief's folder, which plume_lib puts on the path
    import brief_runs  # noqa: PLC0415

    assert figures.NOTE == brief_runs.NOTE
    assert figures.CREDIT == brief_runs.CREDIT
    for drawn in (figures.DRAWN, brief_map.DRAWN, brief_runs.DRAWN):
        assert re.fullmatch(r"[A-Z][a-z]{2}\.? \d{1,2}, 2026", drawn), drawn
    # every figure goes through _save, which adds the two lines
    text = (FOLDER / "report_figures.py").read_text(encoding="utf-8")
    assert ".savefig(FIGURES" not in text
    assert text.count("    _save(fig, ") + text.count("    _save(\n        fig,") == 4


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
    for name, (ids, scheme) in steer.STATION_SETS.items():
        w = steer.weights(places, ids, scheme)
        assert saved["sets"][name]["scheme"] == scheme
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


def test_pooled_numbers_count_each_weather_source_once(code: dict[str, ModuleType]) -> None:
    pl = code["pl"]
    a = pl.Source("tracker|a", "A", "g", True, "same")
    b = pl.Source("tracker|b", "B", "g", True, "same")
    c = pl.Source("tracker|c", "C", "g")
    assert pl.source_weights([a, b, c]) == {
        "tracker|a": 0.25,
        "tracker|b": 0.25,
        "tracker|c": 0.5,
    }

    def runs(*paths: float) -> list[dict[str, Any]]:
        options = ("base", "briggs", "fine")
        pairs = zip(options, paths, strict=False)
        return [{"option": o, "rings": {"10": {"path": p}}} for o, p in pairs]

    # a and b share one weather source; the run on fine cells is not an option
    got = pl.pool(
        {"tracker|a": runs(200, 202), "tracker|b": runs(204, 206, 190), "tracker|c": runs(230)},
        [a, b, c],
    )
    assert got is not None
    assert (got["sources"], got["runs"]) == (2, 5)
    assert got["published"] == {"tracker|a": 200, "tracker|b": 204, "tracker|c": 230}
    assert (got["lowest"], got["highest"]) == (200, 230)
    # a source with no path at the ring adds no runs
    got = pl.pool(
        {"tracker|a": runs(200), "tracker|c": [{"option": "base", "rings": {"10": None}}]}, [a, c]
    )
    assert got is not None
    assert got["runs"] == 1


def test_the_sources_pool_only_analyzed_weather(code: dict[str, ModuleType]) -> None:
    pl, runs = code["pl"], code["runs"]
    pooled = [s for s in pl.SOURCES if s.pooled]
    assert {s.group for s in pooled} == {pl.ANALYZED, pl.AIRPORTS, pl.ALL_STATIONS}
    # no saved forecast is a source; the two maps are there only as published
    for s in pl.SOURCES:
        weather = s.key.split("|")[1]
        assert not weather.startswith(("fc_", "hy_fc")), s.key
        if s.group == pl.REFERENCE:
            assert not s.pooled, s.key
    only = {s.key: s.only for s in pl.SOURCES if s.only}
    assert only == {"tracker|saved_fc_site": "251"}
    assert "fc_hrrr" not in runs.weather_sources(pl.HERE)
    # the tracker on the HRRR analysis and HYSPLIT on ARL's archived HRRR share the HRRR
    hrrr = {s.key for s in pl.SOURCES if s.same_as == pl.HRRR}
    assert hrrr == {"tracker|now_hrrr0", "hysplit|hy_an"}
    # every pooled tracker source runs on a file of data/weather or one that steer.py makes
    steered = set(code["steer"].STEERED)
    for s in pooled:
        model, weather = s.key.split("|")
        if model == "tracker":
            assert weather.startswith("now_") or weather in steered, s.key
    assert runs.patches("now_hrrr0", "fine") == ["steps"]


def test_cells_at_gives_the_nearest_cell_and_its_neighbors(code: dict[str, ModuleType]) -> None:
    pl = code["pl"]
    lat, lon = np.arange(5.0), np.arange(4.0) * 2
    field = np.arange(20.0).reshape(5, 4)
    got = pl.cells_at(lon, lat, field, 2.2, 3.1)  # row 2, column 2 (lon 4)
    assert got == {"nearest": 10.0, "low": 5.0, "high": 15.0}
    # at a corner, the 3 by 3 cells are cut to those on the grid
    assert pl.cells_at(lon, lat, field, -5.0, -5.0) == {"nearest": 0.0, "low": 0.0, "high": 5.0}
    v = {
        "five_min": {"X": 2.0},
        "five_min_cells": {"X": {"nearest": 0.5, "low": 0.1, "high": 4.0}},
        "fine": {
            "five_min": {"X": 0.01},
            "five_min_cells": {"X": {"nearest": 0.02, "low": 0.0, "high": 0.3}},
        },
    }
    got = pl.readings_at(v, "X")
    assert (got["low"], got["high"]) == (0.01, 2.0)
    assert got["fine_box"] == [0.0, 0.3]
    assert pl.readings_at({**v, "fine": None}, "X")["low"] == 0.5


def test_measure_json_has_the_saved_runs(code: dict[str, ModuleType]) -> None:
    pl, measure = code["pl"], code["measure"]
    saved = json.loads((pl.DATA / "measure.json").read_text(encoding="utf-8"))
    by_name = {(r["model"], r["weather"], r["option"]): r["rings"] for r in saved}
    assert len(saved) == len(by_name) == 284
    only = {s.key: s.only for s in pl.SOURCES}
    runs = [
        r
        for r in (*measure.saved_runs(), measure.army_run())
        if f"{r.model}|{r.weather}" in only and only[f"{r.model}|{r.weather}"] in ("", r.option)
    ]
    # 25 HYSPLIT runs, the brief's 5 saved runs, the site's 9 a.m. map and the Army's map
    assert len(runs) == 32
    for run in runs:
        line = measure.ARMY_LINE if run.model == "army" else pl.LINE
        got = json.loads(json.dumps(pl.measure(run.lon, run.lat, run.field, line)))
        assert got == by_name[run.model, run.weather, run.option], run[:3]
    # the runs on finer cells change no physics, so the agreement maps leave them out
    kept = ["|".join(k) for k in by_name if k[2] not in pl.NOT_OPTIONS]
    assert len(kept) == 284 - 14
    with np.load(pl.DATA / "footprints.npz") as prints:
        assert sorted(prints.files) == sorted(["lat", "lon", *kept])


def test_the_army_zone_follows_the_site_outline(code: dict[str, ModuleType]) -> None:
    # The county names printed over the Army's map leave gaps in the zone. The site's outline
    # closes them, and so must Figure 3's. Before, a gap made a notch 2.5 miles deep.
    contourpy = pytest.importorskip("contourpy")
    pl = code["pl"]
    outlines = json.loads((SCENARIO / "army-final-maps" / "outlines.json").read_text())
    site = np.concatenate([np.array(line) for line in outlines["dep"]["zones"][0]["lines"]])
    with np.load(pl.DATA / "footprints.npz") as prints:
        drawn = prints["army|army_fc|ground5_26pct"].astype(float)
    (edge,) = contourpy.contour_generator(pl.GRID_LON, pl.GRID_LAT, drawn).lines(0.5)
    east = math.cos(math.radians(pl.bl.LAT0))
    for lon, lat in edge:
        if pl.bl.dist_brg(lat, lon)[0] < 10:  # the Army's plant marker hides the first miles
            continue
        km = np.hypot((site[:, 1] - lon) * east, site[:, 0] - lat).min() * pl.bl.KM_PER_DEG
        assert km / pl.bl.KM_PER_MI < 0.5, (lat, lon)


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
    # era5_levels.py filled the levels that Open-Meteo's archive leaves empty
    assert era5["__levels_from__"]["store"].startswith("https://storage.googleapis.com/")
    grid = next(v for k, v in era5.items() if not k.startswith("__") and isinstance(v, list))
    assert len(grid) == 25
    for answer in grid:
        hourly = answer["hourly"]
        for p in LEVELS:
            for name in ("wind_speed", "wind_direction", "geopotential_height"):
                assert None not in hourly[f"{name}_{p}hPa"], (name, p)
        # the levels' heights rise
        heights = [hourly[f"geopotential_height_{p}hPa"][15] for p in LEVELS]
        assert heights == sorted(heights)
    # a run with the site's settings also catches its one-minute steps, for the 5-minute peak
    assert runs.patches("now_era5", "base") == ["steps", "era5"]
    assert runs.patches("obsall_era5_turn", "briggs") == ["briggs", "era5"]
    assert runs.patches("now_hrrr0", "base") == ["steps"]
    assert runs.patches("now_hrrr0", "briggs") == ["briggs"]
    assert skill.url("era5").startswith("https://archive-api.open-meteo.com/v1/archive?")
    assert skill.url("era5").endswith("&models=era5")


def test_era5_levels_reads_blosc_and_lz4() -> None:
    sys.path.insert(0, str(FOLDER))
    try:
        import era5_levels as e5  # noqa: PLC0415
    finally:
        sys.path.remove(str(FOLDER))
    # "abc", then 9 bytes copied from 3 back (overlapping), then "XYZ" to end the block
    block = bytes([0x35]) + b"abc" + bytes([3, 0]) + bytes([0x30]) + b"XYZ"
    assert e5.lz4_block(block, 15) == b"abcabcabcabcXYZ"
    # a literal run of 15 or more takes extra length bytes
    long = bytes([0xF0, 5]) + bytes(range(20))
    assert e5.lz4_block(long, 20) == bytes(range(20))
    with pytest.raises(ValueError, match="LZ4 block"):
        e5.lz4_block(block, 16)
    values = np.arange(6, dtype="<f4")
    shuffled = values.view(np.uint8).reshape(6, 4).T.tobytes()  # Blosc's byte shuffle
    assert np.frombuffer(e5.unshuffle(shuffled, 4), "<f4").tolist() == values.tolist()
    # the store's rows run from 90° N, and its columns east from 0° in steps of 0.25°
    assert e5.cell(90.0, 0.0) == (0, 0)
    assert e5.cell(40.75, -91.25) == (197, 1075)
    assert set(LEVELS) <= set(e5.STORE_LEVELS)
    assert list(e5.STORE_LEVELS) == sorted(e5.STORE_LEVELS)


def test_the_noaa_analyses_answer_the_trackers_hrrr_requests() -> None:
    # analyses.py answers the tracker's own HRRR requests from NOAA's hour-0 files: so the
    # addresses are Open-Meteo's, and every reply is analyses.py's, not Open-Meteo's
    for key in ("hrrr0", "rap0"):
        data = json.loads((FOLDER / "data" / "weather" / f"now_{key}.json").read_text("utf-8"))
        asks = [k for k in data if not k.startswith("__")]
        assert sorted(asks) == sorted(data["__fetched__"]), key
        # the file says that its values are NOAA's, though its addresses are Open-Meteo's
        assert data["__made_from__"]["by"] == "analyses.py", key
        assert "NOAA's archive" in data["__made_from__"]["values"], key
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
    assert list(levels) == ["hrrr0", "rap0", "era5", "era5_vs"]
    for model, near in (("hrrr0", 80), ("rap0", 80), ("era5", 100)):
        want = {"levels": [*LEVELS], "near_ground_m": [near], "mixing_height": True}
        assert levels[model] == want, model
    assert "All three analyses have the eight levels and a mixing height." in text
    h, r = levels["era5_vs"]["hrrr0"], levels["era5_vs"]["rap0"]
    assert (
        f"On these levels, ERA5's directions at the plant differ from the HRRR's by "
        f"{h['median']:.1f}° in the median and by up to {h['largest']:.1f}°. They differ from "
        f"the RAP's by {r['median']:.1f}° in the median and by up to {r['largest']:.1f}°. The "
        f"levels' heights differ by {max(h['height'], r['height']):.1f} m or less."
    ) in text
    era5 = json.loads((FOLDER / "data" / "weather" / "now_era5.json").read_text(encoding="utf-8"))
    assert era5["__levels_from__"]["store"].endswith(".zarr-v3")
    models = numbers["skill"]["models"]
    analyses = {m: models[m] for m in ("hrrr0", "rap0", "era5")}
    airports = {m: v["airports"] for m, v in analyses.items()}
    assert round(max(abs(v["mean"]) for v in airports.values()), 1) == 2.8
    low = min(v["mean_abs"] for v in airports.values())
    high = max(v["mean_abs"] for v in airports.values())
    assert f"{low:.1f}° to {high:.1f}°" == "8.1° to 9.3°"
    assert f"{models['rtma']['airports']['mean_abs']:.1f}°" == "7.5°"
    plant = {m: v["near"]["mean"] for m, v in analyses.items()}
    assert min(plant.values()) > 0
    assert (round(min(plant.values())), round(max(plant.values()))) == (6, 14)
    # the HRRR has the smallest mean error, both at the airports and near the plant
    assert min(plant, key=lambda m: abs(plant[m])) == "hrrr0"
    assert min(airports, key=lambda m: abs(airports[m]["mean"])) == "hrrr0"
    assert round(models["rtma"]["near"]["mean"]) == 9
    assert (
        "At the 18 airports, the three analyses are within 2.8° of the reports on average, with "
        "mean absolute errors of 8.1° to 9.3°. RTMA's mean absolute error is 7.5°. At the five "
        "stations within 16 miles, every analysis is clockwise of the reports, by 6° to 14° on "
        "average. RTMA is clockwise by 9°."
    ) in text
    assert (
        "Near the plant, the HRRR has the smallest mean error: +6°, against +12° and +14°" in text
    )


def test_numbers_json_is_what_the_code_makes(numbers: dict[str, Any]) -> None:
    saved = json.loads((FOLDER / "numbers.json").read_text(encoding="utf-8"))
    assert numbers == saved


def test_the_readme_tables_are_what_the_code_makes(
    code: dict[str, ModuleType], numbers: dict[str, Any]
) -> None:
    report = code["report"]
    text = README.read_text(encoding="utf-8")
    assert report.fill(text, report.tables(numbers)) == text


def test_the_readme_states_the_numbers(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    deg = code["report"].deg
    text = flat(README.read_text(encoding="utf-8"))
    runs = numbers["runs"]
    assert f"A comparison of {runs['all']} model runs" in text
    assert runs == {
        "all": 284,
        "tracker": 238,
        "fine": 14,
        "tracker_saved": 6,
        "hysplit": 25,
        "army": 1,
        "tracker_sources": 14,
        "options": 17,
    }
    assert (
        f"This report runs the tracker on {runs['tracker_sources']} weather sources with "
        f"{runs['options']} model options each. It adds {runs['hysplit']} HYSPLIT runs, the "
        "brief's saved runs and the published maps of the site and the Army."
    ) in text
    sources = {k: deg(v["base"]["10"]) for k, v in numbers["sources"].items()}
    assert sources["tracker|saved_fc_site"] == "229°"
    assert sources["army|army_fc"] == "236°"
    analyses = ("tracker|now_hrrr0", "hysplit|hy_an", "tracker|now_era5", "tracker|now_rap0")
    assert [sources[k] for k in analyses] == ["213°", "216°", "222°", "227°"]
    assert (
        "The HRRR analysis gives 213°, HYSPLIT on NOAA's archived HRRR 216°, ERA5 222° and the "
        "RAP analysis 227°"
    ) in text
    hrrr = {numbers["sources"][k]["same_as"] for k in ("tracker|now_hrrr0", "hysplit|hy_an")}
    assert hrrr == {"hrrr"}
    pooled = numbers["pooled"]
    an, air, alls = pooled["analyzed"], pooled["airports"], pooled["all_stations"]
    assert (an["sources"], air["sources"], alls["sources"]) == (3, 3, 3)

    def spread(v: dict[str, Any]) -> str:
        each = sorted(v["published"].values())
        return f"{deg(each[0])} to {deg(each[-1])}"

    assert (spread(an), spread(air), spread(alls)) == (
        "213° to 227°",
        "223° to 226°",
        "219° to 221°",
    )
    assert (
        f"Turned to the three airports, they give {spread(air)}. Turned to the airports and the "
        f"two road stations, they give {spread(alls)}."
    ) in text
    assert (
        f"The analyses' published runs lie at {spread(an)}, and all their runs at "
        f"{deg(an['lowest'])} to {deg(an['highest'])}."
    ) in text
    shifts = numbers["options"]
    top = shifts["top502"]
    assert max(shifts.values(), key=lambda v: abs(v["median"])) is top
    assert f"a cloud top of 502 m moves it by {top['median']:.1f}°" in text
    assert f"moves it clockwise by {top['lowest']:.1f}° to {top['highest']:.0f}°" in text
    others = {k: v for k, v in shifts.items() if k != "top502"}
    biggest = max(others.values(), key=lambda v: abs(v["median"]))
    assert biggest is shifts["briggs"]
    assert f"move the path by {abs(biggest['median']):.1f}° or less in the median" in text
    still = ("emerson", "isc3", "calpuff", "lid", "mixed", "held", "noresid")
    assert all(shifts[o]["lowest"] == shifts[o]["highest"] == 0 for o in still)
    assert max(abs(shifts[o][e]) for o in ("aermod", "fine") for e in ("lowest", "highest")) <= 0.5
    assert "Finer cells move it by 0.5° or less" in text


def test_the_readme_states_the_single_tests(numbers: dict[str, Any]) -> None:
    text = flat(README.read_text(encoding="utf-8"))
    # the higher cloud top moves the HRRR's runs far more than ERA5's
    paths = {
        (r["weather"], r["option"]): r["rings"]["10"]["path"]
        for r in json.loads((FOLDER / "data" / "measure.json").read_text(encoding="utf-8"))
        if r["model"] == "tracker"
    }
    h, e = (
        [
            paths[w, "top502"] - paths[w, "base"]
            for w in (f"now_{b}", f"obs_{b}_turn", f"obsall_{b}_turn")
        ]
        for b in ("hrrr0", "era5")
    )
    assert (
        f"For the three pooled HRRR runs the shift is {min(h):.1f}° to {max(h):.1f}°, and for the "
        f"three ERA5 runs {min(e):.1f}° to {max(e):.1f}°."
    ) in text
    assert paths["now_hrrr0", "top502"] == 226.5
    assert "a top of 502 m moves the HRRR's path to 226.5°" in text
    # the weights of the three airports alone
    tri = numbers["sources"]["tracker|obstri_hrrr0_turn"]["base"]["10"]
    inv = numbers["sources"]["tracker|obs_hrrr0_turn"]["base"]["10"]
    assert round(tri - inv) == 6
    assert "The airports' weights alone move the HRRR's path by 6°." in text
    # the HRRR analysis and the brief's HRRR differ only in sunshine at these hours
    a = numbers["sources"]["tracker|now_hrrr0"]["base"]["10"]
    b = numbers["sources"]["tracker|an_hrrr"]["base"]["10"]
    assert abs(a - b) == pytest.approx(0.25)
    assert "The HRRR analysis and the brief's HRRR differ by 0.3° at 10 miles." in text
    assert "Yet the two HRRR runs differ by only 0.3° at 10 miles (Table 5)." in text
    # the report states no probability, and gives no percentiles of three or four sources
    body = text[: text.index("## Revision history")].replace("It gives no percentiles.", "")
    for words in ("more likely", "favor", "percentile"):
        assert words not in body, words


def test_the_readme_states_the_monitor_check(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    ugm3 = code["report"].ugm3
    text = flat(README.read_text(encoding="utf-8"))
    m = numbers["monitors"]
    assert m["limit_5min"] == numbers["epa"]["limit_5min"] == 0.0064
    assert m["sure"] == 3
    pooled = m["pooled"]
    assert pooled["runs"] == 10
    assert pooled["sees"]["edge"] == ["tracker|now_hrrr0"]
    assert pooled["sees"]["no"] == []
    runs = m["runs"]
    keys = [*pooled["sees"]["yes"], *pooled["sees"]["edge"]]
    north = sorted(k for k in keys if runs[k]["path"] >= 223)
    middle = sorted(k for k in keys if 216 <= runs[k]["path"] < 223)
    assert north == sorted(
        [
            "tracker|now_rap0",
            "tracker|obs_hrrr0_turn",
            "tracker|obs_rap0_turn",
            "tracker|obs_era5_turn",
        ]
    )
    assert len(middle) == 5
    assert "tracker|now_era5" in middle
    assert "hysplit|hy_an" in middle

    def two(x: float) -> str:
        return f"{float(f'{x:.2g}'):,.0f}"

    lows = {k: runs[k]["ratio"][0] for k in keys}
    assert (two(min(lows[k] for k in north)), two(max(lows[k] for k in north))) == (
        "2,200",
        "13,000",
    )
    assert (two(min(lows[k] for k in middle)), two(max(lows[k] for k in middle))) == ("13", "510")
    hrrr = runs["tracker|now_hrrr0"]
    assert hrrr["as01"]["fine"] < 0.001
    assert hrrr["as01"]["fine_nearest"] < 0.001
    assert two(hrrr["ratio"][1]) == "750"
    hy = runs["hysplit|hy_an"]
    assert ugm3(hy["as01"]["own"]) == "3.3"
    assert (two(hy["ratio"][0]), two(hy["ratio"][1])) == ("510", "540")

    def factor(k: str) -> float:
        a = runs[k]["as01"]
        return a["high"] / a["low"] if a["low"] > 0 else math.inf

    tracker = [k for k in keys if k.startswith("tracker|")]
    near = max(factor(k) for k in tracker if runs[k]["path"] >= 223)
    edge = min(factor(k) for k in tracker if runs[k]["path"] < 223)
    assert f"{near:.1f}" == "3.4"
    assert math.floor(edge) == 7
    assert [round(x) for x in m["five_over_hour"]] == [8, 12]
    sites = numbers["sites"]
    south = [*middle, "tracker|now_hrrr0"]

    def held(keys: list[str], site: str) -> list[str]:
        values = [sites[k]["ugm3"][site] for k in keys]
        return [ugm3(min(values)), ugm3(max(values))]

    assert held(south, "AS06") == ["6.0", "12"]
    assert held(south, "AS12") == ["0.21", "8.9"]
    assert held(north, "AS06") == ["0.60", "4.9"]
    for words in (
        "Then 9 of the 10 pooled runs put at least 13 times the detection limit at AS01",
        "The RAP and the airport turns put at least 2,200 times the limit there.",
        "leaves AS01 at the cloud's edge, from 0 to 750 times the limit",
        "On the tracker's paths at 223° or more, the four readings agree within a factor of 3.4.",
        "they differ by a factor of 7 or more",
        "HYSPLIT on ARL's archived HRRR puts 3.3 µg/m³ there, 510 to 540 times the limit.",
        "On the paths at 223° to 227°, it must be at least 2,200 to 13,000 times smaller",
        "On the paths at 216° to 222°, it must be at least 13 to 510 times smaller.",
        "At three sigma, each ratio is a third as large.",
        'in the datasheet\'s words "interference free one sigma detection limits."',
        "the highest 5-minute mean is 8 to 12 times the highest hourly mean",
        "AS06 gets 6.0 to 12 µg/m³ as an hourly mean, and AS12 0.21 to 8.9.",
        "On the paths at 223° or more, AS06 gets 0.60 to 4.9 µg/m³.",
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
    runs = numbers["monitors"]["runs"]
    south = sorted(t["site"] for k, t in top.items() if runs[k]["path"] < 223)
    north = {k: t["site"] for k, t in top.items() if runs[k]["path"] >= 223}
    assert south == ["AS06"] * 6
    assert north == {
        "tracker|now_rap0": "AS01",
        "tracker|obs_hrrr0_turn": "AS01",
        "tracker|obs_rap0_turn": "AS01",
        "tracker|obs_era5_turn": "AS13",
    }
    assert all(sites[t["site"]]["posted"] == ["NON DETECT"] for t in top.values())
    low, high = (ugm3(x) for x in f["top_range"])
    assert (low, high) == ("0.27", "0.73")
    two = [ugm3(x * 2) for x in f["top_range"]]
    ten = [ugm3(x * 10) for x in f["top_range"]]
    assert (two, ten) == (["0.54", "1.5"], ["2.7", "7.3"])
    assert sites["AS14"]["posted"] is None
    for words in (
        f'EPA\'s air filters at {f["posted"]["sites"]} sites all read "non-detect" for lead.',
        f"Every pooled run puts {low} to {high} µg of lead on one of them for each liter a minute",
        f"It puts {low} to {high} µg there for each liter a minute of flow.",
        (
            f"At 2 L/min that is {two[0]} to {two[1]} µg on one filter, and at 10 L/min "
            f"{ten[0]} to {ten[1]} µg."
        ),
        "The runs at 222° or less put the most at AS06.",
        "The runs at 223° or more put it at AS01, or at AS13 for ERA5 turned to the airports.",
        "EPA posted no filter result for AS14.",
        "The sites are those where a run puts 0.1 µg or more on a filter, nearest first.",
        "They can't choose between the paths, but they can test the release on either one.",
    ):
        assert words in text, words


def test_the_plain_english_section_states_the_numbers(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    deg = code["report"].deg
    text = flat(README.read_text(encoding="utf-8"))
    start, end = text.index("## In plain English"), text.index("## Abstract")
    assert start < end
    plain = text[start:end]
    published = numbers["pooled"]["analyzed"]["published"].values()
    low, high = min(published), max(published)
    # two straight paths from the source, 10 miles out
    apart = 2 * 10 * math.sin(math.radians(high - low) / 2)
    site = numbers["sources"]["tracker|saved_fc_site"]["base"]["10"]
    near = {m: numbers["skill"]["models"][m]["near"]["mean"] for m in ("hrrr0", "rap0", "era5")}
    assert min(near.values()) > 0
    order = sorted(near, key=lambda m: near[m])
    assert order[0] == "hrrr0"
    hrrr, *others = (round(near[m]) for m in order)
    paths = {
        (r["weather"], r["option"]): r["rings"]["10"]["path"]
        for r in json.loads((FOLDER / "data" / "measure.json").read_text(encoding="utf-8"))
        if r["model"] == "tracker"
    }
    sees = numbers["monitors"]["pooled"]["sees"]
    assert numbers["monitors"]["pooled"]["runs"] == 1 + len(sees["yes"]) == 10
    assert sees["edge"] == ["tracker|now_hrrr0"]
    least = min(numbers["monitors"]["runs"][k]["ratio"][0] for k in sees["yes"])
    for words in (
        f"So this report compares {numbers['runs']['all']} computer model runs of the cloud.",
        f"The weather records send the cloud toward {deg(low)} to {deg(high)},",
        f"The site's own map that morning showed {deg(site)}.",
        f"the paths at {deg(low)} and {deg(high)} are about {apart:.1f} miles apart.",
        f"the HRRR's the least: by {hrrr}°, against {others[0]}° and {others[1]}°.",
        f"would turn the HRRR's path to {paths['now_hrrr0', 'top502']}°, toward the monitors.",
        f"On 9 of the 10, the nearest monitor, AS01, gets at least {least:.0f} times",
        f"on the air filters at {numbers['filters']['posted']['sites']} sites.",
        "Two of them, 4 miles apart, differ by 50° to 70°.",
        "from 3.6 to 27 miles out.",
        "Follow official instructions.",
    ):
        assert words in plain, words
    # the plain words round the report's own
    for words in (
        "are 4.1 miles apart, and differ by 50° to 70°",
        "AS01 to AS04, on a line from 3.6 to 27.3",
        "Cloud top 502 m, not 251 m",
    ):
        assert words in text, words


def test_the_readme_says_every_record_passes_south_of_the_monitors(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    """With the published settings, each record's path lies south of the monitors and the map.

    Only runs with the 502 m top reach 230°, so the README can say so plainly.
    """
    pl, report = code["pl"], code["report"]
    deg = report.deg
    text = flat(README.read_text(encoding="utf-8"))
    sites = pl.epa_sites()
    xact = [float(pl.bl.dist_brg(*sites[x])[1]) for x in pl.XACT]
    assert (deg(min(xact)), deg(max(xact))) == ("232°", "235°")
    runs = json.loads((FOLDER / "data" / "measure.json").read_text(encoding="utf-8"))
    pooled = numbers["pooled"]
    keys = {k for g in pooled.values() for k in g["published"]}
    assert len(keys) == 10
    site = numbers["sources"]["tracker|saved_fc_site"]["base"]
    for key in keys:
        base = numbers["sources"][key]["base"]
        assert set(base) == set(site) == {"3", "5", "10", "20"}
        for ring, path in base.items():
            assert path < site[ring] < min(xact), (key, ring)
            assert path < 228, (key, ring)
    # each line of evidence of Table 10, at 10 miles
    lines = [numbers["sources"][k]["base"]["10"] for _, ks, *_ in report.EVIDENCE for k in ks]
    assert (deg(min(lines)), deg(max(lines))) == ("213°", "229°")
    assert max(lines) < min(xact)
    # all the pooled runs, and the four that reach 230° at 10 miles
    pool = [
        r
        for r in runs
        if f"{r['model']}|{r['weather']}" in keys and r["option"] not in pl.NOT_OPTIONS
    ]
    assert len(pool) == sum(g["runs"] for g in pooled.values()) == 178
    high = [r for r in pool if r["rings"]["10"]["path"] >= 230]
    assert len(high) == 4
    assert {r["option"] for r in high} == {"top502"}
    finer = [r for r in runs if f"{r['model']}|{r['weather']}" in keys and r not in pool]
    assert finer
    assert all(r["rings"]["10"]["path"] < 230 for r in finer)
    for words in (
        (
            "With the published settings, every record and each turn to the stations puts the "
            "cloud's path south of EPA's monitors. The monitors lie at 232° to 235°, and these "
            "paths stay below 228° from 3 to 20 miles out. Of the 178 runs that the report "
            "pools from these records, only four reach 230° at 10 miles. All four assume a "
            "cloud twice as high. But a cloud is wide,"
        ),
        "The records all put the path south of the monitors, but they disagree on how far.",
        (
            "Analyses of that morning's weather all send it farther south, toward 213° to "
            "227°, and south of EPA's continuous lead monitors at 232° to 235°."
        ),
        "Of the 178 pooled runs, only four reach 230° at 10 miles, and all four have that top.",
        "All four paths pass south of EPA's continuous monitors, which lie at 232° to 235°.",
        "All three put the path south of the site's map and of the monitors,",
        (
            "So every line of evidence in Table 10 puts the path south of the monitors, at "
            "213° to 229°."
        ),
    ):
        assert words in text, words


def test_the_readme_says_no_wind_data_from_the_plant_is_public() -> None:
    """The report says no wind data from the plant is public yet, not that no one measured it."""
    body = flat(README.read_text(encoding="utf-8"))
    body = body[: body.index("## Revision history")].lower()
    said = "no publicly released wind data from the plant is available at this time"
    assert body.count(said) == 2
    for words in (
        "no one measured",
        "no station measured",
        "no wind measurement",
        "measured the wind",
    ):
        assert words not in body, words


def test_the_readme_says_news_and_video_support_the_release_point() -> None:
    """News reports and video support the release point; the permit EPA posted redacts it."""
    body = flat(README.read_text(encoding="utf-8"))
    body = body[: body.index("## Revision history")].lower()
    assert "official source" not in body
    assert body.count("news reports and video support the release point") == 3
    assert "news reports and video that the brief cites support that place" in body
    assert "the permit application that epa posted redacts it" in body


def test_the_readme_states_what_as02_to_as04_test(
    numbers: dict[str, Any], code: dict[str, ModuleType]
) -> None:
    deg, ugm3, pl = code["report"].deg, code["report"].ugm3, code["pl"]
    text = flat(README.read_text(encoding="utf-8"))
    m, epa = numbers["monitors"], numbers["epa"]
    limit, runs = m["limit_5min"], m["runs"]
    pooled = [*m["pooled"]["sees"]["yes"], *m["pooled"]["sees"]["edge"]]
    assert len(pooled) == m["pooled"]["runs"] == 10
    # the lowest and the highest reading at the best placed of AS02 to AS04
    low = {k: max(r[0] for r in runs[k]["far"].values()) / limit for k in pooled}
    high = {k: max(r[1] for r in runs[k]["far"].values()) / limit for k in pooled}
    assert all(runs[k]["as02_04"] == max(r[1] for r in runs[k]["far"].values()) for k in pooled)
    tested = sorted(k for k in pooled if low[k] >= m["sure"])
    assert tested == sorted(["hysplit|hy_an", *(k for k in pooled if runs[k]["path"] >= 222)])
    south = [k for k in pooled if k not in tested]
    assert all(k.startswith("tracker|") for k in south)
    paths = sorted(runs[k]["path"] for k in south)
    assert (deg(paths[0]), deg(paths[-1])) == ("213°", "221°")
    assert math.floor(min(low[k] for k in tested)) == 26
    assert f"{max(high[k] for k in south):.1f}" == "3.2"
    assert high["tracker|now_hrrr0"] < 0.001
    sites = pl.epa_sites()
    miles = [f"{float(pl.bl.dist_brg(*sites[x])[0]):.1f}" for x in pl.XACT[1:]]
    assert miles == ["11.8", "19.1", "27.3"]
    posted = [epa[x]["highest"] for x in pl.XACT[1:]]
    assert [ugm3(x) for x in posted] == ["0.0043", "0.0043", "0.010"]
    assert (f"{min(posted) / limit:.1f}", f"{max(posted) / limit:.1f}") == ("0.7", "1.6")
    assert ugm3(epa["AS04"]["highest_before"]) == "0.0063"
    for words in (
        "6. **AS01 tests the paths, if the release point holds.**",
        (
            "AS02 to AS04, 11.8 to 27.3 miles out, test only HYSPLIT's path and the paths at "
            "222° or more (Table 7). The tracker's other paths, at 213° to 221°, pass south of "
            "them, so only AS01 tests those."
        ),
        (
            "AS02 to AS04 lie 11.8, 19.1 and 27.3 miles out. On HYSPLIT's path and the paths at "
            "222° or more, one of them gets at least 26 times the limit in its lowest reading."
        ),
        (
            "On the tracker's paths at 213° to 221°, the cloud passes south of them, and none "
            "gets more than 3.2 times the limit."
        ),
        (
            "EPA's highest posted readings at AS02 to AS04 were 0.0043, 0.0043 and 0.010 µg/m³, "
            "0.7 to 1.6 times the limit. AS04 had read 0.0063 µg/m³ before the blast."
        ),
        "AS01 gives a separate test, if the release point holds.",
        "AS02 to AS04 test only HYSPLIT's path and the paths at 222° or more. EPA's air filters",
    ):
        assert words in text, words
    assert "EPA's continuous monitors test the paths" not in text
