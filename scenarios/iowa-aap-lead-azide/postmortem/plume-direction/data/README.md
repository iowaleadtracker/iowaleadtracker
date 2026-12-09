# Data for the plume-direction report

The report's scripts read the files below. The report itself is
[`../README.md`](../README.md). The scripts that make each file are in the folder above
this one. Each script's docstring gives its full use.

## Inputs

These files come from public services. `../fetch.py OUT_DIR` downloads the station reports
and ERA5 again into a new folder, so that you can compare them with the saved copies.
`../analyses.py OUT_DIR` makes the NOAA analyses again from NOAA's archive. It downloads
about 2.5 GB.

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
  (RARI4). The columns are the station, the time (UTC), its place, the wind speed (kt),
  the direction (degrees, from), the gust (kt) and the temperature (°F). The source is
  the same service's road-weather network
  (<https://mesonet.agron.iastate.edu/cgi-bin/request/rwis.py>; `../fetch.py` has the
  full request). `../steer.py` uses RBUI4 and RMPI4.
- `weather/now_KEY.json`: the weather that the tracker reads for each analysis. Each file
  is a tracker weather cache. It has the request addresses of Open-Meteo's API, each with
  its reply, and the time that each reply was saved (`__fetched__`). The tracker made the
  requests itself, in one run with the site's settings.
  - `hrrr0` and `rap0` are hour 0 of each HRRR and RAP run, the analysis. NOAA keeps
    these files on Amazon's open data service (NOAA 2026a, 2026b). `../analyses.py` made
    the two files on Dec. 9, 2026, at 10:20 and 10:23 a.m. CST.
  - `../analyses.py` answers the tracker's HRRR requests from NOAA's files. So the
    request addresses are those of Open-Meteo's HRRR, but the replies are not Open-Meteo's.
    The rain of both is MRMS's hourly total (NOAA 2026d). Each file says so in its key
    `__made_from__`.
  - `era5` is ECMWF's ERA5 reanalysis, from Open-Meteo's archive service, which names it
    in the request (`../run_members.py`, `ARCHIVE`). `../fetch.py` pulled it on Dec. 9,
    2026, at 8:45 a.m. CST. Open-Meteo's archive left its pressure levels empty. So
    `../era5_levels.py` filled them from ERA5 itself, in Google's public ARCO-ERA5 copy.
    The key `__levels_from__` gives the store and the time of the fill (Dec. 9, 2026,
    1:23 p.m. CST).
- `skill/KEY.json`: each analysis' 10 m wind (kt) at the 21 stations of
  `../station_skill.py`, for Nov. 25. Each file is a list of replies in Open-Meteo's
  layout, one for each station, in the order of the station names. `../analyses.py` made
  `hrrr0`, `rap0` and `rtma` (RTMA, NOAA 2026c) from NOAA's files. `era5` is Open-Meteo's
  reply, pulled on Dec. 9, 2026.

The report also reads files of the postmortem that other work made:

- `../../data/station_vs_hrrr.json` and `../../data/obs/station_coords.csv`: the 21
  stations' reports at 9 and 10 a.m. CST, and their places;
- `../../data/met_hrrr_asof_20261126_0051Z.json`: the HRRR as served at 6:51 p.m. CST on
  Nov. 25, which the brief uses;
- `../../data/fields`: the tracker's and HYSPLIT's saved fields;
- `../../../hysplit-archived`: the site's two archived HYSPLIT overlays;
- `../../data/army`: the Army's final ground map, placed as the brief places it;
- the monitor-placement brief's EPA readings (`../../monitor-placement-brief`).

The site's 9 a.m. map is the postmortem's saved run of it, in `../../data/fields`. The
report uses no saved forecast as weather.

## Results

The scripts write these files. `../reproduce.sh WORK` makes all of them again.

- `steering.json` (`../steer.py`): each station's hourly wind, the vector mean of the
  reports within 20 minutes of the hour. It also gives each station set's scheme
  (`inverse_square` or `linear`), its weights and its wind at the modeled source. Last,
  it gives the angle by which each steered source turns the analysis at each hour.
- `measure.json` (`../measure.py`): one entry for each of the 284 runs. Each entry has
  the model, the weather source and the option. At 3, 5, 10 and 20 miles it gives the
  path (`path`), the bearing of the highest air. It also gives the arc at or above 0.18
  µg/m³ (`from` and `to`) and the arc's center (`center`). A ring where the run stays
  under the line is `null`.
- `footprints.npz` (`../measure.py`): for each run, where its air at the ground is at or
  above 0.18 µg/m³, on one common grid (`lat`, `lon`). The keys are
  `MODEL|WEATHER|OPTION`. The agreement maps of Figure 3 come from this file. It leaves
  out the runs on finer cells (`fine`).
- `sites.json` (`../measure.py`): the highest mean air (µg/m³) at EPA's sites AS01 to
  AS04, AS06 and AS12, for the 7% case. It gives the values of each weather source's run
  with the published settings.
  - `hour` is the highest hourly mean. `five_min` is the highest 5-minute mean, for every
    run but the Army's map. Both read the field bilinearly at the site.
  - `hour_cells` and `five_min_cells` give the value in the nearest cell (`nearest`) for
    each site. They also give the range of the 3 by 3 cells around it (`low`, `high`).
  - `dose` is the dose (µg·h/m³) at all 43 of EPA's air sites: the mean air times the
    hours. A filter holds the dose times its flow.
  - For the tracker, `fine` holds the same values from the run on cells of about 0.17 km.
- `skill.json` (`../station_skill.py`): each analysis' mean error and mean absolute error
  in 10 m wind direction at the stations. It gives them for the 18 airports, all 21
  stations and the 5 stations within 16 miles.

`../report.py` reads these files and writes `../numbers.json`, the report's tables, its
figures and `../plume_direction.html`.

The tracker's 252 runs are not saved here, because they are large (about 73 MB).
`../run_members.py WORK` makes them again in `WORK/members`. The runs with the published
settings also keep the dose (`dose`).
