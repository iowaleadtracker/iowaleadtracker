"""Write Supplement S1, the model's full change log, as LaTeX for ``make supplement``.

Usage::

    python papers/iapuff-preprint/scripts/supplement.py [OUT.tex]

The log is the site's own (``works_cited.CHANGES``, newest first, Central time dates),
so the supplement and the site's Methodology dialog never disagree. Section 3.9 of the
paper summarizes the entries that change results. Links to the site become full
addresses, and links into the repository point at the release tag the paper cites. The
sources the log cites follow it, from the site's own reference list.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCENARIO = ROOT / "scenarios/iowa-aap-lead-azide"
sys.path[:0] = [str(ROOT), str(SCENARIO)]
import works_cited as wc  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
SITE = "https://iowaleadtracker.com"
RELEASE = "v1.0.0"

_TEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_TAG = re.compile(r'<a href="([^"]*)"[^>]*>(.*?)</a>|<(/?)(b|i|sub)>', re.DOTALL)
_OPEN = {"b": r"\textbf{", "i": r"\emph{", "sub": r"\textsubscript{"}
_REF_KEY = re.compile(r"(.+?), (\d{4}[a-z]?|cited \d{4}|undated):")


def _text(s: str) -> str:
    """Return HTML-escaped text as LaTeX text."""
    return "".join(_TEX_SPECIAL.get(c, c) for c in html.unescape(s))


def _url(href: str) -> str:
    """Return a link as a full address, pinned to the release for repository files."""
    url = html.unescape(href)
    if url.startswith("/"):
        url = SITE + url
    url = url.replace(wc.SOURCE_URL + "/blob/main/", f"{wc.SOURCE_URL}/blob/{RELEASE}/")
    return url.replace("\\", "/").replace("%", r"\%").replace("#", r"\#")


def to_latex(fragment: str) -> str:
    """Return one change-log entry (HTML with links, bold and italics) as LaTeX."""
    out, pos = [], 0
    for m in _TAG.finditer(fragment):
        out.append(_text(fragment[pos : m.start()]))
        href, label, close, tag = m.groups()
        if href is not None:
            url = _url(href)
            if html.unescape(label) == html.unescape(href):  # a bare address: let it wrap
                out.append(rf"\url{{{url}}}")
            else:
                out.append(rf"\href{{{url}}}{{{_text(label)}}}")
        elif close:
            out.append("}")
        else:
            out.append(_OPEN[tag])
        pos = m.end()
    out.append(_text(fragment[pos:]))
    return "".join(out)


def _plain(fragment: str) -> str:
    """Return an HTML fragment as plain text."""
    return html.unescape(re.sub(r"<[^>]+>", "", fragment))


def cited(references: list[str], text: str) -> list[str]:
    """Return the references that ``text`` cites author-year, in reference-list order.

    A citation is the lead author (an organization's whole name, or a person's surname),
    then "et al." or "and" a second surname, then the exact year label, bare, after a
    comma or in parentheses: "EPA Press Office 2026d", "Zhang et al. 2001", "TSI, cited
    2026", "McFate (2026b)". So "McFate 2026b; U.S. Army 2026c" cites McFate 2026b and
    U.S. Army 2026c, and not McFate 2026c.
    """
    out = []
    for ref in references:
        m = _REF_KEY.match(_plain(ref))
        if m is None:
            continue
        lead, year = m[1].split(",")[0].strip(), m[2]
        pattern = (
            rf"\b{re.escape(lead)}(?: et al\.| and [A-Z][\w'\u2019-]+)?,? \(?{re.escape(year)}\b"
        )
        if re.search(pattern, text):
            out.append(ref)
    return out


def main() -> None:
    """Write the change log, newest first, then the references it cites."""
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "supplement-log.tex"
    items = [rf"\item[\textbf{{{_text(when)}}}] {to_latex(what)}" for when, what in wc.CHANGES]
    refs = cited(wc.REFERENCES, " ".join(_plain(what) for _, what in wc.CHANGES))
    body = (
        "\\begin{description}\n"
        + "\n\n".join(items)
        + "\n\\end{description}\n\n\\section*{References}\n"
        + "\n\n".join(rf"\refentry {to_latex(r)}" for r in refs)
        + "\n"
    )
    out.write_text(
        f"% Written by scripts/supplement.py from works_cited.CHANGES; do not edit.\n{body}",
        encoding="utf-8",
    )
    print(f"{len(items)} entries, {len(refs)} references -> {out}")


if __name__ == "__main__":
    main()
