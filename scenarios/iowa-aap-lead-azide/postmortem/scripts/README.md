# Scripts of the full analysis

These scripts and the files in `../data` made the model fields and numbers behind the
[monitor-placement brief](../monitor-placement-brief/README.md): the tracker rerun on
analyzed weather, NOAA's HYSPLIT runs, the comparisons with stations and with EPA's
readings, and the test with the cloud top at 61 m (`low_top.py`).

Everything here is a model estimate for an assumed release, or a check of one. None of it
is a measurement of where lead went, and nothing here says a place is safe.

## What is and isn't here

- Here: the scripts, their saved inputs and outputs (`../data`), and the HYSPLIT control
  files (`validation/hysplit-backtest/blast-day/` at the repository root).
- One folder up: the paper these belong to ([`../README.md`](../README.md)), its figures
  (`../figures/`), its earlier summaries and reviews, and copies of its source documents
  (`../data/sources/`). `tables.py`, `figure.py` and `aerial_map.py` write into that paper.
  It is a snapshot as of Nov. 26, 2026; the monitor-placement brief has the later work.
- `epa_fetch.py` is the brief's (`../monitor-placement-brief/epa_fetch.py`); the two were
  the same file.

## Running them

`reproduce.sh WORK` rebuilds everything, from the repository root. It needs HYSPLIT 5.4.2
with ecCodes (`HYSPLIT_DIR`), the packages in `requirements.txt` plus matplotlib, scipy
and Pillow, NOAA ARL's archived HRRR files (it downloads them), and about an hour. Its
first step builds the site at the commit whose forecast the site showed at 9 a.m. on
Nov. 25.

`run_tracker.sh OUT_DIR` alone reruns the tracker on the saved analyzed weather
(`../data/met_hrrr_asof_20261126_0051Z.json`) with no network and no HYSPLIT.

No test runs these scripts: they need HYSPLIT and the network. The brief's own code and
tests check the fields they produced.
