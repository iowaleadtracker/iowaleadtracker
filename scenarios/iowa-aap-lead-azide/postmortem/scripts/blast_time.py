"""When the ground shook: the blast's time from the nearest seismic station.

Usage (from this folder; needs ``obspy``)::

    python blast_time.py ../data/seismic/N4.N41A.00.HHZ_20261125T1440-1520Z.mseed \
        > ../data/blast_time.json

The record is 40 minutes of the vertical seismogram from station N4 N41A, 36.7 km from the
two magazines (``../data/seismic/README.md``). The script filters it to 1-10 Hz. It
compares each second's root-mean-square motion with the median second of the record.

The first arrival is the first second at ``FIRST`` times the median or more, with a
second at ``MAIN`` times or more in the next ten seconds. The main arrival is the first
second at ``MAIN`` times or more. If the first is the P wave and the main one is
the S wave, their gap gives the distance. Then the first arrival less the P travel time
gives the time at the source.

One station's vertical record gives a time and a rough distance, not a direction. Thus it
is likely, but not shown, that the signal came from the plant.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import obspy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib

STATION = (40.7077, -90.8552)  # N4 N41A, from the archive's station list
BAND_HZ = (1.0, 10.0)
FIRST, MAIN = 4.0, 10.0  # times the median second
VP, VS = (5.5, 6.0, 6.5), 3.5  # km/s: a range for P in the upper crust, and S
BLAST_TIMES = {"8:50": "2026-11-25T14:50:00", "9:00": "2026-11-25T15:00:00"}
BLAST_TIMES["9:10"] = "2026-11-25T15:10:00"
NEAR_S = 120  # seconds on each side of a candidate time that the script searches


def main(path: Path) -> None:
    """Print the arrivals, the time at the source and how quiet the other times were."""
    stream = obspy.read(str(path))
    stream.merge(fill_value=0)
    tr = stream[0]
    tr.detrend("demean")
    tr.filter("bandpass", freqmin=BAND_HZ[0], freqmax=BAND_HZ[1], corners=4, zerophase=True)
    rate = round(tr.stats.sampling_rate)
    seconds = len(tr.data) // rate
    motion = tr.data[: seconds * rate].astype(float).reshape(seconds, rate)
    ratio = np.sqrt((motion**2).mean(axis=1))
    ratio /= np.median(ratio)
    start = tr.stats.starttime
    main_at = int(np.argmax(ratio >= MAIN))
    first_at = next(k for k in range(max(main_at - 10, 0), main_at + 1) if ratio[k] >= FIRST)
    (lat, lon), src = STATION, (lib.LAT0, lib.LON0)
    km = math.hypot(
        (lat - src[0]) * lib.KM_PER_DEG,
        (lon - src[1]) * lib.KM_PER_DEG * math.cos(math.radians(src[0])),
    )
    gap = main_at - first_at

    def stamp(second: float) -> str:
        return str((start + second).strftime("%Y-%m-%dT%H:%M:%SZ"))

    out: dict[str, Any] = {
        "station": "N4 N41A 00 HHZ",
        "km_from_source": km,
        "band_hz": list(BAND_HZ),
        "first_arrival_utc": stamp(first_at),
        "main_arrival_utc": stamp(main_at),
        "main_times_median": float(ratio[main_at : main_at + 5].max()),
        "seconds_between": gap,
        "km_from_gap": gap / (1 / VS - 1 / VP[1]),
        # the first arrival is somewhere in its second: take its middle
        "source_time_utc": [stamp(first_at + 0.5 - km / v) for v in VP],
        "highest_before_first_arrival": float(ratio[: first_at - 2].max()),
        "near": {},
    }
    for label, when in BLAST_TIMES.items():
        k = int(obspy.UTCDateTime(when) - start)
        near = ratio[max(k - NEAR_S, 0) : k + NEAR_S]
        out["near"][label] = {"highest_times_median": float(near.max())}
    json.dump(out, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
