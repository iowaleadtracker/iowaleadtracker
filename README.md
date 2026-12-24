# Iowa Lead Tracker

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24777340.svg)](https://doi.org/10.5281/zenodo.24777340)

The Iowa Lead Tracker is an open, unofficial model. It shows where lead from the Army's
planned lead azide detonation at the Iowa Army Ammunition Plant could travel and settle.
The maps are at **https://iowaleadtracker.com**.

The Army didn't release the inputs, data, or model runs behind its public safety maps.
This repo holds everything behind our maps: the model, the weather forecasts it used,
the assumptions, and the sources. With them, anyone can check, test, and improve the
model.

## This is not official

The U.S. Army, the Iowa Army Ammunition Plant, and government agencies didn't make this
model, and none of them checked it. The numbers are estimates built on assumptions that
may be wrong. Don't use it to decide if you're safe. Follow the instructions of local
officials.

## What's here

| Path | What it is |
|---|---|
| `puff_dispersal.py` | the command line: options, weather models and ensemble, and the map page |
| `dispersal/` | the Gaussian puff model, one module per topic: units, source term, particles, deposition, dispersion, turbulence-based spread, weather, the model, gridding, output |
| `template.html` | the interactive map page the model fills in |
| `MODEL.md` | how the model works, every option, and its limits |
| `TURBULENCE.md` | the two cloud-spread methods (`--spread briggs` or `turbulence`) and their comparison with HYSPLIT and measured tracer data |
| `validate_explosion.py`, `validation_output.txt` | checks of the explosion source against published results |
| `validation/hysplit-backtest/` | the HYSPLIT back-test behind TURBULENCE.md: setup, HYSPLIT inputs, earlier variants, and our model's saved weather for the four days |
| `validation/era5-night/` | saved weather for the night check of `validate_explosion.py` |
| `scenarios/iowa-aap-lead-azide/` | the Iowa scenario: site build scripts, saved forecasts, and a README with every assumption and source |
| `tests/` | the test suite: physics checked against published values, model properties, a golden run, and the site's safety wording |
| `tools/compare_site.py` | proves two site builds are identical apart from build times |
| `tools/tracer_sigma_y.py` | crosswind spread of each method against the Prairie Grass and Sagebrush tracer data |
| `tools/four_day_hysplit.py` | reruns TURBULENCE.md's four-day HYSPLIT comparison offline, scores it and draws its figure |
| `tools/site_key.py` | the key that lets a deploy reuse CI's build of the same files |
| `tools/check_references.py` | checks that every source a docstring names is listed in its numpy-style References section (run by pre-commit) |
| `tools/refresh_forecast.py` | downloads fresh forecasts, rebuilds the site and regenerates the golden test numbers |
| `tools/era5_night_windows.py` | reruns the night check of `validate_explosion.py` offline on six map windows (MODEL.md, Limitations) |

## Run it

You need Python 3.10 or newer.

```bash
pip install -r requirements.txt

# one map: the EPA permit case, noon, with the saved forecasts
python3 puff_dispersal.py --lat 40.825518 --lon -91.266502 \
    --time 2026-11-23T12:00-06:00 --release-case permit-100 \
    --material lead-azide --explosive-mass 9700lb --specific-energy 1.64 \
    --shots 2 --confinement earth-covered --hours 8 --dt 60 --grid 360 \
    --weather-model gfs_seamless \
    --met-cache scenarios/iowa-aap-lead-azide/met_cache/map_met_all.json \
    -o permit-noon.html

# the whole site (56 maps), written to scenarios/.../outputs/site/
python3 scenarios/iowa-aap-lead-azide/make_map_picker.py --build
```

Open the HTML file in a browser. The saved forecasts in `met_cache/` reproduce the live
site on any date. The site build passes `--as-of`, the time when the forecasts were
pulled. To download fresh forecasts from Open-Meteo, delete the cache file.

These options are also available:

- `--weather-at LAT,LON` centers the weather grid on another point, so a run can reuse
  weather saved for a nearby release point.
- `--dep-scale-min 5ug/ft2` hides deposition below a level until the reader unticks a
  box, as `--scale-min` does for air.
- `--reference-outlines FILE` adds outlines from another source, such as an agency's
  published map, that readers can switch on.
- `--hysplit-overlay FILE` adds a saved NOAA HYSPLIT run for the same release to the
  map, as a second view that readers can switch to (see
  `scenarios/iowa-aap-lead-azide/hysplit-archived/`).

A mirror of the site, built from this repository, is at
https://iowaleadtracker.github.io/ for readers who can't reach iowaleadtracker.com.

The `--publish` and `--deploy` options are for the maintainer. Merges to `main` deploy
through `.github/workflows/deploy.yml`. Anyone else can serve `outputs/site/` from any
static web host.

## Development

```bash
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install          # lint, format, type-check and fast tests on every commit

pytest -m "not slow"        # fast tests, under a second
pytest                      # all tests, with the full model runs (about 10 s)
pre-commit run --all-files  # every check on every file
```

GitHub Actions (`.github/workflows/ci.yml`) runs the same hooks, the full test suite and
an offline build of the site on every push to a branch. A pull request shows the checks
of its branch.

Ruff lints the code with nearly every rule on, and mypy checks the types. The settings
and the reason for each exception are in `pyproject.toml`. Tests never use the network:
model runs use a steady wind or the saved forecasts. Physics tests name the published
source of each reference value in their docstrings.

`tests/test_regression.py` pins the numbers of one published map (EPA permit case,
noon). If you want a change to alter the maps, regenerate these numbers with
`python -m tests.test_regression`. Then say why in the commit. If a change should *not*
alter any map, rebuild the site. Then compare it with a build from before the change:

```bash
python3 tools/compare_site.py OLD/outputs/site scenarios/iowa-aap-lead-azide/outputs/site
```

## Questions and corrections

Open an issue. Corrections to the inputs, physics, or sources are especially welcome. If
you measure lead after the detonation, a comparison with the model is also welcome, good
or bad.

## Mentions of the Iowa Lead Tracker

- Detroit Free Press, Nov. 23, 2026, "Army's munition explosion plans delayed. How it
  could change the risks":
  <https://www.freep.com/story/news/local/michigan/2026/11/23/army-lead-azide-munitions-michigan-explosion/92924794007/>
- Snopes, Nov. 25, 2026, "Did Army detonate lead azide stockpile in crucial area for US
  food supply? Here's context":
  <https://www.snopes.com/fact-check/army-lead-azide-food-supply/>
- Construction Physics (newsletter), Nov. 28, 2026, "Reading List 11/28/2026":
  <https://www.construction-physics.com/p/reading-list-11282026>
- Blue Shirt Justice League (Facebook), Nov. 28, 2026, "11-28-26 Update: Post Army
  Detonation of Lead Azide in Middletown, Iowa":
  <https://www.facebook.com/groups/541396761947002/posts/1157678810318791/>
- Al Jazeera, Dec. 1, 2026, "Independent team probes lead contamination after US Army
  Iowa detonations":
  <https://www.aljazeera.com/news/2026/12/1/independent-team-probes-lead-contamination-after-us-army-iowa-detonations>
- University of Iowa IIHR, Dec. 2, 2026, "Lead Azide Detonation Monitoring Results":
  <https://iihr.uiowa.edu/lead-azide-detonation-monitoring-results>
- CBS News Chicago, Dec. 22, 2026, "Scientists who built EPA's air detection system say
  its sensors likely missed Iowa lead plume":
  <https://www.cbsnews.com/chicago/news/scientists-question-epa-sensor-placement-iowa-lead-azide-detonation/>

## License

- Code: MIT (see `LICENSE`).
- Maps, text, and images: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
- Weather data in `met_cache/` and `validation/hysplit-backtest/weather/`: from Open-Meteo
  (https://open-meteo.com), CC BY 4.0, which passes along data from NOAA, ECMWF, DWD,
  Environment Canada, and the UK Met Office.
- Basemap tiles on the maps load from Esri at view time and follow Esri's terms.
