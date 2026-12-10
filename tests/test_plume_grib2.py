"""The plume report's GRIB2 reader (scenarios/.../postmortem/plume-direction/grib2.py).

The report reads NOAA's HRRR, RAP, RTMA and MRMS analyses with its own small reader. These
tests make GRIB2 messages here, with known values, and check that the reader gets the
values back. They cover each packing that the archives use, the bit map, the two grids
and the turn of grid winds to east and north. They also check how ``analyses.py`` finds a
field's bytes in a file's ``.idx`` list. The tests need no network.

References
----------
WMO, 2019: Manual on Codes, Volume I.2 (WMO-No. 306), FM 92 GRIB edition 2.
"""

from __future__ import annotations

import io
import math
import struct
import sys
from typing import TYPE_CHECKING

import numpy as np
import pytest

from . import SCENARIO

if TYPE_CHECKING:
    from types import ModuleType

FOLDER = SCENARIO / "postmortem" / "plume-direction"
#: The HRRR's Lambert grid, as its files give it.
HRRR_NX, HRRR_NY = 1799, 1059
HRRR = {
    "lat1": 21.138123,
    "lon1": 237.280472,
    "dx": 3000.0,
    "lov": 262.5,
    "latin": 38.5,
}
#: The HRRR grid's last point, as NOAA gives it for this grid (47.8422 N, 60.9172 W).
HRRR_LAST = (47.8422, -60.9172)


@pytest.fixture(scope="module")
def g2() -> ModuleType:
    """Import the reader from its folder."""
    pytest.importorskip("PIL")
    sys.path.insert(0, str(FOLDER))
    try:
        import grib2  # noqa: PLC0415
    finally:
        sys.path.remove(str(FOLDER))
    return grib2


# ---------------------------------------------------------------- writing GRIB2 here


def pack(values: list[tuple[int, int]]) -> bytes:
    """Return values of the given bits each, one after the other, padded to a whole byte."""
    bits = "".join(format(v, f"0{n}b") if n else "" for v, n in values)
    bits += "0" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits) // 8, "big") if bits else b""


def signed(value: int, size: int) -> bytes:
    """Return a GRIB2 signed integer: the first bit is the sign."""
    return ((1 << (8 * size - 1)) | -value if value < 0 else value).to_bytes(size, "big")


def section(number: int, body: bytes) -> bytes:
    return (5 + len(body)).to_bytes(4, "big") + bytes([number]) + body


def latlon_grid(nx: int, ny: int, lat1: float, lon1: float, step: float, scan: int) -> bytes:
    """Return a section 3 for a latitude-longitude grid (template 3.0), in micro-degrees."""
    body = bytes([0]) + (nx * ny).to_bytes(4, "big") + bytes(2) + (0).to_bytes(2, "big")
    body += bytes([6]) + bytes(15)  # shape 6: a sphere of 6371229 m
    body += nx.to_bytes(4, "big") + ny.to_bytes(4, "big")
    body += (0).to_bytes(4, "big") + (0xFFFFFFFF).to_bytes(4, "big")  # unit: 1e-6 degree
    micro = round(step * 1e6)
    body += signed(round(lat1 * 1e6), 4) + signed(round(lon1 * 1e6), 4) + bytes([0x30])
    body += bytes(8) + micro.to_bytes(4, "big") + micro.to_bytes(4, "big") + bytes([scan])
    return section(3, body)


def lambert_grid(flags: int) -> bytes:
    """Return a section 3 for the HRRR's Lambert grid (template 3.30)."""
    g = HRRR
    body = bytes([0]) + (HRRR_NX * HRRR_NY).to_bytes(4, "big") + bytes(2)
    body += (30).to_bytes(2, "big") + bytes([6]) + bytes(15)
    body += HRRR_NX.to_bytes(4, "big") + HRRR_NY.to_bytes(4, "big")
    body += signed(round(g["lat1"] * 1e6), 4) + signed(round(g["lon1"] * 1e6), 4)
    body += bytes([flags]) + signed(round(g["latin"] * 1e6), 4)
    body += signed(round(g["lov"] * 1e6), 4)
    dx = round(g["dx"] * 1e3).to_bytes(4, "big")
    body += dx + dx + bytes([0, 0x40])
    body += signed(round(g["latin"] * 1e6), 4) * 2 + bytes(8)
    return section(3, body)


def product(category: int, number: int) -> bytes:
    return section(4, bytes(2) + bytes(2) + bytes([category, number]) + bytes(23))


def message(grid: bytes, rep: bytes, data: bytes, bitmap: bytes | None = None) -> bytes:
    """Return one GRIB2 message (discipline 0) with one field of category 2, number 2."""
    sec6 = section(6, bytes([255]) if bitmap is None else bytes([0]) + bitmap)
    body = section(1, bytes(16)) + grid + product(2, 2) + rep + sec6 + section(7, data)
    size = 16 + len(body) + 4
    return b"GRIB" + bytes(2) + bytes([0, 2]) + size.to_bytes(8, "big") + body + b"7777"


def rep_head(template: int, count: int, ref: float, e: int, d: int, nbits: int) -> bytes:
    """Return the first part of a section 5: the packing's reference, scales and bits."""
    return (
        count.to_bytes(4, "big")
        + template.to_bytes(2, "big")
        + struct.pack(">f", ref)
        + signed(e, 2)
        + signed(d, 2)
        + bytes([nbits, 0])
    )


def complex_packing(
    ints: list[int | None], lengths: list[int], order: int, nbits_extra: int = 2
) -> tuple[bytes, bytes]:
    """Return section 5 and the data of complex packing (5.2, or 5.3 with ``order``).

    ``None`` is a missing value. With one, the missing-value management is 1: in each group,
    the value of all ones is missing. A group of only missing values gets the reference of
    all ones and no bits.
    """
    missing = int(None in ints)
    good = [x for x in ints if x is not None]
    extra: list[int] = []
    if order:
        diffs = np.diff(good, n=order).tolist()
        least = min(diffs)
        extra = [*good[:order], least]
        good = [0] * order + [x - least for x in diffs]
    work = iter(good)
    packed = [None if x is None else next(work) for x in ints]
    groups: list[list[int | None]] = []
    refs: list[int | None] = []
    widths: list[int] = []
    start = 0
    for n in lengths:
        group = packed[start : start + n]
        start += n
        present = [x for x in group if x is not None]
        if not present:
            refs.append(None)
            widths.append(0)
        else:
            ref = min(present)
            top = max(present) - ref + missing
            refs.append(ref)
            widths.append(top.bit_length())
        groups.append(group)
    nbits = max(max(r for r in refs if r is not None).bit_length(), 1)
    ref_bits = [((1 << nbits) - 1 if r is None else r, nbits) for r in refs]
    w_ref, l_ref = min(widths), min(lengths)
    w_bits = max(max(widths) - w_ref, 1).bit_length()
    l_bits = max(max(lengths) - l_ref, 1).bit_length()
    data = b"".join(signed(x, nbits_extra) for x in extra)
    data += pack(ref_bits)
    data += pack([(w - w_ref, w_bits) for w in widths])
    data += pack([(n - l_ref, l_bits) for n in lengths])
    values = [
        ((1 << width) - 1 if x is None else x - ref, width)
        for group, ref, width in zip(groups, refs, widths, strict=True)
        if ref is not None
        for x in group
    ]
    data += pack(values)
    template = 3 if order else 2
    rep = rep_head(template, len(ints), -12.5, -2, 1, nbits)
    rep += bytes([1, missing]) + struct.pack(">f", 9.999e20) + bytes(4)
    rep += len(lengths).to_bytes(4, "big") + bytes([w_ref, w_bits])
    rep += l_ref.to_bytes(4, "big") + bytes([1]) + lengths[-1].to_bytes(4, "big")
    rep += bytes([l_bits])
    if order:
        rep += bytes([order, nbits_extra])
    return section(5, rep), data


def scaled(ints: np.ndarray) -> np.ndarray:
    """Return the values of the packing in ``complex_packing``: (R + X * 2^E) / 10^D."""
    return (-12.5 + ints * 0.25) / 10.0


# ---------------------------------------------------------------- the tests


def test_unpack_bits_and_widths(g2: ModuleType) -> None:
    rng = np.random.default_rng(1)
    for nbits in (1, 7, 12, 25, 57):
        ints = rng.integers(0, 1 << nbits, 50, dtype=np.uint64)
        data = pack([(int(x), nbits) for x in ints])
        assert np.array_equal(g2.unpack_bits(data, nbits, 50), ints), nbits
    widths = rng.integers(0, 30, 40)
    ints = [int(rng.integers(0, 1 << w)) if w else 0 for w in widths]
    data = pack(list(zip(ints, widths.tolist(), strict=True)))
    assert g2.unpack_widths(data, widths.astype(np.int64)).tolist() == ints


def test_simple_packing_on_a_latlon_grid(g2: ModuleType) -> None:
    ints = np.arange(12) * 3
    rep = section(5, rep_head(0, 12, 250.0, -1, 0, 6))
    msg = message(latlon_grid(4, 3, 40.0, 268.0, 0.5, 0x40), rep, pack([(int(x), 6) for x in ints]))
    (field,) = g2.fields(b"junk" + msg)
    assert (field.category, field.number) == (2, 2)
    assert field.values.shape == (3, 4)
    assert np.allclose(field.values.ravel(), 250.0 + ints * 0.5)
    # rows go north from 40 N; columns go east from 268 E (92 W)
    assert field.grid.latlon(2, 3) == pytest.approx((41.0, -90.5))
    assert field.at(41.1, -90.6) == field.values[2, 3]
    assert field.grid.index(40.0, 268.0) == (0, 0)
    with pytest.raises(ValueError, match="outside the grid"):
        field.grid.index(39.0, -92.0)


def test_a_bitmap_puts_the_values_in_their_places(g2: ModuleType) -> None:
    present = [True, False, True, True, False, True]
    bitmap = pack([(int(p), 1) for p in present])
    rep = section(5, rep_head(0, 4, 0.0, 0, 1, 4))
    msg = message(
        latlon_grid(3, 2, 40.0, 268.0, 1.0, 0x40),
        rep,
        pack([(5, 4), (6, 4), (7, 4), (8, 4)]),
        bitmap,
    )
    (field,) = g2.fields(msg)
    got = field.values.ravel()
    assert np.isnan(got[[1, 4]]).all()
    assert got[[0, 2, 3, 5]].tolist() == pytest.approx([0.5, 0.6, 0.7, 0.8])
    # the mean of the valid values in a box leaves the missing ones out
    assert field.box_mean(40.5, -91.5, 1.0) == pytest.approx(0.6)  # 2 by 2 cells: 0.5 and 0.7
    assert field.box_mean(40.5, -91.0, 2.0) == pytest.approx(0.65)  # every cell


def test_no_bits_gives_the_reference_everywhere(g2: ModuleType) -> None:
    rep = section(5, rep_head(0, 6, 3.5, 0, 0, 0))
    (field,) = g2.fields(message(latlon_grid(3, 2, 40.0, 268.0, 1.0, 0x40), rep, b""))
    assert np.all(field.values == 3.5)


@pytest.mark.parametrize("order", [1, 2])
def test_complex_packing_with_spatial_differences(g2: ModuleType, order: int) -> None:
    rng = np.random.default_rng(order)
    ints = (1000 + np.cumsum(np.cumsum(rng.integers(-3, 4, 24)))).tolist()
    sec5, data = complex_packing(ints, [5, 7, 4, 8], order)
    (field,) = g2.fields(message(latlon_grid(6, 4, 40.0, 268.0, 1.0, 0x40), sec5, data))
    assert np.allclose(field.values.ravel(), scaled(np.array(ints)))


def test_complex_packing_with_missing_values(g2: ModuleType) -> None:
    ints: list[int | None] = [4, 9, None, 2, None, None, None, 11, 3, 3]
    sec5, data = complex_packing(ints, [4, 3, 3], 0)
    (field,) = g2.fields(message(latlon_grid(5, 2, 40.0, 268.0, 1.0, 0x40), sec5, data))
    got = field.values.ravel()
    lost = [x is None for x in ints]
    assert np.isnan(got[lost]).all()
    want = scaled(np.array([x for x in ints if x is not None]))
    assert np.allclose(got[~np.array(lost)], want)


def test_complex_packing_differences_skip_missing_values(g2: ModuleType) -> None:
    ints: list[int | None] = [100, 104, None, 109, 115, None, 122, 130]
    sec5, data = complex_packing(ints, [3, 5], 2)
    (field,) = g2.fields(message(latlon_grid(4, 2, 40.0, 268.0, 1.0, 0x40), sec5, data))
    got = field.values.ravel()
    assert np.isnan(got[[2, 5]]).all()
    assert np.allclose(got[[0, 1, 3, 4, 6, 7]], scaled(np.array([100, 104, 109, 115, 122, 130])))


@pytest.mark.parametrize("mode", ["L", "I;16", "RGB"])
def test_png_packing(g2: ModuleType, mode: str) -> None:
    from PIL import Image  # noqa: PLC0415

    nx, ny = 5, 3
    top = {"L": 255, "I;16": 65535, "RGB": (1 << 24) - 1}[mode]
    ints = np.linspace(0, top, nx * ny).round().astype(np.int64).reshape(ny, nx)
    if mode == "RGB":
        rgb = np.stack([(ints >> s) & 0xFF for s in (16, 8, 0)], axis=-1).astype(np.uint8)
        img = Image.fromarray(rgb, "RGB")
    elif mode == "L":
        img = Image.fromarray(ints.astype(np.uint8), "L")
    else:
        img = Image.new("I;16", (nx, ny))
        img.frombytes(ints.astype("<u2").tobytes())
    buf = io.BytesIO()
    img.save(buf, "PNG")
    rep = section(5, rep_head(41, nx * ny, 0.0, 0, 0, 24 if mode == "RGB" else 16))
    (field,) = g2.fields(message(latlon_grid(nx, ny, 40.0, 268.0, 1.0, 0x40), rep, buf.getvalue()))
    assert np.array_equal(field.values, ints.astype(float))


def test_jpeg2000_packing(g2: ModuleType) -> None:
    from PIL import Image, features  # noqa: PLC0415

    if not features.check("jpg_2000"):
        pytest.skip("Pillow has no JPEG2000")
    nx, ny = 6, 4
    ints = (np.arange(nx * ny) * 9 % 256).astype(np.uint8).reshape(ny, nx)
    buf = io.BytesIO()
    Image.fromarray(ints, "L").save(buf, "JPEG2000", no_jp2=True, irreversible=False)
    stream = buf.getvalue()
    assert stream[:4] == b"\xff\x4f\xff\x51"  # a bare code stream: SOC, then SIZ
    rep = section(5, rep_head(40, nx * ny, 1.0, 0, 0, 8))
    (field,) = g2.fields(message(latlon_grid(nx, ny, 40.0, 268.0, 1.0, 0x40), rep, stream))
    assert np.array_equal(field.values, 1.0 + ints)


def test_the_hrrr_lambert_grid(g2: ModuleType) -> None:
    rep = section(5, rep_head(0, HRRR_NX * HRRR_NY, 0.0, 0, 0, 0))
    (field,) = g2.fields(message(lambert_grid(0x08), rep, b""))
    grid = field.grid
    assert (grid.template, grid.nx, grid.ny) == (30, 1799, 1059)
    assert grid.cone == pytest.approx(math.sin(math.radians(38.5)))
    assert grid.latlon(0, 0) == pytest.approx((21.138123, 237.280472 - 360.0), abs=1e-6)
    assert grid.latlon(1058, 1798) == pytest.approx(HRRR_LAST, abs=1e-3)
    # a point goes back to its own row and column
    for row, col in ((0, 0), (530, 900), (1058, 1798), (17, 1500)):
        lat, lon = grid.latlon(row, col)
        assert grid.position(lat, lon) == pytest.approx((row, col), abs=1e-6)
    # grid north is true north on the central meridian, and turns with longitude off it
    assert grid.turn(-97.5) == 0.0
    assert grid.turn(-91.2) == pytest.approx(grid.cone * math.radians(6.3))


def test_grid_winds_turn_to_east_and_north(g2: ModuleType) -> None:
    angle = math.radians(20.0)
    u, v = g2.earth_wind(3.0, 4.0, angle)
    assert math.hypot(u, v) == pytest.approx(5.0)
    # a wind along the grid's y axis comes out turned clockwise by the angle
    u, v = g2.earth_wind(0.0, 1.0, angle)
    assert (u, v) == pytest.approx((math.sin(angle), math.cos(angle)))
    # winds already relative to east and north are not turned
    grid = g2.Grid(30, 2, 2, 21.0, 237.0, 3000.0, 3000.0, 0x40, 0x00, 262.5, 38.5, 38.5)
    assert grid.turn(-80.0) == 0.0


def test_unsupported_files_raise(g2: ModuleType) -> None:
    rep = section(5, rep_head(4, 6, 0.0, 0, 0, 8))  # 5.4: IEEE floats, not used here
    with pytest.raises(ValueError, match=r"5\.4 is not supported"):
        g2.fields(message(latlon_grid(3, 2, 40.0, 268.0, 1.0, 0x40), rep, bytes(6)))
    rep = section(5, rep_head(0, 6, 0.0, 0, 0, 8))
    with pytest.raises(ValueError, match="scanning mode"):
        g2.fields(message(latlon_grid(3, 2, 40.0, 268.0, 1.0, 0x80), rep, bytes(6)))
    msg = bytearray(message(latlon_grid(3, 2, 40.0, 268.0, 1.0, 0x40), rep, bytes(6)))
    msg[7] = 1
    with pytest.raises(ValueError, match="edition 2"):
        g2.fields(bytes(msg))


def test_byte_ranges_read_the_idx_list() -> None:
    for package in ("scipy", "matplotlib", "PIL"):
        pytest.importorskip(package)
    sys.path.insert(0, str(FOLDER))
    try:
        import analyses  # noqa: PLC0415
    finally:
        sys.path.remove(str(FOLDER))
    index = (
        "1:0:d=2026112515:HGT:surface:anl:\n"
        "2:500:d=2026112515:UGRD:10 m above ground:anl:\n"
        "3.1:900:d=2026112515:UGRD:925 mb:anl:\n"
        "3.2:900:d=2026112515:VGRD:925 mb:anl:\n"
        "4:1500:d=2026112515:APCP:surface:0-1 hour acc fcst:\n"
        "5:2100:d=2026112515:TMP:2 m above ground:anl:\n"
    )
    got = analyses.byte_ranges(index, ["HGT:surface", "VGRD:925 mb", "TMP:2 m above ground"])
    assert got == {
        "HGT:surface": (0, 499, 0),
        "VGRD:925 mb": (900, 1499, 1),
        "TMP:2 m above ground": (2100, None, 0),
    }
    with pytest.raises(ValueError, match="0 analysis fields"):
        analyses.byte_ranges(index, ["APCP:surface"])
    assert analyses._direction(0.0, -5.0) == 0.0  # from the north
    assert analyses._direction(-5.0, 0.0) == 90.0  # from the east
