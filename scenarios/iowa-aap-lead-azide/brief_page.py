"""The public page of the monitor-placement brief, built from the brief's own README.

The brief (``postmortem/monitor-placement-brief/README.md``) is the one source of the
text: this module turns it into ``monitor-placement/index.html`` in the built site, in the
landing page's type and colors, so the page can't drift from the README. It reads a small,
fixed subset of Markdown, the subset that README uses: headings, paragraphs, bold, italic,
code, links, bare web addresses, lists, tables, one block quote, fenced code and images.
Anything else stops the build, so that you notice a README change that this module can't
show.

The page follows the site's rules: it opens with the unofficial warning, loads nothing from
another site (the content security policy allows none), and links to the map.
"""

from __future__ import annotations

import html
import json
import posixpath
import re
import shutil
from contextvars import ContextVar
from pathlib import Path
from string import Template

import site_style
from forecast_summary import OFFICIAL_HTML
from works_cited import (
    ANALYSIS_FOLDER,
    ANALYSIS_FOLDER_URL,
    ANALYSIS_PATH,
    CONTACT_EMAIL,
    PLUME_FOLDER,
    PLUME_PATH,
    SOURCE_URL,
)

HERE = Path(__file__).resolve().parent
BRIEF = HERE / "postmortem" / "monitor-placement-brief"
README = BRIEF / "README.md"
#: The page's folder in the site, and so its address.
SLUG = ANALYSIS_PATH.strip("/")
#: The map as the page shows it (a smaller copy of the README's PNG; brief.py writes both).
MAP_FILE = "monitor_placement_map.jpg"
MAP_SIZE = (1760, 1376)  # pixels, for the page to reserve the space
#: The side-by-side viewer: where it goes in the README, its pictures (brief_runs.py draws
#: them and lists them in RUNS_LIST), their size in pixels, and the two shown at first.
VIEWER_MARK = "<!-- viewer:runs -->"
RUNS_LIST = "runs.json"
RUN_SIZE = (900, 1065)
RUN_START = ("tracker-forecast-251", "tracker-analyzed-251")
RUN_COUNT = 12
#: The viewer's rows: one model on one weather. Its columns are the cloud tops.
RUN_MODELS = {"tracker": "Tracker", "hysplit": "HYSPLIT"}
RUN_WEATHER = {"forecast": "forecast", "analyzed": "analyzed weather"}
#: Show the picture whose place among the pictures matches the chosen button's among the buttons.
RUNS_CSS = (
    ",\n".join(
        f"  .runs input:nth-of-type({n}):checked ~ figure:nth-of-type({n})"
        for n in range(1, RUN_COUNT + 1)
    )
    + " { display: block; }"
)
REPO_FOLDER = ANALYSIS_FOLDER
SOURCE_FOLDER_URL = ANALYSIS_FOLDER_URL
#: The repository folder that a page's relative links start from. The plume-direction page
#: (plume_page.py) reads its README with this module, from its own folder.
LINK_FOLDER: ContextVar[str] = ContextVar("LINK_FOLDER", default=REPO_FOLDER)
#: The READMEs that the site shows as pages. A link to one of them goes to its page.
PAGES = {f"{ANALYSIS_FOLDER}/README.md": ANALYSIS_PATH, f"{PLUME_FOLDER}/README.md": PLUME_PATH}
DESCRIPTION = (
    "This is a preliminary, unofficial analysis. EPA's four continuous lead monitors "
    "(AS01-AS04) for the Nov. 25, 2026 detonation at the Iowa Army Ammunition Plant sat along "
    "the forecast path. Reruns on three analyses of the weather put the modeled cloud's path "
    "south of them. On two, the nearest monitor is still inside the cloud. These are model "
    "estimates, not measurements."
)
WARNING = (
    "<b>This is an unofficial estimate, not from the Army or any government agency. "
    "Don't use it to decide if you're safe.</b> Follow official instructions."
)
FAQ_HEADING = "Questions and answers"
_FENCE = "```"
_URL = re.compile(r"https?://[^\s<>]+")
_LIST = re.compile(r"^(-|\d+\.) +")
_STASH = "\x00{}\x00"

PAGE = Template("""<!doctype html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>$title · $site_name</title>
<meta name="description" content="$description">
<meta name="robots" content="index, follow">
<link rel="canonical" href="$url">
<meta name="theme-color" content="#1f2933">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="$site_name">
<meta property="og:title" content="$title">
<meta property="og:description" content="$description">
<meta property="og:url" content="$url">
<meta property="og:locale" content="en_US">
<meta property="og:image" content="$url$map_file">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="$title">
<meta name="twitter:description" content="$description">
<style>
$base_css
  header .site { margin: 0; font-size: 16px; font-weight: 700; }
  header .site a { color: inherit; text-decoration: none; }
  header .back { margin-left: auto; color: var(--sky); font-size: 13px; }
  header .official { margin: 0; flex-basis: 100%; color: var(--paper); font-size: 12.5px;
                     line-height: 1.4; }
  header .official b { color: #fff; }
  header .official a { color: var(--sky); }
  .doc h1 { font-size: 24px; line-height: 1.25; margin: 0 0 8px; }
  .doc h2 { font-size: 20px; margin: 28px 0 8px; }
  .doc ul, .doc ol { margin: 0 0 10px; padding-left: 1.4em; }
  .doc li { margin: 0 0 5px; }
  .doc .caveat { background: var(--peach); padding: 8px 12px; border-radius: 6px;
                 margin: 0 0 14px; }
  .doc .caveat p:last-child { margin-bottom: 0; }
  .doc .cap, .doc figcaption { color: var(--gray); font-size: 12.5px; }
  .doc code { font: 12.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
              background: var(--mist); padding: 1px 4px; border-radius: 3px;
              overflow-wrap: anywhere; }
  .runs { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 10px 0 14px; }
  .runs fieldset { border: 0; margin: 0; padding: 0; min-width: 0; }
  .runs legend { font-weight: 600; font-size: 13.5px; padding: 0 0 4px; }
  .runs .pick { display: grid; grid-template-columns: max-content repeat(3, minmax(0, 1fr));
                gap: 5px 6px; align-items: center; position: relative; }
  .runs .h { font-size: 12.5px; }
  .runs .h.top { text-align: center; color: var(--gray); }
  .runs .vh { position: absolute; width: 1px; height: 1px; overflow: hidden;
              clip-path: inset(50%); white-space: nowrap; }
  .runs input { position: absolute; opacity: 0; width: 1px; height: 1px; }
  .runs label { display: block; padding: 5px 4px; font-size: 12.5px; text-align: center;
                min-height: 24px; box-sizing: border-box;
                border: 1px solid var(--silver); border-radius: 12px; cursor: pointer; }
  .runs input:checked + label { background: var(--blue); border-color: var(--blue); color: #fff; }
  .runs input:focus-visible + label { outline: 2px solid var(--blue); outline-offset: 2px; }
  .doc .runs figure.run { display: none; margin: 6px 0 0; grid-column: 1 / -1; }
$runs_css
  @media (max-width: 600px) { .runs { grid-template-columns: 1fr; } }
  .doc pre { background: var(--mist); padding: 10px 12px; border-radius: 6px; overflow-x: auto; }
  .doc pre code { background: none; padding: 0; overflow-wrap: normal; }
  .doc figure { margin: 6px 0 14px; }
  .doc figure img { display: block; width: 100%; height: auto; border: 1px solid var(--silver);
                    border-radius: 6px; background: #fff; }
  .doc figcaption { margin-top: 6px; }
  .doc h2, .doc h3 { scroll-margin-top: 12px; }
  footer { max-width: 46rem; margin: 0 auto; padding: 0 16px 48px; color: var(--gray);
           font-size: 12.5px; line-height: 1.5; }
  footer a { color: var(--blue); }
  @media (max-width: 600px) {
    .doc h1 { font-size: 21px; }
  }
</style></head><body>
<header>
  <div class="title"><p class="site"><a href="/">$site_name</a></p>
    <p>Preliminary analysis</p></div>
  <a class="back" href="/">&lsaquo; Back to the map</a>
  <p class="warn" role="note">$warning</p>
  <p class="official" role="note">$official</p>
</header>
<main class="doc">
$body
</main>
<footer>
  <p>No warranty. Last updated $built_txt. The text, the code, and the data behind this page
    are public on <a href="$source_folder" rel="noopener">GitHub</a>, free to check, run, and
    improve. Questions or corrections:
    <a href="mailto:$contact">$contact</a>.</p>
  <p><a href="/">Go to the $site_name map</a></p>
</footer>
</body></html>
""")


def _slug(text: str) -> str:
    """Return a heading's anchor: lowercase words joined by hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _typeset(text: str) -> str:
    """Escape running text and give it the page's quotes and apostrophes."""
    text = html.escape(text, quote=False)
    text = re.sub(r"(?<=[\w.,?!%°)\x00])\"", "\u201d", text)  # closing double quote
    text = text.replace('"', "\u201c")  # the rest open
    return text.replace("'", "\u2019")


def _href(target: str) -> str:
    """Return a link target as the page needs it.

    A README that the site shows as a page (``PAGES``) goes to that page. Any other path in
    the repository goes to GitHub. Paths start from ``LINK_FOLDER``.
    """
    if re.match(r"(https?:|mailto:|#|/)", target):
        return target
    path, mark, anchor = target.partition("#")
    full = posixpath.normpath(f"{LINK_FOLDER.get()}/{path}")
    if full in PAGES:
        return PAGES[full] + mark + anchor
    kind = "tree" if path.endswith("/") else "blob"
    return f"{SOURCE_URL}/{kind}/main/{full}{mark}{anchor}"


def inline(text: str) -> str:
    """Return one run of README text as HTML: code, links, bold, italic and addresses."""
    kept: list[str] = []

    def stash(markup: str) -> str:
        kept.append(markup)
        return _STASH.format(len(kept) - 1)

    def link(m: re.Match[str]) -> str:
        href = html.escape(_href(m.group(2)))
        rel = ' rel="noopener"' if href.startswith("http") else ""
        return stash(f'<a href="{href}"{rel}>{inline(m.group(1))}</a>')

    def bare(m: re.Match[str]) -> str:
        url = m.group(0).rstrip(".,;)")
        rest = m.group(0)[len(url) :]
        shown = html.escape(url)
        return stash(f'<a href="{shown}" rel="noopener">{shown}</a>') + rest

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"`([^`]+)`", lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"), text)
    text = _URL.sub(bare, text)
    text = _typeset(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    if "*" in text or "](" in text:
        msg = f"brief page: Markdown this page can't show, in: {text[:80]!r}"
        raise ValueError(msg)
    return re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], text)


#: The page sets tables with this many columns or more in smaller type, so that the last
#: column stays in view.
WIDE_COLUMNS = 9


def _table(rows: list[str]) -> str:
    """Return a Markdown table as HTML, in a wrapper that scrolls on phones."""
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head, body = cells[0], cells[2:]
    kind = "tablewrap wide" if len(head) >= WIDE_COLUMNS else "tablewrap"
    out = [f'<div class="{kind}" tabindex="0" role="region" aria-label="Table"><table><thead><tr>']
    out += [f"<th>{inline(c)}</th>" for c in head]
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def _list(lines: list[str]) -> str:
    """Return a Markdown list as HTML. The README indents continuation lines."""
    tag = "ol" if lines[0][0].isdigit() else "ul"
    items: list[str] = []
    for line in lines:
        if _LIST.match(line):
            items.append(_LIST.sub("", line))
        else:
            items[-1] += " " + line.strip()
    return f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>"


def _blocks(text: str) -> list[list[str]]:
    """Split the README into blocks of lines: blank lines and code fences separate them."""
    blocks: list[list[str]] = []
    fenced = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith(_FENCE):
            if not fenced:
                blocks.append([line])
            fenced = not fenced
            if not fenced:
                blocks.append([])
            continue
        if fenced:
            blocks[-1].append(raw)
        elif line == VIEWER_MARK:
            blocks += [[line], []]
        elif not line or line.startswith("<!--"):
            blocks.append([])
        elif blocks and blocks[-1]:
            blocks[-1].append(line)
        else:
            blocks.append([line])
    return [b for b in blocks if b]


def _paragraph(lines: list[str], *, faq: bool) -> str:
    """Return a paragraph. In the questions section a bold first line is the question."""
    if faq and lines[0].startswith("**") and lines[0].endswith("**") and len(lines) > 1:
        question = lines[0].strip("*")
        answer = inline(" ".join(lines[1:]))
        return f'<h3 id="{_slug(question)}">{inline(question)}</h3><p>{answer}</p>'
    text = " ".join(lines)
    caption = text.startswith("*") and text.endswith("*") and not text.startswith("**")
    return f'<p class="cap">{inline(text.strip("*"))}</p>' if caption else f"<p>{inline(text)}</p>"


def _figure(image: re.Match[str], caption: list[str] | None) -> str:
    """Return the map as a figure, with the paragraph after it as its caption."""
    width, height = MAP_SIZE
    alt = html.escape(image.group(1))
    words = inline(" ".join(caption).strip("*")) if caption else ""
    return (
        f'<figure><a href="{MAP_FILE}"><img src="{MAP_FILE}" alt="{alt}" width="{width}" '
        f'height="{height}" decoding="async"></a>'
        f"<figcaption>{words} Select the map to open it full size.</figcaption></figure>"
    )


def _viewer() -> str:
    """Return the side-by-side viewer of the model runs: two sets of buttons, two pictures.

    The page carries no scripts, so each side is a group of radio buttons, and the style
    sheet shows the picture that goes with the one chosen (RUNS_CSS). ``brief_runs.py``
    draws the pictures ahead of time, and a browser fetches one only when the page shows it.
    """
    runs = json.loads((BRIEF / RUNS_LIST).read_text(encoding="utf-8"))
    if len(runs) != RUN_COUNT:
        msg = f"brief page: the viewer's styles are written for {RUN_COUNT} runs, not {len(runs)}"
        raise ValueError(msg)
    width, height = RUN_SIZE
    tops = list(dict.fromkeys(r["key"].rsplit("-", 1)[1] for r in runs))
    heads = '<span class="h">Cloud top</span>' + "".join(
        f'<span class="h top">{top} m</span>' for top in tops
    )
    sides = []
    places = (("a", "Map on the left", RUN_START[0]), ("b", "Map on the right", RUN_START[1]))
    for side, label, start in places:
        cells, figures = [heads], []
        for n, run in enumerate(runs):
            model, weather, top = run["key"].split("-")
            row = f"{RUN_MODELS[model]}, {RUN_WEATHER[weather]}"
            if n % len(tops) == 0:  # a new row: one model on one weather, its tops side by side
                cells.append(f'<span class="h row">{row}</span>')
            ident = f"run-{side}-{run['key']}"
            title = html.escape(run["title"])
            checked = " checked" if run["key"] == start else ""
            cells.append(
                f'<input type="radio" name="run-{side}" id="{ident}"{checked}>'
                f'<label for="{ident}"><span class="vh">{row}, cloud top </span>{top} m</label>'
            )
            figures.append(
                f'<figure class="run"><img src="{run["file"]}" alt="Map: {title}" '
                f'width="{width}" height="{height}" decoding="async" loading="lazy">'
                f"<figcaption>{title}</figcaption></figure>"
            )
        sides.append(
            f'<fieldset><legend>{label}</legend><div class="pick">{"".join(cells + figures)}'
            "</div></fieldset>"
        )
    return f'<div class="runs" id="compare-runs">{"".join(sides)}</div>'


def _heading(line: str) -> tuple[int, str]:
    """Return a heading's level (1 or 2) and its words."""
    marks, _, words = line.partition(" ")
    if marks not in ("#", "##"):
        msg = f"brief page: heading level not handled: {line!r}"
        raise ValueError(msg)
    return len(marks), words


def to_html(text: str) -> tuple[str, str]:
    """Return the README's title and its body as HTML.

    Raises
    ------
    ValueError
        If the README uses Markdown this module doesn't show.
    """
    title = ""
    out: list[str] = []
    faq = False
    blocks = _blocks(text)
    skip = False
    for n, lines in enumerate(blocks):
        if skip:
            skip = False
            continue
        first = lines[0]
        image = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", " ".join(lines))
        if first == VIEWER_MARK:
            out.append(_viewer())
        elif first.startswith(_FENCE):
            out.append(
                '<pre tabindex="0"><code>' + html.escape("\n".join(lines[1:])) + "</code></pre>"
            )
        elif first.startswith("#"):
            level, words = _heading(first)
            title = words if level == 1 else title
            faq = words == FAQ_HEADING
            anchor = "" if level == 1 else f' id="{_slug(words)}"'
            out.append(f"<h{level}{anchor}>{inline(words)}</h{level}>")
        elif first.startswith("|"):
            out.append(_table(lines))
        elif first.startswith(">"):
            inner = "\n".join(line[1:].lstrip() for line in lines)
            out.append(f'<div class="caveat" role="note">{to_html(inner)[1]}</div>')
        elif _LIST.match(first):
            out.append(_list(lines))
        elif image:
            after = blocks[n + 1] if n + 1 < len(blocks) else [""]
            skip = after[0].startswith("*") and not after[0].startswith("**")  # its caption
            out.append(_figure(image, after if skip else None))
        else:
            out.append(_paragraph(lines, faq=faq))
    return title, "\n".join(out)


def page_url(site_url: str) -> str:
    """Return the page's address on the site."""
    return f"{site_url}{SLUG}/"


def render(site_name: str, site_url: str, built_txt: str) -> str:
    """Return the page."""
    title, body = to_html(README.read_text(encoding="utf-8"))
    return PAGE.substitute(
        base_css=site_style.BASE_CSS,
        runs_css=RUNS_CSS.replace(".runs input", ".doc .runs input"),
        title=html.escape(title),
        site_name=site_name,
        description=html.escape(DESCRIPTION),
        url=page_url(site_url),
        map_file=MAP_FILE,
        warning=WARNING,
        official=OFFICIAL_HTML,
        body=body,
        built_txt=built_txt,
        source_folder=SOURCE_FOLDER_URL,
        contact=CONTACT_EMAIL,
    )


def write(site: Path, site_name: str, site_url: str, built_txt: str) -> Path:
    """Write the page and its map into the built site; return the page's path."""
    folder = site / SLUG
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(BRIEF / MAP_FILE, folder / MAP_FILE)
    (folder / "runs").mkdir(exist_ok=True)
    for run in json.loads((BRIEF / RUNS_LIST).read_text(encoding="utf-8")):
        shutil.copyfile(BRIEF / run["file"], folder / run["file"])
    dest = folder / "index.html"
    dest.write_text(render(site_name, site_url, built_txt), encoding="utf-8")
    return dest
