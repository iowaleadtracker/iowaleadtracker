"""Tests for the HYSPLIT rerun tools: the CONTROL deposition switch and the scorer."""

from __future__ import annotations

import math
import struct
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import hysplit_control  # noqa: E402
import score_hysplit  # noqa: E402

BACKTEST = ROOT / "validation" / "hysplit-backtest" / "inputs"
CONTROLS = [
    *sorted(ROOT.glob("validation/hysplit-backtest/**/*.CONTROL")),
    ROOT / "scenarios" / "iowa-aap-lead-azide" / "hysplit-archived" / "CONTROL",
]
#: The inputs with the speeds of ISC3, CALPUFF and AERMOD.
REGULATORY = [
    p for p in sorted(BACKTEST.glob("*.CONTROL")) if not p.stem.endswith(("zhang", "emerson"))
]


@pytest.mark.parametrize("path", CONTROLS, ids=lambda p: p.name)
@pytest.mark.parametrize("mode", ["resistance", "settling"])
def test_every_input_switches_only_its_deposition_lines(path: Path, mode: str) -> None:
    """Every HYSPLIT input in the repository parses, and only line 28 of each size changes."""
    text = path.read_text()
    new = hysplit_control.set_deposition(text, mode)
    old_lines, new_lines = text.split("\n"), new.split("\n")
    changed = [k for k, (a, b) in enumerate(zip(old_lines, new_lines, strict=True)) if a != b]
    rows = hysplit_control.deposition_lines(old_lines)
    assert changed == rows
    assert all(new_lines[k] == hysplit_control.DEPOSITION[mode] for k in rows)
    # the tool keeps each size's particle line, just above: HYSPLIT works out settling from it
    assert all(len(new_lines[k - 1].split()) == 3 for k in rows)


@pytest.mark.parametrize("path", REGULATORY, ids=lambda p: p.name)
def test_regulatory_inputs_change_only_the_speeds(path: Path) -> None:
    """Each regulatory scheme's input is its day's Zhang input with other deposition speeds."""
    day, scheme = path.stem.rsplit("-", 1)
    zhang = (BACKTEST / f"{day}-zhang.CONTROL").read_text().split("\n")
    lines = path.read_text().split("\n")
    changed = [k for k, (a, b) in enumerate(zip(zhang, lines, strict=True)) if a != b]
    assert changed == hysplit_control.deposition_lines(lines)
    # the same speeds on each day: the scheme's speeds at the 5 m/s reference wind
    first = (BACKTEST / f"2026-11-19-noon-{scheme}.CONTROL").read_text().split("\n")
    assert [lines[k] for k in changed] == [first[k] for k in changed]


def test_fixed_keeps_the_file() -> None:
    """``fixed`` leaves a file as it is."""
    text = (BACKTEST / "2026-11-19-6pm-zhang.CONTROL").read_text()
    assert hysplit_control.set_deposition(text, "fixed") == text


def test_rejects_a_file_without_a_deposition_block() -> None:
    """The tool refuses a truncated file and does not rewrite half of it."""
    text = (BACKTEST / "2026-11-19-6pm-zhang.CONTROL").read_text()
    with pytest.raises(ValueError, match="deposition block"):
        hysplit_control.set_deposition("\n".join(text.split("\n")[:-4]), "resistance")


def test_command_line_writes_a_copy(tmp_path: Path) -> None:
    """``--out`` writes the rewritten file and leaves the input alone."""
    src = BACKTEST / "2026-11-23-noon-emerson.CONTROL"
    out = tmp_path / "CONTROL"
    hysplit_control.main(["--deposition", "resistance", str(src), "--out", str(out)])
    assert out.read_text().count("0.0 1.0 0.0 0.0 0.0") == 4
    assert "0.001061 0.0 0.0 0.0 0.0" in src.read_text()


def _record(body: bytes) -> bytes:
    n = struct.pack(">i", len(body))
    return n + body + n


def _cdump(path: Path, grid: tuple[int, int, float, float, float], hours: list[Any]) -> None:
    """Write a concentration file in HYSPLIT's packed format: two pollutants, levels 0 and 10.

    ``hours`` holds the cells of both levels for each hour after 18 UTC on Nov. 23, 2026,
    as {level: [(row, col, value), ...]}. The function splits each value evenly between the
    two pollutants.
    """
    nlat, nlon, d, lat0, lon0 = grid
    out = [_record(b"HRRR" + struct.pack(">5i", 26, 11, 23, 18, 0) + struct.pack(">2i", 2, 1))]
    out += [_record(struct.pack(">4i", 0, 0, 0, 0)) for _ in range(2)]
    out.append(_record(struct.pack(">2i4f", nlat, nlon, d, d, lat0, lon0)))
    out.append(_record(struct.pack(">3i", 2, 0, 10)))
    out.append(_record(struct.pack(">i", 2) + b"P001P002"))
    for h, cells in enumerate(hours):
        out.append(_record(struct.pack(">6i", 26, 11, 23, 18 + h, 0, 0)))
        out.append(_record(struct.pack(">6i", 26, 11, 23, 19 + h, 0, 0)))
        for name in (b"P001", b"P002"):
            for level in (0, 10):
                rows = cells.get(level, [])
                body = name + struct.pack(">2i", level, len(rows))
                body += b"".join(struct.pack(">2hf", c + 1, r + 1, v / 2) for r, c, v in rows)
                out.append(_record(body))
    path.write_bytes(b"".join(out))


def _map() -> dict[str, Any]:
    """Return a 0.01 degree map grid, 101 cells a side, centered on the release point."""
    lat, lon, n, d = 40.8255, -91.2665, 101, 0.01
    return {
        "grid": {
            "north": lat + n * d / 2,
            "south": lat - n * d / 2,
            "west": lon - n * d / 2,
            "east": lon + n * d / 2,
            "ny": n,
            "nx": n,
            "dx": d * 111195.0,
        },
        "meta": {"lat": lat, "lon": lon},
    }


def test_scores_a_synthetic_run(tmp_path: Path) -> None:
    """Peaks, zones and the deposited lead come out of a known cdump as they went in."""
    control = (BACKTEST / "2026-11-23-noon-zhang.CONTROL").read_text()
    (tmp_path / "CONTROL").write_text(control)  # two release points: one line, scale 1
    lat, lon, d = 40.8255, -91.2665, 0.01
    n = 201  # HYSPLIT's grid: 0.01 degrees, centered on the plant too
    grid = (n, n, d, lat - 100 * d, lon - 100 * d)
    c, east = 100, 100 + 30  # the plant's cell, and one 30 cells (about 25 km) east
    air = 40e-9  # kg/m3, above PAC-1
    ground = 100 * score_hysplit.fs.KG_M2_PER_UG_FT2 * 2  # twice the 100 ug/ft2 level
    hours = [
        {10: [(c, c, air)], 0: [(c, c, ground / 2)]},
        {10: [(c, east, air / 2)], 0: [(c, c, ground / 2)]},  # under PAC-1 out there
        {10: [(c, east, 2 * air)]},
        {10: [(c, c, air / 4)]},
        {10: [(c, c, 3 * air)], 0: [(c, east, ground)]},
    ]
    _cdump(tmp_path / "cdump", grid, hours)
    m = score_hysplit.metrics(_map(), tmp_path)
    km_lon = 111.195 * math.cos(math.radians(lat))
    far = math.hypot(30 * d * km_lon, 0) / score_hysplit.fs.MI
    assert m[:4] == pytest.approx([40, 20, 80, 120], rel=1e-6)
    assert m[4] == pytest.approx(far, rel=0.02)  # PAC-1 reached 25 km east in hour 3
    assert m[5:7] == pytest.approx([far, far], rel=0.02)  # the ground there after 5 hours
    cell = (d * 111195.0) ** 2
    kg = 2 * ground * cell * (math.cos(math.radians(lat)))
    assert m[8] == pytest.approx(kg / score_hysplit.fs.KG_PER_LB, rel=1e-4)
    assert np.isfinite(m).all()
