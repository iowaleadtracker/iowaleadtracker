"""Staged Wednesday to Friday maps: same model, other days, GFS and ECMWF only.

This module makes a set of maps at a hard-to-guess address on the main site, for people
who have the link. The maps model blasts on Wednesday, Nov. 25, Thursday, Nov. 26 and
Friday, Nov. 27, 2026, at 8:30, 9:00 and 9:30 a.m. (Wednesday also at 10 and 11 a.m. and
noon). They cover all four release cases, with only the GFS and ECMWF forecasts (GFS
shown, ECMWF in the weather-model spread).

These maps are not private. Nothing on the site links here, the pages are noindex, and the
build leaves the folder out of the sitemap, robots.txt and llms.txt. The GitHub Pages
mirror carries it at the same address. This repository is public, so anyone who reads it
can find the address.

The forecasts go in their own file (``met_cache/staged_forecasts.json``), so the hourly
refresh of the public maps never touches them. Only the hand-started "Refresh staged
forecast" workflow (``tools/refresh_forecast.py --staged``) downloads them, and it proposes
them as a pull request. Until that file exists, the build makes no staged maps.

Run ``python staged.py --build`` to build only these maps (it downloads the forecasts if
the file is missing). Or let ``make_map_picker.py --build`` build them with the rest.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
#: The folder on the site. Hard to guess, but committed to a public repository.
DIR_NAME = "s-d8ac68fd00"
SITE = HERE / "outputs" / "site"
OUT = SITE / DIR_NAME
MAPS = OUT / "maps"
CACHE = HERE / "met_cache" / "staged_forecasts.json"
TZ = ZoneInfo("America/Chicago")
#: Wednesday (the Army's announced date, Nov. 22) through Friday.
DAYS = ["2026-11-25", "2026-11-26", "2026-11-27"]
TIMES = ["08:30", "09:00", "09:30"]  # every day has these (the main site kept 9:00 only)
#: The case this page opens on: the most conservative, as before the blast. The main site
#: opens on the low case since Nov. 26, but these forecasts from before the blast don't.
DEFAULT_CASE = "permit"
#: Later blast times for some days only: Wednesday's, in case the Army moves the blast later
#: than 9 a.m. (maintainer's choice, Nov. 25). Each start hour costs its own forecast download.
EXTRA_TIMES = {"2026-11-25": ["10:00", "11:00", "12:00"]}
NOON_HM = 12
DEFAULT_DAY = DAYS[0]
DEFAULT_TIME = "09:00"  # make_map_picker.DEFAULT
#: The first model is shown; the other makes up the weather-model spread.
WEATHER = "gfs_global,ecmwf_ifs025"  # the GFS alone (see make_map_picker.WEATHER)
MODELS_TEXT = "GFS and ECMWF only (GFS shown; ECMWF in the weather-model spread)"

UNOFFICIAL = "This is an unofficial estimate, not from the Army or any government agency."
NOT_SAFE = "Don't use it to decide if you're safe."
#: When the blasts could happen: the government's Nov. 22 court filing ({url}), then the
#: Army's announcement later that day ({army}).
WHEN_HTML = (
    "The Army carried out the detonation on Wednesday morning, Nov. 25. This page keeps the "
    "Thursday and Friday runs for reference only. The Army first planned the detonation for "
    'Monday, Nov. 23. In a <a href="{url}">court filing on Nov. 22</a>, the government said '
    "the Army postponed it to Tuesday, Nov. 24. Later that day, "
    '<a href="{army}">the Army said</a> that the new date was Wednesday, Nov. 25. On Monday, '
    'Nov. 23, <a href="{trump}">President Trump said</a> he ordered the military not to '
    "proceed until the Eighth Circuit agrees and Governor-elect Rob Sand agrees to the "
    'operation. Later that day, <a href="{ruling}">the 8th Circuit cleared the way</a> for '
    'the detonation. That evening, <a href="{secarmy}">the Acting Secretary of the Army '
    "said</a> that the detonation was still on schedule for Wednesday morning. On Nov. 24, a "
    "FEMA emergency alert set it for 9 a.m. Wednesday."
)


#: The picker page's styles (plain, so the page needs nothing from outside).
CSS = """
  :root { color-scheme: light dark; --bg: #fff; --ink: #1d1d1b; --muted: #555;
    --warn: #fde8c8; }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #1d1d1b; --ink: #f2f2f0; --muted: #b8b8b4; } }
  body { margin: 0; font: 15px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--ink); }
  header { padding: 10px 16px; }
  h1 { font-size: 18px; margin: 0 0 6px; }
  .warn { background: var(--warn); color: #1d1d1b; padding: 8px 12px; border-radius: 6px;
    margin: 6px 0; }
  .about { color: var(--muted); font-size: 13.5px; margin: 6px 0; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center;
    margin: 8px 0 4px; }
  select, button { font: inherit; padding: 4px 8px; }
  iframe { display: block; width: 100%; border: 0; height: calc(100svh - 230px);
    min-height: 480px; }
"""


def map_name(day: str, case: str, t: str) -> str:
    """Return the file name of one map, e.g. ``2026-11-25-permit-1200.html``."""
    return f"{day}-{case}-{t.replace(':', '')}.html"


def day_label(day: str) -> str:
    """Return a day as 'Wednesday, Nov. 25, 2026'."""
    import make_map_picker as site  # noqa: PLC0415 - avoids a circular import

    d = dt.date.fromisoformat(day)
    month = site.AP_MONTHS.get(d.strftime("%B"), d.strftime("%B"))
    return f"{d.strftime('%A')}, {month} {d.day}, {d.year}"


def model_args() -> list[str]:
    """Return the public maps' model settings with this run's weather models and file."""
    import make_map_picker as site  # noqa: PLC0415

    args = list(site.MODEL_ARGS)
    args[args.index("--weather-model") + 1] = WEATHER
    args[args.index("--met-cache") + 1] = str(CACHE)
    return args


def build() -> None:
    """Run the model for every day, case and time (downloads only if CACHE is missing).

    With CACHE saved, the runs go in parallel and skip times that it lacks
    (make_map_picker.run_maps). Without it, the first run downloads alone. Then run_maps
    downloads one run per start hour and runs the rest in parallel.
    """
    import make_map_picker as site  # noqa: PLC0415

    MAPS.mkdir(parents=True, exist_ok=True)
    py = site.find_python()
    sky = site.sky_grid_args()
    saved = CACHE.exists()
    temperature = site.temperature_args(CACHE)  # before any download fills CACHE
    jobs = [
        (day, case, release_case, name, t)
        for day in DAYS
        for case, release_case, name in site.CASES
        for t in times_for(day)
    ]

    def run(job: tuple[str, str, str, str, str]) -> site.Run:
        day, case, release_case, name, t = job
        # The forecast time is known only after the first download fills CACHE.
        pulled = site.retrieved_at(CACHE) if CACHE.exists() else None
        as_of = ("--as-of", pulled.isoformat()) if pulled else ()
        forecast = f", forecast from {site.pulled_label(pulled)}" if pulled else ""
        note = (
            f"{name} case, blast {day_label(day)}, {site.label(t)} CST{forecast}, "
            "GFS and ECMWF only"
        )
        out = MAPS / map_name(day, case, t)
        cmd = [
            py,
            str(site.TOOL / "puff_dispersal.py"),
            *("--lat", str(site.LAT)),
            *("--lon", str(site.LON)),
            *("--time", f"{day}T{t}-06:00"),
            *("--release-case", release_case),
            *model_args(),
            *temperature,
            *as_of,
            *sky,
            *("--home-url", site.SITE_URL),
            *site.plant_boundary(),
            *("--legend-note", note),
            *("-o", str(out)),
        ]
        return site.Run(f"staged {day} {case} {t}", cmd, out)

    if saved:
        skipped = site.run_maps([run(j) for j in jobs], saved=True)
        if skipped:
            print(f"skipped {len(skipped)} staged maps without saved forecasts")
    else:  # the first run downloads alone; the rest get --as-of from that pull
        first = run(jobs[0])
        site.run_maps([first], saved=False)
        rest = [run(j) for j in jobs[1:]]
        site.run_maps(rest, saved=False, downloaded=[site.start_hour(first)])


def times_for(day: str) -> list[str]:
    """Return the blast times modeled on ``day``: TIMES, then any EXTRA_TIMES."""
    return TIMES + EXTRA_TIMES.get(day, [])


def times_words(days: dict[str, list[str]]) -> str:
    """Say when the built maps' blasts are: 'at 8:30, 9:00 and 9:30 a.m. (Wednesday also ...)'.

    ``days`` maps each shown day to its built times, so that the text doesn't promise a
    later time without built maps (no saved forecast for that hour yet).
    """
    import forecast_summary as fs  # noqa: PLC0415

    later = {d: [t for t in ts if t not in TIMES] for d, ts in days.items()}
    extra = [f"{day_label(d).split(',')[0]} also at {spoken(ts)}" for d, ts in later.items() if ts]
    return fs.WINDOW_HOURLY + (f" ({'; '.join(extra)})" if extra else "")


def spoken(times: list[str]) -> str:
    """Return ['10:00', '11:00', '12:00'] as '10 and 11 a.m. and noon'."""
    groups: list[tuple[str, list[str]]] = []  # (a.m. / p.m. / noon, clock times)
    for t in times:
        h, m = map(int, t.split(":"))
        part = "noon" if (h, m) == (NOON_HM, 0) else "a.m." if h < NOON_HM else "p.m."
        clock = f"{(h - 1) % 12 + 1}" + (f":{m:02d}" if m else "")
        if groups and groups[-1][0] == part != "noon":
            groups[-1][1].append(clock)
        else:
            groups.append((part, [clock]))
    words = ["noon" if part == "noon" else f"{and_list(clocks)} {part}" for part, clocks in groups]
    return " and ".join(words)


def and_list(items: list[str]) -> str:
    """Return ['a', 'b', 'c'] as 'a, b and c'."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def complete_times(day: str) -> list[str]:
    """Return the blast times on ``day`` with a map for every case."""
    import make_map_picker as site  # noqa: PLC0415

    return [
        t
        for t in times_for(day)
        if all((MAPS / map_name(day, c, t)).exists() for c, _, _ in site.CASES)
    ]


def page_html(built_txt: str, got_txt: str, days: dict[str, list[str]]) -> str:
    """Return the picker page for the staged maps."""
    import forecast_summary as fs  # noqa: PLC0415
    import make_map_picker as site  # noqa: PLC0415

    files = {
        f"{day}-{c}-{t.replace(':', '')}": f"maps/{map_name(day, c, t)}"
        for day, times in days.items()
        for c, _, _ in site.CASES
        for t in times
    }
    day_opts = "".join(
        f'<option value="{d}"{" selected" if d == DEFAULT_DAY else ""}>{day_label(d)}</option>'
        for d in days
    )
    # The time menu lists the chosen day's times (TIMES_BY_DAY in the page's script), so a
    # time one day lacks can't leave an old map showing. It starts on the opening day's.
    times_by_day = {d: [[t, site.label(t)] for t in ts] for d, ts in days.items()}
    first_day = DEFAULT_DAY if DEFAULT_DAY in days else next(iter(days))
    time_opts = "".join(
        f'<option value="{t}"{" selected" if t == DEFAULT_TIME else ""}>{site.label(t)}</option>'
        for t in days[first_day]
    )
    case_opts = "".join(
        f'<option value="{c}"{" selected" if c == DEFAULT_CASE else ""}>{n}</option>'
        for c, _, n in site.CASES
    )
    labels = [day_label(d) for d in days]
    day_list = labels[0] if len(labels) == 1 else "; ".join(labels[:-1]) + "; and " + labels[-1]
    when = WHEN_HTML.format(
        url=html.escape(fs.RESPONSE_URL),
        army=html.escape(fs.ARMY_WED_URL),
        trump=html.escape(fs.TRUMP_URL),
        ruling=html.escape(fs.RULING_URL),
        secarmy=html.escape(fs.SECARMY_URL),
    )
    return f"""<!doctype html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>{site.SITE_NAME}: Wednesday to Friday runs</title>
<style>{CSS}</style>
</head>
<body>
<header>
  <h1>{site.SITE_NAME}: Wednesday to Friday runs</h1>
  <p class="warn" role="note"><b>{UNOFFICIAL} {NOT_SAFE}</b> Follow official instructions.</p>
  <p class="about">These maps model blasts on {day_list}, {times_words(days)}, with
    {MODELS_TEXT}. {when} Forecasts this far ahead change more, and they are less certain
    than the main site&rsquo;s. Weather forecast from {html.escape(got_txt)}. Last updated
    {html.escape(built_txt)}. Main site, summary and sources:
    <a href="{site.SITE_URL}">{site.SITE_URL.removeprefix("https://").rstrip("/")}</a>.</p>
  <div class="controls">
    <label>Day <select id="d">{day_opts}</select></label>
    <label>Blast time (CST) <select id="t">{time_opts}</select></label>
    <button id="prev" type="button">&lsaquo; Earlier</button>
    <button id="next" type="button">Later &rsaquo;</button>
    <label>Lead in the air <select id="c">{case_opts}</select></label>
  </div>
</header>
<iframe id="map" title="Map of where lead from the blast possibly traveled and settled"></iframe>
<script>
const FILES = {json.dumps(files)};
const TIMES_BY_DAY = {json.dumps(times_by_day)};
const $ = (id) => document.getElementById(id);
function fillTimes() {{
  // Keep the chosen time if the new day has it, else the latest time it has before it.
  const s = $("t"); const want = s.value; const ts = TIMES_BY_DAY[$("d").value] || [];
  s.innerHTML = "";
  let pick = 0;
  ts.forEach(([v, label], i) => {{
    s.add(new Option(label, v));
    if (v <= want) pick = i;
  }});
  s.selectedIndex = pick;
}}
// One map at a time: Safari can drop a src set while the frame still loads the last one.
// While a map loads, keep the latest choice, and load it when the frame is done (or after
// 10 s if it never reports back). The same URL does nothing.
let frameBusy = 0, frameNext = "";
function setFrame(url) {{
  const frame = $("map");
  if (url === frame.getAttribute("src")) {{ frameNext = ""; return; }}
  if (frameBusy) {{ frameNext = url; return; }}
  frameBusy = setTimeout(frameDone, 10000);
  frame.src = url;
}}
function frameDone() {{
  clearTimeout(frameBusy); frameBusy = 0;
  if (frameNext) {{ const u = frameNext; frameNext = ""; setFrame(u); }}
}}
$("map").addEventListener("load", frameDone);
function show() {{
  const key = $("d").value + "-" + $("c").value + "-" + $("t").value.replace(":", "");
  if (FILES[key]) setFrame(FILES[key]);
}}
function step(k) {{
  const s = $("t"); const i = s.selectedIndex + k;
  if (i >= 0 && i < s.options.length) {{ s.selectedIndex = i; show(); }}
}}
$("d").addEventListener("change", () => {{ fillTimes(); show(); }});
for (const id of ["t", "c"]) $(id).addEventListener("change", show);
$("prev").addEventListener("click", () => step(-1));
$("next").addEventListener("click", () => step(1));
fillTimes();  // the browser may restore another day on reload
show();
</script>
</body>
</html>
"""  # noqa: S608 - HTML (its <select> menus), not SQL


def write_pages() -> int:
    """Write the picker page for the built maps; return the number of maps (0: none)."""
    import make_map_picker as site  # noqa: PLC0415

    days = {d: complete_times(d) for d in DAYS}
    days = {d: ts for d, ts in days.items() if ts}
    if not days:
        if OUT.exists():
            shutil.rmtree(OUT)
        return 0
    for mp in MAPS.glob("*.html"):  # maps that open on their own stay out of search results
        txt = mp.read_text(encoding="utf-8")
        if 'name="robots"' not in txt:
            mp.write_text(
                txt.replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1),
                encoding="utf-8",
            )
    got = site.retrieved_at(CACHE)
    built_txt = site.fmt_time(dt.datetime.now(TZ))
    page = page_html(built_txt, site.fmt_time(got) if got else "unknown", days)
    (OUT / "index.html").write_text(page, encoding="utf-8")
    return sum(len(ts) for ts in days.values()) * len(site.CASES)


def links_to_staged(text: str) -> bool:
    """Say whether public text mentions the staged folder."""
    return re.search(re.escape(DIR_NAME), text) is not None


def main(argv: list[str] | None = None) -> None:
    """Build (optionally) and write the staged maps."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", action="store_true", help="run the model first")
    a = ap.parse_args(argv)
    if a.build:
        build()
    n = write_pages()
    print(f"wrote {n} staged maps to {OUT}" if n else "no staged maps built")


if __name__ == "__main__":
    main()
