# Where did the Nov. 25 plume go? A comparison of 535 model runs

**Iowa Lead Tracker (iowaleadtracker.com) · Preliminary analysis, pending peer review**

At 9 a.m. CST on Nov. 25, 2026, the Army detonated lead azide at the Iowa Army Ammunition
Plant. This report compares the paths of 535 model runs of the cloud. It asks which way
the cloud went, and how sure that answer is. It builds on the [monitor-placement
brief](../monitor-placement-brief/README.md), which studies two of these runs in detail.

*Last updated Dec. 9, 2026, 9:09 a.m. CST. This is a draft for review. It is not on the
site.*

> **Unofficial.** This is a screening analysis by a private citizen, not from the Army or
> any government agency. Don't use it to decide if you're safe; follow official
> instructions. Every path here is a model estimate for an assumed release. It is not a
> measurement, and nothing here says how much lead reached any place.

## Abstract

At 9 a.m. the forecasts sent the cloud toward a bearing of about 229°, a little south of
southwest. Models rerun afterward on analyzed weather send it toward about 221°. At 10
miles, 8° is about 1.4 miles. That difference decides whether EPA's four continuous lead
monitors were in the cloud. This report runs the tracker on 31 weather sources with 16
model options each. It adds 28 HYSPLIT runs, 10 saved tracker runs and the Army's map.

The model options move the path by 2.2° or less in the median. The weather sources move
it from 205° to 238°. The analyses put the path at 214° to 234° (10th to 90th percentile at
10 miles), or at 214° to 226° without GFS. Analyses turned to the winds of nearby stations
give 228° with three airports, and 218° with the airports and two road stations. The
station data alone can't choose between the two.

EPA's continuous monitors posted almost no lead. For the nearest monitor to see nothing,
the paths at 225° or more need a release 1,000 to 3,000 times smaller than the 7% case.
The paths at 222° or less need one 4 to 480 times smaller. On balance, the evidence favors
a path toward 214° to 222°. It does not rule out 229°.

## Summary

1. **The weather, not the model's options, sets the path.** Over 31 weather sources, no
   option moves the median path at 10 miles by more than 2.2° (Table 4). The four
   deposition schemes and the three residual-layer choices move it by 0.2° or less.
2. **The forecasts at 9 a.m. agreed on about 229°.** Six forecast sources give a median of
   229°, and 222° to 234° from the 10th to the 90th percentile (Table 6). The Army's
   final ground map lies along about 236°.
3. **The analyses point farther south.** Eight analyses give a median of 221°. Without
   GFS, their range is 214° to 226°. At 18 airports of the region, GFS turns the wind 12°
   clockwise on average. The other seven analyses are within 3.1° (Table 2).
4. **The stations near the plant disagree.** Burlington airport and the road station on
   US 34 are 3.1 miles apart, and their winds differ by 14° to 28°. Mount Pleasant
   airport and the road station on US 218 are 4.1 miles apart, and differ by 50° to 70°
   (Table 1).
5. **So the analyses turned to the stations give two answers.** Turned to the three
   airports, they give a median of 228°. Turned to the airports and the two road
   stations, they give 218°. The road stations alone give 210°.
6. **EPA's continuous monitors favor the southern paths.** Runs at 225° or more put 6.7 to
   19 µg/m³ at AS01 in the 7% case. Runs at 222° or less put 0.026 to 3.1 µg/m³ there,
   and 0.33 µg/m³ or less at AS02 to AS04 (Table 7, Figure 4).
7. **Taken together, the evidence favors a path toward 214° to 222°.** The HRRR, ECMWF
   IFS and ERA5 analyses, HYSPLIT on NOAA's archived weather and the analyses turned to
   all five stations lie there. That path crosses the area of EPA's filter sites AS06 and
   AS12, not the continuous monitors. A path near 229° stays possible only with a much
   smaller release.

## Data

### Weather sources

The report groups its weather sources in four sets. The forecasts are what the site had at
9 a.m. The site's saved file of that morning (pulled at 8:36 a.m. CST) holds the HRRR,
RRFS, GFS and ECMWF forecasts from Open-Meteo (Zippenfenig 2023). This set also has the
site's own 9 a.m. map, five runs of the tracker as it ran that morning. It has HYSPLIT
(Stein et al. 2015) on NOAA's 13Z HRRR forecast (three runs), and the Army's final ground
map (U.S. Army 2026a).

The analyses are model weather served after the fact. Open-Meteo serves past hours from
each model's runs that cover them; this report calls these the analyses, as the brief
does. The HRRR (Dowell et al. 2022) is here twice: as served at 6:51 p.m. CST on Nov. 25
for the brief, and on Dec. 9. The RRFS, ECMWF IFS (0.25°), ICON, GEM and GFS are as
served on Dec. 9. The GFS is Open-Meteo's `gfs_global`, the GFS alone. Open-Meteo's GFS
blend gives the HRRR over the US for the first two days.

Open-Meteo's archive gives two more analyses. ERA5 (Hersbach et al. 2020) is ECMWF's
reanalysis on a 0.25° grid, and the report asks for it by name. Without a model name, the
archive gives ECMWF's 9 km IFS, not ERA5. The two ECMWF IFS analyses share one weight in
the pooled numbers, as the two copies of the HRRR do.

At the plant, the archive's default mixing height is the same as that of the 9 km IFS in
Open-Meteo's forecast service at all 48 hours. Both come from the same grid point
(`report.py`, `archive_check`). The tracker's code calls this archive answer "ERA5"
(`dispersal/met.py`); this report calls it the 9 km IFS.

The analyses also include HYSPLIT on NOAA Air Resources Laboratory's archived HRRR. These
are the postmortem's 23 saved runs, with the published run and its tests. They also
include the site's two archived HYSPLIT overlays, in HYSPLIT's two deposition modes
([`hysplit-archived`](../../hysplit-archived/README.md)).

The last two sets are the analyses turned, hour by hour, to the winds that stations near
the plant reported. The section "How the analyses are turned to the stations" gives the
method.

### Station reports

No station measured the wind at the plant. Three airports surround it: Burlington (BRL),
7.9 miles east-southeast; Fort Madison (FSW), 10.7 miles south-southwest; and Mount
Pleasant (MPZ), 15.8 miles northwest. Their reports come from the Iowa Environmental
Mesonet's ASOS service (Iowa Environmental Mesonet 2026a). Two Iowa DOT road stations are
also near: on US 34 at Burlington (RBUI4) and on US 218 at Mount Pleasant (RMPI4). Their
reports come from the same service's road-weather network (Iowa Environmental Mesonet
2026b).

Table 1 gives each station's wind from 9 a.m. to noon, while the cloud crossed the area.
Each value is the vector mean of the reports within 20 minutes of the hour. Figure 1 shows
the same winds on a map.

*Table 1. The winds near the plant, 9 a.m. to noon CST, Nov. 25. Directions are where the
wind comes from. "At the source" rows are the interpolations of "How the analyses are
turned to the stations" and the HRRR analysis as the brief uses it.*

<!-- table:winds -->
| Station or estimate | Miles from the source | 9 a.m. | 10 a.m. | 11 a.m. | Noon |
|---|---|---|---|---|---|
| Burlington airport (BRL) | 7.9 | 50° at 8 kt | 50° at 13 kt | 50° at 11 kt | 50° at 15 kt |
| Fort Madison airport (FSW) | 10.7 | 10° at 9 kt | 18° at 11 kt | 20° at 9 kt | 5° at 10 kt |
| Mount Pleasant airport (MPZ) | 15.8 | 45° at 6 kt | 40° at 8 kt | 60° at 11 kt | 60° at 10 kt |
| Road station, US 34 (RBUI4) | 8.9 | 22° at 7 kt | 33° at 11 kt | 36° at 16 kt | 34° at 14 kt |
| Road station, US 218 (RMPI4) | 16.1 | 355° at 3 kt | 349° at 5 kt | 350° at 6 kt | 350° at 6 kt |
| At the source: the three airports | 0 | 43° at 7 kt | 44° at 11 kt | 50° at 11 kt | 48° at 12 kt |
| At the source: airports and road stations | 0 | 31° at 7 kt | 36° at 11 kt | 39° at 11 kt | 36° at 12 kt |
| At the source: road stations only | 0 | 19° at 6 kt | 28° at 9 kt | 32° at 13 kt | 30° at 12 kt |
| At the source: HRRR analysis, 10 m | 0 | 26° at 7 kt | 29° at 10 kt | 38° at 11 kt | 40° at 12 kt |
| At the source: HRRR analysis, 80 m | 0 | 28° at 10 kt | 30° at 12 kt | 40° at 14 kt | 41° at 15 kt |
<!-- /table:winds -->

![Four maps, one for each hour from 9 a.m. to noon. Arrows at the five stations point downwind. Arrows at the modeled source show the three interpolations and the HRRR analysis.](figures/station_winds.png)

*Figure 1. The winds near the plant from 9 a.m. to noon CST. Arrows point downwind, and
their lengths are in proportion to speed. Black: the stations. Colors: the winds at the
modeled source from the three airports, all five stations, the road stations alone and the
HRRR analysis at 10 m.*

The stations near the plant disagree with each other. Burlington airport reads 50° at
every hour, while the US 34 road station, 3.1 miles away, reads 22° to 36°. The US 218
road station reads 349° to 355° at 3 to 6 kt. Mount Pleasant airport, 4.1 miles away,
reads 40° to 60° at 6 to 11 kt. So the airports and the road stations point to different
paths.

To check the analyses' winds, the report also scores each analysis against 21 stations of
the region at 9 and 10 a.m. These are 18 airports and three road stations within 84 miles.
These are the reports that the postmortem keeps in `../data/station_vs_hrrr.json`. The
models' winds are Open-Meteo's at each station's point.

*Table 2. Each analysis' error in 10 m wind direction at the stations, 9 and 10 a.m. CST.
The error is the model's direction minus the station's; positive is clockwise. Reports
under 3 kt are left out.*

<!-- table:skill -->
| Model | 18 airports: mean | mean absolute | All 21 stations: mean | mean absolute | 5 stations within 16 mi: mean | mean absolute |
|---|---|---|---|---|---|---|
| HRRR | +0.3° | 8.7° | +2.6° | 10.4° | +6.0° | 19.6° |
| RRFS | +3.0° | 10.5° | +5.5° | 12.0° | +13.4° | 19.8° |
| ECMWF IFS 0.25° | −3.1° | 8.2° | −0.9° | 10.0° | +8.2° | 18.5° |
| ECMWF IFS 9 km | −1.1° | 7.8° | +1.1° | 10.0° | +12.8° | 21.0° |
| ERA5 | −0.7° | 8.1° | +2.0° | 9.9° | +12.1° | 19.5° |
| ICON | −1.3° | 8.5° | +1.1° | 9.8° | +10.3° | 18.5° |
| GEM | +1.5° | 7.5° | +4.0° | 9.8° | +14.6° | 19.8° |
| GFS | +12.4° | 13.1° | +15.4° | 15.9° | +26.9° | 27.1° |
<!-- /table:skill -->

At the 18 airports, seven analyses are within 3.1° of the reports on average, with mean
absolute errors of 7.5° to 10.5°. GFS turns the wind 12° clockwise on average. A wind from
farther clockwise sends the cloud farther west, so GFS's path is too far west if this
error holds at the plant. At the five stations within 16 miles every analysis is clockwise
of the reports, by 6° to 27° on average. These errors are larger because the two road
stations differ much from the models and from the nearby airports.

### What each analysis gives at each height

The tracker uses each model's winds at 10 m, at one height near 100 m and on eight
pressure levels. It also uses the model's mixing height. Table 3 gives what each analysis
has at the plant from 9 to 11 a.m. The 975 hPa level is near 250 m, at the modeled cloud
top of 251 m. The 9 a.m. forecasts of the HRRR, RRFS, GFS and ECMWF have the same levels as
their analyses.

*Table 3. What each analysis gives at the plant, 9 to 11 a.m. CST, Nov. 25, from the files
in `data/weather/`.*

<!-- table:levels -->
| Model | Pressure levels with wind (of 8) | 975 hPa (near 250 m) | Wind near 100 m | Mixing height |
|---|---|---|---|---|
| HRRR | 8 | yes | 80 m | yes |
| RRFS | 8 | yes | 120 m | yes |
| ECMWF IFS 0.25° | 4 (none at 975, 950, 900, 800 hPa) | no | 120 m | yes, from the 9 km IFS |
| ECMWF IFS 9 km | 0 | no | 100 m | yes |
| ERA5 | 0 | no | 100 m | yes |
| ICON | 8 | yes | 120 m | no |
| GEM | 7 (none at 975 hPa) | no | 120 m | no |
| GFS | 8 | yes | 120 m | yes |
<!-- /table:levels -->

Above the level near 100 m, the tracker interpolates linearly through the pressure levels
that a model has. So with no 975 hPa level, the wind at the cloud top comes from the
levels below and above it. The 9 km IFS and ERA5 have no pressure levels. Above 100 m,
their wind keeps the direction that it has at 100 m. Without a mixing height, the
tracker uses a default for the stability class (`dispersal/met.py`).

### EPA's readings

EPA had four continuous lead monitors (Xact), AS01 to AS04, on a line from 3.6 to 27.3
miles out along 232° to 235°. Of 263 readings that they posted from the blast through 6:36
a.m. the next day, 246 were zero. The highest was 0.010 µg/m³ (the brief, Table 3). On the
day of the blast they averaged over 5 minutes from 7 a.m. to 2 p.m. (EPA 2026d). The
maker's detection limit for lead in a 5-minute sample is 0.0064 µg/m³ (SCI 2024).

## Methods

### The model runs

The tracker runs the blast in the site's lowest case, with 7% of the lead airborne (219
kg). It uses the site's settings, with the release at the two magazines, as in the brief
(`../scripts/run_tracker.sh`). Each run lasts 8 hours in steps of one minute. The report
keeps each run's highest hourly mean of lead in the air at the ground.

Each weather source has 16 runs: the site's settings, and 15 runs with one setting changed
each (Table 4). The options are the tracker's own; [MODEL.md](../../../../MODEL.md) and
[TURBULENCE.md](../../../../TURBULENCE.md) describe them. Four change the deposition. One
uses the scheme of Emerson et al. (2020). Three use the schemes of EPA's regulatory
models: ISC3 (EPA 1995), CALPUFF (Scire et al. 2000) and AERMOD (EPA 2026k). Others change
the spread, the wind that moves a puff, the vertical motion, the residual layer, the
lowest crosswind turbulence and the cloud top.

The HYSPLIT runs and the tracker's saved runs come from the postmortem's saved fields
(`../data/fields`), already for the 7% case. The script scales the site's two HYSPLIT
overlays to the same case. The Army's map is for its own case, 26% of the
lead airborne. So this report reads only its direction, from its 5 µg/ft² ground zone.

### How the analyses are turned to the stations

An analysis gives the tracker much more than a wind at one point. It gives winds at 10 m,
near 100 m and on eight pressure levels, on a 5 × 5 grid. It also gives cloud, sunshine,
rain, mixing height and temperature. So this report keeps an analysis for all of that, and
changes only the direction of its winds (`steer.py`):

1. For each station and hour, it takes the vector mean of the reports within 20 minutes
   of the hour.
2. It interpolates the stations' winds to the modeled source. The three airports make a
   triangle around the plant, so they get linear weights: BRL 0.56, MPZ 0.30 and FSW
   0.14. With the road stations there is no single triangle. So each station gets a weight
   in proportion to 1 / distance²: BRL 0.35, US 34 0.28, FSW 0.19, MPZ 0.09 and US 218
   0.09.
3. At each hour it turns the wind at every level and every grid point by one angle. This
   is the angle from the analysis' 10 m wind at the source to the stations' wind. The
   speeds stay as analyzed, and so does the turn of the wind with height.

An hour with no report from one of the stations keeps the analysis. Two single tests use
the HRRR. One turns only the winds at 10 m and near 100 m. The other uses the road
stations alone. The pooled numbers leave both out.

### The path

A run's path at a distance is the bearing from the modeled source, between 150° and 300°,
where its air is highest (`plume_lib.measure`). The field is first smoothed over one cell,
and then read along a circle every quarter degree. This is the measure that the brief
uses. The arc at a distance is the set of bearings, through the path, where the air is at
or above 0.18 µg/m³. That is the line on the Army's air map, which the brief draws for the
7% case. For the Army's map, the path and the arc are those of its 5 µg/ft² zone.

The tracker's map cells are about 0.66 km wide, so they limit how fine the path can be. On
test plumes with a known bearing, on cells of that size, the measure finds the path within
0.9° at 10 and 20 miles. At 3 and 5 miles it finds it within 2.7°. The arc's center is
within 0.3° at every distance (`tests/test_plume_report.py`). So this report compares
paths at 10 miles.

### Pooled numbers and agreement maps

The pooled numbers are percentiles of the paths of a set of weather sources (Table 6).
Each weather source has the same weight, and so does each of its runs. The two copies of
Open-Meteo's HRRR share one weight, and so do the two ECMWF IFS analyses. The pooled
numbers leave out the Army's map, which measures a different thing. They also leave out
the brief's saved HRRR run, a copy of a run already here, and the two single tests above.

An agreement map gives, at each place, the weighted share of a set's runs whose air there
is at or above 0.18 µg/m³ (Figure 3). It shows where the models agree. It is not a
probability: the runs are not a random sample of what could have happened.

## Results

### The model options move the path by a few degrees

*Table 4. How far each option moves the path at 10 miles, against the run with the site's
settings on the same weather. Positive is clockwise (farther west).*

<!-- table:options -->
| Option | Weather sources | Median shift | Smallest to largest |
|---|---|---|---|
| Transport wind: the mean over the puff's depth | 31 | +2.2° | −1.0° to +6.5° |
| CALPUFF's puff split (with the depth wind) | 31 | +2.2° | −1.0° to +6.5° |
| Spread: Briggs's curves, not the turbulence scheme | 31 | −1.8° | −4.5° to +5.8° |
| Vertical: HYSPLIT-style particles | 31 | +1.8° | −1.2° to +4.0° |
| Cloud top 61 m, not 251 m | 31 | −1.0° | −2.8° to +0.5° |
| Cloud top 115 m, not 251 m | 31 | −0.8° | −2.5° to +0.5° |
| Deposition: Emerson et al., not Zhang et al. | 31 | +0.0° | +0.0° to +0.2° |
| Deposition: ISC3's scheme | 31 | +0.0° | +0.0° to +0.0° |
| Deposition: CALPUFF's scheme | 31 | +0.0° | +0.0° to +0.0° |
| Deposition: AERMOD's scheme | 31 | +0.0° | +0.0° to +0.2° |
| Transport wind: no higher than the mixing height | 31 | +0.0° | +0.0° to +0.0° |
| Residual layer: returned lead mixed at once | 31 | +0.0° | +0.0° to +0.0° |
| Residual layer: returned lead held aloft | 31 | +0.0° | +0.0° to +0.0° |
| No residual layer | 31 | +0.0° | +0.0° to +0.0° |
| Lowest crosswind turbulence 0.5 m/s | 31 | +0.0° | −0.8° to +0.5° |
<!-- /table:options -->

The wind that moves a puff matters most. The mean wind over a puff's depth moves the path
by 2.2° clockwise in the median, and by up to 6.5°. CALPUFF's puff split acts only when the
mixing height falls in the evening. So at 10 miles its shift is that of the depth wind,
which it turns on.

Briggs's spread and HYSPLIT-style particles move the path by about 2°. A lower cloud top
moves it by about 1° counterclockwise. The deposition schemes and the residual-layer
choices move it by 0.2° or less.

### The weather sets the path

*Table 5. Each weather source's path at 5, 10 and 20 miles, from its run with the
published settings. The range of its runs and its arc above 0.18 µg/m³ are at 10 miles. †:
not in the pooled numbers.*

<!-- table:sources -->
| Weather source | Runs | 5 mi | 10 mi | 20 mi | 10 mi, over the options | Arc at 10 mi |
|---|---|---|---|---|---|---|
| **Forecast at 9 a.m.** | | | | | | |
| Army's final ground map (5 µg/ft², 26% case) † | 1 | – | 236° | 229° | 236–236° | 232–240° |
| Tracker, site's 9 a.m. map (code of Nov. 25) | 5 | 227° | 229° | 231° | 226–229° | 218–240° |
| HYSPLIT, 13Z HRRR forecast | 3 | 232° | 234° | 233° | 232–234° | 220–246° |
| Tracker, HRRR forecast | 16 | 227° | 228° | 230° | 226–230° | 219–238° |
| Tracker, RRFS forecast | 16 | 230° | 232° | 232° | 229–234° | 222–241° |
| Tracker, GFS forecast | 16 | 236° | 234° | 235° | 234–237° | 226–244° |
| Tracker, ECMWF forecast | 16 | 220° | 222° | 227° | 219–225° | 212–231° |
| **Analyzed afterward** | | | | | | |
| HYSPLIT, NOAA ARL's archived HRRR | 25 | 210° | 216° | 217° | 205–218° | 198–231° |
| Tracker, HRRR, brief's saved run † | 5 | 211° | 214° | 216° | 212–214° | 204–226° |
| Tracker, HRRR (served Nov. 25, 6:51 p.m.) | 16 | 211° | 214° | 216° | 210–216° | 204–226° |
| Tracker, HRRR (served Dec. 9) | 16 | 213° | 215° | 216° | 210–216° | 204–226° |
| Tracker, RRFS | 16 | 223° | 226° | 227° | 224–228° | 215–236° |
| Tracker, ECMWF IFS 0.25° | 16 | 216° | 218° | 222° | 215–221° | 208–227° |
| Tracker, ECMWF IFS 9 km (archive) | 16 | 219° | 220° | 222° | 220–220° | 211–230° |
| Tracker, ERA5 reanalysis | 16 | 217° | 219° | 220° | 218–219° | 210–228° |
| Tracker, ICON | 16 | 223° | 225° | 232° | 224–231° | 216–236° |
| Tracker, GEM | 16 | 227° | 226° | 232° | 226–232° | 218–237° |
| Tracker, GFS | 16 | 232° | 234° | 234° | 233–237° | 225–243° |
| **Turned to three airports** | | | | | | |
| Tracker, HRRR, near-ground wind only † | 16 | 225° | 224° | 220° | 223–224° | 214–233° |
| Tracker, HRRR | 16 | 229° | 229° | 231° | 226–233° | 220–242° |
| Tracker, RRFS | 16 | 226° | 227° | 228° | 225–230° | 218–238° |
| Tracker, ECMWF IFS 0.25° | 16 | 228° | 230° | 234° | 228–234° | 220–239° |
| Tracker, ECMWF IFS 9 km | 16 | 226° | 226° | 225° | 225–226° | 217–235° |
| Tracker, ERA5 | 16 | 226° | 226° | 226° | 226–226° | 218–234° |
| Tracker, ICON | 16 | 231° | 232° | 237° | 230–238° | 222–243° |
| Tracker, GEM | 16 | 229° | 230° | 234° | 228–234° | 220–240° |
| Tracker, GFS | 16 | 226° | 225° | 226° | 224–228° | 216–234° |
| **Turned to airports and road stations** | | | | | | |
| Tracker, HRRR, road stations only † | 16 | 208° | 210° | 212° | 206–212° | 198–222° |
| Tracker, HRRR | 16 | 218° | 220° | 222° | 216–222° | 209–232° |
| Tracker, RRFS | 16 | 217° | 217° | 218° | 215–220° | 207–228° |
| Tracker, ECMWF IFS 0.25° | 16 | 216° | 220° | 225° | 218–223° | 210–230° |
| Tracker, ECMWF IFS 9 km | 16 | 216° | 216° | 216° | 215–216° | 206–226° |
| Tracker, ERA5 | 16 | 215° | 216° | 216° | 215–216° | 207–224° |
| Tracker, ICON | 16 | 220° | 221° | 227° | 219–227° | 212–232° |
| Tracker, GEM | 16 | 218° | 219° | 224° | 217–224° | 209–229° |
| Tracker, GFS | 16 | 214° | 214° | 216° | 214–218° | 205–224° |
<!-- /table:sources -->

![Dot plot. One row for each weather source, in four groups. Each dot is one run's path at 10 miles.](figures/paths_10mi.png)

*Figure 2. Each run's path at 10 miles, by weather source. Large dots are the runs with
the published settings. The gray band holds the bearings of EPA's continuous monitors, and
the dotted lines those of the filter sites AS06 and AS12. Hollow dots and †: not in the
pooled numbers.*

Within a weather source, the tracker's 16 runs differ by less than 1° to 8°. HYSPLIT's 25
runs on archived weather differ by 13°, because they also move the start in place and
time. The published runs of the pooled sources lie at 214° to 234°. The forecasts lie at
222° to 234°, with the Army's map at 236°, and the analyses at 214° to 234°. Among the
analyses, the HRRR, the two ECMWF IFS analyses and ERA5 lie at 214° to 220°. RRFS, ICON
and GEM lie at 225° to 226°, and GFS at 234°.

### Pooled paths

*Table 6. The pooled paths at 10 miles. Each weather source has the same weight.*

<!-- table:pooled -->
| Weather sources pooled | Sources | Runs | 10th percentile | Median | 90th percentile | Lowest–highest |
|---|---|---|---|---|---|---|
| Forecast at 9 a.m. | 6 | 72 | 222° | 229° | 234° | 219–237° |
| Analyzed afterward | 8 | 169 | 214° | 221° | 234° | 205–237° |
| Analyzed afterward, without GFS | 7 | 153 | 214° | 220° | 226° | 205–232° |
| Turned to three airports | 7 | 128 | 225° | 228° | 232° | 224–238° |
| Turned to three airports, without GFS | 6 | 112 | 226° | 229° | 232° | 225–238° |
| Turned to airports and road stations | 7 | 128 | 214° | 218° | 221° | 214–227° |
| Turned to airports and road stations, without GFS | 6 | 112 | 216° | 219° | 221° | 215–227° |
<!-- /table:pooled -->

![Four maps of the share of runs at or above 0.18 µg/m³, one for each set of weather sources.](figures/agreement_map.png)

*Figure 3. Agreement maps: the share of each set's runs whose air is at or above 0.18
µg/m³ (7% case). Each weather source has the same weight. The orange outline is the
Army's 5 µg/ft² ground zone (26% case). This is model agreement, not probability.*

The forecasts and the analyses turned to the airports agree: a median of 228° to 229°,
along the line of the continuous monitors. The analyses and the analyses turned to all
five stations agree too: a median of 218° to 221°, between AS01 and the filter sites.
The spread within each set is 7° to 20° from the 10th to the 90th percentile.

### What the runs put at EPA's sites

*Table 7. The highest hourly mean of lead in air at the ground at EPA's sites (µg/m³, 7%
case). Each row is a weather source's run with the published settings. AS01 to AS04 are
the continuous monitors; AS06 and AS12 are filter sites. Under 0.001 is shown as 0.*

<!-- table:sites -->
| Run with the published settings | Path at 10 mi | AS01 | AS02 | AS03 | AS04 | AS06 | AS12 |
|---|---|---|---|---|---|---|---|
| **Forecast at 9 a.m.** | | | | | | | |
| Tracker, site's 9 a.m. map (code of Nov. 25) | 229° | 13 | 3.0 | 1.7 | 0.81 | 0.43 | 0 |
| HYSPLIT, 13Z HRRR forecast | 234° | 7.7 | 2.0 | 0.91 | 0.62 | 0.30 | 0.035 |
| Tracker, HRRR forecast | 228° | 14 | 1.9 | 1.4 | 0.74 | 0.13 | 0 |
| Tracker, RRFS forecast | 232° | 19 | 5.5 | 2.6 | 0.90 | 0 | 0 |
| Tracker, GFS forecast | 234° | 18 | 7.1 | 3.4 | 1.9 | 0 | 0 |
| Tracker, ECMWF forecast | 222° | 1.4 | 0.0015 | 0.20 | 0.24 | 8.8 | 0.41 |
| **Analyzed afterward** | | | | | | | |
| HYSPLIT, NOAA ARL's archived HRRR | 216° | 0.39 | 0.014 | 0 | 0 | 6.1 | 4.0 |
| Tracker, HRRR, brief's saved run † | 214° | 0.45 | 0 | 0 | 0 | 9.6 | 8.8 |
| Tracker, HRRR (served Nov. 25, 6:51 p.m.) | 214° | 0.45 | 0 | 0 | 0 | 9.6 | 8.8 |
| Tracker, HRRR (served Dec. 9) | 215° | 0.30 | 0 | 0 | 0 | 10 | 9.0 |
| Tracker, RRFS | 226° | 7.5 | 0.27 | 0.26 | 0.12 | 1.5 | 0.0080 |
| Tracker, ECMWF IFS 0.25° | 218° | 0.29 | 0 | 0.0052 | 0.0087 | 15 | 6.1 |
| Tracker, ECMWF IFS 9 km (archive) | 220° | 0.93 | 0 | 0.0056 | 0.0072 | 9.2 | 0.75 |
| Tracker, ERA5 reanalysis | 219° | 0.30 | 0 | 0 | 0 | 11 | 2.1 |
| Tracker, ICON | 225° | 6.7 | 0.39 | 1.4 | 1.3 | 0.78 | 0.0046 |
| Tracker, GEM | 226° | 12 | 0.59 | 1.3 | 1.1 | 0.026 | 0 |
| Tracker, GFS | 234° | 18 | 6.2 | 2.8 | 1.6 | 0 | 0 |
| **Turned to three airports** | | | | | | | |
| Tracker, HRRR, near-ground wind only † | 224° | 9.7 | 0.0015 | 0 | 0 | 0.19 | 0.0055 |
| Tracker, HRRR | 229° | 16 | 4.3 | 2.4 | 1.0 | 0.034 | 0 |
| Tracker, RRFS | 227° | 14 | 1.2 | 0.37 | 0.20 | 0.16 | 0 |
| Tracker, ECMWF IFS 0.25° | 230° | 16 | 3.7 | 2.6 | 0.84 | 0.020 | 0 |
| Tracker, ECMWF IFS 9 km | 226° | 13 | 0.071 | 0.044 | 0.024 | 0.038 | 0 |
| Tracker, ERA5 | 226° | 9.8 | 0.055 | 0.10 | 0.056 | 0.057 | 0 |
| Tracker, ICON | 232° | 15 | 5.1 | 1.2 | 0.33 | 0 | 0 |
| Tracker, GEM | 230° | 18 | 2.4 | 2.4 | 0.97 | 0 | 0 |
| Tracker, GFS | 225° | 7.2 | 0.012 | 0.030 | 0.032 | 0.45 | 0.0010 |
| **Turned to airports and road stations** | | | | | | | |
| Tracker, HRRR, road stations only † | 210° | 0.039 | 0 | 0 | 0 | 4.6 | 4.4 |
| Tracker, HRRR | 220° | 3.1 | 0 | 0.0011 | 0.0015 | 11 | 2.6 |
| Tracker, RRFS | 217° | 0.95 | 0 | 0 | 0 | 13 | 7.2 |
| Tracker, ECMWF IFS 0.25° | 220° | 0.35 | 0 | 0.071 | 0.070 | 13 | 2.4 |
| Tracker, ECMWF IFS 9 km | 216° | 0.27 | 0 | 0 | 0 | 13 | 7.9 |
| Tracker, ERA5 | 216° | 0.026 | 0 | 0 | 0 | 14 | 8.7 |
| Tracker, ICON | 221° | 2.3 | 0.0024 | 0.095 | 0.33 | 6.8 | 0.64 |
| Tracker, GEM | 219° | 0.78 | 0 | 0 | 0.014 | 12 | 3.0 |
| Tracker, GFS | 214° | 0.032 | 0 | 0 | 0 | 11 | 8.1 |
<!-- /table:sites -->

![Two scatter plots of the modeled lead at AS01 and at AS02 against each run's path, on a log scale.](figures/monitors.png)

*Figure 4. What each run with the published settings puts at AS01 and AS02, against its
path at 10 miles. Lines: the Army's air line, the maker's 5-minute detection limit and
each monitor's highest posted reading.*

The published runs fall in two sets, with no path between 222° and 225°. All 17 runs at
225° or more put 6.7 to 19 µg/m³ at AS01. That is about 1,000 to 3,000 times the maker's
5-minute detection limit. The 15 runs at 222° or less put 0.026 to 3.1 µg/m³ at AS01, 4 to
480 times the limit. They put 0.33 µg/m³ or less at AS02 to AS04. The model's air is in
proportion to the release, so each ratio is how much smaller the release must be for AS01
to see nothing.

The monitors averaged over 5 minutes, and the 5-minute peak of a cloud that passes is
higher than its hourly mean. So these ratios are the least that the release must shrink.
In every southern run, the filter site AS06 gets 6.1 to 15 µg/m³, and AS12 gets 0.41 to
9.0. In the northern runs, AS06 gets 1.5 µg/m³ or less. EPA reports these filters as
non-detect but gives no detection limit. So they can't test these paths yet (the brief,
"What EPA's filter results can and can't show").

## Discussion

The forecasts and the analyses disagree by about 8°. The analyses are the better guide to
the wind of that morning. They blend observations into the model, and seven of eight match
the region's airports within 3.1° on average. GFS does not, and it gives the most western
path of the analyses.

The stations near the plant split the answer. The three airports turn the analyses to the
forecasts' path. The airports and the road stations turn them to the analyses' own path.
Two stations a few miles apart can differ by 50° to 70°, so the wind at the plant is not
known within that range. The data here don't say which stations represent the plant best.
The brief notes that the mean of the five nearest stations, 28° and 31° at 9 and 10 a.m.,
is nearer the analysis.

EPA's monitors give a third line of evidence. They saw almost nothing. On a path near 229°
that needs a release at least 1,000 times smaller than the 7% case. On a path near 220° a
release 4 to 480 times smaller suffices. Neither account is ruled out; a much smaller
release fits both. But for any release larger than about a thousandth of the 7% case, the
readings fit the southern paths better.

Taken together, the analyses, HYSPLIT on NOAA's archived weather and the monitors'
readings favor a path toward 214° to 222°. The airports alone favor 229°. A reader should
take the southern path as the more likely one, not as a fact.

## Limits

- **Model estimates, not measurements.** Every path is a model result for an assumed
  release. None says where lead went, or how much.
- **No wind measurement at the plant.** Every turned run depends on how well the nearby
  stations represent the plant. They disagree by up to 70° over 4 miles.
- **One angle for the whole column.** The turned runs turn every level by the surface
  correction. No station measured the wind aloft, and the modeled cloud top is 251 m.
- **Not a probability.** The weather sources and options are the ones at hand, not a
  random sample. The percentiles and the agreement maps show how the models agree.
- **The cells.** At 3 and 5 miles, the tracker's map cells can move a path by up to
  about 3°. At 10 miles they move it by less than 1°.
- **The analyses as served now.** Open-Meteo can serve past hours again with small
  changes. The two copies of the HRRR differ by about 1° at 10 miles.
- **Winds aloft.** The 0.25° and 9 km ECMWF IFS, ERA5 and GEM have no wind at 975 hPa,
  near the cloud top. The 9 km IFS and ERA5 have no pressure levels at all (Table 3).
  ICON and GEM have no mixing height.
- **The assumed release.** The amount, the particle sizes and the cloud's height are
  assumptions (see the brief). A lower cloud top moves the path by about 1°.
- **The filters.** EPA's filter results can't test the southern path until EPA publishes
  their detection limit and flow.

## Reproduce it

Run these commands from the repository root, with Python 3.10 or later:

```bash
pip install numpy scipy matplotlib pillow
python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/report.py
```

The script rewrites `numbers.json` and the six tables above from the files in
[`data/`](data/README.md). It redraws the four figures in `figures/` and writes this page
as `plume_direction.html`. It needs no network, and it takes under a minute.

To make the 496 tracker runs and their measures again, run `reproduce.sh` with a work
folder. It turns the analyses to the stations, runs the tracker, measures every run and
then runs `report.py`. It needs no network, and takes about 40 minutes with 4 runs at a
time.

```bash
scenarios/iowa-aap-lead-azide/postmortem/plume-direction/reproduce.sh /tmp/plume-work
```

| To check | Run | Needs |
|---|---|---|
| The tables, numbers, figures and page, from the saved results | `report.py` | Python |
| The station winds and the turned weather | `steer.py WORK` | Python |
| The 496 tracker runs | `run_members.py WORK` | Python; about 40 minutes with 4 at a time |
| Each run's path, footprint and values at EPA's sites | `measure.py WORK` | the runs |
| The analyses' errors at the stations | `station_skill.py` | Python |
| The station reports and the model weather, pulled again | `fetch.py OUT_DIR` | network; a new pull will differ a little |
| Everything above but the pull | `reproduce.sh WORK` | about 40 minutes |

The HYSPLIT runs are saved fields in `../data/fields`. To make them again, you need
HYSPLIT, which is NOAA's and which this repository does not include (the brief, "Reproduce
it").

The code is in nine short files:

- `plume_lib.py`: the sources, the wind arithmetic and the measure of a path
- `steer.py`: the stations' winds and the turned weather
- `run_members.py`: the tracker runs
- `measure.py`: each run's path, footprint and values at EPA's sites
- `station_skill.py`: the analyses' errors at the stations
- `report.py`: the numbers and the tables
- `report_figures.py`: the figures
- `report_page.py`: this page as HTML
- `fetch.py`: a new pull of the data

## Questions and answers

**Why not use one best model?**
No single source is known to be right for that morning. The analyses match the region's
airports well on average but disagree with the stations nearest the plant. Many sources
show how far the answer can move.

**Why turn the analyses, and not use the stations' winds alone?**
The tracker needs winds aloft, mixing heights and the rest of the weather on a grid. The
stations give only a surface wind at a few points. So the report keeps the analyses and
turns only their direction.

**Why do two stations a few miles apart differ so much?**
Each station measures the wind at one place, near the ground. Trees, buildings and
terrain near a station can turn a light wind. This report does not say which station is
right.

**Does the agreement map show where lead went?**
No. It shows where the model runs agree that the modeled air passes a line, for an
assumed release. It is not a measurement and not a probability.

**Do the near-zero readings prove that little lead got out?**
No. On the southern paths the cloud passes south of the monitors, so they can read near
zero with a larger release. On the forecast path they can read near zero only with a much
smaller one.

## Sources

- Dowell, D. C., and Coauthors, 2022: The High-Resolution Rapid Refresh (HRRR): An hourly
  updating convection-allowing forecast model. Part I: Motivation and system description.
  *Wea. Forecasting*, **37**, 1371–1395, doi:10.1175/WAF-D-21-0151.1.
- Emerson, E. W., and Coauthors, 2020: Revisiting particle dry deposition and its role
  in radiative effect estimates. *Proc. Natl. Acad. Sci. USA*, **117**, 26076–26082,
  doi:10.1073/pnas.2014761117.
- EPA, 1995: User's guide for the Industrial Source Complex (ISC3) dispersion models. Vol.
  II, Description of model algorithms. EPA-454/B-95-003b, U.S. Environmental Protection
  Agency.
- EPA, 2026a: Iowa Army Ammunition Plant Response Data Viewer, public layers
  `IAAAP_Xact_Data_Public_Viewer` and `Air_Sampling_and_Monitoring_Location`,
  https://experience.arcgis.com/experience/1ddcf8b9d8314971b00dac8893ae9cd6 (retrieved
  Nov. 26, 2026, 12:37 UTC; preliminary data). As saved in the brief's `data/epa`.
- EPA, 2026d: EPA releases initial water source lab results indicating Wednesday's
  controlled detonation in Iowa did not result in an elevation of lead in water bodies that
  serve as sources of drinking water. News release, Nov. 28, 2026,
  https://www.epa.gov/newsreleases/epa-releases-initial-water-source-lab-results-indicating-wednesdays-controlled.
  Source of the monitors' averaging times.
- EPA, 2026k: AERMOD model formulation. EPA-454/B-26-003, U.S. Environmental Protection
  Agency, July 2026,
  https://gaftp.epa.gov/aqmg/SCRAM/models/preferred/aermod/aermod_mfd.pdf.
- Hersbach, H., and Coauthors, 2020: The ERA5 global reanalysis. *Quart. J. Roy. Meteor.
  Soc.*, **146**, 1999–2049, doi:10.1002/qj.3803 (as given by OpenAlex).
- Iowa Environmental Mesonet, 2026a: ASOS observations for Burlington (BRL), Fort Madison
  (FSW) and Mount Pleasant (MPZ), Iowa, 6 a.m. Nov. 25 to 8 p.m. CST, 2026. Iowa State
  University, retrieved Dec. 9, 2026,
  https://mesonet.agron.iastate.edu/request/download.phtml?network=IA_ASOS.
- Iowa Environmental Mesonet, 2026b: Iowa DOT road weather (RWIS) observations for
  stations RBUI4, RMPI4 and RARI4, 6 a.m. Nov. 25 to 8 p.m. CST, 2026. Iowa State
  University, retrieved Dec. 9, 2026, from its service
  https://mesonet.agron.iastate.edu/cgi-bin/request/rwis.py (the full request is in
  `fetch.py`). The report uses RBUI4 and RMPI4.
- SCI, 2024: Xact 625i Ambient Multi-Metals Monitoring System. Datasheet, Sailbri Cooper
  Inc. (Cooper Environmental), posted February 2024,
  https://sci-monitoring.com/wp-content/uploads/2024/02/Xact-625i-Datasheet.pdf (retrieved
  Nov. 28, 2026). Source of the 5-minute detection limit for lead, 6.4 ng/m³.
- Scire, J. S., D. G. Strimaitis, and R. J. Yamartino, 2000: A user's guide for the
  CALPUFF dispersion model (Version 5). Earth Tech, Inc.,
  https://calpuff.org/calpuff/download/CALPUFF_UsersGuide.pdf.
- Stein, A. F., and Coauthors, 2015: NOAA's HYSPLIT atmospheric transport and dispersion
  modeling system. *Bull. Amer. Meteor. Soc.*, **96**, 2059–2077,
  doi:10.1175/BAMS-D-14-00110.1.
- U.S. Army, 2026a: Public advisory maps, "Mitigated 0.26" dispersion and deposition,
  detonation 25 Nov 2026 0900 CST, issued Nov. 25, 2026, a/o 250700NOV26 (in the brief's
  `data/army/`; the ground map only).
- Zippenfenig, P., 2023: Open-Meteo.com Weather API. Zenodo, software,
  doi:10.5281/zenodo.7970649.

## Revision history

*First draft, Dec. 9, 2026, 9:09 a.m. CST, for review. Not on the site.*
