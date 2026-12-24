"""The public page of the monitor-placement brief (scenarios/.../brief_page.py).

brief_page.py builds the page from the brief's README. These tests check that it keeps the site's
warnings, loads nothing from another site, shows all of the README, and is written into
the site and its mirror.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import re
import struct
from pathlib import Path
from typing import TYPE_CHECKING, Any

import brief_page
import forecast_summary as fs
import make_map_picker as site
import mirror
import plume_page
import pytest
import staged
import works_cited

if TYPE_CHECKING:
    from collections.abc import Iterator

BUILT = "November 26, 2026, at 7:00 a.m. CST"
SOF_MARKERS = {0xC0, 0xC1, 0xC2}


@pytest.fixture(scope="module")
def page() -> str:
    return brief_page.render(site.SITE_NAME, site.SITE_URL, BUILT)


def jpeg_size(path: Path) -> tuple[int, int]:
    """Return a JPEG's width and height, read from its start-of-frame segment."""
    data = path.read_bytes()
    i = 2
    while i < len(data):
        marker, length = data[i + 1], struct.unpack(">H", data[i + 2 : i + 4])[0]
        if marker in SOF_MARKERS:
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return width, height
        i += 2 + length
    raise ValueError("no frame header")


def test_page_carries_the_warnings(page: str) -> None:
    flat = " ".join(page.split())
    assert "This is an unofficial estimate, not from the Army or any government agency." in flat
    assert "Don't use it to decide if you're safe.</b> Follow official instructions." in flat
    # the brief's own notice, in the page's typography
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


def test_page_loads_nothing_from_another_site(page: str) -> None:
    """The content security policy allows only the site's own files and inline styles."""
    assert "<script" not in page
    assert "<iframe" not in page
    assert '<link rel="stylesheet"' not in page
    assert "@import" not in page
    assert "url(" not in page
    pictures = re.findall(r'<img[^>]* src="([^"]+)"', page)
    assert pictures[0] == brief_page.MAP_FILE
    assert all(re.fullmatch(r"runs/[a-z0-9-]+\.jpg", src) for src in pictures[1:])  # the viewer
    assert "default-src 'none'" in site.CSP  # the policy this page has to live under
    assert "img-src 'self'" in site.CSP


def test_page_shows_all_of_the_readme(page: str) -> None:
    readme = brief_page.README.read_text(encoding="utf-8")
    tables = len(re.findall(r"^\|---", readme, flags=re.MULTILINE))
    assert tables >= 5
    assert page.count("<table>") == tables
    assert page.count("<h2 ") == len(re.findall(r"^## ", readme, flags=re.MULTILINE))
    faq = readme.split(f"## {brief_page.FAQ_HEADING}")[1].split("\n## ")[0]
    questions = re.findall(r"^\*\*(.+\?)\*\*$", faq, flags=re.MULTILINE)
    assert len(questions) > 10
    assert page.count("<h3 ") == len(questions)
    assert page.count("<figure>") == 1
    assert "<!--" not in page.split("<main")[1]  # the table markers stay out
    assert "**" not in page
    assert "](" not in page


def test_links_work_from_the_site(page: str) -> None:
    """Paths inside the repository go to GitHub; the rest are full addresses or on the site."""
    hrefs = re.findall(r'href="([^"]+)"', page)
    assert f"{brief_page.SOURCE_URL}/blob/main/{brief_page.REPO_FOLDER}/data/README.md" in hrefs
    assert brief_page.SOURCE_FOLDER_URL in hrefs
    assert "/" in hrefs  # back to the map; works on the main site and the mirror
    for href in hrefs:
        assert re.match(r"(https://|mailto:|/|#)", href) or href == brief_page.MAP_FILE, href
    assert f'<link rel="canonical" href="{site.SITE_URL}{brief_page.SLUG}/">' in page
    assert f"Last updated {BUILT}." in page


def test_markdown_the_page_cannot_show_stops_the_build() -> None:
    with pytest.raises(ValueError, match="heading level"):
        brief_page.to_html("# Title\n\n### Too deep\n")
    with pytest.raises(ValueError, match="can't show"):
        brief_page.to_html("A stray * asterisk.\n")


def test_text_is_escaped_and_typeset() -> None:
    _, body = brief_page.to_html('It\'s "5 < 6" & `a<b`, see https://example.org/x?a=1&b=2.\n')
    assert "It\u2019s \u201c5 &lt; 6\u201d &amp; <code>a&lt;b</code>" in body
    assert '<a href="https://example.org/x?a=1&amp;b=2" rel="noopener">' in body
    assert body.endswith("</a>.</p>")  # the sentence's period stays outside the link


def test_page_and_map_are_written_into_the_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(site, "SITE", tmp_path)
    now = dt.datetime(2026, 11, 26, 7, 0, tzinfo=site.TZ)
    site.write_site("<html></html>", "# llms\n", now)
    folder = tmp_path / brief_page.SLUG
    assert "<h1>" in (folder / "index.html").read_text(encoding="utf-8")
    assert jpeg_size(folder / brief_page.MAP_FILE) == brief_page.MAP_SIZE
    assert (folder / brief_page.MAP_FILE).stat().st_size < 1_000_000
    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert f"<loc>{site.SITE_URL}{brief_page.SLUG}/</loc>" in sitemap


def test_mirror_page_gets_the_policy(tmp_path: Path) -> None:
    built = tmp_path / "site"
    (built / "maps").mkdir(parents=True)
    (built / "m").mkdir()
    head = f'<head><link rel="canonical" href="{mirror.CANONICAL_URL}"></head>'
    (built / "index.html").write_text(f"<html>{head}<body></body></html>", encoding="utf-8")
    brief_page.write(built, site.SITE_NAME, site.SITE_URL, BUILT)
    out = tmp_path / "mirror"
    assert mirror.write_mirror(built, out, site.CSP) == 2
    text = (out / brief_page.SLUG / "index.html").read_text(encoding="utf-8")
    assert "Content-Security-Policy" in text
    assert (out / brief_page.SLUG / brief_page.MAP_FILE).exists()


def test_landing_page_header_has_the_official_links() -> None:
    """The landing page's official line and the analysis page's carry the same links."""
    template = site.PAGE_TEMPLATE.read_text(encoding="utf-8")
    assert '<p class="fema" role="note">$blast_status</p>' in template
    for link in (fs.EPA_VIEWER_URL, fs.ARMY_MAPS_URL):
        assert f'href="{link}"' in fs.BLAST_STATUS_HTML
    assert f'href="{fs.EPA_VIEWER_URL}"' in fs.OFFICIAL_HTML
    assert f'href="{fs.ARMY_MAPS_URL}"' in fs.OFFICIAL_HTML
    assert fs.ARMY_MAPS_URL == "https://www.army.mil/asc#org-iowa-army-ammunition-plant"
    assert "safe" not in fs.OFFICIAL_HTML.lower()


def test_landing_page_links_to_the_analysis() -> None:
    assert f'<a href="/{brief_page.SLUG}/">preliminary analysis</a>' in fs.EARLY_AIR_HTML
    assert brief_page.SLUG == "monitor-placement"  # the page's public address
    assert "safe" not in fs.EARLY_AIR_HTML.lower()  # still no verdicts about anyone's safety


def test_brief_says_what_ground_samples_can_show(page: str) -> None:
    """Corrected Nov. 26: wipes near the path can show the modeled lead; bulk soil can't."""
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    assert "Corrected Nov. 26, 2026" in readme
    assert "Bulk soil samples probably can't." in readme
    assert "a sample taken afterward finds it" not in readme  # the claim that was too strong
    numbers = json.loads((brief_page.README.parent / "numbers.json").read_text(encoding="utf-8"))
    ground = numbers["ground"]
    assert ground["wipe_limit_ugft2"] == pytest.approx(4.0)  # 80% of EPA's 5 µg/ft² for floors
    for run in ground["runs"].values():
        # far less than the 22 mg/kg Iowa's soil holds, even if all of the lead got out
        assert run["soil_added_mgkg"] < 0.1
        assert run["soil_added_mgkg_all_airborne"] < 1.0 < ground["soil"]["lowest"]
        assert f"{run['highest_ugft2']:.0f} µg/ft²" in readme  # the table quotes the numbers
        assert f"out to {run['levels']['5']['miles_out']:.0f} mi" in readme
    assert "Table B." in page
    assert "soil sampling, can" not in fs.ANALYSIS
    assert "soil samples probably can\u2019t" in fs.ANALYSIS


def test_brief_reports_what_epa_said_about_the_monitors_inlets() -> None:
    """Updated Nov. 28: TSP inlets, so a too-small inlet is no longer offered as a reason."""
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    assert "Updated Nov. 28, 2026" in readme
    assert "total suspended particulate (TSP) inlets" in readme
    assert "so that one no longer stands" in readme
    assert "inlet size" not in readme  # it is no longer something EPA hasn't said
    assert "- EPA, 2026d:" in readme
    assert fs.EPA_WATER_URL in readme
    refs = [r for r in works_cited.REFERENCES if isinstance(r, str)]
    assert any(r.startswith("EPA Press Office, 2026a:") and fs.EPA_WATER_URL in r for r in refs)


def test_brief_gives_the_monitors_published_detection_limit() -> None:
    """The maker's 5-minute limit for lead, and what the reruns' AS01 values are against it."""
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    numbers = json.loads((brief_page.README.parent / "numbers.json").read_text(encoding="utf-8"))
    monitor = numbers["monitor"]
    assert monitor["lead_limit_ugm3"]["5"] == pytest.approx(0.0064)  # SCI 2024, lead, 5 minutes
    assert "6.4 ng/m³ (0.0064 µg/m³) for 5-minute samples" in readme
    assert f"about {monitor['map_line_over_5min_limit']:.0f} times lower" in readme
    over = monitor["as01_over_5min_limit"]
    # the 5-minute limit is set against HYSPLIT's 5-minute mean at AS01, not its hourly mean
    assert "At AS01 HYSPLIT's highest hourly mean is 0.44 µg/m³ for the 7% case (Table 2)." in (
        readme
    )
    five = numbers["sensitivity"]["five_minute"]["251"]["AS01"]["min5"]
    assert round(five, 1) == 3.5
    assert round(five / monitor["lead_limit_ugm3"]["5"], -1) == 540
    said = "Its highest 5-minute mean there is 3.5 µg/m³, about 540 times the maker's 5-minute"
    assert said in readme
    assert "about 70 times" not in readme
    assert "The readings can't tell these two apart." in readme  # no verdict either way
    # the tracker's hourly mean, and its highest 5-minute mean, at AS01 are below the limit
    assert over["analysis"] < 1
    peak = numbers["short_peaks"]["runs"]["analysis"]["251"]["AS01"]["min5"]
    assert peak < monitor["lead_limit_ugm3"]["5"]
    said = f"its highest 5-minute mean there, {peak:.2g} µg/m³, is below the maker's 5-minute limit"
    assert said in readme
    assert "not a limit measured in the field" in readme
    assert "- SCI, 2024:" in readme


def test_brief_measures_match_the_saved_results() -> None:
    """The brief's code, from the saved fields, gets what the wider analysis measured."""
    folder = brief_page.README.parent
    low = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["low_top"]
    saved = json.loads((folder / "data" / "low_top.json").read_text(encoding="utf-8"))
    # the brief's code, from the saved fields, gets what the full analysis measured: HYSPLIT
    # in low_top.json, the tracker on its fine cells in fine_grid.json
    fine = json.loads((folder.parent / "data" / "fine_grid.json").read_text(encoding="utf-8"))
    for run, tops in low["runs"].items():
        for top, mine in tops.items():
            if run == "hysplit_forecast" or (run == "hysplit" and top == "115"):
                continue  # measured by the brief's code only
            if run == "hysplit":
                theirs = saved["runs"][run][top]
            else:
                theirs = fine["runs"][run][top]["fine_grid"]
            assert mine["path"] == theirs["path"], (run, top)
            for name, value in theirs["air_ugm3"].items():
                assert mine["air_ugm3"][name] == pytest.approx(value, rel=1e-5, abs=1e-12)
            assert mine["highest_air_ugm3"] == pytest.approx(theirs["highest_air_ugm3"], rel=1e-5)
    assert low["hysplit_ground_61"]["highest_ugft2"] == pytest.approx(
        saved["runs"]["hysplit"]["61"]["ground"]["highest_ugft2"], rel=1e-5
    )


def test_brief_reports_the_lower_cloud_runs(page: str) -> None:
    """Table 4 and its text: the same runs with the cloud top at 61 m, HYSPLIT included."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    low = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["low_top"]
    assert "HYSPLIT was not rerun" not in readme
    assert "Table 4." in page
    assert "## What a lower cloud would change" in brief_page.README.read_text(encoding="utf-8")
    # what the text says about AS01
    hysplit, tracker = low["runs"]["hysplit"], low["runs"]["analysis"]
    assert f"HYSPLIT puts {hysplit['61']['air_ugm3']['AS01']:.2g}, against 0.44" in readme
    assert tracker["61"]["air_ugm3"]["AS01"] < 0.001  # "under 0.001 µg/m³ there"
    assert all(tracker[top]["air_ugm3"]["AS01"] < 0.001 for top in ("251", "115", "61"))
    before = tracker["251"]["air_ugm3"]["AS01"]
    said = f"The tracker puts under 0.001 µg/m³ there at all three tops ({before:.1g} with the"
    assert said in readme
    assert (
        0.0064 < hysplit["61"]["air_ugm3"]["AS01"] < 0.18
    )  # above the maker's limit, below the line
    assert f"range from 0 to {hysplit['61']['as01_cells_around_ugm3'][1]:.2g}" in readme
    edges = [r[t]["north_edge_at_as01"] for r in (hysplit, tracker) for t in ("251", "61")]
    said = "moves from {:.0f}° to {:.0f}° in HYSPLIT, past AS01, and from {:.0f}° to {:.0f}° in the"
    assert said.format(*edges) in readme
    assert edges[0] > 232 > edges[1]  # AS01 is at 232°: inside the line, then outside
    assert 232 > edges[2] > edges[3]  # the tracker has it south of AS01 already
    # ... and about how HYSPLIT mixes the two releases
    by_height = low["hysplit_by_height"]
    share = {
        (top, m, k): f"{by_height[top][str(m)][k] * 100:.0f}%"
        for top in ("251", "61")
        for m in (5, 15, 30)
        for k in ("share_below_100m", "share_above_150m")
    }
    low5, high5 = share["61", 5, "share_below_100m"], share["251", 5, "share_below_100m"]
    assert f"{low5} of its low release is still below 100 m, against {high5}" in readme
    low15, high15 = share["61", 15, "share_above_150m"], share["251", 15, "share_above_150m"]
    assert f"{low15} of the low release is above 150 m, against {high15}" in readme
    both = f"({share['61', 30, 'share_above_150m']} and {share['251', 30, 'share_above_150m']})"
    assert both in readme
    assert "Neither run says how high the cloud was." in readme  # no verdict
    # the Abstract, the Summary and the map page's change log say the same
    summary = readme.split("## Summary")[1].split("## What is needed now")[0]
    assert "Rerun once each with the top at 377 feet" in summary
    assert "about 0.05 and 0.01 µg/m³ at that monitor, where it gave 0.44" in summary
    assert "the tracker leaves essentially nothing there with any of the three tops" in summary
    assert "on its edge in one (HYSPLIT) and just outside it in the other (the tracker)" in summary
    assert round(hysplit["115"]["air_ugm3"]["AS01"], 2) == 0.05
    assert round(hysplit["61"]["air_ugm3"]["AS01"], 2) == 0.01
    abstract = readme.split("## Summary")[0]
    assert "In tests with the cloud top at 377 and at 200 feet" in abstract
    assert "both put its edge south of the nearest monitor too" in abstract
    (entry,) = [what for _, what in works_cited.CHANGES if "top at 200 feet" in what]
    assert "about 0.01 &micro;g/m&sup3;, where they gave 1.3 and 0.44" in entry
    assert "model estimates, not measurements" in entry
    assert "safe" not in readme.split("## What a lower cloud would change")[1].split("## ")[0]


def test_brief_gives_the_cloud_height_read_from_video() -> None:
    """The video paragraph quotes numbers.json, credits the clip, and checks in no frame."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    video = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["video"]
    early, late = video["frames"]
    assert (early["seconds_after_blast"], late["seconds_after_blast"]) == (11, 26)
    assert round(video["magazine_spacing_m"]) == 251
    said = "the two tops read {:.0f} and {:.0f} m (270 and 370 ft)"
    assert said.format(*early["top_m"].values()) in readme
    said = "where the clip ends, {:.0f} and {:.0f} m (330 and 430 ft)"
    assert said.format(*late["top_m"].values()) in readme
    assert [round(m / 0.3048, -1) for m in early["top_m"].values()] == [270, 370]
    assert [round(m / 0.3048, -1) for m in late["top_m"].values()] == [330, 430]
    assert f"reaches about {early['debris_streak_m']:.0f} m (550 ft)" in readme
    assert round(early["debris_streak_m"] / 0.3048, -1) == 550
    assert f"rising about {video['rise_m_per_s']:.1f} m a second" in readme
    assert f"({video['share_of_model_top'] * 100:.0f}%)" in readme
    assert round(video["seconds_more_to_model_top"], -1) == 100  # "about 100 more seconds"
    assert round(video["read_to_m"]) == 5  # "good to about 5 m at each end"
    # a rough reading, of the cloud that could be seen: said in the text and the change log
    section = readme.split("**What video of the blast shows.**")[1].split("## Reproduce it")[0]
    assert "not the same as where the lead went" in section
    assert "says nothing about how high the cloud finally rose" in section
    assert "safe" not in section
    (entry,) = [what for _, what in works_cited.CHANGES if "news video" in what]
    assert "330 to 430 feet" in entry
    assert "not of the lead" in entry
    # the footage isn't ours to republish: credits and positions only, no frames
    credit = (folder / "data" / "video_sources.md").read_text(encoding="utf-8")
    assert "Associated Press" in credit
    assert "Associated Press, 2026:" in readme
    pictures = {".png", ".jpg", ".jpeg", ".mp4"}
    assert not [f.name for f in (folder / "data").iterdir() if f.suffix in pictures]


def test_brief_reports_short_averages() -> None:
    """Table 5 and its text quote numbers.json; EPA's AS01 readings are as said."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    numbers = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))
    short = numbers["short_peaks"]
    assert "## Two more checks: averaging time and starting width" in brief_page.README.read_text(
        encoding="utf-8"
    )
    low, high = short["five_min_over_hourly"]
    assert f"is {low:.1f} to {high:.0f} times its highest hourly mean" in readme
    fc, an = (short["runs"][run]["251"]["AS01"] for run in ("forecast", "analysis"))
    assert f"AS01's is {fc['min5']:.0f} µg/m³ against {fc['hourly']:.0f}" in readme
    said = f"with the published top it is {an['min5']:.2g} µg/m³ against {an['hourly']:.1g}."
    assert said in readme
    assert (fc["first_over_min"], an["first_over_min"]) == (11, 15)
    said = "first passes the 5-minute limit {:.0f} minutes after the blast and stays above it for"
    assert said.format(fc["first_over_min"]) in readme
    assert f"{fc['minutes_over']:.0f} minutes. On analyzed weather only the cloud's edge" in readme
    assert an["minutes_over"] == 1  # "one minute, 15 minutes after the blast"
    assert "one minute, 15 minutes after the blast, is above the limit, and no 5-minute" in readme
    assert an["min5"] < 0.0064  # "no 5-minute mean is"
    said = f"the tracker's highest 5-minute mean there is {an['min5']:.2g} µg/m³ with the published"
    assert said in readme
    ratios = [
        v["AS01"]["min5"] / v["AS01"]["hourly"]
        for tops in short["runs"].values()
        for v in tops.values()
        if v["AS01"]["hourly"] > 0.01
    ]
    assert (round(min(ratios)), round(max(ratios))) == (10, 12)  # "a factor of 10 to 12"
    for top in ("115", "61"):  # "stay under 0.001 µg/m³"
        assert short["runs"]["analysis"][top]["AS01"]["min5"] < 0.001
    # EPA's readings at AS01 that hour: five minutes apart, zero from 9:15 to 10:00 a.m.
    with (folder / "data" / "epa" / "epa_xact_public_viewer.csv").open(encoding="utf-8") as fh:
        as01 = [r for r in csv.DictReader(fh) if r["station_id"] == "AS01"]
    hour = [r for r in as01 if "2026-11-25 15:15" <= r["time_utc"] <= "2026-11-25 16:00"]
    assert len(hour) == 10
    assert all(float(r["concentration"]) == 0 for r in hour)
    peak = max(as01, key=lambda r: float(r["concentration"]))
    assert peak["time_utc"] in {"2026-11-25 15:10", "2026-11-25 15:11"}  # 9:10 and 9:11 a.m.
    section = readme.split("## Two more checks")[1].split("## More tests of the")[0]
    assert section.count("Model estimates, not measurements.") == 3  # one per table
    assert "safe" not in section


def test_brief_reports_the_starting_width() -> None:
    """Table 6 and its text quote numbers.json: each run's own starting spread, and 35 m."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    numbers = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))
    width, video = numbers["start_width"], numbers["video"]
    # the starting width: what the video shows, what was run, and what changed
    early, late = (list(f["width_m"].values()) for f in video["frames"])
    assert "about {:.0f} and {:.0f} m across 11 seconds".format(*early) in readme
    assert "about {:.0f} and {:.0f} m at 26 seconds".format(*late) in readme
    runs = width["runs"]
    # a quarter of the top in the forecast runs (the code the site ran on Nov. 25), a tenth
    # in the reruns (the model as of Dec. 8)
    own_width = [
        round(runs[r][top]["sigma_m"]) for r in ("forecast", "analysis") for top in ("251", "115")
    ]
    assert own_width == [63, 29, 25, 12]
    said = (
        "a quarter of it in the forecast runs, {} m for the published top and {} m for 115 m, and"
    )
    assert said.format(*own_width[:2]) in readme
    assert "a tenth in the reruns, {} m and {} m".format(*own_width[2:]) in readme
    for tops in runs.values():
        for own, wide in (("251", "251, video width"), ("115", "115, video width")):
            assert round(tops[wide]["sigma_m"]) == 35
            assert tops[own]["path_5"] == tops[wide]["path_5"]  # "the same to the degree"
    low, high = width["between_cells_change"]
    assert f"between {low * 100:.0f}% and +{high * 100:.0f}%" in readme
    edge = [runs["analysis"][k]["air_ugm3"]["AS01"] for k in ("251, video width", "251")]
    assert "leaves {:.2g} µg/m³ there against {:.2g}".format(*edge) in readme
    assert edge[1] < edge[0] < 0.0064  # both far below the line, and below the monitor's limit
    assert runs["analysis"]["251"]["sigma_m"] < 35  # "wider than the reruns' own"


def test_brief_reports_the_finer_map_cells() -> None:
    """Table 7 and its text quote numbers.json: the tracker on cells four times finer."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    numbers = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))
    runs = numbers["fine_grid"]["runs"]
    for tops in runs.values():
        for both in tops.values():
            assert 0.65 < both["own_grid"]["cell_km"] < 0.70  # "about 0.66 to 0.69 km"
            assert round(both["fine_grid"]["cell_km"], 2) == 0.17
    own, fine = (runs["analysis"]["251"][g] for g in ("own_grid", "fine_grid"))
    said = "On the tracker's own cells it gets {:.2g} µg/m³, below the 0.18 line on the map"
    assert said.format(own["as01_ugm3"]) in readme
    edges = (own["north_edge_at_as01"], fine["north_edge_at_as01"])
    said = "the line's north edge at its distance is at {:.0f}°, just north of AS01"
    assert said.format(edges[0]) in readme
    said = "On the fine cells AS01 gets {:.1g} µg/m³ and the edge is at {:.0f}°, {}° south of it"
    assert said.format(fine["as01_ugm3"], edges[1], 232 - round(edges[1])) in readme
    assert edges[0] > 232 > edges[1]  # a cell's width inside the line, then outside
    low, high = fine["as01_cells_around_ugm3"]
    assert low < 0.001
    assert f"The nine fine cells around it range from 0 to {high:.2g}." in readme
    assert fine["as01_ugm3"] < 0.0064  # below the maker's limit
    for top in ("115", "61"):  # "essentially nothing at 115 m and 61 m"
        assert runs["analysis"][top]["fine_grid"]["as01_ugm3"] < 0.001
    fc = {top: runs["forecast"][top] for top in ("251", "115", "61")}
    said = "goes from {:.0f} to {:.0f} µg/m³"
    assert said.format(*(fc["251"][g]["as01_ugm3"] for g in ("own_grid", "fine_grid"))) in readme
    said = "from {:.0f} and {:.0f} to {:.1f} and {:.1f}, with the north edge at {:.0f}°"
    values = [fc[t][g]["as01_ugm3"] for g in ("own_grid", "fine_grid") for t in ("115", "61")]
    assert said.format(*values, fc["115"]["fine_grid"]["north_edge_at_as01"]) in readme
    for top in ("115", "61"):  # inside the line still; "from about 0.2 to 12"
        assert fc[top]["fine_grid"]["north_edge_at_as01"] > 232
        low, high = fc[top]["fine_grid"]["as01_cells_around_ugm3"]
        assert round(low, 1) == 0.2
        assert 11 <= high <= 12.5
    ratios = [
        both["fine_grid"]["highest_air_ugm3"] / both["own_grid"]["highest_air_ugm3"]
        for tops in runs.values()
        for both in tops.values()
    ]
    assert min(ratios) > 3.5  # "four to six times higher"
    assert max(ratios) < 6.5
    peaks = [runs[r]["251"]["fine_grid"]["highest_air_ugm3"] for r in ("forecast", "analysis")]
    said = "the highest anywhere is {:.0f} µg/m³ on the forecast and {:.0f} on analyzed weather"
    assert said.format(*peaks) in readme
    hysplit = numbers["low_top"]["runs"]["hysplit"]["251"]
    assert round(hysplit["highest_air_ugm3"]) == 160
    assert f"HYSPLIT has AS01 at the edge ({hysplit['air_ugm3']['AS01']:.2f}, Table 2)" in readme
    said = "0.0002 µg/m³ at 251 m and less at 115 m and 61 m"
    assert said in readme
    assert "Table 7." in readme
    assert "They now use the fine cells." in readme
    tables = numbers["low_top"]["runs"]["analysis"]["251"]["air_ugm3"]["AS01"]
    assert tables == pytest.approx(fine["as01_ugm3"], rel=1e-5)  # the tables are on fine cells
    (entry,) = [what for _, what in works_cited.CHANGES if "map cells" in what]
    assert "0.064 &micro;g/m&sup3;, not the 1.3" in entry
    assert "model estimates, not measurements" in entry


def test_page_shows_the_runs_side_by_side(page: str, tmp_path: Path) -> None:
    """The viewer: two rows of buttons over twelve drawn maps, with no script on the page."""
    folder = brief_page.README.parent
    readme = brief_page.README.read_text(encoding="utf-8")
    assert readme.count(brief_page.VIEWER_MARK) == 1
    runs = json.loads((folder / brief_page.RUNS_LIST).read_text(encoding="utf-8"))
    keys = [r["key"] for r in runs]
    assert len(keys) == len(set(keys)) == brief_page.RUN_COUNT
    assert {k.split("-")[0] for k in keys} == {"tracker", "hysplit"}
    assert {k.split("-")[1] for k in keys} == {"forecast", "analyzed"}
    assert {k.split("-")[2] for k in keys} == {"251", "115", "61"}
    assert set(brief_page.RUN_START) <= set(keys)
    drawn = {r["drawn"] for r in runs}  # one date on all twelve, set when the fields change
    assert len(drawn) == 1
    assert re.fullmatch(r"(Nov|Dec)\. \d{1,2}, 2026", drawn.pop())
    viewer = page.split('<div class="runs" id="compare-runs">')[1].split(
        "</fieldset></div>", maxsplit=1
    )[0]
    # each side is a grid: a row for each model on each weather, a column for each cloud top
    assert viewer.count('<span class="h row">') == 2 * 4
    for row in ("Tracker, forecast", "Tracker, analyzed weather", "HYSPLIT, forecast"):
        assert viewer.count(f'<span class="h row">{row}</span>') == 2
    assert viewer.count('<span class="h top">') == 2 * 3
    assert viewer.count('<span class="vh">HYSPLIT, analyzed weather, cloud top </span>61 m') == 2
    assert "<script" not in page
    for side, start in zip("ab", brief_page.RUN_START, strict=True):
        assert viewer.count(f'name="run-{side}"') == len(runs)
        assert viewer.count(f'name="run-{side}" id="run-{side}-{start}" checked') == 1
    assert viewer.count(" checked") == 2
    assert viewer.count('<figure class="run">') == 2 * len(runs)
    assert viewer.count('loading="lazy"') == 2 * len(runs)  # fetched only when shown
    # one style rule per place: the nth button shows the nth picture
    for n in range(1, len(runs) + 1):
        assert f"input:nth-of-type({n}):checked ~ figure:nth-of-type({n})" in page
    for run in runs:
        assert jpeg_size(folder / run["file"]) == brief_page.RUN_SIZE, run["file"]
        assert viewer.count(f'src="{run["file"]}"') == 2
    # the words beside it: what blank means, and that these are estimates
    words = readme.split("**The twelve runs side by side.**")[1].split("<!--")[0]
    section = " ".join(words.split())
    assert "Blank does not mean no lead." in section
    assert "Model estimates, not measurements." in section
    # the built site gets the pictures
    built = brief_page.write(tmp_path, "Site", "https://example.test/", "now")
    assert sorted(p.name for p in (built.parent / "runs").iterdir()) == sorted(
        Path(r["file"]).name for r in runs
    )


def test_brief_cites_the_statement_as_a_citation_not_a_check() -> None:
    """The page cites the Nov. 28 statement in the sources and the limits, not as verification."""
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    assert "- Smith, Kroutil and Thomas, 2026:" in brief_page.README.read_text(encoding="utf-8")
    assert "(Smith, Kroutil and Thomas 2026)" in readme
    assert "That is a citation by named specialists, not an independent check" in readme
    assert "independent verification" not in readme
    assert "independently verified" not in readme


def test_republishing_answer_gives_the_sites_licenses() -> None:
    """The brief's answer on reuse names the same licenses the site shows."""
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    answer = readme.split("**Can the map be republished?**")[1].split("**Who made this?**")[0]
    assert f"under {works_cited.CONTENT_LICENSE} ({works_cited.CONTENT_LICENSE_URL})" in answer
    assert f"The code is under the {works_cited.CODE_LICENSE} license." in answer
    assert "Esri's terms" in answer
    assert "Open-Meteo, CC BY 4.0" in answer
    assert "text are under the repository's MIT license" not in readme.split("## Revision")[0]


def test_brief_takes_up_epas_filter_results() -> None:
    """Table 8 and its text quote numbers.json; nothing still says the results aren't public."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    numbers = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))
    posted, filters = numbers["cassettes"], numbers["filters"]["sites"]
    assert posted["sites"] == posted["posted"] == posted["nondetect"] == 39
    assert posted["timed"] == 0  # "each labeled 'during event' with no time"
    assert "## What EPA's filter results can and can't show" in text
    assert "Table 15. EPA sites in the analyzed-weather path" in readme
    assert readme.count("*Table 8.") == 1  # the HYSPLIT table keeps that number
    in_path = [name for name in filters if name != "AS01"]
    assert len(in_path) == 8
    with_result = [name for name, s in filters.items() if s["epa"]]
    assert len(with_result) == 8  # "a result for eight of the nine"
    assert filters["AS14"]["epa"] is None  # "AS14 has no posted result"
    main = [filters[name]["ug_per_lpm"] for name in ("AS06", "AS12")]
    low, high = min(p[0] for p in main), max(p[1] for p in main)
    assert f"put {low:.2f} to {high:.2f} µg of lead on a filter" in readme
    said = "about {:.1f} to {:.1f} µg at 2 liters a minute and {:.1f} to {:.1f} µg at 10"
    assert said.format(low * 2, high * 2, low * 10, high * 10) in readme
    rest = [s["ug_per_lpm"][1] for name, s in filters.items() if name not in ("AS06", "AS12")]
    assert max(rest) < 0.105  # "0.1 µg or less for each liter a minute", to one figure
    assert f"{max(rest):.1f}" == "0.1"
    # the condition under which a non-detect counts against the 7% case, from these amounts
    assert f"(below about {low * 2:.1f} µg a filter" in readme
    # against the one limit cited, 1 µg a filter, at 2 liters a minute: below it in HYSPLIT,
    # up to half again above it in the tracker (1 L/min for an hour is 0.06 m³)
    at2 = {
        model: [filters[name]["dose_ugm3_h"][model] * 0.06 * 2 for name in ("AS06", "AS12")]
        for model in ("hysplit", "tracker")
    }
    assert max(at2["hysplit"]) < 1 < max(at2["tracker"]) <= 1.5
    assert "below it in HYSPLIT and up to half again above it in the tracker" in readme
    assert "so a non-detect would fit it or nearly so" in readme
    assert f"or about {low * 10:.1f} µg at 10 liters a minute" in readme
    assert "limit and flow are ordinary" not in readme.split("## Revision history")[0]
    # EPA's data for this are a dated copy in the brief's folder, not the site's changing file
    pinned = json.loads(
        (folder / "data" / "epa" / "epa_sites_2026-11-30.json").read_text(encoding="utf-8")
    )
    assert pinned["retrieved"] == "2026-11-30T12:49Z"
    assert posted["saved"] == "Nov. 30, 6:49 a.m. CST"
    assert 'HERE / "data" / "epa" / "epa_sites_2026-11-30.json"' in (folder / "brief.py").read_text(
        encoding="utf-8"
    )
    for name, s in filters.items():  # the dose is at least the highest hourly mean
        path = numbers["in_rerun_path"][name]["air_ugm3"]
        assert s["dose_ugm3_h"]["hysplit"] >= path["hysplit"] * 0.999, name
        assert s["dose_ugm3_h"]["tracker"] >= path["analysis"] * 0.97, name
    # nothing before the revision history still says the filter results aren't public
    body = readme.split("## Revision history")[0]
    for stale in ("no results posted", "not yet public", "neither is public yet"):
        assert stale not in body, stale
    assert "EPA had posted no results for the filter samplers" not in body
    # what is asked for, and of whom
    assert "**Independent testing.** Air, soil and surface testing by parties independent" in body
    assert "It would not show that no lead got out." in body
    assert "this brief has not confirmed a figure for EPA's lab" in body
    assert "- EPA, 2026f:" in text
    section = body.split("## What EPA's filter results can and can't show")[1].split("## ")[0]
    assert "safe" not in section
    (entry,) = [w for d, w in works_cited.CHANGES if "air filter results, posted Nov. 29" in w]
    assert "model estimates, not measurements" in entry


def test_revision_notes_are_timestamped_newest_first() -> None:
    """Each revision note gives its date and time, newest first, in a section at the end.

    A date alone can't tell two revisions on the same day apart, so every note starts with
    "Corrected" or "Updated", then the month, day, year and the time in Central time, like
    "Nov. 28, 2026, 10:19 a.m. CST". A note that starts "Revised" is one without that form.
    """
    readme = brief_page.README.read_text(encoding="utf-8")
    top = readme.split("\n## ")[0]
    # the top carries one line with the latest time and a link down to the history
    assert not re.search(r"^\*(Corrected|Updated|Revised)\b", top, flags=re.MULTILINE)
    assert "[revision history](#revision-history)" in top
    assert readme.rstrip().split("\n## ")[-1].startswith("Revision history\n")  # the last section
    history = readme.split("\n## Revision history\n")[1]
    stamp = re.compile(
        r"\*(?:Corrected|Updated) (Nov|Dec)\. (\d{1,2}), (\d{4}), "
        r"(\d{1,2}):(\d\d) ([ap])\.m\. CST: "
    )
    notes = [p for p in history.split("\n\n") if re.match(r"\*(Corrected|Updated|Revised)\b", p)]
    assert len(notes) >= 4
    when = []
    for note in notes:
        m = stamp.match(note)
        assert m, note[:60]  # the date and the time, in this form
        mon, day, year, hour, minute, half = m.groups()
        month = {"Nov": 11, "Dec": 12}[mon]
        hour24 = int(hour) % 12 + (12 if half == "p" else 0)
        when.append(dt.datetime(int(year), month, int(day), hour24, int(minute), tzinfo=site.TZ))
    assert when == sorted(when, reverse=True)  # the latest revision is read first
    assert len(set(when)) == len(when)  # no two notes share a time
    newest = stamp.match(notes[0])
    assert newest  # the line at the top gives the newest note's time
    said = re.sub(r"^\*(?:Corrected|Updated) ", "", newest.group(0))[:-2]
    assert f"*Last updated {said}." in top


def test_hysplit_at_115_m_is_in_table_4_and_the_text() -> None:
    """HYSPLIT's run with the top at 115 m: the column, and what the text says of it."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    low = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["low_top"]
    table = text[text.index("<!-- table:low_top -->") : text.index("<!-- /table:low_top -->")]
    hy_mid, hy_low = (low["runs"]["hysplit"][top] for top in ("115", "61"))
    assert "HYSPLIT, archived weather, top 115 m" in table
    assert "(HYSPLIT has no run at 115 m)" not in readme  # the caption once said so
    at_as01 = hy_mid["air_ugm3"]["AS01"]
    assert 0.0064 < at_as01 < 0.18  # above the maker's limit, below the map's line
    around = f"cells that range from 0 to {hy_mid['as01_cells_around_ugm3'][1]:.2g}"
    assert f"HYSPLIT puts {at_as01:.2g} µg/m³ at AS01, in {around}" in readme
    assert f"its north edge at {hy_mid['north_edge_at_as01']:.0f}° as at 61 m" in readme
    assert round(hy_mid["north_edge_at_as01"]) == round(hy_low["north_edge_at_as01"]) < 232
    assert max(abs(hy_mid["path"][m] - hy_low["path"][m]) for m in hy_mid["path"]) <= 0.5
    assert hy_mid["air_ugm3"]["AS02"] == 0  # "At AS02 it puts 0"
    tops = f"160, {hy_mid['highest_air_ugm3']:.0f}, and {hy_low['highest_air_ugm3']:.0f} in HYSPLIT"
    assert tops in readme
    over = (
        at_as01 / json.loads((folder / "numbers.json").read_text())["readings"]["AS01"]["highest"]
    )
    assert f"about {over:.0f} times the highest AS01 posted" in readme
    assert any(
        "about 0.05 &micro;g/m&sup3;, at the edge" in what for _, what in works_cited.CHANGES
    )
    by_height = low["hysplit_by_height"]["115"]
    said = "with {:.0f}% below 100 m at five minutes, and matches the low one from 15 minutes"
    said += " on ({:.0f}% above 150 m)"
    shares = by_height["5"]["share_below_100m"] * 100, by_height["15"]["share_above_150m"] * 100
    assert said.format(*shares) in readme


def test_hysplit_on_the_forecast_weather_is_in_table_4_and_called_a_reconstruction() -> None:
    """HYSPLIT on the 13Z forecast: the columns, the cycle check, and what the text says."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    runs = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["low_top"]["runs"]
    fcst = runs["hysplit_forecast"]
    assert list(fcst) == ["251", "115", "61"]
    head = text[text.index("<!-- table:low_top -->") :].splitlines()[1]
    for top in fcst:
        assert f"| HYSPLIT, forecast weather, top {top} m |" in head
    cycles = json.loads((folder.parent / "data" / "forecast_cycle.json").read_text())
    assert cycles["closest"] == "13Z"
    d13, d12 = (cycles["cycles"][c]["mean_abs_direction_difference"] for c in ("13Z", "12Z"))
    assert (
        f"by {d13:.1f}° on average over the eight hours, and the 12Z cycle's by {d12:.1f}°"
        in readme
    )
    assert "This is a reconstruction of the forecast, not the site's own" in readme
    assert "the 13Z cycle, on pressure levels" in readme
    paths = [b for r in fcst.values() for b in r["path"].values()]
    assert f"Its path is {min(paths):.0f}° to {max(paths):.0f}° at every top" in readme
    at_as01 = [r["air_ugm3"]["AS01"] for r in fcst.values()]
    assert "It puts {:.1f}, {:.1f}, and {:.1f} µg/m³ at AS01".format(*at_as01) in readme
    monitors = ("AS01", "AS02", "AS03", "AS04")
    least = min(r["air_ugm3"][s] for r in fcst.values() for s in monitors)
    assert least >= 0.18  # every monitor inside the map's line in every run
    assert f"and {least:.2g} µg/m³ or more at each of the four monitors" in readme
    said = "along the line of monitors at every height tried"
    assert any(said in what for _, what in works_cited.CHANGES)


def test_table_13_ranks_hysplit_runs_and_the_text_claims_no_more() -> None:
    """Table 13 and the combined run: the text's figures, and that a match is not a verdict."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    sens = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["sensitivity"]
    rank = sens["ranking"]
    table = text[text.index("<!-- table:sens_rank -->") : text.index("<!-- /table:sens_rank -->")]
    assert len(table.splitlines()) == len(rank) + 4  # marker, head, rule, runs, EPA's row
    assert [r["worst"] for r in rank] == sorted(r["worst"] for r in rank)  # lowest first
    clean = [r["run"] for r in rank if r["worst_around"] < 0.001]
    assert clean == ["kblt1", "kblt1_top115"]
    said = f"Of the {len(rank)} runs, {len(clean)} put nothing at any monitor in any 5 minutes"
    assert said in readme
    both = sens["hysplit"]["kblt1_top115"]
    assert all(both["air_ugm3"][k] < 0.001 for k in ("AS01", "AS02", "AS03", "AS04"))
    assert f"distance is at {both['north_edge_at_as01']:.0f}°" in readme
    assert both["air_ugm3"]["AS06"] < 0.18 < sens["hysplit"]["kblt1"]["air_ugm3"]["AS06"]
    assert f"highest hourly mean is {both['air_ugm3']['AS06']:.2g} µg/m³ at AS06" in readme
    assert "Matching the readings does not make a run right." in readme
    assert "KBLT 1 is not HYSPLIT's default" in readme
    assert "The readings can't tell a cloud that missed from a small one." in readme
    assert (
        "| Measured: EPA's highest posted reading | 0.0021 | 0.0043 | 0.0043 | 0.010 | |" in table
    )


def test_tested_combination_note_gives_the_changes_the_mechanism_and_the_evidence() -> None:
    """The note on KBLT 1 with the top at 115 m: what changed, Table 14, and no overclaim."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    low = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["low_top"]
    combo, default = low["kblt1_by_height"]["kblt1_top115"], low["hysplit_by_height"]["115"]
    assert "| 2, Kantha-Clayson, HYSPLIT's default | 1, Beljaars-Holtslag |" in text
    assert "| Top of the release line | 250.9 m | 115.0 m |" in text
    start, end = "<!-- table:combo_height -->", "<!-- /table:combo_height -->"
    table = text[text.index(start) : text.index(end)]
    assert len(table.splitlines()) == 9  # marker, head, rule and six runs
    slow, fast = (d["30"]["share_below_100m"] * 100 for d in (combo, default))
    assert slow > fast + 10  # KBLT 1 keeps more of the lead low
    said = f"still has {slow:.0f}% of its lead below 100 m, where the default has {fast:.0f}%"
    assert said in readme
    heights = combo["60"]["median_m"], default["60"]["median_m"]
    assert "half of its lead is below {:.0f} m, against {:.0f} m".format(*heights) in readme
    assert "**Evidence for KBLT 1.** None that is independent." in readme
    assert "It is a test, not a finding about the blast." in readme
    # the better-founded setting with the same top keeps AS01 in the cloud, and the note says so
    sens = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["sensitivity"]
    other = sens["hysplit"]["kblt3_top115"]
    assert other["air_ugm3"]["AS01"] > 0.18
    assert f"It keeps AS01 inside the cloud: {other['air_ugm3']['AS01']:.2g} µg/m³" in readme
    assert "only together with KBLT 1's slow mixing" in readme
    assert "KBLT 3, which uses the turbulence in the weather file itself, keeps AS01" in readme


def test_seismic_blast_time_is_stated_with_its_limits() -> None:
    """The note under Table 10: the times come from blast_time.json, and it claims no more."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    blast = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["blast_time"]
    assert blast["first_arrival_utc"] == "2026-11-25T15:00:34Z"  # 9:00:34 a.m. CST
    assert "at 9:00:34 a.m. CST" in readme
    assert max(blast["source_time_utc"]) == "2026-11-25T15:00:28Z"
    assert "the source time is 9:00:27 to 9:00:28" in readme
    quiet = blast["near"]["8:50"]["highest_times_median"]
    assert quiet < 4 < blast["main_times_median"]  # the 9:00 arrival stands out; 8:50 doesn't
    assert f"more than {quiet:.1f} times the background" in readme
    assert f"no more than {blast['near']['9:10']['highest_times_median']:.1f}." in readme
    assert "so that this was the blast is likely, not shown" in readme
    assert "- EarthScope, 2026:" in readme


def test_more_tests_of_the_published_run_match_the_numbers() -> None:
    """The sensitivity section: its tables are there and its text gives the computed figures."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    sens = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["sensitivity"]
    section = readme.split("## More tests of the published run")[1].split("## Reproduce it")[0]
    for name in ("sens_height", "sens_source", "sens_time", "sens_mixing", "sens_five"):
        table = text[text.index(f"<!-- table:{name} -->") : text.index(f"<!-- /table:{name} -->")]
        assert len(table.splitlines()) > 4, name
    span, hysplit = sens["hysplit_span"], sens["hysplit"]
    assert span["runs"] == len(span["as01_inside"]) + len(span["as01_outside"]) == 17
    said = "inside the line in {} of them and outside it in {}"
    assert said.format(len(span["as01_inside"]), len(span["as01_outside"])) in section
    low, high = span["as01_ugm3"]
    assert low < 0.001  # "from 0"
    assert f"AS01's value runs from 0 to {high:.1f} µg/m³" in section
    edges = "from {:.0f}° to {:.0f}°, where AS01 is at 232°".format(*span["north_edge"])
    assert edges in section
    assert span["north_edge"][0] < 232 < span["north_edge"][1]
    assert f"at least {span['as06_least']:.1f} and {span['as12_least']:.1f} µg/m³" in section
    assert span["as06_least"] > 0.18 < span["as12_least"]  # "in the cloud in every HYSPLIT run"
    assert f"AS03 and AS04 get at most {span['far_monitors_most']:.2g}" in section
    least, most = sens["tracker_forecast_as01"]
    assert f"at {least:.0f} to {most:.0f} µg/m³" in section
    assert least > 0.18  # "keeps AS01 inside the cloud in every run"
    # each test's sentence
    at = {run: r["air_ugm3"]["AS01"] for run, r in hysplit.items()}
    assert f"upper half AS01 gets {at['top_heavy']:.2g} µg/m³" in section
    assert f"({at['north']:.1f} and {at['west']:.2g} µg/m³)" in section
    assert f"({at['south']:.2g} and {at['east']:.2g})" in section
    assert f"puts {at['t0850']:.2g} µg/m³ at AS01; ten minutes later, {at['t0910']:.2g}" in section
    assert at["kblt1"] < 0.001  # "AS01 gets nothing"
    assert (
        at["kmix0_50"]
        == at["kmix0_250"]
        == pytest.approx(hysplit["published"]["air_ugm3"]["AS01"], rel=1e-3)
    )
    assert (
        "KBLT 2 (Kantha-Clayson), KMIXD 0 (the depth in the weather file), and KMIX0 150 m"
        in section
    )
    five = sens["five_minute"]["251"]["AS01"]
    assert f"highest 5-minute mean at AS01 is {five['min5']:.1f} µg/m³" in section
    first = five["first_over_min"]
    assert f"between {first} and {first + 10} minutes after the blast" in section
    assert "safe" not in section.lower()
    assert "Model estimates, not measurements." in section


def test_the_lower_cloud_test_is_worded_as_one_test_with_all_four_monitors() -> None:
    """One height, one run each: the text says so, and Table 4 lists every lead monitor."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    low = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["low_top"]
    table = text[text.index("<!-- table:low_top -->") : text.index("<!-- /table:low_top -->")]
    for name in ("AS01", "AS02", "AS03", "AS04", "AS06", "AS12", "AS13"):
        assert f"| {name}, µg/m³ |" in table
    # not "a lower cloud" in general: one height was run
    assert "If the cloud rose less high than the models assume" not in readme
    assert "once each in both models" in readme
    # both models were also run at 115 m; the last column is EPA's, and says so
    mid, lowest = (low["runs"]["analysis"][top] for top in ("115", "61"))
    assert mid["air_ugm3"]["AS01"] < 0.001  # "under 0.001 µg/m³ at AS01"
    assert f"north edge at {mid['north_edge_at_as01']:.0f}° at AS01's distance" in readme
    assert max(abs(mid["path"][m] - lowest["path"][m]) for m in mid["path"]) <= 0.3
    assert f"at {low['runs']['forecast']['115']['air_ugm3']['AS01']:.1f} µg/m³. Nearly" in readme
    said = "is {:.0f}, {:.0f}, and {:.0f} µg/m³ for the three tops in the tracker"
    top251 = low["runs"]["analysis"]["251"]["highest_air_ugm3"]
    assert said.format(top251, mid["highest_air_ugm3"], lowest["highest_air_ugm3"]) in readme
    head = table.splitlines()[1]
    numbers = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))
    latest, first = numbers["readings_latest"], numbers["readings"]
    said = f"| Measured: EPA's highest posted reading after the blast, as of {latest['saved']} |"
    assert head.endswith(said)
    assert latest["saved"] == "Nov. 30, 6:49 a.m. CST"  # the caption says so
    assert "saved for the site's map at 6:49 a.m. CST Nov. 30" in readme
    assert f"posted {latest['posted']} readings since the detonation" in readme
    assert f"{latest['zero']} of them zero" in readme
    for name, monitor in latest["monitors"].items():  # "unchanged from Table 3"
        assert monitor["highest"] == first[name]["highest"]
        assert monitor["highest_at"].startswith("Nov. 25")
    assert {m["last"][:7] for m in latest["monitors"].values()} == {"Nov. 26", "Nov. 27"}
    row = "| AS01, µg/m³ | 13 | 2.0 | 2.1 | 0 | 0 | 0 | 0.44 | 0.05 | 0.011 | 8.3 | 6.7 | 6.9 |"
    assert row + " 0.0021 |" in table
    assert table.count("cassette: non-detect") == 3  # the filter samplers, as EPA posted them
    assert "The last column alone is measured" in readme
    assert "do not by themselves show lead from the blast" in readme
    assert "would not show the cloud was low" in readme
    assert "by about a single model cell" in readme  # the Abstract, on HYSPLIT's margin
    # the tracker's low cloud also starts narrower, and the text says by how much
    assert "nothing else changed" not in readme.replace("In HYSPLIT nothing else changed", "")
    start = low["start"]["tracker"]  # the reruns' (the model as of Dec. 8)
    widths = (start["251"]["sigma_y_m"], start["61"]["sigma_y_m"])
    assert widths == pytest.approx(
        (0.1 * start["251"]["cloud_top_m"], 0.1 * start["61"]["cloud_top_m"])
    )
    assert "from about {:.0f} m to {:.0f} m, and to 12 m".format(*widths) in readme
    # the forecast runs' (the code the site ran on Nov. 25), a quarter of the top
    assert "goes from about 63 m to 15 m with the top at 61 m, and to 29 m at 115 m" in readme
    # AS02 in HYSPLIT rises where AS01 falls, and the text gives both values
    hysplit = low["runs"]["hysplit"]
    as02 = [hysplit[top]["air_ugm3"]["AS02"] for top in ("251", "61")]
    assert as02[1] > as02[0]
    assert "HYSPLIT's value goes from {:.2g} to {:.2g} µg/m³".format(*as02) in readme
    fall = [
        1
        - low["runs"]["forecast"]["61"]["air_ugm3"][k]
        / low["runs"]["forecast"]["251"]["air_ugm3"][k]
        for k in ("AS02", "AS03", "AS04")
    ]
    assert 0.33 <= min(fall) < max(fall) <= 0.9  # "fall by a third to nine tenths"
    assert "fall by a third to nine tenths" in readme


def test_the_briefs_code_recomputes_the_lower_cloud_numbers() -> None:
    """numbers.json is what brief.py gets from the saved fields (needs the brief's packages)."""
    for package in ("scipy", "matplotlib", "PIL"):
        pytest.importorskip(package)
    import sys  # noqa: PLC0415 - only where those packages are installed

    folder = brief_page.README.parent
    sys.path.insert(0, str(folder))
    try:
        import brief  # noqa: PLC0415
        import brief_lib  # noqa: PLC0415

        fresh = json.loads(json.dumps(brief.numbers(brief_lib.load_fields())))
        # a detection must never read as nothing posted, in any table
        detect = {"AS06": {"posted": 1, "nondetect": 0, "results": ["0.4 ug/m3"]}}
        assert brief.cassette_text("AS06", detect, "none posted") == "cassette: 0.4 ug/m3"
        assert brief.results_public("AS06", detect) == "air cassette: 0.4 ug/m3"
        assert brief.cassette_text("AS12", detect, "none posted") == "none posted"
        nondetect = {"AS06": {"posted": 1, "nondetect": 1, "results": ["NON DETECT"]}}
        assert brief.cassette_text("AS06", nondetect, "none") == "cassette: non-detect"
        assert brief.central("2026-11-30T12:49Z") == "Nov. 30, 6:49 a.m. CST"
        assert brief.central("2026-11-26T06:05Z") == "Nov. 26, 12:05 a.m. CST"
        assert brief.central("2026-11-25T18:00Z") == "Nov. 25, 12:00 p.m. CST"
    finally:
        sys.path.remove(str(folder))
    saved = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))
    for key in ("low_top", "filters", "cassettes", "readings_latest", "short_peaks"):
        assert fresh[key] == saved[key], key
    for key in ("start_width", "fine_grid", "video", "hysplit_modes", "other_weather"):
        assert fresh[key] == saved[key], key
    # every table of the README, Table 19 among them, is what brief.py writes from them
    readme = brief_page.README.read_text(encoding="utf-8")
    for name, body in brief.tables(saved).items():
        assert f"<!-- table:{name} -->\n{body}\n<!-- /table:{name} -->" in readme, name


def test_the_brief_stands_on_files_in_this_repository() -> None:
    """Saved results here give the figures that once came from an unpublished paper."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    wider = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["wider"]
    # no claim rests on "the full analysis" any more, and the files it names are here
    assert "the full analysis" not in readme.lower()
    assert "fervent-turing" not in readme  # no pointer to a working branch
    assert "working branch" not in readme
    for name in ("monitor_coverage.json", "station_vs_hrrr.json", "forecast_vs_analysis.json"):
        assert f"`../data/{name}`" in readme
        assert (folder.parent / "data" / name).is_file()
    assert (folder.parent / "scripts" / "reproduce.sh").is_file()
    # the range of cloud directions the four monitors would catch
    arcs7 = [round(w["7%"]["arc"]) for w in wider["windows"].values()]
    arcs1 = [round(w["1%"]["arc"]) for w in wider["windows"].values()]
    assert f"over {min(arcs7)}° to {max(arcs7)}° of arc" in readme
    arc1 = f"{min(arcs1)}°" if min(arcs1) == max(arcs1) else f"{min(arcs1)}° to {max(arcs1)}°"
    assert f"over {arc1} for a release of 1%" in readme
    starts = [round(w["7%"]["from"]) for w in wider["windows"].values()]
    ends = [round(w["7%"]["to"]) for w in wider["windows"].values()]
    dash = "\u2013"
    spans = f"from {min(starts)}°{dash}{max(starts)}° to {min(ends)}°{dash}{max(ends)}°"
    assert spans in readme
    # the source moved half a kilometer
    shift = wider["source_shift_half_km"]
    assert shift["forecast"]["caught"]["7%"] == shift["forecast"]["directions"] == 24
    caught = (shift["analysis"]["caught"]["7%"], shift["hysplit"]["caught"]["7%"])
    assert caught == (12, 15)
    said = "in all 24 on the forecast, but in only {} on analyzed weather in the tracker and {} in"
    assert said.format(*caught) in readme
    assert "in only {} to {} on analyzed weather, depending on the model".format(*caught) in readme
    # a cloud released higher went less far south
    first = wider["first_hour_bearing"]
    said = (
        f"toward {first['hysplit_lofted']:.0f}° in its first hour, against {first['hysplit']:.0f}°"
    )
    assert said in readme
    # the stations: nearer the analysis on average, far apart, the nearest airport with the forecast
    w15, w16 = wider["winds_within_16_miles"]["15"], wider["winds_within_16_miles"]["16"]
    assert f"averaged {w15['mean']:.0f}° and {w16['mean']:.0f}° at 9 and 10 a.m." in readme
    assert f"(24° and {w16['analysis']:.0f}°, or 26° and 29° in the tracker's copy)" in readme
    assert round(w15["analysis"]) == 24
    assert f"the forecast gives {w15['forecast']}° and {w16['forecast']}°" in readme
    assert f"by {w15['spread']:.0f}° to {w16['spread']:.0f}°" in readme
    for w in (w15, w16):
        assert abs(w["mean"] - w["analysis"]) < abs(w["mean"] - w["forecast"])
        assert round(w["stations"]["BRL"]) == 50
    assert "Burlington, read 50° at both hours, nearer the forecast" in readme


def test_brief_gives_epas_later_counts_and_its_water_results() -> None:
    """The date in the first line is EPA's readings'; later EPA counts are cited as EPA's."""
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    top = readme.split("## Abstract")[0]
    assert "EPA's continuous-monitor readings are as of Nov. 26, 2026, 6:40 a.m. CST" in top
    assert "as EPA had posted them by Nov. 30, 6:49 a.m. CST" in top
    assert "later gave the count as 1,632 (EPA 2026d)" in readme
    assert "results for 64 water samples taken after the detonation" in readme
    assert "no detections of lead associated with the detonation (EPA 2026e)" in readme
    assert "- EPA, 2026e: New lab results:" in readme
    assert works_cited_has("new-lab-results-epa-provides-public-update")
    assert "HYSPLIT 5.4.2" in readme
    assert "HYSPLIT 5.4," not in readme
    # EPA's Dec. 3 water data set: what EPA says, and its posted table's numbers. The brief is
    # dated, so they are checked against a frozen copy of the table (at these places, EPA's
    # results of Dec. 23 are those of Dec. 6)
    assert "only four samples from three locations had detectable lead" in readme
    assert "- EPA, 2026g: New data set: EPA releases robust water data set" in readme
    path = Path(__file__).parent / "data" / "epa_tables_dec23.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    water = [dict(zip(saved["water_columns"], row, strict=True)) for row in saved["water"]]
    above = [x for x in water if x["place"] and x["v"] > 1]
    post = sorted(x["v"] for x in above if x["when"] == "post")
    assert (len(above), len({x["at"] for x in above}), len(post)) == (15, 10, 8)
    assert post == [1.02, 1.09, 1.1, 1.1, 1.59, 1.81, 2.54, 7.47]
    assert "Fifteen results at locations on its map are above that, at ten locations;" in readme
    assert "eight are from after the blast" in readme
    assert (
        "Hamilton (7.47 and 1.09 µg/L), Nauvoo (1.1 and 1.81), Keokuk (2.54) and Warsaw "
        "(1.02 and 1.1), on Nov. 26 and 27. The fifth is Macomb (1.59)" in readme
    )
    # EPA's Dec. 5 release: its conclusion quoted and attributed, what it hasn't posted
    assert '"was not a lead deposition event,"' in readme
    assert "On Dec. 23, it posted them for homes, as counts and ranges for each area" in readme
    assert "- EPA, 2026i: EPA scientists conclude controlled detonation" in readme


def works_cited_has(fragment: str) -> bool:
    """Return whether the site's references list a source whose link holds ``fragment``."""
    return any(isinstance(r, str) and fragment in r for r in works_cited.REFERENCES)


def test_brief_sets_the_runs_against_the_iowa_teams_plates() -> None:
    """Table 16 and its text quote numbers.json, and leave the rest of the path open."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    got = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["iowa_team"]
    sites, limit = got["sites"], got["wipe_limit_ugft2"]
    assert limit == 0.233  # the lab's reporting limit, as the team's report gives it
    plates = [k for k, s in sites.items() if s["plates"]]
    assert sorted(plates, key=int) == ["2", "10", "11", "13", "14", "15"]
    assert all(sites[k]["wipe_after"] == "< 0.233" for k in plates)
    assert "## What an independent team's surface samples show" in text
    assert "Table 16. The University of Iowa team's six plate sites" in readme
    start, end = "<!-- table:iowa_team -->", "<!-- /table:iowa_team -->"
    table = text[text.index(start) : text.index(end)]
    assert table.count("| < 0.233 |") == len(plates)
    # the one plate site in the reruns' path, and how far under the reruns its wipe was
    assert got["in_path"]["site"] == "10"
    ten = sites["10"]
    tracker, hysplit = (ten["ground_ugft2"][r]["at"] for r in ("an_251", "hy_an_251"))
    assert f"| 10 | {ten['miles']:.1f} mi at {ten['bearing']:.0f}° |" in table
    assert f"The tracker puts {tracker:.0f} µg/ft² there and HYSPLIT {hysplit:.0f}" in readme
    over, near = (
        got["in_path"][k]
        for k in ("reruns_over_wipe_limit", "reruns_lowest_nearby_over_wipe_limit")
    )
    assert f"which is {over:.0f} times the wipes' limit" in readme
    assert f"within 1 km is {near:.0f} times it" in readme
    wide = min(got["in_path"]["reruns_lowest_twice_as_far_over_wipe_limit"].values())
    assert 1 < wide < 10
    assert f"and within 2 km, {wide:.1f} times it" in readme
    assert "The 1 km is this brief's allowance" in readme
    assert (
        f"put {hysplit:.0f} and {tracker:.0f} µg/ft² there for the 7% case, {over:.0f} times"
        in readme
    )
    share = 100 * got["in_path"]["share_airborne_if_at_wipe_limit"]
    assert f"less than about {share:.2f}% of the lead was airborne" in readme
    air = sorted(ten["air_5min_peak_ugm3"].values())
    assert f"a 5-minute peak of {air[0]:.0f} to {round(air[1], -1):.0f}" in readme
    # the other plates are on the forecast path, where the reruns put almost nothing
    for k in ("11", "13", "14", "15"):
        assert max(sites[k]["ground_ugft2"][r]["at"] for r in ("an_251", "hy_an_251")) < 0.05
        assert sites[k]["ground_ugft2"]["hy_fc_251"]["at"] > limit
    # what it can't show is said, in the summary and the section, with no verdict on a place
    assert "It does not show what came down elsewhere along the path, which is still open" in readme
    assert "They do not show that no lead came down along the reruns' path" in readme
    assert "The report shows no plates along the reruns' path beyond Site 10." in readme
    # what this site sent the team is said plainly: its measurements are its own, its
    # modeling may not be, and nothing is claimed about where it sampled
    assert "**What this site gave the team.**" in text
    assert "should not be counted as a separate check" in readme
    assert "had any part in where the team sampled is not known here" in readme
    assert "- **The team had this site's material.**" in text
    section = text[text.index("## What an independent team's") : text.index("## Reproduce it")]
    assert "safe" not in section.lower()
    assert "- University of Iowa research team, 2026:" in text


def test_brief_says_what_the_iowa_teams_other_sites_can_and_cannot_show() -> None:
    """The forecast-path plates, the monitor-only sites and the slower-mixing run."""
    folder = brief_page.README.parent
    readme = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    sites = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))["iowa_team"]["sites"]
    fc11, fc13 = (sites[k]["ground_ugft2"]["hy_fc_251"]["at"] for k in ("11", "13"))
    assert f"puts {fc11:.1f} µg/ft² at Site 11 and {fc13:.1f} at Site 13" in readme
    # Sites 14 and 15 say less: their dishes were out about four hours (amount / daily rate)
    assert all(3.5 < sites[k]["dish_hours"] < 4.5 for k in ("14", "15"))
    assert "their dishes were out about four hours" in readme
    assert "is not what happened either" not in readme  # too strong for Sites 14 and 15
    # the particle monitors: what the report says of them, not "no rise"
    assert "never passed the levels of the days before" in readme
    assert "showed no rise after the blast" not in readme
    # the two monitor-only sites near the reruns' path, the slower-mixing run, and the map
    low4, high18 = (
        min(sites["4"]["air_5min_peak_ugm3"].values()),
        max(sites["18"]["air_5min_peak_ugm3"].values()),
    )
    assert f"5-minute lead peaks of {low4:.2f} to {high18:.2g} µg/m³" in readme
    slow = {k: sites[k]["ground_ugft2"]["hy_an_kblt1_top115"]["at"] for k in ("10", "4")}
    assert f"puts {slow['10']:.1f} µg/ft² at Site 10" in readme
    assert f"{slow['4']:.1f} µg/ft² at Site 4, where there was no plate" in readme
    assert (
        f"Site 4 is about {sites['4']['miles']:.0f} miles out at {sites['4']['bearing']:.0f}°"
        in readme
    )
    assert "which does not match its map, so Site 18's place is unsure" in readme


def test_brief_sets_hysplits_two_deposition_modes_side_by_side() -> None:
    """Tables 17 and 18 keep the published numbers, and the text quotes numbers.json."""
    folder = brief_page.README.parent
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    n = json.loads((folder / "numbers.json").read_text(encoding="utf-8"))
    modes = n["hysplit_modes"]
    runs = modes["runs"]
    fixed, own = runs["hy_an_251"]["fixed"], runs["hy_an_251"]["resistance"]
    # the fixed speeds are the published runs: the same values as elsewhere in the brief
    assert fixed["path"] == {k: n["paths"]["hysplit"][k] for k in ("5", "10")}
    for name in ("AS01", "AS06", "AS12"):
        assert fixed["air_ugm3"][name] == pytest.approx(
            n["sites"][name]["air_ugm3"]["hysplit"], rel=1e-3
        )
    for name in ("AS06", "AS12"):
        assert (
            fixed["filter_dose_ugm3_h"][name]
            == n["filters"]["sites"][name]["dose_ugm3_h"]["hysplit"]
        )
    plate = modes["plate_site"]
    assert plate == n["iowa_team"]["in_path"]["site"] == "10"
    assert fixed["plate_ugft2"] == n["iowa_team"]["sites"][plate]["ground_ugft2"]["hy_an_251"]["at"]
    assert modes["released_kg"] == pytest.approx(3130.228 * 0.07, rel=1e-6)
    # the section, its two tables and its source, before "Reproduce it"
    section = text[
        text.index("## HYSPLIT with its own deposition scheme") : text.index("## Reproduce it")
    ]
    for name in ("modes_air", "modes_ground"):
        table = section[
            section.index(f"<!-- table:{name} -->") : section.index(f"<!-- /table:{name} -->")
        ]
        assert (
            table.count("| Fixed speeds, as published |")
            == table.count("| HYSPLIT's own scheme |")
            == 4
        )
    assert "*Table 17. HYSPLIT's path" in section
    assert "*Table 18. HYSPLIT's lead on the ground" in section
    assert "(NOAA ARL 2025a, S314)" in section
    assert "- NOAA ARL, 2025a: HYSPLIT User's Guide, version 5.4" in text
    assert "every number above this section stays as published" in readme
    # what the text says follows from numbers.json
    archived = [runs[r] for r in ("hy_an_251", "hy_an_115", "hy_an_61")]
    drops = [
        1 - r["resistance"][q][s] / r["fixed"][q][s]
        for r in archived
        for q in ("air_ugm3", "filter_dose_ugm3_h")
        for s in ("AS06", "AS12")
    ]
    assert f"get {100 * min(drops):.0f} to {100 * max(drops):.0f}% less" in readme
    bend = [r["resistance"]["path"]["10"] - r["fixed"]["path"]["10"] for r in runs.values()]
    assert min(bend) > 0  # west
    assert max(bend) <= 2.5  # by 2.5° or less at 10 miles
    assert (
        f"goes from {fixed['air_ugm3']['AS01']:.2f} to {own['air_ugm3']['AS01']:.2f} µg/m³"
        in readme
    )
    times = [r["resistance"]["deposited_kg"] / r["fixed"]["deposited_kg"] for r in archived]
    assert {f"{x:.1f}" for x in times} == {"4.4"}
    assert "HYSPLIT deposits 4.4 times as much lead in this mode" in readme
    limit = n["iowa_team"]["wipe_limit_ugft2"]
    there = (own["plate_ugft2"], fixed["plate_ugft2"])
    assert "puts {:.1f} µg/ft² there in this mode, against {:.1f}".format(*there) in readme
    assert f"That is {own['plate_ugft2'] / limit:.0f} times the wipes' reporting limit" in readme
    assert f"against {fixed['plate_ugft2'] / limit:.0f}. So in this mode" in readme
    soil, published = modes["table_a_resistance"], n["ground"]["runs"]["hysplit"]
    said = f"goes from {published['highest_ugft2']:.0f} to {soil['highest_ugft2']:.0f} µg/ft²"
    assert said in readme
    assert f"That adds {soil['soil_added_mgkg']:.2f} mg/kg to the top inch of soil" in readme
    assert f"it would add {soil['soil_added_mgkg_all_airborne']:.1f} mg/kg" in readme
    assert published["soil_added_mgkg_all_airborne"] < 1 < soil["soil_added_mgkg_all_airborne"]
    assert "holds only for the published speeds" in readme


def test_the_resistance_runs_sit_beside_the_published_files() -> None:
    """Every file in hysplit-resistance/ has a published twin, and its README names it."""
    resistance = brief_page.README.parent.parent / "hysplit-resistance"
    postmortem = resistance.parent
    about = (resistance / "README.md").read_text(encoding="utf-8")
    files = [p for p in resistance.rglob("*") if p.is_file() and p.name != "README.md"]
    assert len(files) > 60
    for path in files:
        if path.suffix == ".pyc" or "__pycache__" in path.parts:
            continue
        twin = postmortem / path.relative_to(resistance)
        assert twin.is_file(), twin  # the published file at the same path
        name = re.sub(r"\.npz(\.part\d+)?$", ".npz", path.name)
        assert name.startswith("hy_") or f"`{name}`" in about or name in about, name
    assert "HYSPLIT_DEPOSITION=resistance" in about
    assert "`0.0 1.0 0.0 0.0 0.0`" in about


def _table_19() -> tuple[str, str, dict]:
    """Read the brief's text, that text on one line, and its numbers, for Table 19."""
    text = brief_page.README.read_text(encoding="utf-8")
    numbers = json.loads((brief_page.README.parent / "numbers.json").read_text(encoding="utf-8"))
    return text, " ".join(text.split()), numbers


TABLE_19_FIRST = ["rap_251", "era5_251", "an_502"]
TABLE_19_AIRPORTS = [f"airports_{wx}_251" for wx in ("hrrr", "rap", "era5")]
TABLE_19_FIVE = [f"five_{wx}_251" for wx in ("hrrr", "rap", "era5")]


def test_brief_reports_other_analyses_and_a_higher_top() -> None:
    """Table 19: the tracker on the RAP and ERA5 analyses and with a 502 m top, in the text."""
    text, readme, numbers = _table_19()
    other = numbers["other_weather"]
    runs = other["runs"]
    first = TABLE_19_FIRST
    assert list(runs) == [*first, *TABLE_19_AIRPORTS, *TABLE_19_FIVE]
    assert [runs[r]["top_m"] for r in runs] == [250.9, 250.9, 501.8, *[250.9] * 6]
    limit = numbers["monitor"]["lead_limit_ugm3"]["5"]
    line = 0.18  # the map's line, µg/m³
    # the path at 10 miles, as the text gives it, against the HRRR's and the forecast's
    assert [round(2 * runs[r]["path"]["10"]) / 2 for r in first] == [227.0, 222.0, 226.5]
    assert numbers["paths"]["analysis"]["10"] == 214.0
    assert numbers["paths"]["forecast"]["10"] == 228.0
    assert "it is 227° on the RAP and 222° on ERA5, against 214° on the HRRR's and 228°" in readme
    assert "the tracker puts it along about 227° and 222°" in readme
    assert "along about 226°" in readme
    # AS01 is inside the cloud in each of these runs, far above the limit, even in the cells
    # around it
    for r in first:
        assert runs[r]["air_ugm3"]["AS01"] >= line
        assert runs[r]["north_edge_at_as01"] > numbers["sites"]["AS01"]["bearing"]
    times = [runs[r]["min5"]["AS01"]["over_limit"] for r in first]
    assert [round(times[0], -3), round(times[1], -1), round(times[2], -2)] == [21000, 870, 9700]
    assert "at about 21,000 and 870 times the instrument's 5-minute limit" in readme
    assert "about 9,700 times the limit" in readme
    lowest = min(runs[r]["min5"]["AS01"]["around_ugm3"][0] for r in first) / limit
    assert int(lowest) == 37
    assert "even the lowest of the 3 x 3 cells around AS01 is 37 times the limit or more" in readme
    # only the published run of Table 19 leaves AS01 below the limit
    assert numbers["short_peaks"]["runs"]["analysis"]["251"]["AS01"]["min5"] < limit
    assert min(run["min5"]["AS01"]["over_limit"] for run in runs.values()) > 1
    assert "only the published one leaves AS01 below the maker's 5-minute limit" in readme
    # the filter sites: the RAP misses AS06 and AS12, ERA5 misses AS12, the 502 m top none
    air = {r: runs[r]["air_ugm3"] for r in runs}
    assert max(air["rap_251"]["AS06"], air["rap_251"]["AS12"]) < line <= air["rap_251"]["AS13"]
    assert air["era5_251"]["AS12"] < line <= min(air["era5_251"]["AS06"], air["era5_251"]["AS13"])
    assert min(air["an_502"][k] for k in ("AS06", "AS12", "AS13")) >= line
    assert "On the RAP analysis, the tracker's cloud passes north of both sites" in readme
    # the wind at the plant: the HRRR's is nearest the stations' plain mean
    wind = other["wind_at_plant"]
    assert {k: wind[k] for k in ("hrrr", "rap", "era5")} == {
        "hrrr": {"15": 26.0, "16": 29.0},
        "rap": {"15": 38.9, "16": 39.1},
        "era5": {"15": 33.0, "16": 41.0},
    }
    mean = numbers["wider"]["winds_within_16_miles"]
    for hour in ("15", "16"):
        gaps = {wx: abs(wind[wx][hour] - mean[hour]["mean"]) for wx in ("hrrr", "rap", "era5")}
        assert min(gaps, key=gaps.__getitem__) == "hrrr"
    assert "ERA5 gives 33° and 41°, and the RAP 39° at both hours" in readme
    # the table, the sources and the change log; the brief stands on its own folders
    assert "<!-- table:other_weather -->\n| Weather | Wind at the plant" in text
    assert "| HRRR analysis, top 251 m (published) |" in text
    assert "*Table 19. The tracker's published rerun" in text
    assert "## Other weather, and a higher cloud" in text
    for source in (
        "- Benjamin, S. G., and Coauthors, 2016:",
        "- Google Research, 2026: ARCO-ERA5",
        "- Hersbach, H., and Coauthors, 2020:",
        "- NOAA, 2026: Rapid Refresh (RAP)",
        "- NOAA ARL, 2025b: HRRR 3 km Forecast Data Archive",
        "- Zippenfenig, P., 2023:",
    ):
        assert source in text
    assert "which holds one-hour forecasts, not analyses (NOAA ARL 2025b)" in readme
    assert "likely size and direction of the forecast error, not a measured one" not in readme
    # the brief's numbers stand on its own folders; it only links to the plume-direction
    # report, in the section on what that report adds
    assert "plume-direction/data" not in text
    assert "plume-direction/numbers" not in text
    (entry,) = [w for _, w in works_cited.CHANGES if "RAP and ECMWF&rsquo;s ERA5" in w]
    assert "The maps don&rsquo;t change." in entry
    assert "turned to the winds of nearby stations" in entry


def test_brief_reports_runs_turned_to_station_winds() -> None:
    """Table 19: each analysis turned to the winds of nearby stations, in the text."""
    text, readme, numbers = _table_19()
    other = numbers["other_weather"]
    runs = other["runs"]
    airports, five = TABLE_19_AIRPORTS, TABLE_19_FIVE
    assert [runs[r]["turned_to"] for r in airports + five] == ["airports"] * 3 + ["five"] * 3
    limit = numbers["monitor"]["lead_limit_ugm3"]["5"]
    line = 0.18  # the map's line, µg/m³
    bearing = numbers["sites"]["AS01"]["bearing"]
    path = {r: round(2 * runs[r]["path"]["10"]) / 2 for r in airports + five}
    times = {r: runs[r]["min5"]["AS01"]["over_limit"] for r in airports + five}
    lowest = {r: runs[r]["min5"]["AS01"]["around_ugm3"][0] / limit for r in airports + five}
    air = {r: runs[r]["air_ugm3"] for r in airports + five}
    # the three airports: AS01 inside the cloud, even the lowest cell far above the limit
    assert [path[r] for r in airports] == [224.0, 226.0, 224.0]
    assert "the three analyses put the path at 224° to 226° at 10 miles" in readme
    for r in airports:
        assert air[r]["AS01"] >= line
        assert runs[r]["north_edge_at_as01"] > bearing
        assert lowest[r] > 1300
        assert air[r]["AS12"] < line <= min(air[r]["AS06"], air[r]["AS13"])
    over = [round(times[r], d) for r, d in zip(airports, (-3, -3, -2), strict=True)]
    assert over == [17000, 14000, 7600]
    assert "at 7,600 to 17,000 times the limit in its highest 5 minutes" in readme
    assert "more than 1,300 times the limit" in readme
    assert "Turned to the three airports, the analyses cover AS06 and AS13 but not AS12" in readme
    # all five stations: AS01 near the north edge, outside its line on ERA5
    assert [path[r] for r in five] == [219.5, 221.0, 219.0]
    assert "the paths lie at 219° to 221°" in readme
    assert [round(times[r], d) for r, d in zip(five, (-2, -1, 0), strict=True)] == [2000, 360, 29]
    assert "about 2,000 times the limit on the HRRR's analysis, 360 times on the RAP" in readme
    assert air[five[2]]["AS01"] < line
    assert runs[five[2]]["north_edge_at_as01"] < bearing
    assert lowest[five[2]] < 1
    assert "On ERA5, AS01 is just outside the cloud's 0.18 µg/m³ line" in readme
    for r in five:
        assert min(air[r][k] for k in ("AS06", "AS12", "AS13")) >= line
    assert "Turned to their winds, the three analyses put the plume along 219° to 226°" in readme
    assert "29 to 17,000 times the limit" in readme
    # the stations' means weighted by distance are nearer ERA5's wind than the HRRR's
    wind = other["wind_at_plant"]
    assert list(wind) == ["hrrr", "rap", "era5", *(r.removesuffix("_251") for r in airports + five)]
    shown = {"airports": {"15": 36, "16": 40}, "five": {"15": 31, "16": 36}}
    for hour in ("15", "16"):
        for set_key, rounded in shown.items():
            (station,) = {wind[f"{set_key}_{wx}"][hour] for wx in ("hrrr", "rap", "era5")}
            assert round(station) == rounded[hour]
            assert abs(station - wind["era5"][hour]) < abs(station - wind["hrrr"][hour])
    assert "all five stations give 31° and 36°, and the three airports 36° and 40°" in readme
    assert "Both are nearer ERA5's wind than the HRRR's" in readme
    # but the stations disagree, and the road stations read more from the north
    mean = numbers["wider"]["winds_within_16_miles"]
    assert [round(mean[h]["spread"]) for h in ("15", "16")] == [55, 61]
    assert "the stations disagree with each other by 55° to 61°" in readme
    roads = {k: [round(mean[h]["stations"][k]) for h in ("15", "16")] for k in ("RBUI4", "RMPI4")}
    assert roads == {"RBUI4": [22, 33], "RMPI4": [355, 349]}
    assert "US 34 read 22° and 33°, and US 218 read 355° and 349°" in readme
    assert all(f"- Iowa Environmental Mesonet, 2026{x}:" in text for x in "ab")


def test_brief_has_a_plain_english_section() -> None:
    """A short account in plain words comes first; its numbers are the brief's own."""
    text = brief_page.README.read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", text, flags=re.MULTILINE)[:2] == [
        "In plain English",
        "Abstract",
    ]
    readme = " ".join(text.split())
    plain = readme.split("## In plain English")[1].split("## Abstract")[0]
    leads = (
        "The question.",
        "Why the answer isn't simple.",
        "How the brief checks.",
        "Why 7%?",
        "What the reruns show.",
        "What the reruns agree on.",
        "What the measurements show.",
        "Which way did the wind blow?",
        "What is needed.",
        "What this means.",
    )
    assert re.findall(r"\*\*(.+?)\*\*", plain) == list(leads)
    body = readme.split("## Abstract")[1].split("## Revision history")[0]
    for fact in (
        "from 3.6 to 27 miles out",
        "about 230°",
        "about 215°",
        "227° and 222°",
        "219° to 226°",
        "29 to 17,000 times",
        "up to 61°",
        "about 226°",
        "along 205° to 225°",
        "beyond 10 miles",
    ):
        assert fact in plain, fact
        assert fact in body, fact  # the same number, where the brief works it out
    assert "These are model estimates, not measurements." in plain
    assert plain.rstrip().endswith("or if any place is safe. Follow official instructions.")


def test_brief_puts_every_rerun_south_of_the_monitors() -> None:
    """Every rerun on a weather record has its path south of the monitors' line, at each ring.

    Only runs on the forecast reach the line, so the brief can say this plainly.
    """
    numbers = json.loads((brief_page.README.parent / "numbers.json").read_text(encoding="utf-8"))
    xact = [numbers["sites"][x]["bearing"] for x in ("AS01", "AS02", "AS03", "AS04")]
    assert (f"{min(xact):.0f}", f"{max(xact):.0f}") == ("232", "235")

    def paths(node: Any, where: str = "") -> Iterator[tuple[str, float]]:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "path" and isinstance(value, dict):
                    yield from ((f"{where}/{ring}", p) for ring, p in value.items())
                else:
                    yield from paths(value, f"{where}/{key}")

    found = dict(paths(numbers))
    reruns = {k: p for k, p in found.items() if "forecast" not in k and "hy_fc" not in k}
    assert len(reruns) > 100
    assert max(reruns.values()) < min(xact)
    # the 502 m top on the HRRR comes nearest, 228.5° at 5 miles
    assert max(reruns, key=reruns.__getitem__) == "/other_weather/runs/an_502/5"
    # the forecast's own runs reach the line, so the claim is about the records only
    assert max(p for k, p in found.items() if k not in reruns) > min(xact)
    text = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    for words in (
        (
            "Every rerun on the three records puts the cloud's path south of the monitors, "
            "which lie at 232° to 235°."
        ),
        (
            "But a cloud is wide, so a path south of a monitor can still put that monitor "
            "inside the cloud."
        ),
        "put the plume nearer the monitors, but still south of them.",
        "put the cloud nearer the monitors, but still south of their line.",
        "toward 213° to 227° at 10 miles, all south of the monitors.",
    ):
        assert words in text, words


def test_brief_says_no_wind_data_from_the_plant_is_public() -> None:
    """The brief says no wind data from the plant is public yet, not that no one measured it."""
    text = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    body = text[: text.index("## Revision history")].lower()
    said = "no publicly released wind data from the plant is available at this time"
    assert body.count(said) == 4
    assert "no wind data from the plant is public at this time" in body
    for words in ("no one measured", "no wind was measured", "wind was measured at the plant"):
        assert words not in body, words


def test_brief_says_news_and_video_support_the_release_point() -> None:
    """News reports and video support the modeled source; the permit EPA posted redacts it."""
    text = " ".join(brief_page.README.read_text(encoding="utf-8").split())
    body = text[: text.index("## Revision history")].lower()
    assert "official source" not in body
    assert "**the source is from a tip.**" not in body
    assert body.count("news reports and video support") == 5
    assert body.count("the permit application that epa posted redacts") == 5
    assert body.count("(associated press 2026) both show two separate clouds") == 2


def test_brief_says_what_the_plume_direction_report_adds() -> None:
    """The brief quotes the report's findings as the report states them, and links to it.

    The report's own tests check its README against its saved numbers.
    """
    text = brief_page.README.read_text(encoding="utf-8")
    readme = " ".join(text.split())
    report = " ".join(plume_page.README.read_text(encoding="utf-8").split())
    numbers = json.loads((plume_page.REPORT / "numbers.json").read_text(encoding="utf-8"))
    heading = "## What the plume-direction report adds"
    assert text.index(heading) < text.index("## Reproduce it")
    section = readme.split(heading)[1].split(" ## ")[0]
    link = "](../plume-direction/README.md)"
    assert text.count(link) == 2  # in plain English and in this section
    assert link in section
    assert readme.count('("What the plume-direction report adds")') == 2  # Summary and Limits
    pairs = (  # (as the brief says it, as the report says it)
        ("284 model runs", f"{numbers['runs']['all']} computer model runs"),
        ("14 weather sources, with 17 model options", "14 weather sources with 17 model options"),
        ("toward 213° to 227° at 10 miles", "send the cloud toward 213° to 227°"),
        ("hour 0 of each run", "hour 0 of each run"),
        ("within 0.8° of the analysis", "agree within 0.8° in 10 m wind direction"),
        ("height is within 1.4 m", "1.4 m in mixing height"),
        ("differ by only 0.3° at 10 miles", "differ by only 0.3° at 10 miles"),
        ("by 2.6° or less", "by 2.6° or less"),
        ("by 0.5° or less", "by 0.5° or less"),
        ("clockwise by 1.8° to 14°", "clockwise by 1.8° to 14°"),
        ("path to 226.5°", "path to 226.5°"),
        (
            "within 2.8° of the reports on average, with mean absolute errors of 8.1° to 9.3°",
            "within 2.8° of the reports on average, with mean absolute errors of 8.1° to 9.3°",
        ),
        ("4.1 miles apart, and differ by 50° to 70°", "4.1 miles apart, and differ by 50° to 70°"),
        ("weights of their triangle", "weights of their triangle"),
        ("by 6°, to 229°", "triangle weights † | 230° | 229°"),
        ("by 6°, to 229°", "The airports' weights alone move the HRRR's path by 6°"),
        ("goes toward 209°", "road stations only † | 206° | 209°"),
        ("at least 26 times", "at least 26 times the limit"),
        ("none gets more than 3.2 times the limit", "none gets more than 3.2 times the limit"),
        (
            "0.27 to 0.73 µg there for each liter a minute",
            "0.27 to 0.73 µg there for each liter a minute",
        ),
        (
            "The runs at 222° or less put the most at AS06",
            "The runs at 222° or less put the most at AS06",
        ),
        ("223° or more at AS01 or AS13", "223° or more put it at AS01, or at AS13"),
        ("puts the path at 213° to 216°", "puts the path at 213° to 216°"),
        (
            "only the tracker's 213° path leaves AS01 at the cloud's edge",
            "only the tracker's 213° path leaves AS01 at the cloud's edge",
        ),
        ("put it at 223° to 227°", "put it at 223° to 227°"),
    )
    for said, source in pairs:
        assert said in section, said
        assert source in report, source
    # near the plant the analyses turn the wind clockwise of the stations, the HRRR's the least
    near = {m: numbers["skill"]["models"][m]["near"]["mean"] for m in ("hrrr0", "era5", "rap0")}
    assert sorted(near, key=near.__getitem__) == list(near)
    assert (
        "The HRRR does so by {:.0f}° on average, ERA5 by {:.0f}° and the RAP by {:.0f}°".format(
            *near.values()
        )
        in section
    )
    assert "safe" not in section.lower()
    (entry,) = [w for d, w in works_cited.CHANGES if "plume-direction report" in w]
    assert "In plain English" in entry
