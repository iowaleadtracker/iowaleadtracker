"""Shared fixtures: keep tests offline, freeze the clock, run the model."""

from __future__ import annotations

import datetime as dt
import json
import math
import types
from typing import Any

import numpy as np
import pytest
from scipy.linalg import solve_banded

import puff_dispersal as puff
from dispersal import met, units

from . import SCENARIO

#: Modules that read the current time (to pick forecast or archive data, and to stamp
#: downloads and pages).
CLOCK_READERS = (puff, met, units)
SAVED_FORECASTS = SCENARIO / "met_cache" / "map_met_all.json"


def _forecast_pulled() -> dt.datetime:
    """Return the latest download stamp in the saved forecasts."""
    with SAVED_FORECASTS.open(encoding="utf-8") as f:
        stamps = json.load(f)["__fetched__"]
    return max(dt.datetime.fromisoformat(v) for v in stamps.values())


#: When the saved forecasts were downloaded, read from met_cache/map_met_all.json so a
#: forecast refresh needs no edit here.
FORECAST_PULLED = _forecast_pulled()


def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any download, and start from a fresh --met-cache state."""

    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("tests must not use the network")

    monkeypatch.setattr("urllib.request.urlopen", refuse)
    monkeypatch.setitem(met.MET_CACHE, "path", None)
    monkeypatch.setitem(met.MET_CACHE, "data", None)


def freeze_clock(monkeypatch: pytest.MonkeyPatch, at: dt.datetime = FORECAST_PULLED) -> dt.datetime:
    """Make the model believe it is the time the saved forecasts were pulled.

    The model compares the run with "now" to pick forecast or archive data. Without this,
    runs on the saved forecasts stop matching them a week later.
    """

    class FrozenDatetime(dt.datetime):
        @classmethod
        def now(cls, tz: dt.tzinfo | None = None) -> FrozenDatetime:
            t = at if tz is None else at.astimezone(tz)
            return cls.fromtimestamp(t.timestamp(), tz=t.tzinfo)

    fake = types.SimpleNamespace(
        datetime=FrozenDatetime,
        timezone=dt.timezone,
        timedelta=dt.timedelta,
        tzinfo=dt.tzinfo,
    )
    for module in CLOCK_READERS:
        monkeypatch.setattr(module, "dt", fake)
    return at


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test runs without network access."""
    block_network(monkeypatch)


@pytest.fixture
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> dt.datetime:
    """Return the frozen clock: the time the saved forecasts were pulled."""
    return freeze_clock(monkeypatch)


def run_puff(argv: list[str]) -> tuple[Any, dict[str, Any]]:
    """Parse options and run the whole model quietly; return (options, payload)."""
    a = puff.parse_args(argv)
    sink = types.SimpleNamespace(write=lambda _s: None, flush=lambda: None)
    return a, puff.simulate(a, log=sink)  # type: ignore[arg-type]


#: A small, fast, network-free run: 5 m/s wind from the west, neutral, 800 m mixing height.
STEADY = [
    *("--lat", "40"),
    *("--lon", "-100"),
    *("--time", "2024-06-01T12:00Z"),
    *("--wind", "5@270"),
    *("--wind-grid", "1"),
    *("--hours", "3"),
    *("--dt", "60"),
    *("--grid", "120"),
]


def column_under_a_falling_lid(
    z: float, steps: list[tuple[float, float]], dz: float = 1.0
) -> list[tuple[float, float]]:
    """Work out a puff's profile directly on a grid, to check the model's cuts against.

    ``steps`` gives the lid and sigma_z at each step. At the first step, the profile is a
    Gaussian at ``z``, reflected at the ground, with whatever is above the lid cut off. At
    each later step, it spreads by that step's growth in sigma_z squared between the ground
    and the last lid, which both reflect. The spread solves the heat equation with
    Crank-Nicolson on cells ``dz`` deep, at most 2 dz^2 of it at a time. Then the function
    cuts off whatever is above the new lid.

    The function returns, after each step, the share cut off so far and the density at the
    ground (1/m). On 1 m cells, these values agree with the same values on cells half as
    deep:

    - the share within 1e-4 of the puff;
    - the density within 0.4%, once it is over 1e-6 of the well-mixed one.

    Further out in the tail, the density is off by up to 20%.
    """
    lid, sz = steps[0]
    top = max(lid for lid, _ in steps)
    y = np.arange(0.0, top, dz) + 0.5 * dz
    p = np.exp(-0.5 * ((y - z) / sz) ** 2) + np.exp(-0.5 * ((y + z) / sz) ** 2)
    p /= p.sum() * dz
    held = float(p[y >= lid].sum() * dz)
    p[y >= lid] = 0.0
    out = [(held, float(p[0]))]
    for new_lid, new_sz in steps[1:]:
        k_dt = 0.5 * max(new_sz**2 - sz**2, 0.0)  # diffusivity times time: sigma^2 / 2
        n = int(np.searchsorted(y, lid))  # the cells under the last lid
        sub = max(1, math.ceil(k_dt / (2 * dz * dz)))
        r = 0.5 * (k_dt / sub) / (dz * dz)
        bands = np.zeros((3, n))
        bands[0, 1:], bands[1, :], bands[2, :-1] = -r, 1 + 2 * r, -r
        bands[1, 0] = bands[1, -1] = 1 + r  # no flux through the ground or the lid
        q = p[:n]
        for _ in range(sub):
            rhs = (1 - 2 * r) * q
            rhs[1:] += r * q[:-1]
            rhs[:-1] += r * q[1:]
            rhs[0] += r * q[0]
            rhs[-1] += r * q[-1]
            q = solve_banded((1, 1), bands, rhs)
        p[:n] = q
        if new_lid < lid:
            held += float(p[y >= new_lid].sum() * dz)
            p[y >= new_lid] = 0.0
        lid, sz = new_lid, new_sz
        out.append((held, float(p[0])))
    return out
