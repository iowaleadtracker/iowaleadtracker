"""Add ERA5's winds aloft to the report's ERA5 weather file.

Usage (from the repository root; needs the network, about 0.5 GB)::

    python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/era5_levels.py

Open-Meteo's archive serves ERA5 at the ground, at 10 m and at 100 m, but not on pressure
levels: those values come back empty. So the tracker on ERA5 kept the 100 m wind all the
way up. This script fills the empty pressure levels of ``data/weather/now_era5.json`` from
ERA5 itself (Hersbach et al. 2020): the copy that Google keeps public as Zarr arrays,
"ARCO-ERA5" (Google Research 2026), in ``STORE``. For each hour and each point of the file,
it takes the wind and the geopotential at the levels that the tracker asks for, in the
ERA5 cell that Open-Meteo gave for that point. It writes them as Open-Meteo does: speed in
m/s, the direction that the wind blows from, and the geopotential height in meters.

The store compresses each hour of a variable with Blosc and LZ4, and no package for these
is installed here. So the script reads them itself (``blosc_blocks``, ``lz4_block``). It
fetches only the blocks that hold the rows of the file's points.

References
----------
Hersbach, H., and Coauthors (2020), The ERA5 global reanalysis, Q. J. R. Meteorol. Soc.,
146, 1999-2049.
Google Research (2026), ARCO-ERA5, the Zarr store in ``STORE`` (its ``.zattrs``: updated
2026-12-09, ERA5T to 2026-12-03).
"""

from __future__ import annotations

import datetime as dt
import json
import math
import ssl
import struct
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FILE = HERE / "data" / "weather" / "now_era5.json"
STORE = (
    "https://storage.googleapis.com/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
)
#: The store's 37 levels (hPa), in its order, and the grid: 0.25°, rows from 90° N.
STORE_LEVELS = (
    *(1, 2, 3, 5, 7, 10, 20, 30, 50, 70, 100, 125, 150, 175, 200, 225, 250, 300, 350, 400),
    *(450, 500, 550, 600, 650, 700, 750, 775, 800, 825, 850, 875, 900, 925, 950, 975, 1000),
)
ROWS, COLS, STEP = 721, 1440, 0.25
EPOCH = dt.datetime(1900, 1, 1)  # noqa: DTZ001 - the store counts hours from here, in UTC
VARIABLES = ("u_component_of_wind", "v_component_of_wind", "geopotential")
G = 9.80665  # m/s², ERA5's geopotential over this is the geopotential height


def _more(src: bytes, i: int, count: int) -> tuple[int, int]:
    """Return an LZ4 count with its extra bytes added, and the place after them.

    A count of 15 in the token goes on in the next bytes: each byte adds its value, and a
    byte under 255 is the last one.
    """
    if count != 15:
        return count, i
    while True:
        b = src[i]
        i += 1
        count += b
        if b != 255:
            return count, i


def lz4_block(src: bytes, size: int) -> bytes:
    """Return one LZ4 block (the block format, without a frame) decompressed."""
    out = bytearray()
    i, n = 0, len(src)
    while i < n:
        token = src[i]
        run, i = _more(src, i + 1, token >> 4)
        out += src[i : i + run]
        i += run
        if i >= n:
            break
        offset = src[i] | (src[i + 1] << 8)
        length, i = _more(src, i + 2, token & 15)
        length += 4
        start = len(out) - offset
        if offset >= length:
            out += out[start : start + length]
        else:
            for k in range(length):
                out.append(out[start + k])
    if len(out) != size:
        raise ValueError(f"LZ4 block gave {len(out)} bytes, not {size}")
    return bytes(out)


def unshuffle(data: bytes, typesize: int) -> bytes:
    """Undo Blosc's byte shuffle of one block."""
    n = len(data) // typesize
    body = bytes(np.frombuffer(data[: n * typesize], np.uint8).reshape(typesize, n).T.tobytes())
    return body + data[n * typesize :]


def _get(req: urllib.request.Request, ctx: ssl.SSLContext) -> bytes | None:
    """Return a reply's bytes, or None if the network failed."""
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=120) as r:  # noqa: S310
            return bytes(r.read())
    except OSError:
        return None


def fetch(url: str, first: int, last: int) -> bytes:
    """Return bytes ``first`` to ``last`` (inclusive) of a file of the store, in 4 tries."""
    ctx = ssl.create_default_context()  # it reads SSL_CERT_FILE, if a proxy needs its own CA
    req = urllib.request.Request(url, headers={"Range": f"bytes={first}-{last}"})  # noqa: S310
    for _ in range(3):
        got = _get(req, ctx)
        if got is not None:
            return got
    with urllib.request.urlopen(req, context=ctx, timeout=120) as r:  # noqa: S310
        return bytes(r.read())


def blosc_blocks(url: str, spans: list[tuple[int, int]]) -> tuple[int, dict[int, bytes]]:
    """Return the block size and the decompressed Blosc blocks that cover the byte spans.

    The header gives the flags, the type size, the sizes and each block's start. A block
    of full size is split into one stream for each byte of the type, unless the flags say
    not to; each stream has its compressed size first (BLOSC_MAX_TYPESIZE splits).
    """
    head = fetch(url, 0, 15)
    flags, typesize = head[2], head[3]
    nbytes, blocksize, cbytes = struct.unpack("<iii", head[4:16])
    if flags & 0x2 or flags >> 5 != 1:
        raise ValueError(f"{url}: not an LZ4 chunk (flags {flags:#x})")
    if flags & 0x4:  # bit shuffle: this reader undoes only the byte shuffle
        raise ValueError(f"{url}: bit-shuffled chunk (flags {flags:#x})")
    nblocks = math.ceil(nbytes / blocksize)
    starts = struct.unpack(f"<{nblocks}i", fetch(url, 16, 16 + 4 * nblocks - 1))
    wanted = sorted({k for a, b in spans for k in range(a // blocksize, (b - 1) // blocksize + 1)})
    out = {}
    for k in wanted:
        end = starts[k + 1] if k + 1 < nblocks else cbytes
        src = fetch(url, starts[k], end - 1)
        size = min(blocksize, nbytes - k * blocksize)
        split = not flags & 0x10 and size == blocksize and blocksize // typesize >= 128
        parts, pos = [], 0
        for _ in range(typesize if split else 1):
            csize = struct.unpack("<i", src[pos : pos + 4])[0]
            pos += 4
            part = size // (typesize if split else 1)
            chunk = src[pos : pos + csize]
            parts.append(chunk if csize == part else lz4_block(chunk, part))
            pos += csize
        block = b"".join(parts)
        out[k] = unshuffle(block, typesize) if flags & 0x1 else block
    return blocksize, out


def read_hour(job: tuple[str, int, list[int], list[int], list[int]]) -> np.ndarray:
    """Return one variable at one hour: an array (level, point) at the given cells."""
    variable, hour, levels, rows, cols = job
    url = f"{STORE}/{variable}/{hour}.0.0.0"
    lo, hi = min(rows), max(rows)
    spans = [((k * ROWS + lo) * COLS * 4, (k * ROWS + hi + 1) * COLS * 4) for k in levels]
    blocksize, blocks = blosc_blocks(url, spans)
    out = np.empty((len(levels), len(rows)))
    for i, k in enumerate(levels):
        for j, (r, c) in enumerate(zip(rows, cols, strict=True)):
            at = ((k * ROWS + r) * COLS + c) * 4
            block = blocks[at // blocksize]
            out[i, j] = struct.unpack("<f", block[at % blocksize : at % blocksize + 4])[0]
    return out


def cell(lat: float, lon: float) -> tuple[int, int]:
    """Return the store's row and column of a point on its 0.25° grid."""
    return round((90.0 - lat) / STEP), round((lon % 360.0) / STEP) % COLS


def main() -> None:
    """Fill the pressure levels of the ERA5 file and write it back."""
    data = json.loads(FILE.read_text(encoding="utf-8"))
    for key, value in data.items():
        if key.startswith("__") or not isinstance(value, list):
            continue
        levels = sorted(
            {int(n.split("_")[-1][:-3]) for n in value[0]["hourly"] if n.endswith("hPa")}
        )
        index = [STORE_LEVELS.index(p) for p in levels]
        places = [cell(p["latitude"], p["longitude"]) for p in value]
        rows, cols = [r for r, _ in places], [c for _, c in places]
        times = value[0]["hourly"]["time"]
        hours = [int((dt.datetime.fromisoformat(t) - EPOCH).total_seconds() // 3600) for t in times]
        jobs = [(v, h, index, rows, cols) for v in VARIABLES for h in hours]
        with ProcessPoolExecutor(4) as ex:
            got = dict(zip([(v, h) for v, h, *_ in jobs], ex.map(read_hour, jobs), strict=True))
        for t, h in enumerate(hours):
            u, v, z = (got[(name, h)] for name in VARIABLES)
            for j, point in enumerate(value):
                hourly = point["hourly"]
                for i, p in enumerate(levels):
                    speed = math.hypot(u[i, j], v[i, j])
                    direction = math.degrees(math.atan2(-u[i, j], -v[i, j])) % 360
                    hourly[f"wind_speed_{p}hPa"][t] = round(speed, 2)
                    hourly[f"wind_direction_{p}hPa"][t] = round(direction, 1)
                    hourly[f"geopotential_height_{p}hPa"][t] = round(z[i, j] / G, 1)
        print(f"{len(value)} points, {len(levels)} levels, {len(hours)} hours", flush=True)
    data["__levels_from__"] = {
        "store": STORE,
        "note": "Pressure levels from ERA5 (ARCO-ERA5 copy); the rest from Open-Meteo.",
        "filled": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data) + "\n", encoding="utf-8")
    tmp.replace(FILE)


if __name__ == "__main__":
    main()
