# Data for the monitor-placement brief

- `model_fields.npz`: the three modeled fields behind the map, cut to the map's area plus
  a margin. Each is the highest hourly mean lead in air at the ground (kg/m³) for the
  lowest published case (7% of the lead airborne as fine dust). The arrays are
  `forecast_*`, `analysis_*` and `hysplit_*`, each with `lon`, `lat` and `air` (rows are
  latitudes). The tracker's two fields are on map cells of about 0.17 km, in a square that
  reaches 50 km from the plant. `../../scripts/fine_fields.py` puts them here, and in the
  two files below, from runs that `step_run.py` made with `--grid 600 --extent-km 50`.
  HYSPLIT's field is on its own grid.

  The fields come from the model runs of the full analysis (see the brief, "How it was
  made"). The tracker's `forecast` fields come from runs with the code that the site ran
  at 9 a.m. on Nov. 25. Its `analysis` fields come from runs with the model as of
  Dec. 8, 2026. The code in this folder starts from them and does not rerun the models.
- `ground_fields.npz`: modeled lead on the ground eight hours after the blast (kg/m²) for
  the same 7% case, from two models. The file is cut to the area where either model has
  0.1 µg/ft² or more. The arrays are `tracker_*` and `hysplit_*`, each with `lon`, `lat`
  and `dep` (rows are latitudes).

  `tracker` is the site's archived-weather map for the Low case. It comes from the same
  code as the `analysis` field above (the model as of Dec. 8, 2026), but on the site's own
  map cells. It has one source midway between the magazines and uses NOAA's HRRR as
  Open-Meteo served it at 6:51 p.m. CST on Nov. 25. `hysplit` is the same HYSPLIT run as
  the `hysplit` field above, averaged to a 0.006° grid. `../ground_fields.py` writes the
  file from the built map and from the saved HYSPLIT run (`overlay_0900.npz` in the
  scenario's `hysplit-archived/` folder). The site's summary quotes HYSPLIT's reach from
  the map's own cells, so it can differ from this file's by a fraction of a mile.
- `low_top_fields.npz`: the same three fields as `model_fields.npz` with the cloud top at
  61.0 m (200 ft) in place of 250.9 m. Nothing else changed in HYSPLIT. In the tracker,
  the top sets the cloud's starting width and layer depth, and they shrink with it. The
  arrays are `forecast_*`, `analysis_*` and `hysplit_*`, each with `lon`, `lat` and `air`.

  The file also has `hysplit_dep`, with `hysplit_dep_lon` and `hysplit_dep_lat`. This is
  that HYSPLIT run's lead on the ground eight hours after the blast (kg/m²), averaged to a
  0.006° grid. It is cut as the `hysplit` field of `ground_fields.npz` is. All fields are
  for the 7% case. The full analysis's `../../scripts/low_top.py` writes the file
  (`reproduce.sh` with `LOW_TOP_FIELDS` set).
- `top115_fields.npz`: the three fields (`forecast_*`, `analysis_*` and `hysplit_*`) with
  the cloud top at 115.0 m, cut as the 61 m fields are. This top is near what news video
  shows half a minute after the blast. HYSPLIT's field is on NOAA ARL's archived HRRR,
  from the 61 m control file with only the top start height changed.
  `../../scripts/top115.py` writes the file (`reproduce.sh` with `TOP115_FIELDS` set).
- `hysplit_forecast_fields.npz`: HYSPLIT's field for the 7% case on the weather that was
  forecast, with the cloud top at 250.9, 115.0 and 61.0 m. The arrays are `top251_*`,
  `top115_*` and `top61_*`, each with `lon`, `lat` and `air`, cut as the other fields are.
  The weather is the 13Z cycle of NOAA's HRRR for Nov. 25, from NOAA's public archive of
  the raw forecast on pressure levels. It is a reconstruction of what the site's 9 a.m.
  forecast (served by Open-Meteo, which doesn't name the cycle) came from.
  `../../data/forecast_cycle.json` compares the 12Z and 13Z cycles with the site's saved
  forecast at the plant. `../../scripts/hysplit_forecast.py` writes the file
  (`reproduce.sh` with `HYSPLIT_FORECAST_FIELDS` set).
- `sensitivity_fields.npz`: the tracker's fields for the section "More tests of the
  published run". Each is the highest hourly mean air at the ground on its fine cells, cut
  to the brief's map. The file has the published run (`base`) and the same field shifted
  300 m (`north`, `south`, `east`, `west`). It also has the blast at 8:50 and 9:10
  (`t0850`, forecast only, and `t0910`). The arrays are `forecast_NAME` and
  `analysis_NAME`, on `forecast_lat`/`lon` and `analysis_lat`/`lon`.
  `../../scripts/sensitivity.py` writes the file.

  This folder has no copy of HYSPLIT's runs for that section. The brief reads them from
  `../../data/fields/hy_an_*.npz` (see that folder's README). Those files hold each run's
  hourly, 5-, 10- and 15-minute fields.
- `other_weather_fields.npz`: the tracker's fields for the section "Other weather, and a
  higher cloud" (Table 19), cut as `sensitivity_fields.npz` is. The runs are `rap_251`
  (NOAA's RAP analysis), `era5_251` (ECMWF's ERA5) and `an_502` (the HRRR's, with the top
  at 502 m). The runs `SET_KEY_251` use one of the three analyses (KEY `hrrr`, `rap` or
  `era5`). They turn its winds to those of three airports (SET `airports`) or five
  stations (SET `five`). The arrays are `NAME_lat`, `NAME_lon` and `NAME_air`.
  `../../scripts/other_weather.py` writes the file.
- `turbulence_by_height.json`: the same shares by height for HYSPLIT with KBLT 1 and with
  KBLT 3, for Table 14. Each has a run with the published top (`kblt1`, `kblt3`) and a run
  with the top at 115 m (`kblt1_top115`, `kblt3_top115`). `../../scripts/by_height.py`
  writes the file from four more two-hour by-height runs.
- `top115.json`: the share of HYSPLIT's lead below 100 m and above 150 m at times after
  the blast, for the 115 m release. It has the form of `hysplit_by_height` in
  `low_top.json`. The same script writes it, from a two-hour run that records the lead by
  height.
- `low_top.json`: what that script measured in all six runs (both tops, three runs). It
  also has two things that the fields at the ground can't give. One is how the tracker
  starts its cloud (`start`). The other is the share of HYSPLIT's lead below 100 m and
  above 150 m at times after the blast (`hysplit_by_height`). This share comes from two
  two-hour HYSPLIT runs that record the lead in 25 m layers every five minutes.

  `brief.py` recomputes the measures from the fields and reads only those two from this
  file. A test checks that the two sets agree. We measured the tracker's runs on analyzed
  weather, and `start`, again from the reruns with the model as of Dec. 8, 2026. These
  measurements used the script's own functions. The rest is as the script wrote it.
- `cloud_height_video.json`: where the tops and feet of the two visible clouds sit, in
  pixels, in two frames of one news clip of the blast. We read the positions by eye.
  `brief.py` turns them into heights, with the distance between the magazines as the
  scale.
- `video_sources.md`: who made each video of the blast that we watched, where to watch it,
  and how we read the heights. The frames themselves are not here. The owners of the
  footage do not publish it under a license that allows copies of it.
- `iowa_team_sites.json`: the University of Iowa team's sites from its Dec. 2 report. For
  each site, the file has its place in the report's Figure 1, in pixels. We read these
  places by eye with the blast marker and the scale bar. It also has what the team
  measured on its plates (wipes and dishes). The report says the figure places sites only
  roughly. `brief.py` turns the pixels into distances and bearings and reads the saved
  fields there for Table 16.
- `source.json`: where the models release from. These are the two magazines, as latitude
  and longitude and as offsets from the point that the site used for the whole plant.
- `epa/epa_sites_2026-11-30.json`: EPA's sites and posted results as the site's map had
  them saved at 6:49 a.m. CST on Nov. 30, 2026. `tools/refresh_epa.py` in the repository
  root wrote it. It has the continuous monitors' readings through Nov. 27 and the air
  cassette results that EPA posted Nov. 29. It is a dated copy, so the brief's tables
  don't change when the site's file is pulled again. The brief uses it for the last column
  of Table 4 and the cassette results.
- `epa/epa_air_stations.csv`, `epa/epa_xact_public_viewer.csv`: EPA's public site list and
  real-time readings, which `../epa_fetch.py` downloaded Nov. 26, 2026, 12:37 UTC
  (6:37 a.m. CST). These are EPA's preliminary values as posted. The `miles_from_plant`
  and `bearing_from_plant` columns are from the plant point that the site used, not from
  the magazines. The brief computes its own.
- `army/army_mitigated026_ground_a-o_250700NOV26.jpg`: the Army's final "Mitigated 0.26"
  ground map, issued Nov. 25, 2026, stamped a/o 250700NOV26.
- `army_georef.json`: where that picture sits on the ground. `../place_army_map.py` writes
  it.

## Results read from the wider analysis

`brief.py` also reads nine files from the folder beside the brief's, `../../data`, which
the wider analysis's scripts (`../../scripts`) wrote. It recomputes the figures that the
brief quotes from them (`numbers.json`, under `wider`):

- `monitor_coverage.json` (`monitor_coverage.py`): each run's cloud turned about the
  source in 1° steps and moved half a kilometer in 24 directions, sampled at the four
  continuous lead monitors. It also has a HYSPLIT run released above the modeled top.
- `station_vs_hrrr.json` (`station_vs_hrrr.py`): the wind at surface stations at 9 and
  10 a.m. beside NOAA's analysis at the same places.
- `forecast_vs_analysis.json` (`forecast_vs_analysis.py`): the forecast and analyzed wind
  at the plant, by height.
- `short_peaks.json` (`short_peaks.py`, from runs that `step_run.py` made): the tracker's
  highest 1-, 5-, 15- and 60-minute means at EPA's sites in six runs, from its one-minute
  steps. It also has the time when the modeled cloud arrives at each site.
- `blast_time.json` (`blast_time.py`): the arrival of the blast at the nearest seismic
  station, the source time it implies, and how quiet the record is near 8:50 and 9:10.
  These come from the seismogram in `seismic/` (its README says where it is from).
- `fine_grid.json` (`fine_grid.py`): the six tracker runs of Table 4 on the tracker's own
  map cells and on cells four times finer, measured at EPA's sites.
- `start_width.json` (`start_width.py`): four tracker runs with the cloud started 35 m
  wide, as news video suggests, beside the same runs with the tracker's own width.
- `compare.json` (`compare.py`): the brief reads only the lead that HYSPLIT's map run
  released to the air, for Table 18's shares.
- `other_weather.json` (`other_weather.py`, from runs that `step_run.py` made): nine
  tracker runs of the 7% case on the fine cells, for Table 19. Two use other analyses of
  the day's weather, NOAA's RAP and ECMWF's ERA5. One uses the HRRR's with the cloud top
  at 502 m. Six use the three analyses turned to the winds of stations near the plant
  (`turned_weather.json`). The file has their short means at EPA's sites. It also has
  the 10 m wind at the plant at 9 and 10 a.m. in each weather file.

## Fields for other maps

`../../data/fields` holds fields of ten tracker runs like those behind Tables 4 to 6, in
one small file per run. They are on the tracker's own map cells of about 0.66 km, which
cover the whole cloud. The brief's tables use cells of 0.17 km near the plant, so values
close to the source and at a cloud's edge differ. For example, AS01 on analyzed weather is
0.053 µg/m³ in these files and 0.0002 in the tables. These files come with hourly and
10-minute frames for side-by-side maps and animation (`../../scripts/save_fields.py`; its
`README.md` lists the files and arrays). The folder also holds HYSPLIT's runs. The brief
reads four of them for Tables 17 and 18: `hy_an_251`, `hy_an_115`, `hy_an_61` and
`hy_fc_251`. It reads no tracker file there.

The same four HYSPLIT runs in HYSPLIT's resistance mode are in
`../../hysplit-resistance/data/fields`. Table A's HYSPLIT column in that mode comes from
`../../hysplit-resistance/monitor-placement-brief/data/ground_fields.npz`. The README of
`../../hysplit-resistance/` says how they were made.

## Pictures of the runs

`../runs` holds one small map for each of the twelve runs of Table 4, and `../runs.json`
lists them. `../brief_runs.py` draws them from the fields in this folder. The brief's page
shows two at a time, side by side.
