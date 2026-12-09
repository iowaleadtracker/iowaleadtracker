# Saved weather for the night check of `validate_explosion.py`

This folder holds the weather for check 3's night case: 5 t released at 1 a.m. on June 2,
2024, over Denver. `tools/era5_night_windows.py` runs that case on this file, with no
download. The file is a `--met-cache` as the model saves it. It holds every answer under
its request URL, and under `__fetched__` the time of the fetch (Dec. 9, 2026, 18:00 UTC).

The answers are from Open-Meteo's historical weather API (`archive-api.open-meteo.com`),
for the plant's point and the model's 5×5 wind grid. The requests name no model, so the
archive gave its default answer. `validate_explosion.py` and MODEL.md call this weather
ERA5. But the point that the archive gave back (39.754° N, 105.021° W) is not on ERA5's
0.25° grid. The plume report's `run_members.py` says why: the archive's default answer is
ECMWF's 9 km IFS.

To make the runs, use this command:

```bash
python3 tools/era5_night_windows.py
```

The script runs the case at the site's step of 60 s. It grids the run on the automatic
window and on five fixed windows, and prints one row for each. MODEL.md gives the results
under "Residual layer".

Weather data by [Open-Meteo](https://open-meteo.com), CC BY 4.0.
