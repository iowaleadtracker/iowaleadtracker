"""Stage the paper's LaTeX source for arXiv, which compiles submissions itself with pdfLaTeX.

Usage::

    python papers/iapuff-preprint/scripts/arxiv.py OUT_DIR

Writes OUT_DIR with the paper's .tex files and the figures it includes, all in one
``figures/`` folder (arXiv cannot reach ``docs/turbulence/``). ``main.tex`` gets the final
build's switches on its first line, since arXiv takes no command-line options: the arXiv
header, no line numbers, an error for any open item, and the change log linked rather
than appended. ``make arxiv`` tars the folder and compiles a copy with pdfLaTeX, as arXiv
will.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
FIGURE_DIRS = [HERE / "figures", HERE.parents[1] / "docs/turbulence"]
SOURCES = ["main.tex", "abstract.tex", "body.tex", "references.tex", "schematic.tex"]
SWITCHES = r"\def\finalbuild{}\def\arxivbuild{}"


def figures(tex: str) -> list[str]:
    """Return the image files ``tex`` includes, in order."""
    return re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", tex)


def main() -> None:
    """Copy the sources and figures into OUT_DIR, with the switches set in main.tex."""
    out = Path(sys.argv[1])
    if out.exists():
        shutil.rmtree(out)
    (out / "figures").mkdir(parents=True)
    tex = ""
    for name in SOURCES:
        text = (HERE / name).read_text(encoding="utf-8")
        if name == "main.tex":
            text = f"{SWITCHES}\n{text}"
        (out / name).write_text(text, encoding="utf-8")
        tex += text
    for fig in figures(tex):
        src = next((d / fig for d in FIGURE_DIRS if (d / fig).exists()), None)
        if src is None:
            sys.exit(f"figure not found: {fig}")
        shutil.copy2(src, out / "figures" / fig)
    print(f"{len(SOURCES)} sources, {len(figures(tex))} figures -> {out}")


if __name__ == "__main__":
    main()
