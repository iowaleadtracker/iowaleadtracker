# Data for the plume-direction report

The report's scripts read the files below. The report itself is
[`../README.md`](../README.md). The scripts that make each file are in the folder above
this one. Each script's docstring gives its full use.

## Inputs

These files come from public services. `../fetch.py OUT_DIR` downloads them again into a
new folder, so that you can compare them with the saved copies.

- `stations/asos.csv`: the reports of three airports near the plant: Burlington (BRL),
  Fort Madison (FSW) and Mount Pleasant (MPZ). They cover 12 UTC on Nov. 25, 2026 to 02
  UTC on Nov. 26 (6 a.m. to 8 p.m. CST). The first columns are the station, the time
  (UTC) and the station's place. The others are the wind direction (degrees, from), the
  wind speed and gust (kt), the temperature (°C), the lowest cloud cover and the METAR
  text. The source is the Iowa
  Environmental Mesonet's ASOS service
  (<https://mesonet.agron.iastate.edu/request/download.phtml?network=IA_ASOS>).
- `stations/rwis.csv`: the reports of three Iowa DOT road stations for the same hours.
  They are US 34 at Burlington (RBUI4), US 218 at Mount Pleasant (RMPI4) and Argyle
  (RARI4). The columns are the station, the time (UTC), its place, the wind speed (kt), the direction
  (degrees, from), the gust (kt) and the temperature (°F). The source is the same
  service's road-weather network
  (<https://mesonet.agron.iastate.edu/cgi-bin/request/rwis.py>; `../fetch.py` has the
  full request). `../steer.py` uses RBUI4 and RMPI4.
- `weather/now_MODEL.json`: the weather that the tracker reads for each analysis. MODEL
  is `hrrr`, `rrfs`, `ecmwf` (ECMWF IFS 0.25°), `ifs9` (ECMWF IFS 9 km), `era5`, `icon`,
  `gem` or `gfs`. Each file is a tracker weather cache: the request addresses of
  Open-Meteo's API, each with its reply, and the time of each pull (`__fetched__`). The
  tracker made them itself, in one run with the site's settings (`../fetch.py`). Most were
  pulled on Dec. 9, 2026, from 4:00 to 4:03 a.m. CST. The RRFS and ERA5 were pulled at
  8:45 a.m. CST.
- `ifs9` and `era5` come from Open-Meteo's archive service. `ifs9` is the archive's
  answer to a request without a model name, which is ECMWF's 9 km IFS. `era5` names ERA5
  in the request (`../run_members.py`, `ARCHIVE`). Neither has pressure levels.
- `skill/MODEL.json`: each model's 10 m wind at the 21 stations of `../station_skill.py`,
  for Nov. 25. Each file is a list of Open-Meteo's replies, one for each station,
  in the order of the station names. The pulls were made on Dec. 9, 2026.

The report also reads files of the postmortem that other work made:

- `../../data/station_vs_hrrr.json` and `../../data/obs/station_coords.csv`: the 21
  stations' reports at 9 and 10 a.m. CST, and their places;
- `../../data/met_hrrr_asof_20261126_0051Z.json`: the HRRR as served at 6:51 p.m. CST on
  Nov. 25, which the brief uses;
- `../../data/fields`: the tracker's and HYSPLIT's saved fields;
- `../../../hysplit-archived`: the site's two archived HYSPLIT overlays;
- `../../data/army`: the Army's final ground map, placed as the brief places it;
- the monitor-placement brief's EPA readings (`../../monitor-placement-brief`).

The forecast that the site showed at 9 a.m. comes from git, at the commit that
`../run_members.py` names (`FORECAST_COMMIT`).

## Results

The scripts write these files. `../reproduce.sh WORK` makes all of them again.

- `steering.json` (`../steer.py`): each station's hourly wind, the vector mean of the
  reports within 20 minutes of the hour. It also gives each station set's weights and its
  wind at the modeled source. Last, it gives the angle by which each steered source turns
  the analysis at each hour.
- `measure.json` (`../measure.py`): one entry for each of the 535 runs. Each entry has
  the model, the weather source and the option. At 3, 5, 10 and 20 miles it gives the
  path (`path`), the bearing of the highest air. It also gives the arc at or above 0.18
  µg/m³ (`from` and `to`) and the arc's center (`center`). A ring where the run stays
  under the line is `null`.
- `footprints.npz` (`../measure.py`): for each run, where its air at the ground is at or
  above 0.18 µg/m³, on one common grid (`lat`, `lon`). The keys are
  `MODEL|WEATHER|OPTION`. The agreement maps of Figure 3 come from this file.
- `sites.json` (`../measure.py`): the highest hourly mean air (µg/m³) at EPA's sites AS01
  to AS04, AS06 and AS12, for the 7% case. It gives the values of each weather source's
  run with the published settings.
- `skill.json` (`../station_skill.py`): each analysis' mean error and mean absolute error
  in 10 m wind direction at the stations. It gives them for the 18 airports, all 21
  stations and the 5 stations within 16 miles.

`../report.py` reads these files and writes `../numbers.json`, the report's tables, its
figures and `../plume_direction.html`.

The tracker's 496 runs are not saved here, because they are large (about 90 MB).
`../run_members.py WORK` makes them again in `WORK/members`.
