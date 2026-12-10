"""The public page of the plume-direction report (scenarios/.../plume_page.py).

plume_page.py builds the page from the report's README, with the brief page's template. These
tests check that the page keeps the site's warnings, loads nothing from another site, shows
all of the README, and links correctly from the site. They also check that the site's build
and its mirror write the page and its figures.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import TYPE_CHECKING

import brief_page
import forecast_summary as fs
import make_map_picker as site
import mirror
import plume_page
import pytest
import staged
import works_cited

if TYPE_CHECKING:
    from pathlib import Path

BUILT = "December 10, 2026, at 7:00 a.m. CST"


@pytest.fixture(scope="module")
def page() -> str:
    return plume_page.render(site.SITE_NAME, site.SITE_URL, BUILT)


def test_page_carries_the_warnings(page: str) -> None:
    flat = " ".join(page.split())
    assert "This is an unofficial estimate, not from the Army or any government agency." in flat
    assert "Don't use it to decide if you're safe.</b> Follow official instructions." in flat
    # the report's own notice, in the page's typography
    assert "by a private citizen and independent researcher, not from the Army" in flat
    assert "Don\u2019t use it to decide if you\u2019re safe; follow official instructions." in flat
    assert "model estimates, not measurements" in flat.lower()
    assert flat.index("unofficial estimate") < flat.index("<h1>")  # the warning comes first
    # the header points to the agencies' own information
    header = flat.split("</header>")[0]
    assert "<b>Official Updates:</b>" in header
    assert f'href="{fs.EPA_VIEWER_URL}"' in header
    assert f'href="{fs.ARMY_MAPS_URL}"' in header
    assert not staged.links_to_staged(page)


def test_page_is_public_at_its_address(page: str) -> None:
    """The page is for the site: search engines may index it, and it is no longer a draft."""
    assert plume_page.SLUG == "plume-direction"
    assert f"{site.SITE_URL}{plume_page.SLUG}/" == works_cited.PLUME_URL
    assert '<meta name="robots" content="index, follow">' in page
    assert "noindex" not in page
    assert "draft for review" not in page.lower()
    assert f'<link rel="canonical" href="{works_cited.PLUME_URL}">' in page
    assert f"{works_cited.PLUME_URL}{plume_page.PREVIEW}" in page  # the link preview
    assert plume_page.PREVIEW in plume_page.figures()


def test_page_loads_nothing_from_another_site(page: str) -> None:
    """The content security policy allows only the site's own files and inline styles."""
    assert "<script" not in page
    assert "<iframe" not in page
    assert '<link rel="stylesheet"' not in page
    assert "@import" not in page
    assert "url(" not in page
    pictures = re.findall(r'<img[^>]* src="([^"]+)"', page)
    assert pictures == plume_page.figures()
    folder = plume_page.REPORT / plume_page.FIGURES
    assert sorted(pictures) == sorted(f"{plume_page.FIGURES}{p.name}" for p in folder.iterdir())
    for src in pictures:
        width, height = plume_page.png_size(plume_page.REPORT / src)
        assert f'src="{src}" ' in page
        assert re.search(rf'src="{src}"[^>]* width="{width}" height="{height}"', page), src
    assert "default-src 'none'" in site.CSP  # the policy this page has to live under
    assert "img-src 'self'" in site.CSP


def test_page_shows_all_of_the_readme(page: str) -> None:
    readme = plume_page.README.read_text(encoding="utf-8")
    tables = len(re.findall(r"^\|---", readme, flags=re.MULTILINE))
    assert tables >= 10
    assert page.count("<table>") == tables
    assert page.count("<h2 ") == len(re.findall(r"^## ", readme, flags=re.MULTILINE))
    faq = readme.split(f"## {brief_page.FAQ_HEADING}")[1].split("\n## ")[0]
    questions = re.findall(r"^\*\*(.+\?)\*\*$", faq, flags=re.MULTILINE)
    assert len(questions) >= 5
    third = len(re.findall(r"^### ", readme, flags=re.MULTILINE))
    assert page.count("<h3 ") == third + len(questions)
    for heading in re.findall(r"^#{1,3} (.+)$", readme, flags=re.MULTILINE):
        assert f">{brief_page.inline(heading)}</h" in page, heading
    # each figure takes the paragraph after it as its caption, once
    assert page.count("<figure>") == len(plume_page.figures()) == 4
    assert page.count("Select the figure to open it full size.</figcaption>") == 4
    assert page.count("Figure 1.") == 1
    assert "<!--" not in page.split("<main")[1]
    assert "**" not in page
    assert "](" not in page


def test_links_work_from_the_site(page: str) -> None:
    """A path in the repository goes to GitHub, and a README with a page on the site to it."""
    hrefs = re.findall(r'href="([^"]+)"', page)
    blob = f"{brief_page.SOURCE_URL}/blob/main"
    assert f"{blob}/{works_cited.PLUME_FOLDER}/data/README.md" in hrefs
    assert f"{blob}/MODEL.md" in hrefs  # four folders up from the report
    assert works_cited.PLUME_FOLDER_URL in hrefs
    assert works_cited.ANALYSIS_PATH in hrefs  # the brief's README opens the brief's page
    assert "/" in hrefs  # back to the map; works on the main site and the mirror
    anchors = set(re.findall(r' id="([^"]+)"', page))
    for href in hrefs:
        assert re.match(r"(https://|mailto:|/|#)", href) or href in plume_page.figures(), href
        assert "/../" not in href
        assert "/./" not in href
        if href.startswith("#"):
            assert href[1:] in anchors, href
    assert "#revision-history" in hrefs
    assert f"Last updated {BUILT}." in page


def test_landing_page_links_to_the_report() -> None:
    """The landing page links the report after the preliminary analysis (Dec. 10)."""
    link = f'<a href="{works_cited.PLUME_PATH}">plume-direction report</a>'
    for shown in (fs.ANALYSIS_HTML, fs.analysis_short_html()):  # the summary and the About box
        assert link in shown
        assert shown.index(works_cited.ANALYSIS_PATH) < shown.index(link)
    assert works_cited.PLUME_URL in fs.ANALYSIS_TEXT  # the questions and llms.txt
    # the note says what the report says, and gives no verdicts about anyone's safety
    assert "284 model runs" in fs.PLUME_NOTE
    assert "284 model runs" in plume_page.DESCRIPTION
    assert "safe" not in fs.PLUME_NOTE.lower()


def test_both_reports_name_their_author_the_same_way() -> None:
    notice = "This is a screening analysis by a private citizen and independent researcher,"
    for readme in (plume_page.README, brief_page.README):
        lines = readme.read_text(encoding="utf-8").splitlines()
        assert notice in " ".join(x.removeprefix("> ") for x in lines)


def test_relative_links_start_from_the_reports_folder() -> None:
    text = (
        "# T\n\nSee [the code](report.py) and [the brief](../monitor-placement-brief/README.md).\n"
    )
    _, body = plume_page.to_html(text)
    folder = f"{brief_page.SOURCE_URL}/blob/main/{works_cited.PLUME_FOLDER}"
    assert f'href="{folder}/report.py"' in body
    assert f'href="{works_cited.ANALYSIS_PATH}"' in body
    # the brief's own page still starts from the brief's folder
    assert brief_page.LINK_FOLDER.get() == brief_page.REPO_FOLDER
    _, brief = brief_page.to_html(
        "# T\n\nSee [the report](../plume-direction/README.md#abstract).\n"
    )
    assert f'href="{works_cited.PLUME_PATH}#abstract"' in brief


def test_markdown_the_page_cannot_show_stops_the_build() -> None:
    with pytest.raises(ValueError, match="heading level"):
        plume_page.to_html("# Title\n\n#### Too deep\n")
    with pytest.raises(ValueError, match="no figure"):
        plume_page.to_html("# Title\n\n![A map](figures/none.png)\n")
    with pytest.raises(ValueError, match="no figure"):
        plume_page.to_html("# Title\n\n![A map](https://example.org/map.png)\n")
    with pytest.raises(ValueError, match="can't show"):
        plume_page.to_html("A stray * asterisk.\n")
    assert brief_page.LINK_FOLDER.get() == brief_page.REPO_FOLDER  # reset after an error


def test_page_and_figures_are_written_into_the_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(site, "SITE", tmp_path)
    now = dt.datetime(2026, 12, 10, 7, 0, tzinfo=site.TZ)
    site.write_site("<html></html>", "# llms\n", now)
    folder = tmp_path / plume_page.SLUG
    assert "<h1>" in (folder / "index.html").read_text(encoding="utf-8")
    for src in plume_page.figures():
        assert (folder / src).read_bytes() == (plume_page.REPORT / src).read_bytes()
    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert f"<loc>{works_cited.PLUME_URL}</loc>" in sitemap


def test_mirror_page_gets_the_policy(tmp_path: Path) -> None:
    built = tmp_path / "site"
    (built / "maps").mkdir(parents=True)
    (built / "m").mkdir()
    head = f'<head><link rel="canonical" href="{mirror.CANONICAL_URL}"></head>'
    (built / "index.html").write_text(f"<html>{head}<body></body></html>", encoding="utf-8")
    plume_page.write(built, site.SITE_NAME, site.SITE_URL, BUILT)
    out = tmp_path / "mirror"
    assert mirror.write_mirror(built, out, site.CSP) == 2
    text = (out / plume_page.SLUG / "index.html").read_text(encoding="utf-8")
    assert "Content-Security-Policy" in text
    for src in plume_page.figures():
        assert (out / plume_page.SLUG / src).exists()
