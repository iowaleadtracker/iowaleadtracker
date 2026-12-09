# HYSPLIT on the blast day (Wed Nov 25, 2026, 9 a.m. CST)

This folder has the inputs to run NOAA's HYSPLIT on the blast with NOAA ARL's archived
HRRR, the same way as the [back-test](../README.md). **Nothing here changes the site or
the model.** HYSPLIT is a reference model, not the truth. Its results are not official
NOAA or government material.

## When the weather is available

9 a.m. CST is 15 UTC. NOAA ARL archives HRRR in 6-hour files. Every file in November 2026
was posted 0.6–1.0 h after its last hour (checked on the S3 copy,
`noaa-oar-arl-hysplit-pds`, Nov. 25):

| File | Hours (CST) | Expected (CST) | Allows |
|---|---|---|---|
| `20261125_12-17_hrrr` | 6–11 a.m. | about 12:40 p.m. Wed (latest seen: 1:00) | a 2-hour run, 9–11 a.m. |
| `20261125_18-23_hrrr` | noon–5 p.m. | about 6:40 p.m. Wed (latest seen: 7:00); posted 6:43 p.m. | the 5-hour back-test length and the site's 8 hours |

Each file is 3.4 GB. From S3, one file took about 2½ minutes to download here.

## Faster: raw HRRR analyses

NOAA's raw HRRR on AWS (`noaa-hrrr-bdp-pds`) posts each hour's analysis 51 to 54 minutes
after the hour. On Nov. 25 it posted 15Z at 15:54, 16Z at 16:53 and 17Z at 17:53 UTC.
`nowcast_hrrr.sh 15 17` waits for the analyses (`wrfprsf00`, pressure levels). It converts
each with HYSPLIT's `api2arl_v4` (about 20 s and 550 MB per hour, full 3 km grid,
1013–50 hPa). Then it appends each to `work/hrrr_nowcast_20261125.arl`. Give later hours
(e.g. `18 23`) to extend the file.

`./run_blast_day.sh nowcast` then runs the `*-analyses` input, which reads that file with
nothing held fixed. Its run length (line 5 of the CONTROL, now 8 hours) must end at or
before the last analysis in the file.

This is not the same weather input as ARL's archive. It has pressure levels every 25 hPa
instead of HRRR's native levels. Its analyses have no surface fluxes (HYSPLIT then
estimates stability from the temperature and wind profile). The difference matters. For 9
to 11 a.m., HYSPLIT's path on these analyses was 7° west of its path on ARL's archive. Its
near-field zones were about half the size.

`api2arl_v4` needs ecCodes (`apt-get install libeccodes0`).

A first comparison paper, which is not in this repository, describes the results. The
numbers are in `scenarios/iowa-aap-lead-azide/postmortem/data/`.

## HRRR forecast

`forecast_hrrr.sh CYCLE` builds the same kind of file from one cycle of NOAA's raw HRRR
forecast (`hrrr.tCCz.wrfprsfFF.grib2`, forecast hours valid 15 to 23 UTC). With it,
HYSPLIT can run on the weather that was forecast before the blast. Like the analyses
above, these files are on pressure levels every 25 hPa, not HRRR's native levels.

The site's 9 a.m. forecast came through Open-Meteo, which doesn't name the cycle. The
first comparison's `scripts/forecast_cycle.py` compares the 12Z, 13Z and 14Z cycles with
the site's saved forecast at the plant. The 13Z cycle is the closest
(`data/forecast_cycle.json`). Level by level, the 8:36 a.m. pull matches 13Z at every
level but 950 hPa, where it matches 12Z. The 9:05 a.m. pull (`182e5e9`) matches 13Z at
every level. Neither matches 14Z.

## Runs

| CONTROL | Hours | Deposition speeds |
|---|---|---|
| `2026-11-25-9am-zhang-early2h`, `-emerson-early2h` | 2 | Zhang, Emerson; on the first archive file (the comparison's reference runs until the second file was posted) |
| `2026-11-25-9am-coarse-early2h` | 2 | 10, 30 and 100 µm at soil density (2.65 g/cm³), each carrying all of the lead, with the tracker's Zhang speeds for those sizes; on the first archive file |
| `2026-11-25-9am-zhang-lofted` | 4 | Zhang; on both archive files, with the cloud released from 250.9 to 501.8 m instead of 10 to 250.9 m (a test of a cloud that rose above the modeled top) |
| `2026-11-25-9am-zhang-top61` | 8 | Zhang; on both archive files, with the cloud released from 10 to 61.0 m (200 ft) instead of 10 to 250.9 m (a test of a cloud lower than the modeled one; only the top start height differs from `2026-11-25-9am-zhang`) |
| `2026-11-25-9am-zhang-top115` | 8 | Zhang; as `-top61`, with the top of the release at 115.0 m, near what news video shows half a minute after the blast |
| `2026-11-25-9am-zhang-forecast`, `-forecast-top115`, `-forecast-top61` | 8 | Zhang; the reference run and the two lower tops on the weather that was forecast: the 13Z HRRR cycle on pressure levels (`forecast_hrrr.sh 13`). Only the weather file differs from the archived-weather inputs |
| `2026-11-25-9am-zhang-5min`, `-top115-5min`, `-top61-5min`, `-forecast-5min`, `-forecast-top115-5min`, `-forecast-top61-5min` | 8 | Zhang; the six inputs above with the main grid's averaging time set to 5 minutes in place of an hour, and nothing else changed, for the map and animation fields (`scripts/save_hysplit_fields.py`) |
| `2026-11-25-9am-zhang-analyses` | 8 | Zhang; on the hourly pressure-level analyses, 0.005° grid shifted southwest |
| `2026-11-25-9am-zhang` | 8 | Zhang; on both archive files (the comparison's reference run) |
| `2026-11-25-9am-emerson` | 8 | Emerson; on both archive files |

These inputs come from the back-test's Monday (overcast) inputs. The changes are the start
(`26 11 25 15 00`), the two met files, and the grid. The release, particle sizes, output
levels (deposition, and air in the 0–10 m and 10–100 m layers) and `SETUP.CFG` (200,000
particles) are as in the back-test.

The 2-hour inputs keep a grid of 3° × 4° (about 330 × 340 km) centered on the plant. We
chose this grid before we knew the wind direction. The 8-hour inputs use a 3.6° × 4.5°
grid centered 0.9° south and 1.1° west of the plant. They use this grid because the cloud
travels about 125 miles southwest in 8 hours and would reach the southern edge of the
first grid. The cell edges of the two grids line up, and the 8-hour runs reproduce the
2-hour runs' results.

The three Zhang inputs also write a second grid, `csnap`. It is a snapshot of the 0–10 m
layer every 30 minutes, to compare the cloud's position with the time marks on the Army's
map. This extra grid does not change the hourly output (`cdump` is byte-identical).

These inputs start at the scenario's nominal point. The first comparison's monitor section
models the release from two magazines about 1.8 km south of it (40.8106, −91.2686 and
40.8085, −91.2698). These locations come from a reader's tip, checked against published
imagery. For those runs, its `scripts/place_sources.py` rewrites the starting locations of
a copy of the input (one vertical line per magazine, same heights). The results are then
halved, because HYSPLIT gives each line the full emission rate. The inputs in this folder
stay as they are.

Each pollutant's wet-removal line, `0.0 4.0E+04 5.0E-06`, is what the export wrote until
Dec. 8, 2026 (NOAA's test case 043). The export now writes the User's Guide's
`0.0 8.0E-05 8.0E-05`. The site's model washed out no lead by rain that morning. We did
not check whether NOAA's HRRR had rain over the cloud (see the scenario's
`hysplit-archived/README.md`).

The fixed dry deposition speeds are the tracker's values at its 5 m/s reference wind (the
back-test's "Method"). They are the same on every day, while the tracker itself varies
them with the hourly wind. HYSPLIT also uses a deposition speed given this way as the
particles' settling speed (its User's Guide, S314). So with Zhang's speeds, the 0.3 and
1 µm lead fell about 40 and 3 times as fast as the tracker settles it. The 3 and 10 µm
lead fell 1.2–1.3 times as fast (26, 8, 2.7 and 1.3 times with Emerson's).

A test on the back-test's four days put the tracker's particles in place of HYSPLIT's.
There, this settling changed the daytime results by up to 8% (more for hour 5's low peak
air). It changed peak air in the stable evening by up to 1.5× (Zhang) and 2.2× (Emerson)
([TURBULENCE.md](../../../TURBULENCE.md#hysplits-settling-in-these-runs)). We did not
measure the effect of the settling alone for this morning. But the site's HYSPLIT run of
this morning ran again in HYSPLIT's resistance mode. There, HYSPLIT works out the settling
from the particles and deposits by its own scheme, so both change together. Its ground
zones then reach much farther (the scenario's `hysplit-archived/README.md`, "Resistance
mode").

## Running

```bash
export HYSPLIT_DIR=/path/to/hysplit.v5.4.2   # holds exec/hycs_std and bdyfiles/
./run_blast_day.sh early   # waits for the first file, then a 2-hour run
./run_blast_day.sh full    # waits for both, then the two 8-hour runs in parallel
```

`fetch` only downloads the files. Downloads go to `work/` (git-ignored). Each run writes
`work/<name>/cdump`. Each back-test run took about 10 minutes on one CPU for 5 hours.

HYSPLIT itself is not in the repository (its license restricts redistribution). Get the
Linux build from https://www.ready.noaa.gov/HYSPLIT_linux.php. NOAA's READY site refused
connections from the cloud session that prepared this folder. Install HYSPLIT where READY
is reachable.
