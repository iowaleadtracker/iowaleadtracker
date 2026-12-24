# tests

```bash
pytest -m "not slow"   # fast tests: run by the pre-commit hook on every commit
pytest                 # all tests, with the full model runs (about 5 minutes)
```

| File | What it covers |
|---|---|
| `test_units.py` | input parsers and unit conversions |
| `test_source_term.py` | TNT equivalence and Church cloud height, incl. HotSpot's worked examples |
| `test_particles.py` | slip correction and settling speed against published tables |
| `test_deposition.py` | the shape of Zhang's and Emerson's dry-deposition curves and of the drop-collection curve; the ISC3, AERMOD and CALPUFF schemes against their guides' equations; Slinn's collection efficiency against his figure |
| `test_dispersion.py` | Briggs coefficients; puff growth; ground reflection; a puff that the lid cut, as it spreads after the cut (the closed form against numerical integration, the air at the ground unchanged by the cut, the image sum when the lid cuts off nothing, no jump at the well-mixed switch, no lid); the shares of that puff below and above a lower lid against quadrature, also far out in the tail, and even past 1.6 lids of spread; the virtual cut that keeps its air at the ground; the normal probability in both tails; the stability table; settling with deposition against Ermak's (1977) exact solution; `erf` to double precision |
| `test_turbulence.py` | `--spread turbulence`: published formulas, minimums, growth, mass conservation, σy against the Prairie Grass and Sagebrush tracer data in `data/tracer/`, and σz against the air Prairie Grass measured at 1.5 m |
| `test_model.py` | whole-model properties: mass conserved (also under a lid that falls and grows back); no jump in a puff's ground-level air when a lid that falls passes its center, and the share held aloft and that air against a direct solution; a steady lid that cuts only at release; a partly mixed puff's two shares, each removed and counted in ground-level air at its own rate (from the run's own records, under spray and rain); the running 60-minute mean never below the clock-hour mean (one record for each step, also in rain and under the spray); results linear in the mass released; plume direction; analytic comparison (the ratios in `validation_output.txt`) |
| `test_residual_layer.py` | the residual layer on one puff: a real fall, or the release, moves the share above the top and leaves the air at the ground as it was, wherever the cut falls against the center; the mass held comes back from the heights where the lid cut it, a little at a time as the lid rises, or as it settles; a lid that falls again cuts what spread above it and leaves the air at the ground as it was (on a grid of second cuts), and the held share and air keep close to a direct solution on a 1 m grid; a cut profile's top sinks with its particles; a lid that wobbles mixes down less than the bin it wobbles in, then nothing; rounding in a steady lid moves nothing; mass that mixes back down is a mixed share of its own; random repeated cuts keep the air at the ground; the spray takes from each share by its own profile |
| `test_regression.py` | golden numbers for one published map |
| `test_met.py` | Open-Meteo requests: the API key's customer servers, and keys kept out of the cache |
| `test_output.py` | packed fields and safe embedding in the HTML |
| `test_cli.py` | `--help` and option checks |
| `test_site.py` | the site's safety wording, headers and defaults |
| `test_brief_page.py` | the monitor-placement page: warnings, no outside files, all of the README shown, written into the site and the mirror |
| `test_map_fixtures.py` | the browser tests' saved map data still has every key the model writes |
| `test_check_references.py` | the docstring citation check (`tools/check_references.py`) on small examples |
| `test_vertical_options.py` | the optional verticals: `--transport-height depth`, CALPUFF's split (`--puff-split calpuff`) against the conditions in its guide, and HYSPLIT's particles (`--vertical particles`); with the same wind at every height, the depth wind and the split change no map |
| `test_four_day_hysplit.py` | `tools/four_day_hysplit.py`: HYSPLIT's numbers and the scores, from saved files |
| `test_hysplit_tools.py` | the HYSPLIT rerun tools: the switch of a `CONTROL` file to HYSPLIT's own deposition, and the scorer |
| `test_plume_grib2.py` | the plume report's GRIB2 reader, on messages made in the test: each packing, the bit map, the two grids, the turn of grid winds, and the `.idx` lookup |
| `test_plume_report.py` | the plume report: its wind arithmetic and path measure; it pools only analyzed weather, with each weather model once; its readings at the nearest cell and the cells around a site; its reader of ERA5's compressed blocks; its tables and numbers are what its code makes from its saved data, and its README states them |
| `test_plume_page.py` | the plume report's page on the site: warnings, not a draft, no outside files, all of the README and its four figures shown, links from the site, written into the site and the mirror |

## Browser tests of the map page

```bash
pnpm install && pnpm test:map   # Node from .nvmrc; every engine, desktop and phone
pnpm test:map --project=chromium-desktop   # one engine: chromium-, firefox-, webkit-
```

`frontend/map.spec.js` (Playwright) runs in Chromium (Chrome, Edge), Firefox and WebKit
(Safari's engine) on desktop, and on a phone in Chromium and WebKit. It opens
`template.html` with saved map data, put in the way that `dispersal/output.py` puts it.
It serves the page from memory and blocks every outside request, so it needs no build, no
server and no Python. It checks:

- that the page loads and every control works without errors;
- the units and peak values;
- the HYSPLIT and Army-zone boxes;
- the escaping of text from the data;
- the basemap credit, dark mode, saved choices, and the phone layout.

The data, `frontend/fixtures/forecast.json` and `archived.json`, is two real maps (the
Army mitigated case at 9:00, forecast and archived weather) on a coarse grid. If the
model starts to write a new key that the page reads, `test_map_fixtures.py` fails. Then
remake the two files with `python3 tools/refresh_map_fixtures.py` (about 20 s, from the
saved forecasts).

## Browser tests of the built site

```bash
python3 scenarios/iowa-aap-lead-azide/make_map_picker.py --build   # once
pnpm test:site                                                      # skips without a build
```

`frontend/site.spec.js` serves `outputs/site` with the headers from its `_headers` file,
as Cloudflare does. Thus the Content-Security-Policy is in force, and anything that it
blocks fails a test. It checks:

- the landing page: About on the first visit, the focus of the dialogs, that every case,
  weather and time loads a map, that the U.S./metric switch reaches the map, and the
  phone layout;
- the menus of the staged page;
- the monitor-placement brief;
- the 404 page;
- a map opened on its own, with the HYSPLIT file download.

It also runs an axe accessibility scan (WCAG 2.1 A and AA) on each page. The map tests
scan the map page. CI runs it on the build job's site.

## Rules

- **Never use the network.** `conftest.py` makes every download fail. Model runs use a
  steady wind (`--wind`) or the saved forecasts in `scenarios/.../met_cache/`.
- **Runs on saved forecasts need the `frozen_clock` fixture.** The model compares the run
  time with "now" to choose forecast or archive data. Without the frozen clock, those
  runs no longer match the saved forecasts a week after the forecasts were pulled.
- **Mark model runs `slow`.** Anything that runs `simulate` or `run_model` takes seconds.
  The pre-commit hook skips `slow` tests to stay under a second.
- **Cite reference values, or don't call them published.** A test that compares with a
  published number names the source in its docstring and explains its tolerance. If you
  can't trace a value to a source, it is an internal-consistency check. Describe it that
  way. Never invent a citation.
- **The golden file changes only on purpose.** `data/golden_permit_0900.json` pins one
  published map. If you want a change to alter the maps, regenerate the file with
  `python -m tests.test_regression`. Then say why in the commit. If you don't, a failure
  here is a bug.
- **Check dated text against saved data of that date.** `data/epa_tables_dec23.json` is a
  frozen copy of EPA's soil and water tables, as posted on Dec. 23. Don't refresh it. Each
  EPA refresh runs these tests on newer data, so a test of `epa_sites.json` must also pass
  when EPA adds results.
- **Don't weaken `test_site.py`.** It guards the warnings that tell readers that the site
  is not an official safety map. Change the wording on the site and in the test together.
  Never change only the test.
