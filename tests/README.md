# tests

```bash
pytest -m "not slow"   # fast tests: run by the pre-commit hook on every commit
pytest                 # everything, including full model runs (about 10 s)
```

| File | What it covers |
|---|---|
| `test_units.py` | input parsing and unit conversions |
| `test_source_term.py` | TNT equivalence and Church cloud height, incl. HotSpot's worked examples |
| `test_particles.py` | slip correction and settling speed against published tables |
| `test_deposition.py` | the shape of the dry-deposition and drop-collection curves |
| `test_dispersion.py` | Briggs coefficients, puff growth, ground reflection, a puff the lid has cut, as it spreads since (the closed form against numerical integration, the air at the ground unchanged by the cut, the image sum when nothing is cut off, no jump at the well-mixed switch, no lid), the share of it above a lower lid against quadrature, the virtual cut that keeps its air at the ground, the normal probability in both tails, the stability table, settling with deposition against Ermak's (1977) exact solution, and `erf` to double precision |
| `test_turbulence.py` | `--spread turbulence`: published formulas, minimums, growth, mass conservation, σy against the Prairie Grass and Sagebrush tracer data in `data/tracer/`, and σz against the air Prairie Grass measured at 1.5 m |
| `test_model.py` | whole-model properties: mass conserved (also under a lid that falls and grows back), no jump in a puff's ground-level air when a falling lid passes its center, and the share held aloft and that air against a direct solution, a steady lid cutting only at release, a partly mixed puff's two shares each removed and counted in ground-level air at their own rate (from the run's own records, under spray and rain), the running 60-minute mean never below the clock-hour mean (one record per step, also in rain and under the spray), linear in mass released, plume direction, analytic comparison (the ratios in `validation_output.txt`) |
| `test_residual_layer.py` | the residual layer on one puff: a real fall, or the release, moves the share above the top and leaves the air at the ground as it was, wherever the cut falls against the center; the mass held comes back from the heights it was cut at, a little at a time as the lid rises, or as it settles; a lid falling again cuts what has spread above it and leaves the air at the ground as it was (on a grid of second cuts), and the held share and air keep close to a direct solution on a 1 m grid; a cut profile's top sinks with its particles; a wobbling lid mixes down less than the bin it wobbles in, then nothing; rounding in a steady lid moves nothing; mass that mixes back down is a mixed share of its own |
| `test_regression.py` | golden numbers for one published map |
| `test_met.py` | Open-Meteo requests: the API key's customer servers, and keys kept out of the cache |
| `test_output.py` | packed fields and safe embedding in the HTML |
| `test_cli.py` | `--help` and option checks |
| `test_site.py` | the site's safety wording, headers and defaults |
| `test_brief_page.py` | the monitor-placement page: warnings, no outside files, all of the README shown, written into the site and the mirror |
| `test_map_fixtures.py` | the browser tests' saved map data still has every key the model writes |
| `test_check_references.py` | the docstring citation check (`tools/check_references.py`) on small examples |

## Browser tests of the map page

```bash
pnpm install && pnpm test:map   # Node from .nvmrc; every engine, desktop and phone
pnpm test:map --project=chromium-desktop   # one engine: chromium-, firefox-, webkit-
```

`frontend/map.spec.js` (Playwright) runs in Chromium (Chrome, Edge), Firefox and WebKit
(Safari's engine) on desktop, and on a phone in Chromium and WebKit. It opens
`template.html` with saved map data put in the way `dispersal/output.py` does it, served
from memory with every outside request blocked: no build, no server, no Python. It checks that the page loads and every control works
without errors, the units and peak values, the HYSPLIT and Army-zone boxes, escaping of
text from the data, the basemap credit, dark mode, saved choices, and the phone layout.

The data, `frontend/fixtures/forecast.json` and `archived.json`, is two real maps (the
Army mitigated case at 9:00, forecast and archived weather) on a coarse grid. When the
model starts writing a new key the page reads, `test_map_fixtures.py` fails; remake them
with `python3 tools/refresh_map_fixtures.py` (about 20 s, from the saved forecasts).

## Browser tests of the built site

```bash
python3 scenarios/iowa-aap-lead-azide/make_map_picker.py --build   # once
pnpm test:site                                                      # skips without a build
```

`frontend/site.spec.js` serves `outputs/site` with the headers from its `_headers` file, as
Cloudflare does, so the Content-Security-Policy is in force and anything it blocks fails a
test. It checks the landing page (About on first visit, the dialogs' focus, every case,
weather and time loading a map, the U.S./metric switch reaching the map, the phone layout),
the staged page's menus, the monitor-placement brief, the 404 page, a map opened on its own
(with the HYSPLIT file download), and runs an axe accessibility scan (WCAG 2.1 A and AA) on
each page; the map tests scan the map page. CI runs it on the build job's site.

## Rules

- **Never use the network.** `conftest.py` makes every download fail. Model runs use a
  steady wind (`--wind`) or the saved forecasts in `scenarios/.../met_cache/`.
- **Runs on saved forecasts need the `frozen_clock` fixture.** The model chooses forecast
  or archive data by comparing the run time with "now"; without the frozen clock those
  runs stop matching the saved forecasts a week after they were pulled.
- **Mark model runs `slow`.** Anything that runs `simulate` or `run_model` takes seconds;
  the pre-commit hook skips `slow` tests to stay under a second.
- **Cite reference values, or don't call them published.** A test that compares with a
  published number names the source in its docstring and explains its tolerance. A value
  that can't be traced to a source is an internal-consistency check and is described that
  way. Never invent a citation.
- **The golden file changes only on purpose.** `data/golden_permit_0900.json` pins one
  published map. If a change is meant to alter the maps, regenerate it with
  `python -m tests.test_regression` and say why in the commit. If it isn't, a failure
  here is a bug.
- **Don't weaken `test_site.py`.** It guards the warnings that keep the site from being
  read as an official safety map. Change the wording on the site and in the test
  together, never just the test.
