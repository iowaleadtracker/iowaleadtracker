# Turbulence-based cloud spread

How fast the lead cloud widens and deepens decides how far each level on the map reaches
and how high the concentrations are. This document describes the model's two methods to
compute that spread: the original **Briggs** stability-class curves and the new
**turbulence-based** method. It also describes all the data that we compared them against:
NOAA's HYSPLIT model on four past days, and measured spread in two tracer experiments
(Project Prairie Grass, 1956; Project Sagebrush, 2013). It goes with
[`MODEL.md`](MODEL.md), which covers the rest of the model.

> **Unofficial.** This is a screening model, not from the Army or any government agency.
> Don't use it to decide if you're safe; follow official instructions. HYSPLIT results
> here are this project's runs of NOAA's public software and are not official NOAA
> products.

**Status.** Since Nov. 24, 2026, the published maps on iowaleadtracker.com and the staged
maps use the turbulence-based method: the site build (`make_map_picker.py`, `MODEL_ARGS`)
passes `--spread turbulence`. The command line's default is still `--spread briggs`, so
earlier runs and scripts still give the same results. To match the site, pass
`--spread turbulence`. Saved forecasts pulled before the switch have no air temperature,
but refreshed forecasts include it. For the older forecasts, the build uses 2 °C, the
forecast at the plant over Wednesday's blast window (`FALLBACK_AIR_TEMPERATURE_C`). The
site's Methodology and References dialog describes the change in its change log.

Contents: [Summary](#summary) · [Using it](#using-it) · [Why change](#why-change) ·
[The method](#the-method) · [How other models do it](#how-other-models-do-it) ·
[Tracer data](#check-1-measured-spread-in-tracer-experiments) ·
[Vertical spread](#vertical-spread-at-prairie-grass) ·
[HYSPLIT](#check-2-noaa-hysplit-on-four-past-days) · [Sensitivity](#sensitivity) ·
[Wednesday's maps](#effect-on-wednesdays-maps) · [Stable nights](#stable-nights-and-meander) ·
[Limits](#limits) · [Reproducing](#reproducing-the-numbers) · [References](#references)

## Summary

- **The Briggs curves keep the cloud too narrow after the first hour.** The curves come
  from fits to short-range tracer data with short sampling times (mostly Project Prairie
  Grass, within 800 m). A modern repeat of those experiments, Project Sagebrush, measured
  crosswind spread about 2× wider than the curves beyond 400 m (Finn et al. 2016). Against
  Sagebrush's 169 measured values, the curves give 0.55× the measured spread. The
  turbulence-based method gives 0.78× (93% within a factor of 2).
- **Vertical spread is right on average in unstable air and too large in stable air.**
  Prairie Grass measured the air at the ground, which depends on σz and not on σy. Against
  it, the method gives 1.02× in unstable runs and 0.52× in stable ones. It spreads a
  release at the ground too deep for the first 200 m and, in unstable air, too shallow
  by 800 m. With σy, the air on the plume's centerline is 1.01× measured overall,
  but 1.40× in unstable runs and 0.64× in stable ones ([Vertical
  spread](#vertical-spread-at-prairie-grass)).
- **Against NOAA's HYSPLIT on four past days**, the Briggs curves put the high-level zones
  (air above DOE PAC-1, ground above 40 and 100 µg/ft²) 2–5× farther out than HYSPLIT in
  daytime neutral air (stability class D). The lowest ground zone (5 µg/ft²) is about the
  same. The turbulence-based method comes within 0.9–2.4× on every day, a stable evening
  too, and the cloud's path is the same. In these runs, HYSPLIT deposits the lead at this
  model's speeds. Later changes gave these results:
  - After the Nov. 25 weather fixes (HRRR's 80 m wind, the 975 hPa level), it comes
    within 0.8–1.9×. The stable evening moved from 1.5–1.8× to 1.0–1.1×
    ([Rerun](#rerun-after-the-nov-25-weather-fixes)).
  - Two changes went into the code on Dec. 7. The cloud starts as LLNL's HotSpot starts
    it, and the residual layer holds the part above the mixed layer from the release on.
    With them, it comes within 0.9–1.9×, and the stable evening's peak air at hours 1–3
    falls to 0.4–0.8× HYSPLIT's.
  - On Dec. 8, lead that settles out of the residual layer stays at its own height. With
    this change, it is still within 0.9–1.9×, and the evening's peak air is 0.4–0.7×
    ([Rerun](#rerun-after-the-dec-7-changes)).
  - That evening result depends on the wind that moves a puff whose center is above the
    mixed layer. In a test that takes this wind at no higher than the layer's top, the
    result is 0.5–1.0×.
- **At the same deposition speeds, its zone distances lean high on purpose, but its peak
  air reads low in stable air and on the windy day.**
  - The scheme's turbulence values are 1-hour values. The default scales the crosswind
    growth to a 10-minute basis. It does this with an averaging-time rule that CALPUFF
    uses for its Pasquill–Gifford curves (not for its turbulence option). This keeps the
    cloud about 0.7× as wide. The spread is then 0.77–0.78× the measured spread in both
    tracer experiments, where the 1-hour basis fits them (1.07×, 1.13×).
  - A narrower cloud raises concentrations along its path and lengthens the high zones,
    but lowers them off to the sides and shortens the lowest zones. With it, the zone
    distances on the four HYSPLIT days are 0.9–1.9× HYSPLIT's with the current code
    (0.9–2.4× in the first comparison). Nine of the 32 are below 1.0, and the lowest
    is 0.85×. This is a moderate high bias, where the Briggs curves are up to 5× high.
  - The highest hourly air in hours 1–3 is below HYSPLIT's in 14 of the 24 cases (four
    days, two deposition schemes, three hours). These are all of the stable evening's
    (0.4–0.7×), all of the windy day's (class D, 0.6–0.8×) and the overcast day's first
    hour (0.8×). Part of the stable evening's low result can come from HYSPLIT. Its
    particles settled at the deposition speeds of its inputs, and for the smaller sizes,
    these speeds are many times faster than ours. When this model's particles stand in for
    HYSPLIT's, that settling raises the evening's peak air in hours 2–5 by 1.2–1.5×
    (1.5–2.2× with Emerson's speeds; [HYSPLIT's
    settling](#hysplits-settling-in-these-runs)).
  - At Prairie Grass, the air on the centerline is 1.40× measured in unstable air
    but 0.64× in stable air.
- **With its own deposition scheme, HYSPLIT puts more lead on the ground.** By day, it
  deposits 1.6–3.9× as much lead as this model with any of its five schemes. Our ground
  zones above 40 and 100 µg/ft² then reach 0.26–0.73× as far as HYSPLIT's. No measurement
  shows which deposition is nearer the truth ([HYSPLIT with its own settling and
  deposition](#hysplit-with-its-own-settling-and-deposition)).
- **On Wednesday's forecast it changes the map's shape.** For the EPA permit case at noon,
  the high levels pull in: air above DOE PAC-1 from 19 to 10 miles, and ground
  above 100 µg/ft² from 12 to 7 miles. The 5 µg/ft² ground zone shortens from 127
  to 53 miles, and the lowest air level (0.15 µg/m³) covers about 2.5× the area. Right
  next to the plant, at Middletown, the two methods differ several-fold in either
  direction. The difference depends on the blast hour. See [Effect on Wednesday's
  maps](#effect-on-wednesdays-maps).
- **Calm nights need more work.** Sagebrush's night tests found plumes that swing
  across 50–150° of arc in light winds. Neither method represents that. The site's ±5°
  direction view is far narrower. See [Stable nights](#stable-nights-and-meander).

## Using it

```bash
python3 puff_dispersal.py ... --spread turbulence          # new method, defaults below
python3 puff_dispersal.py ... --spread briggs              # original method (default)
```

| Option | Default | Meaning |
|---|---|---|
| `--spread {briggs,turbulence}` | `briggs` | **Spread method.** `briggs`: Briggs (1973) rural curves by Pasquill stability class (the original). `turbulence`: growth from the turbulence at each puff, described here |
| `--sigma-v-min` | 0.2 | minimum crosswind turbulence σv, m/s (AERMOD's value; CALPUFF uses 0.5) |
| `--spread-averaging` | 10 | averaging time, minutes, for crosswind growth: σv × (minutes/60)^0.2. 10 gives a narrower cloud than 60 |
| `--air-temperature-c` | – | fix the air temperature (°C) and do not download it, so that saved forecasts replay |

With `--spread turbulence`, the model also downloads the 2 m air temperature from
Open-Meteo, unless you give `--air-temperature-c`. Where the temperature is missing, the
model uses 15 °C. The tuning options need `--spread turbulence`. With a constant wind
(`--wind`), there is no sunshine or cloud data. The turbulence method then treats the run
as an overcast night (stable), but the Briggs curves use class D.

Briggs runs request exactly what they always did, so their saved forecasts and maps are
unchanged. The map page's model note names the method used.

## Why change

The Briggs (1973) curves give the crosswind spread σy and the vertical spread σz as
functions of distance. There is one curve for each of six Pasquill stability classes (A,
very unstable, to F, very stable). The model picks the class each hour from wind, sunshine
and cloud (Turner 1970) and grows each puff along its class's curve. The curves rest
largely on Project Prairie Grass (Nebraska, 1956): 10-minute releases sampled on arcs out
to 800 m.

These curves have three problems for a map that runs 8 hours and 100 miles:

1. **Range.** The curves are fits to data within about a kilometer. At tens of miles, they
   are extrapolations.
2. **Spread over hours.** Real clouds continue to widen over hours, because the wind
   direction wanders and varies with height. The curves slow that growth (σy ∝ x^0.5 far
   out), so a cloud stays narrow and concentrated for too long.
3. **Measured spread is wider.** Sagebrush (Finn et al. 2016) found σy "consistently high
   by a factor of ~2 relative to the published dispersion curves" (Pasquill–Gifford,
   Markee, Briggs) for classes B–D beyond about 400 m. It also found σy wider than in
   AERMOD's scheme, "which still retains empirical parameters that are derived from the
   classical tracer studies."

Dispersion models in regulatory and emergency use (AERMOD, CALPUFF's turbulence option,
ADMS, HYSPLIT) moved from stability classes to turbulence. They compute the spread from
the crosswind and vertical turbulence (σv, σw), which they estimate from boundary-layer
theory. The new method follows them and uses their published formulas.

## The method

The code is in `dispersal/turbulence.py`. At every model time step (60 s on the site), it
does the three steps below for each puff.

### 1. Surface-layer scaling: u\*, L, w\*

The inputs are the weather at the puff and the land use. The weather gives the 10 m wind
u, the shortwave radiation, the cloud cover n (fraction), the 2 m air temperature T and
the mixing height z_i. The `--land-use` gives the roughness length z0 (0.02 m for crops).
The methods are those of AERMOD's meteorological preprocessor, AERMET (EPA 2026, Sec. 3):

- **Net radiation** (Holtslag and van Ulden 1983, Eq. 11, as AERMET uses it), with the
  forecast's shortwave radiation R instead of AERMET's estimate of R from the cloud cover:
  R_n = [(1 − r) R + c1 T⁶ − σ T⁴ + c2 n] / (1 + c3). The constants are c1 = 5.31×10⁻¹³
  W m⁻² K⁻⁶, c2 = 60 W m⁻² and c3 = 0.12 (their Eqs. 4, 5 and 8). We assume an albedo r
  = 0.2 for harvested cropland (they measured 0.23 over short grass). The printed AERMOD
  formulation shows "− c2 n" (Eq. 3). Holtslag and van Ulden's Eq. 11 has "+ c2 N", and
  this model uses that sign. AERMOD's critical-angle equation (Eq. 5), which sets Eq. 3 to
  zero, follows only from that sign.
- **Day** (R_n > 0): the sensible heat flux is H = 0.9 R_n / (1 + 1/Bo), with the Bowen
  ratio Bo = 1 (assumed for moist late-autumn fields). This is AERMOD's form. The soil
  takes 0.1 R_n, as in Holtslag and van Ulden's Eq. 13 (they split the rest with two
  moisture parameters instead of a Bowen ratio). A Monin–Obukhov iteration gives u\* and
  L: u\* = k u / [ln(z/z0) − Ψm(z/L) + Ψm(z0/L)], L = −ρc_p T u\*³ / (k g H) (eqs. 6–8).
  The iteration continues until u\* changes by less than 10⁻¹² of itself (up to 84 steps
  in light wind under strong sun). Then w\* = (g H z_i / (ρ c_p T))^(1/3) (eq. 9).
- **Night** (R_n ≤ 0): θ\* = 0.09 (1 − 0.5 n²) (eq. 16) and the stable u\* quadratic
  (eqs. 12–15, β_m = 5). Below the critical wind speed, the model scales both by u/u_cr.
  It limits the heat loss to θ\* u\* ≤ 0.05 m s⁻¹ K (eq. 21). Then L = T u\*² / (k g θ\*)
  and w\* = 0.

At an overcast noon in a 5 m/s wind, typical values are u\* 0.35 m/s, L −53 m and
w\* 1.1 m/s. On a clear night in a 2 m/s wind, they are u\* 0.06 m/s and L +5 m.

### 2. Turbulence at the puff's height: σv, σw

The model uses CALPUFF's similarity profiles (Scire et al. 2000, eqs. 2-52 to 2-64), with
a_n = exp(−0.9 z/h), where h is the mixing height:

| | σv (crosswind) | σw (vertical) |
|---|---|---|
| Unstable, L < 0 (to 1.2h) | [4 u\*² a_n² + 0.35 w\*²]^½ | z ≤ 0.1h: [1.6 u\*² a_n² + 2.9 u\*² (−z/L)^⅔]^½; 0.1–0.8h: [1.15 u\*² a_n² + 0.35 w\*²]^½; entrainment layer 0.8–1.2h: [1.15 u\*² a_n² + a_c 0.35 w\*²]^½ with a_c = ½ + (h − z)/(0.4h) to h, ⅓ + (1.2h − z)/(1.2h) above (eqs. 2-58 to 2-61) |
| Neutral or stable, L > 0 | u\* [1.6 C_s z/L + 1.8 a_n] / (1 + z/L) | 1.3 u\* [C_s z/L + a_n] / (1 + z/L), C_s = (1 − z/h)^¾ |
| Above the boundary layer (1.2h unstable, h stable) | minimum | minimum |

The turbulence has these minimums:

- σv ≥ `--sigma-v-min` (0.2 m/s) at all heights. This is AERMOD's near-surface lower limit
  (EPA 2026 eq. 115). AERMOD itself uses 0.5 m/s above the mixed layer. In this model,
  that value overspread the stable evening (see [Sensitivity](#sensitivity)).
- σw ≥ CALPUFF's defaults by class: 0.20, 0.12, 0.08, 0.06, 0.03, 0.016 m/s for A–F.

The model takes heights below 1 m as 1 m.

### 3. Growth: σy, σz

The growth uses Taylor's theorem with Draxler's (1976) travel-time functions, as in
CALPUFF (Scire et al. 2000, eqs. 2-39, 2-40, 2-65 to 2-67):

- σy = σv′ t f_y(t), f_y = 1 / (1 + 0.9 (t / 1000 s)^½)
- σz = σw t f_z(t), f_z = 1 / (1 + 0.9 (t / 500 s)^½) for L < 0, 1 / (1 + 0.945 (t / 100 s)^0.806) for L > 0
- σv′ = σv × (`--spread-averaging` / 60 min)^0.2. The turbulence values are 1-hour values.
  The default 10-minute basis multiplies σv by 0.70. This also applies to its minimum (0.2
  → 0.14 m/s) and to the linear growth beyond 550 m. The 0.2 exponent is CALPUFF's
  averaging-time rule (Scire et al. 2000, eq. 2-72), which CALPUFF applies to its
  Pasquill–Gifford σy, not to its turbulence option. This model borrows it as a deliberate
  choice (see [Choices](#choices-made-and-why)).

The weather changes from step to step. So each puff advances from its present size by the
virtual-time method. The model finds the travel time at which the curve for the current σv
(or σw) gives the puff's present σ. Then it steps forward from that time. Puffs never
shrink.

**Long range.** Draxler's f_y slows growth to σy ∝ t^½ after about 15 minutes, which
underestimates spread over hours. CALPUFF switches puffs to Heffter's (1965) linear growth
(σy ∝ t) once σy reaches 550 m (its `SYTDEP`, Scire et al. 2000 p. 2-29). The new method
switches at the same size but grows at the local turbulence rate, dσy/dt = σv′, instead of
Heffter's fixed rate. That difference is important at night. We tested a fixed 0.5 m/s
rate, the σy = 0.5t of Heffter's (1980) model (as given by Hanna, Briggs and Hosker 1982,
p. 88). It cut stable-evening peak air to a tenth of HYSPLIT's
([Sensitivity](#sensitivity)).

Everything else in the model (transport, ground and lid reflection, the well-mixed limit,
the residual layer, settling, deposition, washout, the gridding) is unchanged.

### Choices made, and why

| Choice | Value | Why |
|---|---|---|
| σv minimum | 0.2 m/s (0.14 after the 10-minute factor) | AERMOD's near-surface lower limit, applied at all heights. CALPUFF's 0.5 m/s overspread the stable evening against HYSPLIT (peak air 0.2×). Sagebrush suggests that real night meander is larger still (see [Stable nights](#stable-nights-and-meander)). A minimum can't represent that well either way. |
| Averaging basis | 10 min | The maintainer chose this basis as a deliberate lean toward a narrower cloud. It gives higher concentrations along the cloud's path and longer high zones than the 1-hour basis. This keeps the zone distances on the four HYSPLIT days at about or above HYSPLIT's. Peak air near the ground in hours 1–3 still reads low against HYSPLIT in stable air (0.4–0.7× on the evening) and on the windy day (0.6–0.8×). The spread is 0.77–0.78× the measured spread of both tracer experiments, which the 1-hour basis fits (1.07×, 1.13×). The 1-hour basis falls below HYSPLIT on the windy day. This basis is not CALPUFF's practice for its turbulence option. Also, the map's hourly means and the 60-minute PAC-1 are 1-hour quantities, so `--spread-averaging 60` is the physically consistent alternative. |
| Long-range switch | 550 m, at σv′ | CALPUFF's switch point. The growth is at the turbulence rate, not at Heffter's fixed rate, so that calm nights stay narrow. |
| Albedo, Bowen ratio | 0.2, 1.0 | Assumed for late-autumn cropland; not tuned. |

## How other models do it

This table comes from the documents themselves, which we read on Nov. 24, 2026:

| Model | Crosswind spread | Crosswind turbulence σv | Minimum σv | Long range / meander |
|---|---|---|---|---|
| This model, `--spread briggs` | Briggs rural curves by class: σy = c x (1 + 0.0001x)^−½ (class D c = 0.08) | – | – | – |
| This model, `--spread turbulence` | σv′ t f_y(t), linear at σv′ beyond 550 m | CALPUFF similarity | 0.2 m/s | – (±5° direction view on the site) |
| CALPUFF `MDISP=2` (Scire et al. 2000) | σv t f_y(t), Draxler (eqs. 2-39, 2-65) | similarity (eqs. 2-52 to 2-64) | 0.5 m/s, all classes | Heffter (σy ∝ t) once σy reaches 550 m |
| CALPUFF `MDISP=3`, its regulatory default | Pasquill–Gifford tables; × (τ_ave/60 min)^0.2 for the averaging time of the predicted concentrations | – | – | same switch |
| AERMOD (EPA 2026) | σv x / [u (1 + 78X)^0.3], X = σv x/(u z_i) (eqs. 77–78) | σv² = 3.6u\*² + 0.35w\*² (eqs. 38–41) | 0.2 m/s (eq. 115) | coherent and random plumes weighted by σr²/σh², time scale 24 h (eqs. 71–73) |
| HYSPLIT (Draxler and Hess 1997) | particles: Langevin, horizontal Lagrangian time scale 10,800 s, so spread grows about linearly for hours; puffs: dσh/dt = σu (eqs. 56–58, 80) | stable v′² = 4.5u\*²(1 − z/z_i)^1.5; unstable v′² = 0.36w\*² (eqs. 61–72) | – | horizontal deformation diffusivity (eq. 51) |
| SCIPUFF / HPAC (one of the models EPA's permit names) | second-order closure; also predicts concentration variance | boundary-layer profiles | not in the summary we could read | separate mesoscale "large-scale variability" inputs |

Field evaluations:

- **Irwin (1983)**, 11 tracer sites: Draxler's turbulence-based scheme gave "the smallest
  mean fractional error". It used σv and σw measured on site, not similarity estimates
  like ours. At Prairie Grass and Karlsruhe, its estimates "correlate better with the
  measurements" than Pasquill–Gifford's.
- **EPA's CALPUFF tracer evaluation** (Paumier and Brode 1998; Savannah River, Great
  Plains, INEL): the turbulence and Pasquill–Gifford options were both within a factor
  of 2 at about 100 km, with no clear winner. Both underestimated lateral spread at Great
  Plains' 100 km arc (central maxima 2–2.5× too high). At 600 km, σy was 2.5–3.5× too
  large, mostly from an unresolved night-time low-level jet. Pasquill–Gifford's vertical
  growth produced spurious secondary maxima.
- **Project Sagebrush Phase 1** (Finn et al. 2016): see above and the next section.
- **Project Sagebrush Phase 2** (2016, NOAA report and Finn et al. manuscript): see
  [Stable nights](#stable-nights-and-meander).

## Check 1: measured spread in tracer experiments

This check compares σy predicted from each test's measured weather against σy measured. It
then compares σz against the air that Prairie Grass measured at the ground ([Vertical
spread](#vertical-spread-at-prairie-grass)). The numbers are the geometric mean of
predicted ÷ measured, then the share within a factor of 2. The data and sources are in
[`tests/data/tracer/`](tests/data/tracer/README.md). `python3 tools/tracer_sigma_y.py`
makes the tables, and `tests/test_turbulence.py` checks the results.

- **Project Prairie Grass** (Barad 1958): 10-minute releases at 0.46 m, arcs 50–800 m. σy
  comes from J. S. Irwin's analysis, and the weather comes from the AERMOD files of the
  ASTM D6589 archive. Prairie Grass did not record classes, so Briggs uses classes from L
  and z0 (after Golder 1972).

  The archive's wind is at 1 m. The model transports puffs with the wind at 10 m or
  higher, so the check moves the archive's wind to 10 m with the Monin–Obukhov profile.
  Sagebrush's wind is already at 10 m. AERMOD's formula gets the lowest measured wind,
  nearer its plume height.
- **Project Sagebrush Phase 1** (Finn et al. 2015, 2016): continuous releases
  at 1.5 m, 10-minute samples, arcs 200–3,200 m, daytime classes A–D. We read σy from the
  vector data of the NOAA report's Fig. 212, and the weather from its Tables 19–23.
- "AERMOD" is AERMOD's σy formula with the same weather, for reference.

![Predicted vs measured σy, Prairie Grass and Sagebrush](docs/turbulence/tracer_sigma_y.png)

Each cell gives the geometric mean of predicted ÷ measured / the share within a factor
of 2.

**Prairie Grass** (280 values: 165 unstable, 115 stable), by arc distance:

| Group | n | Briggs (original) | Turbulence, 10-min (default) | Turbulence, 60-min | AERMOD |
|---|---|---|---|---|---|
| All | 280 | 0.78 / 75% | 0.77 / 87% | 1.07 / 87% | 0.97 / 83% |
| 50 m | 56 | 0.60 / 73% | 0.73 / 89% | 0.98 / 93% | 1.01 / 91% |
| 100 m | 56 | 0.69 / 79% | 0.73 / 88% | 1.01 / 91% | 1.02 / 89% |
| 200 m | 56 | 0.77 / 73% | 0.74 / 88% | 1.05 / 89% | 0.97 / 84% |
| 400 m | 56 | 0.88 / 75% | 0.79 / 86% | 1.11 / 86% | 0.94 / 79% |
| 800 m | 56 | 1.03 / 75% | 0.85 / 86% | 1.21 / 75% | 0.92 / 73% |

**Prairie Grass by stability:**

| Group | n | Briggs (original) | Turbulence, 10-min (default) | Turbulence, 60-min | AERMOD |
|---|---|---|---|---|---|
| Unstable | 165 | 0.65 / 76% | 0.73 / 89% | 1.03 / 95% | 0.90 / 87% |
| Stable | 115 | 1.01 / 74% | 0.81 / 84% | 1.12 / 76% | 1.08 / 77% |

**Sagebrush Phase 1** (169 values), by arc distance:

| Group | n | Briggs (original) | Turbulence, 10-min (default) | Turbulence, 60-min | AERMOD |
|---|---|---|---|---|---|
| All | 169 | 0.55 / 60% | 0.78 / 93% | 1.13 / 99% | 0.66 / 81% |
| 200 m | 21 | 0.47 / 33% | 0.84 / 100% | 1.19 / 100% | 0.89 / 100% |
| 400 m | 40 | 0.56 / 62% | 0.85 / 100% | 1.22 / 100% | 0.81 / 100% |
| 800 m | 42 | 0.57 / 69% | 0.80 / 98% | 1.14 / 100% | 0.68 / 93% |
| 1600 m | 44 | 0.59 / 70% | 0.80 / 84% | 1.15 / 98% | 0.62 / 75% |
| 3200 m | 22 | 0.50 / 45% | 0.58 / 82% | 0.89 / 95% | 0.39 / 18% |

**Sagebrush by test (IOP):**

| Group | n | Briggs (original) | Turbulence, 10-min (default) | Turbulence, 60-min | AERMOD |
|---|---|---|---|---|---|
| All | 169 | 0.55 / 60% | 0.78 / 93% | 1.13 / 99% | 0.66 / 81% |
| IOP 1 | 2 | 0.68 / 50% | 1.41 / 50% | 2.66 / 50% | 0.78 / 50% |
| IOP 2 | 30 | 0.60 / 70% | 0.72 / 97% | 1.07 / 100% | 0.56 / 67% |
| IOP 3 | 48 | 0.61 / 73% | 0.76 / 92% | 1.08 / 98% | 0.58 / 75% |
| IOP 4 | 41 | 0.44 / 34% | 0.76 / 88% | 1.09 / 100% | 0.76 / 80% |
| IOP 5 | 48 | 0.57 / 65% | 0.85 / 98% | 1.21 / 100% | 0.74 / 98% |

What the tables show:

- **The Briggs curves are narrow at Sagebrush (0.55×) and fit Prairie Grass better
  (0.78×)**, as expected, because they come from data of the Prairie Grass era.
- **AERMOD fits Prairie Grass best (0.97×)** and falls short at Sagebrush's longer
  distances (0.39× at 3,200 m). This agrees with Finn et al.'s remark that its constants
  come from the classical studies.
- **The turbulence method is the most consistent across both**: 0.77× Prairie Grass
  and 0.78× Sagebrush with the default 10-minute basis (87% and 93% within a factor of 2).
  With the 1-hour basis, it gives 1.07× and 1.13×. Sagebrush found that averaging time had
  little effect (10–60 min), which favors the 1-hour basis there. The default leans narrow
  on purpose.
- At Prairie Grass, the turbulence method is about as close in stable air (0.81×) as in
  unstable air (0.73×). But the Briggs curves swing from 1.01× to 0.65×.

### Vertical spread at Prairie Grass

The tables above check σy only. Prairie Grass also measured how much tracer reached its
samplers, 1.5 m above the ground, and that checks σz. J. S. Irwin's analysis of the same
runs (https://harmo.org/jsirwin/Model_Evaluation-March2013.html) gives two values at each
arc, each divided by the release rate Q. These are the crosswind-integrated concentration
CY and the centerline maximum CMAX of a Gaussian fitted across the arc.
`python3 tools/tracer_sigma_z.py` makes the tables, and the data are in
[`tests/data/tracer/`](tests/data/tracer/README.md).

- **CY/Q doesn't depend on σy.** For a plume carried at speed u, it is the vertical
  profile's density at 1.5 m divided by u, so it checks σz alone. While the plume is
  shallow, it is about 0.8 / (σz u).
- **CMAX/Q = CY/Q / (√(2π) σy)** checks the two together. It is the air at the ground on
  the plume's centerline, which is what the map's air shows.
- **How the check predicts σz.** σz grows as the model grows it (`grow`), from a point,
  over the travel time x/u with the wind at 10 m. σw comes from the run's u\*, L and w\*
  at 1 m (the scheme raises lower heights to 1 m). As in the model, the check reflects the
  profile at the ground and under the mixing height. The profile counts as evenly mixed
  beyond 1.6 times the mixing height, but no run gets that far. "Turbulence, 1 m wind"
  uses the wind at 1 m instead, nearer the plume's height. Briggs uses the model's σz
  curves for each run's class from L and z0, as above.
- **The tracer was sulfur dioxide**, which Finn et al. (2016) note "was more prone to loss
  by deposition and reaction than is SF6". Nothing here removes it. Sawford (2001)
  integrated the vertical profiles measured 100 m from the source. He found that the
  tracer carried past them was about equal to the release. Most runs were within ±15% of
  the mean, and the mean was slightly above 1. He concluded "it is almost certain that
  deposition is much less than is implied by a deposition velocity of wd = 0.05u\*".

Each cell gives the geometric mean of predicted ÷ measured / the share within a factor
of 2.

**CY/Q, all runs** (280 values), by arc distance and by stability:

| Group | n | Briggs (original) | Turbulence (default) | Turbulence, 1 m wind |
|---|---|---|---|---|
| All | 280 | 0.72 / 68% | 0.78 / 71% | 0.91 / 79% |
| 50 m | 56 | 0.58 / 75% | 0.57 / 86% | 0.72 / 96% |
| 100 m | 56 | 0.58 / 75% | 0.58 / 73% | 0.67 / 84% |
| 200 m | 56 | 0.62 / 71% | 0.66 / 64% | 0.75 / 71% |
| 400 m | 56 | 0.78 / 66% | 0.89 / 68% | 1.03 / 75% |
| 800 m | 56 | 1.18 / 50% | 1.45 / 62% | 1.73 / 66% |
| Unstable | 165 | 0.92 / 80% | 1.02 / 79% | 1.07 / 79% |
| Stable | 115 | 0.50 / 50% | 0.52 / 58% | 0.73 / 78% |

**CY/Q, unstable runs:**

| Group | n | Briggs (original) | Turbulence (default) | Turbulence, 1 m wind |
|---|---|---|---|---|
| All | 165 | 0.92 / 80% | 1.02 / 79% | 1.07 / 79% |
| 50 m | 33 | 0.57 / 79% | 0.61 / 97% | 0.64 / 100% |
| 100 m | 33 | 0.65 / 94% | 0.70 / 97% | 0.73 / 97% |
| 200 m | 33 | 0.77 / 94% | 0.86 / 76% | 0.89 / 73% |
| 400 m | 33 | 1.15 / 76% | 1.32 / 70% | 1.37 / 70% |
| 800 m | 33 | 2.02 / 58% | 2.34 / 58% | 2.46 / 55% |

**CY/Q, stable runs:**

| Group | n | Briggs (original) | Turbulence (default) | Turbulence, 1 m wind |
|---|---|---|---|---|
| All | 115 | 0.50 / 50% | 0.52 / 58% | 0.73 / 78% |
| 50 m | 23 | 0.59 / 70% | 0.51 / 70% | 0.84 / 91% |
| 100 m | 23 | 0.50 / 48% | 0.45 / 39% | 0.60 / 65% |
| 200 m | 23 | 0.45 / 39% | 0.45 / 48% | 0.58 / 70% |
| 400 m | 23 | 0.44 / 52% | 0.51 / 65% | 0.68 / 83% |
| 800 m | 23 | 0.55 / 39% | 0.74 / 70% | 1.04 / 83% |

**CMAX/Q, all runs.** The turbulence columns use σy on the 10-minute and 60-minute bases
from the tables above, with the same σz:

| Group | n | Briggs (original) | Turbulence, 10-min (default) | Turbulence, 60-min |
|---|---|---|---|---|
| All | 280 | 0.92 / 56% | 1.01 / 60% | 0.73 / 46% |
| 50 m | 56 | 0.96 / 82% | 0.78 / 86% | 0.58 / 57% |
| 100 m | 56 | 0.84 / 68% | 0.80 / 64% | 0.58 / 46% |
| 200 m | 56 | 0.80 / 59% | 0.88 / 57% | 0.63 / 39% |
| 400 m | 56 | 0.88 / 45% | 1.13 / 54% | 0.80 / 43% |
| 800 m | 56 | 1.15 / 29% | 1.71 / 39% | 1.20 / 45% |
| Unstable | 165 | 1.41 / 72% | 1.40 / 66% | 0.99 / 60% |
| Stable | 115 | 0.49 / 34% | 0.64 / 51% | 0.47 / 26% |

What the tables show:

- **On average σz is about right in unstable air and too large in stable air.** CY/Q
  is 1.02× measured in unstable runs and 0.52× in stable ones. Overall, it is 0.78×,
  with 71% within a factor of 2. The Briggs curves give much the same (0.92× and 0.50×).
- **The error changes with distance.** At 50–100 m, the predicted CY/Q is 0.6–0.7×
  measured in unstable air and about 0.5× in stable air. So the predicted plume is too
  deep there. In unstable air, it then falls behind, to 1.3× measured at 400 m and 2.3×
  at 800 m. The measured plume deepened faster than σw t f_z(t) allows. The Briggs curves
  show the same pattern (0.57× to 2.0×).
- **Uptake by the grass doesn't explain the far arcs.** The grass removes tracer in
  proportion to the air at the ground. At each arc, the median measured CY/Q is 2–8 times
  higher in stable runs than in unstable ones (geometric means 1.8–12 times). So any
  uptake lowers the stable runs' far arcs most. But from 50 to 800 m, the ratio rises 1.5
  times in stable runs and 4 times in unstable ones. This adds to Sawford's finding
  at 100 m.
- **Near the ground, the measured plume spreads between two models.** Sawford (2001)
  looked at near-neutral runs (|1/L| ≤ 0.03 m⁻¹). He found that a Lagrangian model with
  the surface-layer diffusivity for heat left about 40% too much tracer at the
  ground 100 m out. It needed about 40% more diffusivity to match. In the same range
  of 1/L here (32 runs), σw t f_z(t) gives CY/Q at 100 m of 0.53× measured (0.56× with
  the 1 m wind). So the measured plume deepened faster than that diffusivity allows and
  more slowly than this growth.
- **In stable air, the wind's height is important.** With the wind at 1 m, the stable runs
  go from 0.52× to 0.73× (78% within 2×), and the unstable ones barely move (1.02×
  to 1.07×). With σz = σw t f_z(t) and t = x/u, CY/Q goes as 1 / (σw x f_z(x/u)). A slower
  wind gives a longer travel time and a smaller f_z. The stable f_z falls much faster with
  time than the unstable one. The model moves puffs with the wind at 10 m or higher, so
  the default column is what the model does.
- **CMAX/Q, the air on the centerline, is 1.01× measured** with the default 10-minute σy,
  because σy at 0.77× and CY/Q at 0.78× cancel. By stability, they don't cancel: CMAX/Q
  is 1.40× in unstable air and 0.64× in stable air. The 60-minute basis gives 0.73×
  overall.
- **What it means for the maps.** The site's cloud isn't a release at 0.46 m. Each of its
  layers starts with σz a fifth of the cloud top's height, as HotSpot starts it
  (`build_puffs`). The model takes σw at the layer's height. For the 251 m cloud of
  Check 2's command, that is σz 50 m, with layers at the ground and from 50 to 201 m. So
  no arc here reaches the spread that the cloud starts with. In the model, Prairie Grass's
  plumes have a median σz of 45 m at 800 m in unstable runs and 21 m in stable ones.

  For a cloud that starts aloft, a σz that is too large brings lead to the ground sooner
  and does not dilute it there. So the sign of these errors doesn't carry over. No data
  here checks σz for a cloud aloft, the lid or the residual layer.

## Check 2: NOAA HYSPLIT on four past days

This check runs the site's EPA permit release on four past cases, which we chose for
different weather, for 5 hours each. The release is 9,700 lb of lead azide, with 100% of
its 6,900 lb of lead airborne in 0.3–10 µm sizes and a cloud top at 251 m. We compared the
results with NOAA's HYSPLIT 5.4.2 (public Linux build), which ran on NOAA's archived 3 km
HRRR weather as 3D particles (its default). Our model used Open-Meteo's HRRR on its
usual 5×5 grid. For air, our values are at ground level, and HYSPLIT's are in its 0–10 m
layer. The full setup, the HYSPLIT inputs and earlier variants are in
[`validation/hysplit-backtest/`](validation/hysplit-backtest/README.md).

This model's `--hysplit` export wrote HYSPLIT's inputs. We then gave them this model's
deposition speeds (Zhang, or Emerson) at its 5 m/s reference wind, one fixed speed for
each size. HYSPLIT takes such a speed as the size's settling speed too, so its 0.3
and 1 µm lead fell many times faster than ours settles. The differences come from
transport and spread, and from that settling (within 8% by day except for hour 5, up
to 2.2× on the stable evening's peak air; see [HYSPLIT's settling in these
runs](#hysplits-settling-in-these-runs)). On the windy day, they also come from rain
washout (see the [Dec. 7 rerun](#rerun-after-the-dec-7-changes)). Since Dec. 7, they
also come from the starting cloud. HYSPLIT's inputs spread the lead evenly from 10 m to
the top, and our model now starts the cloud as HotSpot does.

On Dec. 9, HYSPLIT ran the four days again in its resistance mode. In this mode, it works
out settling from each size and density, and it deposits by its own scheme. By day, it then
deposits 2.9–5.3 times as much lead as with our speeds. That is more than any of our five
deposition schemes deposit ([HYSPLIT with its own settling and
deposition](#hysplit-with-its-own-settling-and-deposition)). The tables below keep the runs
with our speeds, so that both models deposit alike.

| Case | Release (CST) | Weather at the plant | Class | Mixing height |
|---|---|---|---|---|
| Overcast | Mon. Nov. 23, noon | NW 4–5.5 m/s, overcast | D | ~750 m |
| Sunny | Thu. Nov. 19, noon | SW ~5 m/s, clear | B–C | 670–950 m |
| Windy | Sun. Nov. 22, noon | NW 7.6–8.3 m/s, clearing | D | ~900 m |
| Stable evening | Thu. Nov. 19, 6 p.m. | S–SE ~2 m/s, clear | F | ~50 m |

![Overcast case: Briggs, turbulence and HYSPLIT](docs/turbulence/monday_three_way.png)

![Ours ÷ HYSPLIT on four days: the Briggs curves and the turbulence spread, with the same code, weather and starting cloud](docs/turbulence/four_day_ratios.png)

The figure gives ours ÷ HYSPLIT with Zhang's speeds for the Briggs curves and for the
turbulence spread. Both ran with the current model on the same saved weather, so only the
spread method differs. The current model has HotSpot's starting cloud and the residual
layer, which holds aloft the part of the cloud above the mixed layer ([the Dec. 7
rerun](#rerun-after-the-dec-7-changes)). The tables below give both methods as of Nov. 24,
before those changes, on weather downloaded then. `tools/four_day_hysplit.py` makes the
runs and draws the figure.

On the two class D days (overcast and windy), the Briggs curves still put the high-level
zones 1.9–5.4× as far out as HYSPLIT. The turbulence spread gives 1.0–1.9×. The Briggs
curves' peak air at hour 3 is 2.4–5.6× HYSPLIT's, and the turbulence spread
gives 0.6–1.1×.

On the stable evening, the two are closer. The zones are 0.7–1.1× with the Briggs curves
and 1.0–1.2× with the turbulence spread, and peak air at hour 3 is 0.3× and 0.5×. Both
methods' zones came down from the Nov. 24 tables (1.2–1.7× and 1.5–1.8×). So the evening's
agreement in zones comes mainly from changes other than the spread method. For the
turbulence spread, the Nov. 25 weather fixes alone took them to 1.0–1.1×. The starting
cloud and the residual layer mostly moved its peak air, from above HYSPLIT's to below it.

#### Overcast (Mon. Nov. 23, noon, class D)

| Run | Peak air h1 / h2 / h3 / h5 (µg/m³) | Air ≥ PAC-1 | Ground ≥100 / ≥40 / ≥5 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Briggs (original), Zhang | 815 / 125 / 60 / 23 | 43 mi | 24 / 44 / 76 mi | 923 lb |
| Briggs (original), Emerson | 814 / 115 / 60 / 21 | 42 mi | 29 / 48 / 76 mi | 1,221 lb |
| **Turbulence (default)**, Zhang | 770 / 38 / 14 / 6 | 18 mi | 12 / 20 / 69 mi | 689 lb |
| **Turbulence (default)**, Emerson | 769 / 38 / 14 / 5 | 18 mi | 13 / 24 / 72 mi | 906 lb |
| Turbulence, 60-min basis, Zhang | 752 / 21 / 8 / 3 | 12 mi | 8.0 / 15 / 58 mi | 686 lb |
| Turbulence, σv ≥ 0.5 m/s, Zhang | 770 / 38 / 14 / 6 | 18 mi | 12 / 20 / 69 mi | 689 lb |
| *HYSPLIT, Zhang speeds* | 1,000 / 21 / 13 / 9 | 12 mi | 5.9 / 14 / 69 mi | 595 lb |
| *HYSPLIT, Emerson speeds* | 1,007 / 20 / 13 / 7 | 11 mi | 8.0 / 15 / 70 mi | 778 lb |

#### Sunny (Thu. Nov. 19, noon, class B–C)

| Run | Peak air h1 / h2 / h3 / h5 (µg/m³) | Air ≥ PAC-1 | Ground ≥100 / ≥40 / ≥5 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Briggs (original), Zhang | 849 / 25 / 17 / 13 | 14 mi | 5.3 / 21 / 91 mi | 643 lb |
| Briggs (original), Emerson | 848 / 23 / 16 / 12 | 14 mi | 7.6 / 31 / 92 mi | 844 lb |
| **Turbulence (default)**, Zhang | 1,024 / 22 / 9 / 5 | 15 mi | 9.4 / 18 / 76 mi | 662 lb |
| **Turbulence (default)**, Emerson | 1,023 / 22 / 8 / 4 | 15 mi | 11 / 21 / 84 mi | 868 lb |
| Turbulence, 60-min basis, Zhang | 963 / 13 / 5 / 2 | 10.0 mi | 6.5 / 12 / 58 mi | 658 lb |
| Turbulence, σv ≥ 0.5 m/s, Zhang | 1,024 / 22 / 9 / 4 | 15 mi | 9.4 / 18 / 75 mi | 661 lb |
| *HYSPLIT, Zhang speeds* | 801 / 15 / 8 / 9 | 8.2 mi | 5.3 / 11 / 87 mi | 677 lb |
| *HYSPLIT, Emerson speeds* | 803 / 14 / 8 / 9 | 8.8 mi | 6.2 / 17 / 90 mi | 886 lb |

#### Windy (Sun. Nov. 22, noon, class D)

| Run | Peak air h1 / h2 / h3 / h5 (µg/m³) | Air ≥ PAC-1 | Ground ≥100 / ≥40 / ≥5 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Briggs (original), Zhang | 586 / 37 / 18 / 0 | 31 mi | 20 / 88 / 90 mi | 1,078 lb |
| Briggs (original), Emerson | 585 / 37 / 16 / 0 | 30 mi | 25 / 88 / 90 mi | 1,361 lb |
| **Turbulence (default)**, Zhang | 567 / 10 / 5 / 0 | 14 mi | 11 / 20 / 90 mi | 728 lb |
| **Turbulence (default)**, Emerson | 566 / 10 / 5 / 0 | 14 mi | 13 / 23 / 90 mi | 908 lb |
| Turbulence, 60-min basis, Zhang | 543 / 7 / 3 / 0 | 9.9 mi | 8.5 / 14 / 91 mi | 734 lb |
| Turbulence, σv ≥ 0.5 m/s, Zhang | 567 / 10 / 5 / 0 | 14 mi | 11 / 20 / 90 mi | 728 lb |
| *HYSPLIT, Zhang speeds* | 636 / 15 / 8 / 1 | 14 mi | 11 / 16 / 84 mi | 507 lb |
| *HYSPLIT, Emerson speeds* | 641 / 15 / 8 / 1 | 15 mi | 12 / 20 / 84 mi | 662 lb |

On this day, the current model deposits 1,130 lb with Zhang's speeds: about 740 lb dry
and 390 lb washed out by rain ([Dec. 7 rerun](#rerun-after-the-dec-7-changes)). The
Nov. 24 figure of 728 lb is near the dry part alone. We did not find out whether the
Nov. 24 runs had this rain.

#### Stable evening (Thu. Nov. 19, 6 p.m., class F)

| Run | Peak air h1 / h2 / h3 / h5 (µg/m³) | Air ≥ PAC-1 | Ground ≥100 / ≥40 / ≥5 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Briggs (original), Zhang | 1,429 / 420 / 237 / 146 | 77 mi | 33 / 44 / 78 mi | 1,236 lb |
| Briggs (original), Emerson | 1,422 / 418 / 236 / 133 | 70 mi | 33 / 53 / 78 mi | 1,435 lb |
| **Turbulence (default)**, Zhang | 1,463 / 702 / 397 / 190 | 69 mi | 38 / 69 / 70 mi | 1,122 lb |
| **Turbulence (default)**, Emerson | 1,454 / 643 / 394 / 161 | 69 mi | 62 / 69 / 70 mi | 1,278 lb |
| Turbulence, 60-min basis, Zhang | 1,458 / 594 / 309 / 84 | 48 mi | 38 / 40 / 70 mi | 1,123 lb |
| Turbulence, σv ≥ 0.5 m/s, Zhang | 1,417 / 417 / 96 / 31 | 37 mi | 34 / 36 / 68 mi | 1,123 lb |
| *HYSPLIT, Zhang speeds* | 1,742 / 554 / 495 / 97 | 45 mi | 23 / 38 / 53 mi | 1,662 lb |
| *HYSPLIT, Emerson speeds* | 1,863 / 622 / 544 / 106 | 39 mi | 26 / 40 / 56 mi | 2,377 lb |

#### Ours ÷ HYSPLIT, same deposition speeds

| Case | Run | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Peak air h2 | Peak air h3 |
|---|---|---|---|---|---|---|---|
| Overcast | Briggs (original), Zhang | 3.7× | 4.1× | 3.2× | 1.1× | 5.8× | 4.6× |
| Overcast | Briggs (original), Emerson | 4.0× | 3.7× | 3.1× | 1.1× | 5.7× | 4.6× |
| Overcast | **Turbulence (default)**, Zhang | 1.6× | 2.0× | 1.5× | 1.0× | 1.8× | 1.1× |
| Overcast | **Turbulence (default)**, Emerson | 1.7× | 1.7× | 1.5× | 1.0× | 1.9× | 1.1× |
| Overcast | Turbulence, 60-min basis, Zhang | 1.1× | 1.3× | 1.1× | 0.8× | 1.0× | 0.6× |
| Overcast | Turbulence, σv ≥ 0.5 m/s, Zhang | 1.6× | 2.0× | 1.5× | 1.0× | 1.8× | 1.1× |
| Sunny | Briggs (original), Zhang | 1.7× | 1.0× | 1.9× | 1.0× | 1.7× | 2.2× |
| Sunny | Briggs (original), Emerson | 1.6× | 1.2× | 1.8× | 1.0× | 1.6× | 1.9× |
| Sunny | **Turbulence (default)**, Zhang | 1.8× | 1.8× | 1.6× | 0.9× | 1.4× | 1.2× |
| Sunny | **Turbulence (default)**, Emerson | 1.7× | 1.8× | 1.3× | 0.9× | 1.5× | 1.0× |
| Sunny | Turbulence, 60-min basis, Zhang | 1.2× | 1.2× | 1.1× | 0.7× | 0.8× | 0.7× |
| Sunny | Turbulence, σv ≥ 0.5 m/s, Zhang | 1.8× | 1.8× | 1.6× | 0.9× | 1.4× | 1.2× |
| Windy | Briggs (original), Zhang | 2.2× | 1.9× | 5.4× | 1.1× | 2.5× | 2.3× |
| Windy | Briggs (original), Emerson | 2.0× | 2.1× | 4.3× | 1.1× | 2.4× | 2.1× |
| Windy | **Turbulence (default)**, Zhang | 1.0× | 1.1× | 1.2× | 1.1× | 0.7× | 0.6× |
| Windy | **Turbulence (default)**, Emerson | 0.9× | 1.1× | 1.1× | 1.1× | 0.7× | 0.6× |
| Windy | Turbulence, 60-min basis, Zhang | 0.7× | 0.8× | 0.9× | 1.1× | 0.5× | 0.4× |
| Windy | Turbulence, σv ≥ 0.5 m/s, Zhang | 1.0× | 1.1× | 1.2× | 1.1× | 0.7× | 0.6× |
| Stable evening | Briggs (original), Zhang | 1.7× | 1.4× | 1.2× | 1.5× | 0.8× | 0.5× |
| Stable evening | Briggs (original), Emerson | 1.8× | 1.3× | 1.3× | 1.4× | 0.7× | 0.4× |
| Stable evening | **Turbulence (default)**, Zhang | 1.5× | 1.6× | 1.8× | 1.3× | 1.3× | 0.8× |
| Stable evening | **Turbulence (default)**, Emerson | 1.8× | 2.4× | 1.7× | 1.2× | 1.0× | 0.7× |
| Stable evening | Turbulence, 60-min basis, Zhang | 1.0× | 1.6× | 1.1× | 1.3× | 1.1× | 0.6× |
| Stable evening | Turbulence, σv ≥ 0.5 m/s, Zhang | 0.8× | 1.5× | 1.0× | 1.3× | 0.8× | 0.2× |

What the tables show:

- **The cloud's path matches HYSPLIT** within about 5° in daytime (not in the stable
  evening, where ours heads 20–30° farther west).
- **Briggs runs 2–5× HYSPLIT's distances in daytime neutral air** (overcast, windy) and
  holds high concentrations far too long (peak air at hour 3: 4.6× and 2.3×).
- **Turbulence (default) runs 0.9–2.4×** on every distance on every day. This is a
  moderate high bias. Peak air after the first hour is close to HYSPLIT's on the overcast
  and sunny days (1.0–1.2× at hour 3). It is lower on the windy day (0.6×) and the stable
  evening (0.7–0.8×).
- **The ≥5 µg/ft² zone is about the same in every method** here, but this test says little
  about it. The 5-hour runs end before the zone does. On the windy day, the cloud leaves
  the 120 km test map by hour 5 (every method gives 90 miles). On Wednesday's 8-hour maps,
  it is the zone that changes most.
- **The deposition scheme** (Zhang or Emerson) changes the ground zones by up to about 50%
  but not the comparison with HYSPLIT.

### Rerun after the Nov. 25 weather fixes

On Nov. 25, the model's weather changed in two ways that touch this check. TURBULENCE.md's
method did not change.

- The model now uses HRRR's 80 m wind. Open-Meteo has no 120 m wind for HRRR, so before
  the fix, the model guessed that level from the 10 m wind with the stability power law.
- The model now uses the 975 hPa level. Before the fix, a rule meant to skip levels under
  the ground dropped it and 1000 hPa. This left no wind data between 80 m and
  about 450 m. 975 hPa is about 250 m up at the plant. The model asks for 1000 hPa again
  too. But at the plant, that level is below the 80 m level, so the model carries the 80 m
  wind up instead.

The GFS and ECMWF changes of the same day don't apply here, because these runs use HRRR
only. HYSPLIT's numbers don't change, because it reads NOAA's HRRR files directly.

We ran both versions again the same day on the same Open-Meteo HRRR, with the commands
under [Reproducing the numbers](#reproducing-the-numbers). The Nov. 24 code reproduced the
published **Turbulence (default)** rows above to within rounding, so the archived weather
was the same as before. Ours ÷ HYSPLIT, same deposition speeds:

| Case | Run | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Peak air h1 | Peak air h2 | Peak air h3 |
|---|---|---|---|---|---|---|---|---|
| Overcast | Before, Zhang | 1.5× | 2.0× | 1.4× | 1.0× | 0.8× | 1.8× | 1.1× |
| Overcast | **After**, Zhang | 1.5× | 1.8× | 1.4× | 1.0× | 0.9× | 1.9× | 1.1× |
| Sunny | Before, Zhang | 1.8× | 1.8× | 1.6× | 0.9× | 1.3× | 1.5× | 1.1× |
| Sunny | **After**, Zhang | 1.9× | 1.9× | 1.6× | 0.9× | 1.2× | 1.5× | 1.1× |
| Windy | Before, Zhang | 1.0× | 1.0× | 1.2× | 1.1× | 0.9× | 0.7× | 0.6× |
| Windy | **After**, Zhang | 1.0× | 1.0× | 1.2× | 1.1× | 0.9× | 0.7× | 0.6× |
| Stable evening | Before, Zhang | 1.5× | 1.7× | 1.8× | 1.3× | 0.8× | 1.3× | 0.8× |
| Stable evening | **After**, Zhang | 1.0× | 1.1× | 1.1× | 0.8× | 1.3× | 1.4× | 1.2× |
| Stable evening | Before, Emerson | 1.8× | 2.4× | 1.7× | 1.2× | 0.8× | 1.0× | 0.7× |
| Stable evening | **After**, Emerson | 1.1× | 1.6× | 1.1× | 0.8× | 1.2× | 1.2× | 1.0× |

After the fixes, the stable evening's own numbers with Zhang's speeds are these. Peak air
is 2,197 / 761 / 596 / 263 µg/m³ at hours 1, 2, 3 and 5. Air above PAC-1 reaches 43 mi,
and ground above 100 / 40 / 5 µg/ft² reaches 24 / 43 / 43 mi. The deposited lead
is 1,120 lb. Emerson's daytime rows move like Zhang's.

- **The stable evening improves the most.** The old guess at 120 m was a fast, unturned
  wind: 7.8 m/s from 183° in the first hour, from a 2 m/s surface wind and the class F
  power law. HRRR's 80 m wind was 3.3 m/s from 209°, and the wind at 975 hPa (about 200 m
  up) was 4.4 m/s from 218°. The cloud now travels about a third less far in 5 hours. Its
  path turns about 14° to the east, toward HYSPLIT's (before, ours headed 20–30° west of
  it).

  Its distances go from 1.5–1.8× HYSPLIT's to 1.0–1.1×. The 5 µg/ft² zone is now 0.8×,
  because the 5-hour run ends nearer the plant. Peak air at hours 1–3 rises to 1.2–1.4×.
- **The daytime days barely change.** The distances are within 0.1× of before, and the
  path is within about 1°. Peak air in the first hour moves toward HYSPLIT's on the
  overcast and sunny days (0.8× to 0.9×, 1.3× to 1.2×). In well-mixed daytime air, the
  guessed and real winds near the ground were close.
- **The figures above** (`docs/turbulence/*.png`) and the earlier tables are from before
  the fixes. The exception is the four-day figure, which shows both spread methods with
  the current model on the weather saved on Dec. 7 ([Dec. 7
  rerun](#rerun-after-the-dec-7-changes)).

These tables are a record of the Nov. 25 rerun, and they stay as they are. Since
December 2026, the model mixes residual mass that mixes back down separately, and no
longer makes the whole puff count as mixed (MODEL.md, Residual layer). That moves three of
the stable evening's ratios across a rounding step. With Zhang's speeds, peak air at
hour 2 becomes 1.5× HYSPLIT's (1.4× above). With Emerson's, peak air at hours 2 and 3
becomes 1.3× and 1.1× (1.2× and 1.0×). Every other ratio rounds the same.

### Rerun after the Dec. 7 changes

Two changes made in the code on Dec. 7 moved these numbers:

- The model's starting cloud became LLNL HotSpot's (Homann and Aluzzi 2014; MODEL.md). It
  puts 4, 16, 25, 35 and 20% of the lead at the ground and at 0.2, 0.4, 0.6 and 0.8 of the
  cloud top. Each part has a sideways spread of 0.1 of the top. Before, the model spread
  the lead evenly over five layers, with a spread of 0.25 of the top.
- From the release on, the residual layer now holds the part of the cloud above the top of
  the mixed layer. That part settles there (MODEL.md, Vertical and Residual layer).
  Before, a puff that started above the mixed layer stayed whole in the free air until the
  layer grew past its center.

The mean free path of air also went from 0.068 to 0.065 µm (settling speeds change by
under 2%). The turbulence method did not change. We ran both versions on Dec. 8 on the
same saved Open-Meteo HRRR, so only the code differs. We fetched that weather on Dec. 7,
and it is now in
[`validation/hysplit-backtest/weather/`](validation/hysplit-backtest/weather/README.md).

"Before" is the model as of Dec. 7 before these changes (main, with the residual-layer fix
noted above). "Dec. 8" adds the rule for lead that settles out of the residual layer,
which the text below the table describes. HYSPLIT's numbers don't change. Ours ÷ HYSPLIT,
same deposition speeds:

| Case | Run | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Peak air h1 | Peak air h2 | Peak air h3 |
|---|---|---|---|---|---|---|---|---|
| Overcast | Before, Zhang | 1.5× | 1.8× | 1.4× | 1.0× | 0.9× | 1.8× | 1.1× |
| Overcast | **After**, Zhang | 1.6× | 1.9× | 1.4× | 1.0× | 0.8× | 1.9× | 1.1× |
| Sunny | Before, Zhang | 1.9× | 1.9× | 1.6× | 0.9× | 1.2× | 1.5× | 1.1× |
| Sunny | **After**, Zhang | 1.9× | 1.9× | 1.7× | 0.9× | 1.1× | 1.5× | 1.1× |
| Windy | Before, Zhang | 1.0× | 1.0× | 1.2× | 1.1× | 0.9× | 0.7× | 0.6× |
| Windy | **After**, Zhang | 1.0× | 1.1× | 1.2× | 1.1× | 0.8× | 0.7× | 0.6× |
| Stable evening | Before, Zhang | 1.0× | 1.1× | 1.1× | 0.8× | 1.3× | 1.5× | 1.2× |
| Stable evening | **After**, Zhang | 1.2× | 1.0× | 1.3× | 1.0× | 0.8× | 0.7× | 0.5× |
| Stable evening | **Dec. 8**, Zhang | 1.2× | 1.0× | 1.0× | 1.0× | 0.7× | 0.7× | 0.5× |
| Stable evening | Before, Emerson | 1.1× | 1.6× | 1.1× | 0.8× | 1.2× | 1.3× | 1.1× |
| Stable evening | **After**, Emerson | 1.3× | 0.9× | 1.2× | 1.0× | 0.7× | 0.6× | 0.4× |
| Stable evening | **Dec. 8**, Emerson | 1.3× | 0.9× | 1.0× | 1.0× | 0.7× | 0.6× | 0.4× |

After the changes, the stable evening's own numbers with Zhang's speeds are these. Peak
air is 1,313 / 367 / 244 / 126 µg/m³ at hours 1, 2, 3 and 5. Air above PAC-1
reaches 52 mi, and ground above 100 / 40 / 5 µg/ft² reaches 23 / 49 / 55 mi. The deposited
lead is 1,143 lb. Emerson's daytime rows move like Zhang's. Over all 32 zone distances
(four zones, four days, both deposition schemes), ours are now 0.9–1.9× HYSPLIT's.

- **The stable evening changes the most.** The top of the mixed layer is 50–65 m up, and
  the new starting cloud puts most of the lead well above it. So about four fifths of the
  lead starts out held aloft, and about as much is still held five hours later. Peak air
  at hours 1–3 falls from 1.2–1.5× HYSPLIT's to 0.5–0.8× with Zhang's speeds, and
  from 1.1–1.3× to 0.4–0.7× with Emerson's. With the new starting cloud alone, it fell
  to 0.7–1.0× and 0.6–0.9×. With the residual-layer change alone, on the earlier cloud, it
  rose to 1.3–1.6× and 1.2–1.4×.

  The path moves about 1°. Air above PAC-1 now reaches 52 mi instead of 43 (HYSPLIT: 45
  and 39 mi). The 40 and 5 µg/ft² ground zones lengthen from 43 to 49 and 55 mi
  (HYSPLIT: 38–40 and 53–56 mi). The 100 µg/ft² zone shortens, from 24 to 23 mi with
  Zhang's speeds and from 42 to 23 mi with Emerson's (HYSPLIT: 23 and 26 mi).

  With Emerson's speeds, the most lead on the ground from 28 to 44 mi out
  was 93–101 µg/ft² before, right at that line. So a small change there moves the zone's
  end by many miles. That value is now 54–88 µg/ft².
- **The daytime days barely change**, and the residual-layer change moves them by less
  than a rounding step. The distances are within 0.1× of before, and the path is
  within 0.1°. Peak air in the first hour falls 5–8% (0.9× to 0.8× on the overcast and
  windy days, 1.2× to 1.1× on the sunny day).
- **Deposited mass** is within 2.5% of before on every day.
- **Rain on the windy day.** It rained on the windy day in our model's weather. The rain
  washed out about 390 lb of the 1,130 lb that ours deposited (Zhang). The other three
  days had no rain anywhere on our weather grid.

  HYSPLIT's inputs carry the wet-removal values that the export wrote until Dec. 8
  (`0.0 4.0E+04 5.0E-06`, NOAA's test case 043). They do not carry the User's Guide's
  `8.0E-05` for particles, which the export writes now. We did not run HYSPLIT again with
  the new value. We did not check whether NOAA's HRRR had rain over the cloud. So the
  windy day's deposited mass (2.2× HYSPLIT's) also reflects different rain washout, not
  only transport and spread.

Some lead settles out of the residual layer to below the top of the mixed layer. **Since
Dec. 8**, this lead stays at its own height until it spreads through the layer
(`--residual-return height`; MODEL.md, Residual layer; the Dec. 8 rows above). Before this
change, it mixed through the layer at once.

On the stable evening, the ground above 40 µg/ft² now reaches 39 mi instead of 49 with
either deposition scheme (HYSPLIT: 38–40 mi). The deposited lead is 1,080 lb instead
of 1,143 with Zhang's speeds (1,180 instead of 1,270 with Emerson's). Peak air (1,304
/ 373 / 242 / 123 µg/m³ with Zhang's) and the other zones move by under 2%. The daytime
days move by under 0.3%, and no ratio in the table moves by a rounding step.

**The evening result depends on the wind that moves the puffs.** A puff whose center is
above the top of the mixed layer moves as a whole with the wind there (MODEL.md, Puffs).
This includes the part of the puff under the top. The option `--transport-height lid`
takes the wind that moves a puff at a height no higher than the top of the mixed layer.
This is a test of the sensitivity, not a fix or a bound, because it also slows the part
held aloft. With this option and the Dec. 8 rule, the results change as follows:

- Peak air at hours 1–3 is 0.8 / 1.0 / 0.6× HYSPLIT's instead of 0.7 / 0.7 / 0.5× with
  Zhang's speeds (0.7 / 0.8 / 0.5× instead of 0.7 / 0.6 / 0.4× with Emerson's).
- Peak air at hour 5 is 1.4× instead of 1.3× (1.0× either way with Emerson's).
- Air above PAC-1 reaches 45 mi instead of 52.
- Ground above 5 µg/ft² reaches 45 mi instead of 55, and ground above 40 µg/ft² reaches 44
  instead of 39.
- The 100 µg/ft² zone ends at 22 mi instead of 23 (25 with Emerson's).
- Deposited lead falls by 0.8–1.1%.

The three daytime days don't move.

### CALPUFF's and HYSPLIT's verticals

Two options take the vertical from the models that we check these runs against (MODEL.md,
Puffs and Particles in the vertical). Neither changes the default or the maps.

- As CALPUFF does (Scire et al. 2000, sec. 2.2.4), `--transport-height depth` moves each
  puff with the wind averaged over the heights that its lead fills. `--puff-split calpuff`
  also cuts a puff into three when the mixed layer collapses under it, so the lead left
  aloft moves with the wind up there.
- As HYSPLIT can (Draxler and Hess 1997, sec. 4.5–4.7), `--vertical particles` carries
  each puff's lead up and down as 1,000 particles, with HYSPLIT's turbulence. Each
  particle is a Gaussian puff across that moves with the wind at its own height. The air
  at the ground is then the lead in the bottom 10 m over that depth, as HYSPLIT's 0–10 m
  layer here.

HYSPLIT's runs here were 3D particles, which also spread across as particles (NOAA
ARL 2025, S622). So `--vertical particles` matches them in the vertical only. Also, its
particles settle at their own speeds, and HYSPLIT's particles settled at the deposition
speeds (see the next section). We ran all three on the same saved HRRR as the rows above,
with the Dec. 8 rule. The split never happens on these days, so the split's runs are the
same as the depth wind's. The daytime runs end at 5 p.m., and a split needs a mixing
height of at least 100 m, deeper than the stable evening's 50–65 m.

Ours ÷ HYSPLIT, same deposition speeds (Emerson's daytime rows move like Zhang's):

| Case | Run | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Peak air h1 | Peak air h2 | Peak air h3 | Peak air h5 | Lead deposited |
|---|---|---|---|---|---|---|---|---|---|---|
| Overcast | Default, Zhang | 1.56× | 1.86× | 1.35× | 0.97× | 0.79× | 1.88× | 1.12× | 0.65× | 1.15× |
| Overcast | **Depth wind**, Zhang | 1.53× | 1.86× | 1.42× | 0.95× | 0.80× | 1.92× | 1.14× | 0.67× | 1.15× |
| Overcast | **Particles**, Zhang | 1.70× | 1.96× | 1.57× | 0.98× | 0.82× | 2.12× | 1.31× | 0.94× | 1.16× |
| Sunny | Default, Zhang | 1.86× | 1.88× | 1.73× | 0.85× | 1.13× | 1.49× | 1.10× | 0.51× | 0.97× |
| Sunny | **Depth wind**, Zhang | 1.86× | 1.99× | 1.73× | 0.85× | 1.13× | 1.52× | 1.11× | 0.51× | 0.97× |
| Sunny | **Particles**, Zhang | 1.97× | 2.16× | 1.92× | 0.94× | 1.15× | 1.59× | 1.24× | 0.85× | 0.99× |
| Windy | Default, Zhang | 0.97× | 1.07× | 1.23× | 1.07× | 0.85× | 0.73× | 0.58× | 0.00× | 2.23× |
| Windy | **Depth wind**, Zhang | 1.01× | 1.07× | 1.23× | 1.06× | 0.85× | 0.76× | 0.60× | 0.00× | 2.19× |
| Windy | **Particles**, Zhang | 0.97× | 1.07× | 1.29× | 1.06× | 0.85× | 0.81× | 0.69× | 0.02× | 2.21× |
| Stable evening | Default, Zhang | 1.16× | 1.00× | 1.01× | 1.03× | 0.75× | 0.67× | 0.49× | 1.27× | 0.65× |
| Stable evening | **Depth wind**, Zhang | 1.10× | 1.04× | 0.94× | 1.04× | 0.77× | 0.83× | 0.58× | 1.57× | 0.65× |
| Stable evening | **Particles**, Zhang | 0.75× | 0.73× | 0.69× | 0.97× | 1.32× | 1.07× | 0.38× | 0.55× | 0.69× |
| Stable evening | Default, Emerson | 1.33× | 0.89× | 0.97× | 0.98× | 0.70× | 0.57× | 0.43× | 1.03× | 0.50× |
| Stable evening | **Depth wind**, Emerson | 1.28× | 0.95× | 1.00× | 0.98× | 0.72× | 0.70× | 0.53× | 1.53× | 0.50× |
| Stable evening | **Particles**, Emerson | 0.74× | 0.73× | 0.83× | 0.93× | 1.23× | 0.91× | 0.32× | 0.44× | 0.56× |

On the windy day, HYSPLIT's peak air in hour 5 is about 1 µg/m³, and ours is
under 0.02 µg/m³ with any of the three. So the summaries below leave out that column.

- **The depth wind** barely moves the daytime days. It moves no distance or peak by more
  than 6%, and it moves deposited lead by under 2%. On the stable evening, it raises peak
  air in hours 2, 3 and 5 by 1.2–1.5×. This brings hours 2–3 nearer HYSPLIT's and takes
  hour 5 further from it. It moves the zones' ends by 0.9–1.1×, and deposited lead is as
  before.
- **Particles** keep more lead near the ground in the daytime. On the overcast and sunny
  days, peak air in hours 2–3 rises by 7–18%, and peak air in hour 5 rises by 40–65%. The
  zones reach up to 18% farther, and deposited lead moves by under 1.5%.

  On the stable evening, particles change the most. Peak air at hour 1 is 1.32× HYSPLIT's
  instead of 0.75× (1.23× instead of 0.70× with Emerson's speeds). But by hours 3 and 5,
  it is 0.38× and 0.55× instead of 0.49× and 1.27× (0.32× and 0.44× with Emerson's). The
  zones shorten: air above PAC-1 reaches 34 mi (29 with Emerson's) instead of 52
  (HYSPLIT: 45 and 39 mi). The ground above 40 µg/ft² reaches 26 mi (33) instead of 39
  (HYSPLIT: 38 and 40 mi).

  With particles, lead near the ground moves with the 10 m wind and stays near the source.
  But a puff carries all of its lead at its center's speed. On the night ERA5 check of
  `validate_explosion.py`, the particles' air in the first two hours is 2.5–2.7 times the
  puffs'. When the particles move with their puff's wind instead, it is 0.9–1.0 times
  theirs (MODEL.md).
- **Overall**, there are 70 ratios (every zone, peak air in hours 1, 2, 3 and 5, and the
  deposited lead, for all four days and both deposition schemes, without the windy day's
  hour 5). Over them, the geometric mean of the factor off HYSPLIT is 1.36 by
  default, 1.36 with the depth wind and 1.40 with particles. Of these ratios, 66, 68
  and 61 are within 2×, in the same order. On these days, the depth wind is about as near
  HYSPLIT's numbers as the default, and particles are a little further from them.
- **Run time.** The depth wind and the split run about as fast as the default (3–9 s for
  each five-hour run). Particles take 2–5 minutes.

### HYSPLIT's settling in these runs

HYSPLIT's inputs here give each particle size a fixed dry deposition speed, the first
entry of its line 28. HYSPLIT then uses that speed as the size's settling speed as well:
"If a dry deposition velocity is specified as the first entry in the next line (28), then
that value is used as the particle settling velocity rather than the value computed from
the particle diameter and density" (NOAA ARL 2025, S314). So in the runs above, HYSPLIT's
lead fell at these speeds (cm/s), but ours settles at its own:

| Size | Ours | HYSPLIT, Zhang's runs | HYSPLIT, Emerson's runs |
|---|---|---|---|
| 0.3 µm | 0.004 | 0.16 (40×) | 0.11 (26×) |
| 1 µm | 0.033 | 0.10 (3.1×) | 0.26 (7.9×) |
| 3 µm | 0.27 | 0.32 (1.2×) | 0.73 (2.7×) |
| 10 µm | 2.9 | 3.7 (1.3×) | 3.9 (1.3×) |

We can't run HYSPLIT here, so `tools/hysplit_settling.py` uses this model's particles
(`--vertical particles`) in place of HYSPLIT's. It runs each case twice, with this model's
dry deposition in both runs. In the first run, each size settles at its own speed. In the
second, each size settles at the speed that HYSPLIT's input gave it. The table gives the
second run's numbers over the first's:

| Case | Peak air h1 | Peak air h2 | Peak air h3 | Peak air h5 | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Lead deposited |
|---|---|---|---|---|---|---|---|---|---|
| Overcast, Zhang | 1.04 | 1.04 | 1.00 | 1.05 | 1.00 | 1.05 | 1.00 | 1.01 | 1.02 |
| Overcast, Emerson | 1.01 | 1.00 | 1.02 | 1.10 | 0.97 | 1.00 | 0.99 | 1.01 | 1.03 |
| Sunny, Zhang | 1.03 | 1.05 | 1.05 | 1.05 | 0.98 | 0.95 | 1.00 | 1.01 | 1.02 |
| Sunny, Emerson | 1.02 | 1.06 | 1.03 | 1.26 | 1.00 | 0.96 | 1.00 | 1.01 | 1.03 |
| Windy, Zhang | 1.03 | 1.05 | 1.02 | 0.87 | 1.00 | 1.03 | 1.00 | 1.00 | 1.02 |
| Windy, Emerson | 1.03 | 1.01 | 1.08 | 1.09 | 1.00 | 1.00 | 1.06 | 1.00 | 1.03 |
| Stable evening, Zhang | 1.07 | 1.20 | 1.29 | 1.50 | 1.05 | 0.92 | 1.07 | 1.01 | 1.04 |
| Stable evening, Emerson | 1.15 | 1.50 | 1.73 | 2.18 | 1.40 | 1.09 | 1.15 | 1.06 | 1.22 |

- **By day it hardly matters.** Zones and deposited lead move by at most 6%, and peak air
  in hours 1–3 by at most 8%. Only peak air in hour 5, low by then, moves more: up
  to 1.26× on the sunny day with Emerson's speeds. The windy day's hour 5 is
  under 0.02 µg/m³.
- **In the stable evening it does.** Lead that falls faster gathers in the bottom 10 m of
  a shallow, weakly mixed layer. Peak air in hours 2, 3 and 5 is 1.20, 1.29 and 1.50× with
  Zhang's speeds. With Emerson's, whose 1 and 3 µm speeds are further from the settling,
  it is 1.50, 1.73 and 2.18×. With Emerson's speeds, air above PAC-1 reaches 41 mi instead
  of 29, and the deposited lead increases by 22%.
- **Particles against HYSPLIT, settling alike.** In the second runs, this model's
  particles settle as HYSPLIT's did, so their ratios to HYSPLIT compare the two with the
  settling taken out. On the stable evening, peak air in hours 1, 2, 3 and 5 is then 1.41
  / 1.29 / 0.49 / 0.83× HYSPLIT's with Zhang's speeds (1.32 / 1.07 / 0.38 / 0.55× above).
  With Emerson's, it is 1.41 / 1.36 / 0.55 / 0.95× (1.23 / 0.91 / 0.32 / 0.44×). Air above
  PAC-1 reaches 0.79× and 1.04× as far (0.75× and 0.74×). Over the 70 ratios of the
  summary above, the geometric mean of the factor off HYSPLIT is 1.35, and 62 are
  within 2× (1.40 and 61 above).
- **What it means for the other rows.** If HYSPLIT's own particles respond to the faster
  settling as ours do, its stable-evening peak air is that much higher than with its own
  settling. Every model's evening peak-air ratios above then read low by the same factors.
  By default with Zhang's speeds, 0.67 / 0.49 / 1.27× in hours 2, 3 and 5 then becomes
  about 0.8 / 0.6 / 1.9×.

  That is an estimate. These are this model's particles, which follow HYSPLIT in the
  vertical only, and the puffs of the default can respond differently. HYSPLIT's
  resistance mode (next section) works out the settling itself. Against that mode, our
  ratios in hours 2, 3 and 5 are 0.74 / 0.51 / 1.56×. They move the same way as the
  estimate, but less. That mode also changes the deposition scheme, so it does not
  measure the settling alone.

### HYSPLIT with its own settling and deposition

On Dec. 9, 2026, HYSPLIT ran the four days again, with the same inputs and weather, in a
second mode. [`run_backtest.sh`](validation/hysplit-backtest/run_backtest.sh) sets each
size's line 28 to `0.0 1.0 0.0 0.0 0.0`. HYSPLIT then works out each size's settling speed
from its diameter, density and shape. It deposits the lead by its resistance scheme for
particles (NOAA ARL 2025, S314). The rows above stay as they are. In them, both models
deposit at the same speeds.

The script also ran the published inputs again. Their numbers are within 6% of the HYSPLIT
rows above. The only exception is the windy day's peak air in hour 5 (0.70 and
0.88 µg/m³, against about 1). `tests/test_four_day_hysplit.py` checks this. The numbers of these 12 runs are in
[`hysplit_scores.json`](validation/hysplit-backtest/hysplit_scores.json).

HYSPLIT in resistance mode ÷ HYSPLIT with the speeds of the rows above (both from the same
script):

| Case | Peak air h1 | Peak air h2 | Peak air h3 | Peak air h5 | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Lead deposited |
|---|---|---|---|---|---|---|---|---|---|
| Overcast, Zhang | 0.95 | 0.74 | 0.73 | 0.56 | 0.87 | 4.36 | 3.38 | 1.02 | 4.49 |
| Overcast, Emerson | 0.94 | 0.79 | 0.74 | 0.72 | 0.95 | 3.23 | 2.98 | 1.00 | 3.43 |
| Sunny, Zhang | 0.93 | 0.68 | 0.62 | 0.56 | 0.86 | 4.44 | 4.27 | 0.97 | 3.80 |
| Sunny, Emerson | 0.93 | 0.71 | 0.57 | 0.57 | 0.80 | 3.81 | 2.80 | 0.93 | 2.90 |
| Windy, Zhang | 0.91 | 0.61 | 0.57 | 0.36 | 0.91 | 3.19 | 4.62 | 1.02 | 5.26 |
| Windy, Emerson | 0.90 | 0.59 | 0.57 | 0.29 | 0.85 | 2.80 | 3.66 | 1.01 | 4.02 |
| Stable evening, Zhang | 0.95 | 0.91 | 0.95 | 0.82 | 0.86 | 0.95 | 1.18 | 0.98 | 0.84 |
| Stable evening, Emerson | 0.89 | 0.81 | 0.87 | 0.75 | 1.00 | 0.87 | 1.12 | 0.92 | 0.59 |

- **By day, HYSPLIT's own scheme takes out much more lead.** It deposits 2,500–2,700 lb,
  37–39% of the 6,900 lb of lead. That is 3.8–5.3 times the lead that it deposits with
  Zhang's speeds, and 2.9–4.0 times that with Emerson's. The ground above 100 and
  40 µg/ft² reaches 2.8–4.6 times as far, and the 5 µg/ft² zone moves by at most 7%. Peak
  air in hours 2–3 is 0.57–0.79 times as high, and air above PAC-1 reaches 0.80–0.95
  times as far.
- **On the stable evening, it changes less.** It deposits 1,380 lb, 0.84 times the lead
  with Zhang's speeds and 0.59 times that with Emerson's. Peak air is 0.75–0.95 times as
  high, and the zones reach 0.86–1.18 times as far.

Ours ÷ HYSPLIT in resistance mode, with the turbulence spread (the site's maps):

| Case | Run | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Peak air h1 | Peak air h2 | Peak air h3 | Peak air h5 | Lead deposited |
|---|---|---|---|---|---|---|---|---|---|---|
| Overcast | Zhang | 1.86× | 0.43× | 0.41× | 0.95× | 0.84× | 2.48× | 1.52× | 1.18× | 0.25× |
| Overcast | Emerson | 1.82× | 0.48× | 0.52× | 0.98× | 0.84× | 2.45× | 1.50× | 1.14× | 0.34× |
| Sunny | Zhang | 2.17× | 0.43× | 0.40× | 0.88× | 1.22× | 2.16× | 1.84× | 0.94× | 0.26× |
| Sunny | Emerson | 2.12× | 0.50× | 0.49× | 1.00× | 1.22× | 2.13× | 1.80× | 0.91× | 0.34× |
| Windy | Zhang | 1.07× | 0.35× | 0.26× | 1.05× | 0.93× | 1.23× | 1.09× | 0.00× | 0.42× |
| Windy | Emerson | 1.07× | 0.38× | 0.30× | 1.05× | 0.93× | 1.21× | 1.06× | 0.00× | 0.51× |
| Stable evening | Zhang | 1.33× | 1.04× | 0.87× | 1.06× | 0.78× | 0.74× | 0.51× | 1.56× | 0.78× |
| Stable evening | Emerson | 1.33× | 1.04× | 0.88× | 1.06× | 0.78× | 0.71× | 0.49× | 1.37× | 0.85× |

Lead deposited after 5 hours (lb), ours with the turbulence spread and each deposition
scheme, and HYSPLIT in resistance mode:

| Case | Zhang | Emerson | ISC3 | CALPUFF | AERMOD | HYSPLIT, resistance mode |
|---|---|---|---|---|---|---|
| Overcast | 683 | 899 | 901 | 786 | 1,103 | 2,678 |
| Sunny | 660 | 867 | 967 | 814 | 1,134 | 2,525 |
| Windy | 1,130 | 1,372 | 1,666 | 1,457 | 1,733 | 2,708 |
| Stable evening | 1,080 | 1,180 | 993 | 947 | 965 | 1,380 |

The typical factor off HYSPLIT (the geometric mean), and the ratios within 2×. The ratios
are for every zone, peak air in hours 1, 2, 3 and 5, and the deposited lead. They cover
all four days, without the windy day's hour 5. A ratio counts as within 2× if it shows as
0.50× to 2.00× in the tables.

| Our runs | HYSPLIT, same speeds | HYSPLIT, resistance mode |
|---|---|---|
| Turbulence spread, Zhang and Emerson | 1.36; 66 of 70 | 1.59; 48 of 70 |
| Turbulence spread, ISC3 | 1.40; 33 of 35 | 1.51; 29 of 35 |
| Turbulence spread, CALPUFF | 1.41; 31 of 35 | 1.56; 26 of 35 |
| Turbulence spread, AERMOD | 1.46; 32 of 35 | 1.46; 29 of 35 |
| Briggs curves, Zhang and Emerson | 1.91; 41 of 70 | 2.00; 40 of 70 |

- **None of our schemes deposits as much.** By day, our five schemes deposit 660–1,733 lb,
  0.25–0.64 times as much as HYSPLIT's resistance mode. AERMOD's scheme comes nearest on
  every day, at 0.41–0.64 times. ISC3's gives 0.34–0.62 times. CALPUFF's gives 0.29–0.54
  times, less than Emerson's on the overcast and sunny days. Thus our ground zones above
  100 and 40 µg/ft² reach 0.26–0.73 times as far as its zones.
- **Our daytime air is higher.** With the turbulence spread and any of the five schemes,
  our peak air in hours 2–3 is 0.99–2.48 times HYSPLIT's in resistance mode. Air above
  PAC-1 reaches 1.07–2.17 times as far.
- **The stable evening moves little.** With Zhang's speeds, our peak air in hours 1, 2, 3
  and 5 is 0.78 / 0.74 / 0.51 / 1.56 times HYSPLIT's in resistance mode. With the same
  speeds, it is 0.75 / 0.67 / 0.49 / 1.27 times.
- **What these runs don't show.** They don't show which deposition is nearer the truth,
  because no measurement of this lead exists. Later studies found that Zhang's scheme
  already overestimates the deposition of fine particles (MODEL.md, Limitations).
  HYSPLIT's resistance mode deposits more than any of our five schemes. The runs with
  the regulatory schemes' speeds (next section) show that the choice of scheme does not
  explain it.
- **The site's HYSPLIT view keeps the fixed speeds.** The archived-weather run of that view
  also has a copy in resistance mode
  ([`hysplit-archived/`](scenarios/iowa-aap-lead-azide/hysplit-archived/README.md)). Its
  peak hourly air is 0.95 times as high, and it deposits 4.4 times as much lead in
  8 hours. In the view's run, both models deposit at the same speeds. Thus a switch
  between them compares transport and spread.

`tools/four_day_hysplit.py OUT_DIR --deposition zhang,emerson,isc3,calpuff,aermod` makes
these runs and prints these tables.

### HYSPLIT with the regulatory schemes' speeds

On Dec. 9, 2026, HYSPLIT also ran the four days with the fixed speeds of three regulatory
schemes: ISC3, CALPUFF and AERMOD (12 runs,
[`run_backtest.sh`](validation/hysplit-backtest/run_backtest.sh)). Each input is a copy of
the day's Zhang input, and only the four deposition lines are different. The speeds are
the ones that our model reports for each scheme at its 5 m/s reference wind in neutral
air. As in the other runs with fixed speeds, HYSPLIT's particles also settle at these
speeds. The numbers of all 24 runs are in
[`hysplit_scores.json`](validation/hysplit-backtest/hysplit_scores.json).

Fixed speed of each size in HYSPLIT's inputs (cm/s):

| Scheme | 0.3 µm | 1 µm | 3 µm | 10 µm |
|---|---|---|---|---|
| Zhang | 0.16 | 0.10 | 0.32 | 3.66 |
| Emerson | 0.11 | 0.26 | 0.73 | 3.91 |
| ISC3 | 0.027 | 0.048 | 0.93 | 5.51 |
| CALPUFF | 0.017 | 0.038 | 0.83 | 4.61 |
| AERMOD | 0.016 | 0.038 | 0.75 | 5.47 |

For the 0.3 and 1 µm lead, the regulatory speeds are 2–10 times lower than Zhang's and
Emerson's. Thus in these runs, HYSPLIT's smallest particles settle nearer the speeds of
our model (0.004 and 0.033 cm/s).

HYSPLIT's lead deposited after 5 hours (lb), with each scheme's fixed speeds and in
resistance mode. The Zhang and Emerson columns are the script's reruns of the published
inputs.

| Case | Zhang | Emerson | ISC3 | CALPUFF | AERMOD | Resistance mode |
|---|---|---|---|---|---|---|
| Overcast | 597 | 780 | 778 | 695 | 721 | 2,678 |
| Sunny | 664 | 869 | 858 | 771 | 795 | 2,525 |
| Windy | 515 | 673 | 686 | 608 | 637 | 2,708 |
| Stable evening | 1,642 | 2,347 | 1,822 | 1,712 | 1,643 | 1,380 |

Ours ÷ HYSPLIT with the same regulatory speeds, with the turbulence spread (the site's
maps):

| Case | Run | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Ground ≥5 | Peak air h1 | Peak air h2 | Peak air h3 | Peak air h5 | Lead deposited |
|---|---|---|---|---|---|---|---|---|---|---|
| Overcast | ISC3 | 1.59× | 1.52× | 1.50× | 0.90× | 0.78× | 1.92× | 1.19× | 0.73× | 1.16× |
| Overcast | CALPUFF | 1.62× | 1.68× | 1.52× | 0.83× | 0.79× | 2.02× | 1.09× | 0.76× | 1.13× |
| Overcast | AERMOD | 1.62× | 1.89× | 1.89× | 0.88× | 0.78× | 1.93× | 1.06× | 0.70× | 1.53× |
| Sunny | ISC3 | 1.67× | 2.08× | 1.48× | 0.75× | 1.12× | 1.49× | 1.20× | 0.54× | 1.13× |
| Sunny | CALPUFF | 1.67× | 2.40× | 1.45× | 0.72× | 1.13× | 1.59× | 1.21× | 0.48× | 1.06× |
| Sunny | AERMOD | 1.67× | 2.63× | 1.76× | 0.78× | 1.12× | 1.54× | 1.15× | 0.46× | 1.43× |
| Windy | ISC3 | 0.91× | 1.36× | 1.54× | 1.07× | 0.83× | 0.73× | 0.60× | 0.00× | 2.43× |
| Windy | CALPUFF | 0.94× | 1.31× | 1.47× | 1.07× | 0.84× | 0.76× | 0.61× | 0.00× | 2.40× |
| Windy | AERMOD | 0.91× | 1.47× | 1.62× | 1.07× | 0.84× | 0.73× | 0.60× | 0.00× | 2.72× |
| Stable evening | ISC3 | 1.32× | 0.95× | 0.96× | 1.02× | 0.75× | 0.71× | 0.50× | 1.42× | 0.54× |
| Stable evening | CALPUFF | 1.33× | 0.97× | 0.95× | 1.01× | 0.75× | 0.71× | 0.52× | 1.57× | 0.55× |
| Stable evening | AERMOD | 1.33× | 0.98× | 1.10× | 1.02× | 0.76× | 0.75× | 0.52× | 1.54× | 0.59× |

- **The regulatory schemes match HYSPLIT about as well as Zhang's and Emerson's.** With
  the same speeds, our typical factor off HYSPLIT is 1.40–1.46, and 31–33 of 35 ratios
  are within 2×. With Zhang's and Emerson's speeds, the factor is 1.36. Thus the
  transport and spread agree with each of the five schemes.
- **Most ratios outside 2× are on the ground.** On the windy day, ours deposits 2.4–2.7
  times as much lead (2.2 and 2.1 times with Zhang's and Emerson's speeds). Rain in our
  model's weather washes out part of it
  ([`validation/hysplit-backtest/`](validation/hysplit-backtest/README.md)). On the sunny
  day, our ground above 100 µg/ft² reaches 2.1–2.6 times as far. The other ratios
  outside 2× are the sunny day's peak air in hour 5 with CALPUFF and AERMOD (0.48 and
  0.46 times) and the overcast day's in hour 2 with CALPUFF (2.02 times).
- **In HYSPLIT, the five schemes' speeds give similar deposition.** By day, HYSPLIT
  deposits 515–869 lb with the speeds of any of the five schemes. On each day, the largest
  amount is at most 1.33 times the smallest. In resistance mode, it deposits 2.9–5.3
  times as much. Thus the larger deposition of resistance mode does not
  come from the choice among these schemes at a 5 m/s wind. These runs don't show its
  cause.

With the Briggs curves and the same speeds, the factor is 1.91–1.97 for the three
regulatory schemes, and 1.91 for Zhang's and Emerson's. The same command prints all of
these ratios.

## Sensitivity

Each effect below comes from Check 1, from Check 2's first comparison, or from earlier
prototype runs, as each row says. The first comparison is the
[table](#ours--hysplit-same-deposition-speeds) made with the Nov. 24 code, before the
Nov. 25 weather fixes. The resistance-mode row is from the Dec. 9 runs with the current
model. We did not rerun the other rows after the Nov. 25 or Dec. 7 changes.

| Setting | Effect |
|---|---|
| Averaging basis 60 min instead of 10 | Cloud 1.4× wider: distances fall about 30%; Sagebrush 1.13×, Prairie Grass 1.07× (Check 1); windy-day distances 0.7–0.9× HYSPLIT (first comparison) |
| σv minimum 0.5 m/s instead of 0.2 | No change in daytime (σv is 0.9–1.2 m/s); stable evening peak air at hour 3 falls from 0.8× to 0.2× HYSPLIT (first comparison) |
| Real 2 m temperature vs a fixed 280 K | No ratio changed by more than 0.2 on the four days (earlier prototype runs) |
| Heffter's fixed 0.5 m/s growth instead of growth at σv′ | Daytime similar; stable evening peak air 0.1× HYSPLIT (earlier prototype runs, [`validation/hysplit-backtest/`](validation/hysplit-backtest/README.md)) |
| Deposition Zhang vs Emerson | Ground zones up to ~50% farther with Emerson; no change in the comparison (first comparison) |
| HYSPLIT's own settling and deposition (resistance mode) | By day, HYSPLIT deposits 2.9–5.3× as much lead, and its ground zones above 40 and 100 µg/ft² reach 2.8–4.6× as far; its peak air in hours 2–3 is 0.57–0.79×. Stable evening: every number 0.59–1.18× ([Dec. 9 runs](#hysplit-with-its-own-settling-and-deposition), current model) |
| Albedo, Bowen ratio | Not tested |

## Effect on Wednesday's maps

These runs use the site's settings and its saved forecast (pulled Nov. 24, 05:25 UTC), and
replay them exactly as the site build does. The runs are for Wednesday, Nov. 25, and use
four weather models with the deposition spread over 8 hours. Only the spread method
differs (turbulence with a fixed 2 °C, Wednesday noon's forecast at the plant). Area
figures are on the 8-hour map, and distances are to the farthest point from the plant. The
turbulence rows are what the site build made from this forecast on Nov. 24, and the Briggs
rows are what it made before then. Later changes to the model moved these numbers. For
example, today's build puts ground above 100 µg/ft² at 10.3 mi, not 7.3 mi.

All four release cases at noon (farthest distance, area):

| Case | Method | Ground ≥100 | Ground ≥40 | Ground ≥5 | Air ≥ PAC-1 | Air ≥1.5 µg/m³ | Air ≥0.15 µg/m³ | Peak hourly air |
|---|---|---|---|---|---|---|---|---|
| EPA permit (100%) | Briggs (until Nov. 24) | 12 mi, 14 sq mi | 20 mi, 30 sq mi | 127 mi, 483 sq mi | 19 mi, 27 sq mi | 134 mi, 973 sq mi | 137 mi, 1,510 sq mi | 915 µg/m³ |
| EPA permit (100%) | Turbulence | 7.3 mi, 6 sq mi | 13 mi, 16 sq mi | 53 mi, 323 sq mi | 10 mi, 12 sq mi | 128 mi, 1,267 sq mi | 145 mi, 3,777 sq mi | 624 µg/m³ |
| High (55%) | Briggs (until Nov. 24) | 9.1 mi, 9 sq mi | 14 mi, 18 sq mi | 68 mi, 208 sq mi | 13 mi, 15 sq mi | 133 mi, 795 sq mi | 137 mi, 1,392 sq mi | 504 µg/m³ |
| High (55%) | Turbulence | 5.3 mi, 4 sq mi | 9.0 mi, 9 sq mi | 35 mi, 128 sq mi | 7.9 mi, 7 sq mi | 60 mi, 411 sq mi | 142 mi, 3,229 sq mi | 344 µg/m³ |
| Middle (20%) | Briggs (until Nov. 24) | 5.1 mi, 3 sq mi | 8.6 mi, 8 sq mi | 30 mi, 54 sq mi | 8.1 mi, 6 sq mi | 83 mi, 246 sq mi | 135 mi, 1,168 sq mi | 183 µg/m³ |
| Middle (20%) | Turbulence | 1.9 mi, 1 sq mi | 5.3 mi, 4 sq mi | 17 mi, 30 sq mi | 3.9 mi, 2 sq mi | 32 mi, 100 sq mi | 136 mi, 2,271 sq mi | 125 µg/m³ |
| Low (7%) | Briggs (until Nov. 24) | 0.6 mi, 0 sq mi | 4.6 mi, 2 sq mi | 14 mi, 18 sq mi | 2.8 mi, 1 sq mi | 28 mi, 46 sq mi | 133 mi, 875 sq mi | 64 µg/m³ |
| Low (7%) | Turbulence | 0.0 mi, 0 sq mi | 1.9 mi, 1 sq mi | 9.0 mi, 9 sq mi | 1.3 mi, 0 sq mi | 14 mi, 20 sq mi | 77 mi, 598 sq mi | 44 µg/m³ |

Towns from the site's list inside each zone, EPA permit case, noon:

| Zone | Briggs (until Nov. 24) | Turbulence |
|---|---|---|
| Ground ≥100 µg/ft² | Middletown | Middletown |
| Ground ≥40 µg/ft² | Middletown, West Point | Middletown, West Point |
| Ground ≥5 µg/ft² | Middletown, West Point, Donnellson | Middletown, West Point, Donnellson |
| Air ≥ PAC-1 | Middletown, West Point | Middletown |
| Air ≥1.5 µg/m³ | Middletown, West Point, Donnellson | Middletown, West Point, Donnellson, Kahoka |
| Air ≥0.15 µg/m³ | Middletown, West Point, Donnellson | Middletown, West Point, Donnellson, Kahoka |

EPA permit case at each blast time the site offers (farthest distance):

| Blast | Method | Ground ≥100 | Ground ≥40 | Ground ≥5 | Air ≥ PAC-1 |
|---|---|---|---|---|---|
| 09:00 | Briggs | 17 mi | 20 mi | 106 mi | 21 mi |
| 09:00 | Turbulence | 13 mi | 20 mi | 58 mi | 19 mi |
| 10:00 | Briggs | 8.1 mi | 12 mi | 113 mi | 12 mi |
| 10:00 | Turbulence | 8.6 mi | 15 mi | 57 mi | 13 mi |
| 11:00 | Briggs | 3.4 mi | 17 mi | 125 mi | 7.1 mi |
| 11:00 | Turbulence | 7.6 mi | 13 mi | 54 mi | 11 mi |
| 12:00 | Briggs | 12 mi | 20 mi | 127 mi | 19 mi |
| 12:00 | Turbulence | 7.3 mi | 13 mi | 53 mi | 10 mi |
| 13:00 | Briggs | 8.2 mi | 18 mi | 125 mi | 16 mi |
| 13:00 | Turbulence | 7.8 mi | 12 mi | 51 mi | 11 mi |

![Wednesday noon, EPA permit case: Briggs and turbulence, ground and air](docs/turbulence/wednesday_permit_noon.png)

Map pages, deposition view at the end of the run, EPA permit case, noon (left: Briggs as
published until Nov. 24; right: turbulence, published since):

<p>
<img src="docs/turbulence/screenshot_permit_noon_briggs.png" width="49%" alt="Map page, Briggs, deposition after 8 hours">
<img src="docs/turbulence/screenshot_permit_noon_turbulence.png" width="49%" alt="Map page, turbulence, deposition after 8 hours">
</p>

What changes:

- **The high levels mostly pull in.** For the EPA permit case at noon, air above DOE PAC-1
  ends at 10 miles instead of 19. Ground above 100 µg/ft² ends at 7 instead of 12. They
  also pull in at 9 a.m. and 1 p.m., by smaller margins. At 10 and 11 a.m., the two are
  similar, and the turbulence map's high zones reach farther (ground ≥100 µg/ft²
  at 11 a.m.: 7.6 miles against 3.4). The long, narrow streak of ground deposition to the
  southwest shortens at every hour: the 5 µg/ft² zone ends at 51–58 miles instead
  of 106–127.
- **The lowest air level covers more area in the larger cases.** For the EPA permit case
  at noon, the area above 0.15 µg/m³ is about 2.5× as large, and Kahoka joins the towns
  inside it. The area is 2.3× as large for the high case and 1.9× for the middle case.
  When the same lead spreads wider, more places are above the low levels, and fewer stay
  above the high ones. In the low (7%) case, the lead runs out sooner, and that area
  shrinks (598 against 875 sq mi).
- **Next to the plant the two methods differ in either direction.** Middletown is about
  half a mile from the plant, so a few degrees of wind decide what it gets. In the EPA
  permit case, the lead on the ground there is 798 (Briggs) vs 1,076 µg/ft² (turbulence)
  at 11 a.m. At noon, it is 252 vs 806, and at 1 p.m., it is 938 vs 40. Both methods put
  Middletown inside the highest zones at noon.
- **Peak air is lower** (624 vs 915 µg/m³ at noon) because the cloud is wider from the
  start.

## Stable nights and meander

Project Sagebrush Phase 2 (2016) ran night tests in very stable air with winds about 1 m/s
(NOAA report; Finn et al. manuscript). Plumes "often subtended 100–150 degrees of arc",
"much larger than that suggested by the measured σθ" and "comparable to daytime". But the
plumes consisted of narrow filaments: night concentrations peaked one to two orders of
magnitude above daytime ones. The tracer stayed in one place for more than 10 minutes and
then shifted tens to over 100 degrees within 10 minutes. Large shifts were "largely
restricted to near surface wind speeds less than 1.5 m s-1". NOAA concluded that
concentration "is best represented by a probability distribution, and one with fat tails."

Neither method represents this. With its 0.2 m/s minimum, the turbulence method gives a
narrow, concentrated filament (like the observed peaks). A 0.5 m/s minimum gives the wide
sweep (like the observed arcs). The right representation is a narrow cloud plus a
direction-uncertainty view that widens in calm, stable air.

The site's view is ±5° in all conditions, far narrower than the 50–150° measured. **The
site does not have such a view yet.** Wednesday's forecast has winds around 3 m/s into the
evening, above the 1.5 m/s threshold.

## Limits

- There are four HYSPLIT cases, one site and one release. HYSPLIT is a reference model,
  not the truth, and its particle results get noisy far downwind and in thin layers.
- The tracer experiments measured continuous plumes over flat ground within 3.2 km. The
  map is an instantaneous puff over 8 hours and 100 miles. A single puff starts narrower
  than a plume, so the model can still underestimate near-site peaks.
- HYSPLIT used fixed deposition speeds (our values at a 5 m/s reference wind), but ours
  vary with the wind each hour. HYSPLIT also took these speeds as its settling speeds, so
  its smaller particles fell faster than ours (see HYSPLIT's settling in these runs). Its
  runs were 3D particles, and `--vertical particles` follows them in the vertical only.
- With its own settling and deposition, HYSPLIT deposits 2.9–5.3 times as much lead by
  day. No measurement shows which deposition is nearer the truth (see HYSPLIT with its
  own settling and deposition).
- The albedo and the Bowen ratio are assumed values, not measured values. The heat flux is
  an estimate, not a forecast value.
- Only Prairie Grass checks σz, for a release at 0.46 m within 800 m, and only through the
  air at 1.5 m. This check does not use its one direct measure of vertical spread: a set
  of towers 100 m from the source, up to 17.5 m (Finn et al. 2016). Nothing here checks σz
  for a cloud that starts aloft, or the lid and the residual layer (issue #137 proposes
  long-range tracer releases for that).
- We read the Sagebrush σy from a figure's vector data (better than about 1%). We could
  not tell IOP 3's bags 9 and 10 apart, so they use their mean weather.
- Neither method includes terrain, buildings, or the Mississippi valley's effect on
  low-level winds.

## Reproducing the numbers

```bash
python3 tools/tracer_sigma_y.py                 # Check 1 tables (offline, a few seconds)
python3 tools/tracer_sigma_z.py                 # Check 1 vertical-spread tables (offline)
pytest tests/test_turbulence.py                 # formulas, growth, tracer acceptance bands
```

For HYSPLIT's side, Check 2 needs HYSPLIT and NOAA's archived HRRR files. The inputs, file
names and steps are in
[`validation/hysplit-backtest/`](validation/hysplit-backtest/README.md). Our model's side
runs offline, on the Open-Meteo HRRR saved on Dec. 7, 2026 in
[`validation/hysplit-backtest/weather/`](validation/hysplit-backtest/weather/README.md).
Open-Meteo serves HRRR for recent days only, so it is possible that these days are no
longer available for download. For the [Dec. 7 rerun](#rerun-after-the-dec-7-changes) and
the four-day figure:

```bash
python3 tools/four_day_hysplit.py OUT_DIR       # the sixteen runs, offline, and ours ÷ HYSPLIT
python3 tools/four_day_hysplit.py OUT_DIR --score-only --figure docs/turbulence/four_day_ratios.png
python3 tools/four_day_hysplit.py OUT_DIR --deposition zhang,emerson,isc3,calpuff,aermod  # 40 runs
python3 tools/hysplit_settling.py OUT_DIR       # HYSPLIT's settling: 16 particle runs, ~30 min
```

For HYSPLIT's side, with HYSPLIT installed (`HYSPLIT_DIR`):

```bash
validation/hysplit-backtest/run_backtest.sh WORK   # 12 HYSPLIT runs, scored: WORK/hysplit_scores.json
```

The script downloads NOAA ARL's HRRR files. It runs the published inputs, and also the
same inputs with settling worked out from the particles and HYSPLIT's resistance scheme.
Then it scores all the runs on this model's maps. Its output from the Dec. 9 runs is
[`validation/hysplit-backtest/hysplit_scores.json`](validation/hysplit-backtest/hysplit_scores.json),
which `tools/four_day_hysplit.py` reads.

To make one run by hand:

```bash
PUFF_MET_CACHE_ONLY=1 python3 puff_dispersal.py --lat 40.825518 --lon -91.266502 \
    --time 2026-11-23T12:00-06:00 \
    --material lead-azide --explosive-mass 9700lb --specific-energy 1.64 --shots 2 \
    --confinement earth-covered --land-use crops --hours 5 --dt 60 --grid 360 \
    --release-case permit-100 --weather-model ncep_hrrr_conus --extent-km 120 \
    --spread turbulence --as-of 2026-11-25T18:00:00+00:00 \
    --met-cache validation/hysplit-backtest/weather/overcast.json -o overcast-turbulence.html
```

For the other cases, use `--time 2026-11-19T12:00-06:00` with `sunny.json`,
`2026-11-22T12:00-06:00` with `windy.json`, and `2026-11-19T18:00-06:00` with
`evening.json`. For the variants, add `--deposition emerson`, `--spread-averaging 60` or
`--sigma-v-min 0.5`. For CALPUFF's and HYSPLIT's verticals, add
`--transport-height depth --puff-split calpuff` or `--vertical particles`.

`--as-of` asks for the weather as the model did on Nov. 25, which is what the files hold.
`PUFF_MET_CACHE_ONLY=1` turns downloads off. `--spread briggs` with Zhang's or Emerson's
deposition asks for the same variables except `temperature_2m`, so its requests, the files'
keys, differ. So `tools/four_day_hysplit.py` writes a copy of each file without that
variable to `OUT_DIR/weather-briggs/` for these runs. The regulatory schemes use
`temperature_2m`, so their Briggs runs read the files as they are. The tables before the Dec. 7 rerun used
weather downloaded on Nov. 24 and 25, before we saved these files.

For Wednesday's maps, use the site build's arguments (`make_map_picker.py`, `MODEL_ARGS`,
which include `--spread turbulence`). Add `--air-temperature-c 2` for this forecast and
`--as-of` with its pull time. For the Briggs rows, use `--spread briggs` instead.

## References

- Barad, M. L., Ed., 1958: *Project Prairie Grass, a field program in diffusion.* Geophys.
  Res. Pap. 59, AFCRC-TR-58-235, Air Force Cambridge Research Center. Data as distributed
  by J. S. Irwin, https://harmo.org/jsirwin/Tracer_Data.html.
- Briggs, G. A., 1973: Diffusion estimation for small emissions. ATDL Contribution File
  No. 79, NOAA.
- Draxler, R. R., 1976: Determination of atmospheric diffusion parameters. *Atmos.
  Environ.*, **10**, 99–105. (Functions as given by Scire et al. 2000.)
- Draxler, R. R., and G. D. Hess, 1997: Description of the HYSPLIT_4 modeling system.
  NOAA Tech. Memo. ERL ARL-224, revised September 2014,
  https://repository.library.noaa.gov/view/noaa/31133.
- EPA, 2026: AERMOD model formulation. EPA-454/B-26-003,
  https://gaftp.epa.gov/aqmg/SCRAM/models/preferred/aermod/aermod_mfd.pdf.
- Finn, D., K. L. Clawson, and Coauthors, 2015: Project Sagebrush Phase 1. NOAA Tech. Memo.
  OAR ARL-268, doi:10.7289/V5VX0DHV, https://repository.library.noaa.gov/view/noaa/11188.
- Finn, D., K. L. Clawson, R. M. Eckman, H. Liu, E. S. Russell, Z. Gao, and S. Brooks, 2016:
  Project Sagebrush: Revisiting the value of the horizontal plume spread parameter σy.
  *J. Appl. Meteor. Climatol.*, **55**, 1305–1322, doi:10.1175/JAMC-D-15-0283.1.
- Finn, D., R. M. Eckman, Z. Gao, and H. Liu: Mechanisms for wind direction changes in the
  very stable boundary layer. Manuscript, https://repository.library.noaa.gov/view/noaa/20853.
- Golder, D., 1972: Relations among stability parameters in the surface layer.
  *Bound.-Layer Meteor.*, **3**, 47–58. (Class table as given by Hosseini and Stockie
  2016, Table 2, who took it from Seinfeld and Pandis 1997.)
- Hanna, S. R., G. A. Briggs, and R. P. Hosker Jr., 1982: *Handbook on Atmospheric
  Diffusion.* DOE/TIC-11223, U.S. Department of Energy,
  https://www.osti.gov/biblio/5591108.
- Heffter, J. L., 1965: The variation of horizontal diffusion parameters with time for
  travel periods of one hour or longer. *J. Appl. Meteor.*, **4**, 153–156. (As given by
  Scire et al. 2000.)
- Heffter, J. L., 1980: Air Resources Laboratories atmospheric transport and dispersion
  model (ARL-ATAD). NOAA Tech. Memo. ERL ARL-81. (σy = 0.5t as given by Hanna et al. 1982,
  p. 88.)
- Holtslag, A. A. M., and A. P. van Ulden, 1983: A simple scheme for daytime estimates of
  the surface fluxes from routine weather data. *J. Climate Appl. Meteor.*, **22**,
  517–529, doi:10.1175/1520-0450(1983)022<0517:ASSFDE>2.0.CO;2.
- Hosseini, B., and J. M. Stockie, 2016: Airborne contaminant source estimation using a
  finite-volume forward solver coupled with a Bayesian inversion approach.
  arXiv:1607.03518v2, https://arxiv.org/abs/1607.03518; published in *Comput. Fluids*,
  **154**, 27–43 (2017).
- Irwin, J. S., 1983: Estimating plume dispersion—A comparison of several sigma schemes.
  *J. Climate Appl. Meteor.*, **22**, 92–114. (Abstract only, read on OSTI,
  https://www.osti.gov/biblio/6220366.)
- NOAA ARL, 2016: Project Sagebrush Phase 2 (technical memorandum),
  https://repository.library.noaa.gov/view/noaa/15646.
- NOAA ARL, 2025: HYSPLIT User's Guide, version 5.4, last revised April 2025,
  https://www.ready.noaa.gov/hysplitusersguide/S000.htm (sections S313, S314 and S622).
- Paumier, J. O., and R. W. Brode, 1998: Comparison of CALPUFF modeling results to two
  tracer field experiments. EPA-454/R-98-009,
  https://gaftp.epa.gov/aqmg/SCRAM/models/other/calpuff/tracer.pdf.
- Sawford, B. L., 2001: Project Prairie Grass – a classic atmospheric dispersion
  experiment revisited. *Proc. 14th Australasian Fluid Mechanics Conf.*, Adelaide,
  175–178, https://people.eng.unimelb.edu.au/imarusic/proceedings/14/FM010206.PDF.
- Scire, J. S., D. G. Strimaitis, and R. J. Yamartino, 2000: *A user's guide for the
  CALPUFF dispersion model (version 5).* Earth Tech,
  https://calpuff.org/calpuff/download/CALPUFF_UsersGuide.pdf.
- Stein, A. F., and Coauthors, 2015: NOAA's HYSPLIT atmospheric transport and dispersion
  modeling system. *Bull. Amer. Meteor. Soc.*, **96**, 2059–2077.
- Turner, D. B., 1970: *Workbook of Atmospheric Dispersion Estimates.* Rev. ed., Public
  Health Service Publ. 999-AP-26.
