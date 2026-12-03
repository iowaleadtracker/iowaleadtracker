"""The preprint's Supplement S1 lists exactly the sources the site's change log cites."""

from __future__ import annotations

import importlib.util
import re

import pytest
import works_cited as wc

from . import ROOT

_spec = importlib.util.spec_from_file_location(
    "supplement", ROOT / "papers/iapuff-preprint/scripts/supplement.py"
)
assert _spec is not None
assert _spec.loader is not None
supplement = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(supplement)

#: One author-year citation inside parentheses: author, optional coauthors, year label.
CITATION = re.compile(
    r"\s*(.+?)(?: et al\.| and [A-Z][\w'\u2019-]+)?,? (\d{4}[a-z]?|cited \d{4})\s*"
)

REFS = [
    "McFate, L., 2026b: Today's update. U.S. Army.",
    "McFate, L., 2026c: Later update. U.S. Army.",
    "TSI, cited 2026: DustTrak II.",
    "Zhang, L., S. Gong, J. Padro, and L. Barrie, 2001: Dry deposition.",
    "Lis, A., 2026: Story.",
]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("(McFate 2026b; U.S. Army 2026c)", ["McFate, L., 2026b"]),
        ("linked from McFate (2026c)", ["McFate, L., 2026c"]),
        ("by light scattering; TSI, cited 2026", ["TSI, cited 2026"]),
        ("late-autumn values (Zhang et al. 2001)", ["Zhang, L., S. Gong"]),
        ("as in Lisbon 2026", []),
    ],
)
def test_cited_matches_whole_citations(text: str, expected: list[str]) -> None:
    """A year next to a different author does not count as a citation."""
    got = [r for r in REFS if r in supplement.cited(REFS, text)]
    assert [g[: len(e)] for g, e in zip(got, expected, strict=True)] == expected


def test_every_log_citation_has_its_source() -> None:
    """Each author-year citation in the change log resolves to a listed reference."""
    text = " ".join(supplement._plain(what) for _, what in wc.CHANGES)
    listed = set()
    for ref in supplement.cited(wc.REFERENCES, text):
        m = supplement._REF_KEY.match(supplement._plain(ref))
        assert m is not None
        listed.add((m[1].split(",")[0].strip(), m[2]))
    for paren in re.findall(r"\(([^()]*\d{4}[a-z]?)\)", text):
        for cite in paren.split(";"):
            m = CITATION.fullmatch(cite)
            if m is None or not m[1][:1].isupper():
                continue
            author = m[1].split()[-1] if " " in m[1] and m[1].istitle() else m[1]
            assert any(
                year == m[2] and (lead == m[1] or lead == author) for lead, year in listed
            ), f"{cite.strip()!r} has no entry in the supplement's references"
