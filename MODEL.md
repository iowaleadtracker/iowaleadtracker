# Puff dispersal map

`puff_dispersal.py` takes a release location, a start time and a particle mass. It
fetches the winds for that period, runs a Gaussian puff model, and writes a single
self-contained HTML map with an hour-by-hour slider. The page shows:

- ground-level air concentration, as the hourly mean, as the highest time-step value
  within each hour (the short-term peak), and as a snapshot of the cloud at the end of
  each hour;
- cumulative deposition;
- ALOHA-style threat zones: the area where a running 60-minute average, the short-term
  peak, or the cumulative deposition has reached each of three levels of concern,
  editable in the page;
- with `--ensemble`, a wind-uncertainty view: the highest value of several runs with
  the wind turned a few degrees either way,

with puff positions, wind vectors, the airborne center's track, and a mass budget
(airborne / dry deposited / wet deposited) for each hour. The page can also download
equivalent NOAA HYSPLIT input files for a cross-check. The command under "Run it" makes an
example map.

## Run it

```bash
pip install -r requirements.txt   # numpy and scipy

python3 puff_dispersal.py --lat 39.74 --lon -104.99 \
    --time 2024-06-01T08:00-06:00 --particle-mass 25ng --hours 24 -o denver.html
```

| Option | Default | Meaning |
|---|---|---|
| `--lat`, `--lon` | required | release point |
| `--time` | now | release start, ISO 8601. Naive = UTC; an offset (`-06:00`) is also used for display |
| `--particle-mass` | `10ng` | mass of **one** particle (`kg g mg ug ng pg t`; bare number = kg), or a size distribution `MASS:FRACTION,…` |
| `--particle-diameter` | – | sizes by diameter instead: `3um` or `1um:0.25,10um:0.75` |
| `--size-preset` | – | a named size mix: `fume`, `mixed` or `soil-bound` (see Particle sizes) |
| `--density` | 1000 | particle density, kg/m³ (1000 gives the aerodynamic diameter) |
| `--material` | – | material preset, currently `lead-azide` (see Materials) |
| `--tracked-fraction`, `--tracked-name` | 1, – | share of the material that is the tracked substance, and its name for labels |
| `--release-mass` | `1kg` | total particulate mass released; concentrations scale linearly with it |
| `--release-duration` | 1 | hours of continuous release (0 = one instantaneous puff) |
| `--release-height` | 10 | m above ground |
| `--hours` | 24 | simulation length (1–240) |
| `--wind 5@270` | – | skip Open-Meteo and use a constant wind (m/s @ direction from) |
| `--grid` | 260 | map cells along the longer side |
| `--extent-km` | fit plume | fix the map to a square of this half-width around the source, for near-field detail |
| `--wind-grid` | 5 | N×N Open-Meteo points for a spatially varying wind field |
| `--weather-model` | `ensemble` | `ensemble`, `best-match`, or Open-Meteo model names separated by commas (see Weather models) |
| `--no-pressure-levels` | off | ignore upper-level winds and extend the 100, 120 or 80 m wind with a power law |
| `--ensemble`, `--dir-spread` | 1, 10 | number of wind-direction runs and the ± range in degrees (see Wind uncertainty) |
| `--met-cache FILE` | – | store Open-Meteo responses in a JSON file and reuse them on later runs |
| `--land-use` | `grass` | surface type for dry deposition: `grass`, `crops`, `forest`, `urban`, `desert`, `water` |
| `--deposition` | `zhang` | dry-deposition scheme: `zhang` (Zhang et al. 2001) or `emerson` (Emerson et al. 2020); for comparison, the particle schemes of EPA's regulatory models, `isc3` (EPA 1995), `calpuff` (Scire et al. 2000) or `aermod` (EPA 2004, Method 1) |
| `--deposition-spread` | off | also run every weather model with the other scheme, and include those runs in the uncertainty view |
| `--vd-extra` | – | use settling plus this fixed speed (m/s) instead of the size-resolved scheme |
| `--residual-return` | `height` | where lead held above the mixing height goes once it is under it: `height` mixes what the rising mixing height takes in and keeps what settles below it at its own height; `mixed` mixes all of it (an earlier version of this rule, never on the site); `held` keeps it from settling, an extreme, not an estimate (see Residual layer) |
| `--transport-height` | `center` | the height whose wind moves a puff: its center; `lid`, no higher than the mixing height, a test of the sensitivity; or `depth`, the wind averaged over the depth each share of its lead fills, as CALPUFF moves a puff (see Puffs) |
| `--puff-split` | `none` | `calpuff` cuts the lead a collapsing mixing height leaves aloft into puffs of their own, each moved by the wind over its own layer, as CALPUFF does (implies `--transport-height depth`; see Puffs) |
| `--vertical` | `puff` | `particles` carries each puff up and down as HYSPLIT's particles, each a Gaussian puff across (HYSPLIT's puff–particle hybrid; see Particles in the vertical) |
| `--particles-per-puff`, `--particle-layer`, `--particle-seed` | 1000, 10, 0 | with `--vertical particles`: particles per puff, the depth (m) of the bottom layer whose lead gives the air at the ground (at most 75, the surface layer that deposits), and the random seed |
| `--rain` | from weather | override precipitation everywhere (mm/h) to test wet removal; one scavenging coefficient applies to every particle size, so removal of 1–3 µm particles is overstated |

### Explosion source

`--explosive-mass` switches the source to an instantaneous explosion cloud:

| Option | Default | Meaning |
|---|---|---|
| `--explosive-mass` | – | mass of material that detonates, e.g. `5t` |
| `--specific-energy` | 4.184 | MJ released per kg of material (TNT = 4.184; a material preset sets its own) |
| `--shots` | 1 | number of equal charges fired together; the material is the total, the cloud height comes from one charge |
| `--confinement` | `open` | `earth-covered` halves the cloud height unless `--church-factor` is given |
| `--airborne-fraction` | 1.0 | fraction of the tracked substance lofted as particulate; 1.0 is the bounding case |
| `--cloud-radius-frac` | 0.1 | initial horizontal σ as a fraction of cloud-top height (HotSpot's: half its cloud radius of 0.2 × the top) |
| `--church-factor` | 1.0, or 0.5 when earth-covered | multiplier on the cloud-top height |

How the source is built:

- Energy is the material mass times its specific energy, then converted to a TNT
  equivalent at 4.184 MJ/kg.
- The cloud-top height comes from the Church formula used by LLNL HotSpot,
  H = 76·W^0.25 (H in meters, W in pounds of TNT).
- The cloud starts as LLNL HotSpot starts it (Homann and Aluzzi 2014, pp. 7-27 to 7-28):
  4, 16, 25, 35 and 20% of the lofted mass at the ground and at 0.2, 0.4, 0.6 and 0.8 ×
  the cloud top, each layer with σz = 0.2 × the top and σy = 0.1 × the top. HotSpot says
  the shares are based on experiments with "100+ pounds" of high explosive (p. 3-5).
  HotSpot also lowers the cloud in its first 2 minutes, while it rises (p. 7-28); the model
  starts it at its full height.
- Each layer's mass is split across the particle-size bins.

```bash
python3 puff_dispersal.py --lat 39.74 --lon -104.99 --time 2024-06-01T08:00-06:00 \
    --explosive-mass 5t --specific-energy 1.64 \
    --particle-mass "1pg:0.25,30pg:0.25,1ng:0.25,30ng:0.25" --density 1720 --hours 24
```

### Materials

`--material lead-azide` tracks the lead in the material, not the material itself. It sets:

- the tracked share: 71.1% of lead azide, Pb(N₃)₂, is lead by mass;
- specific energy 1.64 MJ/kg, lead azide's explosion heat of 391 kcal/kg (Meyer,
  Köhler and Homburg, *Explosives*, 6th ed., 2007, p. 195), and particle density
  9,500 kg/m³ (lead oxide);
- the `mixed` size preset;
- units: air in µg/m³, deposition in µg/ft²;
- air levels: 0.15 µg/m³ (the US lead standard, a 3-month average), 1.5 µg/m³, and
  32 µg/m³ (DOE PAC-1 for lead; check the current revision);
- deposition levels: 5, 40 and 100 µg/ft², EPA's 2024 dust-lead action levels for
  floors, window sills and window troughs. These are indoor clearance levels, used
  here only as a screening reference for outdoor fallout.

Any option given explicitly overrides the preset.

### Particle sizes

Nothing about the particle sizes from a particular event is measured in advance, so
the size mix is an assumption. Run more than one and compare:

| `--size-preset` | Diameters (equal or stated shares) | Meant for |
|---|---|---|
| `fume` | 0.3 µm 30%, 1 µm 40%, 3 µm 20%, 10 µm 10% | condensed metal fume; stays airborne longest |
| `mixed` | 1, 3, 10, 30 µm, 25% each | a middle case |
| `soil-bound` | 10, 30, 100 µm, a third each, at 2,650 kg/m³ | material carried on entrained soil dust; falls out soonest |

### How much is respirable

No measured lead emission factor was found for this kind of detonation, so the script
offers documented reference cases instead of a single "most probable" value:

| `--release-case` | Respirable share of the tracked substance | Basis |
|---|---|---|
| `upper-bound` | all of it, in the chosen size mix | bounding; no data behind it |
| `tnt-equivalent` | respirable mass equal to the charge's TNT-equivalent mass | the bounding rule in DOE-HDBK-3010 for detonations in or next to solid metal |
| `20-percent` | 20% | the general upper-bound precedent quoted in DOE-HDBK-3010 |

In the last two cases the respirable share uses the `fume` sizes and the rest is put
into coarse 30 and 100 µm particles at 2,650 kg/m³, carried on soil and debris. The
coarse sizes are an assumption. It is consistent with Aurell et al. (2015), who found
large amounts of soil entrained in detonation plumes and higher particle emissions
from soil-covered detonations than from surface ones. `--respirable-fraction` sets
the share directly. Both handbook rules were written for other materials, so treat
them as reference points, not predictions.

### Confined and multiple charges

The Church cloud-height formula is for an open-air charge on the surface.
`--confinement earth-covered` halves that height for a charge inside an earth-covered
or bermed structure. The factor of one half is a screening assumption, not a validated
value; set `--church-factor` to test others. A lower cloud gives higher concentrations
near the site. How much material is lofted is set separately with `--airborne-fraction`.

### Weather models

By default the script runs a built-in ensemble of forecast models: ECMWF, GFS, ICON,
GEM, UKMO and Météo-France, plus HRRR when it covers the whole run. A model that
fails or does not reach the end of the run is skipped with a note.

- The map shows the first model in the list (ECMWF by default).
- The page's "weather-model spread" toggle shows the highest value any model gives,
  with each model allowed ±5° of direction error, and draws the other models' paths.
- `--weather-model gfs_seamless` runs one model. A comma-separated list runs those
  models, showing the first. `best-match` uses Open-Meteo's single default forecast.
- Historical dates and `--wind` always use a single source.

Each model needs its own weather download, so a default run makes about seven times
the requests of a single-model run. Use `--met-cache` to avoid repeating them. Some
models supply fewer levels or fields in this feed; ECMWF's 0.25° data, for example, has
three wind levels aloft and no mixing height, so the mixing height comes from
Open-Meteo's 9 km ECMWF IFS for the same forecast (`MIXING_HEIGHT_FROM` in
`dispersal/met.py`). If that fails too, a default by stability class is used (see
Weather).

### Wind uncertainty

`--ensemble 5 --dir-spread 10` runs the model five times with the whole wind field
turned by −8°, −4°, 0°, +4° and +8°. Each run is then smeared by ±2° so that together
they cover ±10° without gaps. The page shows the central run; its "wind uncertainty"
toggle shows the highest value any direction gives, and draws the other paths. That
view is the area that could be affected, not the area that will be affected at once.
With several weather models, each model is turned through the same offsets.

### Cloud spread

How fast puffs widen and deepen. Details, every formula and the full comparison with
HYSPLIT and two tracer experiments: [`TURBULENCE.md`](TURBULENCE.md).

| Option | Default | Meaning |
|---|---|---|
| `--spread {briggs,turbulence}` | `briggs` | `briggs`: the original Briggs rural curves by Pasquill stability class. `turbulence`: growth from the turbulence at each puff (u\*, L, w\* by AERMOD's methods; σv, σw by CALPUFF's similarity formulas; Draxler time functions, linear beyond 550 m) |
| `--sigma-v-min` | 0.2 | with `turbulence`: minimum crosswind turbulence σv, m/s |
| `--spread-averaging` | 10 | with `turbulence`: averaging time, minutes, for crosswind growth (σv × (min/60)^0.2) |
| `--air-temperature-c` | – | with `turbulence`: fixed air temperature instead of downloading it |

In the checks so far the turbulence method matches measured spread better (Sagebrush
0.78× measured against 0.55× for Briggs) and comes within 0.9–1.9× of HYSPLIT's zone
distances on four past days (rerun Dec. 8, 2026), where the Briggs curves are up to 5×
farther. The published maps use `turbulence` since Nov. 24, 2026 (`make_map_picker.py`,
`MODEL_ARGS`); the command line's default is still `briggs`.

### Water spray at the source

`--spray-flow L/MIN` adds a wetted zone around the source. It is a square with the
same area as a circle of radius `--spray-radius` (default 50 m), reaching from the
ground to `--spray-height` (default 30 m), between `--spray-start` and
`--spray-start + --spray-duration` minutes. Each puff is sub-stepped through the zone.

For each particle size the capture rate is Λ = 3·J·E / (2·D), where:

- J is the water flux;
- D is the drop diameter (`--spray-drop`, default 1 mm);
- E is Slinn's collection efficiency (Brownian diffusion, interception and inertial
  impaction), which is very small for 0.1–2 µm particles.

The captured mass is deposited in the zone, counted as wet deposition, and also
reported as "captured by spray".

This models spray acting on a cloud in open air. It does not represent wet earth or
sand covering a charge, which acts on the material before it is airborne; use
`--airborne-fraction` for that.

### Threat zones and HYSPLIT export

| Option | Default | Meaning |
|---|---|---|
| `--loc` | `0.15mg,5mg,15mg` | yellow, orange and red levels of concern (per m³, or with a volume such as `0.2ug/cm3`) |
| `--loc-labels` | generic dust references | `\|`-separated names shown beside each level |
| `--dep-loc` | `1mg,10mg,100mg` per m² | three deposition levels for the threat-zone view, e.g. `5ug/ft2,40ug/ft2,100ug/ft2` |
| `--dep-loc-labels` | – | `\|`-separated names for the deposition levels |
| `--scale-max` | run maximum | fix the top of the air-concentration color scale, e.g. `0.2ug/cm3` |
| `--scale-min` | – | show only air concentrations at or above this value, e.g. `0.2ug/cm3`; the color scale starts here and spans `--decades` above it, and the page says so when nothing qualifies |
| `--units` | `mass` | units the page opens in: `mass` (per m³, automatic prefix), `ugm3` (µg/m³), `ugft2` (air in µg/m³, deposition in µg/ft²), `cm3` (µg/cm³) or `count` |
| `--decades` | 5 | initial color-scale range in decades (adjustable in the page) |
| `--hysplit DIR` | – | also write `CONTROL`, `SETUP.CFG` and `README.txt` for HYSPLIT into DIR |

The default levels are generic dust references:

- yellow: the US PM10 24-hour standard;
- orange: OSHA's respirable-dust limit for particulates not otherwise regulated;
- red: OSHA's total-dust limit for the same.

They have different averaging times, so for a real material replace them with its
DOE PAC or AEGL values.

`--help` lists the remaining tuning options: time step, puff cap, extra dry-deposition
velocity, and the wet-scavenging coefficient.

## Worked scenario

`scenarios/iowa-aap-lead-azide/` holds a complete worked case: the map,
saved weather forecasts, and a README on how to rerun all of it.

## Choosing a model for an explosive dispersal event

| Model | Fit for a detonation | Role here |
|---|---|---|
| **AERMOD** (EPA preferred, near field) | Poor | Not used. It assumes steady-state hourly plumes from continuous sources (stacks, roads), within about 50 km. It has no puff memory, so a burst lasting a few minutes breaks its assumptions. It also needs AERMET-processed surface and upper-air data. It is the right tool only for a permitting question about routine emissions. |
| **CALPUFF** (EPA alternative since 2017) | Technically capable | Not integrated. It is a puff model, so it handles a single burst. Its strengths are CALMET's terrain-adjusted 3D winds, puff splitting and resistance-based deposition. The cost is a heavy set-up and case-by-case regulatory approval. This script is a lightweight model of the same family (Gaussian puffs, PG/Briggs σ curves, CALPUFF-style wet scavenging), without terrain or CALMET. |
| **ALOHA** (EPA/NOAA, emergencies) | Partial | Its threat-zone presentation is reproduced in the page. ALOHA itself is a Windows GUI that models gases and vapors, not particulates, and has no API to drive. It suits the gaseous products (e.g. NOx) and flammable-vapor overpressure, not the dust cloud. |
| **HYSPLIT** (NOAA) | Good, especially beyond about 10–50 km | Exported. It uses 3D gridded meteorology, supports vertical line sources and particle settling, and is used for volcanic-ash and radiological plumes. `--hysplit` (or the page buttons) writes an equivalent run: the same vertical line source, one pollutant per particle size, GDAS1 met file names. |
| **HotSpot** (LLNL) | Designed for explosive releases | It is the source of the Church cloud-rise formula and of the starting cloud used here. It is a good independent near-field cross-check. |

Suggested combination:

1. **First hour, within about 10 km:** use this script with `--extent-km`. It gives
   the explosive source term, the short-term peaks, and threat zones against the
   material's own PAC/AEGL values.
2. **Hours to days, tens to hundreds of km:** run HYSPLIT from the exported CONTROL
   file with the finest ARL meteorology available (HRRR or NAM in the US, otherwise
   GFS 0.25°).
3. **Gaseous products and blast:** use ALOHA for these; this model does not cover them.

## Weather

Hourly 10 m wind, cloud cover, shortwave radiation, precipitation and boundary-layer
height come from [Open-Meteo](https://open-meteo.com): the free API, or the commercial one when
`OPEN_METEO_API_KEY` holds a key (scenario README, "Open-Meteo limits"):

- dates more than about 6 days in the past: ERA5 reanalysis (archive API, back to 1940);
- recent dates and up to about 16 days ahead: the forecast API.

If one fails, the script tries the other.

The data is fetched on a 5×5 grid around the source, sized to how far the wind could
carry the puffs. It is interpolated bilinearly in space and linearly in time.

The forecast API also supplies wind and height on pressure levels (the lowest eight
that may be above the ground, 1000 to 700 hPa near sea level), which the model uses for
winds aloft. A level that turns out to be under ground, or within 30 m of the one below,
takes that lower level's wind instead. The archive API returns none, so
historical runs fall back to a power-law profile above 100 m.

Where no mixing height is available at all, the model uses a default by stability class:
1,500, 1,200, 1,000, 800, 400 and 200 m for classes A to F. These are round values
assumed here, deep by day and shallow at night, not taken from a source.

## Model

- **Winds aloft**: Open-Meteo's 100 m (ERA5) or 120 m (forecast; 80 m for HRRR, which
  has no 120 m) wind is used with the 10 m wind, blended between them on a log-height
  scale. Above that, the wind is interpolated linearly through the pressure-level winds
  where the source has them.
  Otherwise it follows the stability power law up to the mixing height, with the ISC3
  models' rural exponents, 0.07 (A, B), 0.10 (C), 0.15 (D), 0.35 (E) and 0.55 (F) (EPA
  1995, *User's Guide for the ISC3 Dispersion Models*, Vol. II, EPA-454/B-95-003b,
  Sec. 1.1.3).
- **Particle**: the equivalent-sphere diameter comes from mass and density. Settling
  velocity uses Stokes' law with the Cunningham slip correction (EPA 1995, Vol. II,
  Eqs. 1-84 and 1-85), switching to Schiller–Naumann drag, Cd = 24/Re (1 + 0.15 Re^0.687),
  above a particle Reynolds number of 0.1 on the diameter (as given by Musser and Carney
  2020, DOE/NETL-2020/2100, Eq. B-4). Mailler et al. (2023, *Geosci. Model Dev.* 16,
  p. 1121) give Stokes' law as holding below 0.1 on the radius, 0.2 on the diameter, so
  the model switches at half their limit: 17 µm at 9,500 kg/m³ and 27 µm at 2,650 kg/m³,
  above all of the published maps' particles (0.3–10 µm) but below the coarse 30 and
  100 µm sizes. At the switch the settling speed drops by 3.5–3.8%: the drag law adds
  about 3%, and above the switch the slip correction (under 1% there) is left out, which
  Mailler et al. (p. 1124) find makes little difference.
- **Puffs**: released every time step during the release period. Each puff is
  advected by the interpolated wind, scaled to its transport height with a
  stability-dependent power law: its center, but at least half its σz below the mixing
  height. With the residual layer, a puff whose center is above the mixing height
  moves with the wind there, though the part of it under the mixing height, the part
  that gives the air at the ground, would move with the slower winds below.
  `--transport-height lid` caps the height at the mixing height instead. It changes
  nothing without the residual layer; with winds from the surface and one level aloft
  only, whose power law already stops at the mixing height, it changes the wind only
  under a mixing height below that level (80–120 m). That is a test of the sensitivity,
  not a fix or a bound: it slows the part held aloft too, which then comes down nearer
  the source, and the part under the mixing height might move with a wind slower still. On
  the stable evening
  of the HYSPLIT comparison ([`TURBULENCE.md`](TURBULENCE.md), Rerun after the Dec. 7
  changes) it raises peak air in hour 2 from 0.67× HYSPLIT's to 0.95× and in hour 5 from
  1.27× to 1.35× (Zhang's speeds), moves the zones' ends by 0.8–1.2× with any of the
  deposition schemes and lowers the deposited lead by 0.7–1.1% (0.1% with CALPUFF's
  scheme); on the three daytime days and in
  both ERA5 checks of `validate_explosion.py` nothing moves.
  `--transport-height depth` moves a puff as CALPUFF does (Scire et al. 2000, sec. 2.2.4):
  with the wind averaged over the depth its lead fills, each share over its own depth (the
  Gaussian share from z − σz to z + σz, under the mixing height; the mixed share from the
  ground to the depth it is mixed to; each 20 m bin held aloft or settled in, over that
  bin), weighted by mass. Lead held aloft and lead below still move together, at that
  mean. `--puff-split calpuff` (which implies `depth`) also splits a puff as CALPUFF does
  when the mixing height collapses under it, so the lead left aloft goes its own way: once
  an hour, a puff mixed through the layer that holds lead aloft, whose mixing height is at
  least 100 m and at most a quarter of the top of the column it fills, H, is cut at H/2
  and H/4 into three puffs, each moved by the wind over its own depth. A piece may split
  again from 5 p.m. local standard time. These are CALPUFF's defaults (NSPLIT 3, ZISPLIT,
  ROLDMAX and IRESPLIT; Scire et al. 2000, Input Group 12). H is the top of a top-hat with
  the column's mass, mean height and highest density, which for lead mixed through a
  layer is that layer's top, as CALPUFF holds it (CALPUFF 5.8.5's VMASS; Exponent 2015).
  On the daytime days of the HYSPLIT comparison the depth wind moves nothing by more than
  6%, and the split never happens on the four days: the daytime runs end at 5 p.m., and
  the stable evening's mixing height, 50–65 m, is under 100 m. On the stable evening the
  depth wind raises peak air in hours 1–3 from 0.75 / 0.67 / 0.49× HYSPLIT's to 0.77 /
  0.83 / 0.58× and in hour 5 from 1.27× to 1.57× (Zhang's speeds; 0.70 / 0.57 / 0.43× to
  0.72 / 0.70 / 0.53× and 1.03× to 1.53× with Emerson's), and moves the zones' ends by
  0.9–1.1×; the deposited lead doesn't move
  ([`TURBULENCE.md`](TURBULENCE.md), CALPUFF's and HYSPLIT's verticals). On the ERA5
  checks the split does happen, in the evening (20 puffs become 50 on the daytime check,
  38 on the night one). Against the default, peak hourly air is 0.92× (depth) and 0.88×
  (split) by day and 1.07× and 1.04× by night, and the zones above 35 and 150 µg/m³ are
  within 0.88–1.15× in area and reach. The ground above 1 mg/m² moves more: by day it
  reaches 66 km (depth) and 30 km (split) instead of 54, and by night its area shrinks
  from 666 km² to 527–535 km².
- **Stability**: Pasquill–Gifford class (A–F) from wind speed, solar radiation and cloud
  cover (Turner method).
- **Growth**: Briggs rural σy and σz curves, using CALPUFF's virtual-distance method
  (Scire et al. 2000, Sec. 2.2): each step, a puff's size is matched to the distance at
  which the curve for the present stability class gives that size, so it keeps growing
  correctly when stability changes from hour to hour. With `--spread
  turbulence`, growth from σv and σw at the puff instead (Draxler time functions, the
  same virtual-time stepping, linear beyond 550 m); see [`TURBULENCE.md`](TURBULENCE.md).
- **Vertical**: tilted puff (the center sinks at the settling velocity), with image
  reflections at the ground and at the mixing height (six on each side, enough for double
  precision), becoming well mixed once σz > 1.6 × mixing height. Every puff is under the
  mixing height, and whatever of it is above is in the residual layer (below); without
  the residual layer (`--no-residual-layer`), a puff whose center is above the mixing
  height is in the free air, with the ground reflection only. Settling enters twice on
  purpose, and is counted once: the ground reflection would send particles that settle
  onto the ground back into the air, so the deposition velocity (below) includes settling
  to take them out. That is the ground condition of Ermak's (1977) exact solution (as
  given by Lushi and Stockie 2010). Against it, with constant diffusivity, release heights
  of 20–300 m and settling speeds of 0.3–10 cm/s, the share deposited after 1 and 4 hours
  is within about 0.08 of the released mass (median 0.015). Leaving settling out of the
  deposition velocity would keep most settling particles in the air
  (`tests/test_dispersion.py`).
- **Residual layer**: whatever of a puff is above the mixing height is cut off from the
  ground and moved to a residual layer (Stull 2017, *Practical Meteorology*, sec. 18.3,
  p. 692): when the puff is released, and whenever the mixing height falls (usually
  around sunset). It is held where it was cut,
  by height in 20 m bins up to 5 km, moves with the puff and settles with its particles,
  but neither deposits nor adds to ground-level air; rain still washes it out. Whatever of
  it the mixing height grows back up to mixes down again, evenly through the layer it
  rejoins, as CALPUFF entrains its layer aloft into the mixed layer (Scire et al. 2000,
  p. 2-114). That mass is kept as a mixed share of the puff, and the rest keeps its
  profile until the puff fills the layer; each share deposits at its own rate. Whatever
  settles below the mixing height isn't entrained: it stays at its own height, in its
  bins, and gives air at the ground and deposits as a Gaussian there, reflected at the
  ground and the mixing height. It starts as deep as the lead that has settled into its
  20 m bin so far (for 1 µm lead oxide about 2 cm a minute, at most 20 m) and spreads as
  the puff does from then on (by the puff's growth in σz², as the part a cut keeps
  spreads from the cut), until its spread is 1.6 times the mixing height and it joins the
  mixed share;
  if the mixing height falls below it again, it is held again. So lead settling into the
  shallow layer of a stable night stays near its top, even from a puff that grew wider
  than that layer by day. In an earlier version of this rule, never on the site, mass
  that settled below the mixing height mixed evenly through the layer too
  (`--residual-return mixed`), so a mixing height that only stayed put fed the ground
  through settling, whatever the
  stability: for 1 µm lead in class F held just above a puff at 500 m, about 1.5e-6 per kg
  at the ground within an hour, where the puff's own profile gives 3e-22
  (`tests/test_model.py`). On the maps checked the change is small by day and larger
  after sunset. With every deposition scheme but CALPUFF's (below): on the three daytime
  days of the HYSPLIT comparison ([`TURBULENCE.md`](TURBULENCE.md)) nothing moves by more
  than 0.3%; on the daytime ERA5 check of `validate_explosion.py` the lead deposited falls
  2–3% and the area above 1 mg/m² by up to 3%. On the stable evening, whose mixed layer
  is 50–65 m deep, peak air and the ends of the zones above PAC-1 and 100 and 5 µg/ft²
  move by under 2%, but the deposited lead falls 5–7% and the ground above 40 µg/ft²
  reaches 35–39 mi instead of 49 (HYSPLIT: 38–40 mi), since lead that settles into the
  layer stays near its top instead of reaching the ground at once. On the night ERA5
  check peak air falls 8%, the most on the ground 17–20% and the area above 1 mg/m²
  4–7%, and the farthest point above 150 µg/m³ moves out from 29.7 to 35–37 km: in two
  grid cells, lead that settled into the layer reaches the ground as a thin layer (leaving
  out that lead's air, the point is at 29.2 km with Zhang's scheme; see Limitations). CALPUFF's scheme
  changes more, since it slows only the deposition of lead mixed through the
  layer, and lead that settles in keeps a Gaussian's full speed until it has spread
  through the layer, as CALPUFF keeps it for a puff not yet mixed through (Scire et al.
  2000, p. 2-115). On the stable evening its deposited lead rises from 547 to 947 lb,
  near the 965–1,180 lb of the other schemes, peak air in hours 2–5 falls by 7–28%, and
  the ground above 100 µg/ft² reaches 23 mi instead of 10; on the daytime ERA5 check it
  deposits 13% more and the 1 mg/m² line reaches 54 km instead of 30, and on the night
  check it deposits 9% more by dry deposition and 4% less by rain. `--residual-return
  held` stops held lead settling at all, so only a rising mixing height brings it back.
  That is an extreme, not an estimate, and not a bound on every output. Against the
  default, it halves the stable evening's deposited lead (0.48×; 0.42–0.52× with the
  other schemes) and shortens the daytime ERA5 check's 1 mg/m² deposition from 54 to
  30–31 km (31 to 30 with the ISC3 and AERMOD schemes), but on the night ERA5 check,
  where rain falls on lead held aloft, it washes out 1.6–2.5% more and widens the area
  above 1 mg/m² by 21–31% (with CALPUFF's scheme, 5% more and 7% narrower). The part of a
  mixed share above a new top is 1 −
  h_new/h_old. The Gaussian share is cut by its profile: the Gaussian reflected at the
  ground and the lid (at release, at the ground only). What stays is that profile below
  the cut, so a cut leaves the air at the ground as it was, wherever it falls against the
  puff's center.
  From then on the part kept spreads between the ground and the lid, by the heat
  equation's exact solution for that start, sinks with its particles (its top as well as
  its center), and counts as mixed through the layer once it has spread by 1.6 × the
  mixing height since the cut. Cut again, a puff loses the share of that spread profile
  above the new lid (`share_above_cut` in `dispersal/dispersion.py`, worked out
  numerically to 1e-10 of the puff), even if the lid stays above the last cut. What stays
  is described as one cut at a virtual height, σz and lid that gives the air at the
  ground it had (`matching_cut`, the virtual-source idea of the puff's growth), so a
  second cut leaves the air at the ground as it was too: on a grid of 2,376 such cuts it
  changed by under 2e-9 (`tests/test_residual_layer.py`). A puff so far above the ground
  for its σz that its air there is below 1e-300 gives nothing to match; it is described as
  the Gaussian it is, cut where the lid is now (or under the lid of its last cut, if that
  is lower) and reflected at the ground only, as at its release: a reflection under the
  last lid would fold back below the cut what that lid had cut off, when it was below the
  puff's center. If that cut keeps none of it, all of it is cut off and held, by its
  profile above the lid, to come back when the lid rises or as it settles. (In an earlier
  version, never on the site, such a puff counted as matched by a cut tens of σz below its
  center, which keeps nothing, and it then had no air at the ground until it filled the
  layer. The site's regression run doesn't reach that case:
  its numbers didn't change.) One cut doesn't describe the
  profile's shape near its top, though, so each later cut takes a little too much.
  Against a direct solution on a 1 m grid, for a lid falling from 800 to 300 m in an hour
  past a puff at 450 m, the share held aloft comes out up to 0.03 of the puff too high
  and the air at the ground up to 6% too low, and that doesn't grow as the steps get
  shorter (`tests/test_model.py`, `tests/test_residual_layer.py`); with the two-profile
  rule before (below), the share held was up to 0.05 too low and the air up to 12% too
  high.
  Without the residual layer (the old behavior, `--no-residual-layer`), a falling lid
  folds the whole puff into the shallow night layer and overstates ground-level air and
  deposition downwind after sunset. (Until December 2026 a puff released above the
  mixing height stayed whole in the free air until the lid rose past its center, which
  then nearly doubled its air at the ground in one step; a cut left the part below the
  new top reflected under it, which took a third of that air when the lid fell 5 m above
  a puff's center and none 5 m below; and the residual mass was held evenly through one
  slab per puff, from its lowest cut to its highest, so a rising lid brought the wrong
  share of it down, a lid wobbling under it pumped mass down, and it never settled. In
  earlier versions of this rule, never on the site, a puff cut again was taken as
  whichever of two profiles near its own had the air at the ground nearer its own, which
  could still change that air by up to 3 times in one step and cut nothing while the lid
  stayed above the last cut; and
  the top of the part kept stayed where it was cut while its center sank, so for 10 µm
  particles 0.7 times the air at the ground after they had sunk 10 m.)
  A change of less than a billionth of the lid (a micrometer at 1 km), down or up, doesn't
  count, and a share under a billionth of the puff stays in it: the mixing height is
  interpolated, so a steady one can come out a rounding error off the step before.
  Simplification: the residual mass moves with the puff's own transport wind, not the
  wind at its height (see Puffs, above), unless `--puff-split calpuff` cuts it into puffs
  of its own, and doesn't spread up or down while it is held.
- **Particles in the vertical** (`--vertical particles`, an option for comparison):
  HYSPLIT's hybrid of puffs across and particles up and down (Draxler and Hess 1997, sec.
  4.5–4.7). Each puff is cut into `--particles-per-puff` particles (1,000), each a
  Gaussian puff across that grows as its puff would and moves with the wind at its own
  height (the 10 m wind below 10 m). Each settles and moves up and down with HYSPLIT's
  turbulent velocity: a Langevin equation in the velocity scaled by the local σw (Eq. 57),
  with the Kantha and Clayson (2000) variances HYSPLIT uses by default (as given by
  Draxler and Hess), HYSPLIT's vertical Lagrangian time scales (200 s in an unstable
  boundary layer, 5 s in any other) and least mixing depth (150 m) (its User's Guide,
  NOAA ARL 2025, S625), full reflection at the ground, and the top of the mixed layer as
  a lid to the turbulence but not to settling. Nothing is held in a residual layer: a
  particle the lid falls below is in the free air's weak turbulence until the lid rises
  past it again. The air at the ground is the lead in the bottom
  `--particle-layer` meters (10) over that depth (Eq. 86), a layer mean, as in HYSPLIT's
  0–10 m layer of the comparison; dry deposition takes lead from the particles in the
  bottom 75 m at v_d over that depth (Eqs. 88 and 94); rain washes lead out at every
  height, as for puffs. Where the memo is silent or this mode differs from HYSPLIT, the
  choices are listed in `dispersal/hybrid.py`. The main one is the turbulence step:
  Eq. 55's, at most half of T_L and short against the gradient of σw, at least 0.1 s, so
  the particles mix as σw²T_L. HYSPLIT's advection step is 1–60 minutes (Eq. 20; NOAA
  ARL 2025, S610, DELT); the memo sets its particles' step from the vertical grid spacing
  (Eq. 55), and the User's Guide names a separate dispersion time step that it ties to
  T_L only in the STILT scheme (S640, KRAND and TLFRAC). Neither says the default scheme
  keeps that step short against T_L; where it doesn't, the memo's particles take "a
  random walk (R≈0)", which mixes as σw²Δt/2, six times σw²T_L for a 60 s step and the
  stable T_L of 5 s, so in stable and neutral air HYSPLIT may mix faster than this mode
  does.
  Particles released evenly through a convective layer stay so, the bottom 10, 50 and
  100 m holding their share to within about 2% (a step longer than Eq. 55's where σw
  changes fast near the ground gathered 6–14% too many in the bottom 10 m); settling lead
  gathers in the same layer above the ground at any model step; and the mass budget
  closes (`tests/test_vertical_options.py`). This mode follows HYSPLIT's Gh-Pv
  (`initd = 3`), but the comparison's HYSPLIT runs used its default, 3D particles
  (`initd = 0`; NOAA ARL 2025, S622), which also spread across as particles, so it matches
  them in the vertical only. Their particles also settled at the deposition speeds they
  were given (S314), up to 40 times faster than this mode settles the smallest;
  TURBULENCE.md ("HYSPLIT's settling in these runs") measures what that changes.
  On the four days of the HYSPLIT comparison ([`TURBULENCE.md`](TURBULENCE.md),
  CALPUFF's and HYSPLIT's verticals) it keeps more lead near the ground by day: peak air
  in hours 2–3 is 1.07–1.18× the default's and in hour 5 1.4–1.7× (overcast and sunny
  days), the zones reach 0.98–1.18× as far, and the deposited lead is within 1.5%. On the
  stable evening peak air is 1.32 / 1.07 / 0.38× HYSPLIT's in hours 1–3 and 0.55× in hour
  5 (Zhang's speeds), against 0.75 / 0.67 / 0.49× and 1.27× by default; air above PAC-1
  reaches 34 mi (HYSPLIT: 45 mi; default 52) and the ground above 40 µg/ft² 26 mi (38;
  39). Over the 70 ratios of the comparison (every zone, peak air in hours 1, 2, 3 and
  5 but the windy day's fifth, and the deposited lead, both deposition schemes), the
  typical factor off HYSPLIT, the geometric mean, is 1.40 with particles, 1.36 with the
  default and 1.36 with the depth wind, and 61, 66 and 68 of them are within 2×. On the
  ERA5 checks of `validate_explosion.py`, by day nothing moves by more than 8% except the
  reach of the ground above 1 mg/m² (30 km instead of 54); by night peak hourly air is
  979 µg/m³ instead of 356 and the area above 150 µg/m³ 119 km² instead of 51, though the
  zone above 35 µg/m³ reaches 50 km instead of 83. That is shear, not the vertical mixing: on a 40 km
  map of the night check's first three hours (1 pg lead, one size), particles give 2,109 /
  988 / 547 µg/m³ against the puffs' 856 / 367 / 627, and 820 / 323 / 530 when they are
  moved with their puff's wind instead of their own. Lead near the ground moves with the
  10 m wind (1.6 m/s, against 3.2 m/s at 100 m) and stays near the source, where a puff
  carries all of its lead at its center's speed (see Puffs and Limitations). It is much
  slower: 2–5 minutes for each five-hour run of the four days against 3–9 seconds, and
  10 minutes for each 24-hour ERA5 check against 3 seconds to a minute.
- **Deposition**: the dry flux is v_d·C at ground level. v_d comes from the
  size-resolved scheme of Zhang et al. (2001): settling plus transfer through the air
  and onto the surface by Brownian diffusion, impaction and interception. It depends
  on particle size and density, the 10 m wind and the surface type (`--land-use`,
  default `grass`; the Iowa maps use `crops`). The aerodynamic part assumes neutral
  stability. The land-use constants are the paper's Table 3 values for late autumn after
  frost (its seasonal category 3), checked against the paper.
  `--deposition emerson` uses the revised collection efficiencies of Emerson et al. (2020,
  SI Table S1), fitted to size-resolved flux measurements over forest, grassland and
  water: Brownian 0.2·Sc^−2/3, interception 2.5·(d/A)^0.8, impaction
  0.4·(St/(α+St))^1.7, with Zhang's land-use table. It moves the deposition minimum from
  about 1–2 µm to about 0.05 µm. `--deposition-spread` runs both schemes for every
  weather model, so the uncertainty view covers both; the Iowa maps use it.
  For comparison, `--deposition isc3`, `calpuff` and `aermod` use the particle schemes
  of EPA's regulatory models: the ISC3 models' (EPA 1995, Vol. II, Sec. 1.3.2),
  CALPUFF's (Scire et al. 2000, Sec. 2.7, with the constants its guide leaves out taken
  from the code of CALPUFF 5.8.5, the version EPA approved; Exponent 2015) and AERMOD's
  Method 1 (EPA 2004), which AERMOD's regulatory default options allow (EPA 2026a,
  App. B, Table B-1). All three are resistance models, v_d = 1/(r_a + r_d + r_a r_d v_g)
  + v_g (Slinn and Slinn 1980 and Pleim et al. 1984, as given by EPA 1995), with the same
  resistance of the deposition layer, from the Schmidt and Stokes numbers (Pleim et al.
  1984, with Slinn's 1982 impaction term, as given by EPA 1995). They differ
  in the aerodynamic resistance r_a: its height (ISC3 max(1 m, 20 z0), CALPUFF 10 m,
  AERMOD z0 + 1 m) and its stability terms. AERMOD also speeds the deposition layer by
  1 + 0.24 w*²/u*², and ISC3 adds 0.01 cm/s for phoretic effects. Unlike Zhang's scheme
  they depend on stability: u*, the Obukhov length and w* come from the model's surface
  layer (`dispersal/turbulence.py`, as for `--spread turbulence`), with the 2 m air
  temperature; of the land use they take only the roughness length (CALPUFF works out
  the roughness of water from the wind, Eq. 2-238; the model keeps its fixed value for
  `water`). CALPUFF also slows
  deposition from mass mixed through the boundary layer by D/(D + v_d (h − z_s)), the
  layer's resistance to carrying it down (Scire et al. 2000, Eqs. 2-231 to 2-235); the
  model applies that to each puff's share mixed evenly through the layer. All three use
  the model's settling speed and slip correction, so a puff sinks at the speed it
  deposits with (Ermak 1977). AERMOD's guide advises Method 1 when more than about 10% of
  the mass is 10 µm or larger; its Method 2 for fine particles is an ALPHA option, not a
  default one, and isn't included. `--deposition-spread` still pairs Zhang's and
  Emerson's schemes.
  `--vd-extra` switches back to settling plus a fixed speed. Wet
  scavenging is Λ = 10⁻⁴ s⁻¹ per mm/h of rain, CALPUFF's default for sulfate and
  nitrate particles in rain (Scire et al. 2000, Eq. 2-268 and Table 2-10). Both deplete the
  puff's mass, so mass
  is conserved: airborne + deposited = released.
- **Output**: puffs are integrated onto the grid exactly (cell-averaged Gaussians),
  then log-quantized, zlib-compressed and embedded. The page decodes them in the
  browser.

**Explosion validation.** `validate_explosion.py` runs the checks for 5 t at
1.4–1.64 MJ/kg; its output is in `validation_output.txt`. It covers:

- the source term, checked against HotSpot's published examples;
- that the 60-minute threat-zone metric always lies between the hourly mean and the
  peak, and that the HYSPLIT CONTROL file is structurally consistent;
- HotSpot's 5-layer cloud against an analytic Gaussian puff (within 13% at 5 km, where
  each grid cell is averaged, within 3% beyond 20 km);
- mass conservation in real-weather runs (day and night);
- sensitivity to the energy range;
- the dry-deposition curve (lowest near 1 µm, never below settling, rising with wind)
  and the respirable shares of the release cases;
- the material preset, multi-charge cloud height, interpolation through upper-level
  winds, the plume turning with the wind, and the uncertainty view containing the
  central run with no gaps (no network needed);
- the map's color range;
- near-field resolution.

**Continuous-release checks.** Gridded deposition sums to the model's deposited mass. For a
continuous ground-level release in steady, neutral wind, the hourly concentration is
within about 6–13% of the analytic Gaussian plume at 5–10 km. It reads lower close to
the source because each grid cell is averaged.

## Limitations

This is a screening tool, not a regulatory or emergency-response model:

- winds come from a forecast or reanalysis on a coarse 5×5 grid; historical runs have
  no measured winds aloft;
- the particle sizes, the lofted fraction and the confined-charge cloud height are
  assumptions, and the results are sensitive to all three;
- there are no terrain effects, buildings, plume rise, or resuspension;
- Pasquill–Gifford σ values are empirical fits from flat terrain;
- puffs grow along the Briggs curves, which describe a continuous plume averaged over
  about an hour. A single instantaneous puff spreads more slowly at first, so near the
  source the real cloud may be narrower, with higher peaks over a smaller area, than the
  model shows. The difference shrinks downwind and over an hour;
- with the default Briggs spread, against HYSPLIT on four archived days the cloud's
  daytime path agrees and its peak air in the first hour is within about 30% of
  HYSPLIT's, but after the first hour, in daytime neutral air (class D), the model puts
  the high-level zones 1.9–5.4× as far out as HYSPLIT and its peak air in hours 2–3 is
  2.3–7.2× HYSPLIT's, because the Briggs crosswind spread grows too slowly over hours; in
  stable evening air its peak air in hours 2–3 is 0.3–0.5× HYSPLIT's near-ground value
  (the current model on the saved weather, Zhang's and Emerson's speeds). Measured spread
  in Project Sagebrush was about 2× the curves'. `--spread turbulence` addresses this
  ([`TURBULENCE.md`](TURBULENCE.md));
- after sunset, the whole of a puff moves with the wind at its center, though the part
  under the mixing height would move with the slower wind below; on the stable evening of
  the HYSPLIT comparison, capping that height at the mixing height raises peak air in
  hours 2–5 by 1.0–1.4× and moves the zones' ends by 0.8–1.2×; CALPUFF's depth wind
  raises it by 1.2–1.5×; and HYSPLIT's particles in the vertical, each moving with the
  wind at its own height, raise it by 1.6–1.8× in hours 1–2 and lower it to 0.4–0.8× in
  hours 3–5 (see Puffs and Particles in the vertical);
- lead that settles out of the residual layer into the mixed layer starts as deep as
  what has settled into its 20 m bin and then spreads as its puff does; no source gives
  that rate, and on the stable evening it shortens the 40 µg/ft² zone by 21–29% (1% with
  CALPUFF's deposition scheme) against mixing that lead through the layer at once (see
  Residual layer). A puff's σz never shrinks, and in stable air it stops growing once the
  puff is wider than the stable curves reach (about 50 m in class F), so lead that settles
  in at night from a puff wider than that, from its start (an explosion's cloud starts at
  σz 0.2 times its top, 118 m on the ERA5 checks of `validate_explosion.py`) or after a
  day's growth, stays a layer under a meter deep until the puff grows again by day. On
  the daytime ERA5 check the layer thinnest at the ground held 5–6% of its puff (0.7% with
  CALPUFF's scheme), on the night check 0.3%; such layers don't raise the highest hourly
  air, but on the night check they move the farthest point above 150 µg/m³ from 29.2 km,
  where it is without their air, to 36.9 km with Zhang's scheme (35–37 km with the
  others);
- neither spread method represents the wide, abrupt wind-direction swings of calm, stable
  nights (winds below about 1.5 m/s), which spread plumes across 50–150° of arc at
  Sagebrush; the site's ±5° direction view is far narrower;
- each puff keeps its Gaussian shape while the ground takes mass from its lower edge,
  which is an approximation. Against Ermak's (1977) exact solution the share deposited
  after 1 or 4 hours is off by up to about 0.08 of the released mass (see Vertical,
  above), most where deposition is fast and vertical mixing weak, so lead can come down
  somewhat nearer to or farther from the source than it should. Settling is not counted
  twice, as an earlier version of this list said;
- later studies (Petroff and Zhang 2010; Emerson et al. 2020) found that the Zhang et al.
  (2001) dry-deposition scheme overestimates deposition of fine particles and
  underestimates it for coarse ones; the deposition maps carry that uncertainty, and the
  weather-model spread (`--deposition-spread`) includes Emerson et al.'s revision. The air
  maps are barely affected, since fine particles lose only a few percent of their mass to
  dry deposition over an 8-hour run. Neither scheme was fitted over harvested cropland;
- near-source peaks are smoothed by the grid cell size (printed when the script runs
  and shown in the page footer), and by a lot: in check 6 of `validate_explosion.py` (a
  daytime blast at 1.64 MJ/kg, its first 2 hours), the whole-plume map's cells of about
  450 m give a highest hourly mean 2.5× lower, and a highest short-term peak 6.1× lower,
  than a 5 km map's 38 m cells. HotSpot's narrower starting cloud made the gap
  wider: it was 1.3× and 2.0×. Use `--extent-km` for near-field numbers;
- the explosion cloud uses an empirical rise formula. Observed clouds (e.g. Beirut 2020)
  have risen less than such formulas predict, and a lower cloud means higher
  near-field ground concentrations;
- an instantaneous release uses few puffs, so far downwind (especially in stable,
  sheared night-time flow) the layers can separate into distinct blobs;
- blast, fireball and gaseous combustion products (e.g. NOx) are not modeled. A gas
  can be approximated with a tiny particle mass, which gives zero settling.

## Viewing the HTML

Everything the page needs (code, data, styles) is inside the file, and it opens
straight from disk. The only thing it fetches is basemap tiles: Esri gray canvas,
topographic or satellite, selectable in the page. With no network, or
with "none" selected, the plume still renders on a plain background.
