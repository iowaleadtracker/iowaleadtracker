# Iowa AAP lead azide scenario, Mon Nov 23, 2026 (first planned for Fri Nov 20)

This folder holds everything that you need to rerun the maps for the planned detonation
at Iowa Army Ammunition Plant (40.825518° N, 91.266502° W).

**Why Monday:** on Nov. 19, 2026, the Army postponed the detonation from Friday, Nov. 20,
to Monday, Nov. 23. It postponed it "until the latest possible moment prior to a
forecasted temperature drop," which "would risk further destabilization of the material."
Source: Army Sustainment Command, "Postponed: Lead Azide Detonation,"
https://www.army.mil/article/296926. The article gives no time, so the maps covered
9 a.m. to 1 p.m., hourly.

(On Nov. 23 the Acting Secretary of the Army said on X that the detonation will be
"Wednesday morning," still with no clock time. On Nov. 24 a FEMA emergency alert sent to
phones near the plant set it for "Wed, Nov 25 at 9 AM". The maps now open on 9 a.m.)

The inputs are:

- about 9,700 lb of lead azide in 68 drums (Army Sustainment Command spokesperson via ABC
  News, 19 Nov 2026; 68 drums per EPA's emergency permit, which redacts the weight);
- two blasts around noon inside earth-covered magazines (Iowa HHS fact sheet; EPA
  permit);
- cloud height halved;
- 7%, 26%, 55% or 100% of the lead airborne in breathable sizes.

The 100% case matches the emission factor of 1.00 that EPA's permit requires for the
Army's own plume maps (see [Release cases](#release-cases-research-notes)). This is a
screening model, not official guidance.

## What is here

| File | What it is |
|---|---|
| `make_map_picker.py` | builds the iowaleadtracker.com site: every map, the picker page, publish and deploy |
| `mirror.py` | turns the built site into the GitHub Pages mirror |
| `brief_page.py` | builds the page at `/monitor-placement/` from the README of `postmortem/monitor-placement-brief/` |
| `plume_page.py` | builds the page at `/plume-direction/` from the README of `postmortem/plume-direction/`, with that report's figures |
| `index_template.html` | the landing page's HTML, CSS and script, filled in by `make_map_picker.py` |
| `met_cache/map_met_all.json` | saved Open-Meteo forecasts for Monday at the new site (download times in `__fetched__`; the page shows when) |
| `met_cache/archived_hrrr.json` | archived weather for the 9 a.m. blast: NOAA's HRRR as Open-Meteo served it at 6:51 p.m. CST on Nov. 25, after the eight modeled hours had passed. The map opens on the maps built from it (see "What the page opens on") |
| `hysplit-archived/` | NOAA's HYSPLIT model for the same blast on NOAA ARL's archive of HRRR: the run's inputs, its output as fields the maps can read (`overlay_0900.npz`), and the script that made them. The archived-weather maps open on it; the "NOAA HYSPLIT" button under the map switches back to it |
| `army-final-maps/` | the zones on the Army's final "Mitigated 0.26" air and ground maps, traced and placed on the ground (`outlines.json`), with the script that made them. The maps for the 9 a.m. blast draw them when the "Army's final forecast" box is ticked |
| `plant-boundary/` | the plant's boundary from the Department of Defense's MIRTA data set (`boundary.json`, `--site-boundary`), with the script that downloads it. Every map outlines the plant with it, under a "Plant boundary (DoD)" box; for planning only, not a surveyed property line |
| `sky_grid.py`, `met_cache/sky_grid.json` | the maps' "sky cover & rain" layer: forecast cloud cover and precipitation on a finer grid, display only (see "The weather layer" below) |
| `make_icons.py` | builds the site icons and profile images |
| `outputs/site/` | the site. The repo holds only the hand-made files (`og.png`, icons, `brand/`); `make_map_picker.py --build` writes the page and the maps |

## Set up

```bash
pip install -r requirements.txt     # from the repo root
```

## Rerun the map

From the repo root:

```bash
python3 puff_dispersal.py --lat 40.825518 --lon -91.266502 \
    --time 2026-11-23T12:00-06:00 \
    --material lead-azide --explosive-mass 9700lb --specific-energy 1.64 \
    --shots 2 --confinement earth-covered --release-case army-26 \
    --hours 8 --dt 60 --grid 360 --scale-min 0.15ug --decades 4 \
    --met-cache scenarios/iowa-aap-lead-azide/met_cache/map_met_all.json \
    -o scenarios/iowa-aap-lead-azide/outputs/map_noon.html
```

Useful changes:

- **Start time:** `--time 2026-11-23T11:30-06:00`.
- **How much lead is airborne:** `--release-case ap42-floor` (7%), `army-26` (26%),
  `tnt-fine` (55%) or `permit-100` (100%, the EPA permit's emission factor). See [Release cases](#release-cases-research-notes).
- **Explosive mass:** `--explosive-mass 5ton` is U.S. tons; `5t` is metric tons.
- **Weather models:** the default runs ECMWF, GFS, ICON, GEM, UKMO and Météo-France,
  plus HRRR when it covers the run, and shows the first. `--weather-model
  ncep_hrrr_conus,ecmwf_ifs025` puts HRRR first; `--weather-model best-match` uses one
  forecast.
- **Wind-direction spread:** add `--ensemble 5 --dir-spread 10`.
- **Near the site:** add `--extent-km 15 --hours 2`.

The site's maps use four models (`WEATHER` in `make_map_picker.py`): `--weather-model
ncep_rrfs_conus,gfs_global,ncep_hrrr_conus,ecmwf_ifs025`. The map shows the first model
that covers the whole run, and the rest make up the spread. Within 18 hours of a blast,
HRRR goes first instead (`WEATHER_SHORT_RANGE`). The 18 hours start at the download time
of the saved forecasts, so a rebuild picks the same order. These are the reasons for
these four models, as of Nov. 23, 2026:

- **HRRR** (3 km, rerun hourly with the newest observations) has the best near-surface
  wind in the first hours. Its 48-hour runs reach about two days.
- **RRFS** (3 km, NOAA's successor to HRRR, out to about 60 hours) leads from about a day
  to two and a half days out.
- **GFS** reaches farthest. It, RRFS and HRRR are the only models that give the mixing
  height through Open-Meteo. For the others, the model assumes one from the stability
  class. The site asks for `gfs_global`, the GFS alone, because Open-Meteo's
  `gfs_seamless` serves HRRR for the first two days over the US. So until Nov. 25, the
  spread's "GFS" was HRRR again on Wednesday.
- **ECMWF** is the best global model for the large-scale pattern, so it stays in the
  spread, but the map doesn't show it. Its 0.25&deg; data (`ecmwf_ifs025`) has no mixing
  height and only the 1000, 925, 850 and 700 hPa levels near the ground (ECMWF publishes
  no others). Since Nov. 25, the mixing height comes from the same forecast's 9 km data
  (`ecmwf_ifs`), instead of a fixed value for the stability class.

The site dropped ICON, GEM, UKMO and Météo-France. They give no mixing height (UKMO also
has no 120 m wind) and are coarse over Iowa. They also doubled the downloads, which hit
Open-Meteo's free daily limit on Nov. 22. The site counts a model as one that covers a
day if it has 80% of the run's hours. Hours after the run don't count, so HRRR's 48-hour
runs qualify sooner.

In the page, "Levels of concern" with the "weather-model spread" box ticked shows
everywhere any model puts lead.

## The site (iowaleadtracker.com)

The home page has these controls:

- a Weather dropdown (archived weather, or the forecast from before the blast; see "What
  the page opens on");
- a "Lead in the air" dropdown (Low, U.S. Army mitigated, High, EPA permit);
- a U.S./metric switch.

Since Nov. 26, it models only the 9 a.m. blast, so the page hides the blast-time
dropdown. The site dropped 8:30 and 9:30 a.m. on that day, and 10 a.m. to 1 p.m. on
Nov. 24. It loads one map at a time, so the first visit stays small.

The settings for the model runs are at the top of `make_map_picker.py`. They are the
place, date, mass and weather models, and since Nov. 24 the turbulence-based cloud spread
(`--spread turbulence`; see `TURBULENCE.md` in the repository root).

```bash
python3 make_map_picker.py --build --publish --deploy
```

- `--build` runs the model for the 8 main maps (4 cases, on the forecast and on archived
  weather) and the staged maps:
  - With the forecasts saved, it runs up to 4 at a time with downloads off. It skips a
    blast time that has no saved forecast yet (a time added since the last refresh) until
    the next refresh downloads it. So a deploy never downloads.
  - Without saved forecasts (a refresh), the first map of each blast hour runs alone and
    downloads that hour's forecasts, one at a time. The rest then run up to 4 at a time
    from what those saved.
  - With `met_cache/map_met_all.json` present, each run gets `--as-of` set to the
    download time of those forecasts. So a rebuild on any later date or machine replays
    the same weather offline and makes the same maps.
- `--publish` copies the site files to the folder named by `publish_dir` in
  `deploy.local.json` (or `IOWALEADTRACKER_PUBLISH_DIR`). Only the maintainer needs it.
- `--deploy` uploads `outputs/site/` to the Cloudflare Worker on the account that owns
  the domain, with the workers.dev and preview addresses turned off. It needs
  `deploy.local.json` next to the script (git-ignored) with `{"cf_account_id": "..."}` in
  it, or `IOWALEADTRACKER_CF_ACCOUNT_ID` set. The script pins Wrangler (`WRANGLER` in the
  script). It drops every `CLOUDFLARE_*`/`CF_*` variable from the environment, so
  wrangler uses its own login (or the token in `IOWALEADTRACKER_CF_API_TOKEN`). It never
  uploads dotfiles. It then starts the GitHub Pages mirror build (below) with `gh`, if
  `gh` is installed.

**Deployment from GitHub.** `.github/workflows/deploy.yml` does the same on every merge
to `main` that touches the model or the site, and on demand. It runs the full tests, an
offline build from the saved forecasts and `--deploy`. Then it checks that the live page
shows that build.

It skips the tests and the build (about 20 minutes) when CI already built and tested the
same files. CI saves its site as `site-<key>` (`tools/site_key.py` hashes everything that
the build reads). The deploy downloads this site after it checks that the CI run passed
and that its commit has the same key. `--deploy` still rewrites the landing page, so
"Last updated" is the deploy time. If you merge a pull request that isn't up to date with
`main`, or before its CI finishes, the deploy makes its own build.

Its secrets are in the `cloudflare` environment, which only `main` can use. They are
`CLOUDFLARE_API_TOKEN` (the "Edit Cloudflare Workers" token template) and
`CLOUDFLARE_ACCOUNT_ID`. An optional `MIRROR_DISPATCH_TOKEN` (a fine-grained GitHub token
with Actions read and write on the mirror repository) lets the deploy start the mirror at
once.
- `--mirror DIR` writes the GitHub Pages copy of the site to `DIR` (see `mirror.py`).

**The mirror.** https://iowaleadtracker.github.io/ serves the same site for readers who
can't reach iowaleadtracker.com, for example on networks that block Cloudflare. The
workflow in
[iowaleadtracker/iowaleadtracker.github.io](https://github.com/iowaleadtracker/iowaleadtracker.github.io)
checks out this repository's `main`, runs `make_map_picker.py --build --mirror`, and
publishes the result. It runs on demand, when `--deploy` starts it, and within 15 minutes
whenever `main` has a new commit. It builds from `main`, so a merge updates the public
mirror even without a deploy.

The mirror adds a notice that names the main site, and keeps `rel=canonical` on
iowaleadtracker.com. It carries the security policy in a `<meta>` tag, because GitHub
Pages can't send `_headers`. If the build needs weather that the saved forecasts don't
have, the mirror build fails and does not publish.

What `outputs/site/` holds:

| Path | What it is |
|---|---|
| `index.html` | the page |
| `m/{case}-{HHMM}-{hash}.html` | the maps the page loads; the hash changes when a map changes, so they are cached for a year |
| `maps/{case}-{HHMM}.html` | the same maps at stable addresses, for old links; opened on their own they show an "unofficial estimate" banner linking home |
| `_headers` | response headers (read by Cloudflare, not served): CSP, frame-ancestors, HSTS, nosniff, referrer and permissions policies, `noindex` on maps, long caching on `m/`, and a UTF-8 charset for `llms.txt` |
| `robots.txt`, `sitemap.xml`, `llms.txt`, `og.png` | crawler, AI-reader and link-preview files |
| `monitor-placement/` | the preliminary analysis of where EPA's real-time monitors sat: `index.html` and its map. The text is the brief's README; to change the page, edit that README (`brief_page.py` stops the build on Markdown it can't show) |
| `plume-direction/` | the plume-direction report, which compares 284 model runs of the cloud's path: `index.html` and the report's four figures in `figures/`. The text is the report's README; to change the page, edit that README (`plume_page.py` stops the build on Markdown it can't show) |
| `favicon.svg`, `favicon.ico`, `apple-touch-icon.png` | site icons from `make_icons.py`: "Pb" (lead's chemical symbol) in amber on the header slate; the 180 px home-screen icon adds the atomic number 82 so it reads as a periodic-table cell. Rerun the script only to change the design |
| `brand/profile.svg`, `brand/profile-{400,1024,2048}.png` | profile images for social media and GitHub, also from `make_icons.py`; the mark is shrunk to fit a circular crop |

On screens under 820 px, the page works like a phone maps app. It has two views, and a
bar fixed to the bottom ("Map · What it shows · Questions") switches between them. The
map view fills the screen between a one-line warning bar ("Unofficial estimate ... Don't
use it to decide if you're safe", with About this map) and the bottom bar. The page
doesn't scroll under it, and one finger moves the map.

The map page puts its time controls, legend, options and technical panel in a sheet over
the bottom of the map (`#sheet` in `template.html`). The sheet rests at a peek (the time
slider and the color key), half the screen, or nearly full. Its handle is a labeled
button. A tap raises the sheet a step, the arrow keys move it, Escape lowers it, and a
drag is optional. When you tab from the peek to a control that the sheet hides, the sheet
rises. A tap on a site raises the sheet to half, with the site's details at its top.

The page's menus (day, time, weather, lead in the air, units) move from the header into a
"Lead and weather" sheet. A button over the map opens this sheet. The other view is the
page's text: the header (warnings, the official word, the analysis), the summary and the
questions. The technical panel sections fold into "Model details", which is closed on
narrow screens. Desktop keeps the sticky header and a full-height map.

On the live site, `.html` addresses redirect to the address without it, so the page asks
for `m/...` without the extension. On a local server or `file://`, it adds `.html`.

Third parties: map tiles load from Esri, and Cloudflare injects Cloudflare Web Analytics
(cookieless). The page's privacy note names both, and the CSP allows both. Two settings
are in the Cloudflare dashboard, not in this repo: **Always Use HTTPS**, and a redirect
from `www` to the bare domain.

### What the page opens on

Since Nov. 26, after the blast, the page opens on a 9 a.m. blast, the **low** case, and
**archived weather** (maintainer's choice). Before the blast it opened on the EPA permit
case, the most conservative one, and showed only the forecast.

- **Weather menu** (`SOURCES` in `make_map_picker.py`). "Archived weather (after the
  blast)" is first and is what the page opens on. "Forecast (before the blast)" is the
  set of maps that the site showed before the blast. Those maps are unchanged and keep
  their file names, so old links to `maps/permit-0900.html` still open them.
- **Archived weather** is one source: NOAA's HRRR model as Open-Meteo served it at
  6:51 p.m. CST on Nov. 25, when every modeled hour was over.
  `met_cache/archived_hrrr.json` holds it, and the build replays it with
  `--as-of 2026-11-26T00:51:31+00:00`. A build never downloads it. These maps keep the
  two deposition schemes but have no weather-model spread. They also leave off the sky
  cover and rain layer (`--no-sky-layer`), because the map labels that layer a forecast.
  Their weather line reads "archived NOAA HRRR" (`--weather-label`).
- **Release point.** The archived-weather maps start the cloud midway between the two
  magazines that the blasts were in (`ARCHIVED_LAT`, `ARCHIVED_LON`: 40.8096, −91.2692).
  This point comes from a reader's tip, and news reports and video support it. The forecast
  maps keep the point for the whole plant (`LAT`, `LON`), about 1.1 miles north, so they
  stay as the site showed them. The site saved the archived weather for a grid centered on
  the plant point. `--weather-at` lets the run reuse it from the new point.
- **HYSPLIT view.** The archived-weather maps carry NOAA's HYSPLIT result for the same
  blast (`hysplit-archived/overlay_0900.npz`, `--hysplit-overlay`), and open on it (since
  Dec. 2, maintainer's choice). Under the map, a button switches between "NOAA HYSPLIT"
  and "Iowa Lead Tracker". The map remembers a reader's choice (`puffmap.prefs`). A map
  without a HYSPLIT run (the forecast maps) shows this site's model and leaves the choice
  alone. The summary's path, distances and towns are Iowa Lead Tracker's, and the
  summary, About box and questions say so.

  The HYSPLIT view uses the four colors of HYSPLIT's own plots, between the same lowest
  and highest levels as the site's map. It has the hourly mean and deposition only. The
  build reads the saved file and doesn't run HYSPLIT. See `hysplit-archived/README.md`.
- **Army's final forecast.** The maps for the 9 a.m. blast, on either weather, carry the
  zones of the Army's final maps (`army-final-maps/outlines.json`,
  `--reference-outlines`). A box under the map, off by default, shades them green over
  either model's result. On the air views, these are the 0.18 µg/m³ path and its time
  marks. On the deposition view, they are the 5 and 100 µg/ft² zones. They are the Army's
  forecast for 26% of the lead airborne, whichever case the map shows. See
  `army-final-maps/README.md`.
- **Deposition minimum.** The deposition view opens and shows 5 µg/ft² or more
  (`--dep-scale-min 5ug/ft2`), in both models' views. The air views open at 0.15 µg/m³ in
  the same way. 5 µg/ft² is EPA's lowest dust-lead action level, for indoor floors
  (40 CFR 745.227), which the page already uses as a rough comparison. Labs in EPA's lead
  accreditation program must be able to measure a dust wipe at 80% of the lowest action
  level for the surface sampled. For a floor wipe, that is 4 µg/ft², and labs need not
  go lower
  ([EPA NLLAP, Laboratory Quality Standards for Recognition 4.0, 2024](https://www.epa.gov/system/files/documents/2024-10/final-lqsr-4.0_document_10.10.2024.pdf)).

  Before, the view's colors ran four powers of ten below the map's highest value. In the
  Low case, they went down to 0.012 µg/ft², over about 4,000 square miles. Of these,
  about 26 square miles are at 5 µg/ft² or more. The "show only" box under the map brings
  the lower values back. They are hidden, not zero, and the level is a display choice,
  not a line between safe and unsafe.
- **Blast time.** The build makes only the 9:00 a.m. maps (`TIMES`), so the page hides
  the time menu and its Earlier and Later buttons. The 8:30 and 9:30 maps are gone. An
  old link to one opens 9:00.
- **Links.** `#0900-low` is archived weather, and `#0900-low-forecast` is the forecast. A
  link without a weather name opens archived weather.
- **Text.** The summary, the questions, and `llms.txt` first say what the page opens on
  and what the archived-weather maps show. Then they describe the forecast maps under
  "What the forecast showed before the blast". Some places in the text say that the page
  opens on the low case: the About box, summary, questions, `llms.txt` and change log. In
  each of these places, the text also says that this is not a finding that little lead
  got out (`forecast_summary.default_view` and `about_weather`; `tests/test_site.py`
  checks).
- Archived weather is a weather model's account of the day, not a measurement. The page
  says so in the About box and the summary.

### Search and AI-readable text

Most crawlers, and nearly all AI crawlers, don't run JavaScript, so the map itself is
invisible to them. Each build also writes plain text from the map data
(`forecast_summary.py`):

- **"What the forecast shows"** section under the map. Its distances follow the
  U.S./metric switch. It gives:
  - why the date is Monday (with the Army citation);
  - wind and cloud path with nearby towns;
  - how far each EPA dust-lead level reaches per case;
  - towns inside the yellow zone;
  - air levels against PAC-1;
  - how sure the estimate is.
- **Questions** section, repeated as FAQPage structured data (JSON-LD) next to the WebPage
  data.
- **`llms.txt`** at the site root with the same facts and the sources.
- Head tags: title, description, canonical, and Open Graph/Twitter card with `og.png`.
  `robots.txt` allows all crawlers and lists `sitemap.xml`. The map files are `noindex`.

- **Methodology and References** pop-over (link next to "What the forecast shows"). It
  has these parts, in this order:
  - a short "How the map works." note (`works_cited.method_intro`);
  - one alphabetical list in AMS author-date style (the format of the dispersion and
    meteorology literature it draws on). It covers the event, the dispersion and
    deposition methods, the release-fraction sources, the levels of concern, and weather
    data and software;
  - data and map credits;
  - a key-assumptions table with in-text citations;
  - a suggested citation for the site.

  Edit the entries in `works_cited.py`. Each entry was checked against the publisher, a
  library index or the issuing agency on Nov. 20, 2026.

Every statement repeats that this is an unofficial estimate and tells readers to follow
official instructions, because answer engines quote sentences out of context. The towns
list (`TOWNS` in `forecast_summary.py`) uses approximate town centers. Add new towns to
that list.

## Writing style for the site

Everything the public reads (page header, About box, summary, FAQ, References, map
labels, `llms.txt`) follows these rules. The text is in these files:

- `make_map_picker.py` (header, About box);
- `forecast_summary.py` (`ABOUT_WHO`, `CAVEAT`, `WHY_MONDAY`, `time_note`, summary, FAQ,
  `llms.txt`);
- `works_cited.py` (References);
- `../../template.html` (map UI);
- `postmortem/monitor-placement-brief/README.md` (the page at `/monitor-placement/`);
- `postmortem/plume-direction/README.md` (the page at `/plume-direction/`).

**Language**
- Use American English spelling and usage: center, color, labeled, traveled. Write "a.m."
  and "p.m.", "Nov. 20" in running text, and "U.S." with periods.
- Use plain, everyday words and short sentences. Write so that the text reads like a
  person wrote it, not a form or a press release. Avoid stock phrases such as
  "independent screening model", "not affiliated with", "provided as is", and "leverage".
- Say "detonation" in formal text and "blast" in short UI labels. Say "lead in the air" and
  "lead on the ground" rather than "airborne fraction" or "deposition" where the public reads it.

- Use the active voice: say who does what ("the Army hasn't announced a time", "The site
  counts visits"), not "has not been announced" or "visits are counted". The owner chose to
  keep two sentences of the About box as written: "The Iowa Lead Tracker was made by a
  concerned Iowan…" and "…is intended to show what an open model should look like."

**Punctuation**
- Use the Oxford (serial) comma: "check, test, and improve"; "low, middle, high, and EPA
  permit".
- Put a comma after a state that falls mid-sentence ("Middletown, Iowa, and Fort Madison,
  Iowa"). Use semicolons in lists of places with states ("Wever, Iowa; Nauvoo, Ill.; and
  Hannibal, Mo.").
- Use AP state abbreviations in prose (Ill., Mo.). Don't double a period after one.

**Numbers and units**
- Round the way people say numbers: about 480 lb, 1,400 lb, 6,900 lb; 12 miles; 0.3 miles.
- Give U.S. units first. Put the metric version behind the U.S./metric switch (`u-us` and
  `u-metric` spans). Keep air in µg/m³ and ground lead in µg/ft² in both modes, because
  the standards use those units.

**Tone and safety**
- Be calm and factual, not alarmist. Never call a place "safe". Never tell people to
  evacuate or stay. Point them to official instructions instead.
- Pair findings with the caveat that this is an unofficial estimate, not from the Army or
  any government agency (`CAVEAT`). Answer engines quote single sentences, so a finding shouldn't stand without it.
- Date anything that can change ("As of this update ..."). Cite a source for each outside
  fact.
- Don't name the site's author. Refer to them as "a concerned Iowan" or "a private
  citizen". Name other people only as cited authors or quoted officials.

**References**
- Use AMS author–date style in one alphabetical list, headed "References". Give Federal
  Register entries as agency–year with the FR volume and page. Check each entry against
  the publisher, a library index, or the issuing agency.

## Water misting and soil soaking

The Army's Nov. 18, 2026 advisory (https://d34w7g4gy10iej.cloudfront.net/pubs/pdf_78366.pdf)
says the soil over the bunkers will be saturated and water misters will run during the
blast. Neither is in the site's maps. The advisory gives no flow rates, layout, or drop
sizes, so every setup below is a guess, not a published figure.

**Inputs.** `--spray-flow` takes liters per minute. The sweep used round values a factor
of 5 to 10 apart (2,000, 20,000, and 100,000 L/min) to see whether misting could matter
at all. The gal/min figures are conversions. For scale, one fire engine pumps roughly
1,000–1,500 gal/min, and 26,000 gal/min is about a large fireboat. Zone sizes and drop
sizes (1 mm sprinkler, 0.1 mm mist) are also guesses. The runs used the EPA permit case
(100%), noon, GFS, and 2 hours (`--spray-flow`, `--spray-radius`, `--spray-height`,
`--spray-drop`).

| Water flow | Wetted zone | Same as rain of | Drops | Lead captured |
|---|---|---|---|---|
| 528 gal/min (2,000 L/min) | 50 m radius, 30 m high | 15 mm/h | 1 mm | 0.1% |
| 528 gal/min | 50 m, 30 m | 15 mm/h | 0.1 mm | 0.7% |
| 5,283 gal/min (20,000 L/min) | 50 m, 30 m | 153 mm/h | 0.1 mm | 4.4% |
| 5,283 gal/min | 100 m, 60 m | 38 mm/h | 0.1 mm | 7.4% |
| 26,417 gal/min (100,000 L/min) | 100 m, 100 m | 191 mm/h | 0.1 mm | 19% |

"Lead captured" is the spray total divided by all lead lofted in that case.

**Method** (`puff_dispersal.py`, `slinn_efficiency`, `spray_coefficient`, and the spray
block in the puff loop):

1. The model takes the single-drop collection efficiency E from Slinn (1984), Fig. 11.5.
   It includes Brownian diffusion, interception, and inertial impaction. For
   lead-azide-density particles, E is about 0.02–0.03% for 0.3–1 µm particles with 1 mm
   drops, and 0.3% with 0.1 mm drops. But E is 93–98% at 10 µm (the "Greenfield gap" for
   fine particles).

   One factor of the interception term is the ratio of the viscosities of air and water.
   This factor is as Wang, Zhang and Moran (2014, Table 1) give Slinn's formula.
2. The washout coefficient is λ = 1.5 · J · E / D, where J is the water flux (m/s) over
   the zone and D is the drop diameter. For drops of one size, this is Slinn's scavenging
   rate (his Eq. 11.29) over his rainfall rate (Eq. 11.31), times J. λ scales linearly
   with flow.
3. The zone is a square of the same area as the chosen circle, from the ground to the
   spray height, with uniform spray. The model splits each 30 s step into 24 sub-steps.
   At each sub-step, the share of each puff inside the box (Gaussian overlap in x, y, and
   z, with a ground image) loses 1 − exp(−λ·τ). The model deposits the captured lead in
   the zone.

**What it leaves out.** All of these make misting look more effective than it likely is:

- one drop size that falls at terminal speed (real mist drifts and evaporates);
- even coverage (real misters are lines or rings with gaps);
- no interaction with the blast itself.

The conclusion that misters barely touch breathable-size lead is robust. The exact
percentages are not.

The cloud rises to about 820 ft within seconds and crosses the wetted zone in under a
minute. Also, drops catch 0.3–1 µm particles poorly. Soil soaking, the earth cover, and
the sand barriers act before the lead is airborne. So they belong in the airborne share
(the four cases), not in the spray option. If the Army publishes its mister flow, layout,
and drop size, add a case with those values. The page says this in one paragraph
(`MISTING` in `forecast_summary.py`).

## Why the numbers move between forecast updates

A comparison of the Nov. 20 1:11 a.m. and 4:10 a.m. pulls for the same run (EPA permit
case, noon blast) showed two changes. Ground winds dropped about 15–20% (8.4 to 6.9 mph
in the first hour), and the evening went from overcast to clear. Lighter wind raised the
peak air and ground values by about 20–30% (highest one-hour air average 876 to
1,145 µg/m³). The clear sunset made the air near the ground stable (class F). It shrank
the mixing layer from about 525–600 ft to 260–350 ft just as the cloud was 60–100 miles
south, so more lead settled there. (Those runs predate the residual layer below, which
removed most of that evening effect.)

**Residual layer (added Nov. 20, 2026).** Before, the model folded the whole cloud into
the shallow night layer when the mixing height fell. This overstated ground-level air and
deposition downwind after sunset. Now the part above the new top stays aloft (see
"Residual layer" in `MODEL.md`). The table below uses the same forecast (Nov. 20,
4:10 a.m. pull), GFS, and noon:

| Case | Zone | Before | After |
|---|---|---|---|
| EPA permit | yellow (5 µg/ft²) | 99 mi | 91 mi |
| EPA permit | orange (40 µg/ft²) | 68 mi | 24 mi |
| EPA permit | red (100 µg/ft²) | 48 mi | 9.5 mi |
| EPA permit | one-hour air above PAC-1 | 91 mi | 23 mi |
| High | yellow | 94 mi | 65 mi |
| Middle | yellow | 80 mi | 38 mi |
| Low | yellow | 61 mi | 13 mi |

Near the plant, nothing changed. The highest air and ground values are the same, because
the mixing layer is still about 2,500 ft deep for the first three hours. In the default
map, the highest ground-level air value at 5–6 p.m. fell from about 75 to 15–19 µg/m³.
Dry deposition by 8 p.m. fell from 21% to 10.5% of the lead, and the rest stays aloft. A
few "any forecast" reaches grew slightly (for example middle-case PAC-1, 24 to 29 mi),
because less lead deposits early and more remains to travel. `--no-residual-layer`
restores the old behavior for comparison.


Far downwind, the ground lead is a long, flat band close to the 5, 40 and 100 µg/ft²
lines. So a 20–30% change can move a contour tens of miles. For example, the low case's
yellow reach went from 10 to 56 miles at noon. But its highest ground value only rose
from 110 to 131 µg/ft². The page says so in one sentence (`REACH_NOTE` in
`forecast_summary.py`) and also shows the farthest reach in any of the five forecasts.

## Open-Meteo limits

You can put a commercial API key from Open-Meteo in the `OPEN_METEO_API_KEY` environment
variable. In GitHub, this is the repository secret of that name, which both refresh
workflows pass on. With the key, downloads go to Open-Meteo's customer servers under the
subscription's limits instead of the free ones below. The code never writes the key to
`met_cache/`. It saves responses under the free-API address, so saved forecasts match
with or without the key. Without the variable, everything uses the free API as before.

Open-Meteo's free API allows about 10,000 requests a day per IP address, and counts a
request for many locations or variables as several. A six-model run for one start
time costs a few hundred.

- The code caches every response in `met_cache/`, so a repeated run costs nothing.
- If you see "Daily API request limit exceeded", wait for the daily reset or run from
  another network. The cloud sandbox that this was built in shares its address with other
  users and ran out several times.
- Each blast hour costs its own grid downloads. The model sizes the 5 x 5 wind grid from
  the winds over that run. So every start hour is a separate request of about 85 per
  weather model and day (25 points x 3.3, for 33 variables counted per 10). It was about
  65 before Nov. 25, when the site added the 1000 and 975 hPa levels. Times within the
  same hour share the request.

  With 8:30, 9:00 and 9:30 a.m. (2 start hours; 9:30 shares 9:00's), as built until
  Nov. 26, the main refresh cost about 400-550 per run. With hourly times from 9 a.m. to
  1 p.m., it was about 1,000-1,300 (Wednesday only, 3-4 models, 5 hours). With the
  earlier 11 a.m.-12:30 p.m. window and Thursday, it was about 800. The staged refresh
  was about 800 (3 days, 2 models, 2 start hours; 2,000 with 5 hours, about 1,200
  before). Since Nov. 25, it is an estimated 1,500, with Wednesday's three later start
  hours, the two extra pressure levels and ECMWF's mixing height. Each run stays under
  the hourly limit (5,000).

  Over a day, the 3-hourly main refresh, the 6-hourly staged refresh and the weather grid
  add up to about 22,000, twice the daily limit. This only works because GitHub's runners
  don't usually share one address. (They did hit the limit on Nov. 22 with hourly runs.)
  If Open-Meteo refuses a run, the run fails and keeps the saved forecasts, so the site
  never breaks. If that happens, space out the schedules.
- Move or delete `met_cache/map_met_all.json` to download fresh forecasts (see below).
- The weather layer's grid (`sky_grid.py --fetch`) counts as one request per point: about
  770 per model. It skips days that are over, asks HRRR only for days within 48 hours,
  and reuses each model's saved grid (HRRR for 6 hours, GFS for 12). So with the 3-hourly
  refresh, it costs at most about 4,600 a day, while both models are needed. Its requests
  are 25 seconds apart, for the per-minute limit (2 seconds with a commercial key in
  `OPEN_METEO_API_KEY`). A failed download keeps the saved grid and never stops the
  forecast refresh.

### The weather layer

Each map has an optional "sky cover & rain" layer (off by default): forecast cloud cover
in white or gray, and precipitation as NWS radar reflectivity (dBZ). It is for display only.

The forecast gives a rain rate, not reflectivity. So the map converts it with
Z = 300R^1.4, the NWS default for the WSR-88D radars (Fournier 1999). It colors the
result in 5 dBZ steps sampled from the reflectivity scale in NOAA (2025), "Radar images:
Reflectivity". Values of 65 dBZ and up stay that scale's pink, and the map leaves out its
70+ purple. The legend also marks light, moderate and heavy rain as the AMS Glossary of
Meteorology defines them (AMS 2026, "Rain": up to 0.25 cm an hour, 0.26 to 0.76, over
0.76). All three are in `works_cited.py`, checked against the pages on Nov. 23, 2026.

The map shows snow as if it were rain, and an hour's total is lighter than a radar's
instant peaks. Between points, the map uses cubic interpolation, clamped to the
surrounding points. So it never draws rain heavier or lighter than the forecast around
it. The map places rows in its Web Mercator projection, like the lead layer. Deposition
is brown, because NOAA's scale draws light rain in blues and violets. A reader could
mistake a blue or purple deposition ramp for rain.

The lead model keeps its own 5x5 grid (points about 90 miles apart). The layer uses a
finer grid from `sky_grid.py`: 24 x 32 points 0.35° apart (about 24 miles). The layer is
at full strength over 37.0-43.5°N, 96.7-87.5°W (all of Iowa, northern Missouri, western
Illinois and every map's area), and fades out over two more points on each side.

Each map uses one model. It uses HRRR when HRRR's run covers the map's hours, and
otherwise GFS. HRRR reaches 18 to 48 hours ahead, depending on the run, so the layer asks
it only for days within 48 hours. The legend names the model and the time of its
download. It also says that the lead's path uses its own forecast.

`met_cache/sky_grid.json` holds the download. The site build only reads it (a deploy
never downloads), and without it the maps fall back to the lead model's coarse points.
`sky_grid.py --fetch` downloads it again (or keeps it, as above; `--force` always
downloads). `sky_grid.py` says what is saved.

## Refreshing on the day

Forecasts improve as the event approaches. The page and `met_cache/map_met_all.json`
(`__fetched__`) give the download time of the saved forecasts.

1. Run `python3 tools/refresh_forecast.py` from the repository root. The script does
   these steps:
   - It moves the saved file into a dated `met_cache_retrieved_*` folder.
   - It downloads new forecasts and the weather layer's grid (`sky_grid.py --fetch`).
   - It rebuilds the site and regenerates the golden test numbers.

   If the forecasts haven't changed, it exits with status 3 and keeps the saved file.
2. Check the news for the dated statements. Then open a pull request. A merge of the pull
   request deploys both sites (`.github/workflows/deploy.yml`).
3. The map shows RRFS a day or more out, and HRRR within 18 hours of the blast (see the
   weather models above). It shows GFS if neither covers the whole run.

`.github/workflows/refresh-forecast.yml` does step 1 every 3 hours through Wednesday,
Nov. 25. It pushes the result to the `forecast-refresh` branch with a pull request. It
never deploys. A merge of the pull request deploys.

To refresh a branch that isn't merged yet, run the workflow by hand. Such a branch is a
change that alters the weather requests, so you must pull its saved forecasts again. Do
these steps:

1. Go to Actions → "Refresh forecast" (or "Refresh staged forecast") → Run workflow.
2. Pick the branch under "Use workflow from".
3. Type the branch name again as `branch`.

The workflow checks out that branch, refreshes and tests it, and pushes the new forecasts
onto it as one commit. It opens no separate pull request. It uses the repository's
Open-Meteo key, so it avoids the free limit that a shared address can hit. The workflow
refuses `main`, because `main` only changes through a reviewed pull request.

EPA's sampling sites and lead readings (`epa_sites.json`, from `tools/refresh_epa.py`)
work the same way. `.github/workflows/refresh-epa.yml` pulls them every 6 hours. It
pushes them to the `epa-refresh` branch with a pull request only when what EPA posted
changed (not just the download time). To refresh an unmerged branch instead, run it by
hand (Actions → "Refresh EPA data") with `branch`. The workflow refuses `main`.

`epa_residential_summary.json` is a transcription of EPA's one-page PDF of residential
results (Dec. 23), because EPA's data service does not have its values. The refresh adds
these values to EPA's counts for each area. If EPA posts a new PDF, transcribe it again.
Then update `created`, `counts` and `counts_date` too: the map's note takes its dates from
them. The refresh does not check the PDF for changes.

### More than one day

`DAYS` in `make_map_picker.py` lists the days that the main site models. Since Nov. 24,
that is only Wednesday, Nov. 25 (the Army announced it late on Nov. 22 and said
"Wednesday morning" on Nov. 23). Thursday, Nov. 26 was a menu-only day until then. The
site dropped it to halve the refresh's Open-Meteo requests and build time (the staged
page still models it).

The build always makes the maps for `DATE` (Wednesday). Its maps have no date in their
names, and the page opens on it. Links carry the day (`#1200-permit-thu`). Links without
one open Wednesday.

The site no longer models Monday and Tuesday, the earlier planned dates, or Thursday.
`PAST_DAYS` only lets an old `-mon`, `-tue` or `-thu` link say so by name. The next build
deletes their old maps. With one day, the page hides the "Day" menu.

The build makes maps for the `MENU_ONLY_DAYS` (none now; Thursday until Nov. 24) and puts
these days in the "Day" menu. But the header, About box, summary, FAQ, References and
`llms.txt` describe only Wednesday. A day that isn't menu-only gets its own section after
the lead day ("If the blasts are on …"). The section says that its blast times are
borrowed.

The build makes maps for another day only if the saved forecasts include that day. A
refresh starts with no saved file and downloads every day. So if you add a day, nothing
changes until the next refresh, and a deploy never has to download weather. `DATE` itself
must be in the saved forecasts, so a change to it needs a refresh in the same change.

The staged page (`staged.py`, below) models Wednesday to Friday with only GFS and ECMWF
and its own saved forecasts. So its Wednesday numbers differ from the main site's.

### Staged Wednesday-Friday maps

`staged.py` builds a separate set of maps:

- for blasts on Wednesday, Nov. 25, Thursday, Nov. 26 and Friday, Nov. 27;
- at 8:30, 9:00 and 9:30 a.m. (Wednesday also at 10 and 11 a.m. and noon, in case of a
  delay to the blast: `EXTRA_TIMES`);
- for all four cases;
- with only GFS and ECMWF (GFS shown, ECMWF as the weather-model spread).

They are in their own folder on the main site (`staged.DIR_NAME`), and nothing links to
this folder. The pages and the folder are noindex. The sitemap, robots.txt, `llms.txt`
and the GitHub Pages mirror leave them out. **Not private:** this repository is public,
so the address is in it.

`met_cache/staged_forecasts.json` holds their forecasts, and the hourly refresh doesn't
touch it. Their own workflow (`.github/workflows/refresh-staged.yml`, which runs
`tools/refresh_forecast.py --staged`) refreshes them every 6 hours through Friday,
Nov. 27. You can also run it by hand: Actions → "Refresh staged forecast" → Run workflow.
It opens a pull request on the `forecast-refresh-staged` branch, and a merge of that pull
request deploys. Until that file exists, the build makes no staged maps. Locally,
`python3 staged.py --build` builds only these maps.

## Limits

- The share of lead that gets airborne is the largest unknown. The three release cases
  bracket it (see below).
- The 1 p.m. and 2 p.m. maps in `outputs/` are
  from the Friday, Nov 20 forecasts at the old location, with the old 20%-respirable case.
- The release point is one point for the plant, not the magazines, whose location is not
  public. The Army also plans to vent the blast across part of the plant. A move of the
  point by a few km changes which towns are inside the lines much more than how far the
  lines reach (see [Release point](#release-point-sensitivity-check)).

## Release point: sensitivity check

`LAT, LON` (40.825518, -91.266502) is a point for the plant as a whole, about 400 m from
Middletown's center. It is not the magazines. Their location is not in any public source
(the EPA permit redacts it), and the site does not try to find it. The Army also said on
Nov. 24 that a vent in the barriers will direct the blast "into three miles of
uninhabited area" of the plant. So the effective start of the cloud may be offset from
the magazines.

`tools/release_point_sensitivity.py` reruns the default map (9 a.m. Nov. 25, the saved
forecasts pulled Nov. 24 at 6:06 PM CST, HRRR shown). It runs this map from the published
point and from a generic ring around it: 3 km in eight directions and 5 km in four. The
weather is the same for every run. Only the release point moves. The ring is not based on
the plant boundary, so some points may be outside the plant. The table gives the results
for the EPA permit and U.S. Army mitigated cases (13 points each):

| | EPA permit (100%) | U.S. Army mitigated (26%) |
|---|---|---|
| 5 µg/ft² reach | 136-140 mi (published point 138) | 36-38 mi (37.7) |
| 40 µg/ft² reach | 23.6-25.2 mi | 11.4-11.7 mi |
| 100 µg/ft² reach | 14.3-14.6 mi | 4.6-5.5 mi |
| Farthest PAC-1 air | 23.5-24.3 mi | 9.3-10.2 mi |
| Peak 60-min air | 801-883 µg/m³ | 208-230 µg/m³ |

The cloud's path (southwest, about 138 mi in 8 hours) is the same from every point. Town
lists are not stable: the plume is narrow, so a 3 km shift moves it on or off a town. In
the EPA permit case, lead on the ground at West Point ranged from 0 to 175 µg/ft² (149
from the published point). At Donnellson, it ranged from 4 to 71 (56).

From the point 3 km northeast, the plume passes over Middletown (765 µg/ft² in the EPA
permit case, 199 in the Army case). From every other point, Middletown gets none. This is
because the published point is just south of the town and the wind carries the cloud away
from it.

So the reach and area numbers on the site hold up to the unknown release point. The towns
in "towns at or above" lists, and numbers for single towns within about 25 mi, do not.
The caveat after every list of towns covers this. This check used one blast time and one
weather model, at each town's single grid cell. The published summary takes maxima over
three times and the spread, but this check does not.

## Release cases: research notes

The model has to guess how much of the lead gets into the air and how big the pieces are.
The site shows three cases. In each, the share of lead below is airborne in breathable
"fume" sizes (0.3 to 10 µm), and the rest stays at the site.

| Site label | `--release-case` | Lead airborne | Pounds of lead (9,700 lb lead azide) | Basis |
|---|---|---|---|---|
| Low | `ap42-floor` | 7% | about 480 | lowest share consistent with EPA AP-42 blasting-cap tests |
| U.S. Army mitigated | `army-26` | 26% | about 1,790 | emission factor of 0.26 in the Army's Nov. 24, 2026 "Mitigated 0.26" plume maps (bunker plus countermeasures). Replaced the 20% DOE-HDBK-3010 precedent (`fine-20`) on Nov. 24 |
| High | `tnt-fine` | 55% | about 3,800 | DOE-HDBK-3010 rule: respirable mass equal to the TNT equivalent |
| EPA permit | `permit-100` | 100% | about 6,900 | emission factor 1.00 that EPA's Nov. 13, 2026 emergency permit (Appendix B) requires for the Army's plume maps; EPA calls it conservative |

Lead azide, Pb(N3)2, is 71.1% lead by weight, so 9,700 lb holds about 6,900 lb of lead.

### The Army's "Mitigated 0.26" maps (the middle case)

The Army's two-page public advisory issued Nov. 24, 2026 has a deposition map and an air
map, each titled "Mitigated 0.26". The PDF is at
https://d34w7g4gy10iej.cloudfront.net/pubs/pdf_78382.pdf (PDF metadata: Army Sustainment
Command, created Nov. 24, 15:05 UTC; stamped "a/o 240848NOV26"). The Army's Nov. 24
public safety advisory, https://www.army.mil/article/297039, links it as the latest
version of its maps.

Both maps say: "This model reflects taking deliberate steps (i.e., in a bunker with
additional countermeasures) to reduce, contain and control the spread of hazardous dust
or particles after a detonation has occurred." The maps give the detonation as
25 Nov 2026, 0900 CST. The ground lines are at 100 and 5 µg/ft² (27 and 148 sq mi). The
air line is at 0.18 µg/m³, the permit's edge, and the map shows it at +1, +4 and +8 h.

- **Emission factor 0.26:** it is the same measure as the 1.00 that EPA's permit
  (Appendix B) requires for the Army's unmitigated maps. There, 1.00 means all of the
  lead airborne. So 0.26 is 26% of the lead airborne. (The maps print the number as
  "Mitigated 0.26".)
- **Mitigation the 0.26 covers** (Nov. 24 advisory):
  - detonation inside earth-covered concrete magazines;
  - sand barriers about two stories high;
  - a "water wall" and gel blocks;
  - aqueous foam barriers;
  - soil above and around the magazines saturated by misters before and during the blast.

  The model can't represent these, so the case applies the Army's 0.26 directly.
- **Particle sizes:** the Army does not give them. The case keeps the site's
  all-respirable fume sizes, so it is not a reproduction of the Army's HPAC/SHARC/NARAC
  run.
- **What the map labels say** (re-read Nov. 25 from the maintainer's copy of the same
  PDF):
  - 100 µg/ft² is "EPA Maximum Allowed for Lead on Windows";
  - 5 µg/ft² is "EPA Maximum Allowed for Lead on Floors";
  - 0.18 µg/m³ is "Lead Air Sampling Method Detection Limit".
- **The advisory text** (army.mil/article/297039, by Lori McFate, Army Sustainment
  Command, Nov. 24) adds "extensive drone surveillance of lead levels" to the list above.
  This project read it from the maintainer's browser print of the page (Nov. 24,
  1:29 PM), because army.mil refuses scripted downloads. It says the foam barriers are
  there "to absorb thermal energy and reduce airborne particulate dispersal," with
  "state-of-the-art atmospheric dispersion modeling to determine the design of the
  controlled detonation."

  The evacuation cone follows "consequence management modeling" by the Defense Threat
  Reduction Agency (DTRA). The advisory says that the maps would get updates six hours
  before the detonation and hourly after that. It also says that "a final estimate of the
  extent of the affected area" would follow the detonation. The advisory gives no
  emission factor, no reduction estimate, and none of the briefing details below (water
  tanks, coffer dam, tarp and screen, vent, the 1977 figure).

### Nov. 24 briefing: the mitigation in more detail

At the Nov. 24, 2026 news conference in Middletown, Col. Aaron Teller (commander, 71st
Explosive Ordnance Disposal Group) described more than the advisory lists. The details
below come from Alexa Lis, "Here's how Army plans to minimize toxic lead dust following
Iowa ammunitions blast," Shaw Local, 24 Nov 2026
(https://www.shawlocal.com/news/2026/11/24/heres-how-army-plans-to-minimize-toxic-lead-dust-following-iowa-ammunitions-blast/),
and Pepper Purpura, "What else could the lead azide blast release?", KCCI
(https://www.kcci.com/article/what-else-could-a-lead-azide-detonation-release-in-eastern-iowa/74526545).
This project read both in full on Nov. 25. These are news reports of what officials said,
not the Army's own text (army.mil refuses scripted downloads).

- **Barriers and a vent:** the two magazines are surrounded by "earthen-filled barriers that
  extend high above the tops of the magazines." "A vent opening was placed in the protective
  barriers," designed "to vent debris into three miles of uninhabited area" of the plant.
- **Water tanks:** "two walls of four 16,000-gallon water tanks around the bunkers" (eight
  tanks, about 128,000 gallons, roughly 110 times the mass of the lead azide), "designed to
  capture the lead particulate before it enters the atmosphere." KCCI: "two rows of
  16,000-gallon water tanks, a water wall, foam, gel blocks."
- **Foam:** a coffer dam installed around the magazines on Nov. 23 "will be filled with
  aqueous foam concentrate 380," Sandia's blast-mitigation foam. The magazine tops get "a
  tarp; a containment screen specifically designed to contain lead" and "a layer of foam at
  least two feet thick."
- **The drums:** they hold lead azide "in burlap bags and embedded in sawdust," in water
  and ethanol (KCCI: "a water-and-ethanol mixture"). So the blast also burns sawdust,
  burlap and ethanol. A search-result summary of other coverage said the charges include
  C-4 and diesel fuel. No article read here says so.
- **No reduction estimate:** "Our goal is to get to zero release," Teller said, and "we
  think we have a very good chance of significantly reducing the last 25% of the lead
  release." Shaw Local: the Army "did not give a specific estimate for the reduction."
  The briefing also named hourly weather balloons, and EPA air monitoring before, during
  and after.

### The 1977 precedent: about 25% airborne with no mitigation

Teller cited the last disposal of a lead azide stockpile, "in 1977, when approximately
7,000 pounds of the material were exploded in open air in Colorado. With no mitigation
efforts, Teller said only 25% of the lead particulate went into the atmosphere" (Shaw
Local; KCCI: "about 75% of the lead particulate stayed at the site and 25% entered the
atmosphere"). This project found no report of the 1977 test. So the figure is the Army's
account of it, and it does not say how much of that 25% was small enough to breathe in.

That is almost the same number as the Army's "Mitigated 0.26." The Army does not say how
it derived 0.26. If it came from the 1977 figure, the mitigated maps give the barriers,
water and foam little or no credit. In that case, 0.26 is cautious about the mitigation,
not a measure of it. Teller's "reducing the last 25%" reads that way. This is an
inference, not a statement from the Army.

This also means that the only measured figure cited for a blast like this is about 25%.
This figure sits between the site's low (7%) and U.S. Army mitigated (26%) cases. The
100% of the EPA permit case is a regulatory bound, not an expected outcome.

### Aqueous foam (AFC-380): what the literature supports

- Sandia's fact sheet "Aqueous Foam for Explosive Containment" (SAND 2004-4516 P; archived at
  https://webarchive.library.unt.edu/eot2008/20080916020955/http:/sandia.gov/mission/homeland/factsheets/Aqueous_foam_SANDDOC2004-4516P.pdf)
  says the foam was "primarily engineered to capture explosively dispersed aerosols,"
  that "water drops suspended in the foam are the key," and that Sandia has an empirical
  relationship for the capture fraction. The relationship uses explosive mass, foam
  expansion (60-300:1) and thickness. The fact sheet does not give the relationship or
  any capture numbers. Sandia sizes its enclosures "for up to several hundred pounds of
  HE". Its van test used "a 25-foot thickness of aqueous foam" for 100 lb. The foam
  "requir[es] some sort of containment", and drainage is "only 10%" after 60 minutes.
- Frakes, "Containment Options for IEDs and RDDs Using Aqueous Foam," SAND2011-3462C
  (https://www.osti.gov/servlets/purl/1141006): "Scrubs particulate material," "Suppresses
  cloud buoyancy"; "Must be confined"; tests of 1-50 lb; best blast attenuation at 60-100:1.
- Hoffman and Mitchell, "Development of Defoamers for Confinement Foam," LLNL
  UCRL-CONF-214716, 2003 (supplied by the maintainer): the foam is diluted 6:94 with
  water, is about 98% water, and has an expansion of about 100. It is "stabile for
  between 1.5 and 2 hours" and collapses with heat near 60 °C. The report has no aerosol
  data and nothing on cold weather.
- **For the 0.26:** about 9,700 lb of lead azide is about 3,800 lb TNT equivalent. That
  is some 10 times the fact sheet's design range and 38 times its van test. Cube-root
  scaling from that test would call for roughly 85 ft of foam. The plan is a foam-filled
  coffer dam plus at least 2 ft on the magazine tops, over earth cover.

  Water drops also catch particles of about 0.1-1 µm least well (standard aerosol
  physics), and lead fume condensed from vapor tends to be that size. The published
  record supports a reduction of airborne lead by the foam but gives no number. So the
  site does not adjust the Army's 0.26 for it.

### Amount and setup: sources

- **9,700 lb in 68 barrels:** Army Sustainment Command spokesperson Justine Barati, quoted in
  Deliso and Volack, "Army postpones plan to detonate nearly 10,000 pounds of lead azide until
  Monday," ABC News, 19 Nov 2026,
  https://abcnews.com/US/iowa-army-plant-lead-azide-detonation/story?id=138261613. Iowa Public
  Radio and Earthjustice attribute 9,500 lb to the Army; news coverage rounds to "5 tons".
- **68 drums:** EPA Region 7 emergency permit, 13 Nov 2026, pp. 2 and 12 (weight redacted),
  https://www.epa.gov/system/files/documents/2026-11/iaaap-emergency-permit-for-treatment-and-storage-final_redacted.pdf.
  The same permit: drums stay in the earth-covered magazines and are "detonated simultaneously
  or in rapid succession"; Appendix B requires SHARC, HPAC or a NARAC model with an emission
  factor of 1.00, an air edge of 0.18 µg/m³, and ground lines at 5 and 100 µg/ft² (stay indoors;
  also wet-clean); weather limits bar surface wind under 1 or over 15 mph, winds over 30 mph at
  1,000-3,000 ft, rain, storms, fog, overcast under 2,000 ft, night, and inversions.
- **Two detonations Monday at approximately noon:** Iowa HHS fact sheet for Nov. 23 (revised Nov. 20, 10:36 a.m.),
  https://hhs.iowa.gov/media/19822/download?inline=.
- The Army's FAQ, open house slides and environmental handout (linked from
  https://response.epa.gov/site/site_profile.aspx?site_id=17211) give no weight.

### DOE-HDBK-3010 (nuclear handbook)

- DOE-HDBK-3010-94 (reaffirmed 2013), *Airborne Release Fractions/Rates and Respirable
  Fractions for Nonreactor Nuclear Facilities*. Its values come from experiments on how
  spills, fires and explosions loft material, many with non-radioactive stand-ins, so the
  physics carries over to lead.
- Source term = material at risk × damage ratio × airborne release fraction × respirable
  fraction × leak path factor.
- For detonations in or next to solid metal, the handbook takes a respirable release of
  inert material equal to the TNT-equivalent mass as bounding (p. 4-4; section 4.2.2.1,
  p. 4-45). It bases this on Steindler and Seefeldt's (1980) correlation of explosive
  dispersal tests at mass ratios of 1 to 10. In those tests, the most respirable mass
  airborne came at a mass ratio of 1. For liquids, it adds "to a maximum of 100% release"
  and says that the rule bounds that correlation (section 3.2.2.1, p. 3-18). For this
  scenario, that is about 3,800 lb TNT equivalent against about 6,900 lb of lead, so 55%.
- Steindler and Seefeldt's own Figure 2 shows Allan's data, per gram of explosive rather
  than of TNT equivalent. It peaks at about 1.3 g of particles under 10 µm per gram of
  explosive, at a mass ratio between 1 and 1.5. It is near 1 g per gram at a ratio of 2.
  So the rule is the handbook's bounding judgment, not a strict bound on every point of
  that figure. Near this blast's mass ratio of about 1.8, the two roughly agree. (Read
  from the scanned figure, Dec. 8, 2026.)
- Poor fit: the handbook's blast data are for inert material shattered by a nearby
  charge. Here the lead azide *is* the explosive. It breaks down into lead and nitrogen
  at high temperature, and much of the lead likely condenses into fine fume.
- **20% (the middle case until Nov. 24, now replaced by the Army's 0.26):** section 4.1,
  footnote 2 to "Shock Effects" (p. 4-4). The footnote says that the handbook's method
  does not cover high-explosive detonations of nuclear weapons or their assemblies. In
  these, mass ratios can be "much less than 1". It also says that "an estimate of 20% of
  weapon metal released as respirable particles has precedent as a general upper bound
  for such events. However, specific configuration studies also support respirable
  releases in the range of 1% to 10% of the metal."

  Here the mass ratio is about 1.8 (6,900 lb of lead against 3,800 lb TNT equivalent), so
  this is a reference point, not a fit. It is not the same as the handbook's 20% *of the
  TNT-equivalent mass* for powders in open air (p. 4-7). Here, that is about 11% of the
  lead.
- **Not found:** the site once said past tests ranged "from under 1% to about 22%". That
  range is not in the handbook (its 22% is concrete mass lost on heating), and the site no
  longer uses it.

### EPA AP-42 Chapter 15 (ordnance detonation tests)

These are Army and EPA emission tests of real ordnance. The testers set off batches of 5
to 30 items (5 to 25 in EO 07; 27 or 30 M15 caps in EO 11). They used a sealed test
chamber of about 2,400 ft³ at Aberdeen Proving Ground. They sampled the air for
particulate (TSP, PM-10, PM-2.5) and metals (lead by a modified 40 CFR 50 Appendix G
method). The reports give factors per item and per pound of net explosive weight (NEW).
The blasting-cap sections are still drafts.

MACTEC Federal Programs prepared the reports for the U.S. Army Environmental Command, and
EPA reviewed them. This project checked every figure in the table below against EO 07
(Tables 2 and A1 to A6) and EO 11 (Tables 2 and A7, for the M15) on Dec. 8, 2026. It
calculated the shares of TSP from the per-item factors.

Blasting caps (report EO 07, Feb 2008; M15 from EO 11, Oct 2008):

| Item | NEW per item (lb) | Lead (lb/item) | Lead (lb per lb NEW) | Lead share of TSP | PM-10 / TSP | PM-2.5 / TSP |
|---|---|---|---|---|---|---|
| M6 electric cap | 0.00292 | 1.5e-4 | 0.051 | 37% | 98% | 59% |
| M7 non-electric cap | 0.00276 | 2.6e-4 | 0.095 | 51% | 96% | 67% |
| M11 cap, 30-ft shock tube | 0.00273 | 1.3e-4 | 0.048 | 27% | 96% | 60% |
| M12 cap, 500-ft shock tube | 0.00618 | 5.3e-5 | 0.0086 | 21% | 88% | 48% |
| M13 cap, 1,000-ft shock tube | 0.0111 | 5.5e-5 | 0.0050 | 20% | 93% | 59% |
| M14 time-delay cap | 0.0259 | 3.8e-5 | 0.0015 | 2% | 100% | 100% |
| M15 time-delay cap | 0.00406 | 1.8e-4 | 0.043 | 47% | 97% | 71% |

Fuzes, for comparison (more metal from other parts): M557 point-detonating fuze 0.0057 lb
lead per lb NEW, M739A1 0.0022 (both EO 05), M582 MTSQ fuze 0.0094 (EO 07).

What this means for the model:

1. **The airborne lead is almost all breathable.** 96–98% of the dust from the plain caps
   was PM-10 and about 60–70% was PM-2.5, and lead was a large share of that dust. The
   earlier `20-percent` case put 80% of the lead in coarse 30 and 100 µm pieces. The
   tests show that almost no coarse dust stays airborne. The new cases put all airborne
   lead in fume sizes.
2. **About 7% or more of the lead got airborne.** A cap of pure lead azide holds 0.711 lb
   of lead per lb NEW. Measured lead of 0.048–0.095 lb per lb NEW for the plain caps (M6,
   M7, M11) means that at least 6.7–13% of their lead got airborne (6.7% for the M11, 7.2%
   for the M6, 13% for the M7). Real caps hold other explosives too, so the true share is
   higher. The reports don't give each cap's lead azide content, so how much higher is
   unknown. The low case uses 7%.
3. **Caveats.** The testers set off the caps in the open inside a chamber. Earth-covered
   charges should trap more lead in the crater and soil. Some measured lead may come from
   parts other than lead azide. Tests of 5 to 30 small items may not scale to 9,700 lb.

## Threat-zone levels: research notes

The map's "Levels of concern" view starts on lead deposited on the ground, because EPA's
cleanup levels are for lead on surfaces. The air levels are still there in the zone menu.

**Ground (default).** EPA dust-lead action levels, 40 CFR 745.227(e)(8)(viii), in force
from Jan. 12, 2026 (they replaced 10, 100 and 400 µg/ft²):

| Zone | Level | What it is |
|---|---|---|
| Yellow | 5 µg/ft² (53.8 µg/m²) | floors |
| Orange | 40 µg/ft² (431 µg/m²) | interior window sills |
| Red | 100 µg/ft² (1,076 µg/m²) | window troughs |

These are for indoor dust measured by wipe tests, so they are only a rough comparison for
lead that falls outdoors. The page says so under the zone table. The U.S./metric switch
shows them in µg/ft² or µg/m².

**Air.** The map compares the highest 60-minute average against these levels:

| Zone | Level | What it is |
|---|---|---|
| Yellow | 0.15 µg/m³ | lead NAAQS (rolling 3-month average; set 2008, kept 2016) |
| Orange | 1.5 µg/m³ | the 1978 lead NAAQS (quarterly average) |
| Red | 32 µg/m³ | DOE PAC-1 for lead, 60 minutes |

The NAAQS levels are long-term averages, so an hour above them is not a violation.

DOE Protective Action Criteria come from the DOE PAC/TEEL database
(https://emhub1.energy.gov/pacteel). The values below come from the
export (`PacData.xlsx`, last modified Dec. 3, 2025), which is available from that site. Lead entries, in mg/m³:

| Substance | CASRN | PAC-1 | PAC-2 | PAC-3 |
|---|---|---|---|---|
| Lead | 7439-92-1 | 0.032 | 120 | 700 |
| Lead oxide (PbO) | 1317-36-8 | 0.034 (0.032 as lead) | 130 | 750 |
| Lead azide | 13424-46-9 | not listed | | |

- PAC-1 is for mild, short-lived effects. PAC-2 is for serious or lasting harm, and PAC-3
  is for danger to life. All are 60-minute levels.
- NOAA's CAMEO Chemicals page for lead (https://cameochemicals.noaa.gov/report?key=CH16140)
  lists PAC-1 as 0.15 mg/m³, citing "DOE, 2024". That doesn't match the DOE database,
  which is the primary source, so the map uses 0.032 mg/m³.
- Highest modeled air levels (any blast time, Monday forecast): 60-minute average 73, 210
  and 578 µg/m³ for the low, middle and high cases. In all three, the air level crosses
  PAC-1 near the plant. It never reaches PAC-2 (120,000 µg/m³). That's why the air zones
  use the NAAQS levels for yellow and orange rather than PAC-2 and PAC-3.

Other sources: EPA NAAQS table (https://www.epa.gov/criteria-air-pollutants/naaqs-table),
40 CFR 745.227 (https://www.ecfr.gov/current/title-40/part-745/section-745.227), and the
Nov. 12, 2024 Federal Register rule
(https://www.federalregister.gov/documents/2024/11/12/2024-25070/reconsideration-of-the-dust-lead-hazard-standards-and-dust-lead-post-abatement-clearance-levels).

## Release-case sources

- DOE-HDBK-3010-94 Volume I (reaffirmed 2013): https://www.energy.gov/sites/default/files/2026-04/DOE-HDBK-3010_V1_Reaffirm_2013.pdf
  (DOE's entry: https://www.energy.gov/ehss/articles/doe-hdbk-3010-94-volume-i-reaffirmed-2013;
  the pages cited above are the same in this copy)
- Steindler and Seefeldt (1980), Argonne preprint: https://www.osti.gov/biblio/6350910
  (pp. 1165–1174 of the proceedings, vol. 2: https://www.osti.gov/biblio/6320108)
- AP-42 Chapter 15 sections, each marked final or draft (15.9, blasting caps, is a July 2009 draft): https://www.epa.gov/air-emissions-factors-and-quantification/ap-42-fifth-edition-volume-i-chapter-15-ordnance-1
- AP-42 Chapter 15 test reports: https://www.epa.gov/air-emissions-factors-and-quantification/ap-42-fifth-edition-volume-i-chapter-15-ordnance
- AP-42 Section 15.9 draft (July 2009), blasting caps, demolition charges and detonators: https://www.epa.gov/sites/default/files/2020-11/documents/d15s09_jul09.pdf
- AP-42 Ch. 15 background, EO 07 blasting caps (Feb 2008 draft): https://www.epa.gov/sites/default/files/2020-11/documents/b15_eo7_draft_feb08.pdf
- AP-42 Ch. 15 background, EO 05 fuzes and incendiaries: https://www.epa.gov/sites/default/files/2020-11/documents/b15_eo5.pdf
- AP-42 Ch. 15 background, EO 11 incl. M15 cap (Oct 2008 draft): https://www.epa.gov/sites/default/files/2020-11/documents/b15_eo11_draft102008.pdf
- AP-42 Section 15.8 draft, signals and simulators: https://gaftp.epa.gov/ap42/ch15/s08/draft/d15s08.pdf

## Plant history: published sources

This project read these sources in full on Nov. 25, 2026. None of these looks at airborne
lead off the plant. The off-site health reviews cover explosives (RDX, HMX) and nitrate
in water.

- **EPA, NPL Site Narrative for Iowa Army Ammunition Plant** (proposed July 14, 1989; listed
  Aug. 30, 1990), https://semspub.epa.gov/src/document/07/30296138. 19,127 acres; wastes
  included "lead-containing sludges" and "ashes from incineration and open burning of
  explosives"; 1984 tests found "RDX, TNT, and lead in creek sediments" of Brush Creek.
- **ATSDR, Public Health Assessment, Iowa Army Ammunition Plant** (cited by ATSDR as 1999;
  archived at https://webarchive.library.unt.edu/eot2008/20090506010334/http://www.atsdr.cdc.gov/hac/pha/iowaarmy/iaa_toc.html).
  The plant has used "explosive materials and lead-based initiating compounds" since 1941.
  "From 1968 to 1972, lead azide and gun powder were burned" at the North Burn Pads, where
  soil still held 5,930 ppm lead at 3 ft (since removed). Soil and sediment: "no public
  health hazards"; groundwater: "no apparent public health hazard" past, none now. The air
  pathway is not evaluated.
- **ATSDR, Letter Health Consultation, Sept. 19, 2013**,
  https://www.atsdr.cdc.gov/hac/pha/iowaarmyammunitionplant/iowaarmyammunitionplantlhc09192013_508.pdf.
  Off-site RDX and HMX "not harmful"; one well over the nitrate standard. Lead not evaluated.
- **EPA Region 7, Hazardous Waste Management Permit, final September 2018** (RCRA ID
  IA7213820445), https://www.epa.gov/system/files/documents/2025-05/iowa-army-ammunition-plant.pdf.
  Routine open burning (140 lb/h) and open detonation (100 lb/h in condition VI.E.2; 60 lb/h
  in EPA's response to comments) with weather limits like the emergency permit's, including no
  detonation "during an inversion." No mention of lead azide.
- **Army and EPA, Proposed Plan for Operable Unit 11, April 2026**,
  https://iaaaprestoration.com/wp-content/uploads/11005-PP-OU11_Proposed_Plan_Final-APR2026.pdf.
  No further action for 27 sites in 22 areas; 19,011 acres. Building 600-86, a laboratory from
  1941 to 1986, analyzed "primer mixes containing lead azide"; Line 6 made primers and
  detonators until 1992; Line 7 was the "primer line" until about 1970.
