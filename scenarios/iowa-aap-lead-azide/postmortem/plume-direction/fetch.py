"""Download the report's station reports and ERA5 weather again, into a new folder.

Usage (from the repository root; needs the network)::

    python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/fetch.py OUT_DIR
    python3 .../fetch.py OUT_DIR --only era5

The script writes the same files as ``data/`` holds, under ``OUT_DIR``:

- ``stations/asos.csv``: the airports' reports at Burlington (BRL), Fort Madison (FSW)
  and Mount Pleasant (MPZ), 6 a.m. Nov. 25 to 8 p.m. CST, from the Iowa Environmental
  Mesonet;
- ``stations/rwis.csv``: the Iowa DOT road stations' reports for the same hours, from the
  same service;
- ``skill/era5.json``: ERA5's 10 m wind at the 21 stations of ``station_skill.py``, from
  Open-Meteo's archive;
- ``weather/now_era5.json``: ERA5's weather for the tracker, as Open-Meteo's archive
  serves it now. The tracker gets it itself, in one run with the site's settings.

``analyses.py`` gets the other analyses, from NOAA. ``--only era5`` gets the ERA5 files
and nothing else. The archive's customer server needs a plan that includes it, so leave
``OPEN_METEO_API_KEY`` unset for this script.

Compare the new files with ``data/`` before you use them. The station files can change a
little when the services add late reports. Open-Meteo can serve ERA5 again with small
changes, so a new ``now_era5.json`` is almost never the same as the saved one.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import plume_lib as pl
import run_members as rm
import station_skill

sys.path.insert(0, str(rm.ROOT))
from dispersal import met

IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request"
ASOS = (
    f"{IEM}/asos.py?station=BRL&station=FSW&station=MPZ&data=drct&data=sknt&data=gust"
    "&data=tmpc&data=skyc1&data=metar&year1=2026&month1=11&day1=25&hour1=12&year2=2026"
    "&month2=11&day2=26&hour2=2&tz=Etc%2FUTC&format=onlycomma&latlon=yes&missing=M&trace=T"
    "&direct=no&report_type=3&report_type=4"
)
RWIS = (
    f"{IEM}/rwis.py?network=IA_RWIS&stations=RBUI4&stations=RMPI4&stations=RARI4&year1=2026"
    "&month1=11&day1=25&hour1=12&minute1=0&year2=2026&month2=11&day2=26&hour2=2&minute2=0"
    "&vars=sknt&vars=drct&vars=gust&vars=tmpf&what=txt&delim=comma&gis=yes&tz=Etc%2FUTC"
)
AGENT = {"User-Agent": "plume-direction-report/1.0"}


def get(url: str, dest: Path) -> None:
    """Download one file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers=AGENT)  # noqa: S310 - fixed https URLs
    with urllib.request.urlopen(request, timeout=120) as r:  # noqa: S310
        dest.write_bytes(r.read())
    print(f"{dest}: {dest.stat().st_size:,} bytes")


def skill(model: str, dest: Path) -> None:
    """Download one model's winds at the stations, with the tracker's own request code."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(met.http_json(station_skill.url(model), timeout=120)) + "\n")
    print(f"{dest}: {dest.stat().st_size:,} bytes")


def weather(model: str, dest: Path) -> None:
    """Have the tracker get a model's weather, in one run with downloads on."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    page = dest.with_suffix(".html")
    cmd = rm.command(rm.ROOT, f"now_{model}", "base")
    cmd += [*rm.BASE, *rm.model_args(model, rm.AN_ASOF)]
    cmd += ["--met-cache", str(dest), "-o", str(page)]
    env = {k: v for k, v in os.environ.items() if k != "PUFF_MET_CACHE_ONLY"}
    subprocess.run(cmd, cwd=rm.ROOT, env=env, check=True, capture_output=True)  # noqa: S603
    page.unlink()
    text = dest.read_text(encoding="utf-8")  # the tracker ends the file with no newline
    if not text.endswith("\n"):
        dest.write_text(text + "\n", encoding="utf-8")
    print(f"{dest}: {dest.stat().st_size:,} bytes")


def main(argv: list[str]) -> None:
    """Download the files into the folder that the command line names."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", type=Path, help="a new folder")
    p.add_argument("--only", default="", help="models to get, separated by commas")
    args = p.parse_args(argv)
    out = args.out.resolve()
    if out == pl.DATA.resolve():
        raise SystemExit("Give a new folder, not data/: compare the files first.")
    only = [m for m in args.only.split(",") if m]
    if not only:
        get(ASOS, out / "stations" / "asos.csv")
        get(RWIS, out / "stations" / "rwis.csv")
    for model in station_skill.MODELS:
        if not only or model in only:
            skill(model, out / "skill" / f"{model}.json")
    for model in rm.ARCHIVE:
        if not only or model in only:
            weather(model, out / "weather" / f"now_{model}.json")


if __name__ == "__main__":
    main(sys.argv[1:])
