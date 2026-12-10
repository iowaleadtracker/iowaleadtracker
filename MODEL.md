# Puff dispersal map

`puff_dispersal.py` takes a release location, a start time and a particle mass. It
fetches the winds for that period, runs a Gaussian puff model, and writes a single
self-contained HTML map with an hour-by-hour slider. The page shows:

- ground-level air concentration, as the hourly mean, as the highest time-step value
  within each hour (the short-term peak), and as a snapshot of the cloud at the end of
  each hour;
- cumulative deposition;
- ALOHA-style threat zones: the area where a running 60-minute average, the short-term
  peak, or the cumulative deposition reached each of three levels of concern. You can
  edit these levels in the page;
- with `--ensemble`, a wind-uncertainty view: the highest value of several runs with the
  wind turned a few degrees either way.

The page also shows puff positions, wind vectors, the airborne center's track, and a
mass budget (airborne / dry deposited / wet deposited) for each hour. It can also
download equivalent NOAA HYSPLIT input files for a cross-check. The command under
"Run it" makes an example map.

## Run it

```bash
pip install -r requirements.txt   # numpy and scipy

python3 puff_dispersal.py --lat 39.74 --lon -104.99 \
    --time 2024-06-01T08:00-06:00 --particle-mass 25ng --hours 24 -o denver.html
```

| Option | Default | Meaning |
|---|---|---|
| `--lat`, `--lon` | required | release point |
| `--time` | now | release start, ISO 8601. A naive time is UTC. The display also uses a given offset (`-06:00`) |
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
| `--wind-grid` | 5 | N×N Open-Meteo points for a wind field that varies in space |
| `--weather-model` | `ensemble` | `ensemble`, `best-match`, or Open-Meteo model names separated by commas (see Weather models) |
| `--no-pressure-levels` | off | ignore upper-level winds and extend the 100, 120 or 80 m wind with a power law |
| `--ensemble`, `--dir-spread` | 1, 10 | number of wind-direction runs and the ± range in degrees (see Wind uncertainty) |
| `--met-cache FILE` | – | store Open-Meteo responses in a JSON file and reuse them on later runs |
| `--land-use` | `grass` | surface type for dry deposition: `grass`, `crops`, `forest`, `urban`, `desert`, `water` |
| `--deposition` | `zhang` | dry-deposition scheme: `zhang` (Zhang et al. 2001) or `emerson` (Emerson et al. 2020); for comparison, the particle schemes of EPA's regulatory models, `isc3` (EPA 1995), `calpuff` (Scire et al. 2000) or `aermod` (EPA 2004, Method 1) |
| `--deposition-spread` | off | also run every weather model with the other scheme, and include those runs in the uncertainty view |
| `--vd-extra` | – | use settling plus this fixed speed (m/s) instead of the size-resolved scheme |
| `--residual-return` | `height` | where lead held above the mixing height goes once it is under it. `height` mixes what the mixing height takes in as it rises, and keeps what settles below it at its own height. `mixed` mixes all of it (an earlier version of this rule, never on the site). `held` keeps it from settling: an extreme, not an estimate (see Residual layer) |
| `--transport-height` | `center` | the height whose wind moves a puff. `center`: its center. `lid`: no higher than the mixing height, a test of the sensitivity. `depth`: the wind averaged over the depth that each share of its lead fills, as CALPUFF moves a puff (see Puffs) |
| `--puff-split` | `none` | when the mixing height collapses, `calpuff` cuts the lead that it leaves aloft into puffs of their own. The wind over its own layer moves each of them, as CALPUFF does (implies `--transport-height depth`; see Puffs) |
| `--vertical` | `puff` | `particles` carries each puff up and down as HYSPLIT's particles, each a Gaussian puff across (HYSPLIT's puff–particle hybrid; see Particles in the vertical) |
| `--particles-per-puff`, `--particle-layer`, `--particle-seed` | 1000, 10, 0 | with `--vertical particles`: particles per puff, the depth (m) of the bottom layer whose lead gives the air at the ground (at most 75, the surface layer that deposits), and the random seed |
| `--rain` | from weather | override precipitation everywhere (mm/h) to test wet removal. One scavenging coefficient applies to every particle size, so the model overstates the removal of 1–3 µm particles |

### Explosion source

`--explosive-mass` switches the source to an instantaneous explosion cloud:

| Option | Default | Meaning |
|---|---|---|
| `--explosive-mass` | – | mass of material that detonates, e.g. `5t` |
| `--specific-energy` | 4.184 | MJ released per kg of material (TNT = 4.184; a material preset sets its own) |
| `--shots` | 1 | number of equal charges fired together. The material is the total, and the cloud height comes from one charge |
| `--confinement` | `open` | `earth-covered` halves the cloud height unless you give `--church-factor` |
| `--airborne-fraction` | 1.0 | fraction of the tracked substance lofted as particulate; 1.0 is the bounding case |
| `--sigma-y-frac` | 0.1 | initial horizontal σ as a fraction of cloud-top height (HotSpot's: half its cloud radius of 0.2 × the top). `--cloud-radius-frac` is its old name, and still works |
| `--church-factor` | 1.0, or 0.5 when earth-covered | multiplier on the cloud-top height |

How the model builds the source:

- The energy is the material mass times its specific energy. The model then converts it
  to a TNT equivalent at 4.184 MJ/kg.
- The cloud-top height comes from the Church formula that LLNL HotSpot uses,
  H = 76·W^0.25 (H in meters, W in pounds of TNT).
- The cloud starts as LLNL HotSpot starts it (Homann and Aluzzi 2014, pp. 7-27 to 7-28).
  The layers at the ground and at 0.2, 0.4, 0.6 and 0.8 × the cloud top hold 4, 16, 25,
  35 and 20% of the lofted mass. Each layer has σz = 0.2 × the top and σy = 0.1 × the
  top. HotSpot says that it bases the shares on experiments with "100+ pounds" of high
  explosive (p. 3-5). HotSpot also lowers the cloud in its first 2 minutes, while it
  rises (p. 7-28). The model starts it at its full height.
- The model splits the mass of each layer across the particle-size bins.

```bash
python3 puff_dispersal.py --lat 39.74 --lon -104.99 --time 2024-06-01T08:00-06:00 \
    --explosive-mass 5t --specific-energy 1.64 \
    --particle-mass "1pg:0.25,30pg:0.25,1ng:0.25,30ng:0.25" --density 1720 --hours 24
```

### Materials

`--material lead-azide` tracks the lead in the material, not the material itself. It sets:

- the tracked share: 71.1% of lead azide, Pb(N₃)₂, is lead by mass;
- the specific energy, 1.64 MJ/kg, lead azide's explosion heat of 391 kcal/kg (Meyer,
  Köhler and Homburg, *Explosives*, 6th ed., 2007, p. 195), and the particle density,
  9,500 kg/m³ (lead oxide);
- the `mixed` size preset;
- units: air in µg/m³, deposition in µg/ft²;
- air levels: 0.15 µg/m³ (the US lead standard, a 3-month average), 1.5 µg/m³, and
  32 µg/m³ (DOE PAC-1 for lead; check the current revision);
- deposition levels: 5, 40 and 100 µg/ft², EPA's 2024 dust-lead action levels for
  floors, window sills and window troughs. These are indoor clearance levels. The model
  uses them here only as a screening reference for outdoor fallout.

An option that you give explicitly overrides the preset.

### Particle sizes

Nothing about the particle sizes from a particular event is measured in advance, so
the size mix is an assumption. Run more than one mix. Then compare them:

| `--size-preset` | Diameters (equal or stated shares) | Meant for |
|---|---|---|
| `fume` | 0.3 µm 30%, 1 µm 40%, 3 µm 20%, 10 µm 10% | condensed metal fume; stays airborne longest |
| `mixed` | 1, 3, 10, 30 µm, 25% each | a middle case |
| `soil-bound` | 10, 30, 100 µm, a third each, at 2,650 kg/m³ | material carried on entrained soil dust; falls out soonest |

### How much is respirable

A search found no measured lead emission factor for this kind of detonation. Thus the
script offers documented reference cases instead of a single "most probable" value:

| `--release-case` | Respirable share of the tracked substance | Basis |
|---|---|---|
| `upper-bound` | all of it, in the chosen size mix | bounding; no data behind it |
| `tnt-equivalent` | respirable mass equal to the charge's TNT-equivalent mass | the bounding rule in DOE-HDBK-3010 for detonations in or next to solid metal |
| `20-percent` | 20% | the general upper-bound precedent quoted in DOE-HDBK-3010 |

In the last two cases, the respirable share uses the `fume` sizes. The model puts the
rest into coarse 30 and 100 µm particles at 2,650 kg/m³, carried on soil and debris. The
coarse sizes are an assumption, consistent with Aurell et al. (2015). They found large
amounts of soil entrained in detonation plumes. They also found higher particle
emissions from soil-covered detonations than from surface ones.

`--respirable-fraction` sets the share directly. The two handbook rules are for other
materials. Treat them as reference points, not as predictions.

### Confined and multiple charges

The Church cloud-height formula is for an open-air charge on the surface.
`--confinement earth-covered` halves that height for a charge inside an earth-covered
or bermed structure. The factor of one half is a screening assumption, not a validated
value. To test other factors, set `--church-factor`. A lower cloud gives higher
concentrations near the site. `--airborne-fraction` sets the lofted share of the material
separately.

### Weather models

By default, the script runs a built-in ensemble of forecast models: ECMWF, GFS, ICON,
GEM, UKMO and Météo-France. It adds HRRR when HRRR covers the whole run. The script
skips a model that fails or does not reach the end of the run, and gives a note.

- The map shows the first model in the list (ECMWF by default).
- The page's "weather-model spread" toggle shows the highest value that any model gives,
  with ±5° of direction error allowed for each model. It also draws the paths of the
  other models.
- `--weather-model gfs_seamless` runs one model. A comma-separated list runs those
  models, and the map shows the first. `best-match` uses Open-Meteo's single default
  forecast.
- Historical dates and `--wind` always use a single source.

Each model needs its own weather download, so a default run makes about seven times the
requests of a single-model run. Use `--met-cache` so that you do not repeat them.

Some models supply fewer levels or fields in this feed. For example, ECMWF's 0.25° data
has three wind levels aloft and no mixing height. The mixing height then comes from
Open-Meteo's 9 km ECMWF IFS for the same forecast (`MIXING_HEIGHT_FROM` in
`dispersal/met.py`). If that fails too, the model uses a default by stability class (see
Weather).

### Wind uncertainty

`--ensemble 5 --dir-spread 10` runs the model five times with the whole wind field
turned by −8°, −4°, 0°, +4° and +8°. The model then smears each run by ±2°, so that
together the runs cover ±10° with no gaps. The page shows the central run. Its "wind
uncertainty" toggle shows the highest value that any direction gives, and draws the
other paths. That view is the area that could be affected, not the area that will be
affected at once. With several weather models, the model turns each one through the
same offsets.

### Cloud spread

These options set how fast puffs widen and deepen. [`TURBULENCE.md`](TURBULENCE.md)
gives the details, every formula and the full comparison with HYSPLIT and two tracer
experiments.

| Option | Default | Meaning |
|---|---|---|
| `--spread {briggs,turbulence}` | `briggs` | `briggs`: the original Briggs rural curves by Pasquill stability class. `turbulence`: growth from the turbulence at each puff (u\*, L, w\* by AERMOD's methods; σv, σw by CALPUFF's similarity formulas; Draxler time functions, linear beyond 550 m) |
| `--sigma-v-min` | 0.2 | with `turbulence`: minimum crosswind turbulence σv, m/s |
| `--spread-averaging` | 10 | with `turbulence`: averaging time, minutes, for crosswind growth (σv × (min/60)^0.2) |
| `--air-temperature-c` | – | with `turbulence`: fixed air temperature instead of a downloaded one |

In the checks so far, the turbulence method matches measured spread better (Sagebrush
0.78× measured against 0.55× for Briggs). It also comes within 0.9–1.9× of HYSPLIT's
zone distances on four past days (rerun Dec. 8, 2026), where the Briggs curves are up to
5× farther. Since Nov. 24, 2026, the published maps use `turbulence`
(`make_map_picker.py`, `MODEL_ARGS`). The default of the command line is still `briggs`.

### Water spray at the source

`--spray-flow L/MIN` adds a wetted zone around the source. It is a square with the
same area as a circle of radius `--spray-radius` (default 50 m). It goes from the ground
to `--spray-height` (default 30 m). The spray is on between `--spray-start` and
`--spray-start + --spray-duration` minutes. The model sub-steps each puff through the
zone.

Each share of a puff loses its own part below the spray's top. The Gaussian share
has the profile that its ground factor uses: cut by the lid, or reflected under it. The
mixed share is even to its depth. Until December 2026, both shares had the part of an
uncut Gaussian, reflected at the ground only. The published maps don't use the spray.

For each particle size the capture rate is Λ = 3·J·E / (2·D), where:

- J is the water flux;
- D is the drop diameter (`--spray-drop`, default 1 mm);
- E is Slinn's collection efficiency (Brownian diffusion, interception and inertial
  impaction), which is very small for 0.1–2 µm particles.

The model deposits the captured mass in the zone, counts it as wet deposition, and also
reports it as "captured by spray".

This option models spray that acts on a cloud in open air. It does not represent wet
earth or sand that covers a charge. That cover acts on the material before it is
airborne, so use `--airborne-fraction` for it.

### Threat zones and HYSPLIT export

| Option | Default | Meaning |
|---|---|---|
| `--loc` | `0.15mg,5mg,15mg` | yellow, orange and red levels of concern (per m³, or with a volume such as `0.2ug/cm3`) |
| `--loc-labels` | generic dust references | `\|`-separated names shown beside each level |
| `--dep-loc` | `1mg,10mg,100mg` per m² | three deposition levels for the threat-zone view, e.g. `5ug/ft2,40ug/ft2,100ug/ft2` |
| `--dep-loc-labels` | – | `\|`-separated names for the deposition levels |
| `--scale-max` | run maximum | fix the top of the air-concentration color scale, e.g. `0.2ug/cm3` |
| `--scale-min` | – | show only air concentrations at or above this value, e.g. `0.2ug/cm3`. The color scale starts here and spans `--decades` above it. When no value qualifies, the page says so |
| `--units` | `mass` | units the page opens in: `mass` (per m³, automatic prefix), `ugm3` (µg/m³), `ugft2` (air in µg/m³, deposition in µg/ft²), `cm3` (µg/cm³) or `count` |
| `--decades` | 5 | initial color-scale range in decades (adjustable in the page) |
| `--hysplit DIR` | – | also write `CONTROL`, `SETUP.CFG` and `README.txt` for HYSPLIT into DIR |

The default levels are generic dust references:

- yellow: the US PM10 24-hour standard;
- orange: OSHA's respirable-dust limit for particulates not otherwise regulated;
- red: OSHA's total-dust limit for the same.

They have different averaging times. For a real material, replace them with its DOE PAC
or AEGL values.

`--help` lists the other options that tune the model: the time step, the puff cap,
the extra dry-deposition velocity, and the wet-scavenging coefficient.

## Worked scenario

`scenarios/iowa-aap-lead-azide/` holds a complete worked case: the map,
saved weather forecasts, and a README on how to rerun all of it.

## Choosing a model for an explosive dispersal event

| Model | Fit for a detonation | Role here |
|---|---|---|
| **AERMOD** (EPA preferred, near field) | Poor | Not used. It assumes steady-state hourly plumes from continuous sources (stacks, roads), within about 50 km. It has no puff memory, so a burst of a few minutes breaks its assumptions. It also needs AERMET-processed surface and upper-air data. It is the right tool only for a permit question about routine emissions. |
| **CALPUFF** (EPA alternative since 2017) | Technically capable | Not integrated. It is a puff model, so it handles a single burst. Its strengths are CALMET's terrain-adjusted 3D winds, puff splitting and resistance-based deposition. The cost is a heavy set-up and case-by-case regulatory approval. This script is a lightweight model of the same family (Gaussian puffs, PG/Briggs σ curves, CALPUFF-style wet scavenging), without terrain or CALMET. |
| **ALOHA** (EPA/NOAA, emergencies) | Partial | The page reproduces its threat-zone presentation. ALOHA itself is a Windows GUI that models gases and vapors, not particulates, and has no API to drive. It suits the gaseous products (e.g. NOx) and flammable-vapor overpressure, not the dust cloud. |
| **HYSPLIT** (NOAA) | Good, especially beyond about 10–50 km | Exported. It uses 3D gridded meteorology, supports vertical line sources and particle settling, and is used for volcanic-ash and radiological plumes. `--hysplit` (or the page buttons) writes an equivalent run: the same vertical line source, one pollutant per particle size, GDAS1 met file names. |
| **HotSpot** (LLNL) | Designed for explosive releases | It is the source of the Church cloud-rise formula and of the starting cloud used here. It is a good independent near-field cross-check. |

Suggested combination:

1. **First hour, within about 10 km:** use this script with `--extent-km`. It gives
   the explosive source term, the short-term peaks, and threat zones against the
   material's own PAC/AEGL values.
2. **Hours to days, tens to hundreds of km:** run HYSPLIT from the exported CONTROL
   file with the finest ARL meteorology available (HRRR or NAM in the US, otherwise
   GFS 0.25°).
3. **Gaseous products and blast:** use ALOHA for these. This model does not cover them.

## Weather

The hourly 10 m wind, cloud cover, shortwave radiation, precipitation and boundary-layer
height come from [Open-Meteo](https://open-meteo.com). The model uses its free API, or
the commercial API when `OPEN_METEO_API_KEY` holds a key (scenario README, "Open-Meteo
limits"). The API depends on the date:

- dates more than about 6 days in the past: ERA5 reanalysis (archive API, back to 1940);
- recent dates and up to about 16 days ahead: the forecast API.

If one fails, the script tries the other.

The script fetches the data on a 5×5 grid around the source. The size of the grid
depends on how far the wind could carry the puffs. The model interpolates the data
bilinearly in space and linearly in time.

The forecast API also supplies wind and height on pressure levels. These are the lowest
eight levels that may be above the ground, 1000 to 700 hPa near sea level. The model
uses them for winds aloft. A level that turns out to be under ground, or within 30 m of
the one below, takes that lower level's wind instead. The archive API returns no
pressure levels, so historical runs fall back to a power-law profile above 100 m.

Where no mixing height is available at all, the model uses a default by stability class.
The defaults are 1,500, 1,200, 1,000, 800, 400 and 200 m for classes A to F. These are
round values that this model assumes, deep by day and shallow at night. They do not come
from a source.

## Model

- **Winds aloft**: the model uses Open-Meteo's 100 m (ERA5) or 120 m (forecast; 80 m for
  HRRR, which has no 120 m) wind with the 10 m wind. Between the two heights, it blends
  them on a log-height scale. Above that, it interpolates the wind linearly through the
  pressure-level winds where the source has them. Otherwise the wind follows the
  stability power law up to the mixing height, with the ISC3 models' rural exponents
  (EPA 1995, *User's Guide for the ISC3 Dispersion Models*, Vol. II, EPA-454/B-95-003b,
  Sec. 1.1.3). These are 0.07 (A, B), 0.10 (C), 0.15 (D), 0.35 (E) and 0.55 (F).
- **Particle**: the equivalent-sphere diameter comes from the mass and the density. The
  settling velocity uses Stokes' law with the Cunningham slip correction (EPA 1995,
  Vol. II, Eqs. 1-84 and 1-85). It switches to Schiller–Naumann drag,
  Cd = 24/Re (1 + 0.15 Re^0.687), above a particle Reynolds number of 0.1 on the diameter
  (as given by Musser and Carney 2020, DOE/NETL-2020/2100, Eq. B-4).

  Mailler et al. (2023, *Geosci. Model Dev.* 16, p. 1121) give Stokes' law as valid
  below 0.1 on the radius, which is 0.2 on the diameter. So the model switches at half
  their limit: 17 µm at 9,500 kg/m³ and 27 µm at 2,650 kg/m³. These sizes are above all
  of the published maps' particles (0.3–10 µm) but below the coarse 30 and 100 µm sizes.

  At the switch, the settling speed drops by 3.5–3.8%. The drag law adds about 3%. Above
  the switch, the model leaves out the slip correction (under 1% there), and Mailler et
  al. (p. 1124) find that this makes little difference.
- **Puffs**: the model releases a puff at every time step of the release period. It
  advects each puff with the interpolated wind. A stability-dependent power law scales
  that wind to the puff's transport height: its center, but at least half its σz below
  the mixing height. With the residual layer, a puff whose center is above the mixing
  height moves with the wind there. But the part of it under the mixing height, the part
  that gives the air at the ground, would move with the slower winds below.

  `--transport-height lid` caps the height at the mixing height instead, and without the
  residual layer it changes nothing. With winds only from the surface and one level
  aloft, the power law already stops at the mixing height. Then the option changes the
  wind only under a mixing height below that level (80–120 m). That is a test of the
  sensitivity, not a fix or a bound. It slows the part held aloft too, which then comes
  down nearer the source. Also, the part under the mixing height might move with a wind
  slower still.

  The stable evening of the HYSPLIT comparison ([`TURBULENCE.md`](TURBULENCE.md), Rerun
  after the Dec. 7 changes) shows the effect of `lid`. With Zhang's speeds, it raises
  peak air from 0.67× HYSPLIT's to 0.95× in hour 2 and from 1.27× to 1.35× in hour 5. It
  moves the zones' ends by 0.8–1.2× with any of the deposition schemes. It lowers the
  deposited lead by 0.7–1.1% (0.1% with CALPUFF's scheme). On the three daytime days and
  in both ERA5 checks of `validate_explosion.py`, nothing moves.

  `--transport-height depth` moves a puff as CALPUFF does (Scire et al. 2000, sec.
  2.2.4). It uses the wind averaged over the depth that the puff's lead fills, weighted
  by mass. Each share takes the wind over its own depth:

  - the Gaussian share from z − σz to z + σz, under the mixing height;
  - the mixed share from the ground to the depth that it mixes to;
  - each 20 m bin held aloft or settled in, over that bin.

  Lead held aloft and lead below still move together, at that mean.

  `--puff-split calpuff` (which implies `depth`) also splits a puff as CALPUFF does when
  the mixing height collapses under it. Thus the lead left aloft goes its own way. Here,
  H is the top of the column that a puff fills. Once an hour, the model cuts a puff
  mixed through the layer that holds lead aloft into three puffs, at H/2 and H/4. The
  cut occurs only if the puff's mixing height is more than 100 m and less than a quarter
  of H. The wind over its own depth moves each new puff.

  A piece may split again from 5 p.m. local standard time. These split settings are
  CALPUFF's defaults (NSPLIT 3, ZISPLIT, ROLDMAX and IRESPLIT), as given by Scire et al.
  (2000), sec. 2.2.4 and Input Group 12, with two differences:
  - the model uses the lid at the puff's last step, where the guide uses the last hour's
    mixing height;
  - the model compares that lid with H, where the guide compares it with the highest
    mixing height that the puff met.

  H is the top of a top-hat with the column's mass, mean height and highest density. For
  lead mixed through a layer, H is that layer's top, as CALPUFF holds it (CALPUFF
  5.8.5's VMASS; Exponent 2015). The split never occurs on the days of the validation.

  On the daytime days of the HYSPLIT comparison, the depth wind moves nothing by more
  than 6%. On the stable evening, with Zhang's speeds, it raises peak air in hours 1–3
  from 0.75 / 0.67 / 0.49× HYSPLIT's to 0.77 / 0.83 / 0.58×. In hour 5, it raises peak
  air from 1.27× to 1.57×. With Emerson's speeds, these are 0.70 / 0.57 / 0.43× to
  0.72 / 0.70 / 0.53×, and 1.03× to 1.53×. It moves the zones' ends by 0.9–1.1×, and the
  deposited lead doesn't move ([`TURBULENCE.md`](TURBULENCE.md), CALPUFF's and HYSPLIT's
  verticals).

  The split never happens on the four days. The daytime runs end at 5 p.m., and the
  stable evening's mixing height, 50–65 m, is under 100 m. On the ERA5 checks, the split
  does happen, in the evening (20 puffs become 50 on the daytime check, 38 on the night
  one).

  On the ERA5 checks, against the default, peak hourly air is 0.92× (depth) and 0.88×
  (split) by day, and 1.07× and 1.04× by night. The zones above 35 and 150 µg/m³ are
  within 0.88–1.15× in area and reach. The ground above 1 mg/m² moves more. By day, it
  reaches 66 km (depth) and 30 km (split) instead of 54. By night, its area shrinks from
  666 km² to 527–535 km².
- **Stability**: the model gets the Pasquill–Gifford class (A–F) from wind speed, solar
  radiation and cloud cover (Turner method).
- **Growth**: puffs grow along the Briggs rural σy and σz curves, with CALPUFF's
  virtual-distance method (Scire et al. 2000, Sec. 2.2). At each step, the model matches
  a puff's size to the distance at which the curve for the present stability class gives
  that size. Thus the puff continues to grow correctly when stability changes from hour
  to hour. With `--spread turbulence`, growth comes from σv and σw at the puff instead
  (Draxler time functions, the same virtual-time stepping, linear beyond 550 m; see
  [`TURBULENCE.md`](TURBULENCE.md)).
- **Vertical**: each puff is a tilted puff: its center sinks at the settling velocity.
  It has image reflections at the ground and at the mixing height (six on each side,
  enough for double precision). It becomes well mixed once σz > 1.6 × mixing height.
  Every puff is under the mixing height, and the part of it that is above is in the
  residual layer (below). Without the residual layer (`--no-residual-layer`), a puff
  whose center is above the mixing height is in the free air, with the ground reflection
  only.

  Settling enters twice on purpose, but the model counts it once. The ground reflection
  would send particles that settle onto the ground back into the air, so the deposition
  velocity (below) includes settling to remove them. That is the ground condition of
  Ermak's (1977) exact solution (as given by Lushi and Stockie 2010). The check against
  it uses constant diffusivity, release heights of 20–300 m and settling speeds of
  0.3–10 cm/s. There, the share deposited after 1 and 4 hours is within about 0.08 of
  the released mass (median 0.015). If the deposition velocity left out settling, most
  particles that settle would stay in the air (`tests/test_dispersion.py`).
- **Residual layer**: the model cuts the part of a puff above the mixing height off from
  the ground and moves it to a residual layer (Stull 2017, *Practical Meteorology*,
  sec. 18.3, p. 692). It does this when it releases the puff, and whenever the mixing
  height falls (usually around sunset). That part stays where the model cut it, held by
  height in 20 m bins up to 5 km. It moves with the puff and settles with its particles,
  but it neither deposits nor adds to ground-level air. Rain still washes it out.

  When the mixing height grows back up to part of it, that part mixes down again, evenly
  through the layer that it rejoins. CALPUFF entrains its layer aloft into the mixed
  layer in the same way (Scire et al. 2000, p. 2-114). The model keeps that mass as a
  mixed share of the puff. The rest keeps its profile until the puff fills the layer.
  Each share deposits at its own rate.

  The model does not entrain lead that settles below the mixing height. That lead stays
  at its own height, in its bins. There it gives air at the ground and deposits as a
  Gaussian, reflected at the ground and the mixing height. It starts as deep as the lead
  that settled into its 20 m bin so far (for 1 µm lead oxide, about 2 cm a minute, at
  most 20 m).

  Then it spreads as the puff does: by the puff's growth in σz², as the part that a cut
  keeps spreads from the cut. When its spread is 1.6 times the mixing height, it joins
  the mixed share. If the mixing height falls below it again, the model holds it again.
  So lead that settles into the shallow layer of a stable night stays near its top. This
  is true even from a puff that grew wider than that layer by day.

  In an earlier version of this rule, never on the site, mass that settled below the
  mixing height mixed evenly through the layer too (`--residual-return mixed`). So a
  mixing height that only stayed put fed the ground through settling, whatever the
  stability. For example, take 1 µm lead in class F, held just above a puff at 500 m.
  That rule gives about 1.5e-6 per kg at the ground within an hour, where the puff's own
  profile gives 3e-22 (`tests/test_model.py`). On the maps checked, the change is small
  by day and larger after sunset.

  These are the changes with every deposition scheme but CALPUFF's (below):

  - On the three daytime days of the HYSPLIT comparison
    ([`TURBULENCE.md`](TURBULENCE.md)), nothing moves by more than 0.3%.
  - On the daytime ERA5 check of `validate_explosion.py`, the lead deposited falls 2–3%,
    and the area above 1 mg/m² falls by up to 3%.
  - On the stable evening, the mixed layer is 50–65 m deep. There, peak air and the ends
    of the zones above PAC-1 and 100 and 5 µg/ft² move by under 2%. But the deposited lead
    falls 5–7%, and the ground above 40 µg/ft² reaches 35–39 mi instead of 49 (HYSPLIT:
    38–40 mi). This is because lead that settles into the layer stays near its top, and
    does not reach the ground at once.
  - On the night ERA5 check, peak air falls 8%, the most on the ground falls 17–20%, and
    the area above 1 mg/m² falls 4–7%. The farthest cell above 150 µg/m³ moves out from
    29.7 to 35–37 km. This is because in one or two cells, lead that settled into the
    layer reaches the ground as a thin layer. So the size of this change in km comes
    from the map's cells (see Limitations).

  With CALPUFF's scheme, the results change more. That scheme slows only the deposition
  of lead mixed through the layer. Lead that settles in keeps a Gaussian's full speed
  until it spreads through the layer. CALPUFF does the same for a puff not yet mixed
  through (Scire et al. 2000, p. 2-115). These are the changes with CALPUFF's scheme:

  - On the stable evening, its deposited lead rises from 547 to 947 lb, near the
    965–1,180 lb of the other schemes. Peak air in hours 2–5 falls by 7–28%, and the
    ground above 100 µg/ft² reaches 23 mi instead of 10.
  - On the daytime ERA5 check, it deposits 13% more, and the 1 mg/m² line reaches 54 km
    instead of 30.
  - On the night check, it deposits 9% more by dry deposition and 4% less by rain.

  `--residual-return held` stops held lead from settling at all, so only a mixing height
  that rises brings it back. That is an extreme, not an estimate, and not a bound on
  every output. Against the default, it halves the stable evening's deposited lead
  (0.48×; 0.42–0.52× with the other schemes). It shortens the daytime ERA5 check's
  1 mg/m² deposition from 54 to 30–31 km (31 to 30 with the ISC3 and AERMOD schemes).
  But on the night ERA5 check, rain falls on lead held aloft. There, `held` washes out
  1.6–2.5% more and widens the area above 1 mg/m² by 21–31% (with CALPUFF's scheme,
  5% more and 7% narrower).

  The part of a mixed share above a new top is 1 − h_new/h_old. The model cuts the
  Gaussian share by its profile: the Gaussian reflected at the ground and the lid (at
  release, at the ground only). What stays is that profile below the cut. So a cut
  leaves the air at the ground as it was, wherever it falls against the puff's center.

  From then on, the part kept spreads between the ground and the lid, by the heat
  equation's exact solution for that start. It sinks with its particles (its top as well
  as its center). It counts as mixed through the layer once its spread since the cut
  reaches 1.6 × the mixing height.

  When the lid cuts a puff again, the puff loses the share of that spread profile above
  the new lid. This is so even if the lid stays above the last cut. The model works out
  the share it keeps numerically, to 1e-10 of the puff, and far out in the tail to 1e-8
  of itself (`share_below_cut` in `dispersal/dispersion.py`). Past a spread of 1.6 × the
  lid, the profile counts as even, and so do its shares. The model describes what stays
  as one cut at a virtual height, σz and lid that gives the air at the ground it had
  (`matching_cut`, the virtual-source idea of the puff's growth).

  So a second cut also leaves the air at the ground as it was, within these limits:
  - On a grid of 2,376 such cuts, that air changed by under 2e-9.
  - In random runs (3 × 300 puffs, 30 steps of a lid that falls and rises), it changed
    by under 1e-5 of itself. Where it changed more, it was under 1e-8 of the puff's
    well-mixed air (`tests/test_residual_layer.py`).
  - Near a spread of 1.6 × the lid, no cut can match to better than 7e-6. That is the
    step at which the profile counts as even.

  A cut that misses by more than 1e-5 counts in the run log ("repeated cut(s) changed
  the air at the ground"). In a version never on the site, the model took the share kept
  as 1 minus the share above the lid, and it summed images past 1.6 × the lid. In random
  runs, 108 cuts then missed by more than 0.1%, some by 5%.

  A puff so far above the ground for its σz that its air there is below 1e-300 gives
  nothing to match. The model describes it as the Gaussian that it is, cut where the lid
  is now (or under the lid of its last cut, if that is lower). It reflects that Gaussian
  at the ground only, as at its release. A reflection under the last lid would fold back
  below the cut what that lid cut off, when it was below the puff's center. If that cut
  keeps none of the puff, the model cuts off all of it and holds it by its profile above
  the lid. It comes back when the lid rises or as it settles.

  (In an earlier version, never on the site, such a puff counted as matched by a cut
  tens of σz below its center, which keeps nothing. It then had no air at the ground
  until it filled the layer. The site's regression run doesn't reach that case: its
  numbers didn't change.)

  But one cut doesn't describe the profile's shape near its top, so each later cut takes
  a little too much. In one test, a lid falls from 800 to 300 m in an hour, past a puff
  at 450 m. Against a direct solution on a 1 m grid, the share held aloft comes out up
  to 0.03 of the puff too high. The air at the ground comes out up to 6% too low, and
  that error doesn't grow as the steps get shorter (`tests/test_model.py`,
  `tests/test_residual_layer.py`). With the two-profile rule before (below), the share
  held was up to 0.05 too low, and the air was up to 12% too high.

  Without the residual layer (the old behavior, `--no-residual-layer`), a lid that falls
  folds the whole puff into the shallow night layer. Then the model overstates
  ground-level air and deposition downwind after sunset.

  Until December 2026, the model had these behaviors:

  - A puff released above the mixing height stayed whole in the free air until the lid
    rose past its center. That then nearly doubled its air at the ground in one step.
  - A cut left the part below the new top reflected under it. That took a third of that
    air when the lid fell 5 m above a puff's center, and none 5 m below.
  - The model held the residual mass evenly through one slab for each puff, from its
    lowest cut to its highest. So a lid that rose brought the wrong share of it down, a
    lid that wobbled under it pumped mass down, and it never settled.

  In earlier versions of this rule, never on the site, the model had these behaviors:

  - It took a puff cut again as whichever of two profiles near its own had the air at
    the ground nearer its own. That could still change that air by up to 3 times in one
    step. Also, it cut nothing while the lid stayed above the last cut.
  - The top of the part kept stayed where the lid cut it while its center sank. So for
    10 µm particles, it gave 0.7 times the air at the ground after they sank 10 m.

  A change of less than a billionth of the lid (a micrometer at 1 km), down or up,
  doesn't count. A share under a billionth of the puff stays in it. The reason is that
  the model interpolates the mixing height, so a steady one can come out a rounding
  error off the step before.

  Simplification: the residual mass moves with the puff's own transport wind, not the
  wind at its height (see Puffs, above). The exception is when `--puff-split calpuff`
  cuts it into puffs of its own. It doesn't spread up or down while the model holds it.
- **Particles in the vertical** (`--vertical particles`, an option for comparison): this
  mode uses HYSPLIT's hybrid of puffs across and particles up and down (Draxler and Hess
  1997, sec. 4.5–4.7). The model cuts each puff into `--particles-per-puff` particles
  (1,000). Each particle is a Gaussian puff across, which grows as its puff would. It
  moves with the wind at its own height (the 10 m wind below 10 m). Each particle
  settles and moves up and down with HYSPLIT's turbulent velocity, which has these
  parts:

  - a Langevin equation in the velocity scaled by the local σw (Eq. 57);
  - the Kantha and Clayson (2000) variances that HYSPLIT uses by default (as given by
    Draxler and Hess);
  - HYSPLIT's vertical Lagrangian time scales (200 s in an unstable boundary layer, 5 s
    in any other) and least mixing depth (150 m) (its User's Guide, NOAA ARL 2025,
    S625);
  - full reflection at the ground;
  - the top of the mixed layer as a lid to the turbulence but not to settling.

  This mode holds nothing in a residual layer. A particle that the lid falls below is in
  the free air's weak turbulence until the lid rises past it again.

  The air at the ground is the lead in the bottom `--particle-layer` meters (10) over
  that depth (Eq. 86). That is a layer mean, as in HYSPLIT's 0–10 m layer of the
  comparison. Dry deposition takes lead from the particles in the bottom 75 m at v_d
  over that depth (Eqs. 88 and 94). Rain washes lead out at every height, as for puffs.
  Where the memo is silent or this mode differs from HYSPLIT, `dispersal/hybrid.py`
  lists the choices.

  The main choice is the turbulence step. This mode uses Eq. 55's step: at most half of
  T_L and short against the gradient of σw, but at least 0.1 s. Thus the particles mix
  as σw²T_L. HYSPLIT's advection step is 1–60 minutes (Eq. 20; NOAA ARL 2025, S610,
  DELT). The memo sets its particles' step from the vertical grid spacing (Eq. 55). The
  User's Guide names a separate dispersion time step, and ties it to T_L only in the
  STILT scheme (S640, KRAND and TLFRAC).

  Neither the memo nor the User's Guide says that the default scheme keeps that step
  short against T_L. Where it doesn't, the memo's particles take "a random walk (R≈0)",
  which mixes as σw²Δt/2. The shortest advection step is 60 s (1 minute). With that step
  and the stable T_L of 5 s, σw²Δt/2 is six times σw²T_L. So in stable and neutral air,
  HYSPLIT may mix faster than this mode does.

  The tests (`tests/test_vertical_options.py`) show these results:

  - Particles released evenly through a convective layer stay so. The bottom 10, 50 and
    100 m hold their share to within about 2%. (A step longer than Eq. 55's, where σw
    changes fast near the ground, gathered 6–14% too many in the bottom 10 m.)
  - Lead that settles gathers in the same layer above the ground at any model step.
  - The mass budget closes.

  This mode follows HYSPLIT's Gh-Pv (`initd = 3`). But the comparison's HYSPLIT runs
  used its default, 3D particles (`initd = 0`; NOAA ARL 2025, S622), which also spread
  across as particles. So this mode matches them in the vertical only. Their particles
  also settled at the deposition speeds that the runs gave them (S314). That is up to 40
  times faster than this mode settles the smallest. TURBULENCE.md ("HYSPLIT's settling
  in these runs") estimates what that changes. In its resistance mode, HYSPLIT works out
  its own settling and deposition. Then by day it deposits 2.9–5.3 times as much lead
  (TURBULENCE.md, "HYSPLIT with its own settling and deposition").

  On the four days of the HYSPLIT comparison ([`TURBULENCE.md`](TURBULENCE.md),
  CALPUFF's and HYSPLIT's verticals), the mode keeps more lead near the ground by day.
  Peak air is 1.07–1.18× the default's in hours 2–3 and 1.4–1.7× in hour 5 (overcast and
  sunny days). The zones reach 0.98–1.18× as far, and the deposited lead is within 1.5%.

  On the stable evening, with Zhang's speeds, peak air is 1.32 / 1.07 / 0.38× HYSPLIT's
  in hours 1–3 and 0.55× in hour 5. By default, these are 0.75 / 0.67 / 0.49× and 1.27×.
  Air above PAC-1 reaches 34 mi (HYSPLIT: 45 mi; default 52), and the ground above
  40 µg/ft² reaches 26 mi (38; 39).

  The comparison has 70 ratios: every zone, peak air in hours 1, 2, 3 and 5 (except the
  windy day's fifth), and the deposited lead, with both deposition schemes. Over them,
  the typical factor off HYSPLIT (the geometric mean) is 1.40 with particles, 1.36 with
  the default and 1.36 with the depth wind. In the same order, 61, 66 and 68 of them are
  within 2×.

  On the ERA5 checks of `validate_explosion.py`, by day nothing moves by more than 8%,
  except the reach of the ground above 1 mg/m² (30 km instead of 54). By night, peak
  hourly air is 979 µg/m³ instead of 356, and the area above 150 µg/m³ is 119 km²
  instead of 51. But the zone above 35 µg/m³ reaches 50 km instead of 83.

  That is shear, not the vertical mixing. A 40 km map of the night check's first three
  hours (1 pg lead, one size) shows this. On it, particles give 2,109 / 988 / 547 µg/m³,
  against the puffs' 856 / 367 / 627. When the model moves the particles with their
  puff's wind instead of their own, they give 820 / 323 / 530. Lead near the ground
  moves with the 10 m wind (1.6 m/s, against 3.2 m/s at 100 m) and stays near the
  source. But a puff carries all of its lead at its center's speed (see Puffs and
  Limitations).

  This mode is much slower. Each five-hour run of the four days takes 2–5 minutes,
  against 3–9 seconds. Each 24-hour ERA5 check takes 10 minutes, against 3 seconds to a
  minute.
- **Deposition**: the dry flux is v_d·C at ground level. v_d comes from the
  size-resolved scheme of Zhang et al. (2001): settling plus transfer through the air
  and onto the surface by Brownian diffusion, impaction and interception. It depends
  on particle size and density, the 10 m wind and the surface type (`--land-use`,
  default `grass`; the Iowa maps use `crops`). The aerodynamic part assumes neutral
  stability. The land-use constants are the paper's Table 3 values for late autumn after
  frost (its seasonal category 3), checked against the paper.

  `--deposition emerson` uses the revised collection efficiencies of Emerson et al.
  (2020, SI Table S1), with Zhang's land-use table. Emerson et al. fitted them to
  size-resolved flux measurements over forest, grassland and water. They are Brownian
  0.2·Sc^−2/3, interception 2.5·(d/A)^0.8 and impaction 0.4·(St/(α+St))^1.7. This scheme
  moves the deposition minimum from about 1–2 µm to about 0.05 µm. `--deposition-spread`
  runs both schemes for every weather model, so the uncertainty view covers both. The
  Iowa maps use it.

  For comparison, `--deposition isc3`, `calpuff` and `aermod` use the particle schemes
  of EPA's regulatory models:

  - `isc3`: the ISC3 models' scheme (EPA 1995, Vol. II, Sec. 1.3.2).
  - `calpuff`: CALPUFF's scheme (Scire et al. 2000, Sec. 2.7). The constants that its
    guide leaves out come from the code of CALPUFF 5.8.5, the version EPA approved
    (Exponent 2015).
  - `aermod`: AERMOD's Method 1 (EPA 2004), which AERMOD's regulatory default options
    allow (EPA 2026a, App. B, Table B-1).

  All three are resistance models, v_d = 1/(r_a + r_d + r_a r_d v_g) + v_g (Slinn and
  Slinn 1980 and Pleim et al. 1984, as given by EPA 1995). They have the same resistance
  of the deposition layer, from the Schmidt and Stokes numbers (Pleim et al. 1984, with
  Slinn's 1982 impaction term, as given by EPA 1995). They differ in the aerodynamic
  resistance r_a: its height (ISC3 max(1 m, 20 z0), CALPUFF 10 m, AERMOD z0 + 1 m) and
  its stability terms. AERMOD also speeds the deposition layer by 1 + 0.24 w*²/u*², and
  ISC3 adds 0.01 cm/s for phoretic effects.

  Unlike Zhang's scheme, they depend on stability. u*, the Obukhov length and w* come
  from the model's surface layer (`dispersal/turbulence.py`, as for
  `--spread turbulence`), with the 2 m air temperature. Of the land use, they take only
  the roughness length. CALPUFF works out the roughness of water from the wind
  (Eq. 2-238), but the model keeps its fixed value for `water`.

  CALPUFF also slows deposition from mass mixed through the boundary layer by
  D/(D + v_d (h − z_s)). This factor is the layer's resistance to the downward transport
  of that mass (Scire et al. 2000, Eqs. 2-231 to 2-235). The model applies it to each
  puff's share mixed evenly through the layer. All three schemes use the model's settling
  speed and slip correction, so a puff sinks at the speed that it deposits with (Ermak
  1977).

  AERMOD's guide advises Method 1 when more than about 10% of the mass is 10 µm or
  larger. Its Method 2 for fine particles is an ALPHA option, not a default one, and the
  model does not include it. `--deposition-spread` still pairs Zhang's and Emerson's
  schemes.

  `--vd-extra` switches back to settling plus a fixed speed. Wet scavenging is
  Λ = 10⁻⁴ s⁻¹ per mm/h of rain, CALPUFF's default for sulfate and nitrate particles in
  rain (Scire et al. 2000, Eq. 2-268 and Table 2-10). Both deplete the puff's mass, so
  the model conserves mass: airborne + deposited = released.
- **Output**: the model integrates the puffs onto the grid exactly (cell-averaged
  Gaussians). Then it log-quantizes and zlib-compresses the fields and embeds them in
  the page. The page decodes them in the browser.

**Explosion validation.** `validate_explosion.py` runs the checks for 5 t at
1.4–1.64 MJ/kg. Its output is in `validation_output.txt`. It covers:

- the source term, checked against HotSpot's published examples;
- that the 60-minute threat-zone metric always lies between the hourly mean and the
  peak, and that the HYSPLIT CONTROL file is structurally consistent;
- HotSpot's 5-layer cloud against an analytic Gaussian puff (within 13% at 5 km, where
  each value is a grid-cell mean, and within 3% beyond 20 km);
- mass conservation in real-weather runs (day and night);
- sensitivity to the energy range;
- the dry-deposition curve (lowest near 1 µm, never below settling, and higher in more
  wind) and the respirable shares of the release cases;
- the material preset, multi-charge cloud height, interpolation through upper-level
  winds, a plume that turns with the wind, and an uncertainty view that contains the
  central run with no gaps (these need no network);
- the map's color range;
- near-field resolution.

**Continuous-release checks.** Gridded deposition sums to the model's deposited mass. For a
continuous ground-level release in steady, neutral wind, the hourly concentration is
within about 6–13% of the analytic Gaussian plume at 5–10 km. It reads lower close to
the source because each value is a grid-cell mean.

## Limitations

This is a screening tool, not a regulatory or emergency-response model:

- winds come from a forecast or reanalysis on a coarse 5×5 grid; historical runs have
  no measured winds aloft;
- the particle sizes, the lofted fraction and the confined-charge cloud height are
  assumptions, and the results are sensitive to all three;
- there are no terrain effects, buildings, plume rise, or resuspension;
- Pasquill–Gifford σ values are empirical fits from flat terrain;
- puffs grow along the Briggs curves, which describe a continuous plume averaged over
  about an hour. A single instantaneous puff spreads more slowly at first. So near the
  source, the real cloud may be narrower than the model shows, with higher peaks over a
  smaller area. The difference shrinks downwind and over an hour;
- with the default Briggs spread, on four archived days, the cloud's daytime path agrees
  with HYSPLIT's. Its peak air in the first hour is within about 30% of HYSPLIT's. But
  after the first hour, in daytime neutral air (class D), the model puts the high-level
  zones 1.9–5.4× as far out as HYSPLIT. There, its peak air in hours 2–3 is 2.3–7.2×
  HYSPLIT's, because the Briggs crosswind spread grows too slowly over hours. In stable
  evening air, its peak air in hours 2–3 is 0.3–0.5× HYSPLIT's near-ground value (the
  current model on the saved weather, Zhang's and Emerson's speeds). Measured spread in
  Project Sagebrush was about 2× the curves', and `--spread turbulence` addresses this
  ([`TURBULENCE.md`](TURBULENCE.md));
- after sunset, the whole of a puff moves with the wind at its center. But the part
  under the mixing height would move with the slower wind below.

  On the stable evening of the HYSPLIT comparison, a cap on that height at the mixing
  height raises peak air in hours 2–5 by 1.0–1.4×. It also moves the zones' ends by
  0.8–1.2×. CALPUFF's depth wind raises peak air by 1.2–1.5×. HYSPLIT's particles in the
  vertical each move with the wind at their own height. They raise peak air by 1.6–1.8×
  in hours 1–2 and lower it to 0.4–0.8× in hours 3–5 (see Puffs and Particles in the
  vertical);
- lead that settles out of the residual layer into the mixed layer starts as deep as
  what settled into its 20 m bin. Then it spreads as its puff does. No source gives that
  rate. On the stable evening, it shortens the 40 µg/ft² zone by 21–29% (1% with
  CALPUFF's deposition scheme). That is against a rule that mixes that lead through the
  layer at once (see Residual layer).

  A puff's σz never shrinks. In stable air, σz grows no more once the puff is wider than
  the stable curves reach (about 50 m in class F). So lead that settles in at night from
  a puff wider than that stays a layer under a meter deep. It stays so until the puff
  grows again by day. The puff can be that wide from its start or after a day's growth.
  An explosion's cloud starts at σz 0.2 times its top: 118 m on the ERA5 checks of
  `validate_explosion.py`.

  On the daytime ERA5 check, the layer thinnest at the ground held 5–6% of its puff
  (0.7% with CALPUFF's scheme). On the night check, it held 0.3%. Such layers don't
  raise the highest hourly air. But on the night check, they add area above 150 µg/m³
  (hourly mean).

  `tools/era5_night_windows.py` runs the night check at the site's 60 s step on six map
  windows, with cells 0.77–1.23 km across. With these layers' air, the area is
  42.6–49.9 km²; without it, 31.8–37.1 km². The farthest cell above 150 µg/m³ is
  28.7–37.5 km with their air and 28.3–29.6 km without it. One or two far cells carry
  that reach, so on one window it is gone. The highest hourly mean is 388–545 µg/m³,
  higher on smaller cells.

  `validate_explosion.py` uses one window, made from the records' extent, at a 120 s
  step. There the farthest cell is at 36.9 km with Zhang's scheme (35–37 km with the
  others), and at 29.2 km without the layers' air. On the same six windows, the site's
  model of Dec. 7 gives an area of 70.7–85.1 km² and a peak of 594–837 µg/m³;
- neither spread method represents the wide, abrupt wind-direction swings of calm,
  stable nights (winds below about 1.5 m/s). At Sagebrush, these swings spread plumes
  across 50–150° of arc. The site's ±5° direction view is far narrower;
- each puff keeps its Gaussian shape while the ground takes mass from its lower edge.
  This is an approximation. Against Ermak's (1977) exact solution, the share deposited
  after 1 or 4 hours is off by up to about 0.08 of the released mass (see Vertical,
  above). The error is largest where deposition is fast and vertical mixing is weak. So
  lead can come down somewhat nearer to or farther from the source than it should. The
  model does not count settling twice; an earlier version of this list said that it did;
- later studies (Petroff and Zhang 2010; Emerson et al. 2020) found that the Zhang et
  al. (2001) dry-deposition scheme overestimates deposition of fine particles and
  underestimates it for coarse ones. The deposition maps carry that uncertainty. The
  weather-model spread (`--deposition-spread`) includes Emerson et al.'s revision. The
  air maps change very little, since fine particles lose only a few percent of their
  mass to dry deposition over an 8-hour run. Neither Zhang et al. nor Emerson et al.
  fitted their scheme over harvested cropland.

  HYSPLIT's own resistance scheme deposits more, not less. By day on the four days of the
  HYSPLIT comparison, it deposits 1.6–3.9 times as much lead as this model. That holds
  for the turbulence spread with any of the five schemes (TURBULENCE.md, "HYSPLIT with
  its own settling and deposition"). No measurement shows which is nearer the truth;
- the grid cell size smooths near-source peaks, and by a lot. The script prints the cell
  size when it runs, and the page footer shows it. In check 6 of `validate_explosion.py`
  (a daytime blast at 1.64 MJ/kg, its first 2 hours), the whole-plume map has cells of
  about 450 m. Against a 5 km map's 38 m cells, they give a highest hourly mean 2.5×
  lower and a highest short-term peak 6.1× lower. HotSpot's narrower starting cloud made
  the gap wider: it was 1.3× and 2.0×. Use `--extent-km` for near-field numbers;
- the explosion cloud uses an empirical rise formula. Observed clouds (e.g. Beirut 2020)
  rose less than such formulas predict, and a lower cloud means higher near-field ground
  concentrations;
- an instantaneous release uses few puffs, so far downwind (especially in stable,
  sheared night-time flow) the layers can separate into distinct blobs;
- the model does not include blast, fireball or gaseous combustion products (e.g. NOx).
  You can approximate a gas with a tiny particle mass, which gives zero settling.

## Viewing the HTML

Everything the page needs (code, data, styles) is inside the file, and it opens straight
from disk. The only thing it fetches is basemap tiles: Esri gray canvas, topographic or
satellite, which you select in the page. With no network, or with "none" selected, the
plume still renders on a plain background.
