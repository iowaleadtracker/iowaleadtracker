# IAPUFF preprint: working draft

The manuscript describing the model behind iowaleadtracker.com, for posting to an
Earth-science preprint server (ESS Open Archive or EarthArXiv). It is a working draft:
not peer reviewed, not yet posted, and not part of the site build.

## Build

```bash
cd papers/iapuff-preprint
make            # latexmk -xelatex; writes main.pdf (git-ignored)
make clean
```

Needs TeX Live with XeLaTeX and the TeX Gyre fonts (`texlive-xetex`, `tex-gyre`).

## Files

- `main.tex`: preamble, title block, the not-peer-reviewed notice, and the layout.
- `abstract.tex`, `body.tex`: the text, sections 1 to 8 and the declarations.
- `references.tex`: the reference list, author-year, written by hand.
- `figures/`: Figures 3 to 7, drawn for the paper from model runs of `main` at
  `e59564b` (forecast case from the 9:05 a.m. pull `182e5e9` and the 8:36 a.m. pull
  `c9f8e59`; archived case as the site builds it). Figures 1 and 2 are read straight from
  `docs/turbulence/`.

Figures and tables are numbered by LaTeX in order of appearance and cited with `\ref`.
Text marked **[TO CONFIRM: ...]** (`\tbc{...}` in the source) is a gap to close before
posting.

## Before posting

- [ ] Tag the release, archive it on Zenodo, and put the version DOI in Section 3.6 and
      the data and code statement. Regenerate every number and figure from that tag.
- [ ] Dr. Thomas's and Dr. Kroutil's approval of the acknowledgment wording.
- [ ] Sources for the explosive energy (1.64 MJ/kg) and the particle density
      (9,500 kg/m³), or label both as assumed in the text.
- [ ] Add a reference for Holtslag and van Ulden (Section 3.2), which the text cites but
      the list lacks.
- [ ] Commit the scripts that draw Figures 3 to 7, so the figures can be regenerated.
- [ ] Unit check: the SI values were converted from US units and rounded; Table 2 is in
      US units as produced.
- [ ] Site text: the site's peak-air figures (74, 273, 579, 1,050 µg/m³) are the
      forecast run's; the archived-weather run gives 79, 292, 620 and 1,125, which the
      paper uses.
- [ ] Missing figures: a site map with imagery, a model schematic, and a sensitivity
      summary.
- [ ] Cite each figure in the text, not only by placement.
- [ ] Remove the line numbers and `[TO CONFIRM]` styling for the posted version.
- [ ] Check the server's AI-use and formatting rules.

## For a journal

Most atmospheric-science journals take LaTeX with BibTeX. To submit, move the
references to a `.bib` file with `natbib` author-year citations and switch `main.tex` to
the journal's class (for example Elsevier's `elsarticle` or AGU's `agujournal2019`).
