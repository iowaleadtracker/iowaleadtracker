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

## Drawing them

`../../scripts/draw_fields.py` has three working examples to run or copy from. It needs
matplotlib, and Pillow for the animation. From the `scripts` folder:

```sh
# Side by side, shared extent and color scale: forecast against analyzed weather
python draw_fields.py side forecast_vs_analyzed.png fc_251 an_251

# The same for the three cloud tops, 5-minute peaks, zoomed to 12 miles from the source
python draw_fields.py side tops_near.png an_251 an_115 an_61 --field air_5min_max --miles 12

# Lead on the ground after eight hours
python draw_fields.py side ground.png fc_251 an_251 --field ground

# Animation of the 10-minute frames, two runs side by side
python draw_fields.py animate cloud.gif fc_251 an_251 --miles 15

# What the nearest monitor's cell gets over time, in three runs
python draw_fields.py series as01.png AS01 fc_251 an_251 an_115
```

### Which field for which picture

| To show | Use | Notes |
|---|---|---|
| Where the cloud went, one picture | `air_hourly`, highest over the 8 hours | The measure in the brief's tables and map |
| What a 5-minute monitor would see | `air_5min_max` | Several times the hourly values (brief, Table 5) |
| The cloud moving | `air_10min_ugm3`, 48 frames | Already in µg/m³; frame `i` covers minutes `10 i` to `10 i + 10` after the blast |
| The cloud hour by hour | `air_hourly[h]` | Hour `h` ends `h + 1` hours after the blast |
| What settled out | `ground` | Compare with 5 µg/ft², EPA's dust-lead action level for floors |
| Two runs' difference | one field from each, on a shared grid | See "Comparing two runs" below |

### Reading a file yourself

```python
import numpy as np

z = np.load("an_251.npz")
lat, lon = z["lat"], z["lon"]  # cell centers; rows run south to north
worst = z["air_hourly"].max(axis=0) * 1e9  # highest hourly mean, µg/m³
ground = z["ground"] / 1.0764e-8  # µg/ft²
frames = z["air_10min_ugm3"].astype(float)  # (48, rows, columns), µg/m³

# the value in the cell nearest a point
j, i = np.abs(lat - 40.77722).argmin(), np.abs(lon - -91.32383).argmin()  # AS01
print(worst[j, i])
```

For the Army's 26% case multiply any field by `0.26 / 0.07`: the model is linear in the
share of lead airborne.

### Comparing two runs

Each file has its own grid, cut to its own cloud, so two fields can't be subtracted cell
by cell. Put both on one grid first:

```python
from scipy.interpolate import RegularGridInterpolator


def onto(z, field, lat, lon):
    f = RegularGridInterpolator((z["lat"], z["lon"]), field, bounds_error=False, fill_value=0)
    return f(np.stack(np.meshgrid(lat, lon, indexing="ij"), axis=-1))


a, b = np.load("fc_251.npz"), np.load("an_251.npz")
lat = np.arange(40.3, 41.0, 0.005)
lon = np.arange(-91.9, -91.0, 0.005)
ratio = onto(a, a["air_hourly"].max(axis=0), lat, lon) / np.maximum(
    onto(b, b["air_hourly"].max(axis=0), lat, lon), 1e-15
)
```

A ratio or difference map is most honest where both runs are above the floor you draw;
mask the rest.

### On a base map or in GIS

The fields are on a regular latitude and longitude grid (WGS 84), about 0.66 km a cell.
For a web map, draw a field to a transparent PNG and place it by its corners:
`lon[0] - d/2` to `lon[-1] + d/2` and the same for `lat`, where `d` is the cell spacing.
For GIS, write a GeoTIFF with those bounds and EPSG:4326 (rasterio's `from_bounds`), with
the rows flipped so north is first.

### What to keep on every picture

- **"Model estimates, not measurements."** These are a screening model's output for an
  assumed release (7% of the lead airborne), not readings.
- **Use a floor, and say what it is.** The examples leave cells under 0.0064 µg/m³ blank
  (the maker's 5-minute limit for EPA's monitors). Blank means below that floor in this
  run. It does not mean no lead, and it does not mean a place is safe.
- **One color scale across panels** when comparing runs, and a log scale: the values span
  five or more factors of ten.
- **Single cells are uncertain.** A value in one cell near a cloud's edge can change up to
  about threefold when the grid moves by part of a cell (the brief, "Two more checks").
  Read the pattern, not one cell.
- **EPA's sites and readings** are in `../epa/` and in the map's `epa_sites.json`, if you
  want them drawn on top. They are measurements; keep them visibly distinct from the
  model.
