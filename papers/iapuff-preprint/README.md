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
Once the paper is submitted to a journal, set `\journalname` in `main.tex`: EarthArXiv
asks that the header then also name the journal, and the build adds "also submitted to
..." to the header and the first-page notice.

## Files

- `main.tex`: preamble, title block, the not-peer-reviewed notice, keywords, and the
  draft/final switch.
- `abstract.tex`, `body.tex`: the text, sections 1 to 8 and the declarations.
- `references.tex`: the reference list, author-year, written by hand.
- `schematic.tex`: Figure 2, the model outline, in TikZ.
- `supplement.tex`: Supplement S1, the full change log (Section 3.9), with the sources it
  cites. `make supplement` writes `supplement-log.tex` from the site's own log
  (`works_cited.CHANGES` and `REFERENCES`) with `scripts/supplement.py`, then builds
  `supplement.pdf`. `make eartharxiv` joins the final paper and the supplement into
  `iapuff-eartharxiv.pdf`, the one file to post (EarthArXiv takes supplements only as
  links to other hosts). `make essoar` builds `iapuff-essoar.pdf` for ESS Open Archive
  instead: the final paper alone, naming that server in its header and cover note, with
  Section 3.9 linking the change log (the site and the archived release) rather than
  appending it. `make arxiv` does the same for arXiv, which takes LaTeX source rather than
  a PDF made from it and compiles with pdfLaTeX: `scripts/arxiv.py` stages the sources and
  the figures they use into `iapuff-arxiv-src.tar.gz` (the file to upload), and the
  target compiles a copy of that bundle with pdfLaTeX into `iapuff-arxiv.pdf` to check
  first. Under pdfLaTeX the paper uses the same TeX Gyre Termes from Type 1 fonts.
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

- [x] Tag the release, archive it on Zenodo, and put the version DOI in Section 3.6 and
      the data and code statement (v1.0.0, 10.5281/zenodo.24777341; all versions
      10.5281/zenodo.24777340).
- [x] Rerun `scripts/` from that tag and check the numbers are unchanged (December 3,
      2026: all 16 runs; Tables 2, 4 and 7, the abstract's reach and peak air, the 218°
      axis and Section 4.2's percentage changes all match; the redrawn figures differ
      from the committed ones by at most 2 of 255 in under 0.03% of pixels, with
      matplotlib 3.11.2).
- [ ] Optional courtesy: send Dr. Thomas and Dr. Kroutil the final acknowledgment
      paragraph. Dr. Kroutil gave his roles in writing; Dr. Thomas's come from his
      sworn affidavit of November 20, 2026 (Eighth Circuit No. 26-3374).
- [ ] ORCID record: EarthArXiv requires the profile to show education and current
      affiliation, with an email that matches the submitting account.
- [ ] Run `make final` and read the PDF once more.

Done for this draft: sources for the explosive energy (Meyer et al. 2002) and particle
density (NOAA CAMEO Chemicals), the Holtslag and van Ulden reference, the scripts behind
every figure, a site map, model schematic and sensitivity figure, a text citation for
every figure, SI units in every table, and the final build.

## For a journal

Most atmospheric-science journals take LaTeX with BibTeX. To submit, move the
references to a `.bib` file with `natbib` author-year citations and switch `main.tex` to
the journal's class (for example Elsevier's `elsarticle` or AGU's `agujournal2019`).
