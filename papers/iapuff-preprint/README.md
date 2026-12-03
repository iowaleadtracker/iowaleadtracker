# IAPUFF preprint: working draft

The manuscript describing the model behind iowaleadtracker.com, for posting to
EarthArXiv. It is a working draft: not peer reviewed, not yet posted, and not part of the
site build.

## Build

```bash
cd papers/iapuff-preprint
make            # working draft: line numbers, open items in red; writes main.pdf
make final      # version to post: writes main-final.pdf; stops on any open item
make clean
```

Needs TeX Live with XeLaTeX, TikZ and the TeX Gyre fonts (`texlive-xetex`,
`texlive-pictures`, `tex-gyre`). Both PDFs are git-ignored.

`make final` follows EarthArXiv's rules for a self-formatted preprint: every page carries
the header "Non-peer reviewed preprint submitted to EarthArXiv", the first page gives the
full ORCID URL, and there are no line numbers. It fails while any `\tbc{...}` is left.

## Files

- `main.tex`: preamble, title block, the not-peer-reviewed notice, keywords, and the
  draft/final switch.
- `abstract.tex`, `body.tex`: the text, sections 1 to 8 and the declarations.
- `references.tex`: the reference list, author-year, written by hand.
- `schematic.tex`: Figure 2, the model outline, in TikZ.
- `figures/`: Figures 1 and 5 to 10, drawn by `scripts/figures.py`. Figures 3 and 4 are
  read straight from `docs/turbulence/`.
- `scripts/`: rebuild every model number and figure from saved weather only:

  ```bash
  python papers/iapuff-preprint/scripts/runs.py OUT        # 16 runs, about 10 minutes
  python papers/iapuff-preprint/scripts/measure.py OUT OUT/numbers.json
  python papers/iapuff-preprint/scripts/figures.py OUT     # into figures/
  ```

  `runs.py` runs the four cases on archived HRRR with the site build's own command
  (`make_map_picker.archived_runs`), with each deposition scheme, and the forecast case
  from the 8:36 a.m. (`c9f8e59`) and 9:05 a.m. (`182e5e9`) pulls with each commit's own
  code, as git worktrees (a shallow clone needs `git fetch --depth=200 origin main`).
  Tables 2, 4 and 7 and the deposition and air numbers in Sections 4 and 5 are
  `measure.py`'s output. Monitor values, the one-at-a-time tests and Table 6 (the
  University of Iowa plate sites) come from
  `scenarios/iowa-aap-lead-azide/postmortem/monitor-placement-brief/numbers.json`.

Figures and tables are numbered by LaTeX in order of appearance and cited with `\ref`.
Text marked **[TO CONFIRM: ...]** (`\tbc{...}` in the source) is a gap to close before
posting.

## Before posting

- [ ] Tag the release, archive it on Zenodo, and put the version DOI in Section 3.6 and
      the data and code statement. Rerun `scripts/` from that tag and check the numbers
      are unchanged.
- [ ] Optional courtesy: send Dr. Thomas and Dr. Kroutil the final acknowledgment
      paragraph. Dr. Kroutil gave his roles in writing; Dr. Thomas's come from his
      sworn affidavit of November 20, 2026 (Eighth Circuit No. 26-3374).
- [ ] ORCID record: EarthArXiv requires the profile to show education and current
      affiliation, with an email that matches the submitting account.
- [ ] Site text: the site's peak-air figures (74, 273, 579, 1,050 µg/m³) are the
      forecast run's; the archived-weather run gives 79, 292, 620 and 1,125, which the
      paper uses. (Changing the site deploys it.)
- [ ] Site text: `works_cited.py` labels the 1.64 MJ/kg energy "Assumed"; the paper now
      cites it as the explosion heat of lead azide in Meyer et al. (2002), 391 kcal/kg.
- [ ] Run `make final` and read the PDF once more.

Done for this draft: sources for the explosive energy (Meyer et al. 2002) and particle
density (NOAA CAMEO Chemicals), the Holtslag and van Ulden reference, the scripts behind
every figure, a site map, model schematic and sensitivity figure, a text citation for
every figure, SI units in every table, and the final build.

## For a journal

Most atmospheric-science journals take LaTeX with BibTeX. To submit, move the
references to a `.bib` file with `natbib` author-year citations and switch `main.tex` to
the journal's class (for example Elsevier's `elsarticle` or AGU's `agujournal2019`).
