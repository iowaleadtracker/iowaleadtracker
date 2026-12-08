# Data for the monitor-placement brief

- `model_fields.npz`: the three modeled fields the map is drawn from, each the highest
  hourly mean lead in air at the ground (kg/m³) for the lowest published case (7% of the
  lead airborne as fine dust), cut to the map's area plus a margin. Arrays `forecast_*`,
  `analysis_*` and `hysplit_*`, each with `lon`, `lat` and `air` (rows are latitudes). The
  tracker's two are on map cells of about 0.17 km, in a square reaching 50 km from the
  plant (`../../scripts/fine_fields.py` puts them here, and in the two files below, from
  runs `step_run.py` made with `--grid 600 --extent-km 50`); HYSPLIT's is on its own grid.
  They were saved from the model runs of the full analysis (see the brief, "How it was
  made"): the tracker's `forecast` fields from runs with the code the site ran at 9 a.m.
  on Nov. 25, its `analysis` fields from runs with the model as of Dec. 8, 2026. The code
  in this folder starts from them and does not rerun the models.
- `ground_fields.npz`: modeled lead on the ground eight hours after the blast (kg/m²) for
  the same 7% case, from two models, cut to where either has 0.1 µg/ft² or more. Arrays
  `tracker_*` and `hysplit_*`, each with `lon`, `lat` and `dep` (rows are latitudes).
  `tracker` is the site's archived-weather map for the Low case, made with the same code
  as the `analysis` field above (the model as of Dec. 8, 2026) but on the site's own map
  cells, and from one source midway between the magazines, on NOAA's HRRR as Open-Meteo
  served it at 6:51 p.m. CST on Nov. 25. `hysplit` is the same HYSPLIT run as the
  `hysplit` field above, averaged to a 0.006° grid. Written by `../ground_fields.py` from
  the built map and from the saved HYSPLIT run (`overlay_0900.npz` in the scenario's
  `hysplit-archived/` folder). The site's summary quotes HYSPLIT's reach from the map's
  own cells, so it can differ from this file's by a fraction of a mile.
- `low_top_fields.npz`: the same three fields as `model_fields.npz` with the cloud top at
  61.0 m (200 ft) in place of 250.9 m. Nothing else changed in HYSPLIT; in the tracker the
  cloud's starting width and layer depth are set from the top and shrink with it: arrays `forecast_*`,
  `analysis_*` and `hysplit_*`, each with `lon`, `lat` and `air`. Also `hysplit_dep` with
  `hysplit_dep_lon` and `hysplit_dep_lat`: that HYSPLIT run's lead on the ground eight
  hours after the blast (kg/m²), averaged to a 0.006° grid and cut as the `hysplit` field
  of `ground_fields.npz` is. All for the 7% case. Written by the full analysis's
  `../../scripts/low_top.py` (`reproduce.sh` with `LOW_TOP_FIELDS` set).
- `top115_fields.npz`: the three fields (`forecast_*`, `analysis_*` and `hysplit_*`) with
  the cloud top at 115.0 m, near what news video shows half a minute after the blast, cut
  as the 61 m fields are. HYSPLIT's is on NOAA ARL's archived HRRR, from the 61 m control
  file with only the top start height changed. Written by `../../scripts/top115.py`
  (`reproduce.sh` with `TOP115_FIELDS` set).
- `hysplit_forecast_fields.npz`: HYSPLIT's field for the 7% case on the weather that was
  forecast, with the cloud top at 250.9, 115.0 and 61.0 m: arrays `top251_*`, `top115_*`
  and `top61_*`, each with `lon`, `lat` and `air`, cut as the other fields are. The
  weather is the 13Z cycle of NOAA's HRRR for Nov. 25, from NOAA's public archive of the
  raw forecast on pressure levels: a reconstruction of what the site's 9 a.m. forecast
  (served by Open-Meteo, which doesn't name the cycle) was drawn from.
  `../../data/forecast_cycle.json` compares the 12Z and 13Z cycles with the site's saved
  forecast at the plant. Written by `../../scripts/hysplit_forecast.py` (`reproduce.sh`
  with `HYSPLIT_FORECAST_FIELDS` set).
- `sensitivity_fields.npz`: the tracker's fields for the section "More tests of the
  published run": the highest hourly mean air at the ground on its fine cells, cut to the
  brief's map, for the published run (`base`), the same field shifted 300 m (`north`,
  `south`, `east`, `west`), and the blast at 8:50 and 9:10 (`t0850`, forecast only, and
  `t0910`). Arrays `forecast_NAME` and `analysis_NAME`, on `forecast_lat`/`lon` and
  `analysis_lat`/`lon`. Written by `../../scripts/sensitivity.py`. HYSPLIT's runs for that
  section are not copied here: the brief reads them from `../../data/fields/hy_an_*.npz`
  (see that folder's README), which hold each run's hourly, 5-, 10- and 15-minute fields.
- `turbulence_by_height.json`: the same shares by height for HYSPLIT with KBLT 1 and with
  KBLT 3, each with the published top (`kblt1`, `kblt3`) and with the top at 115 m
  (`kblt1_top115`, `kblt3_top115`), for Table 14. Written by `../../scripts/by_height.py`
  from four more two-hour by-height runs.
- `top115.json`: the share of HYSPLIT's lead below 100 m and above 150 m at times after
  the blast for the 115 m release, in the form of `hysplit_by_height` in `low_top.json`.
  Written by the same script, from a two-hour run that records the lead by height.
- `low_top.json`: what that script measured in all six runs (both tops, three runs), and
  two things that can't be worked out from fields at the ground: how the tracker starts
  its cloud (`start`), and the share of HYSPLIT's lead below 100 m and above 150 m at
  times after the blast (`hysplit_by_height`), from two two-hour HYSPLIT runs that record
  the lead in 25 m layers every five minutes. `brief.py` recomputes the measures from the
  fields and reads only those two from this file; a test checks the two sets agree. The
  tracker's runs on analyzed weather, and `start`, were measured again from the reruns
  with the model as of Dec. 8, 2026, with the script's own functions; the rest is as the
  script wrote it.
- `cloud_height_video.json`: where the tops and feet of the two visible clouds sit, in
  pixels, in two frames of one news clip of the blast, read by eye. `brief.py` turns them
  into heights using the distance between the magazines as the scale.
- `video_sources.md`: who made each video of the blast that was watched, where to watch
  it, and how the heights were read. The frames themselves are not here: the footage is
  not published under a license that allows copying it.
- `iowa_team_sites.json`: the University of Iowa team's sites from its Dec. 2 report: where
  each sits in the report's Figure 1, read by eye in pixels with the blast marker and the
  scale bar, and what the team measured on its plates (wipes and dishes). The report says
  the figure places sites only roughly. `brief.py` turns the pixels into distances and
  bearings and reads the saved fields there for Table 16.
- `source.json`: where the release is modeled from: the two magazines, as latitude and
  longitude and as offsets from the point the site used for the whole plant.
- `epa/epa_sites_2026-11-30.json`: EPA's sites and posted results as the site's map had
  them saved at 6:49 a.m. CST on Nov. 30, 2026 (`tools/refresh_epa.py` in the repository
  root wrote it): the continuous monitors' readings through Nov. 27 and the air cassette
  results EPA posted Nov. 29. A dated copy, so the brief's tables don't change when the
  site's file is pulled again. Used for the last column of Table 4 and the cassette
  results.
- `epa/epa_air_stations.csv`, `epa/epa_xact_public_viewer.csv`: EPA's public site list and
  real-time readings, downloaded Nov. 26, 2026, 12:37 UTC (6:37 a.m. CST) with
  `../epa_fetch.py`. These are EPA's preliminary values as posted. The `miles_from_plant`
  and `bearing_from_plant` columns are from the plant point the site used, not from the
  magazines; the brief computes its own.
- `army/army_mitigated026_ground_a-o_250700NOV26.jpg`: the Army's final "Mitigated 0.26"
  ground map, issued Nov. 25, 2026, stamped a/o 250700NOV26.
- `army_georef.json`: where that picture sits on the ground, written by
  `../place_army_map.py`.

## Results read from the wider analysis

`brief.py` also reads six files from the folder beside the brief's, `../../data`, which
the wider analysis's scripts (`../../scripts`) wrote. It recomputes the figures the brief
quotes from them (`numbers.json`, under `wider`):

- `monitor_coverage.json` (`monitor_coverage.py`): each run's cloud turned about the source
  in 1° steps and moved half a kilometer in 24 directions, sampled at the four continuous
  lead monitors; and a HYSPLIT run released above the modeled top.
- `station_vs_hrrr.json` (`station_vs_hrrr.py`): the wind at surface stations at 9 and
  10 a.m. beside NOAA's analysis at the same places.
- `forecast_vs_analysis.json` (`forecast_vs_analysis.py`): the forecast and analyzed wind
  at the plant, by height.
- `short_peaks.json` (`short_peaks.py`, from runs `step_run.py` made): the tracker's
  highest 1-, 5-, 15- and 60-minute means at EPA's sites in six runs, from its one-minute
  steps, and when the modeled cloud arrives at each.
- `blast_time.json` (`blast_time.py`): the arrival of the blast at the nearest seismic
  station, the source time it implies, and how quiet the record is near 8:50 and 9:10,
  from the seismogram in `seismic/` (its README says where it is from).
- `fine_grid.json` (`fine_grid.py`): the six tracker runs of Table 4 on the tracker's own
  map cells and on cells four times finer, measured at EPA's sites.
- `start_width.json` (`start_width.py`): four tracker runs with the cloud started 35 m
  wide, as news video suggests, beside the same runs with the tracker's own width.

## Fields for other maps

`../../data/fields` holds fields of ten tracker runs like those behind Tables 4 to 6, one
small file per run, on the tracker's own map cells of about 0.66 km, which cover the whole
cloud. The brief's tables use cells of 0.17 km near the plant, so values close to the
source and at a cloud's edge differ: AS01 on analyzed weather is 0.053 µg/m³ in these
files and 0.0002 in the tables. They come with hourly and 10-minute frames for
side-by-side maps and animation (`../../scripts/save_fields.py`; its `README.md` lists the
files and arrays). The brief doesn't read them.

## Pictures of the runs

`../runs` holds one small map for each of the twelve runs of Table 4, and `../runs.json`
lists them. `../brief_runs.py` draws them from the fields in this folder; the brief's page
shows two at a time, side by side.
