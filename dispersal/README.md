# dispersal

This package is the Gaussian puff model behind `puff_dispersal.py`, with one module for
each topic. [`MODEL.md`](../MODEL.md) tells how the model works and gives its limits.
This file is about the code.

| Module | What's in it | Tests |
|---|---|---|
| `constants` | physical constants, unit conversions | |
| `types` | type aliases (annotations only) | |
| `units` | parsers for masses, concentrations, size distributions, times | `test_units` |
| `source_term` | explosion cloud height and TNT equivalence, materials, size presets, release cases | `test_source_term` |
| `particles` | diameter, slip correction, settling velocity | `test_particles` |
| `deposition` | dry deposition (Zhang et al. 2001; Emerson et al. 2020; the ISC3, AERMOD and CALPUFF schemes), drop collection (Slinn 1984) | `test_deposition` |
| `dispersion` | stability classes, Briggs sigma curves, puff growth, ground reflection, `erf` | `test_dispersion` |
| `turbulence` | `--spread turbulence`: u*, L, w* (AERMET), sigma_v and sigma_w (CALPUFF), Draxler puff growth | `test_turbulence` |
| `met` | Open-Meteo download and cache, the met field, transport winds | `test_model` |
| `hybrid` | `--vertical particles`: HYSPLIT's particles in the vertical, puffs across | `test_vertical_options` |
| `model` | the puff model (`run_model`), the residual layer, `--puff-split calpuff` | `test_model`, `test_residual_layer`, `test_vertical_options`, `test_regression` |
| `grid` | puff records to hourly map fields, ensemble smear | `test_model`, `test_regression` |
| `output` | packed fields, HYSPLIT files, the HTML page | `test_output` |

## Rules

- **Imports point down.** `constants` and `types` import nothing from the package.
  `particles`, `units`, `source_term`, `dispersion` and `output` sit on them.
  `deposition` sits on `particles`, and `turbulence` on `deposition` (for the names of
  the regulatory schemes). `met` and `grid` sit on `dispersion`. `hybrid` and `model`
  are on top. Nothing here imports `puff_dispersal.py`, which is only the command line
  and the run driver.
- **One exception.** `model.run_model` calls `hybrid.run_particles`, and
  `run_particles` uses the puff model's release, budget, surface layer and dry
  deposition. Thus `run_particles` imports these from `model` when it runs, not at the
  top of `hybrid`. This keeps the two modules from importing each other at load time.
- **Physics gets a source.** A function that implements a published method names it in a
  `References` section of its docstring. For the citation, it uses the works on the
  site's References list. A named constant with a physical meaning says where it comes
  from.
- **Refactors leave the maps bit-identical.** Floating-point results depend on the order
  of operations. Thus a change that moves or tidies code must not reorder the
  arithmetic. To prove it, build the site before and after the change. Then run
  `tools/compare_site.py` (see the main README).
- **A change to the physics is a decision.** If the maps should change, regenerate the
  golden file (`python -m tests.test_regression`). Then say why in the commit.
