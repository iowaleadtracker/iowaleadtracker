"""Tests for tools/four_day_hysplit.py: HYSPLIT's numbers and the scores, offline."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import four_day_hysplit as fd  # noqa: E402


def test_resistance_mode_has_every_number() -> None:
    """HYSPLIT's resistance mode has all the numbers of the four cases."""
    res = fd.resistance()
    assert list(res) == list(fd.CASES)
    assert all(len(v) == len(fd.METRICS) for v in res.values())
    assert all(math.isfinite(x) and x > 0 for v in res.values() for x in v)


def test_hysplit_ran_every_regulatory_scheme() -> None:
    """HYSPLIT ran each regulatory scheme's speeds on each day, so every run has both scores."""
    same = fd.same_speeds()
    for case in fd.CASES:
        for dep in fd.REGULATORY_SCHEMES:
            assert len(same[case, dep]) == len(fd.METRICS), (case, dep)
            assert all(math.isfinite(x) and x > 0 for x in same[case, dep]), (case, dep)


def test_published_inputs_give_the_published_numbers() -> None:
    """The reruns of the published inputs score within 6% of the HYSPLIT table.

    This checks the scoring of ``run_backtest.sh``. The table is rounded. On the windy day,
    peak air in hour 5 is 1 ug/m3 in the table and 0.70 (Zhang) and 0.88 (Emerson) in the
    reruns, so that number stays out.
    """
    runs = json.loads(fd.HYSPLIT_RUNS.read_text(encoding="utf-8"))
    for (case, dep), table in fd.HYSPLIT.items():
        for metric, x, ref in zip(fd.METRICS, runs[f"{case}-{dep}"], table, strict=True):
            if (case, metric) not in fd.SKIP:
                assert x == pytest.approx(ref, rel=0.06), (case, dep, metric)


def test_spread_factor_counts_as_the_tables_show() -> None:
    """The factor is the geometric mean of max(r, 1/r), and 0.497 shows as 0.50x."""
    ones = [1.0] * len(fd.METRICS)
    runs = [
        ("overcast", [4.0, 0.25, *ones[2:]]),
        ("windy", [0.497, 2.006, 1.0, 1e-5, *ones[4:]]),  # hour 5 of the windy day stays out
    ]
    factor, near, n = fd.spread_factor(runs)
    assert n == 2 * len(fd.METRICS) - 1
    assert near == n - 3  # 4, 0.25 and 2.006 (2.01x) are not within 2x
    logs = 2 * math.log(4) + abs(math.log(0.497)) + math.log(2.006)
    assert factor == pytest.approx(math.exp(logs / n))


def test_every_run_scores_against_resistance_mode() -> None:
    """Every run scores against resistance mode, and against the same speeds if HYSPLIT ran them."""
    ours, res = [1.0] * len(fd.METRICS), [2.0] * len(fd.METRICS)
    alone = fd.score(ours, res)
    assert alone["resistance_ratio"] == [0.5] * len(fd.METRICS)
    assert "ratio" not in alone
    assert "hysplit" not in alone
    both = fd.score(ours, res, fd.HYSPLIT["sunny", "zhang"])
    assert both["hysplit"] == list(fd.HYSPLIT["sunny", "zhang"])
    assert both["ratio"][0] == pytest.approx(1 / 801)


def test_same_speeds_reads_the_regulatory_runs(tmp_path: Path) -> None:
    """Zhang's and Emerson's speeds come from the table, the others from the runs' file."""
    runs = {"sunny-isc3": [3.0] * len(fd.METRICS), "sunny-zhang": [5.0] * len(fd.METRICS)}
    path = tmp_path / "hysplit_scores.json"
    path.write_text(json.dumps(runs), encoding="utf-8")
    same = fd.same_speeds(path)
    assert same["sunny", "isc3"] == runs["sunny-isc3"]
    assert same["sunny", "zhang"] == fd.HYSPLIT["sunny", "zhang"]
    assert ("windy", "isc3") not in same
    assert ("sunny", "aermod") not in same


def test_summary_rows(capsys: pytest.CaptureFixture[str]) -> None:
    """The summary has a row for each scheme and HYSPLIT run that it can score."""
    res, same = fd.resistance(), fd.HYSPLIT
    scores = {
        f"{case}-{dep}-{spread}": fd.score(res[case], res[case], same.get((case, dep)))
        for case in fd.CASES
        for dep in ("zhang", "isc3")
        for spread in fd.SPREADS
    }
    fd.summary(scores)
    rows = [r for r in capsys.readouterr().out.splitlines() if r.startswith("| turbulence")]
    assert [r.split(" | ")[1:3] for r in rows] == [
        ["zhang", "same speeds"],
        ["zhang", "resistance mode"],
        ["isc3", "resistance mode"],
    ]
    assert rows[1].endswith("| 1.00 | 35 of 35 |")


def test_deposition_option() -> None:
    """``--deposition`` takes the model's schemes, separated by commas, each one once."""
    assert fd.schemes("isc3, calpuff,isc3") == ("isc3", "calpuff")
    for bad in ("zhang,hysplit", " , "):
        with pytest.raises(argparse.ArgumentTypeError):
            fd.schemes(bad)
