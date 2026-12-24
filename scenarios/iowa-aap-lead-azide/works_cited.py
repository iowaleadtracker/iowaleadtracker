"""References and key assumptions for the iowaleadtracker.com page.

The references follow the American Meteorological Society (AMS) author-date style: one
alphabetical list, AMS journal abbreviations, bold volume numbers, "and Coauthors" past
eight authors, and in-text citations of the form ``Church (1969)`` or ``(MACTEC 2008)``.

Every entry was checked against the publisher, a library index, or the issuing agency on
20 November 2026. make_map_picker.py uses this module.
"""

from __future__ import annotations

import datetime as dt
import html
from typing import Any
from zoneinfo import ZoneInfo

SITE_TZ = ZoneInfo("America/Chicago")  # the date readers are told they accessed the map
ASSUME_HEAD = (
    '<thead><tr><th scope="col">What</th><th scope="col">Value used</th>'
    '<th scope="col">Basis</th></tr></thead>'
)


def _a(url: str, text: str | None = None) -> str:
    return f'<a href="{html.escape(url)}" rel="noopener">{html.escape(text or url)}</a>'


def doi(d: str) -> str:
    """Return a link to a DOI, shown as its full https://doi.org/ address (AMS style)."""
    return _a(f"https://doi.org/{d}")


#: Where the model, saved forecasts, assumptions and tests are published.
SOURCE_URL = "https://github.com/iowaleadtracker/iowaleadtracker"
# The spread-method cross-check (HYSPLIT and tracer data) linked from the methodology table.
TURBULENCE_URL = SOURCE_URL + "/blob/main/TURBULENCE.md"
# The preliminary analysis of where EPA's continuous lead monitors sat: its page on the site
# (built by brief_page.py from the brief's README) and its folder in the repository.
ANALYSIS_PATH = "/monitor-placement/"
ANALYSIS_URL = "https://iowaleadtracker.com" + ANALYSIS_PATH
ANALYSIS_FOLDER = "scenarios/iowa-aap-lead-azide/postmortem/monitor-placement-brief"
ANALYSIS_FOLDER_URL = f"{SOURCE_URL}/tree/main/{ANALYSIS_FOLDER}"
# The plume-direction report, which compares 284 model runs of the cloud's path: its page on
# the site (built by plume_page.py from the report's README) and its folder.
PLUME_PATH = "/plume-direction/"
PLUME_URL = "https://iowaleadtracker.com" + PLUME_PATH
PLUME_FOLDER = "scenarios/iowa-aap-lead-azide/postmortem/plume-direction"
PLUME_FOLDER_URL = f"{SOURCE_URL}/tree/main/{PLUME_FOLDER}"
#: The site's role inbox (no personal name; see the README's writing rules).
CONTACT_EMAIL = "contact@iowaleadtracker.com"
#: The site's Instagram account, for updates.
INSTAGRAM_HANDLE = "iowaleadtracker"
INSTAGRAM_URL = f"https://www.instagram.com/{INSTAGRAM_HANDLE}/"
#: The site says this wherever these appear, so that no one reads either as a safety hotline.
CONTACT_LIMIT = "Neither can tell you whether you\u2019re safe; follow official instructions."
CONTACT_HTML = (
    f'Questions or corrections: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>. '
    f'Updates: <a href="{INSTAGRAM_URL}" rel="noopener">Instagram @{INSTAGRAM_HANDLE}</a>. '
    f"{CONTACT_LIMIT}"
)
CONTACT_TEXT = (
    f"Questions or corrections: {CONTACT_EMAIL}. Updates: Instagram @{INSTAGRAM_HANDLE}, "
    f"{INSTAGRAM_URL}. {CONTACT_LIMIT}"
)
#: The site's licenses (README, "License"): the maps, text and images are CC BY 4.0, and the
#: code is MIT. The weather data (Open-Meteo) and basemap tiles (Esri) keep their own terms.
CONTENT_LICENSE = "CC BY 4.0"
CONTENT_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
CODE_LICENSE = "MIT"
CODE_LICENSE_URL = "https://opensource.org/licenses/MIT"
LICENSE_OTHERS = (
    "Weather data: Open-Meteo, CC BY 4.0. Basemap tiles: Esri, under Esri\u2019s terms."
)
LICENSE_HTML = (
    f"Maps, text and images: {_a(CONTENT_LICENSE_URL, CONTENT_LICENSE)}. "
    f"Code: {_a(CODE_LICENSE_URL, CODE_LICENSE)}. {LICENSE_OTHERS}"
)
LICENSE_TEXT = (
    f"License: maps, text and images {CONTENT_LICENSE} ({CONTENT_LICENSE_URL}); code "
    f"{CODE_LICENSE} ({CODE_LICENSE_URL}). {LICENSE_OTHERS}"
)
#: Stories, newsletters and posts that mention the Iowa Lead Tracker, oldest first:
#: (outlet, date, URL).
#: Link the original publisher, not a syndicated copy (the Free Press story also ran on
#: Yahoo News). Add one only after you read what it says about the map.
MENTIONS_HEAD = "Mentions of the Iowa Lead Tracker."
MENTIONS = [
    # J. Williams, "Army's munition explosion plans delayed. How it could change the risks,"
    # updated Nov. 23, 2026, 3:40 p.m. ET; read in full Nov. 23. It says: "Initial maps
    # showed the lead plume extending northward, however, the Iowa Lead Tracker website now
    # shows the plume potentially moving southwest."
    (
        "Detroit Free Press",
        "Nov. 23, 2026",
        (
            "https://www.freep.com/story/news/local/michigan/2026/11/23/"
            "army-lead-azide-munitions-michigan-explosion/92924794007/"
        ),
    ),
    # J. Esposito, "Did Army detonate lead azide stockpile in crucial area for US food
    # supply? Here's context," Snopes, published Nov. 25, 2026; read in full Nov. 26. It
    # says: "For up-to-date information on the spread of the plume, the U.S. Army is
    # releasing lead azide deposition maps. In addition, the open-source tracking
    # alternative Iowa Lead Tracker, which is independent of the Army, is also tracking the
    # plume."
    ("Snopes", "Nov. 25, 2026", "https://www.snopes.com/fact-check/army-lead-azide-food-supply/"),
    # B. Potter, "Reading List 11/28/2026," Construction Physics (newsletter), published
    # Nov. 28, 2026; read in full Nov. 28. A link in a weekly reading list, not a news story.
    # It says: "And because we're in a Golden Age of dashboards, someone built an online
    # tracker estimating the dispersal of the resulting dust cloud. [Iowa Lead Tracker]"
    (
        "Construction Physics (newsletter)",
        "Nov. 28, 2026",
        "https://www.construction-physics.com/p/reading-list-11282026",
    ),
    # S. Smith, R. Kroutil and M. Thomas, "11-28-26 Update: Post Army Detonation of Lead
    # Azide in Middletown, Iowa," posted by Scott Smith (admin) in the public Facebook group
    # Blue Shirt Justice League, Nov. 28, 2026, 5:52 p.m. (the group's own statement, with a
    # PDF); read in full Nov. 30 from the PDF in that post. It links the site
    # (https://iowaleadtracker.com/#0900-mid) and says: "What appears to be the most accurate
    # preliminary analysis of the actual plume from the detonation is the link here". It
    # quotes the site's Nov. 28 preliminary-analysis paragraph and reprints the site's NOAA
    # HYSPLIT map with its key. Its other claims are the group's own.
    (
        "Blue Shirt Justice League (Facebook)",
        "Nov. 28, 2026",
        "https://www.facebook.com/groups/541396761947002/posts/1157678810318791/",
    ),
    # H. Sherif, "Independent team probes lead contamination after US Army Iowa
    # detonations," Al Jazeera, published Dec. 1, 2026; read in full Dec. 1. It does not
    # link the site. It says: "But an analysis published by the Iowa Lead Tracker, an online
    # project, used data from the National Oceanic and Atmospheric Administration (NOAA) to
    # place the plume's trajectory farther south." and "The Iowa Lead Tracker cautions that
    # its findings are preliminary, unofficial and subject to peer review." Its other claims
    # (the monitors, the Blue Shirt Justice League's testing) are its own and its sources'.
    (
        "Al Jazeera",
        "Dec. 1, 2026",
        (
            "https://www.aljazeera.com/news/2026/12/1/"
            "independent-team-probes-lead-contamination-after-us-army-iowa-detonations"
        ),
    ),
    # University of Iowa IIHR, "Lead Azide Detonation Monitoring Results," the preliminary
    # results of the University of Iowa team (CHEEC and the EHSRC) that monitored air,
    # soil, dust and surfaces at 14 sites along the plume path; posted Dec. 2, 2026, read
    # in full Dec. 2. It does not link the site. Its acknowledgements thank "Frederick
    # Galoso, for updated plume dispersion models" (sic: Fredrick). Its findings, among
    # them no detectable lead on wipes at six sites, are the team's own.
    (
        "University of Iowa IIHR",
        "Dec. 2, 2026",
        "https://iihr.uiowa.edu/lead-azide-detonation-monitoring-results",
    ),
    # M. Price, "Scientists who built EPA's air detection system say its sensors likely
    # missed Iowa lead plume," CBS News Chicago, published Dec. 22, 2026, updated Dec. 23,
    # 12:56 p.m. CST; read in full Dec. 24. It links the site
    # (https://iowaleadtracker.com/#0900-mid) and interviews its author. It says:
    # "Kroutil's analysis pulls from the Iowa Lead Tracker, an open-source modeling map and
    # analysis tool that uses the federal government's weather data and scientifically backed
    # plume models to track potential lead dispersal from the detonation." Its other claims
    # (the sensors, the samples, the ASPECT plane) are its own and its sources'.
    (
        "CBS News Chicago",
        "Dec. 22, 2026",
        (
            "https://www.cbsnews.com/chicago/news/"
            "scientists-question-epa-sensor-placement-iowa-lead-azide-detonation/"
        ),
    ),
]
#: A bulleted list, one mention per line, in the order of MENTIONS.
MENTIONS_HTML = (
    '<ul class="mentions">'
    + "".join(
        f'<li><a href="{url}" rel="noopener">{outlet}</a>, {date}</li>'
        for outlet, date, url in MENTIONS
    )
    + "</ul>"
)
ACCESSED = "accessed 20 November 2026"

# Alphabetical by first author, then year. HTML.
REFERENCES = [
    "AMS, 2026: Rain. Glossary of Meteorology, American Meteorological Society, accessed "
    "23 November 2026, " + _a("https://glossary.ametsoc.org/wiki/Rain") + ".",
    "Associated Press, 2026: Federal appeals court clears way for U.S. Army to detonate "
    "degraded bomb-making material in Iowa. Published by KCRG-TV9, 23 November 2026, accessed "
    "23 November 2026, "
    + _a(
        "https://www.kcrg.com/2026/11/23/"
        "federal-appeals-court-clears-way-us-army-detonate-degraded-bomb-making-material-iowa/"
    )
    + ".",
    (
        "Aurell, J., B. K. Gullett, D. Tabor, R. K. Williams, W. Mitchell, and M. R. Kemme, 2015: "
        "Aerostat-based sampling of emissions from open burning and open detonation of military "
        "ordnance. <i>J. Hazard. Mater.</i>, <b>284</b>, 108&ndash;120."
    ),
    "Barad, M. L., Ed., 1958: Project Prairie Grass, a field program in diffusion. Geophys. "
    "Res. Pap. 59, AFCRC-TR-58-235, Air Force Cambridge Research Center; data as distributed "
    "by J. S. Irwin, " + _a("https://harmo.org/jsirwin/Tracer_Data.html") + ".",
    "Barton, T., and R. Opsahl, 2026: Court lifts administrative stay, allowing lead azide "
    "detonation to move forward. Iowa Public Radio, 22 November 2026, updated 23 November 2026, "
    "accessed 23 November 2026, "
    + _a(
        "https://www.iowapublicradio.org/ipr-news/2026-11-23/court-lifts-stay-block-iowa-lead-detonation"
    )
    + ".",
    "Billingham, E., and T. Barton, 2026: What public health experts say about Friday&rsquo;s "
    "lead azide detonation. Iowa Public Radio, 19 November 2026, "
    f"{ACCESSED}, "
    + _a(
        "https://www.iowapublicradio.org/environment/2026-11-19/army-lead-detonation-public-health-safety-risks"
    )
    + ".",
    (
        "Briggs, G. A., 1973: Diffusion estimation for small emissions. ATDL Contribution File "
        "No. 79, Atmospheric Turbulence and Diffusion Laboratory, NOAA. Preliminary draft, "
        "TID-28289, " + _a("https://www.osti.gov/biblio/5118833") + "."
    ),
    "Church, H. W., 1969: Cloud rise from high-explosives detonations. Sandia Laboratories "
    "Rep. SC-RR-68-903, " + _a("https://www.osti.gov/biblio/4798257") + ".",
    (
        "Cunningham, E., 1910: On the velocity of steady fall of spherical particles through fluid "
        "medium. <i>Proc. Roy. Soc. London</i>, <b>83A</b>, 357&ndash;365, "
        + doi("10.1098/rspa.1910.0024")
        + "."
    ),
    "Deliso, M., and J. M. Volack, 2026: Army postpones plan to detonate nearly 10,000 pounds of "
    "lead azide until Monday. ABC News, 19 November 2026, "
    f"{ACCESSED}, "
    + _a("https://abcnews.com/US/iowa-army-plant-lead-azide-detonation/story?id=138261613")
    + ".",
    "DOE, 1994: Airborne release fractions/rates and respirable fractions for nonreactor "
    "nuclear facilities. DOE-HDBK-3010-94, U.S. Department of Energy (reaffirmed 2013), "
    + _a("https://www.energy.gov/sites/default/files/2026-04/DOE-HDBK-3010_V1_Reaffirm_2013.pdf")
    + ".",
    "DOE, 2025: Protective Action Criteria (PAC) database. U.S. Department of Energy, data "
    f"exported 3 December 2025, {ACCESSED}, " + _a("https://emhub1.energy.gov/pacteel") + ".",
    "Dowell, D. C., and Coauthors, 2022: The High-Resolution Rapid Refresh (HRRR): An hourly "
    "updating convection-allowing forecast model. Part I: Motivation and system description. "
    "<i>Wea. Forecasting</i>, <b>37</b>, 1371&ndash;1395, " + doi("10.1175/WAF-D-21-0151.1") + ".",
    (
        "Draxler, R. R., 1976: Determination of atmospheric diffusion parameters. <i>Atmos. "
        "Environ.</i>, <b>10</b>, 99&ndash;105, "
        + doi("10.1016/0004-6981(76)90226-2")
        + ". (Functions as given by Scire et al. 2000.)"
    ),
    # HYSPLIT's particles in the vertical, an option for comparison (--vertical particles):
    # read Eqs. 53-58, 61-73, 86 and 88 and sec. 4.5-5.2 in the 2014 revision.
    "Draxler, R. R., and G. D. Hess, 1997: Description of the HYSPLIT_4 modeling system. "
    "NOAA Tech. Memo. ERL ARL-224, NOAA Air Resources Laboratory, revised September 2014, "
    + _a("https://repository.library.noaa.gov/view/noaa/31133")
    + ".",
    "Emerson, E. W., and Coauthors, 2020: Revisiting particle dry deposition and its role in "
    "radiative effect estimates. <i>Proc. Natl. Acad. Sci. USA</i>, <b>117</b>, "
    "26&thinsp;076&ndash;26&thinsp;082, " + doi("10.1073/pnas.2014761117") + ".",
    "EPA Press Office, 2026a: EPA releases initial water source lab results indicating "
    "Wednesday&rsquo;s controlled detonation in Iowa did not result in an elevation of lead in "
    "water bodies that serve as sources of drinking water. News release, U.S. Environmental "
    "Protection Agency, 28 November 2026, accessed 28 November 2026, "
    + _a(
        "https://www.epa.gov/newsreleases/epa-releases-initial-water-source-lab-results-indicating-wednesdays-controlled"
    )
    + ".",
    # read Nov. 29: "results for 64 post-detonation water samples, both drinking water
    # sources and recreational sources, have been released", each on EPA's Iowa Data map
    "EPA Press Office, 2026b: New lab results: EPA provides public update on latest sample "
    "results regarding Army&rsquo;s controlled detonation in Iowa. News release, U.S. "
    "Environmental Protection Agency, 28 November 2026, accessed 29 November 2026, "
    + _a(
        "https://www.epa.gov/newsreleases/new-lab-results-epa-provides-public-update-latest-sample-results-regarding-armys"
    )
    + ".",
    # read in full Nov. 30: "61 lab results from all air cassettes which were placed at 39
    # locations", "All air cassette samples came back as non-detect for lead", "over 3,300
    # samples", "1,632 samples were collected pre-detonation. 1,697 post-detonation samples
    # have been collected as of today at 5:45 pm CT"; no method or detection limit given
    "EPA Press Office, 2026c: New lab results: EPA provides update on latest sample results "
    "received regarding Army&rsquo;s controlled detonation in Iowa. News release, U.S. "
    "Environmental Protection Agency, 29 November 2026, accessed 30 November 2026, "
    + _a(
        "https://www.epa.gov/newsreleases/new-lab-results-epa-provides-update-latest-sample-results-received-regarding-armys"
    )
    + ".",
    # read in full Dec. 1: "lab results from 114 pre- and post-detonation samples from 57
    # locations of soil from non-structures, all of which have come back within or below
    # background lead levels for the area", "four additional locations that have
    # pre-detonation results, with post-detonation results pending", "awaiting further soil
    # sample results in the geographic areas immediately around IAAAP", "background amounts
    # of lead in soil in Iowa range between 8.4 to 38.2 mg/kg", "1,634 samples were collected
    # pre-detonation. 1,707 post-detonation samples have been collected as of today at 1:30pm
    # CT"; no amounts, and no method or detection limit for lead
    "EPA Press Office, 2026d: New lab results: EPA provides first soil update on latest "
    "sample results received regarding Army&rsquo;s controlled detonation in Iowa. News "
    "release, U.S. Environmental Protection Agency, 30 November 2026, accessed 1 December "
    "2026, "
    + _a(
        "https://www.epa.gov/newsreleases/new-lab-results-epa-provides-first-soil-update-latest-sample-results-received"
    )
    + ".",
    # read in full Dec. 2: "the data set for over 100 pre- and post-detonation soil samples",
    # "taken from over 50 locations", "indicates that there was no deposition of lead in
    # soil", "56 pre- and post-detonation samples from 28 locations registered 'not detected'
    # readings for lead", "not found at or above the established 'reporting limit'",
    # "marginal increases or decreases were recorded", "regional background levels, which
    # range from 8.4mg/kg to 38.2mg/kg", "1,634 samples were collected pre-detonation. 1,743
    # post-detonation samples have been collected as of yesterday at 5:30 pm CT", "To request
    # free soil lead sampling ... email: R7-IAAAP@epa.gov"; no method or reporting limit
    "EPA Press Office, 2026e: New data set: EPA affirms commitment to transparency, publicly "
    "releases initial soil sampling data within a week of Army&rsquo;s controlled detonation "
    "in Iowa. News release, U.S. Environmental Protection Agency, 2 December 2026, accessed "
    "2 December 2026, "
    + _a(
        "https://www.epa.gov/newsreleases/new-data-set-epa-affirms-commitment-transparency-publicly-releases-initial-soil"
    )
    + ".",
    # read in full 4 December 2026: "EPA is supplementing the 64 water samples released on
    # November 28, 2026, with more than 40 additional samples", "the data set indicates that
    # there was no deposition of lead in water as a result of the controlled detonation",
    # "Only four samples from three locations registered detectable levels of lead", "well
    # below EPA's current lead action level of 15 parts per billion (ppb)", "attributable to
    # background levels of lead in the environment that existed prior to the controlled
    # detonation and inherent variability in sampling results"; a non-detect "represents the
    # lowest level at which the testing can reliably measure and report lead". It names no
    # place, amount or flag, and doesn't say which four samples it means.
    "EPA Press Office, 2026f: New data set: EPA releases robust water data set following "
    "Army&rsquo;s controlled detonation of lead azide in Iowa. News release, U.S. Environmental "
    "Protection Agency, 3 December 2026, accessed 4 December 2026, "
    + _a(
        "https://www.epa.gov/newsreleases/new-data-set-epa-releases-robust-water-data-set-following-armys-controlled-detonation"
    )
    + ".",
    # read in full 6 December 2026: EPA scientists "have concluded that the controlled
    # detonation was not a lead deposition event, meaning the controlled detonation did not
    # produce an increase of lead in air, soil, water, or dust outside of IAAAP", "after all
    # air monitoring and sampling results came back as non-detect for lead"; "supplemental
    # water data from 30 unique facilities or locations", "17 unique public water system
    # facilities and 13 recreational water sample locations"; "One facility had a post
    # detonation intake sample result slightly above non-detect"; "Three of the locations had
    # a pre-controlled detonation sample result above non-detect"; "attributable to normal
    # variation in sampling". It names no location or amount and releases no dust results.
    "EPA Press Office, 2026g: EPA scientists conclude controlled detonation at Iowa Army "
    "Ammunition Plant was not a lead deposition event, agency continues to release new data. "
    "News release, U.S. Environmental Protection Agency, 5 December 2026, accessed 6 December "
    "2026, "
    + _a(
        "https://www.epa.gov/newsreleases/epa-scientists-conclude-controlled-detonation-iowa-army-ammunition-plant-was-not-lead"
    )
    + ".",
    # read in full 23 December 2026: "These results reaffirm the conclusion of EPA career
    # scientists that the controlled detonation at IAAAP was not a lead deposition event"; "51
    # unique locations had pre- and/or post-detonation samples above EPA's residential soil
    # screening level of 200 mg/kg"; screening levels for dust of 5 (interior) and 100
    # (exterior) ug/ft2; "All but two previously released residential tap water locations were
    # below EPA's current lead action level"; EPA "deployed resampling at those locations". It
    # names no location.
    "EPA Press Office, 2026h: New lab results: EPA releases additional data sample results for "
    "lead and non-lead in air, soil, dust, and water regarding Army&rsquo;s controlled "
    "detonation in Iowa. News release, U.S. Environmental Protection Agency, 23 December 2026, "
    "accessed 23 December 2026, "
    + _a(
        "https://www.epa.gov/newsreleases/new-lab-results-epa-releases-additional-data-sample-results-lead-and-non-lead-air-soil"
    )
    + ".",
    # The map's "EPA's map" links open the app inside this viewer (tools/refresh_epa.py):
    # "Response Sample Data Viewer v8", item 098661ee8a4a4a7c8c5cd3cb2a43aa11, on the web map
    # ef0aa7afce004f7ab17231c5991f1144. The residential counts by area are in its layers
    # "Residential Summaries by direction" and "Residential Summary" (service
    # IA_AAP_Res_Quad).
    "EPA Region 7, 2026a: Iowa Army Ammunition Plant response data viewer (continuous lead "
    "monitors, air sampling stations, and residential results by area). ArcGIS Experience, "
    "U.S. Environmental Protection Agency, accessed 25 November and 23 December 2026, "
    + _a("https://experience.arcgis.com/experience/1ddcf8b9d8314971b00dac8893ae9cd6")
    + ".",
    # one page, created 23 December 2026, 3:56 p.m. CST; transcribed in
    # epa_residential_summary.json. "*Reporting limits were used where results came back
    # non-detect"
    "EPA Region 7, 2026b: Summary of US EPA residential sampling results, Iowa Army Ammunition "
    "Plant response. U.S. Environmental Protection Agency, 23 December 2026, accessed 23 "
    "December 2026, "
    + _a(
        "https://response.epa.gov/sites/17211/files/Summary%20of%20EPA%20Residential%20Sampling%20Results.pdf"
    )
    + ".",
    # soil at 27 properties (PH-01 to PH-27), all sampled Nov. 26; no addresses or positions
    "EPA Region 7, 2026c: Community property data (summary of US EPA sampling results, Iowa "
    "Army Ammunition Plant response). U.S. Environmental Protection Agency, accessed 23 "
    "December 2026, "
    + _a("https://response.epa.gov/sites/17211/files/Community%20Property%20Data.pdf")
    + ".",
    (
        "EPA, 1978: National ambient air quality standards for lead. <i>Fed. Regist.</i>, "
        "<b>43</b>, "
        "46246."
    ),
    # The ISC3 models' particle dry deposition, an option for comparison (--deposition isc3).
    "EPA, 1995: User&rsquo;s guide for the Industrial Source Complex (ISC3) dispersion models. "
    "Volume II: Description of model algorithms. EPA-454/B-95-003b, U.S. Environmental "
    "Protection Agency, September 1995, "
    + _a("https://gaftp.epa.gov/Air/aqmg/SCRAM/models/other/isc3/isc3v2.pdf")
    + ".",
    "EPA, 1999: Compendium Method TO-15: Determination of volatile organic compounds (VOCs) "
    "in air collected in specially-prepared canisters and analyzed by gas "
    "chromatography/mass spectrometry (GC/MS). <i>Compendium of Methods for the Determination "
    "of Toxic Organic Compounds in Ambient Air</i>, 2nd ed., EPA/625/R-96/010b, U.S. "
    "Environmental Protection Agency, accessed 28 November 2026, "
    + _a("https://www.epa.gov/sites/default/files/2019-11/documents/to-15r.pdf")
    + ".",
    # AERMOD's particle dry deposition, Method 1, an option for comparison (--deposition aermod).
    # The pages are dated 19 March 2004; EPA (2026a) lists the document as U.S. EPA (2003b).
    "EPA, 2004: AERMOD deposition algorithms &ndash; Science document (revised draft). U.S. "
    "Environmental Protection Agency, 19 March 2004, accessed 8 December 2026, "
    + _a("https://gaftp.epa.gov/Air/aqmg/SCRAM/models/preferred/aermod/aer_scid.pdf")
    + ".",
    (
        "EPA, 2008: National ambient air quality standards for lead. <i>Fed. Regist.</i>, "
        "<b>73</b>, "
        "66964. Codified at 40 CFR 50.16."
    ),
    (
        "EPA, 2016: Review of the national ambient air quality standards for lead. <i>Fed. "
        "Regist.</i>, <b>81</b>, 71906."
    ),
    (
        "EPA, 2024a: Reconsideration of the dust-lead hazard standards and dust-lead "
        "post-abatement clearance levels. <i>Fed. Regist.</i>, <b>89</b>, 89456. Codified at "
        "40 CFR 745.227(e)(8)(viii)."
    ),
    "EPA, 2024b: National Lead Laboratory Accreditation Program: Laboratory quality standards "
    "for recognition, revision 4.0. U.S. Environmental Protection Agency, October 2024, "
    "accessed 26 November 2026, "
    + _a(
        "https://www.epa.gov/system/files/documents/2024-10/final-lqsr-4.0_document_10.10.2024.pdf"
    )
    + ".",
    "EPA, 2026a: AERMOD model formulation. EPA-454/B-26-003, U.S. Environmental Protection "
    "Agency, July 2026, "
    + _a("https://gaftp.epa.gov/aqmg/SCRAM/models/preferred/aermod/aermod_mfd.pdf")
    + ".",
    "EPA, 2026b: Emergency hazardous waste management facility permit for storage and treatment "
    "of lead azide, Iowa Army Ammunition Plant. EPA RCRA ID IA7213820445, U.S. EPA Region 7, "
    "13 November 2026, "
    + _a(
        "https://www.epa.gov/system/files/documents/2026-11/iaaap-emergency-permit-for-treatment-and-storage-final_redacted.pdf"
    )
    + ".",
    "EPA, cited 2026: AP-42, fifth edition, volume I, chapter 15: Ordnance detonation. U.S. "
    "Environmental Protection Agency, "
    + _a(
        "https://www.epa.gov/air-emissions-factors-and-quantification/ap-42-fifth-edition-volume-i-chapter-15-ordnance-1"
    )
    + ".",
    # Ermak's solution with settling and a deposition condition at the ground, as Lushi and
    # Stockie (2010, eqs. 8 and 9) give it, checks the model's tilted puff in
    # tests/test_dispersion.py (MODEL.md, Vertical).
    "Ermak, D. L., 1977: An analytical model for air pollutant transport and deposition from a "
    "point source. <i>Atmos. Environ.</i>, <b>11</b>, 231&ndash;237, "
    + doi("10.1016/0004-6981(77)90140-8")
    + ". (Solution as given by Lushi and Stockie 2010.)",
    # The code behind CALPUFF's dry deposition option (--deposition calpuff): its reference
    # height, stability correction and fixed constants (subroutines DRYI, VDP1, VDCOMP, DRY).
    "Exponent, 2015: CALPUFF version 5.8.5, level 151214. Source code (calpuff.for), Exponent, "
    "Inc., accessed 8 December 2026, "
    + _a("https://calpuff.org/calpuff/download/EPA_Files/CALPUFF_v5.8.5.zip")
    + "; the version officially approved by the U.S. EPA, as its download page gives it, "
    + _a("https://calpuff.org/calpuff/download/download.htm")
    + ".",
    (
        "FEMA, 2026: Imminent Threat Alert: planned, controlled detonation at Iowa Army "
        "Ammunition Plant in Middletown Wed, Nov 25 at 9 AM. Wireless Emergency Alert, Federal "
        "Emergency Management Agency, 24 November 2026 (as received on a phone near the plant; "
        "no public web address)."
    ),
    "Finn, D., K. L. Clawson, R. M. Eckman, H. Liu, E. S. Russell, Z. Gao, and S. Brooks, "
    "2016: Project Sagebrush: Revisiting the value of the horizontal plume spread parameter "
    "&sigma;<sub>y</sub>. <i>J. Appl. Meteor. Climatol.</i>, <b>55</b>, 1305&ndash;1322, "
    + doi("10.1175/JAMC-D-15-0283.1")
    + ".",
    "Fournier, J. D., 1999: Reflectivity-rainfall rate relationships in operational meteorology. "
    "National Weather Service Forecast Office, Tallahassee, FL, accessed 23 November 2026, "
    + _a("https://www.weather.gov/tae/research-zrpaper")
    + ".",
    (
        "Gifford, F. A., 1961: Use of routine meteorological observations for estimating "
        "atmospheric dispersion. <i>Nucl. Saf.</i>, <b>2</b> (4), 47&ndash;51."
    ),
    "Harris, C. R., and Coauthors, 2020: Array programming with NumPy. <i>Nature</i>, <b>585</b>, "
    "357&ndash;362, " + doi("10.1038/s41586-020-2649-2") + ".",
    (
        "Heffter, J. L., 1965: The variation of horizontal diffusion parameters with time for "
        "travel periods of one hour or longer. <i>J. Appl. Meteor.</i>, <b>4</b>, "
        "153&ndash;156, "
        + doi("10.1175/1520-0450(1965)004<0153:TVOHDP>2.0.CO;2")
        + ". (As given by Scire et al. 2000.)"
    ),
    "Homann, S. G., and F. Aluzzi, 2014: HotSpot health physics codes, version 3.0: User&rsquo;s "
    "guide. LLNL-SM-636474, Lawrence Livermore National Laboratory, 27 August 2014, "
    + _a("https://narac.llnl.gov/sites/narac/files/2024-02/HotSpot-UserGuide-3-0.pdf")
    + ".",
    "Honeywell, cited 2026: AreaRAE Pro RAEMet sensor. Product page, RAE Systems by "
    "Honeywell, accessed 28 November 2026, "
    + _a(
        "https://automation.honeywell.com/us/en/products/gas-and-flame-detection/portables/multi-gas/arearae-pro-raemet-sensor"
    )
    + ".",
    # Read in full 6 December 2026; quoted in forecast_summary.py (ILLINOIS_EPA_FOUND).
    "Illinois EPA, 2026: Illinois continues to push federal officials for sampling data after "
    "lead azide detonation in Iowa. News release, Illinois Environmental Protection Agency, "
    "2 December 2026, accessed 6 December 2026, "
    + _a(
        "https://epa.illinois.gov/about-us/illinois-epa-news/il-continues-push-after-lead-azide-detonation.html"
    )
    + ".",
    "Iowa Environmental Mesonet, 2026: ASOS observations for Burlington (BRL), Fort Madison "
    "(FSW) and Mount Pleasant (MPZ), Iowa, 25 November 2026, 8:30&ndash;10:30 a.m. CST. Iowa "
    "State University, accessed 26 November 2026, "
    + _a("https://mesonet.agron.iastate.edu/request/download.phtml?network=IA_ASOS")
    + ".",
    "Iowa HHS, 2026: Planned lead azide detonation fact sheet&mdash;November 23, 2026. Iowa "
    f"Department of Health and Human Services, {ACCESSED}, "
    + _a("https://hhs.iowa.gov/media/19822/download?inline=")
    + ".",
    "Iowa&rsquo;s News Now, 2026: Middletown officials say normal activities can resume "
    "following lead azide detonation. CBS2 Iowa, 25 November 2026, accessed 25 November 2026, "
    + _a(
        "https://cbs2iowa.com/news/local/"
        "middletown-officials-say-normal-activities-can-resume-following-lead-azide-detonation"
    )
    + ".",
    (
        "Kantha, L. H., and C. A. Clayson, 2000: <i>Small Scale Processes in Geophysical Fluid "
        "Flows</i>. International Geophysics Series, Vol. 67, Academic Press. (As given by "
        "Draxler and Hess 1997.)"
    ),
    "KCCI, 2026: Court records: Army plans to detonate lead azide by Tuesday. KCCI 8 News, "
    "22 November 2026, accessed 22 November 2026, "
    + _a("https://www.kcci.com/article/lead-azide-bomb-detonation-iowa-tuesday/74499570")
    + ".",
    "KCRG, 2026: Trump orders the Army not to detonate bomb-making chemicals in Iowa without "
    "court approval. KCRG-TV9, 23 November 2026, accessed 23 November 2026, "
    + _a("https://www.kcrg.com/2026/11/23/president-trump-orders-military-pause-iowa-detonation/")
    + ".",
    (
        "Legg, B. J., and M. Raupach, 1982: Markov chain simulation of particle dispersion "
        "in inhomogeneous flows: The mean drift velocity induced by a gradient in Eulerian "
        "velocity variance. <i>Bound.-Layer Meteor.</i>, <b>24</b>, 3&ndash;13. (As given by "
        "Draxler and Hess 1997.)"
    ),
    "Lis, A., 2026: Here&rsquo;s how Army plans to minimize toxic lead dust following Iowa "
    "ammunitions blast. Shaw Local, 24 November 2026, accessed 25 November 2026, "
    + _a(
        "https://www.shawlocal.com/news/2026/11/24/"
        "heres-how-army-plans-to-minimize-toxic-lead-dust-following-iowa-ammunitions-blast/"
    )
    + ".",
    # read in the arXiv copy (0908.1589v1): eq. 8, the ground condition
    # K dc/dz + W_set c = W_dep c with W_dep the whole deposition velocity, settling
    # included; eq. 9, Ermak's (1977) solution with W_o = W_dep - W_set / 2
    "Lushi, E., and J. M. Stockie, 2010: An inverse Gaussian plume approach for estimating "
    "atmospheric pollutant emissions from multiple point sources. <i>Atmos. Environ.</i>, "
    "<b>44</b>, 1097&ndash;1107, "
    + doi("10.1016/j.atmosenv.2009.11.039")
    + ". Preprint: "
    + _a("https://arxiv.org/abs/0908.1589", "arXiv:0908.1589")
    + ".",
    "MACTEC Federal Programs, 2008: Emission factors developed based on Exploding Ordnance "
    "Emission Study Phase II Series 7 testing conducted at Aberdeen Proving Ground, Maryland. "
    "Draft background report, AP-42 5th ed., Chapter 15, U.S. Army Environmental Command and "
    "U.S. EPA, "
    + _a("https://www.epa.gov/sites/default/files/2020-11/documents/b15_eo7_draft_feb08.pdf")
    + ".",
    "Mailler, S., L. Menut, A. Cholakian, and R. Pennel, 2023: AerSett v1.0: A simple and "
    "straightforward model for the settling speed of big spherical atmospheric aerosols. "
    "<i>Geosci. Model Dev.</i>, <b>16</b>, 1119&ndash;1127, "
    + doi("10.5194/gmd-16-1119-2023")
    + ".",
    "McFate, L., 2026a: Postponed: Lead azide detonation. U.S. Army Sustainment Command, "
    f"19 November 2026, {ACCESSED}, " + _a("https://www.army.mil/article/296926") + ".",
    "McFate, L., 2026b: Public safety advisory: Controlled, mitigated detonation of unstable "
    "[lead azide]. U.S. Army Sustainment Command, 24 November 2026, accessed 24 November "
    "2026, " + _a("https://www.army.mil/article/297039") + ".",
    "McFate, L., 2026c: Today&rsquo;s controlled detonation at Iowa Army Ammunition Plant. U.S. "
    "Army Sustainment Command, 25 November 2026 (text checked from the maintainer&rsquo;s "
    "screenshot; army.mil refuses this site&rsquo;s tools), "
    + _a("https://www.army.mil/article/297089")
    + ".",
    "McFate, L., 2026d: Deposition maps as of 3:00 PM (CST) &ndash; lead azide. U.S. Army "
    "Sustainment Command, 25 November 2026, accessed 25 November 2026, "
    + _a("https://www.army.mil/article/297109")
    + ".",
    "McFate, L., 2026e: Deposition map 1 as of 8:00 AM (CST). Image, &ldquo;Mitigated 0.26 "
    "Deposition&rdquo; (lead on the ground). Iowa Army Ammunition Plant, DVIDS, 25 November "
    "2026, accessed 26 November 2026, "
    + _a("https://www.dvidshub.net/image/10118630/deposition-map-1-800-am-cst")
    + ".",
    "McFate, L., 2026f: Deposition map 2 at 8:00 AM (CST). Image, &ldquo;Mitigated 0.26 "
    "Dispersion&rdquo; (lead in air, with times T+0.5 to T+5 hours). Iowa Army Ammunition "
    "Plant, DVIDS, 25 November 2026, accessed 26 November 2026, "
    + _a("https://www.dvidshub.net/image/10118629/deposition-map-2-800-am-cst")
    + ".",
    (
        "Meyer, R., J. K&ouml;hler, and A. Homburg, 2007: <i>Explosives</i>. 6th ed. "
        "Wiley-VCH, Weinheim."
    ),
    "Musser, J. M., and J. E. Carney, 2020: Theoretical review of the MFIX fluid and two-fluid "
    "models. DOE/NETL-2020/2100, National Energy Technology Laboratory, "
    + doi("10.2172/1604993")
    + ".",
    "New York Times, 2026: Live coverage of the Iowa lead azide detonation. <i>The New York "
    "Times</i>, 25 November 2026 (read by the maintainer; not fetched by this site&rsquo;s "
    "tools, which nytimes.com blocks), "
    + _a("https://www.nytimes.com/live/2026/11/25/us/iowa-detonation-ammunition-news")
    + ".",
    "NOAA Air Resources Laboratory, 2025: HYSPLIT User&rsquo;s Guide, version 5.4, last revised "
    "April 2025, accessed 8 December 2026, "
    + _a("https://www.ready.noaa.gov/hysplitusersguide/S000.htm")
    + ".",
    "NOAA Air Resources Laboratory, 2026: HYSPLIT. Web page describing the model and its uses, "
    "accessed 26 November 2026, " + _a("https://www.arl.noaa.gov/hysplit/") + ".",
    "NOAA, 2025: Radar images: Reflectivity. NOAA JetStream, last updated 11 March 2025, "
    "accessed 23 November 2026, " + _a("https://www.noaa.gov/jetstream/reflectivity") + ".",
    (
        "Pasquill, F., 1961: The estimation of the dispersion of windborne material. <i>Meteor. "
        "Mag.</i>, <b>90</b>, 33&ndash;49."
    ),
    (
        "Pleim, J., A. Venkatram, and R. Yamartino, 1984: ADOM/TADAP model development program. "
        "Volume 4: The dry deposition module. Ontario Ministry of the Environment, Rexdale, "
        "Ontario. (As given by EPA 1995.)"
    ),
    "Purpura, P., 2026: What else could the lead azide blast release? KCCI 8 News, 24 November "
    "2026, accessed 25 November 2026, "
    + _a(
        "https://www.kcci.com/article/what-else-could-a-lead-azide-detonation-release-in-eastern-iowa/"
        "74526545"
    )
    + ".",
    (
        "Schiller, L., and A. Naumann, 1933: &Uuml;ber die grundlegenden Berechnungen bei der "
        "Schwerkraftaufbereitung. <i>Z. Ver. Dtsch. Ing.</i>, <b>77</b>, 318&ndash;320. "
        "(As given by Musser and Carney 2020.)"
    ),
    (
        "Scire, J. S., D. G. Strimaitis, and R. J. Yamartino, 2000: <i>A User&rsquo;s Guide for "
        "the CALPUFF Dispersion Model (Version 5)</i>. Earth Tech, Inc., "
        + _a("https://calpuff.org/calpuff/download/CALPUFF_UsersGuide.pdf")
        + "."
    ),
    (
        "Slinn, S. A., and W. G. N. Slinn, 1980: Predictions for particle deposition on natural "
        "waters. <i>Atmos. Environ.</i>, <b>14</b>, 1013&ndash;1016. (As given by EPA 1995.)"
    ),
    (
        "Slinn, W. G. N., 1982: Predictions for particle deposition to vegetative canopies. "
        "<i>Atmos. Environ.</i>, <b>16</b>, 1785&ndash;1794. (As given by EPA 1995.)"
    ),
    (
        "Slinn, W. G. N., 1984: Precipitation scavenging. <i>Atmospheric Science and Power "
        "Production</i>, D. Randerson, Ed., DOE/TIC-27601, U.S. Department of Energy, "
        "466&ndash;532, " + _a("https://www.osti.gov/biblio/6503687") + ". "
        "(Also cited as 1983.)"
    ),
    "Stein, A. F., R. R. Draxler, G. D. Rolph, B. J. B. Stunder, M. D. Cohen, and F. Ngan, 2015: "
    "NOAA&rsquo;s HYSPLIT atmospheric transport and dispersion modeling system. <i>Bull. Amer. "
    "Meteor. Soc.</i>, <b>96</b>, 2059&ndash;2077, " + doi("10.1175/BAMS-D-14-00110.1") + ".",
    "Steindler, M. J., and W. B. Seefeldt, 1980: A method for estimating the challenge to an "
    "air cleaning system resulting from an accidental explosive event. <i>Proc. 16th DOE "
    "Nuclear Air Cleaning Conf.</i>, U.S. Department of Energy, 1165&ndash;1174, "
    + _a("https://www.osti.gov/biblio/6350910")
    + ".",
    (
        "Stokes, G. G., 1851: On the effect of the internal friction of fluids on the motion of "
        "pendulums. <i>Trans. Cambridge Philos. Soc.</i>, <b>9</b>, 8&ndash;106. (As given "
        "by Scire et al. 2000.)"
    ),
    "Stull, R., 2017: <i>Practical Meteorology: An Algebra-based Survey of Atmospheric "
    "Science</i>. Version 1.02, University of British Columbia, "
    + _a("https://www.eoas.ubc.ca/books/Practical_Meteorology/")
    + ".",
    "TSI, cited 2026: DustTrak II aerosol monitor 8530. Product page, TSI Incorporated, "
    "accessed 28 November 2026, "
    + _a(
        "https://tsi.com/products/aerosol-and-dust-monitors/aerosol-and-dust-monitors/dusttrak-ii-aerosol-monitor-8530"
    )
    + ".",
    (
        "Turner, D. B., 1970: <i>Workbook of Atmospheric Dispersion Estimates</i>. Rev. ed. Public "
        "Health Service Publ. 999-AP-26, National Air Pollution Control Administration."
    ),
    # Text checked from the maintainer's screenshot (Nov. 23, about 11 p.m. CST); the
    # permalink is from the maintainer.
    "U.S. Army, 2026a: &ldquo;&hellip;which will occur this Wednesday morning, as previously "
    "scheduled, based on forecast wind conditions.&rdquo; Post by the Acting Secretary "
    "of the Army (@SecArmy) on X, 23 November 2026, accessed 23 November 2026, "
    + _a("https://x.com/SecArmy/status/2125060405605154940")
    + ".",
    "U.S. Army, 2026b: &ldquo;The controlled detonation at Iowa Army Ammunition Plant is now "
    "scheduled on Wednesday, November 25, 2026&hellip;&rdquo; Post by the U.S. Army on "
    "Facebook, 22 November 2026, accessed 23 November 2026, "
    + _a("https://www.facebook.com/story.php?story_fbid=1611961230959211&id=100064360494281")
    + ".",
    (
        "U.S. Army, 2026c: Public advisory: Potential exposure to toxic lead dust. "
        "&ldquo;Mitigated 0.26&rdquo; deposition and dispersion maps for a detonation at "
        "0900 CST, 25 November 2026. U.S. Army Sustainment Command, issued 24 November "
        "2026, linked from McFate (2026b), "
        + _a("https://d34w7g4gy10iej.cloudfront.net/pubs/pdf_78382.pdf")
        + "."
    ),
    "U.S. Army, 2026d: Public and media advisory regarding the detonation of lead azide at Iowa "
    "Army Ammunition Plant in Middletown, Iowa. U.S. Army Sustainment Command, 18 November 2026, "
    + _a("https://d34w7g4gy10iej.cloudfront.net/pubs/pdf_78366.pdf")
    + ".",
    # The plant's outline on the maps (plant-boundary/make_boundary.py). The layer's
    # description and its "DoD Sites - Boundary" layer were read on 29 November 2026.
    "U.S. Department of Defense, 2026: Military Installations, Ranges, and Training Areas "
    "(MIRTA): DoD Sites &ndash; Boundary. Defense Installations Spatial Data Infrastructure "
    "(DISDI) Program, hosted by the U.S. Army Corps of Engineers, data last edited "
    "3 November 2026, accessed 29 November 2026, "
    + _a("https://www.arcgis.com/home/item.html?id=fc0f38c5a19a46dbacd92f2fb823ef8c")
    + ".",
    "U.S. Department of Justice, 2026: Respondents&rsquo; notice of the Army&rsquo;s intent to "
    "respond to immediate threat under RCRA&rsquo;s emergency exclusion. <i>Iowa Environmental "
    "Council v. U.S. Environmental Protection Agency</i>, No. 26-3374, U.S. Court of Appeals for "
    "the Eighth Circuit, filed 21 November 2026, with the declaration of Col. A. C. Teller, "
    "accessed 22 November 2026, "
    + _a(
        "https://s3.documentcloud.org/documents/28930203/"
        "iowa-environmental-council-v-us-environmental-protection-agency.pdf"
    )
    + ".",
    "U.S. Department of Justice, 2026: Respondents&rsquo; opposition to petitioners&rsquo; "
    "emergency motion for stay. <i>Iowa Environmental Council v. U.S. Environmental Protection "
    "Agency</i>, No. 26-3374, U.S. Court of Appeals for the Eighth Circuit, filed 22 November "
    "2026, accessed 23 November 2026, "
    + _a(
        "https://storage.courtlistener.com/recap/gov.uscourts.ca8.116088/"
        "gov.uscourts.ca8.116088.805661522.0.pdf"
    )
    + ".",
    # the team's preliminary report of Dec. 2, 2026 (19 pages, read in full Dec. 2): wipes
    # of plexiglass plates at six sites, all "less than the method reporting limit of
    # 0.00162 micrograms per square inch ... equivalent to 0.233 micrograms per square foot";
    # one of the sites (its Site 10) is in the path the reruns give, by this site's reading
    # of the report's approximate map (the brief, "What an independent team's surface
    # samples show"). The IIHR page links it as "Download full report".
    "University of Iowa research team, 2026: Monitoring results from lead azide detonation: "
    "preliminary findings (summary and key takeaways, monitoring locations, preliminary "
    "findings). University of Iowa Center for Health Effects of Environmental Contamination "
    "and Environmental Health Sciences Research Center, 2 December 2026, accessed 2 December "
    "2026, " + _a("https://iihr.uiowa.edu/lead-azide-detonation-monitoring-results") + ".",
    "Virtanen, P., and Coauthors, 2020: SciPy 1.0: Fundamental algorithms for scientific "
    "computing in Python. <i>Nat. Methods</i>, <b>17</b>, 261&ndash;272, "
    + doi("10.1038/s41592-019-0686-2")
    + ".",
    "Wang, X., L. Zhang, and M. D. Moran, 2014: Development of a new semi-empirical "
    "parameterization for below-cloud scavenging of size-resolved aerosol particles by both "
    "rain and snow. <i>Geosci. Model Dev.</i>, <b>7</b>, 799&ndash;819, "
    + doi("10.5194/gmd-7-799-2014")
    + ".",
    (
        "Wilson, J. D., B. J. Legg, and D. J. Thomson, 1983: Calculation of particle "
        "trajectories in the presence of a gradient in turbulent velocity variance. "
        "<i>Bound.-Layer Meteor.</i>, <b>27</b>, 163&ndash;169. (As given by Draxler and Hess "
        "1997.)"
    ),
    "Zhang, L., S. Gong, J. Padro, and L. Barrie, 2001: A size-segregated particle dry "
    "deposition scheme for an atmospheric aerosol module. <i>Atmos. Environ.</i>, <b>35</b>, "
    "549&ndash;560, " + doi("10.1016/S1352-2310(00)00326-5") + ".",
    "Zippenfenig, P., 2023: Open-Meteo.com Weather API. Zenodo, software, "
    + doi("10.5281/zenodo.7970649")
    + ".",
]

MODEL_CREDITS = {  # Open-Meteo model name -> who runs it
    "gfs_global": "NOAA NCEP (GFS)",
    "gfs_seamless": "NOAA NCEP (GFS, with HRRR for the first two days)",
    "ncep_hrrr_conus": "NOAA NCEP (HRRR)",
    "ncep_rrfs_conus": "NOAA NCEP (RRFS)",
    # its mixing height comes from the same forecast's 9 km data (met.MIXING_HEIGHT_FROM)
    "ecmwf_ifs025": "ECMWF (IFS 0.25&deg;, with the mixing height from IFS 9 km)",
    "icon_seamless": "DWD (ICON)",
    "gem_seamless": "Environment and Climate Change Canada (GEM)",
    "ukmo_seamless": "the UK Met Office",
    "meteofrance_seamless": "M&eacute;t&eacute;o-France",
}


def data_credits(models: list[str]) -> str:
    """Return the data and map credits, naming only the forecast models the maps used."""
    names = [MODEL_CREDITS.get(m, html.escape(m)) for m in models] or ["the forecast models used"]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + ", and " + names[-1]
    return (
        f"Forecast data from {listed}, through Open-Meteo. Basemaps: Esri and its data "
        "providers (World Light Gray Canvas, World Dark Gray Canvas, World Topographic Map, and "
        "World Imagery), including &copy; "
        + _a("https://www.openstreetmap.org/copyright", "OpenStreetMap contributors")
        + " (Open Database License). The plant&rsquo;s boundary: U.S. Department of Defense "
        "(MIRTA), hosted by the U.S. Army Corps of Engineers; for planning only, not a "
        "surveyed property line."
    )


def assumptions(ctx: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Return the key-assumption table as (what, value, basis) rows of HTML.

    Parameters
    ----------
    ctx
        Build facts: ``pct`` (share airborne per case), ``n_models`` (spelled-out count),
        ``got_txt`` (forecast download time) and ``shown_model`` (model on the map).
    """
    p = ctx["pct"]
    return [
        (
            "Amount destroyed",
            "About 9,700 lb (4,400 kg) of lead azide, Pb(N<sub>3</sub>)<sub>2</sub>, in 68 drums",
            (
                "Army Sustainment Command spokesperson (Deliso and Volack 2026); 68 drums "
                "(EPA 2026b, where the weight is redacted). A news report also quotes the Army at "
                "9,500 lb (Billingham and Barton 2026)"
            ),
        ),
        (
            "Lead in lead azide",
            "71.1% by mass (207.2 &divide; 291.24), about 6,900 lb",
            "Standard atomic weights",
        ),
        (
            "Energy",
            "1.64 MJ/kg; TNT equivalent at 4.184 MJ/kg",
            (
                "Explosion heat of lead azide, 391 kcal/kg = 1,638 kJ/kg (Meyer et al. 2007, "
                "p. 195); this site checked the model from 1.4 to 1.64 MJ/kg"
            ),
        ),
        (
            "Charges",
            (
                "Two equal blasts inside earth-covered magazines at about 9 a.m. Wednesday "
                "(McFate 2026b; FEMA 2026); this site also modeled 8:30 and 9:30 a.m. until Nov. 26"
            ),
            (
                "Two detonations at about noon on the earlier Monday date (Iowa HHS 2026); drums "
                "detonated in place in the "
                "magazines, "
                "simultaneously or in rapid succession (EPA 2026b)"
            ),
        ),
        (
            "Cloud height",
            (
                "H = 76&middot;W<sup>&frac14;</sup> (H in m, W in lb TNT per charge), "
                "halved for earth cover"
            ),
            (
                "Church (1969), as used in HotSpot (Homann and Aluzzi 2014); "
                "the halving is a screening assumption, not validated"
            ),
        ),
        (
            "Starting cloud",
            (
                "4, 16, 25, 35 and 20% of the lead at the ground and at 0.2, 0.4, 0.6 and "
                "0.8 &times; the cloud top; starting spread &sigma;<sub>z</sub> = 0.2 and "
                "&sigma;<sub>y</sub> = 0.1 &times; cloud top"
            ),
            (
                "HotSpot (Homann and Aluzzi 2014), which bases the shares on tests with "
                "100 lb or more of high explosive"
            ),
        ),
        (
            "Lead in the air",
            (
                f"Low {p['low']}, U.S. Army mitigated {p['mid']}, high {p['high']}, EPA permit "
                f"{p['permit']} of the lead; the rest stays at the site"
            ),
            (
                "Low: floor from AP-42 "
                "blasting-cap tests (MACTEC 2008). High: TNT-equivalent rule (DOE 1994; Steindler "
                "and "
                "Seefeldt 1980). U.S. Army mitigated: the emission factor of 0.26 in the "
                "Army&rsquo;s Nov. "
                "24 &ldquo;Mitigated 0.26&rdquo; plume maps (U.S. Army 2026c). "
                "EPA permit: the emission factor of 1.00 EPA "
                "requires "
                "for the Army&rsquo;s plume maps (EPA 2026b)"
            ),
        ),
        (
            "Particle sizes",
            "0.3, 1, 3, and 10 &micro;m (30/40/20/10% by mass) at 9,500 kg/m&sup3; (lead oxide)",
            (
                "Assumed metal-fume mix; 96&ndash;98% of the dust from three plain blasting "
                "caps was under 10 &micro;m (MACTEC 2008)"
            ),
        ),
        (
            "Weather",
            (
                "Archived weather (the map opens on it): NOAA&rsquo;s HRRR model as served at "
                "6:51 p.m. CST on Nov. 25, after the eight modeled hours passed; one "
                "weather source, two deposition schemes. Forecast "
                "(before the blast): "
                f"{ctx['n_models']} forecast models pulled "
                f"{ctx['got_txt']}; "
                f"{html.escape(ctx['shown_model'])} shown; &plusmn;5&deg; direction error around "
                "each"
            ),
            (
                "Open-Meteo (Zippenfenig 2023); Dowell et al. (2022); 5 &times; 5 grid of points "
                "around the plant"
            ),
        ),
        (
            "Cloud spread",
            (
                "The cloud grows with the turbulence at each puff. The model works out the "
                "turbulence from the forecast wind, sunshine, cloud, temperature and mixing "
                "height. The turbulence near the ground is as in EPA&rsquo;s AERMOD model, and "
                "the growth is as in the turbulence option of the CALPUFF model. The model sets "
                "crosswind growth to a 10-minute basis. This keeps the cloud somewhat narrower, "
                "and the levels along its path higher, than with a 1-hour basis. Until Nov. 24: "
                "stability-class curves (Briggs rural)"
            ),
            (
                "EPA (2026a); Scire et al. (2000), with Draxler (1976) and Heffter (1965) as "
                "given there; stability classes, still used for minimum vertical "
                "turbulence: Pasquill (1961); Gifford (1961); Turner (1970); earlier curves: "
                "Briggs (1973)"
            ),
        ),
        (
            "Spread cross-check",
            (
                "This site checked the model&rsquo;s spread against the spread measured in two "
                "tracer experiments, and against NOAA&rsquo;s HYSPLIT model on four past days. It "
                "gives about 0.8 times the measured crosswind spread, on purpose. With HYSPLIT "
                "given this model&rsquo;s deposition speeds, it puts the edges of the levels at "
                "0.9&ndash;1.9 times HYSPLIT&rsquo;s distances. With its own deposition scheme, "
                "HYSPLIT put 1.6&ndash;3.9 times as much lead on the ground by day, and its "
                "ground levels reached farther. No measurement shows which is nearer the truth. "
                "The "
                "earlier curves gave about half the spread measured in the more recent test, and "
                "up to 5 times HYSPLIT&rsquo;s distances. Its highest levels in the air in the "
                "first three hours were lower than HYSPLIT&rsquo;s on the windy day and the "
                "evening with stable air, and in the first hour of the overcast day "
                "(0.4&ndash;0.8 times). Real levels can still be higher or lower than shown. "
                "Right next to the plant, including Middletown, a few degrees of wind decide the "
                "levels, which can be several times higher or lower than shown. In calm evening "
                "and night air, plumes can swing across a far wider arc than the map&rsquo;s "
                "&plusmn;5&deg; direction view. Details: " + _a(TURBULENCE_URL, "TURBULENCE.md")
            ),
            "Barad (1958); Stein et al. (2015); Finn et al. (2016)",
        ),
        (
            "Evening mixing layer",
            (
                "The part of the cloud above the top of the mixed layer stays aloft as a residual "
                "layer. This applies from the start, and also when the forecast mixing height "
                "falls around sunset. The residual layer travels on. It reaches the ground only "
                "as its particles settle out of it, or when the layer grows back into it"
            ),
            "Stull (2017)",
        ),
        (
            "Settling",
            (
                "Stokes settling with slip correction; Schiller&ndash;Naumann drag for "
                "larger particles, from a Reynolds number of 0.1"
            ),
            "Stokes (1851); Cunningham (1910); Schiller and Naumann (1933); Mailler et al. (2023)",
        ),
        (
            "Deposition",
            (
                "Size-resolved dry deposition over harvested cropland (late autumn). The "
                "weather-model spread also runs each forecast with a revised scheme. Over "
                "cropland, this scheme deposits particles under about 0.5 &micro;m more slowly, "
                "and larger ones faster. Rain washout: "
                "10<sup>&minus;4</sup> "
                "s<sup>&minus;1</sup> per mm/h"
            ),
            (
                "Zhang et al. (2001), crops and mixed farming, late autumn after frost; "
                "Emerson et al. (2020), SI Table S1; "
                "Scire et al. (2000), Table 2-10, rain washout of sulfate and nitrate "
                "particles"
            ),
        ),
        (
            "Run",
            "8 hours after the blast, 60-second steps, grid cells about 0.4 mi (0.67 km)",
            "Model settings",
        ),
        (
            "Not modeled",
            (
                "Terrain, buildings, lead stirred back up from the ground, the blast "
                "itself, gases, and the Army&rsquo;s soil soaking and water misters"
            ),
            (
                "Model limits. The Army&rsquo;s 0.26 estimate covers its sand barriers, water "
                "wall, gel blocks, foam and misters (U.S. Army 2026c). Here, runs of "
                "the model&rsquo;s "
                "spray option with guessed setups (528&ndash;26,000 gal/min) caught 0.1&ndash;19% "
                "of the "
                "lead (U.S. Army 2026d; Slinn 1984; Wang et al. 2014)"
            ),
        ),
        (
            "Levels of concern",
            (
                "Ground: EPA dust-lead action levels for indoor wipe samples. Air: "
                "lead NAAQS (3-month averages) and DOE PAC-1 (60 minutes)"
            ),
            (
                "EPA (2008, 2024); DOE (2025). The permit uses the same 5 and 100 "
                "&micro;g/ft&sup2; as its "
                "map lines (EPA 2026b). This site compares them with modeled outdoor values only "
                "as a rough guide"
            ),
        ),
    ]


#: The short methodology note that opens the Methodology and References dialog. Every fact
#: in it is in the key-assumptions table, with its source.
#: The short note that opens the Methodology and References dialog. Every fact in it is in
#: the key-assumptions table below it, with its source.
METHOD_HEAD = "How the map works."


def method_intro(pct: dict[str, str]) -> str:
    """Return the methodology note, with the release cases' shares from the build.

    The note is HTML for the inside of one ``<p>`` (see :func:`render`). It closes and opens
    paragraphs between its topics.
    """
    return (
        "The map uses a Gaussian puff model, the same kind of model behind emergency-response "
        f"software such as {_a('https://narac.llnl.gov/hotspot', 'HotSpot')} (Homann and "
        "Aluzzi 2014). A puff fits a one-time explosion better than a model of a steady plume "
        "from a smokestack. The model tracks only the lead: lead azide is 71.1% lead by weight, "
        "so about 9,700 lb of it holds about 6,900 lb of lead. How high the cloud starts comes "
        "from Church (1969).</p>\n  <p>There is no measurement of how much of the lead gets "
        "airborne in a blast like this. So the map runs four cases instead of one most likely "
        f"number. One is {pct['permit']}, which EPA\u2019s permit requires the Army to assume "
        "for its official plume maps. The map shows it first, as the worst case. The other "
        f"three are {pct['high']} (high), {pct['mid']} (U.S. Army mitigated) and {pct['low']} "
        "(low).</p>\n  <p>The high and low cases come from Department of Energy and Army\u2013EPA "
        "research. The U.S. Army mitigated case is the emission factor of 0.26 in the "
        "Army\u2019s Nov. 24 \u201cmitigated\u201d plume maps. That share is the most important "
        "number to check.</p>\n  <p>The forecast\u2019s turbulence sets the rate at which the "
        "cloud spreads. The model works out this turbulence with the formulas of EPA\u2019s "
        "AERMOD model (EPA 2026a) and the CALPUFF model (Scire et al. 2000). Since Nov. 24, "
        "this method replaces older curves that kept the cloud too narrow over hours (see the "
        "change log below). Every setting and its source is in the key-assumptions table."
    )


#: How the project made the analysis after the blast, shown under the method note. HTML
#: for the inside of one <p>, like the notes below: it closes and opens paragraphs between
#: its topics.
ANALYSIS_HEAD = "The analysis after the blast."
ANALYSIS_METHOD = (
    f'The <a href="{ANALYSIS_PATH}">preliminary analysis</a> of where EPA&rsquo;s four '
    "continuous lead monitors (Xact, stations AS01&ndash;AS04) sat runs this model twice. "
    "The first run uses the forecast that the map showed at 9 a.m. on Nov. 25, with the code "
    "that the map ran then. The second run uses NOAA&rsquo;s hourly analyses of that "
    "morning&rsquo;s weather from the HRRR system (Dowell et al. 2022), with the model as of "
    "Dec. 8. The analysis also runs NOAA&rsquo;s HYSPLIT model (Stein et al. 2015) on "
    "NOAA&rsquo;s archive of HRRR.</p>\n  <p>The analysis models the release from two "
    "magazines that a reader pointed to and that match published imagery. News reports and "
    "video support that location, though the permit application that EPA posted redacts "
    "it. The analysis places the Army&rsquo;s map by the "
    "county lines printed on it. The results are model estimates, not measurements. No one "
    "outside the project reviewed them. The text, the code, and the data are on "
    f"{_a(ANALYSIS_FOLDER_URL, 'GitHub')}."
)

#: The HYSPLIT view of the archived-weather maps, shown under the method note.
HYSPLIT_HEAD = "The HYSPLIT view."
HYSPLIT_METHOD = (
    "The archived-weather maps open on the result of NOAA&rsquo;s HYSPLIT model (Stein et al. "
    "2015) for the same blast, in place of this site&rsquo;s result. The &ldquo;NOAA "
    "HYSPLIT&rdquo; and &ldquo;Iowa Lead Tracker&rdquo; buttons under the map switch between "
    "them. The HYSPLIT run uses the same amount of lead in the same four particle sizes, "
    "released at 9 a.m. from the two magazines. It runs on NOAA Air Resources "
    "Laboratory&rsquo;s archive of the HRRR weather model. It deposits the lead at this "
    "site&rsquo;s deposition speeds, so its ground view checks the path and the spread, not "
    "the deposition. With its own deposition scheme, HYSPLIT put much more lead on the "
    "ground, and its ground levels reached farther: for the U.S. Army&rsquo;s mitigated case, "
    "40 &micro;g/ft&sup2; at 20.8 miles, not 5.4 miles. The map shows HYSPLIT&rsquo;s hourly "
    "mean near the ground, or its lead on the ground, scaled to the case chosen.</p>\n  <p>The "
    "colors are the four of HYSPLIT&rsquo;s own plots (cyan, green, blue, and yellow, lowest to "
    "highest). They go between the same lowest and highest levels as this site&rsquo;s map, so "
    "that a switch back and forth compares the two. The saved file holds hourly means and lead "
    "on the ground, so the peak, end-of-hour, and levels-of-concern views are off while it "
    "shows. This site ran HYSPLIT once, ahead of time, and reads its saved output. It is a "
    "second model&rsquo;s estimate, not a measurement, and not a forecast from NOAA. The inputs "
    "and the output are on "
    f"{_a(SOURCE_URL + '/tree/main/scenarios/iowa-aap-lead-azide/hysplit-archived', 'GitHub')}."
)

#: The Army's final maps drawn on the site's maps, shown under the HYSPLIT note.
ARMY_BOX_HEAD = "The Army&rsquo;s final forecast on the map."
ARMY_BOX_METHOD = (
    "On the maps for the 9 a.m. blast, the &ldquo;Army&rsquo;s final forecast&rdquo; box draws "
    "the zones of the U.S. Army&rsquo;s final &ldquo;Mitigated 0.26&rdquo; maps (stamped a/o "
    "250700NOV26; McFate 2026e,f). On the air views, it draws the path that the Army shaded "
    "for lead in air of 0.18 &micro;g/m&sup3; or more, and the times that the Army marked "
    "along it. On the deposition view, it draws the Army&rsquo;s zones for lead on the ground "
    "of 5 and 100 &micro;g/ft&sup2; or more. The Army&rsquo;s maps are its forecast for 26% of "
    "the lead airborne, and they stay the same whichever case the map shows.</p>\n  <p>Each "
    "map is a small picture, about 0.6 mile (1 km) per pixel. The copies that this site traced "
    "match the ones that the Army posted on DVIDS. This site picked out the zones by color. It "
    "placed each picture to within about a pixel: it fitted public county boundaries to the "
    "county lines drawn on the picture.</p>\n  <p>The Army&rsquo;s plant marker covers about "
    "the first 8 miles (13 km) of every zone, so the lines stop there. This site, not the Army, "
    "traced the zones and placed the pictures. The pictures, the lines, and the code are on "
    f"{_a(SOURCE_URL + '/tree/main/scenarios/iowa-aap-lead-azide/army-final-maps', 'GitHub')}."
)

#: What changed in the maps and their method, newest first (Central time dates). Add an
#: entry for every change to the model, its settings or its sources.
CHANGES_HEAD = "Change log"
CHANGES = [
    (
        "Dec. 23",
        (
            "The summary and the questions now give the results that EPA released on Dec. 23 for "
            "soil, dust and tap water at homes (EPA Press Office 2026h, EPA Region 7 2026b). EPA "
            "gives them by area, not by home. The maps have a new box, &ldquo;EPA residential "
            "results by area,&rdquo; which is on at first. It outlines EPA&rsquo;s areas, and a "
            "tap on one opens EPA&rsquo;s counts. EPA changed the services behind its own map, "
            "so the maps here now read its current soil and water tables. Four soil locations no "
            "longer show a result as pending, because EPA has posted their lab results. EPA made "
            "its list of soil sampling times private, so the maps keep the times saved on Dec. "
            "6. Links to one monitor&rsquo;s readings open EPA&rsquo;s new viewer. The modeled "
            "lead doesn&rsquo;t change. EPA also posts soil results for 27 community properties "
            "(EPA Region 7 2026c). The maps leave them out for privacy, and link EPA&rsquo;s PDF."
        ),
    ),
    (
        "Dec. 10",
        (
            "Both reports and the notice at the top of this page now say plainly what the three "
            "analyses of the blast morning&rsquo;s weather agree on. Each puts the cloud&rsquo;s "
            "path south of this site&rsquo;s 9 a.m. map and of EPA&rsquo;s continuous lead "
            "monitors. They differ on how far south, and so on whether the nearest monitor was "
            "inside the cloud. Both reports also say that no publicly released wind data from "
            "the plant is available at this time, not that no one measured it. The site&rsquo;s "
            "method notes and both reports now say that news reports and video support the "
            "modeled place of the blasts. The maps don&rsquo;t change."
        ),
    ),
    (
        "Dec. 10",
        (
            "The notice at the top of this page now gives all three analyses of the blast "
            "morning&rsquo;s weather. Before, it gave only the result on NOAA&rsquo;s HRRR, "
            "which puts the modeled cloud south of EPA&rsquo;s four continuous lead monitors. "
            "The other two put the nearest monitor inside it. The notice also says that the "
            "monitors posted almost no lead, as both reports say. The maps don&rsquo;t change."
        ),
    ),
    (
        "Dec. 10",
        (
            f'The site has a new page, the <a href="{PLUME_PATH}">plume-direction report</a>, '
            "and this page links to it beside the preliminary analysis. It compares 284 model "
            "runs of the cloud&rsquo;s path from the Nov. 25 blast. With the published settings, "
            "its runs on analyses of that morning&rsquo;s weather send the cloud toward "
            "213&deg; to 227&deg;. This site&rsquo;s 9 a.m. map sent it toward 229&deg;. The "
            f'<a href="{ANALYSIS_PATH}">monitor-placement brief</a> now opens with a section, '
            "&ldquo;In plain English,&rdquo; and a new section gives the report&rsquo;s "
            "findings that refine it. Both reports now call their author a private citizen and "
            "independent researcher, and each of their figures gives the day it was drawn."
        ),
    ),
    (
        "Dec. 9",
        (
            "The monitor-placement brief now reruns its published case on two other analyses "
            "of the blast morning&rsquo;s weather, NOAA&rsquo;s RAP and ECMWF&rsquo;s ERA5. It "
            "also reruns it with the cloud top at 502 m. These runs put the cloud nearer "
            "EPA&rsquo;s continuous lead monitors than NOAA&rsquo;s HRRR analysis does, with "
            "the nearest monitor inside it. The brief&rsquo;s summary, and this site&rsquo;s "
            "text about the brief, now say so. The brief also reruns the case on each analysis "
            "turned to the winds of nearby stations. In all of these runs, the nearest "
            "monitor&rsquo;s highest 5-minute mean is above the instrument&rsquo;s 5-minute "
            "limit. The maps don&rsquo;t change."
        ),
    ),
    (
        "Dec. 9",
        (
            "The monitor-placement brief now says that EPA&rsquo;s ISC3, CALPUFF and AERMOD "
            "models have schemes for how fast particles land. The maps use Zhang&rsquo;s and "
            "Emerson&rsquo;s schemes, which are conventional and research-backed. They give a "
            "helpful benchmark for the regulatory schemes, which put more lead on the ground. "
            "The brief adds EPA&rsquo;s soil results of Nov. 30 and Dec. 2. It qualifies its "
            "text on HYSPLIT&rsquo;s resistance mode, a lower cloud and the tracker&rsquo;s "
            "value at AS01. The brief&rsquo;s published numbers and the maps don&rsquo;t "
            "change."
        ),
    ),
    (
        "Dec. 9",
        (
            "The notes on NOAA&rsquo;s HYSPLIT model now say that its runs here deposit the "
            "lead at this site&rsquo;s deposition speeds. So the match in lead on the ground "
            "checks the path and the spread, not the deposition. With its own deposition "
            "scheme, HYSPLIT put 1.6&ndash;3.9 times as much lead on the ground by day on four "
            "past days. On the blast morning, its 40 &micro;g/ft&sup2; area for the U.S. Army "
            "mitigated case then reached 20.8 miles, not 5.4. No measurement shows which "
            "deposition is nearer the truth. This doesn&rsquo;t change the maps."
        ),
    ),
    (
        "Dec. 9",
        (
            "The text on this site now follows two writing rules: American spelling, and the "
            "writing rules of ASD-STE100 Simplified Technical English. Most sentences are now "
            "shorter, and most are in the active voice. The facts, numbers, sources and maps "
            "did not change. Quotations, the titles of cited works and the warnings stay as "
            "they were. In the monitor-placement brief, three references to the points of "
            "&ldquo;What it shows&rdquo; now give the correct point. Separately, the brief has "
            "a new section, &ldquo;HYSPLIT with its own deposition scheme,&rdquo; with two new "
            "tables. It sets four HYSPLIT runs beside the same runs in HYSPLIT&rsquo;s "
            "resistance mode. In that mode, HYSPLIT works out how fast each particle size "
            "settles and deposits. The path changes little, and about four times as much lead "
            "comes down. The brief&rsquo;s other numbers stay as published, and one source is "
            "added: HYSPLIT&rsquo;s User&rsquo;s Guide."
        ),
    ),
    (
        "Dec. 8",
        (
            "The cloud now starts as LLNL&rsquo;s HotSpot model starts it (Homann and Aluzzi "
            "2014), which bases it on tests with 100 lb or more of high explosive: 4, 16, 25, "
            "35 and 20% of the lead at the ground and at 0.2, 0.4, 0.6 and 0.8 of the "
            "cloud-top height, with a sideways spread of 0.1 of the cloud top at first. "
            "Before, the lead was spread evenly over five layers up to the top, with a spread "
            "of 0.25 of the top; both were assumptions. One rule now covers the air above the "
            "mixed layer: any part of a puff above its top is held in the residual layer, "
            "from the start for the part of the cloud that rises above the layer, and "
            "whenever the layer sinks. It is held at the heights where it was cut off, "
            "settles as its particles fall, and mixes back down when the mixed layer grows "
            "up to it; the lead that settles out of it into the mixed layer spreads down from "
            "the layer&rsquo;s top. Before, a puff that started above the layer stayed in the "
            "open air until the layer grew past its middle, and then the lead near the ground "
            "nearly doubled in one step; lead held aloft was spread evenly through one band, "
            "so the wrong share of it came back down, and it never settled; and when the "
            "layer sank to just above the middle of a puff, the lead near the ground dropped "
            "by as much as a third in one step. Separately, the model now takes the mean free "
            "path of air molecules, which sets how easily the smallest particles slip through "
            "the air as they settle, as 0.065 &micro;m, the value the ISC3 models use with the "
            "same formula (CALPUFF&rsquo;s guide gives 0.0653 &micro;m), not 0.068 &micro;m; "
            "settling speeds change by under 2%. On this page the highest one-hour averages "
            "of lead in the air, close to the plant, are 11% lower with the forecast from "
            "before the blast, 66, 244, 517 and 938 &micro;g/m&sup3;, not 74, 273, 579 and "
            "1,050, and 14% lower with archived weather. The lead that leaves the plant stays "
            "more concentrated along the cloud&rsquo;s path, so most distances grow a little: "
            "with that forecast, the U.S. Army mitigated case&rsquo;s orange area now reaches "
            "11 miles, not 9.7, and its red area 5.0 miles, not 4.2, and the EPA permit "
            "case&rsquo;s red area 15 miles, not 13; with archived weather, the high "
            "case&rsquo;s red area reaches 11 miles, not 8.2. The one-hour average above "
            "DOE&rsquo;s PAC-1 reaches farther too: with the forecast, 9.8 miles, not 8.8, for "
            "the U.S. Army mitigated case and 17, not 15, for the high case. A few distances "
            "shrink, such as the EPA permit case&rsquo;s yellow area with the forecast, 73 "
            "miles, not 75. On the Wednesday to Friday page, the highest values change from "
            "17% lower to 12% higher and most distances by under a tenth, but the reach of "
            "the one-hour average above PAC-1 grows by more than a tenth on 20 of the 45 maps "
            "that have one (and shrinks on 3), by 5.5 miles at most (the EPA permit case at "
            "9:30 a.m. Thursday, 28.7 miles, not 23.2), and for the low case, whose area is "
            "small, up to about twice as far (5.3 miles, not 2.8, at 9:30 a.m. Friday). The "
            "red area on the ground (100 &micro;g/ft&sup2;) moves by more than a tenth on 16 "
            "of the 39 maps that have one, most of them by separate red patches past the main "
            "area: for the middle case at 9 a.m. Thursday, it reaches 14.0 miles, not 3.9. The "
            "maps for noon Wednesday, "
            "Nov. 25, which run longest past sunset, show more lead on the ground far "
            "downwind, as the lead held aloft now settles: 9% more beyond 100 miles."
        ),
    ),
    (
        "Dec. 8",
        (
            "A fix to the maps&rsquo; &ldquo;max 60-min average&rdquo; view. While rain fell, "
            "the model wrote a second record at each time step for lead washed out of the air "
            "above the mixed layer, and the running 60-minute average counted those records "
            "as time, so it averaged over only 30 minutes. Where a forecast had rain along the "
            "cloud&rsquo;s path, that view now reaches farther at its two lowest levels, the "
            "lead air standard (0.15 &micro;g/m&sup3;) and ten times it: on the Wednesday to "
            "Friday page, for the EPA permit case at 11 a.m. Wednesday, ten times the "
            "standard reaches 141 miles, not 113. The fix changes none of the other views "
            "(hourly average, short-term peak, deposition)."
        ),
    ),
    (
        "Dec. 8",
        (
            "The comparison with NOAA&rsquo;s HYSPLIT model on four past days was run again "
            "with the model as it is now. The edges of the levels are now 0.9&ndash;1.9 times "
            "HYSPLIT&rsquo;s distances; this page had given 0.9&ndash;2.4 times, from the first "
            "comparison. The page now also says that the model&rsquo;s highest levels in the "
            "air in the first three hours were lower than HYSPLIT&rsquo;s on the windy day, on "
            "the evening with stable air and in the first hour of the overcast day "
            "(0.4&ndash;0.8 times). On that evening they had been 1.1&ndash;1.5 times "
            "HYSPLIT&rsquo;s with the model before these changes; they are now "
            "0.4&ndash;0.7 times, as the new starting cloud puts most of the lead above the "
            "shallow mixed layer, where it is now held. This doesn&rsquo;t change the maps."
        ),
    ),
    (
        "Dec. 8",
        (
            f"The {_a(ANALYSIS_PATH, 'preliminary analysis')} reruns this model on "
            "NOAA&rsquo;s analysis of the weather with the model as it is now, which starts "
            "a blast&rsquo;s cloud narrower and with more of the lead higher up, and holds "
            "the part of it above the mixed layer aloft (above). Its forecast runs keep the "
            "code the map ran on Nov. 25, so they still show what was published, and "
            "HYSPLIT&rsquo;s runs are as they were. The rerun&rsquo;s path is unchanged, but "
            "the nearest continuous monitor (AS01) is now just outside its modeled cloud, "
            "with 0.0002 &micro;g/m&sup3; for the 7% case, where it was on the cloud&rsquo;s "
            "edge with 0.064. The analysis&rsquo;s summary here now says the nearest monitor "
            "was on the edge of the cloud or just beyond it. The analysis also says why the "
            "tracker takes its methods from models that EPA adopted for regulatory work or "
            "that DOE lists for safety analysis, and which steps have no such source. This "
            "doesn&rsquo;t change the maps."
        ),
    ),
    (
        "Dec. 8",
        (
            "The HYSPLIT input files each map offers for download now set how rain washes "
            "particles out to the values HYSPLIT&rsquo;s user guide suggests, "
            "8&times;10<sup>&minus;5</sup> s<sup>&minus;1</sup> in and below clouds (NOAA Air "
            "Resources Laboratory 2025). Before, they used the values of one of NOAA&rsquo;s "
            "test cases for HYSPLIT, which no HYSPLIT document gives as a default. The "
            "maps&rsquo; note on these files now says that HYSPLIT starts an explosion&rsquo;s "
            "lead evenly from 10 m up to the cloud top, while the maps start it at five "
            "heights as LLNL&rsquo;s HotSpot model does; before, the note called the two the "
            "same release. The HYSPLIT run the archived-weather maps show starts evenly too, "
            "and was made with the earlier washout values; its notes now say both. On the "
            "same morning&rsquo;s archived weather, the site&rsquo;s own model found no rain "
            "washing lead out."
        ),
    ),
    (
        "Dec. 8",
        (
            "New options for comparison, which the maps don&rsquo;t use. The model can now "
            "run the dry deposition of EPA&rsquo;s ISC3 models (EPA 1995), of the CALPUFF "
            "model (Scire et al. 2000, with its code, Exponent 2015) and of EPA&rsquo;s AERMOD "
            "model (EPA 2004), next to the two schemes the maps use. It can also mix lead "
            "that settles out of the residual layer through the mixed layer at once, or keep "
            "the residual layer&rsquo;s lead aloft until the mixed layer grows back up to it, "
            "and it can move a puff with the wind no higher than the top of the mixed layer. "
            "Two more come from the models the maps are checked against. As the CALPUFF model "
            "does (Scire et al. 2000), it can move each puff with the wind averaged over the "
            "heights its lead fills, and split a puff into three when the mixed layer "
            "collapses in the evening, so the lead left aloft moves with the faster winds "
            "there. As NOAA&rsquo;s HYSPLIT model can (Draxler and Hess 1997), it can carry "
            "the lead up and down as particles, each spreading sideways as a puff, with "
            "HYSPLIT&rsquo;s turbulence. On the four past days the model is checked on "
            "against HYSPLIT, the CALPUFF wind comes out about as close to HYSPLIT&rsquo;s "
            "results as the maps&rsquo; own model, and the particles a little further from "
            "them. None of this changes the maps."
        ),
    ),
    (
        "Dec. 8",
        (
            "Sources. Three sources the model cited but had not opened are now cited as "
            "given in documents that were checked: Stokes&rsquo;s settling law as "
            "the CALPUFF guide gives it (Scire et al. 2000); Schiller and Naumann&rsquo;s drag "
            "law as a DOE review of the MFIX model gives it (Musser and Carney 2020); and the "
            "factor of the spray option&rsquo;s drop capture, as Wang et al. (2014) give it. "
            "Seinfeld and Pandis&rsquo;s textbook, which had not been opened, is no longer "
            "cited: the rain washout, 10<sup>&minus;4</sup> s<sup>&minus;1</sup> per mm/h, is "
            "the CALPUFF model&rsquo;s default for sulfate and nitrate particles in rain "
            "(Scire et al. 2000), and the model&rsquo;s code cites EPA&rsquo;s ISC3 models for "
            "how fast particles settle and Slinn (1984) for the spray&rsquo;s washout rate. "
            "The evening residual layer is cited to Stull&rsquo;s free textbook (Stull 2017) "
            "in place of his 1988 book. The switch from Stokes&rsquo;s settling law to a drag "
            "law for larger particles, at a Reynolds number of 0.1, had no source; it now "
            "cites Mailler et al. (2023), who give Stokes&rsquo;s law as holding below 0.1 "
            "measured on a particle&rsquo;s radius, which is 0.2 on its diameter. The model "
            "measures it on the diameter, so it switches at half their limit: at 17 "
            "&micro;m for lead oxide, larger than any particle on the maps. None of this changes "
            "the maps."
        ),
    ),
    (
        "Dec. 8",
        (
            "Sources, checked against the originals. The method note and the key-assumptions "
            "table now credit EPA&rsquo;s AERMOD model for how the turbulence near the ground "
            "is worked out from the forecast (EPA 2026a), and Draxler (1976) and Heffter "
            "(1965) for the growth formulas CALPUFF takes from them; before, only CALPUFF was "
            "named. The Army&rsquo;s emergency permit is cited as EPA (2026b). Cunningham "
            "(1910), Turner (1970), Briggs (1973) and Slinn (1984) have been checked, and the "
            "works cited link to three of them. The model follows them, apart from choices of "
            "its own that its code now notes: how it reads the stability class from sunshine, "
            "and at night in winds under 2 m/s, where Turner gives none. The cloud-height "
            "formula has been checked against Church (1969) and the HotSpot guide, now dated "
            "2014, as the copy linked is; Lushi and Stockie (2010) link to a free copy, and "
            "Ermak&rsquo;s (1977) solution is cited as they give it. The three sources of the "
            "release cases match the shares the map uses: the Department of Energy handbook "
            "(DOE 1994), now linked to DOE&rsquo;s current copy, which shows its 2013 "
            "reaffirmation; the Army&ndash;EPA blasting-cap tests (MACTEC 2008); and Steindler "
            "and Seefeldt (1980), on pages 1165&ndash;1174 of the proceedings, not "
            "1155&ndash;1174. The key-assumptions table now says that the 96&ndash;98% of the "
            "dust under 10 &micro;m was from the three plain blasting caps; caps with long "
            "shock tubes gave 88&ndash;93%. AP-42&rsquo;s chapter 15 now links EPA&rsquo;s "
            "page for the chapter&rsquo;s sections, which shows the section on blasting caps "
            "(15.9) as a draft. Lead azide&rsquo;s explosion heat, 391 kcal/kg (1,638 kJ/kg, "
            "the 1.64 MJ/kg the maps use), has been checked in the 6th edition (2007) of "
            "Meyer, K&ouml;hler and Homburg&rsquo;s <i>Explosives</i>, page 195; the works "
            "cited had listed the 5th edition, which was not checked. The model&rsquo;s lead "
            "azide preset now takes that value, not 1.54 MJ/kg, which had no source; the maps "
            "already used 1.64 MJ/kg. None of this changes the maps."
        ),
    ),
    (
        "Dec. 7",
        (
            "Four corrections to the model. The turbulence near the ground "
            "(Monin&ndash;Obukhov scaling) is now worked out until the answer stops changing, "
            "not in a fixed 12 rounds. Each puff&rsquo;s reflections off the ground and the top "
            "of the mixed layer are added up far enough to be exact to the computer&rsquo;s "
            "precision. Lead that mixes back down from the residual layer is spread evenly "
            "through the mixed layer as its own part of the puff; before, any such return, "
            "however small, counted the whole puff as evenly mixed. And when the mixed layer "
            "sinks below the middle of a puff, the part of the puff above it now goes to the "
            "residual layer, as it already did when the layer stopped just above the middle; "
            "before, none of it moved. That last fix changes none of the maps, which are for "
            "morning blasts; it matters for a blast in the hour or two before sunset. Most maps "
            "change by at most one step of their color scale, in a few places. On the Wednesday "
            "to Friday page, the maps for 8:30 a.m. Thursday (Nov. 26) change more: a little "
            "more lead lands near the plant in the first hour, so a little less travels."
        ),
    ),
    (
        "Dec. 6",
        (
            "A fix to the residual layer, the air left aloft when the mixed layer sinks in the "
            "evening. Changes in the mixing height as small as rounding error (under a "
            "billionth of the height) no longer move lead into the residual layer and back, "
            "and less than a billionth of a puff is no longer moved at all. When such a sliver "
            "mixed back down, the model counted the whole puff as evenly mixed. The "
            "model&rsquo;s error function now comes from SciPy, a standard scientific library, "
            "pinned to one version. The maps changed by at most one step of their color scale, "
            "in a few places."
        ),
    ),
    (
        "Dec. 6",
        (
            "EPA added water results from 17 public water systems and 13 recreational "
            "water locations, and said its scientists had concluded the blast "
            "was not a lead deposition event (EPA Press Office 2026g). The maps now show all 77 "
            "of EPA&rsquo;s water locations, placed as EPA now gives them, to four or more "
            "decimal places rather than two. In EPA&rsquo;s table, 15 results at 10 sites are "
            "above 1 &micro;g/L; the highest from after the blast is 7.47 &micro;g/L in raw "
            "water at Hamilton&rsquo;s water system on Nov. 26. EPA&rsquo;s table also has three "
            "results for a location (47) its list of locations doesn&rsquo;t place, among them "
            "the 7.54 &micro;g/L from before the blast it gave to Ottumwa until Dec. 5; they "
            "aren&rsquo;t on the maps, and the water description says so. EPA has made its "
            "earlier water layer private, so the maps keep its results at 30 sites as saved "
            "on Dec. 4. The About box, the summary and the questions give EPA&rsquo;s Dec. 5 "
            "release. They also say EPA has published no results from its particulate "
            "monitors (DustTrak), gas monitors (AreaRAE) or air canisters for volatile "
            "organic compounds (Summa), and that its viewer has a page for a new version the "
            "public can&rsquo;t open yet. The summary and the questions also give Illinois "
            "EPA&rsquo;s Dec. 2 statement that it had obtained little numeric sampling data or "
            "lab documentation from the federal government indicating impacts to Illinois "
            "(Illinois EPA 2026). The "
            + _a(ANALYSIS_PATH, "preliminary analysis")
            + " says what EPA&rsquo;s table now shows. The modeled maps did not change."
        ),
    ),
    (
        "Dec. 4",
        (
            "EPA replaced the water results on its map with a table of lab results for 50 "
            "water locations (EPA Press Office 2026f). On the maps, a water site&rsquo;s "
            "details now list each result as EPA posted it: the amount in &micro;g/L, "
            "EPA&rsquo;s flag or none, the date, raw or finished water, and whether EPA counts "
            "it as before or after the blast. EPA gives every result it flags U or UJ as 1 "
            "&micro;g/L; the six sites with a result above that are labeled with their "
            "highest, from after the blast where there is one. EPA says only four samples "
            "from three locations had detectable lead, all below its action level, without "
            "saying which. EPA&rsquo;s map no longer shows its earlier results at 30 water "
            "sites, all non-detects from after the blast; the maps keep them, labeled as "
            "EPA&rsquo;s earlier results. The About box, the summary and the questions now give "
            "EPA&rsquo;s Dec. 3 water data set, and the "
            + _a(ANALYSIS_PATH, "preliminary analysis")
            + " says what its table shows. The modeled maps did not change."
        ),
    ),
    (
        "Dec. 3",
        (
            "A University of Iowa team published preliminary results of its own sampling "
            "(University of Iowa research team 2026). Its wipes of plates set out at six "
            "sites were all below 0.233 &micro;g/ft&sup2;. One of those sites is in the path "
            "the models give on NOAA&rsquo;s weather analysis, where they put 13 and 18 "
            "&micro;g/ft&sup2; for the low case; the others are along the forecast path. The "
            "page had said lab results from surface wipes along that path were still pending; "
            "it now says wipes at one site on it found no lead above their limit, and that "
            "wipes at more points along it are still needed. The header&rsquo;s line on the "
            "preliminary analysis is shorter, and its official line is now only the links to "
            "the Army&rsquo;s and EPA&rsquo;s updates; what they left out is in the summary. The "
            + _a(ANALYSIS_PATH, "preliminary analysis")
            + " sets the models against the team&rsquo;s plates and says what one point can "
            "and can&rsquo;t show. The maps did not change."
        ),
    ),
    (
        "Dec. 2",
        (
            "EPA released the lab&rsquo;s lead result for each of its soil samples away from "
            "structures (EPA Press Office 2026e). On the maps, a soil site&rsquo;s details now "
            "list each result as EPA posted it: the amount in mg/kg, EPA&rsquo;s flag, the "
            "date, and whether EPA counts the sample as before or after the blast. There are "
            "117 results at 57 locations, 58 from before the blast and 59 from after it; the "
            "highest is 29.4 mg/kg, inside the 8.4 to 38.2 mg/kg EPA gives as the "
            "region&rsquo;s background. A soil site with a result from after the blast is now "
            "filled, like other sites with results since the blast. The page had said EPA "
            "hadn&rsquo;t published the amounts of lead or which samples were from after the "
            "blast; it now reports them, with what EPA says of them and what it still "
            "hasn&rsquo;t published (a method, and what its flags mean). The amounts this "
            "site&rsquo;s models put on the ground would add less than 0.1 mg/kg to soil, too "
            "little for these results to confirm or rule out. EPA&rsquo;s sample totals are "
            "updated to its Dec. 2 figures: 1,634 before the detonation and 1,743 after it. "
            "The maps&rsquo; model numbers did not change."
        ),
    ),
    (
        "Dec. 2",
        (
            "A new mention of the Iowa Lead Tracker: the University of Iowa team&rsquo;s "
            "preliminary monitoring results, posted by IIHR, thank the tracker&rsquo;s author "
            "for updated plume dispersion models. The maps did not change."
        ),
    ),
    (
        "Dec. 1",
        (
            "The page and the maps&rsquo; &ldquo;EPA sampling sites&rdquo; box now give what "
            "EPA&rsquo;s Nov. 30 news release says about its first soil results (EPA Press "
            "Office 2026d): they are from 114 samples taken before and after the blast at 57 "
            "locations away from structures, all within or below background; four more "
            "locations have results from before the blast, with those from after it pending; "
            "and EPA is awaiting soil results from next to the plant. The site had said "
            "EPA&rsquo;s map doesn&rsquo;t say whether the samples were taken before or after "
            "the blast; the map still doesn&rsquo;t, for any one result. EPA gives "
            "Iowa&rsquo;s background as 8.4 to 38.2 mg/kg, from the U.S. Geological Survey, "
            "but still hasn&rsquo;t published the amounts of lead, a method or a detection "
            "limit. EPA&rsquo;s sample totals are updated to its Nov. 30 figures: 1,634 "
            "before the detonation and 1,707 after it. EPA&rsquo;s posted data and the "
            "maps&rsquo; numbers did not change."
        ),
    ),
    (
        "Dec. 1",
        (
            "A new mention of the Iowa Lead Tracker: Al Jazeera&rsquo;s Dec. 1 story on the "
            "Blue Shirt Justice League&rsquo;s independent testing. The maps did not change."
        ),
    ),
    (
        "Dec. 1",
        (
            "On the maps, the &ldquo;EPA sampling sites&rdquo; box adds EPA&rsquo;s first soil "
            "results, posted Nov. 30 for 61 locations away from structures: 57 &ldquo;within or "
            "below background&rdquo; and 4 pending. They are shown in each soil site&rsquo;s "
            "details the way water results are, at the soil sampling spot within 50 meters "
            "(55 of them) or at a spot of their own (6). EPA&rsquo;s map gives no amounts of "
            "lead, no background level, no method or detection limit, and no sampling times, "
            "and doesn&rsquo;t say whether these samples were taken before or after the blast; "
            "the details say so, and the sites stay outlined, since a result isn&rsquo;t known "
            "to be from after the blast. Soil sampling locations are no longer labeled "
            "&ldquo;before the blast.&rdquo; A site with a result still pending (a soil "
            "result, or a water sample not yet collected) is now outlined with dots, on the map "
            "and in the key. Zoomed in, sites are no longer labeled by name: the labels are the "
            "continuous lead monitors&rsquo; highest results and the open site&rsquo;s name; "
            "pointing at a site, or tapping it, still names it. The maps&rsquo; numbers did not "
            "change."
        ),
    ),
    (
        "Nov. 30",
        (
            "The preliminary analysis takes up EPA&rsquo;s air filter results, posted Nov. 29: "
            "non-detect at all 39 sites, with no sampling times, air flows, lab method or "
            "detection limit. Two of those filters, at AS06 and AS12, are where both models "
            "put the cloud on the weather analyzed afterward. For the 7% case the models "
            "would have put about half a microgram to five micrograms of lead on each, "
            "depending on the pump&rsquo;s flow, if it ran while the cloud passed. Whether a "
            "lab would report that depends on the limit EPA has not given, so the results "
            "can&rsquo;t yet be weighed; the analysis says what EPA would need to publish, "
            "and that independent air, soil and surface testing with published methods is "
            "needed. These are model estimates, not measurements. The maps did not change."
        ),
    ),
    (
        "Nov. 30",
        (
            "On the maps, the &ldquo;EPA sampling sites&rdquo; box adds EPA&rsquo;s air "
            "cassette (filter) results, posted Nov. 29: one result for each of 39 air sites, "
            "each &ldquo;NON DETECT,&rdquo; shown in the site&rsquo;s details the way water "
            "results are, and those sites are now filled. EPA says it has 61 air cassette "
            "results from 39 locations, taken before, during and up to eight hours after the "
            "detonation, all non-detect for lead (EPA Press Office 2026c). Its map gives one "
            "result per location, labeled &ldquo;during event,&rdquo; without a time. EPA "
            "hasn&rsquo;t published the sampling method, filter type, air flow rate, sampling "
            "periods or detection limit, and the details say so. Results are placed by their "
            "coordinates: two (AS-5 and AS-8) are 0.4 and 0.7 mile from their stations, and "
            "the details say that too. The box&rsquo;s note adds EPA&rsquo;s sample totals and "
            "the results it hasn&rsquo;t released yet (tap water, soil, dust and other air "
            "samples), and now opens from a line under the key and each site&rsquo;s details, "
            "&ldquo;About EPA&rsquo;s data: preliminary, as posted.&rdquo; The header, summary "
            "and questions no longer call the air cassette results pending. The maps&rsquo; "
            "numbers did not change."
        ),
    ),
    (
        "Nov. 30",
        (
            "A new mention of the Iowa Lead Tracker: the Blue Shirt Justice League&rsquo;s "
            "Nov. 28 statement in its public Facebook group. The maps did not change."
        ),
    ),
    (
        "Nov. 29",
        (
            "The preliminary analysis adds a check of the tracker&rsquo;s map cells, which "
            "are about 0.4 mile across and draw its cloud about a cell too wide. On cells four "
            "times finer, the tracker&rsquo;s value at the nearest continuous lead monitor "
            "(AS01), on the weather analyzed afterward, is 0.064 &micro;g/m&sup3;, not the 1.3 "
            "its tables gave: that monitor is just outside the modeled cloud&rsquo;s edge, "
            "not inside it, as NOAA&rsquo;s HYSPLIT already suggested. On the forecast the "
            "monitor stays inside the cloud. The analysis&rsquo;s tables and map now use the "
            "finer cells. These are model estimates, not measurements. "
            "The maps on this site are drawn on the larger cells and did not change."
        ),
    ),
    (
        "Nov. 29",
        (
            "The preliminary analysis adds two checks of the tracker&rsquo;s assumptions. "
            "Its tables give hourly means; over five minutes, as EPA&rsquo;s continuous "
            "monitors report, the modeled values at a monitor in the cloud are 3.5 to 12 "
            "times higher, which widens the gap with EPA&rsquo;s readings. Starting the cloud "
            "as wide as footage of it shows changes nothing at the monitors. The analysis now "
            "also says that a value in the single map cell nearest a site can change up to "
            "about threefold when the model&rsquo;s grid moves by part of a cell. These are "
            "model estimates, not measurements. The maps did not change."
        ),
    ),
    (
        "Nov. 29",
        (
            "The preliminary analysis adds a first check of the models&rsquo; cloud height "
            "against the blast. Read from news video credited to the Associated Press, the "
            "cloud that could be seen was at most about 330 to 430 feet high 26 seconds "
            "after the blast, about half the 820 feet both models assume, and still rising "
            "when the clip ends. It is a rough reading by eye from one clip, of the cloud "
            "that could be seen and not of the lead, and it does not say how high the cloud "
            "finally rose. Rerun with the top at 377 feet, near what the video shows, both "
            "models give nearly what they gave at 200 feet: on the weather analyzed "
            "afterward the tracker leaves essentially nothing at the nearest continuous lead "
            "monitor, and NOAA&rsquo;s HYSPLIT about 0.05 &micro;g/m&sup3;, at the edge of its "
            "cloud. Run on the weather that was forecast (rebuilt from NOAA&rsquo;s archive "
            "of the forecast), HYSPLIT puts the cloud along the line of monitors at every "
            "height tried, as the tracker&rsquo;s forecast did. "
            "These are model estimates, not measurements. The maps did not change."
        ),
    ),
    (
        "Nov. 29",
        (
            "The preliminary analysis adds a test of how high the cloud rose. Both models "
            "assume it topped out at about 820 feet, which no one has checked against the "
            "blast. Rerun once with the top at 200 feet on the weather analyzed afterward, both "
            "put the cloud&rsquo;s edge south of the nearest continuous lead monitor (AS01) as "
            "well, one of them by about a single model cell. For the 7% case the tracker then "
            "leaves essentially nothing there and "
            "NOAA&rsquo;s HYSPLIT about 0.01 &micro;g/m&sup3;, where they gave 1.3 and 0.44. On "
            "the forecast the monitor stays inside the cloud. The analysis says why the two "
            "models differ; neither run says how high the cloud was. These are model "
            "estimates, not measurements. The maps did not change."
        ),
    ),
    (
        "Nov. 29",
        (
            "On the maps, every water sampling site in the &ldquo;EPA sampling sites&rdquo; box "
            "now counts as sampled after the blast, with its collection times corrected. "
            "EPA&rsquo;s map stores Iowa clock times as if they were UTC, so 35 of its 64 water "
            "results had been read as taken before the 9 a.m. blast; EPA says all 64 are "
            "post-detonation samples (EPA Press Office 2026b). Each read &ldquo;NON "
            "DETECT.&rdquo; A water site&rsquo;s details now say EPA tests water for total lead "
            "(EPA Press Office 2026a) and still give no detection limit. The lead monitors&rsquo; "
            "times were already right. The maps&rsquo; numbers did not change."
        ),
    ),
    (
        "Nov. 28",
        (
            "Construction Physics, a newsletter (Nov. 28), added to the mentions of the Iowa "
            "Lead Tracker, which are now a bulleted list. The maps did not change."
        ),
    ),
    (
        "Nov. 28",
        (
            "The &ldquo;EPA sampling sites&rdquo; box is now on when a map opens; untick it to "
            "hide the sites. The maps&rsquo; numbers did not change."
        ),
    ),
    (
        "Nov. 28",
        (
            "The preliminary analysis adds the maker&rsquo;s published detection limit for lead "
            "on the kind of monitor EPA used (0.0064 &micro;g/m&sup3; for 5-minute samples) and "
            "what follows from it at the nearest monitor, and how EPA says it averaged the "
            "readings (over five minutes from 7 a.m. to 2 p.m. on the day of the blast, hourly "
            "otherwise). It no longer lists an inlet too small for coarse particles as a "
            "possible reason for the near-zero readings, since EPA says the monitors used total "
            "suspended particulate inlets (EPA Press Office 2026a). Each of its revision notes "
            "now gives the time as well as the date. Its finding about where the monitors sat "
            "is unchanged. The maps did not change."
        ),
    ),
    (
        "Nov. 28",
        (
            "On the maps for the 9 a.m. blast, a new &ldquo;EPA sampling sites&rdquo; box, off "
            "by default, shows sites from EPA&rsquo;s public map: its four continuous lead "
            "monitors, its air sampling sites, and its soil and water sampling locations (so "
            "far all sampled before the blast), one symbol for each kind. A site is filled only "
            "once results from it have been posted "
            "since the blast, in the colors EPA&rsquo;s map uses (gray where EPA uses green); "
            "today that is the four lead monitors, each labeled with its highest reading. Tap "
            "or click a site for its results, the Army&rsquo;s published detection limit and a "
            "link to the site on EPA&rsquo;s map. These are EPA&rsquo;s preliminary "
            "measurements as posted, not model estimates; a reading near zero doesn&rsquo;t "
            "show whether a cloud missed the monitor or little lead got out. The maps&rsquo; "
            "numbers did not change."
        ),
    ),
    (
        "Nov. 28",
        (
            "The header, the About box, the summary and the questions add EPA&rsquo;s Nov. 28 "
            "news release: its first lab results found no lead in the 38 water samples it took "
            "after the blast at public water supplies (EPA Press Office 2026a). Results for tap "
            "water, soil, dust and air samples are still to come. The preliminary analysis now "
            "gives the continuous lead monitors&rsquo; inlets from the same release (total "
            "suspended particulate) and notes that EPA says they were switched off at 3 p.m. "
            "Nov. 26, though its feed shows readings from AS03 until 7:21 a.m. Nov. 27, and that "
            "they read 0.0 for 30 hours after the blast, though the feed shows small nonzero "
            "readings in that time. The maps did not change."
        ),
    ),
    (
        "Nov. 28",
        (
            "The preliminary analysis and this change log no longer say EPA&rsquo;s real-time "
            "dust monitors (DustTrak) don&rsquo;t measure lead. Their maker&rsquo;s description "
            "says what they measure (the mass of particles in the air, by light scattering; "
            "TSI, cited 2026), not what they can&rsquo;t. The maps did not change."
        ),
    ),
    (
        "Nov. 27",
        (
            "&ldquo;When was the detonation?&rdquo; is rewritten in order, in three short "
            "paragraphs: the blast and the advice before it, what officials have reported "
            "since, then the Army&rsquo;s maps and where to get help. The page still says to "
            "follow official instructions in the header, the About box, the summary&rsquo;s "
            "opening note and the last question. The maps did not change."
        ),
    ),
    (
        "Nov. 27",
        (
            "&ldquo;EPA&rsquo;s four real-time lead monitors&rdquo; now reads &ldquo;four "
            "continuous lead monitors&rdquo; and says which: the Xact analyzers at stations "
            "AS01&ndash;AS04, which measure lead directly, not the air-sample cassettes at "
            "EPA&rsquo;s other stations (such as AS-06 and AS-12), whose lead results need lab "
            "analysis. Some of those stations also have real-time dust monitors. The "
            "lab-analyzed samplers are called air-sample cassettes throughout. "
            "Same on the preliminary analysis page and its map. The maps did not change."
        ),
    ),
    (
        "Nov. 27",
        (
            "The map opens on the U.S. Army mitigated case (26%), the Army&rsquo;s own estimate, "
            "since its deposition maps haven&rsquo;t been updated. The header and About box are "
            "shorter: the official word and links, this site&rsquo;s preliminary analysis, and "
            "the lab results still needed. The Nov. 24 evacuation and the Army&rsquo;s maps "
            "moved here, under Timeline; the court case is here too. The maps did not change."
        ),
    ),
    (
        "Nov. 27",
        (
            "The summary has a new section, &ldquo;How this compares with the NOAA HYSPLIT "
            "model&rdquo;. It says in plain words what NOAA and HYSPLIT are, that this site "
            "ran HYSPLIT itself, and how the two models&rsquo; results compare: the direction "
            "of the lead on the ground and how far 5 &micro;g/ft&sup2; reaches in each case. "
            "The numbers come from the maps. The maps did not change."
        ),
    ),
    (
        "Nov. 27",
        (
            "The maps for the 9 a.m. blast have a new box under the map, &ldquo;Army&rsquo;s "
            "final forecast&rdquo;. It draws the zones from the Army&rsquo;s own final forecast "
            "maps, for 26% of the lead airborne, over either model&rsquo;s result: lead in "
            "air of 0.18 &micro;g/m&sup3; or more with the Army&rsquo;s time marks, and lead "
            "on the ground of 5 and 100 &micro;g/ft&sup2; or more. This site traced them "
            "from the Army&rsquo;s pictures and placed them by county lines, to about 0.6 "
            "mile. The maps&rsquo; own numbers did not change."
        ),
    ),
    (
        "Nov. 27",
        (
            "The archived-weather maps have a new button under the map, &ldquo;NOAA "
            "HYSPLIT&rdquo;, beside &ldquo;Iowa Lead Tracker&rdquo;. It switches the map from "
            "this site&rsquo;s model to NOAA&rsquo;s HYSPLIT model, run on NOAA&rsquo;s archive "
            "of the same weather model for the same assumed release, in the colors of "
            "HYSPLIT&rsquo;s own plots. It is a second model&rsquo;s estimate, not a "
            "measurement. The deposition view now opens showing 5 &micro;g/ft&sup2; or more, "
            "EPA&rsquo;s lowest dust-lead action level (for indoor floors), the way the air "
            "views open at 0.15 &micro;g/m&sup3;. Before, its colors ran down to one "
            "ten-thousandth of the map&rsquo;s highest value, amounts far below what a lab "
            "must be able to measure on a dust wipe (80% of the action level; EPA 2024b). "
            "Untick &ldquo;show only&rdquo; under the map to see the lower values: they are "
            "hidden, not zero, and the level is a choice about what to draw, not a line between "
            "safe and unsafe. The maps&rsquo; own numbers did not change."
        ),
    ),
    (
        "Nov. 26",
        (
            f'Correction to the <a href="{ANALYSIS_PATH}">preliminary analysis</a> of '
            "EPA&rsquo;s monitors. It said soil samples would show lead that came down. For "
            "the amounts the models put on the ground, soil samples probably can&rsquo;t: "
            "even the highest would add less than 0.1 mg/kg to soil that already holds about "
            "22 mg/kg. Wipes of surfaces near the path can. The analysis and its summary on "
            "this page now say so. The maps did not change."
        ),
    ),
    (
        "Nov. 26",
        "Snopes (Nov. 25) added to the mentions of the Iowa Lead Tracker. The maps did not change.",
    ),
    (
        "Nov. 26",
        (
            "The page gives the blast time as 9:00 a.m. CST, from the Army&rsquo;s own 3 p.m. "
            "maps (&ldquo;DTG: 25NOV2026 0900 CST&rdquo;), and adds the weather observed at "
            "blast time at the Burlington, Fort Madison and Mount Pleasant airports (Iowa "
            "Environmental Mesonet): northeast winds of about 7 to 12 mph, close to the "
            "archived and forecast winds, and clear skies, unlike the forecast&rsquo;s 100% "
            "cloud cover. The maps did not change."
        ),
    ),
    (
        "Nov. 26",
        (
            "The map now opens on a 9 a.m. blast, the low case, and archived weather "
            "(NOAA&rsquo;s HRRR model as served at 6:51 p.m. CST on Nov. 25, after the hours "
            "modeled had passed). Opening on the low case is not a finding that little lead "
            "got out. A new Weather menu also has the forecast shown before the "
            "blast; those maps did not change. Before, the map opened on the EPA permit case "
            "and showed only the forecast. The 8:30 and 9:30 a.m. blast times are gone; 9 a.m. is "
            "the time the Army had set. The archived-weather maps start the cloud midway between "
            "the two magazines the blasts were in (40.8096, &minus;91.2692), from a "
            "reader&rsquo;s tip checked against published imagery and video; the forecast maps "
            "still start it at the point for the whole plant. The summary, the questions, and "
            "llms.txt describe both sets of maps."
        ),
    ),
    (
        "Nov. 26",
        (
            "Added a preliminary analysis of where EPA&rsquo;s four real-time lead monitors "
            "sat, compared with the forecast path and with models rerun on NOAA&rsquo;s weather "
            f'analysis (<a href="{ANALYSIS_PATH}">the analysis</a>). The header, the About '
            "box, the summary, the questions, and llms.txt report it. The header also links "
            "EPA&rsquo;s data viewer and the Army&rsquo;s updates. The maps did not change."
        ),
    ),
    (
        "Nov. 25",
        (
            "After the blast: the page now says Middletown&rsquo;s city clerk reported that the "
            "Army, CDC, EPA and FEMA had confirmed normal activities could resume (CBS2 Iowa, "
            "Nov. 25), and the FEMA evacuation is shown as Nov. 24 advice. Text written before "
            "the blast is now in the past tense: what the map shows, how sure it is, the "
            "forecast winds, the release point, the mitigation, and how to cite the map. The "
            "Wednesday to Friday page says the Thursday and Friday runs are for reference, and "
            "its forecast refresh stops. The maps did not change."
        ),
    ),
    (
        "Nov. 25",
        (
            "The &ldquo;When&rdquo; paragraph no longer repeats the planned 9 a.m. time (from "
            "the Army&rsquo;s Nov. 24 advisory and FEMA&rsquo;s alert); the "
            "Army&rsquo;s Nov. 24 advisory is now cited on its evacuation and shelter advice. "
            "The maps did not change."
        ),
    ),
    (
        "Nov. 25",
        (
            "The Army&rsquo;s 3 p.m. update: air sensors report no lead detection, ground "
            "sampling is underway, and people should wait for its all-clear. EPA&rsquo;s "
            "real-time readings through 4 p.m. were all below the 0.18 &micro;g/m&sup3; "
            "detection limit the Army cites; lab and soil and water results are still pending. "
            "The Army&rsquo;s latest maps (191 sq mi above 5 &micro;g/ft&sup2;) replace the "
            "Nov. 24 ones as &ldquo;latest&rdquo;. The maps here did not change."
        ),
    ),
    (
        "Nov. 25",
        (
            "Early air readings: EPA&rsquo;s four real-time lead monitors southwest of the "
            "plant, through 12:20 p.m. CST, with a note that lab results from the other air "
            "samples, and soil and water sampling, are still pending and needed. The maps did "
            "not change."
        ),
    ),
    (
        "Nov. 25",
        (
            "The page now says news outlets report the Army carried out the detonation "
            "Wednesday morning (New York Times, Nov. 25), and to wait for the Army&rsquo;s "
            "official confirmation of the results, which the Army said it would give by 11 a.m. "
            "CST (Army update, Nov. 25). The header, the &ldquo;When was the "
            "detonation?&rdquo; question and the time paragraph now speak of the blast in "
            "the past tense. The maps did not change."
        ),
    ),
    (
        "Nov. 25",
        (
            "The About box is shorter: when, the evacuation zone and FEMA helpline, the "
            "Army&rsquo;s maps, what the map shows, and a clearer warning: it comes with no "
            "warranty, its maker isn&rsquo;t responsible for loss or harm from using it, and it "
            "can&rsquo;t say whether any one place will get lead. The details of "
            "the four cases, the mitigation, the timeline, and news mentions moved here. The "
            "maps did not change."
        ),
    ),
    (
        "Nov. 25",
        (
            "The weather-model spread now uses NOAA&rsquo;s GFS itself: the GFS feed it used "
            "was really HRRR for the first two days, so HRRR was counted twice. ECMWF&rsquo;s "
            "run now uses ECMWF&rsquo;s own mixing height instead of a fixed typical value."
        ),
    ),
    (
        "Nov. 25",
        (
            "The wind at about 250 m above the ground (the 975 hPa level, near the top of the "
            "cloud) is now used. A rule meant to skip levels under the ground left it out, so "
            "the wind between 80 m and about 450 m was a straight-line guess."
        ),
    ),
    (
        "Nov. 25",
        (
            "Maps drawn from the HRRR forecast use its 80 m wind near the ground. The "
            "forecast service has no 120 m wind for HRRR, so until now the wind between "
            "the ground and the lowest pressure level was estimated from the 10 m wind."
        ),
    ),
    (
        "Nov. 25",
        (
            "Added what the Army described at its Nov. 24 news conference: a vent in the "
            "barriers, two walls of water tanks, a foam-filled dam and a screen and foam on the "
            "magazines, and Col. Aaron Teller&rsquo;s account of a 1977 blast with no "
            "mitigation that put about 25% of the lead into the air (Lis 2026; Purpura 2026). "
            "Added a note that moving where the blast starts by 2 or 3 miles changes which "
            "towns are inside the lines more than how far they reach. The maps did not change."
        ),
    ),
    (
        "Nov. 24",
        (
            "FEMA&rsquo;s evacuation zone and helpline are in the page header. Text that said "
            "the Army hadn&rsquo;t disclosed how much lead gets airborne now gives the "
            "Army&rsquo;s estimate, an emission factor of 0.26 with its barriers, water wall, "
            "gel blocks, foam and misters (McFate 2026b; U.S. Army 2026c)."
        ),
    ),
    (
        "Nov. 24",
        (
            "The middle case is now 26% of the lead airborne, labeled &ldquo;U.S. Army "
            "mitigated&rdquo;: the emission factor of 0.26 in "
            "the Army&rsquo;s Nov. 24 &ldquo;Mitigated 0.26&rdquo; plume maps (U.S. Army "
            "2026c), instead of the 20% upper-bound precedent from a Department "
            "of Energy handbook."
        ),
    ),
    (
        "Nov. 24",
        (
            "Maps open on a 9 a.m. blast, the time in the Army&rsquo;s Nov. 24 public safety "
            "advisory and FEMA&rsquo;s emergency alert (McFate 2026b; FEMA 2026). Blast times "
            "are now 8:30, 9:00 and 9:30 a.m. only, so forecast updates go out faster; the 10 "
            "a.m. to 1 p.m. maps were dropped."
        ),
    ),
    (
        "Nov. 24",
        "The cloud now spreads with the forecast&rsquo;s turbulence instead of fixed "
        "stability-class curves. The new method matched measured spread in two tracer "
        "experiments and NOAA&rsquo;s HYSPLIT model better. The cloud is wider: the highest "
        "levels mostly reach less far, and the lowest air level covers a larger area. "
        "Details: " + _a(TURBULENCE_URL, "TURBULENCE.md"),
    ),
    (
        "Nov. 24",
        (
            "Blasts modeled every hour from 9 a.m. to 1 p.m., after the Army said &ldquo;Wednesday "
            "morning&rdquo;; Thursday maps removed."
        ),
    ),
    (
        "Nov. 23",
        (
            "Dry deposition over cropland uses late-autumn values (Zhang et al. 2001); the "
            "weather-model spread also runs each forecast with a revised scheme (Emerson et al. "
            "2020). Source added for the 20% middle case (DOE 1994)."
        ),
    ),
    (
        "Nov. 22",
        "Maps for Wednesday, Nov. 25, the Army&rsquo;s new date, with four forecast models.",
    ),
    ("Nov. 20", "First published."),
]


def changes_html() -> str:
    """Return the change log as an HTML list."""
    items = "".join(f"<li><b>{when}:</b> {what}</li>" for when, what in CHANGES)
    return f'<ul class="changes">{items}</ul>'


def render(ctx: dict[str, Any], site_url: str, built_txt: str) -> str:
    """Return the HTML body of the Methodology and References dialog.

    Parameters
    ----------
    ctx
        Build facts, as for :func:`assumptions`, plus ``models`` (forecast models used).
    site_url
        Address given in the "Citing this map" entry.
    built_txt
        Build time shown as "Last updated".
    """
    refs = "".join(f"<li>{r}</li>" for r in REFERENCES)
    rows = "".join(
        f'<tr><th scope="row">{a}</th><td>{b}</td><td>{c}</td></tr>' for a, b, c in assumptions(ctx)
    )
    today = dt.datetime.now(SITE_TZ).date()
    return f"""
  <p><b>{METHOD_HEAD}</b> {method_intro(ctx["pct"])}</p>
  <p><b>{ANALYSIS_HEAD}</b> {ANALYSIS_METHOD}</p>
  <p><b>{HYSPLIT_HEAD}</b> {HYSPLIT_METHOD}</p>
  <p><b>{ARMY_BOX_HEAD}</b> {ARMY_BOX_METHOD}</p>
  <h3>{CHANGES_HEAD}</h3>
  {changes_html()}
  <h3>References</h3>
  <p class="meta">Sources for the model, data, and assumptions.</p>
  <ul class="refs">{refs}</ul>
  <p class="meta">{data_credits(ctx.get("models", []))}</p>
  <h3>Key assumptions</h3>
  <div class="tablewrap" tabindex="0" role="region" aria-label="Table"><table>
    {ASSUME_HEAD}
    <tbody>{rows}</tbody></table></div>
  <h3>Citing this map</h3>
  <p>Iowa Lead Tracker, 2026: Unofficial estimate of lead dispersal from the 25 November
    2026 detonation at the Iowa Army Ammunition Plant. Interactive map, accessed
    {today.day} {today.strftime("%B %Y")}, {_a(site_url)}.</p>
  <p class="meta">{CONTACT_HTML}</p>
  <p class="meta">{LICENSE_HTML}</p>
  <p class="meta">Model code: puff_dispersal.py ({_a(SOURCE_URL)}), a Gaussian puff
    screening model. It is not a regulatory or emergency-response model.
    Last updated {html.escape(built_txt)}.</p>"""
