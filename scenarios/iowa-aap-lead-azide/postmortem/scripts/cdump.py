"""Read a HYSPLIT concentration file (``cdump``) directly, without ``con2asc``.

HYSPLIT writes its concentration grid as big-endian Fortran records. First comes a header
(the weather model, the release points, the grid, the levels and the pollutants). Then
each sampling period gives its start and end times. It also gives, for every pollutant and
level, the cells that are not zero as (column, row, value).

``lib.hysplit`` reads the same file through HYSPLIT's ``con2asc``, which writes one text
file per period. That is slow for the hundreds of short periods of a 5-minute run. The two
agree to the four figures that ``con2asc`` prints.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

CELL = np.dtype([("col", ">i2"), ("row", ">i2"), ("value", ">f4")])


@dataclass
class Header:
    """What a concentration file says about itself."""

    lat: np.ndarray  # cell centers, south to north
    lon: np.ndarray  # west to east
    levels: list[int]  # m; 0 is deposition
    pollutants: list[str]
    lines: int  # release points (two per vertical line)


class Reader:
    """One concentration file: its header, then its sampling periods in turn."""

    def __init__(self, path: Path) -> None:
        self.data = path.read_bytes()
        self.pos = 0
        first = self._record()
        points = struct.unpack(">i", first[24:28])[0]
        for _ in range(points):
            self._record()
        nlat, nlon, dlat, dlon, lat0, lon0 = struct.unpack(">2i4f", self._record())
        levels = self._record()
        names = self._record()
        self.header = Header(
            lat=lat0 + np.arange(nlat) * float(np.float32(dlat)),
            lon=lon0 + np.arange(nlon) * float(np.float32(dlon)),
            levels=list(struct.unpack(f">{len(levels) // 4 - 1}i", levels[4:])),
            pollutants=[
                names[4 + 4 * k : 8 + 4 * k].decode() for k in range((len(names) - 4) // 4)
            ],
            lines=points,
        )

    def _record(self) -> bytes:
        size = struct.unpack(">i", self.data[self.pos : self.pos + 4])[0]
        body = self.data[self.pos + 4 : self.pos + 4 + size]
        self.pos += size + 8
        return body

    def periods(self) -> Iterator[tuple[tuple[int, ...], dict[int, np.ndarray]]]:
        """Yield each period's end time (yy, mm, dd, hh, min) and its fields by level.

        Each field is the sum over the pollutants, on (lat, lon), in the file's own units
        and for the file's own release (see ``lib.hysplit`` for the scaling).
        """
        h = self.header
        while self.pos < len(self.data):
            self._record()  # the period's start
            end = struct.unpack(">6i", self._record())[:5]
            fields = {z: np.zeros((len(h.lat), len(h.lon)), dtype=np.float32) for z in h.levels}
            for _ in range(len(h.pollutants) * len(h.levels)):
                body = self._record()
                level, count = struct.unpack(">2i", body[4:12])
                cells = np.frombuffer(body, dtype=CELL, count=count, offset=12)
                np.add.at(fields[level], (cells["row"] - 1, cells["col"] - 1), cells["value"])
            yield end, fields
