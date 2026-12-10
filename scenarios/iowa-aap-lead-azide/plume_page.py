"""The public page of the plume-direction report, built from the report's own README.

The report (``postmortem/plume-direction/README.md``) is the one source of the text: this
module turns it into ``plume-direction/index.html`` in the built site, with the report's
four figures, so the page can't drift from the README. It reads the Markdown with the
monitor-placement brief's page code (``brief_page.py``) and uses that page's template, in
the landing page's type and colors. It adds third-level headings and the figures in
``figures/``. A link to a file of the repository goes to that file on GitHub, and a link to
the brief's README goes to the brief's page.

The page follows the site's rules: it opens with the unofficial warning, loads nothing from
another site (the content security policy allows none), and links to the map.
"""

from __future__ import annotations

import html
import re
import shutil
import struct
from pathlib import Path

import brief_page as bp
import site_style
from forecast_summary import OFFICIAL_HTML
from works_cited import CONTACT_EMAIL, PLUME_FOLDER, PLUME_FOLDER_URL, PLUME_PATH

HERE = Path(__file__).resolve().parent
REPORT = HERE / "postmortem" / "plume-direction"
README = REPORT / "README.md"
#: The page's folder in the site, and so its address.
SLUG = PLUME_PATH.strip("/")
#: The report's figures: the README's images must be here.
FIGURES = "figures/"
#: The figure that link previews show.
PREVIEW = "figures/paths_10mi.png"
PNG_START = b"\x89PNG\r\n\x1a\n"
DESCRIPTION = (
    "This is a preliminary, unofficial analysis. It compares 284 model runs of the cloud from "
    "the Nov. 25, 2026 detonation at the Iowa Army Ammunition Plant. With the published "
    "settings, its runs on analyses of that morning's weather send the cloud toward 213° to "
    "227°, south of this site's forecast and of EPA's continuous lead monitors. These are "
    "model estimates, not measurements."
)


def png_size(path: Path) -> tuple[int, int]:
    """Return a PNG's width and height, read from its header."""
    head = path.read_bytes()[:24]
    if head[:8] != PNG_START or head[12:16] != b"IHDR":
        msg = f"plume page: not a PNG: {path}"
        raise ValueError(msg)
    width, height = struct.unpack(">II", head[16:24])
    return width, height


def figures() -> list[str]:
    """Return the paths of the README's figures, as the README gives them."""
    text = README.read_text(encoding="utf-8")
    return re.findall(r"^!\[[^\]]*\]\(([^)]+)\)$", text, re.MULTILINE)


def _figure(image: re.Match[str], caption: list[str] | None) -> str:
    """Return a figure from ``figures/``, with the paragraph after it as its caption."""
    src = image.group(2)
    if not src.startswith(FIGURES) or not (REPORT / src).is_file():
        msg = f"plume page: no figure at {src!r}"
        raise ValueError(msg)
    width, height = png_size(REPORT / src)
    alt = html.escape(image.group(1))
    words = bp.inline(" ".join(caption).strip("*")) if caption else ""
    return (
        f'<figure><a href="{src}"><img src="{src}" alt="{alt}" width="{width}" '
        f'height="{height}" decoding="async" loading="lazy"></a>'
        f"<figcaption>{words} Select the figure to open it full size.</figcaption></figure>"
    )


def _heading(line: str) -> tuple[int, str]:
    """Return a heading's level (1 to 3) and its words."""
    marks, _, words = line.partition(" ")
    if marks not in ("#", "##", "###"):
        msg = f"plume page: heading level not handled: {line!r}"
        raise ValueError(msg)
    return len(marks), words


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

    Relative links start from the report's folder (``brief_page.LINK_FOLDER``).

    Raises
    ------
    ValueError
        If the README uses Markdown that this module doesn't show.
    """
    title = ""
    out: list[str] = []
    blocks = bp._blocks(text)  # noqa: SLF001
    skip = faq = False
    token = bp.LINK_FOLDER.set(PLUME_FOLDER)
    try:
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
    finally:
        bp.LINK_FOLDER.reset(token)
    return title, "\n".join(out)


def page_url(site_url: str) -> str:
    """Return the page's address on the site."""
    return f"{site_url}{SLUG}/"


def render(site_name: str, site_url: str, built_txt: str) -> str:
    """Return the page, in the brief page's template without its viewer of runs."""
    title, body = to_html(README.read_text(encoding="utf-8"))
    return bp.PAGE.substitute(
        base_css=site_style.BASE_CSS,
        runs_css="",
        title=html.escape(title),
        site_name=site_name,
        description=html.escape(DESCRIPTION),
        url=page_url(site_url),
        map_file=PREVIEW,
        warning=bp.WARNING,
        official=OFFICIAL_HTML,
        body=body,
        built_txt=built_txt,
        source_folder=PLUME_FOLDER_URL,
        contact=CONTACT_EMAIL,
    )


def write(site: Path, site_name: str, site_url: str, built_txt: str) -> Path:
    """Write the page and its figures into the built site; return the page's path."""
    folder = site / SLUG
    (folder / FIGURES).mkdir(parents=True, exist_ok=True)
    for src in figures():
        shutil.copyfile(REPORT / src, folder / src)
    dest = folder / "index.html"
    dest.write_text(render(site_name, site_url, built_txt), encoding="utf-8")
    return dest
