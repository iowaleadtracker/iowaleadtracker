"""The page data: how the model encodes fields and embeds them safely in the HTML."""

import base64
import json
import math
import zlib
from pathlib import Path

import numpy as np
import pytest

import puff_dispersal as puff
from dispersal.output import (
    gdas1_files,
    hysplit_files,
    hysplit_overlay,
    load_template,
    pack,
    write_html,
)

LS, PS = chr(0x2028), chr(0x2029)  # JavaScript line terminators


def unpack(packed: dict) -> np.ndarray:
    """Decode a packed field the way the page does (template.html qToLog)."""
    q = np.frombuffer(zlib.decompress(base64.b64decode(packed["data"])), np.uint8)
    lo, hi = packed["lo"], packed["hi"]
    return np.where(q > 0, 10 ** (lo + (q.astype(float) - 1) / 254 * (hi - lo)), 0.0)


def test_pack_round_trip_within_quantization() -> None:
    rng = np.random.default_rng(0)
    arr = 10 ** rng.uniform(-12, -3, size=(4, 30, 40))
    arr[0, 0, :5] = 0.0
    packed = pack(arr, decades=9)
    back = unpack(packed).reshape(arr.shape)
    shown = arr >= packed["max"] / 10**9
    step = 9 / 254  # decades per level
    assert np.all(np.abs(np.log10(back[shown]) - np.log10(arr[shown])) <= step / 2 + 1e-12)
    assert np.all(back[~shown] == 0.0)
    assert packed["max"] == pytest.approx(float(np.max(arr)))
    assert packed["hi"] == pytest.approx(math.log10(float(np.max(arr))))


def test_pack_empty_field() -> None:
    packed = pack(np.zeros((2, 3, 4)))
    assert packed["max"] == 0.0
    assert not unpack(packed).any()


def test_write_html_cannot_be_broken_out_of(tmp_path: Path) -> None:
    """No string in the data can close the <script> element or split a JS line."""
    nasty = f"</script><script>alert(1)</script> & {LS} {PS}"
    payload = {"meta": {"title": nasty}, "_arrays": {"x": 1}}
    out = tmp_path / "map.html"
    write_html(payload, out)
    page = out.read_text(encoding="utf-8")
    assert "<script>alert(1)" not in page
    assert LS not in page
    assert PS not in page
    assert "_arrays" not in page
    start = page.index("const DATA = ") + len("const DATA = ")
    data, _ = json.JSONDecoder().raw_decode(page, start)
    assert data["meta"]["title"] == nasty


def test_template_has_one_data_slot() -> None:
    assert load_template().count("/*__DATA__*/null") == 1


def test_hysplit_control_is_consistent() -> None:
    a = puff.parse_args(
        ["--lat", "40.8", "--lon", "-91.3", "--time", "2026-11-23T18:00Z", "--explosive-mass", "1t"]
    )
    grid = {"dx": 600.0, "north": 41.5, "south": 40.0, "east": -90.0, "west": -92.5}
    bins = [{"frac": 0.5, "d": 1e-6, "rho": 9500.0}, {"frac": 0.5, "d": 1e-5, "rho": 9500.0}]
    files = hysplit_files(a, bins, grid)
    lines = files["CONTROL"].splitlines()
    assert lines[0] == "26 11 23 18 00"
    assert lines[1] == "2"  # a vertical line source: two starting heights
    assert set(files) == {"CONTROL", "SETUP.CFG", "README.txt"}
    assert gdas1_files(a.start, 24) == ["gdas1.nov26.w4"]
    # rain washout for each particle size: the User's Guide's suggested values (S314)
    assert lines.count("0.0 8.0E-05 8.0E-05") == len(bins)
    assert not any("4.0E+04" in line for line in lines)


def _overlay_file(tmp_path: Path) -> Path:
    """Write a small saved HYSPLIT run: 2 hours on a 5 x 6 grid, one cell filled each hour."""
    lat, lon = 40.0 + 0.1 * np.arange(5), -92.0 + 0.1 * np.arange(6)
    air, dep = np.zeros((2, 5, 6), np.float32), np.zeros((2, 5, 6), np.float32)
    air[0, 2, 3], air[1, 3, 4] = 8.0, 4.0
    dep[0, 2, 3] = 1.0
    dep[1] = dep[0]
    dep[1, 3, 4] += 0.5
    path = tmp_path / "overlay.npz"
    np.savez_compressed(
        path,
        lat=lat,
        lon=lon,
        air=air,
        dep=dep,
        released_kg=np.float64(100.0),
        start_utc=np.array("2026-11-25T15:00"),
    )
    return path


def test_hysplit_overlay_lands_on_the_map_grid_scaled(tmp_path: Path) -> None:
    """The overlay reads values at the map's cell centers and scales them by the mass released."""
    import datetime as dt  # noqa: PLC0415

    start = dt.datetime(2026, 11, 25, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))
    rows = np.array([40.4, 40.2, 40.25, 39.0])  # north to south, as map rows run; one outside
    cols = np.array([-91.7, -91.65, -91.0])  # the filled cell, halfway to the next, outside
    fields, note = hysplit_overlay(_overlay_file(tmp_path), start, 2, 25.0, (rows, cols))
    conc, dep = fields["hy_conc"], fields["hy_dep"]
    assert conc.shape == dep.shape == (2, 4, 3)
    assert (note["file"], note["scaledBy"], note["releasedKg"]) == ("overlay.npz", 0.25, 100.0)
    # each hour's highest value on the map, for the panel beside the HYSPLIT view
    assert note["airMax"] == pytest.approx([float(np.max(conc[0])), float(np.max(conc[1]))])
    assert note["depMax"] == pytest.approx([float(np.max(dep[0])), float(np.max(dep[1]))])
    assert note["airMax"][0] == pytest.approx(8.0 * 0.25)
    assert conc[0, 1, 0] == pytest.approx(8.0 * 0.25)  # on the filled cell, a quarter of the mass
    assert conc[0, 1, 1] == pytest.approx(8.0 * 0.25 / 2)  # halfway to an empty cell
    assert conc[0, 2, 0] == pytest.approx(8.0 * 0.25 / 2)  # halfway between rows
    assert conc[0, 0, 0] == 0.0
    assert float(np.max(conc[:, 3, :])) == 0.0  # a row south of HYSPLIT's grid
    assert float(np.max(conc[:, :, 2])) == 0.0  # a column east of it
    assert dep[1, 1, 0] == pytest.approx(1.0 * 0.25)  # deposition stays where it fell


def test_hysplit_overlay_refuses_another_release(tmp_path: Path) -> None:
    import datetime as dt  # noqa: PLC0415

    path = _overlay_file(tmp_path)
    grid = (np.array([40.2]), np.array([-91.7]))
    utc = dt.timezone.utc
    with pytest.raises(ValueError, match="release at 2026-11-25T15:00 UTC, not"):
        hysplit_overlay(path, dt.datetime(2026, 11, 25, 16, 0, tzinfo=utc), 2, 25.0, grid)
    with pytest.raises(ValueError, match="covers 2 hours"):
        hysplit_overlay(path, dt.datetime(2026, 11, 25, 15, 0, tzinfo=utc), 3, 25.0, grid)


def test_saved_hysplit_cells_sit_between_the_cells_they_average() -> None:
    """make_overlay.py averages HYSPLIT's output 2 x 2; each value belongs midway between."""
    import importlib.util  # noqa: PLC0415

    folder = Path(__file__).resolve().parents[1] / "scenarios/iowa-aap-lead-azide/hysplit-archived"
    spec = importlib.util.spec_from_file_location("make_overlay", folder / "make_overlay.py")
    assert spec is not None
    assert spec.loader is not None
    mo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mo)
    # nodes 0.003 apart from 38.0: blocks of nodes (0, 1), (2, 3), (4, 5)
    assert mo.centers(38.0, 0.003, 3) == pytest.approx([38.0015, 38.0075, 38.0135])
    c = mo.control(folder)
    with np.load(folder / "overlay_0900.npz") as z:
        for first, origin in ((z["lat"][0], c["south"]), (z["lon"][0], c["west"])):
            nodes = (float(first) - origin) / c["dx"]  # the saved file's first cell, in nodes
            assert nodes % mo.BLOCK == pytest.approx((mo.BLOCK - 1) / 2, abs=1e-6)
