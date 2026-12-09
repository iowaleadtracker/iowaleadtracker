# HYSPLIT on archived weather, for the map's HYSPLIT view

This folder keeps a run of NOAA's HYSPLIT model (Stein et al. 2015) for the Nov. 25, 2026
blast on archived weather. The site's archived-weather maps use it to show HYSPLIT's
result. Those maps open on this run. The "Iowa Lead Tracker" and "NOAA HYSPLIT" buttons
under the map switch between the site's model and it. The map draws it in the four colors
of HYSPLIT's own plots (cyan, green, blue, and yellow, lowest to highest). It uses the
same lowest and highest levels as the site's map, so a switch back and forth compares the
two.

It is a second model's estimate for the same assumed release. It is not a measurement and
not a forecast from NOAA. This project ran HYSPLIT itself. The site's warnings apply to
it: don't use it to decide if you're safe; follow official instructions.

## What is here

| File | What |
|---|---|
| `CONTROL`, `SETUP.CFG` | the inputs HYSPLIT was run with |
| `overlay_0900.npz` | the run's output as the maps read it: hourly mean lead in the lowest 10 m of air and lead on the ground since the release, for 8 hours, on a 0.006° grid |
| `overlay_0900_resistance.npz` | the same run in HYSPLIT's resistance mode, in the same form (see "Resistance mode"); the site does not read it |
| `make_overlay.py` | turns the run's output into that file |

## The run

- **Model.** HYSPLIT 5.4.2, public build, `hycs_std`, 200,000 particles.
- **Weather.** NOAA Air Resources Laboratory's archive of the HRRR weather model, files
  `20261125_12-17_hrrr` and `20261125_18-23_hrrr`. This is NOAA's own archive, a
  different copy of HRRR from the Open-Meteo copy that the site's archived-weather maps
  use.
- **Release.** The release is at 9:00 a.m. CST (15:00 UTC), over 6 minutes. It is
  3,130 kg of lead (all of it; the maps scale the result to their case). The lead is in
  the site's four particle sizes (0.3, 1, 3, and 10 µm at 9.5 g/cm³, 30/40/20/10% by
  mass). The run uses the site's deposition speeds for those sizes (Zhang et al. 2001) at
  its 5 m/s reference wind.

  HYSPLIT also uses a deposition speed given this way as the particles' settling speed
  (NOAA ARL 2025, S314). So its 0.3 and 1 µm lead fell about 40 and 3 times as fast as
  the site's model settles it. Its 3 and 10 µm lead fell 1.2–1.3 times as fast. On four
  other days, this changed HYSPLIT-like results by up to 8% in daytime and by up to 1.5×
  in a stable evening (`TURBULENCE.md`, "HYSPLIT's settling in these runs"). This project
  did not measure the effect of the settling alone for this morning. A run in HYSPLIT's
  resistance mode changes the settling and the deposition together (see "Resistance
  mode").
- **Rain washout.** `0.0 4.0E+04 5.0E-06` in `CONTROL`: an in-cloud ratio of 40,000 and
  5 × 10⁻⁶ s⁻¹ below clouds, the values of one of NOAA's test cases (test 043 in HYSPLIT
  5.4.2). The site's HYSPLIT files used them until Dec. 8, 2026. They now use the
  8 × 10⁻⁵ s⁻¹ in and below clouds that HYSPLIT's User's Guide suggests for particles.
  The site's own model, on Open-Meteo's copy of that morning's HRRR weather, washed out
  no lead by rain in any of the 8 hours. This project did not check whether NOAA's copy
  had rain over the cloud.
- **Where.** Two vertical lines from 10 m to 251 m, one at each of the two magazines
  (40.8106, −91.2686 and 40.8085, −91.2698), half of the lead from each. The site's
  archived-weather maps start their cloud midway between the two, about 130 m from each.
  The location comes from a reader's tip checked against published imagery. No official
  source confirms it.
- **Starting heights.** HYSPLIT spreads the lead evenly along each line, much as the
  site's model did until Dec. 7, 2026 (five even layers up to the 251 m top). Since then,
  the site's model starts the cloud as LLNL's HotSpot does (Homann and Aluzzi 2014). It
  puts 4, 16, 25, 35 and 20% of the lead at the ground and at 0.2, 0.4, 0.6 and 0.8 of
  the top (50, 100, 151 and 201 m). Each layer has a vertical spread of 0.2 and a
  sideways spread of 0.1 of the top. This project did not repeat this run with that
  start, so the two models now begin from differently shaped clouds of the same height.
- **Output.** Hourly means for 8 hours on a 0.003° grid, at the ground (deposition) and
  in the 0-10 m layer.

HYSPLIT gives every line source the full emission rate, so `make_overlay.py` divides by
the number of lines. It then averages the output 2 x 2 to 0.006°, about the size of the
maps' own cells. It keeps only the area that the cloud reaches.

## Resistance mode

`overlay_0900_resistance.npz` is the same run with each size's line 28 set to
`0.0 1.0 0.0 0.0 0.0` (`tools/hysplit_control.py --deposition resistance`). HYSPLIT then
works out each size's settling speed from its diameter, density and shape. It deposits the
lead by its own resistance scheme for particles (NOAA ARL 2025, S314). This project made the
run on Dec. 9, 2026, with the same HYSPLIT build. A rerun of the published inputs on the
same computer gave `overlay_0900.npz` again.

Against `overlay_0900.npz`:

- The highest hourly mean air is 0.95 times as high: 1,251 against 1,324 µg/m³ for all
  3,130 kg of lead.
- In 8 hours, HYSPLIT deposits 56% of the lead on the file's grid, against 13% (4.4 times
  as much).
- On the site's archived-weather maps at 9:00 a.m., the ground zones reach much farther.
  The air above PAC-1 reaches about as far, or less far. The table gives the farthest
  point of each zone. It leaves out the stray cells past HYSPLIT's edge, as the site
  does (`joined_to_peak` in `forecast_summary.py`).

| Case (share of lead airborne) | Run | Ground ≥5 µg/ft² | Ground ≥40 µg/ft² | Ground ≥100 µg/ft² | Air ≥ PAC-1 |
|---|---|---|---|---|---|
| Low (7%) | `overlay_0900.npz` | 10.6 mi | 2.4 mi | none | 0.9 mi |
| Low (7%) | Resistance mode | 35.5 mi | 5.9 mi | 3.9 mi | 0.9 mi |
| U.S. Army mitigated (26%) | `overlay_0900.npz` | 29.5 mi | 5.4 mi | 3.3 mi | 4.8 mi |
| U.S. Army mitigated (26%) | Resistance mode | 74.7 mi | 20.8 mi | 8.2 mi | 4.4 mi |
| High (55%) | `overlay_0900.npz` | 48.0 mi | 10.6 mi | 5.0 mi | 8.5 mi |
| High (55%) | Resistance mode | 109.6 mi | 34.9 mi | 19.9 mi | 6.8 mi |
| EPA permit (100%) | `overlay_0900.npz` | 69.3 mi | 18.5 mi | 7.6 mi | 12.3 mi |
| EPA permit (100%) | Resistance mode | 119.4 mi | 55.5 mi | 28.6 mi | 11.4 mi |

This table reads both files in the same way. The site stores its fields in packed form.
Its own figures for `overlay_0900.npz` can thus differ, mostly by a few tenths of a mile.
The largest difference is 2 mi, for the high case's 5 µg/ft² zone.

**The site keeps `overlay_0900.npz`.** In that run, HYSPLIT deposits the lead at the site
model's speeds. Thus a switch between the two models compares transport and spread with
the same deposition. HYSPLIT's resistance mode also ran on four other days. By day, it
deposited 1.6–3.9 times as much lead as the site's model with any of its five deposition
schemes (`TURBULENCE.md`, "HYSPLIT with its own settling and deposition"). No measurement
shows which deposition is nearer the truth.

## Making it again

```bash
# in a folder with the two weather files, CONTROL, SETUP.CFG and HYSPLIT's bdyfiles
# for overlay_0900_resistance.npz only: settling from the particles and HYSPLIT's
# resistance scheme, not fixed speeds
python3 "$REPO/tools/hysplit_control.py" --deposition resistance CONTROL
$HYSPLIT_DIR/exec/hycs_std
$HYSPLIT_DIR/exec/con2asc -icdump -d -x          # one text file per hour
python3 make_overlay.py . overlay_0900.npz       # or overlay_0900_resistance.npz
```

The site build does not run HYSPLIT. It reads `overlay_0900.npz` (`--hysplit-overlay` in
`puff_dispersal.py`), scales it to the map's case, and puts it on the map's grid.

## Limits

- HYSPLIT follows particles, so its edges are grainy at low levels. The far end of the
  cloud, and the lowest deposition band, show that grain.
- The file that the maps read keeps the run's hourly means near the ground and its
  deposition. The run also wrote 30-minute snapshots and a 10 to 100 m layer, which the
  maps don't use. The map's "Peak", "Snapshot", and "Levels of concern" views are off
  while HYSPLIT shows. So are the site's own puffs, path, and wind arrows.
- The four colors each cover a quarter of the map's range. With the map's usual range of
  four powers of ten, each color is one power of ten, as on HYSPLIT's own plots. The
  colors are not easy to tell apart for some readers. The legend and the readout under
  the pointer give the numbers.
- This project gave HYSPLIT and the site's model the same lead, particle sizes, time,
  place and cloud top. But since Dec. 7, 2026, their starting clouds differ (see
  "Starting heights"). Their copies of the weather also differ, and they treat mixing
  differently. HYSPLIT's smaller particles also fell faster (see "Release"). They are two
  estimates, and neither is a check against what happened.
- The amount of lead that got into the air is unknown. Both models scale with it.
