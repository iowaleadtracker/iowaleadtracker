# Fields of the tracker's sensitivity runs, for drawing maps

One file per run, written by `../../scripts/save_fields.py` from runs `step_run.py` made.
All are the tracker's lowest case (7% of the lead airborne as fine dust), blast at 9 a.m.
CST Nov. 25, 2026, released from the two magazines. Model estimates, not measurements.

| File | Weather | Cloud top | Starting spread |
|---|---|---|---|
| `fc_251.npz` | 9 a.m. forecast | 251 m (published) | 63 m (the tracker's own) |
| `fc_115.npz` | 9 a.m. forecast | 115 m | 29 m |
| `fc_61.npz` | 9 a.m. forecast | 61 m | 15 m |
| `fc_251w35.npz` | 9 a.m. forecast | 251 m | 35 m (as in news video) |
| `fc_115w35.npz` | 9 a.m. forecast | 115 m | 35 m |
| `an_251.npz` | analyzed afterward | 251 m | 63 m |
| `an_115.npz` | analyzed afterward | 115 m | 29 m |
| `an_61.npz` | analyzed afterward | 61 m | 15 m |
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

Multiply the other air fields by 1e9 for µg/m³. Divide ground by 1.0764e-8 for µg/ft². The model is linear
in the share airborne, so multiply by 0.26 / 0.07 for the Army's 26% case. Each file is
cut to where its run puts anything, so the grids differ from file to file.

HYSPLIT's runs are not here; the brief's `data/low_top_fields.npz` and
`data/top115_fields.npz` hold its highest-hourly-mean fields.
