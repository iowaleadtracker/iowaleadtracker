#!/usr/bin/env python3
"""Check that two builds of the site are the same apart from build timestamps.

Use this script to prove that a code change which should not change any output really does not:

    python3 tools/compare_site.py OLD_SITE_DIR NEW_SITE_DIR

Each map page (``maps/*.html``, and the staged days' ``s-*/maps/*.html``) embeds the
model output as JSON. The script compares the payloads exactly (every number, every
string) after it removes ``meta.generated``, the build time. It compares the landing page
as text after it removes the build-time phrases and the hashed names of the map files.
These names come from a hash of the content, so they change whenever ``generated`` does.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

MARKER = "const DATA = "
# Phrases on the landing page that carry the build time, and hashed map names.
VOLATILE = [
    re.compile(r"As of this update \([^)]*\)"),
    re.compile(r"Last updated [^<.]*\."),
    # the build time after "(As of", "(as of" or "(Updated", e.g. December 6, 2026, at 2:26 p.m. CST
    re.compile(
        r"\((?:[Aa]s of|Updated) [A-Z][a-z]+ \d{1,2}, \d{4}, at \d{1,2}:\d\d [ap]\.m\. [A-Z]{3}"
    ),
    re.compile(r'const BUILT = "[^"]*";'),
    re.compile(r"<lastmod>[^<]*</lastmod>"),
    re.compile(r'"dateModified":\s*"[^"]*"'),
    # m/permit-0900-<hash>, m/2026-11-26-permit-0900-<hash>, m/archived-permit-0900-<hash>
    re.compile(r"m/((?:\d{4}-\d\d-\d\d-)?(?:[a-z]+-)?[a-z]+-\d{4})-[0-9a-f]{10}"),
]


def payload(page: Path) -> dict[str, Any]:
    """Return the model payload embedded in a map page, without the build time."""
    text = page.read_text(encoding="utf-8")
    start = text.index(MARKER) + len(MARKER)
    data: dict[str, Any] = json.JSONDecoder().raw_decode(text, start)[0]
    data["meta"].pop("generated", None)
    return data


def first_difference(a: Any, b: Any, path: str = "") -> str | None:  # noqa: ANN401 - JSON values
    """Return the key path of the first difference between two JSON values, if any."""
    if type(a) is not type(b):
        return f"{path or '/'}: type {type(a).__name__} != {type(b).__name__}"
    if isinstance(a, dict):
        return _dict_difference(a, b, path)
    if isinstance(a, list):
        return _list_difference(a, b, path)
    return None if a == b else f"{path}: {_short(a)} != {_short(b)}"


def _short(value: object) -> str:
    """Return a value's repr, cut short: a packed field's data runs to megabytes."""
    text = repr(value)
    return text if len(text) <= 80 else text[:77] + "..."


def _dict_difference(a: dict[str, Any], b: dict[str, Any], path: str) -> str | None:
    for key in sorted(set(a) | set(b)):
        if key not in a or key not in b:
            return f"{path}/{key}: missing on one side"
        found = first_difference(a[key], b[key], f"{path}/{key}")
        if found:
            return found
    return None


def _list_difference(a: list[Any], b: list[Any], path: str) -> str | None:
    if len(a) != len(b):
        return f"{path}: length {len(a)} != {len(b)}"
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        found = first_difference(x, y, f"{path}[{i}]")
        if found:
            return found
    return None


def normalized_index(site: Path) -> str:
    """Return the landing page with build-time phrases and hashed names neutralized."""
    text = (site / "index.html").read_text(encoding="utf-8")
    for pattern in VOLATILE:
        text = pattern.sub(lambda m: m.group(1) if m.groups() else "", text)
    return text


def map_pages(site: Path) -> list[str]:
    """Return a built site's map pages, the main ones and the staged days', as paths."""
    pages = [*site.glob("maps/*.html"), *site.glob("s-*/maps/*.html")]
    return sorted(str(p.relative_to(site)) for p in pages)


def main(argv: list[str]) -> int:
    """Compare two site directories; return 0 when they match."""
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        print("usage: compare_site.py OLD_SITE_DIR NEW_SITE_DIR", file=sys.stderr)
        return 2
    old, new = (Path(p) for p in argv)
    names = map_pages(old)
    if names != map_pages(new):
        print("different sets of map pages", file=sys.stderr)
        return 1
    bad = 0
    for name in names:
        diff = first_difference(payload(old / name), payload(new / name))
        if diff:
            bad += 1
            print(f"DIFFERENT {name}: {diff}")
    if normalized_index(old) != normalized_index(new):
        bad += 1
        print("DIFFERENT index.html (after removing build times)")
    print(f"{len(names)} maps compared, {bad} difference(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
