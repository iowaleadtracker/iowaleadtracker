"""Read the few GRIB2 fields that ``analyses.py`` needs, with numpy and Pillow only.

GRIB2 is the format of the World Meteorological Organization (WMO) for gridded weather
data. NOAA keeps its HRRR, RAP, RTMA and MRMS archives in it. This module reads only
what those files use here:

- grids on latitude and longitude (template 3.0) and Lambert conformal grids (3.30);
- simple packing (template 5.0), complex packing (5.2), complex packing with spatial
  differences (5.3), JPEG2000 packing (5.40) and PNG packing (5.41);
- a bit map of missing points (section 6).

Other templates raise ``ValueError``. The module does not identify fields by name: the
caller gets each field's byte range from the file's ``.idx`` list and checks the
category and number of the field that it gets.

References
----------
WMO, 2019: Manual on Codes, Volume I.2 (WMO-No. 306), FM 92 GRIB edition 2.
NOAA NCEP: GRIB2 documentation, sections 3, 5 and 7 (``www.nco.ncep.noaa.gov/pmb/docs/grib2``).
"""

from __future__ import annotations

import io
import math
import struct
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from PIL import Image

FloatArray = npt.NDArray[np.float64]
#: Earth radius (m) for each GRIB2 shape of the earth that the archives use.
RADIUS = {0: 6367470.0, 6: 6371229.0}
#: Scanning-mode bits: points go west to east (0x80 clear), south to north when 0x40 is set,
#: and row by row (0x20 clear) without a change of direction (0x10 clear).
NORTHWARD = 0x40
UNSUPPORTED_SCAN = 0xB0
#: The resolution-flag bit for winds relative to the grid's x and y directions.
GRID_RELATIVE = 0x08
#: A four-byte GRIB2 value with all bits set means "missing".
MISSING = 0xFFFFFFFF


def _signed(raw: bytes) -> int:
    """Return a GRIB2 signed integer: the first bit is the sign and the rest the value."""
    value = int.from_bytes(raw, "big")
    top = 1 << (8 * len(raw) - 1)
    return -(value & (top - 1)) if value & top else value


def _wrap(degrees: float) -> float:
    """Return an angle in the range -180 to 180 degrees."""
    return (degrees + 180.0) % 360.0 - 180.0


@dataclass(frozen=True)
class Grid:
    """A GRIB2 grid: a latitude-longitude grid (template 0) or a Lambert conformal one (30).

    For template 0, ``dx`` and ``dy`` are degrees. For template 30, they are meters.
    """

    template: int
    nx: int
    ny: int
    lat1: float
    lon1: float
    dx: float
    dy: float
    scan: int
    flags: int
    lov: float = 0.0
    latin1: float = 0.0
    latin2: float = 0.0
    radius: float = RADIUS[6]

    @property
    def cone(self) -> float:
        """Return the cone constant n of a Lambert grid."""
        p1, p2 = math.radians(self.latin1), math.radians(self.latin2)
        if abs(p1 - p2) < 1e-9:
            return math.sin(p1)
        t1, t2 = math.tan(math.pi / 4 + p1 / 2), math.tan(math.pi / 4 + p2 / 2)
        return math.log(math.cos(p1) / math.cos(p2)) / math.log(t2 / t1)

    def _rho(self, lat: float) -> float:
        """Return the Lambert radius of a latitude (m)."""
        n, p1 = self.cone, math.radians(self.latin1)
        f = math.cos(p1) * math.tan(math.pi / 4 + p1 / 2) ** n / n
        rho: float = self.radius * f / math.tan(math.pi / 4 + math.radians(lat) / 2) ** n
        return rho

    def _xy(self, lat: float, lon: float) -> tuple[float, float]:
        """Return the Lambert x and y of a point (m), with the cone's apex at 0, 0."""
        rho, theta = self._rho(lat), self.cone * math.radians(_wrap(lon - self.lov))
        return rho * math.sin(theta), -rho * math.cos(theta)

    def position(self, lat: float, lon: float) -> tuple[float, float]:
        """Return a point's place on the grid as (row, column), in grid steps, not rounded."""
        north = 1.0 if self.scan & NORTHWARD else -1.0
        if self.template == 0:
            return north * (lat - self.lat1) / self.dy, ((lon - self.lon1) % 360.0) / self.dx
        x, y = self._xy(lat, lon)
        x1, y1 = self._xy(self.lat1, self.lon1)
        return north * (y - y1) / self.dy, (x - x1) / self.dx

    def index(self, lat: float, lon: float) -> tuple[int, int]:
        """Return the (row, column) of the grid point nearest to a point."""
        row, col = self.position(lat, lon)
        i, j = round(row), round(col)
        if not (0 <= i < self.ny and 0 <= j < self.nx):
            raise ValueError(f"{lat}, {lon} is outside the grid")
        return i, j

    def latlon(self, row: int, col: int) -> tuple[float, float]:
        """Return the latitude and longitude (-180 to 180) of a grid point."""
        north = 1.0 if self.scan & NORTHWARD else -1.0
        if self.template == 0:
            return self.lat1 + north * row * self.dy, _wrap(self.lon1 + col * self.dx)
        x1, y1 = self._xy(self.lat1, self.lon1)
        x, y = x1 + col * self.dx, y1 + north * row * self.dy
        n = self.cone
        rho = math.copysign(math.hypot(x, y), n)
        p1 = math.radians(self.latin1)
        f = math.cos(p1) * math.tan(math.pi / 4 + p1 / 2) ** n / n
        lat = 2 * math.atan((self.radius * f / rho) ** (1 / n)) - math.pi / 2
        lon = self.lov + math.degrees(math.atan2(x, -y)) / n
        return math.degrees(lat), _wrap(lon)

    def turn(self, lon: float) -> float:
        """Return the angle (radians) from the grid's x axis to east at a longitude.

        The angle is 0 unless the grid is Lambert and its winds are relative to the grid.
        """
        if self.template != 30 or not self.flags & GRID_RELATIVE:
            return 0.0
        return self.cone * math.radians(_wrap(lon - self.lov))


def earth_wind(u: float, v: float, angle: float) -> tuple[float, float]:
    """Return the east and north components of a wind given along a grid's x and y axes."""
    c, s = math.cos(angle), math.sin(angle)
    return c * u + s * v, -s * u + c * v


@dataclass(frozen=True)
class Field:
    """One decoded field: its WMO category and number, its grid and values (row, column)."""

    category: int
    number: int
    grid: Grid
    values: FloatArray

    def at(self, lat: float, lon: float) -> float:
        """Return the value at the grid point nearest to a point."""
        return float(self.values[self.grid.index(lat, lon)])

    def box_mean(self, lat: float, lon: float, half_deg: float) -> float:
        """Return the mean of the valid values within ``half_deg`` of a point (lat/lon grid)."""
        if self.grid.template != 0:
            raise ValueError("box_mean needs a latitude-longitude grid")
        r0, c0 = self.grid.position(lat, lon)
        dr, dc = half_deg / self.grid.dy, half_deg / self.grid.dx
        rows = slice(max(math.ceil(r0 - dr), 0), math.floor(r0 + dr) + 1)
        cols = slice(max(math.ceil(c0 - dc), 0), math.floor(c0 + dc) + 1)
        box = self.values[rows, cols]
        return float(np.nanmean(box)) if np.isfinite(box).any() else math.nan


def _grid(sec: bytes) -> Grid:
    """Return the grid of a section 3."""
    template = int.from_bytes(sec[12:14], "big")
    shape = sec[14]
    if shape == 1:
        radius = int.from_bytes(sec[16:20], "big") / 10.0 ** sec[15]
    elif shape in RADIUS or template == 0:  # a latitude-longitude grid needs no radius
        radius = RADIUS.get(shape, math.nan)
    else:
        raise ValueError(f"shape of the earth {shape} is not supported")
    nx, ny = int.from_bytes(sec[30:34], "big"), int.from_bytes(sec[34:38], "big")
    if template == 0:
        # The unit is the basic angle over its subdivisions, or 1e-6 degree when not given.
        basic, parts = int.from_bytes(sec[38:42], "big"), int.from_bytes(sec[42:46], "big")
        unit = basic / parts if 0 < basic < MISSING and 0 < parts < MISSING else 1e-6
        grid = Grid(
            0,
            nx,
            ny,
            _signed(sec[46:50]) * unit,
            _signed(sec[50:54]) * unit,
            int.from_bytes(sec[63:67], "big") * unit,
            int.from_bytes(sec[67:71], "big") * unit,
            sec[71],
            sec[54],
            radius=radius,
        )
    elif template == 30:
        grid = Grid(
            30,
            nx,
            ny,
            _signed(sec[38:42]) * 1e-6,
            _signed(sec[42:46]) * 1e-6,
            int.from_bytes(sec[55:59], "big") * 1e-3,
            int.from_bytes(sec[59:63], "big") * 1e-3,
            sec[64],
            sec[46],
            lov=_signed(sec[51:55]) * 1e-6,
            latin1=_signed(sec[65:69]) * 1e-6,
            latin2=_signed(sec[69:73]) * 1e-6,
            radius=radius,
        )
    else:
        raise ValueError(f"grid template 3.{template} is not supported")
    if grid.scan & UNSUPPORTED_SCAN:
        raise ValueError(f"scanning mode {grid.scan:#x} is not supported")
    return grid


def unpack_bits(data: bytes, nbits: int, n: int) -> npt.NDArray[np.uint64]:
    """Return ``n`` unsigned integers of ``nbits`` bits each, packed one after the other."""
    if nbits == 0:
        return np.zeros(n, np.uint64)
    if nbits > 57:
        raise ValueError(f"{nbits} bits per value is not supported")
    raw = np.frombuffer(data + bytes(8), np.uint8).astype(np.uint64)
    off = np.arange(n, dtype=np.uint64) * np.uint64(nbits)
    first = (off >> np.uint64(3)).astype(np.intp)
    window = np.zeros(n, np.uint64)
    for k in range(8):
        window = (window << np.uint64(8)) | raw[first + k]
    shift = np.uint64(64 - nbits) - (off & np.uint64(7))
    out: npt.NDArray[np.uint64] = (window >> shift) & np.uint64((1 << nbits) - 1)
    return out


#: The bits of each Pillow image mode that holds one gray value.
MODE_BITS = {"L": 8, "I;16": 16, "I;16B": 16}
#: Where a JPEG2000 code stream gives its first component's bits less one (SIZ marker).
J2K_PRECISION = 42


def _pad(nbits: int, n: int) -> int:
    """Return the bytes of ``n`` values of ``nbits`` bits, to the next whole byte."""
    return (nbits * n + 7) // 8


def unpack_widths(data: bytes, widths: npt.NDArray[np.int64]) -> npt.NDArray[np.int64]:
    """Return integers packed one after the other, each with its own number of bits."""
    if widths.size == 0:
        return np.zeros(0, np.int64)
    if int(np.max(widths)) > 57:
        raise ValueError("more than 57 bits per value is not supported")
    raw = np.frombuffer(data + bytes(8), np.uint8).astype(np.uint64)
    w = widths.astype(np.uint64)
    off = np.concatenate(([0], np.cumsum(w)[:-1])).astype(np.uint64)
    first = (off >> np.uint64(3)).astype(np.intp)
    window = np.zeros(widths.size, np.uint64)
    for k in range(8):
        window = (window << np.uint64(8)) | raw[first + k]
    shift = np.uint64(64) - w - (off & np.uint64(7))
    mask = (np.uint64(1) << w) - np.uint64(1)
    out: npt.NDArray[np.int64] = ((window >> shift) & mask).astype(np.int64)
    return out


def _complex_ints(rep: bytes, data: bytes, count: int) -> npt.NDArray[np.float64]:
    """Return the integers of complex packing (template 5.2 or 5.3), NaN where missing.

    The data section holds, in order: for 5.3, the first values and the least difference;
    the reference of each group; the bits of each group; the length of each group; then
    each group's values. A group of 0 bits has only its reference. Template 5.3 then adds
    the differences back up: once (first order) or twice (second order).
    """
    template = int.from_bytes(rep[9:11], "big")
    nbits, missing = rep[19], rep[22]
    groups = int.from_bytes(rep[31:35], "big")
    w_ref, w_bits = rep[35], rep[36]
    l_ref, l_inc = int.from_bytes(rep[37:41], "big"), rep[41]
    l_last, l_bits = int.from_bytes(rep[42:46], "big"), rep[46]
    order, nbytes = (rep[47], rep[48]) if template == 3 else (0, 0)
    # 5.3 only: the first values and the least difference, each of nbytes bytes
    count_extra = order + 1 if order else 0
    extra = [_signed(data[k * nbytes : (k + 1) * nbytes]) for k in range(count_extra)]
    pos = count_extra * nbytes
    refs = unpack_bits(data[pos:], nbits, groups).astype(np.int64)
    pos += _pad(nbits, groups)
    widths = unpack_bits(data[pos:], w_bits, groups).astype(np.int64) + w_ref
    pos += _pad(w_bits, groups)
    lengths = unpack_bits(data[pos:], l_bits, groups).astype(np.int64) * l_inc + l_ref
    lengths[-1] = l_last
    pos += _pad(l_bits, groups)
    if int(lengths.sum()) != count:
        raise ValueError(f"group lengths add to {lengths.sum()}, not {count}")
    per_value = np.repeat(widths, lengths)
    ints = np.repeat(refs, lengths) + unpack_widths(data[pos:], per_value)
    if missing == 1:
        group_missing = (widths == 0) & (refs == (1 << nbits) - 1)
        lost = np.repeat(group_missing, lengths)
        lost |= (per_value > 0) & (ints - np.repeat(refs, lengths) == (1 << per_value) - 1)
    elif missing == 0:
        lost = np.zeros(count, bool)
    else:
        raise ValueError(f"missing-value management {missing} is not supported")
    good = ints[~lost]
    if order:
        good = _add_up(good, order, extra)
    out = np.full(count, np.nan)
    out[~lost] = good
    return out


def _add_up(diffs: npt.NDArray[np.int64], order: int, extra: list[int]) -> npt.NDArray[np.int64]:
    """Return the values whose first (order 1) or second (order 2) differences are given.

    ``extra`` holds the first value (and the second, for order 2), then the least
    difference, which the packing took away from every difference.
    """
    least = extra[-1]
    out: npt.NDArray[np.int64] = diffs.copy()
    if order == 1:
        out[0] = extra[0]
        out[1:] = extra[0] + np.cumsum(diffs[1:] + least)
    elif order == 2:
        out[0], out[1] = extra[0], extra[1]
        steps = (extra[1] - extra[0]) + np.cumsum(diffs[2:] + least)
        out[2:] = extra[1] + np.cumsum(steps)
    else:
        raise ValueError(f"spatial differences of order {order} are not supported")
    return out


def _image_ints(data: bytes, template: int) -> npt.NDArray[np.float64]:
    """Return the integers of a JPEG2000 (template 40) or PNG (41) image, in row order.

    Pillow moves the values of a JPEG2000 image with fewer bits to the top of its 8 or 16
    bits. The function moves them back, by the precision in the code stream's SIZ marker.
    Pillow keeps a PNG's values as they are. A PNG with 24 or 32 bits comes as RGB or RGBA
    bytes, which the function joins.
    """
    with Image.open(io.BytesIO(data)) as img:
        img.load()
        arr = np.asarray(img).astype(np.uint64)
        mode = img.mode
    if template == 40:
        if mode not in MODE_BITS:
            raise ValueError(f"JPEG2000 image mode {mode} is not supported")
        precision = (data[J2K_PRECISION] & 0x7F) + 1
        arr >>= np.uint64(MODE_BITS[mode] - precision)
    elif arr.ndim == 3:
        out = np.zeros(arr.shape[:2], np.uint64)
        for k in range(arr.shape[2]):
            out = (out << np.uint64(8)) | arr[:, :, k]
        arr = out
    elif mode not in ("L", "I", "I;16", "I;16B"):
        raise ValueError(f"PNG image mode {mode} is not supported")
    return arr.astype(np.float64).ravel()


def _values(
    rep: bytes, bitmap: npt.NDArray[np.bool_] | None, data: bytes, grid: Grid
) -> FloatArray:
    """Return the field's values (row, column) from sections 5 and 7, with NaN where missing."""
    count = int.from_bytes(rep[5:9], "big")
    template = int.from_bytes(rep[9:11], "big")
    ref = struct.unpack(">f", rep[11:15])[0]
    e, d, nbits = _signed(rep[15:17]), _signed(rep[17:19]), rep[19]
    if template in (2, 3):
        ints = _complex_ints(rep, data, count)
    elif nbits == 0:
        ints = np.zeros(count)
    elif template == 0:
        ints = unpack_bits(data, nbits, count).astype(np.float64)
    elif template in (40, 41):
        ints = _image_ints(data, template)
    else:
        raise ValueError(f"data template 5.{template} is not supported")
    if ints.size != count:
        raise ValueError(f"{ints.size} values decoded, {count} expected")
    vals = (ref + ints * 2.0**e) / 10.0**d
    full = np.full(grid.nx * grid.ny, np.nan)
    if bitmap is None:
        full[:] = vals
    else:
        full[bitmap] = vals
    return full.reshape(grid.ny, grid.nx)


def _message(buf: bytes, p: int) -> list[Field]:
    """Return the fields of the message whose sections start at byte ``p``."""
    out: list[Field] = []
    grid: Grid | None = None
    product = rep = b""
    bitmap: npt.NDArray[np.bool_] | None = None
    while buf[p : p + 4] != b"7777":
        length, number = int.from_bytes(buf[p : p + 4], "big"), buf[p + 4]
        sec = buf[p : p + length]
        if number == 3:
            grid = _grid(sec)
        elif number == 4:
            product = sec
        elif number == 5:
            rep = sec
        elif number == 6 and sec[5] in {0, 255}:
            n = grid.nx * grid.ny if grid else 0
            bits = np.unpackbits(np.frombuffer(sec[6:], np.uint8))[:n].astype(bool)
            bitmap = bits if sec[5] == 0 else None
        elif number == 7:
            if grid is None:
                raise ValueError("a data section comes before its grid")
            values = _values(rep, bitmap, sec[5:], grid)
            out.append(Field(product[9], product[10], grid, values))
        p += length
    return out


def fields(buf: bytes) -> list[Field]:
    """Return every field of a run of GRIB2 messages, in order."""
    out: list[Field] = []
    pos = buf.find(b"GRIB")
    while pos >= 0:
        if buf[pos + 7] != 2:
            raise ValueError("only GRIB edition 2 is supported")
        end = pos + int.from_bytes(buf[pos + 8 : pos + 16], "big")
        out.extend(_message(buf, pos + 16))
        pos = buf.find(b"GRIB", end)
    return out
