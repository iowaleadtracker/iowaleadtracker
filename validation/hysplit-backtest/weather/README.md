# Saved weather for the four-day HYSPLIT comparison

This folder holds the weather that this model used for TURBULENCE.md's Check 2 in the
[rerun after the Dec. 7 changes](../../../TURBULENCE.md#rerun-after-the-dec-7-changes).
The files hold Open-Meteo's answers for NOAA's HRRR (`ncep_hrrr_conus`, forecast API) at
the plant and on the model's 5×5 wind grid. The model fetched them on Dec. 7, 2026, at
01:46 UTC. Each file is a `--met-cache` as the model saves it. It holds every answer under
its request URL, and under `__fetched__` the time of the fetch.

| File | Case | Release (CST) | Days asked for (UTC) |
|---|---|---|---|
| `overcast.json` | Overcast | Mon. Nov. 23, noon | Nov. 23–24 |
| `sunny.json` | Sunny | Thu. Nov. 19, noon | Nov. 19–20 |
| `windy.json` | Windy | Sun. Nov. 22, noon | Nov. 22–23 |
| `evening.json` | Stable evening | Thu. Nov. 19, 6 p.m. | Nov. 20 |

Open-Meteo serves HRRR for recent days only, so these days may no longer be available for
download. To make the sixteen runs (two spread methods, two deposition schemes) and score
them against HYSPLIT offline, run this command:

```bash
python3 tools/four_day_hysplit.py OUT_DIR
```

`--deposition zhang,emerson,isc3,calpuff,aermod` adds the schemes of EPA's regulatory
models (40 runs).

A run by hand needs these settings:

- `--met-cache` with the case's file;
- `--as-of 2026-11-25T18:00:00+00:00` (the model then asks for the weather as it did on
  Nov. 25, which is what the files hold);
- `PUFF_MET_CACHE_ONLY=1` (no downloads).

TURBULENCE.md, "Reproducing the numbers", has the full command. The files hold what the
turbulence runs ask for. `--spread briggs` with Zhang's or Emerson's deposition asks for
the same variables except `temperature_2m`, so its requests, which are the files' keys,
differ. For these runs, `tools/four_day_hysplit.py` writes a copy of each file without
that variable. The regulatory schemes use `temperature_2m`, so their Briggs runs read the
files as they are.

The files stay byte for byte as saved. Pre-commit doesn't touch them. HYSPLIT's weather,
NOAA ARL's archived HRRR, is not here. See [the back-test's README](../README.md).

Weather data by [Open-Meteo](https://open-meteo.com), CC BY 4.0, from NOAA's HRRR.
