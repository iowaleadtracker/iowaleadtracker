"""Check that docstrings list the sources they name in a numpy-style References section.

A docstring that names a source by author and year, such as ``Slinn (1984)``, ``Zhang et
al. 2001`` or ``EPA (2026a)``, must list it in a References section. That section has a
heading underlined with dashes, as numpydoc writes it. It comes after the other sections,
and only Examples can come after it. Each work named elsewhere in the docstring must
appear there by the same name and year. A ``References:`` paragraph is not the numpy form.

Text in double backticks is code, not a citation. This script does not check code
comments. Ruff checks the layout of the sections (pydocstyle, numpy convention).

Usage::

    python tools/check_references.py [FILE ...]

With no files, it checks every Python file that git tracks. It prints one line for each
problem, and exits 1 if there are any.
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

ROOT = Path(__file__).resolve().parent.parent

#: numpydoc's sections in their order. Only Examples can follow References.
SECTIONS = (
    "Parameters",
    "Attributes",
    "Methods",
    "Returns",
    "Yields",
    "Receives",
    "Other Parameters",
    "Raises",
    "Warns",
    "Warnings",
    "See Also",
    "Notes",
    "References",
    "Examples",
)
_SECTION = re.compile(r"^(?P<name>[A-Z][A-Za-z ]+)\n-{3,}[ \t]*$", re.MULTILINE)
_PARAGRAPH = re.compile(r"^[ \t]*References?[ \t]*:", re.MULTILINE)
_LITERAL = re.compile(r"``.*?``", re.DOTALL)

# An author (or "et al.", or a possessive) directly before a year: "Slinn (1984)",
# "Zhang et al. 2001", "Draxler's (1976)", "EPA (2026a)", "Homann and Aluzzi\n2014".
_CITE = re.compile(
    r"(?P<name>[A-Z][A-Za-z\-]*[A-Za-z])(?:['\u2019]s)?(?: et al\.)?,?\s+\(?"
    r"(?P<year>(?:1[89]|20)\d\d[a-z]?)\b"
)
# Words that come before a year without naming an author.
_MONTHS = "January February March April May June July August September October November December"
_WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"
_WORDS = "In On By Since From Until Before After As At Of The To For And Or Year Version"
_NOT_AUTHORS = frozenset(
    [
        *_MONTHS.split(),
        *(m[:3] for m in _MONTHS.split()),
        "Sept",
        *_WEEKDAYS.split(),
        *_WORDS.split(),
    ]
)


def citations(text: str) -> Iterator[tuple[str, str]]:
    """Yield (author, year) for each source named in ``text``."""
    for m in _CITE.finditer(text):
        if m.group("name") not in _NOT_AUTHORS:
            yield m.group("name"), m.group("year")


def _listed(name: str, year: str, refs: str) -> bool:
    """Return whether ``refs`` lists ``name``'s work of ``year`` (in one entry, before a ';')."""
    flat = " ".join(refs.split())
    return re.search(rf"\b{re.escape(name)}\b[^;]*?\b{re.escape(year)}\b", flat) is not None


def check_docstring(doc: str) -> list[str]:
    """Return the problems with one (cleaned) docstring's citations."""
    doc = _LITERAL.sub("``", doc)
    problems = []
    if _PARAGRAPH.search(doc):
        problems.append('"References:" paragraph; use a References section underlined with dashes')
    heads = list(_SECTION.finditer(doc))
    names = [h.group("name").strip() for h in heads]
    if "References" in names:
        i = names.index("References")
        start = heads[i].end()
        end = heads[i + 1].start() if i + 1 < len(heads) else len(doc)
        refs, rest = doc[start:end], doc[: heads[i].start()] + doc[end:]
        problems += [f'"{n}" section after References' for n in names[i + 1 :] if n != "Examples"]
    else:
        refs, rest = "", doc
    missing = sorted({(n, y) for n, y in citations(rest) if not _listed(n, y, refs)})
    if missing and not refs:
        problems.append(
            "names " + ", ".join(f"{n} {y}" for n, y in missing) + " but has no References section"
        )
    elif missing:
        problems.append(
            "References section does not list " + ", ".join(f"{n} {y}" for n, y in missing)
        )
    return problems


def check_source(source: str, filename: str = "<string>") -> list[str]:
    """Return ``file:line: problem`` lines for every docstring in a Python source."""
    tree = ast.parse(source, filename)
    out = []
    nodes = [
        tree,
        *(
            n
            for n in ast.walk(tree)
            if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        ),
    ]
    for node in nodes:
        doc = ast.get_docstring(node, clean=True)
        if not doc:
            continue
        line = node.body[0].lineno
        out += [f"{filename}:{line}: {p}" for p in check_docstring(doc)]
    return out


def tracked_python_files() -> list[Path]:
    """Return every Python file that git tracks in the repository."""
    names = subprocess.run(
        ["git", "ls-files", "*.py"],  # noqa: S607 - git from PATH, as pre-commit runs it
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return [ROOT / n for n in names]


def main(argv: Sequence[str] | None = None) -> int:
    """Check the files named, or every tracked Python file; return the exit status."""
    args = list(sys.argv[1:] if argv is None else argv)
    files = [Path(a) for a in args] if args else tracked_python_files()
    problems = []
    for f in files:
        problems += check_source(f.read_text(encoding="utf-8"), str(f))
    for p in problems:
        print(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
