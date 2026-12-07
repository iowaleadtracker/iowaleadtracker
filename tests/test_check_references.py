"""The docstring citation check (tools/check_references.py), run on small examples."""

from __future__ import annotations

from tools.check_references import check_docstring, check_source, citations

LISTED = """Settling velocity.

Stokes (1851) drag with the slip correction of Cunningham (1910).

References
----------
Stokes (1851); Cunningham (1910).
"""


def test_a_listed_source_passes() -> None:
    assert check_docstring(LISTED) == []


def test_a_named_source_needs_a_references_section() -> None:
    problems = check_docstring("Dry deposition after Zhang et al. (2001).")
    assert problems == ["names Zhang 2001 but has no References section"]


def test_every_named_source_must_be_listed() -> None:
    doc = LISTED.replace("Cunningham (1910).", "Cunningham (1910). See Slinn 1984.", 1)
    assert check_docstring(doc) == ["References section does not list Slinn 1984"]


def test_a_source_is_listed_by_the_same_name_and_year() -> None:
    doc = "Heffter (1965).\n\nReferences\n----------\nHeffter (1980); Turner (1965).\n"
    assert check_docstring(doc) == ["References section does not list Heffter 1965"]


def test_a_references_paragraph_is_not_the_numpy_form() -> None:
    doc = "Drop collection.\n\nReferences: Slinn (1984).\n"
    problems = check_docstring(doc)
    assert problems[0].startswith('"References:" paragraph')
    assert problems[1] == "names Slinn 1984 but has no References section"


def test_only_examples_may_follow_references() -> None:
    notes = "\n\nNotes\n-----\nNone.\n"
    examples = "\n\nExamples\n--------\n>>> 1\n1\n"
    assert check_docstring(LISTED + examples) == []
    assert check_docstring(LISTED + notes) == ['"Notes" section after References']


def test_dates_code_and_unnamed_years_are_not_sources() -> None:
    doc = (
        "Blast of November 28, 2026; data from Nov 2026 and since 2019.\n\n"
        "Run ``Zhang (2001)`` as code.\n"
    )
    assert list(citations(doc)) == [("Zhang", "2001")]  # code is removed by the check
    assert check_docstring(doc) == []


def test_name_forms() -> None:
    text = "Draxler's (1976) rule, Homann and Aluzzi\n2014, EPA (2026a), Zhang et al. 2001."
    assert list(citations(text)) == [
        ("Draxler", "1976"),
        ("Aluzzi", "2014"),
        ("EPA", "2026a"),
        ("Zhang", "2001"),
    ]


def test_check_source_reports_the_docstring_line() -> None:
    source = '"""Module."""\n\n\ndef f() -> None:\n    """After Slinn (1984)."""\n'
    assert check_source(source, "m.py") == [
        "m.py:5: names Slinn 1984 but has no References section"
    ]
