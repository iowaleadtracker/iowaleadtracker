# Fields of the tracker's sensitivity runs, for drawing maps

`../../scripts/save_fields.py` wrote one file for each run that `step_run.py` made.
**These tracker files are on the tracker's own map cells, about 0.66 km, which cover the
whole cloud.** The brief's tables use cells of 0.17 km near the plant. So values close to
the source and at a cloud's edge differ from them. For example, AS01 on analyzed weather
is 0.053 µg/m³ here and 0.0002 in the brief. Use these for the shape and reach of the
cloud, not for a value at one site.

All are the tracker's lowest case (7% of the lead airborne as fine dust). The blast is at
9 a.m. CST Nov. 25, 2026, and the release is from the two magazines. The forecast runs
(`fc_*`) use the code that the site ran at 9 a.m. that day. That code started the cloud
with a horizontal spread of a quarter of its top. The runs on analyzed weather (`an_*`)
use the model as of Dec. 8, 2026, which starts it with a tenth. These are model
estimates, not measurements.

| File | Weather | Cloud top | Starting spread |
|---|---|---|---|
| `fc_251.npz` | 9 a.m. forecast | 251 m (published) | 63 m (the tracker's own) |
| `fc_115.npz` | 9 a.m. forecast | 115 m | 29 m |
| `fc_61.npz` | 9 a.m. forecast | 61 m | 15 m |
| `fc_251w35.npz` | 9 a.m. forecast | 251 m | 35 m (as in news video) |
| `fc_115w35.npz` | 9 a.m. forecast | 115 m | 35 m |
| `an_251.npz` | analyzed afterward | 251 m | 25 m (the tracker's own) |
| `an_115.npz` | analyzed afterward | 115 m | 12 m |
| `an_61.npz` | analyzed afterward | 61 m | 6 m |
| `an_251w35.npz` | analyzed afterward | 251 m | 35 m |
| `an_115w35.npz` | analyzed afterward | 115 m | 35 m |

Arrays in each file (read with `numpy.load`):

- `lat`, `lon`: cell centers in degrees; rows run south to north.
- `air_hourly` (8, rows, columns): hourly mean lead in air at the ground, kg/m³, for the
  hours ending 1 to 8 hours after the blast.
- `air_5min_max`, `air_15min_max`: the highest mean over any 5 and any 15 minutes.
- `air_10min_ugm3` (48, rows, columns): the mean of each 10 minutes in turn, for
  animation, already in µg/m³ and kept to three figures (values under 0.0001 are zero).
- `ground`: lead on the ground eight hours after the blast, kg/m².

Multiply the other air fields by 1e9 for µg/m³. Divide ground by 1.0764e-8 for µg/ft².
The model is linear in the share airborne, so multiply by 0.26 / 0.07 for the Army's 26%
case. `save_fields.py` cuts each file to where its run puts anything, so the grids differ
from file to file.

## HYSPLIT's runs

`../../scripts/save_hysplit_fields.py` wrote these files from HYSPLIT runs with 5-minute
output (`blast-day/*-5min.CONTROL`). These runs have the hourly inputs with only the main
grid's averaging time changed, and the same 200,000 particles. They have the same case
and release as above: 7% of the lead airborne, two magazines, 9 a.m. CST. These are model
estimates, not measurements.

| File | Weather | Cloud top | Cells |
|---|---|---|---|
| `hy_an_251.npz` | NOAA ARL's archived HRRR (analyzed afterward) | 251 m (published) | 0.003°, about 330 m north to south by 250 m |
| `hy_an_115.npz` | the same | 115 m | the same |
| `hy_an_61.npz` | the same | 61 m | the same |
| `hy_fc_251.npz` (in two parts) | the 13Z HRRR forecast, from NOAA's archive of the raw forecast on pressure levels (a reconstruction of the site's 9 a.m. forecast) | 251 m | the same |
| `hy_fc_115.npz` (in two parts) | the same forecast | 115 m | the same |
| `hy_fc_61.npz` (in two parts) | the same forecast | 61 m | the same |
| `hy_an_top_heavy.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: all of the lead between 125 and 250.9 m | the same |
| `hy_an_bottom_heavy.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: all of the lead between 10 and 125 m | the same |
| `hy_an_north.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: both sources 300 m north | the same |
| `hy_an_south.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: both sources 300 m south | the same |
| `hy_an_east.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: both sources 300 m east | the same |
| `hy_an_west.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: both sources 300 m west | the same |
| `hy_an_t0850.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: the blast at 8:50 a.m. (14:50 UTC) | the same |
| `hy_an_t0910.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: the blast at 9:10 a.m. (15:10 UTC); seven hours, to end inside the weather file; 7 hours | the same |
| `hy_an_slow61.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: all of the lead from 10 to 61 m, spread evenly over 30 minutes from 9:00 | the same |
| `hy_an_kblt1.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: KBLT=1, Beljaars-Holtslag vertical turbulence | the same |
| `hy_an_kblt3.npz` (in two parts) | NOAA ARL's archived HRRR | a sensitivity run of the published case: KBLT=3, turbulence from the weather file's TKE | the same |
| `hy_an_kblt5.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: KBLT=5, Hanna vertical turbulence | the same |
| `hy_an_kmixd1.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: KMIXD=1, mixing depth from the temperature profile | the same |
| `hy_an_kmixd2.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: KMIXD=2, mixing depth from the TKE profile | the same |
| `hy_an_kmixd3.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: KMIXD=3, mixing depth from a modified Richardson number | the same |
| `hy_an_kmix0_50.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: KMIX0=50, least mixing depth 50 m | the same |
| `hy_an_kmix0_250.npz` | NOAA ARL's archived HRRR | a sensitivity run of the published case: KMIX0=250, least mixing depth 250 m | the same |
| `hy_an_split.npz` (in two parts) | NOAA ARL's archived HRRR | a sensitivity run of the published case: half of the lead as published, half from 10 to 61 m spread over 30 minutes from 9:00 (the mean of `hy_an_251` and `hy_an_slow61`) | the same |
| `hy_an_kblt1_top115.npz` | NOAA ARL's archived HRRR | a run with two changes to the published case: KBLT=1 together with the cloud top at 115 m | the same |
| `hy_an_kblt3_top115.npz` (in two parts) | NOAA ARL's archived HRRR | a run with two changes to the published case: KBLT=3 together with the cloud top at 115 m | the same |

This folder has every run that `sens_control.py` lists.

The arrays have the tracker files' names, units and orientation, on HYSPLIT's own cells
(not regridded). `save_hysplit_fields.py` cuts each file to where its run puts anything,
with the same thresholds. What differs from the tracker's files:

- `air_hourly` is the mean lead in air in HYSPLIT's 0 to 10 m layer, where the tracker's
  is at the ground. Each hour is the mean of twelve 5-minute fields.
- `air_5min_max` and `air_15min_max` are over fixed 5-minute spans counted from the blast
  (the highest one, and the highest mean of three in a row). The tracker's are over any 5
  and any 15 minutes on its one-minute steps. So HYSPLIT's can be somewhat lower for the
  same cloud.
- `air_10min_ugm3` is each pair of 5-minute fields averaged.
- `ground` is HYSPLIT's deposition summed over the eight hours.
- `save_hysplit_fields.py` rounds nothing beyond the arrays' own types. The repository
  takes files up to 4,000 KB, so the larger files are in parts (`hy_fc_251.npz.part1`,
  `.part2`). `cat hy_fc_251.npz.part* > hy_fc_251.npz` joins them, and `load` in
  `save_hysplit_fields.py` reads either form. `hysplit_check.json` lists each run's
  files.
- The fields are not smoothed. HYSPLIT counts particles in cells, so its short averages
  are noisier than its hourly ones. This is most true at the cloud's edges and late in
  the run, where a cell may hold a few particles or none. Read single cells with care.

### The 5-minute record

The files above keep each run's highest 5-minute mean and its 10-minute frames, not each 5
minutes. `../../scripts/save_hysplit_5min.py` keeps the rest:

- `hy_sites_5min.npz`: for every run above, the 5-minute series in the nine cells around
  each of seven EPA sites (AS01 to AS04, AS06, AS12, AS13). It holds these arrays:
  - `sites`, `site_lat`, `site_lon`;
  - `cell_lat` and `cell_lon` (site, 3): the centers of the three rows and three columns
    of cells around each site;
  - for each run, `NAME_air` (steps, site, row, column; kg/m³, the 0 to 10 m layer;
    `[:, s, 1, 1]` is the cell nearest site `s`);
  - for each run, `NAME_ground` (lead on the ground at the end of each 5 minutes, kg/m²);
  - for each run, `NAME_end_min` (when each 5 minutes ends, in minutes after 9:00 a.m.
    CST).

  The runs with the blast at 8:50 and 9:10 start ten minutes off, and the 9:10 run has 84
  steps, not 96.

- `NAME_5min.npz`, one for every run above (`hy_an_251_5min.npz` and so on): every
  5-minute frame, on the same cells as `NAME.npz`. Its arrays are `lat`, `lon`, `end_min`
  (as in the site file) and `air_5min_ugm3` (steps, rows, columns). `air_5min_ugm3` is
  float16: the mean of each 5 minutes in µg/m³, with values under 0.0001 set to zero.
  There are 96 frames (84 for the 9:10 run). The mean of each pair of frames gives the
  10-minute frames of `NAME.npz`.

`hysplit_check.json` has each file's size and highest values. It also has a check: each
hour's mean of twelve 5-minute fields against the same case run with hourly output. The
largest difference in any hour is under 0.005% of that hour's highest value.
