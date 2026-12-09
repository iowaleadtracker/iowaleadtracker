# Notes for contributors and coding agents

Iowa Lead Tracker is an unofficial public model. It shows where lead from a planned
detonation could travel. People can read it during an emergency, so accuracy and clear
warnings are more important than features. Start with `README.md`. The model is in
`MODEL.md`. The Iowa scenario and each of its assumptions are in
`scenarios/iowa-aap-lead-azide/README.md`.

## Layout

- `puff_dispersal.py`: the command line and the run driver.
- `dispersal/`: the model, one module for each topic (see its README).
- `scenarios/iowa-aap-lead-azide/`: the site build (`make_map_picker.py`), the page text
  (`forecast_summary.py`, `works_cited.py`, `index_template.html`) and the saved
  forecasts.
- `tests/`: the test suite (see its README). `tools/compare_site.py`: the build
  comparison.

## Before you finish a change

Run these commands:

```bash
pre-commit run --all-files   # ruff, ruff format, mypy, fast tests, file checks
pytest                       # the full suite
pnpm install && pnpm lint    # front-end lint: oxlint (JS), ESLint (HTML, CSS); Node from .nvmrc
pnpm test:map                # the map page in a browser (Playwright), with saved map data
pnpm test:site               # the built site in a browser: pages, CSP, accessibility (after --build)
```

CI (`.github/workflows/ci.yml`) runs these commands and an offline site build on each
push. The front-end lint and the browser tests run on each branch except `main`, so they
do not run on the merge. `main` takes changes only through a reviewed pull request.

If the change must not change the published maps, prove it:

```bash
cp -R scenarios/iowa-aap-lead-azide/outputs/site /tmp/site-before   # build first if empty
python3 scenarios/iowa-aap-lead-azide/make_map_picker.py --build
python3 tools/compare_site.py /tmp/site-before scenarios/iowa-aap-lead-azide/outputs/site
```

## Rules

- **Do not change the maps by accident.** Each change to the numbers must be
  intentional. Explain it in the commit, and show it in `tests/data/`
  (`python -m tests.test_regression`). A forecast refresh (`tools/refresh_forecast.py`)
  makes this data again for you.
- **Do not weaken the warnings.** These warnings must stay in each place where they
  are (page, map banner and legend, summary, FAQ, `llms.txt`, share image):
  "Unofficial estimate, not from the Army or any government agency", "Don't use it to
  decide if you're safe", and the caveat after each list of towns. `tests/test_site.py`
  makes sure of this.
- **No verdicts for an address.** The site never says that a place is safe or unsafe.
  It never tells people to stay or to leave. It refers them to the official
  instructions.
- **Cite only what you can verify.** Put each new source in `works_cited.py` and in the
  docstrings that use it, in a numpy-style References section. `tools/check_references.py`
  (pre-commit runs it) checks that each source that a docstring names is in that section.
  Cite a formula or a table that you read in another source as given there, for example
  "Draxler (1976), as given by Scire et al. (2000)". It is not necessary to add that you
  did not read the original. If you cannot check a source at all, say so. Do not cite it.
- **Do not deploy or publish without the maintainer.** A merge to `main` is a
  deployment: `.github/workflows/deploy.yml` deploys iowaleadtracker.com, and the mirror
  at iowaleadtracker.github.io builds again from `main`. `make_map_picker.py --deploy`
  and `--publish` (run by hand) also change the live site. Never commit
  `deploy.local.json` or a token. That file holds the Cloudflare account ID, and git
  ignores it.
- **Check dated statements again.** Each build stamps this sentence again: "As of this
  update, a FEMA emergency alert ... sets the detonation for 9 a.m. Wednesday". The
  summary and the About dialog also give the court pause and the Iowa HHS time. Check
  the news before you merge to `main` (a merge deploys) or deploy by hand.
- **Keep tests offline.** No test can use the network (see `tests/README.md`).
- **Keep the saved forecasts as they are.** `met_cache/map_met_all.json` makes the live
  site again, byte for byte. A refresh of this file is an intentional step:
  `tools/refresh_forecast.py`, or the pull request of the scheduled `refresh-forecast`
  workflow (scenario README, "Refreshing on the day"). Older pulls go in an ignored
  `met_cache_retrieved_*` folder.

## Writing

All text in the repository and on the site follows the two rules below. This includes
documents, page text, docstrings, comments, command-line help, commit messages and pull
requests.

- **American English.** Spell words as Merriam-Webster does: center, meter, color,
  modeled, analyze, license. Quotations and the titles of cited works keep their own
  spelling.
- **ASD-STE100 Simplified Technical English** (Issue 9, January 2025, free of charge
  from ASD at asd-ste100.org). Use its writing rules:
  - Use one word for one thing, and one meaning for each word. Use common words.
    Technical names and technical verbs (for example "dry deposition", "σz", "settle")
    are permitted.
  - Write no more than 20 words in a sentence of an instruction and no more than 25
    words in a sentence of a description.
  - Write one topic in each paragraph and no more than six sentences in a paragraph.
  - Use the active voice. In a description, use the passive voice only when you do not
    know who or what does the action.
  - Use only the infinitive, the imperative, the simple present, the simple past, the
    simple future, and the past participle as an adjective. Do not make complex verb
    forms with auxiliary verbs. Use the "-ing" form only in a technical name.
  - Do not write a noun cluster of more than three words.
  - Do not leave out words (an article, a verb, a subject) to make a sentence shorter.
  - Write one instruction in each sentence, as a command. Use a vertical list for
    complex text.
  - Start each safety instruction with a clear command or condition.

These rules are as given by the Wikipedia article "Simplified Technical English". The
specification also has a dictionary of approved words. This repository does not check
text against that dictionary.

Some text does not change to follow these rules:

- quotations, and the titles and text of cited works;
- code, command-line options and data files;
- the warnings that `tests/test_site.py` fixes (see "Do not weaken the warnings");
- headings that links point to;
- the dated entries of a change log or a revision history;
- text that code matches or writes, for example the FEMA sentence that each build
  stamps, and the tables between `<!-- table:... -->` markers.
