# Where did the Nov. 25 plume go? A comparison of 244 model runs

**Iowa Lead Tracker (iowaleadtracker.com) · Preliminary analysis, pending peer review**

At 9 a.m. CST on Nov. 25, 2026, the Army detonated lead azide at the Iowa Army Ammunition
Plant. This report compares the paths of 244 model runs of the cloud. It asks which way
the cloud went, and how sure that answer is. It builds on the [monitor-placement
brief](../monitor-placement-brief/README.md), which studies two of these runs in detail.

*Last updated Dec. 9, 2026, 11:45 a.m. CST. This is a draft for review. It is not on the
site.*

> **Unofficial.** This is a screening analysis by a private citizen, not from the Army or
> any government agency. Don't use it to decide if you're safe; follow official
> instructions. Every path here is a model estimate for an assumed release. It is not a
> measurement, and nothing here says how much lead reached any place.

## Abstract

At 9 a.m. the site's HRRR forecast sent the cloud toward a bearing of 228°, a little south
of southwest. Analyses of that morning's weather send it toward 213° to 227°. At 10 miles,
10° is about 1.7 miles. That difference decides whether EPA's four continuous lead monitors
were in the cloud. This report runs the tracker on 13 weather sources with 16 model options
each. It adds 25 HYSPLIT runs, 10 saved tracker runs and the Army's map.

The report pools only analyzed weather: the HRRR and RAP analyses from NOAA's archive, ERA5
and HYSPLIT on NOAA's archived HRRR. The model options move the path by 2.5° or less in
the median. The analyses differ more: the HRRR gives 213°, ERA5 219° and the RAP 227°.
Their runs give 212° to 227° (10th to 90th percentile at 10 miles). Analyses turned to the
winds of nearby stations give 229° with three airports, and 219° with the airports and two
road stations.

EPA's continuous monitors posted almost no lead. As 5-minute means, the runs at 226° or
more put 15,000 to 29,000 times the detection limit at the nearest monitor. The runs at
221° or less put 47 to 4,300 times the limit there. So every pooled run needs a release
at least 47 times smaller than the 7% case, and the northern paths need much more.

EPA's air filters at 39 sites all read "non-detect" for lead. Every pooled run, on either
path, puts 0.37 to 1.0 µg of lead on one of them for each liter a minute of pump flow.
Until EPA publishes the filters' flows and detection limits, these results can't test a
path. On balance, the evidence favors a path toward 213° to 221°. It does not rule out
227° to 232°.

## Summary

1. **The weather, not the model's options, sets the path.** Over 13 weather sources, no
   option moves the median path at 10 miles by more than 2.5° (Table 4). The deposition
   schemes and the residual-layer choices do not move it.
2. **The 9 a.m. forecast sent the cloud toward 228°.** The tracker on the site's HRRR
   forecast gives 228°, and the site's own 9 a.m. map 229°. The Army's final ground map
   lies along about 236°.
3. **The analyses differ by 14°.** The HRRR analysis gives 213°, HYSPLIT on NOAA's
   archived HRRR 216°, ERA5 219° and the RAP analysis 227°. Their runs give a median of
   218°, and 212° to 227° from the 10th to the 90th percentile (Table 6). At the 18
   airports of the region, all three analyses are within 2.8° on average (Table 2).
4. **The stations near the plant disagree.** Burlington airport and the road station on
   US 34 are 3.1 miles apart, and their winds differ by 14° to 28°. Mount Pleasant
   airport and the road station on US 218 are 4.1 miles apart, and differ by 50° to 70°
   (Table 1).
5. **So the analyses turned to the stations give two answers.** Turned to the three
   airports, they give a median of 229°. Turned to the airports and the two road
   stations, they give 219°. The road stations alone give 209°.
6. **EPA's continuous monitors favor the southern paths.** As 5-minute means, the runs
   at 226° or more put 99 to 184 µg/m³ at AS01 in the 7% case. The runs at 221° or less
   put 0.30 to 27 µg/m³ there, and 0.17 µg/m³ or less at AS02 to AS04 (Table 7, Figure
   4).
7. **EPA's air filters can't yet tell the paths apart.** Each pooled run puts lead on at
   least one filter that EPA reported as non-detect. It puts 0.37 to 1.0 µg there for each
   liter a minute of flow (Table 8). The southern runs put it at AS06, and the northern
   runs at AS01. EPA has not published the filters' flows or detection limits.
8. **Taken together, the evidence favors a path toward 213° to 221°.** The HRRR and ERA5
   analyses, HYSPLIT on NOAA's archived HRRR and the analyses turned to all five stations
   lie there. That path crosses the area of EPA's filter sites AS06 and AS12, not the
   continuous monitors. The RAP analysis and the analyses turned to the airports give 226°
   to 232°. That path stays possible only with a much smaller release.

## Data

### Weather sources

The report pools only analyzed weather: the state that a model fits to the measurements of
each hour. A past hour that a weather service serves is not always an analysis. Open-Meteo
(Zippenfenig 2023) puts together the first hours of each model run. The global models start
a run only every 6 or 12 hours, so most of those hours are short forecasts. So this report
takes its analyses from the models' own archives. It groups its weather sources in four
sets.

The analyses are hour 0 of each hourly run of the HRRR (Dowell et al. 2022) and the RAP
(Benjamin et al. 2016). They come from NOAA's archives (NOAA 2026a, 2026b). The HRRR has a
3 km grid and the RAP a 13 km grid. `analyses.py` reads the fields that the tracker needs from these
files, and writes them in the tracker's weather format. Hour 0 has no rain total. So both
take the hourly rain from MRMS, NOAA's analysis of radar and rain gauges (Zhang et al.
2016; NOAA 2026d).

The analyses also include ERA5 (Hersbach et al. 2020), ECMWF's reanalysis on a 0.25°
grid. It comes from Open-Meteo's archive, which names it in the request. Last, they
include HYSPLIT (Stein et al. 2015) on NOAA Air Resources Laboratory's archived HRRR. These
are the postmortem's 23 saved runs, with the published run and its tests. They also
include the site's two archived HYSPLIT overlays, in HYSPLIT's two deposition modes
([`hysplit-archived`](../../hysplit-archived/README.md)).

The next two sets are the HRRR, RAP and ERA5 analyses turned, hour by hour, to the winds
that stations near the plant reported. The section "How the analyses are turned to the
stations" gives the method.

The last set holds the references, which the pooled numbers leave out. The first is the
site's saved forecast of 9 a.m., pulled at 8:36 a.m.; the tracker runs on its HRRR
forecast. The set also has the site's 9 a.m. map, five runs of that morning's tracker and
the Army's final ground map (U.S. Army 2026a). The last is the HRRR that the brief uses:
Open-Meteo's, as served on Nov. 25 at 6:51 p.m. CST. The tracker runs on it, and the report
also keeps the brief's saved run on it.

### Open-Meteo's HRRR and the HRRR analysis

For the HRRR, Open-Meteo's past hours are hour 0 of each run, and not short forecasts. The
report compares the two at the plant, at each hour from 9 a.m. to 6 p.m. CST (`report.py`,
`hour0_check`). Up to 4 p.m., the two agree within 0.8° in 10 m wind direction, 0.05 m/s in
speed and 1.4 m in mixing height. The cloud cover is the same. At 5 and 6 p.m., the brief's
file differs by up to 115 m in mixing height and 5.4° in direction. These two hours were
still forecasts when Open-Meteo served the file.

The sunshine differs at most hours. The analysis gives the sunshine at the hour, and
Open-Meteo gives the mean of the hour before. From 10 a.m. to noon, the analysis has 115 to
193 W/m², and the brief's HRRR 264 to 350 W/m². The tracker uses the sunshine for its
turbulence. So the brief's label "analysis" holds for the HRRR's winds and mixing height up
to 4 p.m., but not for its sunshine.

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
turned to the stations" and NOAA's HRRR analysis.*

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
| At the source: HRRR analysis, 10 m | 0 | 26° at 7 kt | 29° at 10 kt | 38° at 11 kt | 41° at 12 kt |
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
HRRR's and the RAP's winds are those of the grid point nearest to each station
(`analyses.py`). ERA5's are Open-Meteo's at each station's point.

The table also scores RTMA, NOAA's 2.5 km analysis of the weather at the ground (De Pondeca
et al. 2011; NOAA 2026c). RTMA fits the station reports themselves, so its errors at the
stations are not an independent test. It shows how near an analysis can come to these
stations.

*Table 2. Each analysis' error in 10 m wind direction at the stations, 9 and 10 a.m. CST.
The error is the model's direction minus the station's; positive is clockwise. Reports
under 3 kt are left out.*

<!-- table:skill -->
| Model | 18 airports: mean | mean absolute | All 21 stations: mean | mean absolute | 5 stations within 16 mi: mean | mean absolute |
|---|---|---|---|---|---|---|
| HRRR analysis | +0.4° | 8.8° | +2.7° | 10.5° | +6.2° | 19.8° |
| RAP analysis | +2.8° | 9.3° | +5.0° | 11.1° | +14.1° | 19.3° |
| ERA5 | −0.7° | 8.1° | +2.0° | 9.9° | +12.1° | 19.5° |
| RTMA (made from the stations' reports) | +0.6° | 7.5° | +3.3° | 9.8° | +8.7° | 18.5° |
<!-- /table:skill -->

At the 18 airports, the three analyses are within 2.8° of the reports on average, with mean
absolute errors of 8.1° to 9.3°. RTMA's mean absolute error is 7.5°. At the five stations
within 16 miles, every analysis is clockwise of the reports, by 6° to 14° on average. RTMA
is clockwise by 9°. These errors are larger because the two road stations differ much from
the models and from the nearby airports.

### What each analysis gives at each height

The tracker uses each model's winds at 10 m, at one height near 100 m and on eight
pressure levels. It also uses the model's mixing height. Table 3 gives what each analysis
has at the plant from 9 to 11 a.m. The 975 hPa level is near 250 m, at the modeled cloud
top of 251 m. The site's 9 a.m. HRRR forecast has the same levels as the HRRR analysis.

*Table 3. What each analysis gives at the plant, 9 to 11 a.m. CST, Nov. 25, from the files
in `data/weather/`.*

<!-- table:levels -->
| Model | Pressure levels with wind (of 8) | 975 hPa (near 250 m) | Wind near 100 m | Mixing height |
|---|---|---|---|---|
| HRRR analysis | 8 | yes | 80 m | yes |
| RAP analysis | 8 | yes | 80 m | yes |
| ERA5 | 0 | no | 100 m | yes |
<!-- /table:levels -->

The HRRR and RAP analyses have all eight levels and a mixing height. Above the level near
100 m, the tracker interpolates linearly through them. ERA5, as Open-Meteo's archive
serves it, has no pressure levels. Above 100 m, its wind keeps the direction that it has at
100 m.

### EPA's readings

EPA had four continuous lead monitors (Xact), AS01 to AS04, on a line from 3.6 to 27.3
miles out along 232° to 235°. Of 263 readings that they posted from the blast through 6:36
a.m. the next day, 246 were zero. The highest was 0.010 µg/m³ (the brief, Table 3). On the
day of the blast they averaged over 5 minutes from 7 a.m. to 2 p.m. (EPA 2026d). The
maker's detection limit for lead in a 5-minute sample is 0.0064 µg/m³ (SCI 2024).

EPA also had an air filter (cassette) at each of its 43 air sites. EPA says that it has 61
filter results from 39 sites, from before, during and up to eight hours after the blast.
All are "non-detect" for lead (EPA 2026f). EPA's map, as the site saved it on Nov. 30,
shows one result for each of the 39 sites, with no start or stop time. EPA did not publish the
filters' air flow, lab method or detection limit.

## Methods

### The model runs

The tracker runs the blast in the site's lowest case, with 7% of the lead airborne (219
kg). It uses the site's settings, with the release at the two magazines, as in the brief
(`../scripts/run_tracker.sh`). Each run lasts 8 hours in steps of one minute. The report
keeps each run's highest hourly mean of lead in the air at the ground. For each weather
source's run with the site's settings, it also keeps the highest mean over any 5 minutes,
as the brief's `short_peaks.py` finds it. EPA's continuous monitors averaged over 5
minutes, so the report compares their readings with these 5-minute values.

Each weather source has 16 runs: the site's settings, and 15 runs with one setting changed
each (Table 4). The options are the tracker's own; [MODEL.md](../../../../MODEL.md) and
[TURBULENCE.md](../../../../TURBULENCE.md) describe them. Four change the deposition. One
uses the scheme of Emerson et al. (2020). Three use the schemes of EPA's regulatory
models: ISC3 (EPA 1995), CALPUFF (Scire et al. 2000) and AERMOD (EPA 2026k). Others change
the spread, the wind that moves a puff, the vertical motion, the residual layer, the
lowest crosswind turbulence and the cloud top.

The HYSPLIT runs and the tracker's saved runs come from the postmortem's saved fields
(`../data/fields`), already for the 7% case. These fields also hold the highest 5-minute
mean. The script scales the site's two HYSPLIT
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
the HRRR analysis. One turns only the winds at 10 m and near 100 m. The other uses the road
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

### What a filter would hold

A filter adds up the lead that passes it. So it holds the dose at its site times its
pump's flow. The dose is the air added up over the run, times the hours (µg·h/m³). Each
liter a minute of flow takes in 0.06 m³ an hour. This holds however long the filter ran,
if it ran while the cloud passed.

The report reads each run's dose at all 43 of EPA's air sites (`measure.py`). For the
tracker, the dose comes from the run's one-minute steps, as in the brief. For HYSPLIT and
the saved runs, it is the sum of the hourly means. The report gives what a filter would
hold for each liter a minute of flow (`report.py`, `filter_check`). EPA did not publish
its flows. The brief uses 2 and 10 L/min.

### Pooled numbers and agreement maps

The pooled numbers are percentiles of the paths of a set of weather sources (Table 6).
Each weather source has the same weight, and so does each of its runs. The pooled numbers
leave out the references and the two single tests above.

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
| Spread: Briggs's curves, not the turbulence scheme | 13 | −2.5° | −5.5° to +0.8° |
| Cloud top 61 m, not 251 m | 13 | −1.8° | −2.5° to 0.0° |
| Vertical: HYSPLIT-style particles | 13 | +1.5° | −0.2° to +3.0° |
| Cloud top 115 m, not 251 m | 13 | −1.2° | −2.8° to 0.0° |
| Transport wind: the mean over the puff's depth | 13 | +0.8° | −0.5° to +3.0° |
| CALPUFF's puff split (with the depth wind) | 13 | +0.8° | −0.5° to +3.0° |
| Deposition: Emerson et al., not Zhang et al. | 13 | 0.0° | 0.0° to 0.0° |
| Deposition: ISC3's scheme | 13 | 0.0° | 0.0° to 0.0° |
| Deposition: CALPUFF's scheme | 13 | 0.0° | 0.0° to 0.0° |
| Deposition: AERMOD's scheme | 13 | 0.0° | 0.0° to 0.0° |
| Transport wind: no higher than the mixing height | 13 | 0.0° | 0.0° to 0.0° |
| Residual layer: returned lead mixed at once | 13 | 0.0° | 0.0° to 0.0° |
| Residual layer: returned lead held aloft | 13 | 0.0° | 0.0° to 0.0° |
| No residual layer | 13 | 0.0° | 0.0° to 0.0° |
| Lowest crosswind turbulence 0.5 m/s | 13 | 0.0° | −0.5° to +0.5° |
<!-- /table:options -->

The spread matters most. Briggs's spread moves the path by 2.5° counterclockwise in the
median, and by up to 5.5°. HYSPLIT-style particles move it by 1.5° clockwise in the median.
The mean wind over a puff's depth moves it by 0.8°, and by up to 3.0°. CALPUFF's puff
split acts only when the mixing height falls in the evening. So at 10 miles its shift is
that of the depth wind, which it turns on.

A lower cloud top moves the path by 1.2° to 1.8° counterclockwise in the median. The
deposition schemes and the residual-layer choices do not move it at 10 miles.

### The weather sets the path

*Table 5. Each weather source's path at 5, 10 and 20 miles, from its run with the
published settings. The range of its runs and its arc above 0.18 µg/m³ are at 10 miles. †:
not in the pooled numbers.*

<!-- table:sources -->
| Weather source | Runs | 5 mi | 10 mi | 20 mi | 10 mi, over the options | Arc at 10 mi |
|---|---|---|---|---|---|---|
| **References, not pooled** | | | | | | |
| Army's final ground map (5 µg/ft², 26% case) † | 1 | – | 236° | 229° | 236–236° | 232–240° |
| Tracker, site's 9 a.m. map (code of Nov. 25) † | 5 | 227° | 229° | 231° | 226–229° | 218–240° |
| Tracker, site's 9 a.m. HRRR forecast † | 16 | 227° | 228° | 230° | 226–230° | 219–238° |
| Tracker, brief's run (Open-Meteo HRRR) † | 5 | 211° | 214° | 216° | 212–214° | 204–226° |
| Tracker, Open-Meteo HRRR (served Nov. 25, 6:51 p.m.) † | 16 | 211° | 214° | 216° | 210–216° | 204–226° |
| **Analyzed afterward** | | | | | | |
| HYSPLIT, NOAA ARL's archived HRRR | 25 | 210° | 216° | 217° | 205–218° | 198–231° |
| Tracker, HRRR analysis | 16 | 213° | 213° | 215° | 210–216° | 203–226° |
| Tracker, RAP analysis | 16 | 226° | 227° | 227° | 223–228° | 217–238° |
| Tracker, ERA5 reanalysis | 16 | 217° | 219° | 220° | 218–219° | 210–228° |
| **Turned to three airports** | | | | | | |
| Tracker, HRRR, near-ground wind only † | 16 | 224° | 224° | 220° | 224–225° | 215–233° |
| Tracker, HRRR | 16 | 228° | 229° | 230° | 226–232° | 219–242° |
| Tracker, RAP | 16 | 230° | 232° | 232° | 226–234° | 221–242° |
| Tracker, ERA5 | 16 | 226° | 226° | 226° | 226–226° | 218–234° |
| **Turned to airports and road stations** | | | | | | |
| Tracker, HRRR, road stations only † | 16 | 206° | 209° | 212° | 206–211° | 198–221° |
| Tracker, HRRR | 16 | 218° | 219° | 221° | 216–222° | 209–232° |
| Tracker, RAP | 16 | 220° | 221° | 222° | 216–223° | 210–231° |
| Tracker, ERA5 | 16 | 215° | 216° | 216° | 215–216° | 207–224° |
<!-- /table:sources -->

![Dot plot. One row for each weather source, in four groups. Each dot is one run's path at 10 miles.](figures/paths_10mi.png)

*Figure 2. Each run's path at 10 miles, by weather source. Large dots are the runs with
the published settings. The gray band holds the bearings of EPA's continuous monitors, and
the dotted lines those of the filter sites AS06 and AS12. Hollow dots and †: not in the
pooled numbers.*

Within a weather source, the tracker's 16 runs differ by 0.3° to 7.5°. HYSPLIT's 25 runs
on archived weather differ by 13°, because they also move the start in place and time.
The published runs of the pooled sources lie at 213° to 232°. Among the analyses, the HRRR
lies at 213°, HYSPLIT at 216°, ERA5 at 219° and the RAP at 227°.

The RAP's path is the farthest west of the analyses because of its wind at 9 a.m. At the
plant, its 10 m wind comes from 39°, against 26° for the HRRR and 33° for ERA5 (the files
in `data/weather/`). Turned to the same stations, the three analyses lie within 6° of each
other. The HRRR analysis and the brief's HRRR differ by 0.3° at 10 miles. So their
difference in sunshine hardly moves the path.

### Pooled paths

*Table 6. The pooled paths at 10 miles. Each weather source has the same weight.*

<!-- table:pooled -->
| Weather sources pooled | Sources | Runs | 10th percentile | Median | 90th percentile | Lowest–highest |
|---|---|---|---|---|---|---|
| Analyzed afterward | 4 | 73 | 212° | 218° | 227° | 205–228° |
| Turned to three airports | 3 | 48 | 226° | 229° | 232° | 226–234° |
| Turned to airports and road stations | 3 | 48 | 216° | 219° | 222° | 215–223° |
<!-- /table:pooled -->

![Four maps of the share of runs at or above 0.18 µg/m³, one for each set of weather sources.](figures/agreement_map.png)

*Figure 3. Agreement maps: the share of each set's runs whose air is at or above 0.18
µg/m³ (7% case). Each weather source has the same weight. The orange outline is the
Army's 5 µg/ft² ground zone (26% case). This is model agreement, not probability.*

The analyses turned to the airports agree with the 9 a.m. forecast: a median of 229°, along
the line of the continuous monitors. The analyses and the analyses turned to all five
stations agree: a median of 218° to 219°, between AS01 and the filter
sites. From the 10th to the 90th percentile, the analyses spread over 15°, and each turned
set over 6°.

### What the runs put at EPA's sites

*Table 7. The highest mean of lead in air at the ground at EPA's sites (µg/m³, 7% case).
Each row is a weather source's run with the published settings. AS01 to AS04 are the
continuous monitors, which averaged over 5 minutes: they get the highest 5-minute mean.
The filter sites AS06 and AS12 get the highest hourly and 5-minute means for reference,
though a filter measures neither (Table 8). Under 0.001 is shown as 0.*

<!-- table:sites -->
| Run with the published settings | Path at 10 mi | AS01, 5 min | AS02, 5 min | AS03, 5 min | AS04, 5 min | AS06, 1 h | AS12, 1 h | AS06, 5 min | AS12, 5 min |
|---|---|---|---|---|---|---|---|---|---|
| **References, not pooled** | | | | | | | | | |
| Tracker, site's 9 a.m. map (code of Nov. 25) † | 229° | 96 | 22 | 7.2 | 2.8 | 0.43 | 0 | 4.8 | 0.0015 |
| Tracker, site's 9 a.m. HRRR forecast † | 228° | 136 | 15 | 7.4 | 2.9 | 0.13 | 0 | 1.5 | 0.0021 |
| Tracker, brief's run (Open-Meteo HRRR) † | 214° | 5.3 | 0 | 0 | 0 | 9.6 | 8.8 | 93 | 86 |
| Tracker, Open-Meteo HRRR (served Nov. 25, 6:51 p.m.) † | 214° | 5.3 | 0 | 0 | 0 | 9.6 | 8.8 | 93 | 86 |
| **Analyzed afterward** | | | | | | | | | |
| HYSPLIT, NOAA ARL's archived HRRR | 216° | 3.3 | 0.17 | 0 | 0 | 6.1 | 4.0 | 35 | 21 |
| Tracker, HRRR analysis | 213° | 4.8 | 0 | 0 | 0 | 9.9 | 8.9 | 101 | 87 |
| Tracker, RAP analysis | 227° | 99 | 7.9 | 1.7 | 0.35 | 0.60 | 0.014 | 6.2 | 0.13 |
| Tracker, ERA5 reanalysis | 219° | 3.4 | 0 | 0.0040 | 0.0036 | 11 | 2.1 | 122 | 22 |
| **Turned to three airports** | | | | | | | | | |
| Tracker, HRRR, near-ground wind only † | 224° | 99 | 0.0030 | 0 | 0 | 0.13 | 0 | 1.3 | 0.0035 |
| Tracker, HRRR | 229° | 184 | 28 | 13 | 3.8 | 0.11 | 0 | 1.2 | 0 |
| Tracker, RAP | 232° | 164 | 48 | 14 | 4.3 | 0.019 | 0 | 0.19 | 0.0017 |
| Tracker, ERA5 | 226° | 110 | 0.46 | 0.51 | 0.22 | 0.057 | 0 | 0.61 | 0 |
| **Turned to airports and road stations** | | | | | | | | | |
| Tracker, HRRR, road stations only † | 209° | 0.27 | 0 | 0 | 0 | 4.6 | 3.9 | 46 | 35 |
| Tracker, HRRR | 219° | 27 | 0 | 0 | 0 | 12 | 4.0 | 123 | 44 |
| Tracker, RAP | 221° | 16 | 0.0025 | 0.021 | 0.012 | 8.9 | 1.1 | 91 | 9.3 |
| Tracker, ERA5 | 216° | 0.30 | 0 | 0 | 0 | 14 | 8.7 | 148 | 89 |
<!-- /table:sites -->

![Two scatter plots of the modeled lead at AS01 and at AS02 against each run's path, on a log scale.](figures/monitors.png)

*Figure 4. What each run with the published settings puts at AS01 and AS02, as its highest
5-minute mean, against its path at 10 miles. Lines: the Army's air line, the maker's
5-minute detection limit and each monitor's highest posted reading.*

The published runs fall in two sets, with no path between 221° and 226°. All 4 runs at 226°
or more put 99 to 184 µg/m³ at AS01 as a 5-minute mean. That is about 15,000 to 29,000
times the maker's 5-minute detection limit. The 6 runs at 221° or less put 0.30 to 27
µg/m³ at AS01, 47 to 4,300 times the limit. They put 0.17 µg/m³ or less at AS02 to AS04.

The model's air is in proportion to the release. So each ratio is how much smaller the
release must be for AS01 to see nothing.

At AS01 the highest 5-minute mean is 8 to 12 times the highest hourly mean, because the
cloud passes in much less than an hour. In every southern run, the filter site AS06 gets
6.1 to 14 µg/m³ as an hourly mean, and AS12 gets 1.1 to 8.9. As 5-minute means, they get
35 to 148 and 9.3 to 89 µg/m³. In the northern runs, AS06 gets 0.60 µg/m³ or less as an
hourly mean. A filter measures neither mean, so the next section gives what each filter
would hold.

### What the runs put on EPA's air filters

*Table 8. What a filter would hold in each pooled run with the published settings (7%
case). The values are µg of lead for each liter a minute of pump flow: multiply each by
the flow. The sites are those where a run puts 0.1 µg or more on a filter, nearest first.
Under 0.001 is shown as 0. Model estimates, not measurements.*

<!-- table:filters -->
| Site | From the modeled source | Southern runs (6) | Northern runs (4) | EPA's posted result |
|---|---|---|---|---|
| AS01 | 3.6 mi at 232° | 0.0016–0.14 | 0.59–1.0 | non-detect |
| AS06 | 5.8 mi at 216° | 0.37–0.84 | 0.0012–0.036 | non-detect |
| AS11 | 6.6 mi at 235° | 0–0.0020 | 0.0077–0.40 | non-detect |
| AS12 | 8.8 mi at 214° | 0.064–0.53 | 0 | non-detect |
| AS02 | 11.8 mi at 233° | 0 | 0.0034–0.42 | non-detect |
| AS13 | 12.8 mi at 224° | 0.0013–0.35 | 0.023–0.28 | non-detect |
| AS09 | 16.0 mi at 232° | 0 | 0.017–0.30 | non-detect |
| AS03 | 19.1 mi at 234° | 0 | 0.0060–0.18 | non-detect |
| AS14 | 20.5 mi at 222° | 0.0056–0.20 | 0.0060–0.089 | none posted |
| AS18 | 24.7 mi at 219° | 0.076–0.11 | 0–0.020 | non-detect |
| AS16 | 24.9 mi at 231° | 0–0.0051 | 0.037–0.15 | non-detect |
<!-- /table:filters -->

Each pooled run puts lead on at least one filter that EPA reported as non-detect. It puts
0.37 to 1.0 µg there for each liter a minute of flow. The 6 southern runs put 0.37 to
0.84 µg at AS06, and the 4 northern runs put 0.59 to 1.0 µg at AS01. At 2 L/min that is
0.74 to 2.0 µg on one filter, and at 10 L/min 3.7 to 10 µg.

So the filters cover both sets of paths, unlike the continuous monitors. On the southern
paths, AS06 and AS12 get the most lead. On the northern paths, AS01, AS02, AS11 and AS09
get the most. AS13, near 224°, gets up to 0.35 µg on the southern paths and 0.28 µg on the
northern ones. EPA posted no filter result for AS14.

Thus the filters can't choose between the paths, but they can test the release on either
one. Suppose that a filter's detection limit is well below these amounts at its flow. Then
its non-detect points to a smaller release than the 7% case. EPA has not published the
flows or the limits, so that test must wait (the brief, "What EPA's filter results can and
can't show").

## Discussion

The forecast and the analyses disagree by up to 15°. The analyses are the better guide to
the wind of that morning, because each fits its model to that hour's measurements. But
they also disagree with each other, by 14°. At the region's airports all three are within
2.8° on average, so that test does not choose between them.

The stations near the plant split the answer. Turned to the three airports, all three
analyses send the cloud toward 226° to 232°. Turned to the airports and the road stations,
they send it toward 216° to 221°. Two stations a few miles apart can differ by 50° to 70°,
so the wind at the plant is not known within that range. The data here don't say which
stations represent the plant best. The brief notes that the mean of the five nearest
stations, 28° and 31° at 9 and 10 a.m., is nearer the analysis.

EPA's monitors give a third line of evidence. They saw almost nothing. On a path near 229°
that needs a release at least 15,000 times smaller than the 7% case. On a path near 218° a
release 47 to 4,300 times smaller suffices. Neither account is ruled out. But for the same
release, the readings fit the southern paths much better.

EPA's air filters don't change this. Every pooled run, on either path, puts lead on a
filter that EPA reported as non-detect. Once EPA publishes the flows and the detection
limits, the filters can test the release on any path.

Taken together, the HRRR and ERA5 analyses, HYSPLIT on NOAA's archived HRRR and the
monitors' readings favor a path toward 213° to 221°. The RAP analysis and the airports
favor 227° to 229°. A reader should take the southern path as the more likely one, not as
a fact.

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
- **The analyses.** An analysis is a model's fit to the measurements, and it can be wrong
  where there are few measurements. The HRRR and RAP analyses give each point the value
  of the nearest grid point. Their sunshine is the value at the hour, not the mean of the
  hour before. The report did not check which hour of each HRRR run NOAA ARL's archive
  holds.
- **Winds aloft.** ERA5, as Open-Meteo's archive serves it, has no pressure levels
  (Table 3).
- **5-minute values.** The tracker's 5-minute values come from its one-minute steps, on
  map cells about 0.66 km wide. A monitor samples the air at one point.
- **The assumed release.** The amount, the particle sizes and the cloud's height are
  assumptions (see the brief). A lower cloud top moves the path by 1° to 2°.
- **The filters.** The filter values hold only if each filter ran while the cloud
  passed. EPA's filter results can't test a path or the release until EPA publishes each
  filter's flow and detection limit.

## Reproduce it

Run these commands from the repository root, with Python 3.10 or later:

```bash
pip install numpy scipy matplotlib pillow
python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/report.py
```

The script rewrites `numbers.json` and the seven tables above from the files in
[`data/`](data/README.md). It redraws the four figures in `figures/` and writes this page
as `plume_direction.html`. It needs no network, and it takes under a minute.

To make the 208 tracker runs and their measures again, run `reproduce.sh` with a work
folder. It turns the analyses to the stations, runs the tracker, measures every run and
then runs `report.py`. It uses the saved weather in `data/weather`. It needs no network,
and takes about 18 minutes with 4 runs at a time.

```bash
scenarios/iowa-aap-lead-azide/postmortem/plume-direction/reproduce.sh /tmp/plume-work
```

| To check | Run | Needs |
|---|---|---|
| The tables, numbers, figures and page, from the saved results | `report.py` | Python |
| The station winds and the turned weather | `steer.py WORK` | Python |
| The 208 tracker runs | `run_members.py WORK` | Python; about 18 minutes with 4 at a time |
| Each run's path, footprint and values at EPA's sites | `measure.py WORK` | the runs |
| The analyses' errors at the stations | `station_skill.py` | Python |
| The station reports and ERA5, pulled again | `fetch.py OUT_DIR` | network; a new pull can differ a little |
| The HRRR and RAP analyses and the RTMA winds, from NOAA's archive | `analyses.py OUT_DIR` | network; about 10 minutes and 2.5 GB of downloads |
| Everything above but the downloads | `reproduce.sh WORK` | about 18 minutes |

The HYSPLIT runs are saved fields in `../data/fields`. To make them again, you need
HYSPLIT, which is NOAA's and which this repository does not include (the brief, "Reproduce
it").

The code is in eleven short files:

- `plume_lib.py`: the sources, the wind arithmetic and the measure of a path
- `steer.py`: the stations' winds and the turned weather
- `run_members.py`: the tracker runs
- `measure.py`: each run's path, footprint and values at EPA's sites
- `station_skill.py`: the analyses' errors at the stations
- `report.py`: the numbers and the tables
- `report_figures.py`: the figures
- `report_page.py`: this page as HTML
- `fetch.py`: a new pull of the station reports and ERA5
- `analyses.py`: the HRRR and RAP analyses from NOAA's archive, as tracker weather
- `grib2.py`: a small reader of the GRIB2 files of NOAA's archive

## Questions and answers

**Why not use one best model?**
No single source is known to be right for that morning. The analyses match the region's
airports well on average, but they disagree with each other and with the stations nearest
the plant. Many sources show how far the answer can move.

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
smaller one. EPA's air filters cover both paths. But no one can read their non-detects
until EPA publishes the filters' flows and detection limits.

## Sources

- Benjamin, S. G., and Coauthors, 2016: A North American hourly assimilation and model
  forecast cycle: The Rapid Refresh. *Mon. Wea. Rev.*, **144**, 1669–1694,
  doi:10.1175/MWR-D-15-0242.1 (as given by OpenAlex).
- De Pondeca, M. S. F. V., and Coauthors, 2011: The Real-Time Mesoscale Analysis at
  NOAA's National Centers for Environmental Prediction: Current status and development.
  *Wea. Forecasting*, **26**, 593–612, doi:10.1175/WAF-D-10-05037.1 (as given by
  OpenAlex).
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
- EPA, 2026f: New lab results: EPA provides update on latest sample results received
  regarding Army's controlled detonation in Iowa. News release, Nov. 29, 2026,
  https://www.epa.gov/newsreleases/new-lab-results-epa-provides-update-latest-sample-results-received-regarding-armys
  (retrieved Nov. 30, 2026). Source of the air filter results: "61 lab results from all
  air cassettes which were placed at 39 locations." EPA took them "prior to, during and up
  to eight hours after the controlled detonation," and all were "non-detect for lead." The
  release does not say how EPA took the samples, or give a detection limit.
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
- NOAA, 2026a: High-Resolution Rapid Refresh (HRRR), files
  `hrrr.tHHz.wrfprsf00.grib2` and their `.idx` lists for Nov. 25 and 26, 2026. NOAA's
  archive on Amazon's open data service, https://noaa-hrrr-bdp-pds.s3.amazonaws.com
  (retrieved Dec. 9, 2026).
- NOAA, 2026b: Rapid Refresh (RAP), files `rap.tHHz.awp130pgrbf00.grib2` and
  `rap.tHHz.awp130bgrbf00.grib2` for Nov. 25 and 26, 2026. NOAA's archive on Amazon's open
  data service, https://noaa-rap-pds.s3.amazonaws.com (retrieved Dec. 9, 2026).
- NOAA, 2026c: Real-Time Mesoscale Analysis (RTMA), 2.5 km, files
  `rtma2p5.tHHz.2dvaranl_ndfd.grb2_wexp` for Nov. 25, 2026. NOAA's archive on Amazon's
  open data service, https://noaa-rtma-pds.s3.amazonaws.com (retrieved Dec. 9, 2026).
- NOAA, 2026d: Multi-Radar Multi-Sensor (MRMS), hourly rain total, pass 2
  (`MultiSensor_QPE_01H_Pass2_00.00`), for Nov. 25 and 26, 2026. NOAA's archive on Amazon's
  open data service, https://noaa-mrms-pds.s3.amazonaws.com (retrieved Dec. 9, 2026).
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
- WMO, 2019: *Manual on Codes, Volume I.2: International Codes, Part B and Part C*.
  WMO-No. 306, World Meteorological Organization. The GRIB edition 2 code (FM 92), which
  `grib2.py` reads.
- Zhang, J., and Coauthors, 2016: Multi-Radar Multi-Sensor (MRMS) quantitative
  precipitation estimation: Initial operating capabilities. *Bull. Amer. Meteor. Soc.*,
  **97**, 621–638, doi:10.1175/BAMS-D-14-00174.1 (as given by OpenAlex).
- Zippenfenig, P., 2023: Open-Meteo.com Weather API. Zenodo, software,
  doi:10.5281/zenodo.7970649.

## Revision history

*First draft, Dec. 9, 2026, 9:09 a.m. CST, for review. Not on the site.*

*Second draft, Dec. 9, 2026, 10:45 a.m. CST, for review. Not on the site.* The pooled
numbers now use only analyzed weather. The HRRR and RAP analyses come from NOAA's archive,
and the report drops the hours that Open-Meteo serves from forecast runs. The continuous
monitors now get the highest 5-minute mean, as they measured. The site's 9 a.m. forecast
and the brief's HRRR stay as references.

*Third draft, Dec. 9, 2026, 11:45 a.m. CST, for review. Not on the site.* The report now
gives what each run would put on EPA's air filters at all 43 air sites (Table 8). Table 7
also gives the highest 5-minute means at the filter sites AS06 and AS12, for reference.
