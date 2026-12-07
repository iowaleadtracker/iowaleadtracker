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
- Not here: the paper these were first written for (the "first comparison"). Its text,
  figures, earlier drafts and copies of its source documents are not in this repository;
  it is being written separately. `tables.py`, `figure.py` and `aerial_map.py` write into
  that paper, so `reproduce.sh` skips them when it isn't present.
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

`run_tracker.sh`, which `reproduce.sh` also calls, runs the tracker from this checkout,
not from a pinned commit, so later changes to the model (the site's change log lists them)
change what it gives. Since Dec. 7, 2026, for one, the tracker starts each cloud as
HotSpot does: narrower, and with less of the lead at ground level, than the even layers
behind the saved outputs, so its reruns no longer match `../data`.

No test runs these scripts: they need HYSPLIT and the network. The brief's own code and
tests check the fields they produced.
