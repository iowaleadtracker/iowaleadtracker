# Scripts of the full analysis

These scripts and the files in `../data` made the model fields and numbers behind the
[monitor-placement brief](../monitor-placement-brief/README.md):

- the tracker rerun on analyzed weather;
- NOAA's HYSPLIT runs;
- the comparisons with stations and with EPA's readings;
- the test with the cloud top at 61 m (`low_top.py`).

Everything here is a model estimate for an assumed release, or a check of one. None of it
is a measurement of where lead went, and nothing here says a place is safe.

## What is and isn't here

- Here: the scripts, their saved inputs and outputs (`../data`), and the HYSPLIT control
  files (`validation/hysplit-backtest/blast-day/` at the repository root).
- Not here: the paper these were first written for (the "first comparison"). Its text,
  figures, earlier drafts and copies of its source documents are not in this repository.
  It is a separate work, still in progress. `tables.py`, `figure.py` and `aerial_map.py`
  write into that paper, so `reproduce.sh` skips them when it isn't present.
- `epa_fetch.py` is the brief's (`../monitor-placement-brief/epa_fetch.py`). The two were
  the same file.

## Running them

`reproduce.sh WORK` rebuilds everything, from the repository root. It needs:

- HYSPLIT 5.4.2 with ecCodes (`HYSPLIT_DIR`);
- the packages in `requirements.txt`, plus matplotlib, scipy and Pillow;
- NOAA ARL's archived HRRR files (it downloads them);
- about an hour.

Its first step builds the site at the commit whose forecast the site showed at 9 a.m. on
Nov. 25.

`run_tracker.sh OUT_DIR` alone reruns the tracker on the saved analyzed weather
(`../data/met_hrrr_asof_20261126_0051Z.json`) with no network and no HYSPLIT.

`step_run.py rap` and `step_run.py era5` run the same case on two other analyses of the
day's weather, saved in `../data`. They too need no network and no HYSPLIT:

- `met_rap_hour0.json`: NOAA's RAP analysis, hour 0 of each hourly run, from NOAA's
  archive on Amazon's open data service. Its hourly rain is MRMS's (pass 2). The file
  answers the tracker's requests for the HRRR.
- `met_era5.json`: ECMWF's ERA5 reanalysis, from Open-Meteo's archive. Its winds on
  pressure levels are from ERA5 itself, read from the ARCO-ERA5 copy on Google Cloud.

Each file says what it holds in its `__made_from__` or `__levels_from__` key. The
plume-direction report's scripts (`../plume-direction/analyses.py` and `era5_levels.py`)
made both. These are copies, so the brief needs nothing from that folder.

No publicly released wind data from the plant is available at this time.
`turn_weather.py OUT_DIR` turns the winds of each of the three analyses to the winds that
stations near the plant reported. It keeps everything else of the analysis, and the speeds.
One set of stations is the three airports around the plant (Burlington, Fort Madison and
Mount Pleasant). The other set adds two Iowa DOT road stations, on US 34 and US 218.

The reports are in `../data/obs`: `asos_BRL_FSW_MPZ_day_20261125.csv` and
`rwis_RBUI4_RMPI4_RARI4_day_20261125.csv`, from the Iowa Environmental Mesonet. They are
also copies of the plume-direction report's files. The script writes six weather files,
and `../data/turned_weather.json` gives the turn at each hour. `step_run.py` reads a
turned file with `--met-cache FILE`.

`other_weather.py` measures the runs for the brief's Table 19. These are the runs on the
RAP and ERA5, the six runs on the turned weather, and one with the cloud top at 502 m.

`run_tracker.sh`, which `reproduce.sh` also calls, runs the tracker from this checkout,
not from a pinned commit. So later changes to the model (the site's change log lists
them) change what it gives. For example, since Dec. 7, 2026, the tracker starts each
cloud as HotSpot does. This start is narrower, and has less of the lead at ground level,
than the even layers it used before. Since Dec. 7, it also holds any part of the cloud
above the mixed layer in the residual layer. It does this from the start, and whenever
the layer sinks.

This project made the tracker's runs on analyzed weather behind the brief again, with the
model as of Dec. 8, 2026. In `../data` they are the `fields/an_*.npz` files and the
analysis parts of `fine_grid.json`, `short_peaks.json`, `start_width.json` and
`monitor_coverage.json`. The tracker's forecast runs keep the code that the site ran at
9 a.m. on Nov. 25, so they still show what the site published. This project did not make
HYSPLIT's runs again.

The tracker's analysis parts of `compare.json`, `snapshots.json`, `army_map.json`,
`coarse.json` and `low_top.json` in `../data` are still as committed on Nov. 29, from
older code. So reruns no longer match them. Of these five files, the brief reads only the
lead that HYSPLIT's map run released, from `compare.json`. It keeps its own
`low_top.json`, with the tracker's parts measured again.

No test runs these scripts, because they need HYSPLIT and the network. The brief's own
code and tests check the fields that they produced.
