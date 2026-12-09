"""The plume-direction report as one HTML page, built from this folder's README.

The page is a draft for review. It is not part of the site. The site's build
(``make_map_picker.py``) does not make it or copy it, and no page of the site links to it.
It reads the Markdown with the monitor-placement brief's page code (``brief_page.py``). It
uses the site's style sheet, so it looks like the brief's page. It adds third-level
headings and the figures in ``figures/``. It keeps the links to the repository's files
relative, so that they open the files next to the page.

The page loads nothing from another site. Its content security policy allows only its own
style sheet and the figures next to it.
"""

from __future__ import annotations

import html
import re
import struct
import sys
from string import Template
from typing import TYPE_CHECKING
from unittest import mock

import plume_lib as pl

sys.path.insert(0, str(pl.POSTMORTEM.parent))
import brief_page as bp
import site_style
from forecast_summary import OFFICIAL_HTML
from works_cited import CONTACT_EMAIL, SOURCE_URL

if TYPE_CHECKING:
    from pathlib import Path

README = pl.HERE / "README.md"
PAGE_FILE = pl.HERE / "plume_direction.html"
SITE_NAME = "Iowa Lead Tracker"
DRAFT = (
    "<b>Draft for review.</b> This page is not on the site yet. Its numbers and text can "
    "change before it is."
)
FIGURES = "figures/"
PNG_START = b"\x89PNG\r\n\x1a\n"
#: The page loads nothing from another site: only its own styles and the figures next to it.
CSP = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"

PAGE = Template("""<!doctype html><html lang="en-US"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="$csp">
<title>$title · $site_name (draft)</title>
<meta name="robots" content="noindex, nofollow">
<style>
$base_css
  header .site { margin: 0; font-size: 16px; font-weight: 700; }
  header .official { margin: 0; flex-basis: 100%; color: var(--paper); font-size: 12.5px;
                     line-height: 1.4; }
  header .official b { color: #fff; }
  header .official a { color: var(--sky); }
  .doc h1 { font-size: 24px; line-height: 1.25; margin: 0 0 8px; }
  .doc h2 { font-size: 20px; margin: 28px 0 8px; }
  .doc h3 { font-size: 16px; margin: 20px 0 6px; }
  .doc ul, .doc ol { margin: 0 0 10px; padding-left: 1.4em; }
  .doc li { margin: 0 0 5px; }
  .doc .caveat { background: var(--peach); padding: 8px 12px; border-radius: 6px;
                 margin: 0 0 14px; }
  .doc .caveat p:last-child { margin-bottom: 0; }
  .doc .draft { border: 2px dashed var(--gray); padding: 8px 12px; border-radius: 6px;
                margin: 0 0 14px; }
  .doc .cap, .doc figcaption { color: var(--gray); font-size: 12.5px; }
  .doc code { font: 12.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
              background: var(--mist); padding: 1px 4px; border-radius: 3px;
              overflow-wrap: anywhere; }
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
  <div class="title"><p class="site">$site_name</p>
    <p>Preliminary analysis · draft for review</p></div>
  <p class="warn" role="note">$warning</p>
  <p class="official" role="note">$official</p>
</header>
<main class="doc">
<p class="draft" role="note">$draft</p>
$body
</main>
<footer>
  <p>No warranty. This page is built from <code>README.md</code> in its folder by
    <code>report.py</code>. The code and the data are public on
    <a href="$source" rel="noopener">GitHub</a>. Questions or corrections:
    <a href="mailto:$contact">$contact</a>.</p>
</footer>
</body></html>
""")


def _href(target: str) -> str:
    """Return a link target unchanged: the page sits next to the files it links to."""
    return target


def _heading(line: str) -> tuple[int, str]:
    """Return a heading's level (1 to 3) and its words."""
    marks, _, words = line.partition(" ")
    if marks not in ("#", "##", "###"):
        msg = f"plume report page: heading level not handled: {line!r}"
        raise ValueError(msg)
    return len(marks), words


def png_size(path: Path) -> tuple[int, int]:
    """Return a PNG's width and height, read from its header."""
    head = path.read_bytes()[:24]
    if head[:8] != PNG_START or head[12:16] != b"IHDR":
        msg = f"plume report page: not a PNG: {path}"
        raise ValueError(msg)
    width, height = struct.unpack(">II", head[16:24])
    return width, height


def _figure(image: re.Match[str], caption: list[str] | None) -> str:
    """Return a figure from ``figures/``, with the paragraph after it as its caption."""
    src = image.group(2)
    if not src.startswith(FIGURES) or not (pl.HERE / src).is_file():
        msg = f"plume report page: no figure at {src!r}"
        raise ValueError(msg)
    width, height = png_size(pl.HERE / src)
    alt = html.escape(image.group(1))
    words = bp.inline(" ".join(caption).strip("*")) if caption else ""
    return (
        f'<figure><a href="{src}"><img src="{src}" alt="{alt}" width="{width}" '
        f'height="{height}" decoding="async"></a><figcaption>{words}</figcaption></figure>'
    )


def _block(lines: list[str], blocks: list[list[str]], n: int, out: list[str], *, faq: bool) -> bool:
    """Add one block's HTML to ``out``; return True if the next block is its caption.

    In the questions section (``faq``), a paragraph with a bold first line is a question.
    """
    first = lines[0]
    image = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", " ".join(lines))
    if first.startswith(bp._FENCE):  # noqa: SLF001 - the brief page's own Markdown reader
        out.append('<pre tabindex="0"><code>' + html.escape("\n".join(lines[1:])) + "</code></pre>")
    elif first.startswith("|"):
        out.append(bp._table(lines))  # noqa: SLF001
    elif first.startswith(">"):
        inner = "\n".join(line[1:].lstrip() for line in lines)
        out.append(f'<div class="caveat" role="note">{to_html(inner)[1]}</div>')
    elif bp._LIST.match(first):  # noqa: SLF001
        out.append(bp._list(lines))  # noqa: SLF001
    elif image:
        after = blocks[n + 1] if n + 1 < len(blocks) else [""]
        caption = after[0].startswith("*") and not after[0].startswith("**")
        out.append(_figure(image, after if caption else None))
        return caption
    else:
        out.append(bp._paragraph(lines, faq=faq))  # noqa: SLF001
    return False


def to_html(text: str) -> tuple[str, str]:
    """Return the README's title and its body as HTML.

    Raises
    ------
    ValueError
        If the README uses Markdown that this module doesn't show.
    """
    title = ""
    out: list[str] = []
    blocks = bp._blocks(text)  # noqa: SLF001
    skip = faq = False
    with mock.patch.object(bp, "_href", _href):
        for n, lines in enumerate(blocks):
            if skip:
                skip = False
                continue
            if lines[0].startswith("#"):
                level, words = _heading(lines[0])
                title = words if level == 1 else title
                faq = words == bp.FAQ_HEADING if level == 2 else faq
                anchor = "" if level == 1 else f' id="{bp._slug(words)}"'  # noqa: SLF001
                out.append(f"<h{level}{anchor}>{bp.inline(words)}</h{level}>")
            else:
                skip = _block(lines, blocks, n, out, faq=faq)
    return title, "\n".join(out)


def render() -> str:
    """Return the page."""
    title, body = to_html(README.read_text(encoding="utf-8"))
    return PAGE.substitute(
        base_css=site_style.BASE_CSS,
        csp=CSP,
        title=html.escape(title),
        site_name=SITE_NAME,
        warning=bp.WARNING,
        official=OFFICIAL_HTML,
        draft=DRAFT,
        body=body,
        source=SOURCE_URL,
        contact=CONTACT_EMAIL,
    )


def write() -> None:
    """Write the page next to the README."""
    PAGE_FILE.write_text(render(), encoding="utf-8")


if __name__ == "__main__":
    write()
