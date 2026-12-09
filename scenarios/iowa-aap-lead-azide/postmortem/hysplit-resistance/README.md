# HYSPLIT's runs in its resistance mode

The files in this folder come from the HYSPLIT runs of the monitor-placement analysis,
made again in a second mode. The published files stay where they are, and no published
number changes. The brief's section "HYSPLIT with its own deposition scheme" and its
Tables 17 and 18 compare the two modes (`../monitor-placement-brief/README.md`).

## The two modes

In the published runs, `tools/hysplit_control.py --deposition fixed` gives each particle
size a fixed speed in line 28 of HYSPLIT's `CONTROL` file. This is the tracker's
deposition speed for that size at its 5 m/s reference wind. HYSPLIT then uses that speed
for deposition and for settling (NOAA ARL 2025, S314).

In these runs, `--deposition resistance` sets each line 28 to `0.0 1.0 0.0 0.0 0.0`.
HYSPLIT then works out each size's settling speed from its diameter, density and shape. It
deposits the lead by its resistance scheme for particles (S314). Nothing else changed: the
weather, the release, the particles and the other settings are as in the published runs.

## How they were made

On Dec. 9, 2026, `../scripts/reproduce.sh` ran with `HYSPLIT_DEPOSITION=resistance` and
the file-name settings of the brief's "Reproduce it" section. All 45 HYSPLIT runs ran
again, with HYSPLIT 5.4.2 and the scripts as of commit 294f5c0. The tracker's files did
not change, so they are not here.

HYSPLIT gave no errors, and each run ended with "Complete Hysplit".

## The files

Each file here has the same path as the published file in `postmortem/`:

| Here | Published file |
|---|---|
| `data/fields/hy_*` and `data/fields/hysplit_check.json` | `../data/fields/` (see its `README.md`) |
| `data/army_map.json`, `coarse.json`, `compare.json`, `low_top.json`, `monitor_coverage.json` and `snapshots.json` | `../data/` |
| `monitor-placement-brief/data/hysplit_forecast_fields.npz`, `low_top_fields.npz`, `top115.json`, `top115_fields.npz` and `turbulence_by_height.json` | `../monitor-placement-brief/data/` |
| `monitor-placement-brief/data/ground_fields.npz` | the `hysplit_*` arrays of `../monitor-placement-brief/data/ground_fields.npz` |

The last file holds only HYSPLIT's field. `ground_fields.py --hysplit` wrote it from the
saved run in this mode, `overlay_0900_resistance.npz` in the scenario's
`hysplit-archived/` folder. It is cut as the published field is.

Some field files are in parts (`.npz.part1`, `.npz.part2`). `brief_lib.open_fields` joins
them, as for the published fields. Give it this folder's `data/fields` as its `folder`.

These are model estimates, not measurements.

## Sources

- NOAA ARL, 2025: HYSPLIT User's Guide, version 5.4, last revised April 2025,
  https://www.ready.noaa.gov/hysplitusersguide/S000.htm (section S314).
