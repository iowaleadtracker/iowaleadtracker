# HYSPLIT back-test, November 2026

This is a comparison of this model against NOAA's HYSPLIT for the same release on four
past afternoons and evenings, with archived weather. The comparison ran on Nov. 24, 2026,
to check how far the published maps could be off and in which direction. **Nothing here
changes the site or the model.** The model variants below ran in a scratch copy only.

**The production method and the final comparison tables are in
[`TURBULENCE.md`](../../TURBULENCE.md)** (`--spread turbulence`, with a 10-minute
crosswind basis). This folder keeps the back-test's setup, its HYSPLIT inputs and the
earlier prototype variants that the production method came from. The numbers here are from
the scratch prototype.

This is an unofficial comparison. HYSPLIT is a widely used reference model, not the
truth, and its results here are not official NOAA or government material.

## Summary

- **The cloud's path matches in daytime.** On the three daytime days the airborne center
  stays within about 5° and a few miles of HYSPLIT's, hour by hour. In the stable evening
  it does not: ours heads 20–30° farther west and travels farther (53 vs 43 mi after
  5 hours). (A rerun on Nov. 25 used HRRR's 80 m wind and the 975 hPa level. In it, the
  evening path turns about 14° toward HYSPLIT's, and the cloud travels about a third less
  far. See TURBULENCE.md, "Rerun after the Nov. 25 weather fixes".)
- **The first hour matches** within about 20% (peak hourly air near the plant: ours
  815 / 849 / 586 / 1,429 µg/m³ against HYSPLIT's 0–10 m 1,000 / 801 / 636 / 1,742 on the
  overcast, sunny, windy and evening cases).
- **After the first hour, the model of Nov. 24 (Briggs curves) runs high in daytime
  neutral air** (stability class D, overcast or windy). It is about 2–5× HYSPLIT for peak
  air, for the distance where hourly air exceeds DOE PAC-1, and for the ground zones. In
  sunny, unstable air (classes B–C) it is closer, about 1–2×.
- **The main cause is crosswind spread.** After 5 hours of an overcast afternoon,
  HYSPLIT's cloud was about 3× wider than ours (crosswind standard deviation about 10 km
  against 3 km). The Briggs rural curves that the model uses were fitted to short-period
  samples and grow the cloud too slowly over hours. Our cloud also stays closer to the
  ground than HYSPLIT's well-mixed daytime layer.
- **HYSPLIT's layer averages are not the cause in daytime.** There its 0–10 m layer is
  only 1.2–2× its 10–100 m layer. In the stable evening it is 3–5×, so in stable air an
  average over a deeper layer would understate what people breathe. All comparisons here
  use HYSPLIT's 0–10 m layer.

  (A first description gave these numbers as ratios to a 0–100 m average. But HYSPLIT's
  second level, 100 m, is the layer from the level below it, 10 m, up to 100 m (NOAA ARL
  2025, S313). A 0–100 m average is a tenth of the 0–10 m layer and nine tenths of the
  10–100 m layer. Against such an average, the ratios would be about 1.2–1.8× and
  2.5–3.6×.)
- **In stable evening air (class F) the current model underpredicts peak air.** Distances
  are 1.2–1.8× HYSPLIT's, but peak hourly air at hours 2–3 is about half of HYSPLIT's.
  HYSPLIT keeps the lead in a thin, concentrated layer near the ground. This matters for
  maps that run into the evening.
- **Crosswind growth at a fixed rate overcorrects in stable air.** A Heffter-style
  crosswind growth (0.5 m/s), with or without doubled vertical growth, brought the daytime
  cases to 1.0–2.0× HYSPLIT. But it cut stable-evening peak air to a tenth of HYSPLIT's.
  When the growth applies only in classes A–D, every daytime result stays at or above
  HYSPLIT, and stable air stays as it is now.
- **A turbulence-based spread tracks HYSPLIT on all four cases** (see "Turbulence-based
  prototype"). In it, the crosswind and vertical turbulence (σv, σw) set the growth,
  instead of stability classes. The published AERMOD/CALPUFF methods estimate this
  turbulence from the weather. Distances came within 0.7–1.6× of HYSPLIT on every case
  (the stable evening too), and first-hour peaks came within about 25%. Later daytime
  peaks ran 0.4–0.7× HYSPLIT's, so it is no longer always on the cautious side.
- **Field data say stable-night plumes are narrow filaments that swing widely.** Project
  Sagebrush Phase 2 found that night plumes cover 50–150° of arc, as wide as by day. But
  these plumes are made of narrow filaments, with concentrations one to two orders of
  magnitude above daytime ones (see "Literature"). One map cannot show both. A narrow
  cloud plus a wide direction-uncertainty view at night would show both.
- **The deposition scheme moves the ground zones a lot but not the air.** Emerson et al.
  (2020) instead of Zhang et al. (2001) changed the ground zones by up to about 50%. It
  also deposited about a third more lead, but it did not change the ratios to HYSPLIT.
  HYSPLIT's own particle deposition scheme deposited about 4.5× more lead than HYSPLIT
  with our deposition speeds (Monday only). The Dec. 9 runs below give 3.8–5.3× by day
  with Zhang's speeds, and 0.84× on the stable evening.

- **Measured tracer data agree.** Against Project Sagebrush Phase 1 (169 measured σy, 200
  to 3,200 m), the current Briggs curves are about 2× too narrow (0.55×). AERMOD is 0.66×,
  and the turbulence prototype is 1.11×, with 99% within a factor of 2. Against Prairie
  Grass, the prototype is 1.45× (1.02× scaled to its 10-minute samples), AERMOD is 0.97×
  and Briggs is 0.78×.
- **For Wednesday's forecast the prototype would shrink the far zones 3–6×** (100% case:
  air above PAC-1 from 56 to 8 mi; ground ≥100 µg/ft² from 24 to 6 mi). But it would bring
  Middletown, next to the plant, into the 100 µg/ft² zone.

The work below is not yet done:

- a direction-uncertainty view sized by the turbulence and wind speed at night;
- the prototype as reviewed code with updated tests;
- more days, the blast day among them once its HRRR weather is archived;
- the real-weather validation checks.

## Method

**Release (both models).** The release is the site's EPA permit case at the plant
(40.825518, −91.266502). It is 9,700 lb of lead azide, 1.64 MJ/kg, in two charges,
earth-covered (cloud top 251 m). 100% of the lead (3,130 kg) is airborne in the `fume`
sizes (0.3, 1, 3 and 10 µm at 9,500 kg/m³). The runs cover five hours from the release.
Our model used the site's settings (`make_map_picker.py` `MODEL_ARGS`: `--land-use crops`,
`--dt 60`, `--grid 360`) with
`--release-case permit-100 --hours 5 --extent-km 120 --weather-model ncep_hrrr_conus`. It
ran at commit `f3b69b7` (the model physics are unchanged at `0e3e11d`).

**Days.** We chose the days for their different weather at the plant (HRRR, first hour):

| Case | Release (CST) | Weather | Stability class | Boundary layer |
|---|---|---|---|---|
| Overcast | Mon Nov 23, noon | NW 4–5.5 m/s, overcast | D | about 750 m |
| Sunny | Thu Nov 19, noon | SW about 5 m/s, clear | B–C | 670–950 m |
| Windy | Sun Nov 22, noon | NW 7.6–8.3 m/s, clouds clearing | D | about 900 m |
| Stable evening | Thu Nov 19, 6 p.m. | S–SE about 2 m/s, clear | F | about 50 m |

**Weather.** Our model used Open-Meteo's HRRR (`ncep_hrrr_conus`, forecast API, which
serves recent past days) on the usual 5×5 grid. HYSPLIT used NOAA ARL's archived HRRR in
ARL format (`https://www.ready.noaa.gov/data/archives/hrrr/`, files `20261123_18-23_hrrr`,
`20261119_18-23_hrrr`, `20261122_18-23_hrrr`, `20261120_00-05_hrrr`; 3.4 GB each), on its
full 3 km grid. The model saved its weather for the [Dec. 7
rerun](../../TURBULENCE.md#rerun-after-the-dec-7-changes) on Dec. 7. That weather is in
[`weather/`](weather/README.md), so those runs need no download
(`python3 tools/four_day_hysplit.py OUT_DIR`). The prototype runs in this README used
weather downloaded on Nov. 24.

**HYSPLIT.** The runs used version 5.4.2, the public (unregistered) Ubuntu 20.04 build,
with `hycs_std`, 3D particles and 200,000 particles (`inputs/SETUP.CFG`).
`puff_dispersal.py --hysplit` wrote the inputs (`inputs/*.CONTROL`), and then we changed
them by hand:

- the weather file name and directory (the export writes a GDAS1 name);
- output levels `0 10 100`, so HYSPLIT reports deposition (level 0) and air in the 0–10 m
  and 10–100 m layers (each level is the layer from the one below it; NOAA ARL 2025,
  S313);
- a fixed dry deposition velocity per particle size, taken from our model's map for that
  run (the speeds it reports at its reference wind of about 5 m/s). For 0.3 / 1 / 3 /
  10 µm, these are 0.16 / 0.10 / 0.32 / 3.66 cm/s with Zhang and 0.11 / 0.26 / 0.73 /
  3.91 cm/s with Emerson. Our model varies these with the wind each hour, so the match is
  approximate, most of all on the windy day.

  HYSPLIT also takes a deposition velocity given there as the particle's settling
  velocity. It uses that speed in place of the one it would work out from the size and
  density (NOAA ARL 2025, S314). So in these runs each size also fell at that speed. In
  our model, the lead settles at 0.004, 0.033, 0.27 and 2.9 cm/s for the four sizes. With
  Zhang's speeds, the 0.3 and 1 µm lead fell 40 and 3 times faster than in our model (26
  and 8 times with Emerson's). The 3 and 10 µm lead fell 1.2–2.7 times faster.

  [TURBULENCE.md](../../TURBULENCE.md#hysplits-settling-in-these-runs) gives a measurement
  of the difference, with our model's particles in place of HYSPLIT's. By day the
  difference is within 8%, except for hour 5's low peak air. In the stable evening it is
  up to 1.5× (Zhang) and 2.2× (Emerson) on peak air.

**The starting cloud.** The export wrote one vertical line from 10 m to 251 m, with the
lead spread evenly along it. Until Dec. 7, 2026, our model started its cloud in much the
same way, in five even layers. Since then, it starts the cloud as LLNL's HotSpot does
(MODEL.md). It puts 4, 16, 25, 35 and 20% of the lead at the ground and at 0.2, 0.4, 0.6
and 0.8 of the top. We did not run HYSPLIT again with that start. So in the [Dec. 7
rerun](../../TURBULENCE.md#rerun-after-the-dec-7-changes) and later, the two models start
from differently shaped clouds of the same top. That is one more cause of the
differences.

The inputs for ISC3, CALPUFF and AERMOD (`inputs/*-isc3.CONTROL` and so on) are copies of
the Zhang inputs. Only the four deposition lines are different. They give each scheme's
speeds at the model's 5 m/s reference wind in neutral air. For 0.3 / 1 / 3 / 10 µm, these
are 0.027 / 0.048 / 0.93 / 5.51 cm/s (ISC3), 0.017 / 0.038 / 0.83 / 4.61 cm/s (CALPUFF)
and 0.016 / 0.038 / 0.75 / 5.47 cm/s (AERMOD).

The wet-removal line of each pollutant, `0.0 4.0E+04 5.0E-06`, is what the export wrote
until Dec. 8, 2026 (the values of NOAA's test case 043). The export now writes the
`0.0 8.0E-05 8.0E-05` that HYSPLIT's User's Guide suggests for particles
(`dispersal/output.py`). We did not repeat these runs with the new values. Only the windy
day had rain in our model's weather. There the rain washed out about 390 lb of the
1,130 lb that ours deposited (Zhang). We did not check whether NOAA's HRRR had rain over
the cloud that day.

To rerun one of these runs:

1. Rename its `CONTROL` file to `CONTROL`.
2. Put its HRRR file, `SETUP.CFG` and HYSPLIT's `bdyfiles` (`ASCDATA.CFG`, `LANDUSE.ASC`,
   `ROUGLEN.ASC`) next to it.
3. Run `hycs_std`.

Each run took about 10 minutes on one CPU. [`run_backtest.sh`](run_backtest.sh) does all
of it:

- It downloads the four HRRR files.
- It runs the inputs with fixed speeds: the published Zhang and Emerson inputs, and the
  inputs for ISC3, CALPUFF and AERMOD.
- It runs the Zhang inputs again, but HYSPLIT works out settling from the particles and dry
  deposition by its resistance scheme (`tools/hysplit_control.py --deposition resistance`,
  which sets each size's line 28 to `0.0 1.0 0.0 0.0 0.0`; NOAA ARL 2025, S314).
- It scores every run on this model's maps (`tools/score_hysplit.py`).

That is six runs a day. The script ran on Dec. 9, 2026. Its scores are in
[`hysplit_scores.json`](hysplit_scores.json): nine numbers for each of the 24 runs, in the
order of `METRICS` in `tools/four_day_hysplit.py`. The published inputs' scores are within 6% of the HYSPLIT
numbers in TURBULENCE.md, except the windy day's peak air in hour 5. There the reruns give
0.70 and 0.88 µg/m³, and the table gives 1, rounded to a whole number. This match checks
`tools/score_hysplit.py`, and `tests/test_four_day_hysplit.py` keeps the check.

In resistance mode, HYSPLIT deposits 2,678 lb on the overcast day. Its earlier run with
its own particle deposition scheme deposited 2,667 lb (see Results).
[TURBULENCE.md](../../TURBULENCE.md#hysplit-with-its-own-settling-and-deposition) compares
the resistance-mode runs with this model's.
[TURBULENCE.md](../../TURBULENCE.md#hysplit-with-the-regulatory-schemes-speeds) also
compares the runs with the regulatory schemes' speeds. With those speeds, this model's
typical factor off HYSPLIT is 1.40–1.46 (1.36 with Zhang's and Emerson's).

**Comparison.** We read HYSPLIT's packed `cdump`, summed it over the four particle sizes,
and sampled it at each of our map's cells (about 0.67 km). Air is the highest hourly mean
on the map, for ours at ground level and for HYSPLIT in its 0–10 m layer. Distances are
the farthest cell from the plant at or above the level. Deposition is after 5 hours. On
the windy day the cloud leaves the 120 km test map by hour 5. So for both models, the map
edge cuts off the later hours and the farthest zones of that day.

**Model variants (scratch only, not in the repository).**

- *Heffter + vertical ×2:* the crosswind sigma never falls below 0.5 m per second of
  travel time. This is the long-range σy = 0.5t of Heffter's (1980) model. The variant
  also doubles the Briggs vertical coefficient, as a crude stand-in for faster daytime
  mixing.
- *Gated (A–D only):* the same, applied only to puffs in stability classes A–D.
- We also tried a Turner-style averaging-time correction (crosswind sigma × (60/10)^0.2 ≈
  1.43) on the overcast day. It narrowed the gap only slightly (air above PAC-1 from 43 to
  39 mi).

The averaging-time exponent is the one-fifth power law that Turner (1970) gives for
sampling times of a few minutes to about half an hour. The 0.5 m/s rate is the σy = 0.5t
(σy in m, t in s) that Heffter's (1980) model uses "for all situations". This is as given
by Hanna, Briggs and Hosker (1982, p. 88). CALPUFF's switch to linear growth (σy ∝ t) is
after Heffter (1965), as given by Scire et al. (2000, p. 2-29). CALPUFF's guide does not
give the rate.

## Results

"Peak air" is the highest hourly mean on the map in hours 2, 3 and 5 after the release
(µg/m³). "Air ≥ PAC-1" is the farthest point where an hourly mean reached 32 µg/m³.
Ground zones are lead on the ground after 5 hours.

### Overcast, Mon Nov 23, noon (class D)

| Run | Peak air h2 / h3 / h5 | Air ≥ PAC-1 | Ground ≥100 / ≥40 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Current, Zhang | 125 / 60 / 23 | 43 mi | 24 / 44 mi | 923 lb |
| Current, Emerson | 115 / 60 / 21 | 42 mi | 29 / 48 mi | 1,221 lb |
| Heffter + vertical ×2, Zhang | 41 / 17 / 6 | 19 mi | 12 / 21 mi | 724 lb |
| Heffter + vertical ×2, Emerson | 41 / 15 / 6 | 19 mi | 14 / 25 mi | 953 lb |
| **HYSPLIT, Zhang speeds** | 21 / 13 / 9 | 12 mi | 5.9 / 14 mi | 595 lb |
| **HYSPLIT, Emerson speeds** | 20 / 13 / 7 | 11 mi | 8.0 / 15 mi | 778 lb |

On this day, HYSPLIT also ran with settling only (420 lb deposited; ground ≥100 /
≥40 µg/ft² at 5 / 11 mi). It also ran with its own particle deposition scheme (2,667 lb
deposited; 27 / 46 mi; air ≥ PAC-1 at 10 mi). The results of these two runs are on the
site's finer map grid.

### Sunny, Thu Nov 19, noon (classes B–C)

| Run | Peak air h2 / h3 / h5 | Air ≥ PAC-1 | Ground ≥100 / ≥40 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Current, Zhang | 25 / 17 / 13 | 14 mi | 5.3 / 21 mi | 643 lb |
| Current, Emerson | 23 / 16 / 12 | 14 mi | 7.6 / 31 mi | 844 lb |
| Heffter + vertical ×2, Zhang | 25 / 12 / 5 | 13 mi | 5.3 / 20 mi | 632 lb |
| Heffter + vertical ×2, Emerson | 25 / 12 / 5 | 13 mi | 7.0 / 26 mi | 828 lb |
| **HYSPLIT, Zhang speeds** | 15 / 8 / 9 | 8.2 mi | 5.3 / 11 mi | 677 lb |
| **HYSPLIT, Emerson speeds** | 14 / 8 / 9 | 8.8 mi | 6.2 / 17 mi | 886 lb |

### Windy, Sun Nov 22, noon (class D)

| Run | Peak air h2 / h3 / h5 | Air ≥ PAC-1 | Ground ≥100 / ≥40 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Current, Zhang | 37 / 18 / 0 | 31 mi | 20 / 88 mi | 1,078 lb |
| Current, Emerson | 37 / 16 / 0 | 30 mi | 25 / 88 mi | 1,361 lb |
| Heffter + vertical ×2, Zhang | 17 / 7 / 0 | 17 mi | 13 / 24 mi | 771 lb |
| Heffter + vertical ×2, Emerson | 17 / 7 / 0 | 17 mi | 16 / 29 mi | 964 lb |
| **HYSPLIT, Zhang speeds** | 15 / 8 / 1 | 14 mi | 11 / 16 mi | 507 lb |
| **HYSPLIT, Emerson speeds** | 15 / 8 / 1 | 15 mi | 12 / 20 mi | 662 lb |

### Stable evening, Thu Nov 19, 6 p.m. (class F)

| Run | Peak air h2 / h3 / h5 | Air ≥ PAC-1 | Ground ≥100 / ≥40 µg/ft² | Lead deposited |
|---|---|---|---|---|
| Current, Zhang | 420 / 237 / 146 | 77 mi | 33 / 44 mi | 1,236 lb |
| Current, Emerson | 418 / 236 / 133 | 70 mi | 33 / 53 mi | 1,435 lb |
| Heffter + vertical ×2, Zhang | 88 / 36 / 13 | 27 mi | 16 / 32 mi | 1,333 lb |
| Heffter + vertical ×2, Emerson | 87 / 33 / 11 | 26 mi | 21 / 33 mi | 1,585 lb |
| **HYSPLIT, Zhang speeds** | 554 / 495 / 97 | 45 mi | 23 / 38 mi | 1,662 lb |
| **HYSPLIT, Emerson speeds** | 622 / 544 / 106 | 39 mi | 26 / 40 mi | 2,377 lb |

The gated variant (A–D only) gives the Heffter + vertical ×2 results on the three daytime
days. On the stable evening, which was class F throughout, it gives the current results.

### Ours divided by HYSPLIT (same deposition speeds, Zhang)

| Case | Run | Air ≥ PAC-1 | Ground ≥100 | Ground ≥40 | Peak air h3 |
|---|---|---|---|---|---|
| Overcast | Current | 3.7× | 4.1× | 3.2× | 4.6× |
| Overcast | Heffter + vertical ×2 (and gated) | 1.7× | 2.0× | 1.5× | 1.3× |
| Sunny | Current | 1.7× | 1.0× | 1.9× | 2.2× |
| Sunny | Heffter + vertical ×2 (and gated) | 1.6× | 1.0× | 1.8× | 1.5× |
| Windy | Current | 2.2× | 1.9× | 5.4× | 2.3× |
| Windy | Heffter + vertical ×2 (and gated) | 1.2× | 1.2× | 1.5× | 1.0× |
| Stable evening | Current (and gated) | 1.7× | 1.4× | 1.2× | 0.5× |
| Stable evening | Heffter + vertical ×2 | 0.6× | 0.7× | 0.8× | 0.1× |

With Emerson speeds in both models the ratios are within about 0.1–0.5 of these, except
the windy day's current ≥40 µg/ft² ratio (4.3×, clipped by the map edge).

### Heffter crosswind growth alone

We made these runs because CALPUFF switches every puff to Heffter's linear growth once it
is 550 m wide, whatever the stability. Ours ÷ HYSPLIT (Zhang): overcast 2.2 / 2.7 / 1.9 /
1.7×, sunny 1.7 / 1.0 / 1.9 / 1.6×, windy 1.7 / 1.8 / 1.9 / 1.3×, stable evening 0.6 / 0.7
/ 0.9 / **0.1×** (air ≥ PAC-1 / ground ≥100 / ground ≥40 / peak air h3). The fixed 0.5 m/s
growth rate, not the doubled vertical growth, is what fails in stable air.

## Literature

This section shows how established models and field experiments handle crosswind spread.
Formulas are as printed in the cited documents (read Nov. 24, 2026).

**Models.**

| Model | Crosswind spread | Crosswind turbulence σv | Minimum σv | Long range / meander |
|---|---|---|---|---|
| This model | Briggs rural curves by stability class, σy = c x (1 + 0.0001 x)^−½ (class D c = 0.08) | not used | – | – |
| CALPUFF `MDISP=2` | σy = σv t fy, Draxler fy = [1 + 0.9 (t/1000 s)^½]^−1 (Eqs. 2-39, 2-65) | similarity: daytime σv = [4u\*² e^(−1.8z/h) + 0.35w\*²]^½; stable σv = u\*[1.6Cs z/L + 1.8 e^(−0.9z/h)]/(1 + z/L), Cs = (1 − z/h)^¾ (Eqs. 2-52 to 2-64) | 0.5 m/s, all classes | Heffter (σy ∝ t) once σy reaches 550 m (SYTDEP) |
| CALPUFF `MDISP=3` (regulatory default) | Pasquill–Gifford tables; σy × (t/60 min)^0.2 for averaging time | – | – | same switch |
| AERMOD (EPA-454/B-26-003, July 2026) | σy = σv x / [u (1 + 78X)^0.3], X = σv x/(u zi), for a near-surface release (Eqs. 77–78) | σv² = 3.6u\*² + 0.35w\*² (Eqs. 38–41) | 0.2 m/s | coherent and random (meandering) plumes weighted by σr²/σh², time scale 24 h (Eqs. 71–73) |
| HYSPLIT (ARL-224) | particles: Langevin, horizontal Lagrangian time scale 10,800 s, so spread grows about linearly with time for hours; puffs: dσh/dt = σu (Eqs. 56–58, 80) | stable v′² = 4.5u\*²(1 − z/zi)^1.5 (Kantha and Clayson 2000; Eq. 63), unstable v′² = 0.36w\*² (Garratt 1992; Eq. 72) | – | horizontal deformation diffusivity (Eq. 51) |
| SCIPUFF / HPAC | second-order closure; also predicts concentration variance | boundary-layer profiles | not found | separate mesoscale "large-scale variability" inputs |

u\*, L and w\* come from routine data by AERMET's methods:

- by day: net radiation from cloud cover and sun (Holtslag and van Ulden 1983), H =
  0.9Rn/(1 + 1/Bo), and a Monin–Obukhov iteration;
- at night: θ\* = 0.09(1 − 0.5n²) and the Venkatram u\* quadratic (AERMOD formulation
  Sec. 3).

**Field evaluations.**

- *Irwin (1983)*, 11 tracer sites: Draxler's turbulence-based scheme gave "the smallest
  mean fractional error". At Prairie Grass and Karlsruhe, its estimates "correlate better
  with the measurements" than Pasquill–Gifford's.
- *Project Sagebrush Phase 1* (Finn et al. 2016; daytime continuous releases, arcs 200 to
  3,200 m): σy was "consistently high by a factor of ~2" relative to the Pasquill–Gifford,
  Markee and Briggs curves for classes B–D beyond about 400 m. It was also larger than
  AERMOD's scheme. Averaging time (10–60 min) mattered little. The study found Prairie
  Grass σθ "likely to be unrealistically low, especially at nighttime in low wind speed
  conditions."
- *Project Sagebrush Phase 2* (NOAA Tech. Memo, 2016 tests; Finn et al. manuscript on
  wind-direction changes): these were night tests with 1.5 m releases and arcs at
  100–400 m, winds of about 1 m/s, and classes E–F. Plumes "often subtended 100–150
  degrees of arc" (IOP 5) and "50–100 degrees" (IOP 7). These widths were "much larger
  than that suggested by the measured σθ" and "comparable to daytime".

  But night concentrations peaked one to two orders of magnitude above daytime ones. The
  tracer stayed in one place for more than 10 minutes, then shifted tens to over 100
  degrees within 10 minutes. Large direction shifts were "largely restricted to near
  surface wind speeds less than 1.5 m s-1". Concentration "is best represented by a
  probability distribution, and one with fat tails."
- *EPA CALPUFF tracer evaluation* (Paumier and Brode 1998; Savannah River, Great Plains,
  INEL): turbulence-based and Pasquill–Gifford options were both within a factor of 2 at
  about 100 km, with no clear winner. At 600 km σy was 2.5–3.5× too large, mostly from an
  unresolved night-time low-level jet. Pasquill–Gifford's vertical growth produced
  spurious secondary maxima.

## Turbulence-based prototype

The prototype ran in a scratch copy only and is not in the repository. At each step, the
turbulence at a puff's height sets that puff's growth, instead of the stability class:

1. u\*, L and w\* from the 10 m wind, measured shortwave radiation, cloud cover and mixing
   height, by AERMET's methods (albedo 0.2, Bowen ratio 1.0, 280 K assumed; roughness
   0.02 m for crops).
2. σv and σw from CALPUFF's `MDISP=2` formulas, with CALPUFF's σw minimums by class and a
   σv minimum of 0.2 m/s (AERMOD) or 0.5 m/s (CALPUFF).
3. Growth by Draxler's travel-time functions (fy as above; fz = [1 + 0.9 (t/500)^½]^−1 by
   day, [1 + 0.945 (t/100)^0.806]^−1 when stable), advanced by the virtual-time method.
   Once σy passes 550 m, growth is linear at σv (CALPUFF's switch, at the turbulence rate
   instead of Heffter's fixed one).

Typical values: overcast noon u\* 0.35 m/s, L −53 m, w\* 1.1 m/s, σv 0.9 m/s; clear night
u\* 0.06 m/s, L 5 m, σv at the 0.2 m/s floor.

| Case | Run | Peak air h2 / h3 / h5 | Air ≥ PAC-1 | Ground ≥100 / ≥40 µg/ft² | Lead deposited |
|---|---|---|---|---|---|
| Overcast | Turbulence, σv ≥ 0.2 | 21 / 8 / 3 | 12 mi | 8.3 / 15 mi | 687 lb |
| Overcast | **HYSPLIT** | 21 / 13 / 9 | 12 mi | 5.9 / 14 mi | 595 lb |
| Sunny | Turbulence, σv ≥ 0.2 | 13 / 5 / 2 | 10 mi | 6.5 / 12 mi | 658 lb |
| Sunny | **HYSPLIT** | 15 / 8 / 9 | 8.2 mi | 5.3 / 11 mi | 677 lb |
| Windy | Turbulence, σv ≥ 0.2 | 7 / 3 / 0 | 9.9 mi | 8.5 / 14 mi | 734 lb |
| Windy | **HYSPLIT** | 15 / 8 / 1 | 14 mi | 11 / 16 mi | 507 lb |
| Stable evening | Turbulence, σv ≥ 0.2 | 594 / 309 / 84 | 48 mi | 38 / 40 mi | 1,123 lb |
| Stable evening | Turbulence, σv ≥ 0.5 | 162 / 48 / 15 | 27 mi | 25 / 35 mi | 1,124 lb |
| Stable evening | **HYSPLIT** | 554 / 495 / 97 | 45 mi | 23 / 38 mi | 1,662 lb |

The daytime cases do not depend on the σv minimum (σv is 0.9–1.2 m/s). First-hour peaks
were 752 / 963 / 543 / 1,458 µg/m³ against HYSPLIT's 1,000 / 801 / 636 / 1,742.

Ours ÷ HYSPLIT (air ≥ PAC-1 / ground ≥100 / ground ≥40 / peak air h3), σv ≥ 0.2: overcast
1.1 / 1.4 / 1.1 / 0.6×, sunny 1.2 / 1.2 / 1.1 / 0.7×, windy 0.7 / 0.8 / 0.9 / 0.4×, stable
evening 1.0 / 1.6 / 1.1 / 0.6×.

**The prototype against the field data.** In daytime the prototype is close to HYSPLIT,
whose horizontal spread also grows about linearly with time. At night the two σv minimums
bracket what Sagebrush Phase 2 measured. A minimum of 0.2 m/s gives a narrow, concentrated
filament like the observed night peaks. A minimum of 0.5 m/s spreads the lead over a wider
area like the observed arcs. A narrow cloud for concentrations, plus a
direction-uncertainty view that widens at night and in winds below about 1.5 m/s, would
represent both. The site's fixed ±5° view is far narrower than the 50–150° night arcs
measured at Sagebrush.

## Measured tracer data

This section compares the crosswind spread σy of each scheme with measured σy, given each
test's measured meteorology. Numbers are the geometric mean of predicted ÷ measured, then
the share within a factor of 2. "Turbulence" is the prototype's σy = σv t fy with
CALPUFF's σv (minimum 0.2 m/s). Its σv are 1-hour values, so the tables also show it
scaled to 10-minute samples by CALPUFF's averaging-time rule, × (10/60)^0.2 = 0.70. AERMOD
is its Eq. 77 with σv² = 3.6u\*² + 0.35w\*² (minimum 0.2 m/s). Briggs is the current
model, with the class as noted.

**Project Prairie Grass** (1956; 10-minute continuous releases at 0.46 m, arcs 50–800 m;
56 runs, 280 arc values). σy comes from Irwin's analysis (`PGrassOBSAnalysis.txt`). u\*,
w\*, L, mixing heights and wind come from the AERMOD files in the ASTM D6589 archive
(`PGRSURF.MET`). Both are from https://harmo.org/jsirwin/. Classes for Briggs come from L
and z0 (class-center 1/L = a + b log10 z0, after Golder 1972, as given by Hosseini and
Stockie 2016, Table 2, who took it from Seinfeld and Pandis 1997). Prairie Grass classes
were not recorded.

| Group | n | Briggs | Turbulence (1 h) | Turbulence (10 min) | AERMOD |
|---|---|---|---|---|---|
| All | 280 | 0.78 / 75% | 1.45 / 74% | 1.02 / 81% | 0.97 / 83% |
| Unstable | 165 | 0.65 / 76% | 1.29 / 89% | 0.90 / 90% | 0.90 / 87% |
| Stable | 115 | 1.01 / 74% | 1.72 / 53% | 1.20 / 70% | 1.08 / 77% |
| 50 m | 56 | 0.60 / 73% | 1.23 / 93% | 0.86 / – | 1.01 / 91% |
| 800 m | 56 | 1.03 / 75% | 1.70 / 57% | 1.19 / 75% | 0.92 / 73% |

**Project Sagebrush Phase 1** (2013; continuous releases at 1.5 m, 10-minute samples, arcs
200–3,200 m; daytime, classes A–D; 169 values). We read σy (second-moment, non-truncated
profiles) from the vector data of Fig. 212 of NOAA Tech. Memo OAR ARL-268. We matched each
value to its 10-minute bag's u\*, z/L (sonics R3, R4), 10 m wind and σA class from
Tables 19–23. Mixing heights are the mean radiosonde values of Table 18, and w\* comes
from u\*, L and the mixing height. The extracted table is
`tests/data/tracer/sagebrush1_sigma_y_10min.csv`. Briggs uses the report's σA class.

| Group | n | Briggs | Turbulence (1 h) | Turbulence (10 min) | AERMOD |
|---|---|---|---|---|---|
| All | 169 | 0.55 / 60% | 1.11 / 99% | 0.77 / 92% | 0.66 / 81% |
| 200 m | 21 | 0.47 / 33% | 1.17 / 100% | 0.82 / 100% | 0.89 / 100% |
| 800 m | 42 | 0.57 / 69% | 1.13 / 100% | 0.79 / 98% | 0.68 / 93% |
| 3,200 m | 22 | 0.50 / 45% | 0.81 / 95% | 0.57 / 77% | 0.39 / 18% |

The current Briggs curves are about 2× too narrow against Sagebrush, as Finn et al. (2016)
found. AERMOD, whose constants come from Prairie Grass, fits Prairie Grass best and falls
short at Sagebrush's longer distances. The prototype (1-hour basis, as in the maps) is
1.1× Sagebrush and 1.45× Prairie Grass. Sagebrush found that averaging time mattered
little (10–60 min), so the 1-hour values are the fairer comparison there.

## Other checks of the prototype

- **Real temperature.** Open-Meteo's 2 m temperature in place of an assumed 280 K changed
  no result above by more than 0.2 in any ratio (four HYSPLIT cases).
- **Repository checks** (`validate_explosion.py`, `pytest`) with the prototype switched
  on: the source term, release cases, deposition and envelope checks pass unchanged. Three
  tests fail, as they must for a change of spread. One is the analytic-puff check: it
  compares with a puff that uses the Briggs curves (worst deviation 55% against a 15%
  tolerance). The other two are the golden regression tests, because the map numbers
  change. Any real change would also update these tests. The real-weather checks (3–4)
  could not run in this session either way (Open-Meteo's archive host is blocked here).

## Wednesday before and after

These runs use the site's settings and its saved forecast (pulled Nov. 23, 20:34 UTC).
They model a noon blast for 8 hours, on four weather models with the deposition spread.
Only the spread scheme differs.

| Wednesday noon | 100%, current | 100%, prototype | 20%, current | 20%, prototype |
|---|---|---|---|---|
| Ground ≥100 µg/ft² | 24 mi | 5.9 mi (Middletown) | 5.5 mi | 1.8 mi (Middletown) |
| Ground ≥40 µg/ft² | 45 mi | 9.6 mi | 14 mi | 4.0 mi |
| Ground ≥5 µg/ft² | 112 mi | 40 mi | 56 mi | 13 mi |
| Hourly air ≥ PAC-1 | 56 mi | 8.4 mi | 13 mi | 3.3 mi |
| Peak hourly air | 1,031 µg/m³ | 765 µg/m³ | 206 µg/m³ | 153 µg/m³ |

The far zones shrink 3–6×. But the wider cloud near the plant puts Middletown in the
100 µg/ft² zone in both cases. These results use the forecast pulled Nov. 23 (see
TURBULENCE.md for the current one). See `wednesday_before_after.png`. This check did not
change the site.

## Related check: wind-grid resolution

The model samples winds on a 5×5 grid (about 150 km apart) around the plant. Reruns of the
forecast for noon on Wednesday, Nov. 25 (EPA permit case, 8 hours) used 1×1, 9×9, 15×15
and, for GFS, 21×21 grids. The grid changed distances, areas and peaks very little (RRFS:
ground ≥100 µg/ft² at 12 mi on every grid; air ≥ PAC-1 at 18–20 mi). But it turned the
cloud's path by 4–8° by the end of the run. A finer grid did not converge on one path (GFS
21×21 vs 15×15 still overlapped only about 56% at 5 µg/ft²). The site's ±5° direction
spread contained 98–100% of the 15×15 footprint.

## Limits of this test

- Four cases, one site, one release, five hours each.
- HYSPLIT's particle results get noisy far downwind and in thin layers.
- The deposition match uses fixed speeds. The vertical ×2 is not a physical scheme. With
  its own settling and deposition, HYSPLIT deposits 2.9–5.3 times as much lead by day
  (TURBULENCE.md).
- For past dates our model reads Open-Meteo's HRRR at 25 points, and HYSPLIT reads NOAA's
  full HRRR grid. Part of any difference is the weather input.

## HYSPLIT license

HYSPLIT's end-user license (`document/EULA.txt` in the distribution) restricts
redistribution of the software, and redistribution of results based on NOAA ARL
**forecast** weather without NOAA's permission. These runs used archived weather. HYSPLIT
itself and NOAA's weather files are not in this repository. Only our inputs and the
numbers above are here.

## References

- Draxler, R. R., 1976: Determination of atmospheric diffusion parameters. *Atmos.
  Environ.*, **10**, 99–105. (Functions as printed in Scire et al. 2000.)
- Draxler, R. R., and G. D. Hess, 1997: Description of the HYSPLIT_4 modeling system.
  NOAA Tech. Memo. ERL ARL-224, revised September 2014,
  https://repository.library.noaa.gov/view/noaa/31133.
- EPA, 2026: AERMOD model formulation. EPA-454/B-26-003,
  https://gaftp.epa.gov/aqmg/SCRAM/models/preferred/aermod/aermod_mfd.pdf.
- Finn, D., and Coauthors, 2016: Project Sagebrush: Revisiting the value of the horizontal
  plume spread parameter σy. *J. Appl. Meteor. Climatol.*, **55**, 1305–1322,
  https://repository.library.noaa.gov/view/noaa/52272.
- Finn, D., R. M. Eckman, Z. Gao, and H. Liu: Mechanisms for wind direction changes in the
  very stable boundary layer. Manuscript, https://repository.library.noaa.gov/view/noaa/20853.
- Barad, M. L., Ed., 1958: Project Prairie Grass, a field program in diffusion. Geophys.
  Res. Pap. 59, Air Force Cambridge Research Center; data as distributed by J. S. Irwin,
  https://harmo.org/jsirwin/Tracer_Data.html.
- Finn, D., K. L. Clawson, and Coauthors, 2015: Project Sagebrush Phase 1. NOAA Tech.
  Memo. OAR ARL-268, doi:10.7289/V5VX0DHV, https://repository.library.noaa.gov/view/noaa/11188.
- Garratt, J. R., 1992: *The Atmospheric Boundary Layer.* Cambridge University Press,
  316 pp. (As given by Draxler and Hess 1997.)
- Golder, D., 1972: Relations among stability parameters in the surface layer.
  *Bound.-Layer Meteor.*, **3**, 47–58. (Class table as given by Hosseini and Stockie 2016.)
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
- Kantha, L. H., and C. A. Clayson, 2000: *Small Scale Processes in Geophysical Fluid
  Flows.* International Geophysics Series, Vol. 67, Academic Press, 883 pp. (As given by
  Draxler and Hess 1997.)
- NOAA ARL, Project Sagebrush Phase 2 (technical memorandum),
  https://repository.library.noaa.gov/view/noaa/15646.
- Paumier, J. O., and R. W. Brode, 1998: Comparison of CALPUFF modeling results to two
  tracer field experiments. EPA-454/R-98-009,
  https://gaftp.epa.gov/aqmg/SCRAM/models/other/calpuff/tracer.pdf.
- Scire, J. S., D. G. Strimaitis, and R. J. Yamartino, 2000: A user's guide for the CALPUFF
  dispersion model (version 5). Earth Tech, https://calpuff.org/calpuff/download/CALPUFF_UsersGuide.pdf.

- Emerson, E. W., and Coauthors, 2020: Revisiting particle dry deposition and its role in
  radiative effect estimates. *Proc. Natl. Acad. Sci. USA*, **117**, 26076–26082,
  doi:10.1073/pnas.2014761117.
- Hanna, S. R., G. A. Briggs, and R. P. Hosker Jr., 1982: *Handbook on Atmospheric
  Diffusion.* DOE/TIC-11223, U.S. Department of Energy,
  https://www.osti.gov/biblio/5591108.
- Heffter, J. L., 1965: The variation of horizontal diffusion parameters with time for
  travel periods of one hour or longer. *J. Appl. Meteor.*, **4**, 153–156. (As given by
  Scire et al. 2000.)
- Heffter, J. L., 1980: Air Resources Laboratories atmospheric transport and dispersion
  model (ARL-ATAD). NOAA Tech. Memo. ERL ARL-81. (σy = 0.5t as given by Hanna et al. 1982,
  p. 88.)
- NOAA ARL, 2025: HYSPLIT User's Guide, version 5.4, last revised April 2025,
  https://www.ready.noaa.gov/hysplitusersguide/S000.htm (sections S313, S314 and S622).
- Stein, A. F., and Coauthors, 2015: NOAA's HYSPLIT atmospheric transport and dispersion
  modeling system. *Bull. Amer. Meteor. Soc.*, **96**, 2059–2077.
- Turner, D. B., 1970: *Workbook of Atmospheric Dispersion Estimates.* Rev. ed., Public
  Health Service Publ. 999-AP-26.
- Zhang, L., S. Gong, J. Padro, and L. Barrie, 2001: A size-segregated particle dry
  deposition scheme for an atmospheric aerosol module. *Atmos. Environ.*, **35**, 549–560,
  doi:10.1016/S1352-2310(00)00326-5.
