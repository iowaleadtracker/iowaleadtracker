"""The two optional vertical treatments: CALPUFF's split and HYSPLIT's particles.

``--transport-height depth`` moves a puff with the wind averaged over the depth that its
mass fills. ``--puff-split calpuff`` cuts the lead that a collapsed lid leaves aloft into
puffs of their own, as CALPUFF does (Scire et al. 2000, sec. 2.2.4).
``--vertical particles`` carries each puff up and down as HYSPLIT's particles (Draxler
and Hess 1997, sec. 4.5). Neither is on by default. With the wind the same at every
height, neither the depth wind nor the split may change a map.

References
----------
Scire, Strimaitis and Yamartino (2000), sec. 2.2.4; Draxler and Hess (1997), Eqs. 55,
57, 61 to 73; Legg and Raupach (1982), as given by Draxler and Hess (1997): the drift term
keeps particles from gathering where the turbulence is weak.
"""

from __future__ import annotations

import datetime as dt
import math
from typing import Any

import numpy as np
import pytest

from dispersal import met as dispersal_met
from dispersal import model
from dispersal.grid import cell_weights
from dispersal.hybrid import (
    PROFILE_ETA,
    SIGMA_W_MIN,
    merge_records,
    move_vertically,
    sigma_w_nodes,
    sigma_w_profile,
)
from dispersal.met import MetField, WindColumn, transport_wind

from .conftest import STEADY, run_puff


def _random_met(n_lev: int, seed: int) -> MetField:
    """Weather on a 2 x 2 grid with random winds, mixing heights and pressure levels."""
    rng = np.random.default_rng(seed)
    shape = (3, 2, 2)
    f: dict[str, Any] = {k: rng.normal(0, 5, shape) for k in ("u", "v", "u_up", "v_up")}
    f["stab"] = rng.integers(0, 6, shape).astype(float)
    f["blh"] = rng.uniform(50, 2500, shape)
    heights = np.sort(rng.uniform(60, 3500, (n_lev, *shape)), axis=0)
    if n_lev >= 3:
        heights[1] = heights[0] - 5  # a level below the one under it, as weather can have
    for k in range(n_lev):
        f[f"zl{k}"] = heights[k]
        f[f"ul{k}"] = rng.normal(0, 10, shape)
        f[f"vl{k}"] = rng.normal(0, 10, shape)
    t0 = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    return MetField(t0, np.array([41.0, 42.0]), np.array([-92.0, -91.0]), f, 120.0, n_lev)


@pytest.mark.parametrize("n_lev", [0, 1, 4])
def test_the_layer_wind_is_the_profile_averaged_exactly(n_lev: int) -> None:
    """WindColumn gives transport_wind's wind, and averages it exactly over a layer."""
    met = _random_met(n_lev, seed=n_lev)
    rng = np.random.default_rng(10 + n_lev)
    n = 40
    th, lat, lon = rng.uniform(0, 2, n), rng.uniform(41, 42, n), rng.uniform(-92, -91, n)
    cls = met.sample("stab", th, lat, lon, nearest=True).astype(int)
    blh = met.sample("blh", th, lat, lon)
    col = WindColumn.sample(met, th, lat, lon, cls, blh)
    rows = np.arange(n)
    z = rng.uniform(0, 4000, n)
    assert np.array_equal(col.at(z, rows)[0], transport_wind(met, th, lat, lon, z, cls, blh)[0])
    lo = rng.uniform(0, 3000, n)
    hi = lo + rng.uniform(0, 1500, n)
    um, vm = col.mean(lo, hi, rows)
    s = np.linspace(0.0, 1.0, 40001)
    for i in range(n):
        zz = lo[i] + (hi[i] - lo[i]) * s
        one = np.full(len(s), 1.0)
        ui, vi = transport_wind(
            met, th[i] * one, lat[i] * one, lon[i] * one, zz, cls[i] * one.astype(int), blh[i] * one
        )
        assert um[i] == pytest.approx(np.trapezoid(ui, s), abs=1e-6)
        assert vm[i] == pytest.approx(np.trapezoid(vi, s), abs=1e-6)
    # a layer under a millimeter deep gets the wind at its bottom
    assert col.mean(z, z, rows)[0] == pytest.approx(col.at(z, rows)[0], abs=0)


def _one_wind(field: MetField) -> MetField:
    """``field`` with the same wind at every height: the level aloft and one high level."""
    f = dict(field.f)
    f["u_up"], f["v_up"] = f["u"].copy(), f["v"].copy()
    f["zl0"] = np.full_like(f["u"], 6000.0)
    f["ul0"], f["vl0"] = f["u"].copy(), f["v"].copy()
    return MetField(field.t0, field.lat_nodes, field.lon_nodes, f, field.z_up, 1, ["flat"])


def _evening(*, shear: bool) -> Any:
    """Return weather for STEADY with a lid that collapses in the evening.

    The weather has two unstable hours under an 800 m lid, which mixes the puffs through
    it. Then the lid collapses to 150 m for two stable hours, and then rises to 900 m.
    """
    steady = dispersal_met._constant_wind_met

    def evening(*args: Any) -> MetField:
        field = steady(*args)
        field.f["blh"][:] = 800.0
        field.f["blh"][2:] = 150.0
        field.f["blh"][4:] = 900.0
        field.f["stab"][:2] = 1
        field.f["stab"][2:4] = 5
        return field if shear else _one_wind(field)

    return evening


def _fields(argv: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    _, out = run_puff(argv)
    return out["_arrays"], out["hours"]


EVENING = [
    *STEADY,
    *("--hours", "7"),
    *("--release-height", "300", "--release-duration", "0.5"),
    *("--particle-diameter", "1um:0.5,30um:0.5", "--rain", "0.3"),
]


@pytest.mark.slow
@pytest.mark.parametrize("returns", ["height", "mixed", "held"])
def test_without_shear_the_depth_wind_and_the_split_change_nothing(
    monkeypatch: pytest.MonkeyPatch, returns: str
) -> None:
    """With one wind at every height, every option moves the lead the same way.

    The match is exact, except for the split where held lead settles back in (``height``,
    ``mixed``). There, lead that the falling lid cuts off can share a 20 m bin with lead
    held before. A bin spreads its mass evenly between its bounds. But once the split puts
    the two in different puffs, they stay apart. So some lead comes back a step or two
    sooner (up to 1e-5 of the highest value here).
    """
    monkeypatch.setattr(dispersal_met, "_constant_wind_met", _evening(shear=False))
    made: list[int] = []
    real = model._split_puffs

    def counted(*args: Any) -> Any:
        parents, shares = real(*args)
        made.append(len(parents))
        return parents, shares

    monkeypatch.setattr(model, "_split_puffs", counted)
    argv = [*EVENING, "--residual-return", returns]
    base, _ = _fields(argv)
    depth, _ = _fields([*argv, "--transport-height", "depth"])
    split, hours = _fields([*argv, "--puff-split", "calpuff"])
    assert sum(made) > 0  # the split happened
    binned = 1e-12 if returns == "held" else 1e-4  # for RES_DZ 20 m (30 m bins give 1.4e-4)
    for name in ("conc", "peak", "dep", "m60"):
        top = np.abs(base[name]).max()
        assert np.abs(depth[name] - base[name]).max() <= 1e-12 * top
        assert np.abs(split[name] - base[name]).max() <= binned * top
    for hour in hours:
        total = hour["airborne"] + hour["dry"] + hour["wet"]
        assert total == pytest.approx(hour["released"], rel=1e-12)


@pytest.mark.slow
def test_with_shear_the_pieces_go_their_own_ways(monkeypatch: pytest.MonkeyPatch) -> None:
    """When the wind grows with height, the pieces held aloft run ahead."""
    monkeypatch.setattr(dispersal_met, "_constant_wind_met", _evening(shear=True))
    _, whole = _fields([*EVENING, "--transport-height", "depth"])
    _, hours = _fields([*EVENING, "--puff-split", "calpuff"])
    # the lead's center runs ahead of the whole puffs' (east, with the wind from the west)
    assert hours[3]["centroid"][1] > whole[3]["centroid"][1] + 1e-3
    for hour in hours:
        total = hour["airborne"] + hour["dry"] + hour["wet"]
        assert total == pytest.approx(hour["released"], rel=1e-12)
    # the pieces aloft are puffs of their own, listed with the rest
    assert len(hours[3]["puffs"]) > len(hours[1]["puffs"])


@pytest.mark.slow
def test_a_steady_lid_never_splits_a_puff(monkeypatch: pytest.MonkeyPatch) -> None:
    """CALPUFF splits only once the lid falls below a quarter of its highest."""
    made: list[int] = []
    real = model._split_puffs

    def counted(*args: Any) -> Any:
        parents, shares = real(*args)
        made.append(len(parents))
        return parents, shares

    monkeypatch.setattr(model, "_split_puffs", counted)
    _fields([*EVENING, "--puff-split", "calpuff"])
    assert made
    assert sum(made) == 0


def _mixed_puff(held: tuple[tuple[float, float], ...]) -> model.PuffState:
    """One puff mixed through the layer, 1 kg under the lid, ``held`` (bottom, kg) aloft."""
    st = model.PuffState.initial(
        {k: np.array([v]) for k, v in (("t", 0.0), ("z", 50.0), ("sy", 10.0), ("sz", 20.0))}
    )
    st.released[:] = True
    st.m[:], st.mmix[:] = 1.0, 1.0
    for lo, mass in held:
        b = int(lo // model.RES_DZ)
        st.rm[0, b], st.rlo[0, b], st.rhi[0, b] = mass, lo, lo + model.RES_DZ
    st.mres[:] = st.rm.sum(axis=1)
    return st


def _even_column(lid: float, top: float) -> model.PuffState:
    """Return a puff mixed evenly up to ``top`` whose lid fell to ``lid``, 1 kg under it."""
    return _mixed_puff(
        tuple((lo, model.RES_DZ / lid) for lo in np.arange(lid, top - 1e-9, model.RES_DZ))
    )


def test_the_split_needs_its_conditions() -> None:
    """A puff splits only under CALPUFF's conditions, into pieces cut at H/2 and H/4.

    These conditions must all hold:

    - The puff is mixed through the layer, with mass under the lid.
    - Its flag is on.
    - At its last step, the lid is more than ZISPLIT and less than ROLDMAX of the top of
      its column, H. In the guide, the mixing height "exceeds" ZISPLIT, and the ratio is
      "less than" ROLDMAX.

    The pieces hold its bins.

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), sec. 2.2.4 and Input Group 12.
    """
    st = _even_column(160.0, 800.0)  # H = 800 m, 4 kg aloft
    idx = np.array([0])
    held = float(st.mres[0])
    st.plid[:] = 160.0
    assert model._column_top(st, idx)[0] == pytest.approx(800.0, rel=1e-12)
    # the lid isn't low enough yet, or too low; the flag is off; the puff is Gaussian
    for lid in (250.0, 90.0):
        st.plid[:] = lid
        assert len(model._split_puffs(st, idx)[0]) == 0
    st.plid[:] = 160.0
    st.split_on[:] = False
    assert len(model._split_puffs(st, idx)[0]) == 0
    st.split_on[:] = True
    st.mmix[:] = 0.5
    assert len(model._split_puffs(st, idx)[0]) == 0
    st.mmix[:] = 1.0
    parents, shares = model._split_puffs(st, idx)
    assert parents.tolist() == [0, 0]
    # top piece (above H/2 = 400 m), then the middle one (200 to 400 m); 160-200 m stays
    assert st.mres.tolist() == [0.25, 2.5, 1.25]
    assert shares == pytest.approx([2.5 / (1 + held), 1.25 / (1 + held)])
    assert st.m.tolist() == [1.0, 0.0, 0.0]
    assert not st.split_on.any()
    assert st.mres.sum() == held


def test_the_split_cuts_the_column_the_puff_fills() -> None:
    """H is the top of the column the puff fills, as CALPUFF's ZIMAX.

    It is the top of a top-hat with the column's mass, mean height and highest density:

    - for lead mixed evenly, the top of the layer;
    - for a Gaussian cut by the lid, its center plus (pi/2)^(1/2) sigma_z, not the top of
      its far tail.

    ZISPLIT and ROLDMAX hold near their limits. Settled lead counts where it is now.

    References
    ----------
    Exponent (2015), CALPUFF 5.8.5, subroutine VMASS.
    """
    # a Gaussian at 300 m, sigma_z 80 m, cut by a lid that fell to 160 m: its tail is held
    # up to 1 km, but H is about 400 m, so 160 / 400 is over ROLDMAX and it doesn't split
    lo = np.arange(160.0, 1000.0, model.RES_DZ)
    share = np.diff([0.5 * math.erfc(-(z - 300.0) / (80.0 * math.sqrt(2))) for z in [*lo, 1000.0]])
    st = _mixed_puff(tuple(zip(lo.tolist(), share.tolist(), strict=True)))
    st.m[:] = st.mmix[:] = 0.5 * math.erfc(140.0 / (80.0 * math.sqrt(2)))
    st.mres[:] = st.rm.sum(axis=1)
    st.plid[:] = 160.0
    idx = np.array([0])
    assert model._column_top(st, idx)[0] == pytest.approx(
        300.0 + math.sqrt(math.pi / 2) * 80.0, rel=0.03
    )
    assert len(model._split_puffs(st, idx)[0]) == 0
    # lead mixed evenly up to 420 m under a lid at ZISPLIT (100 m): no split, because the
    # lid must be more than ZISPLIT
    st = _even_column(100.0, 420.0)
    st.plid[:] = 100.0
    assert model._column_top(st, idx)[0] == pytest.approx(420.0, rel=1e-12)
    assert len(model._split_puffs(st, idx)[0]) == 0
    # a millimeter higher, 100 / 420 is under ROLDMAX; cut just above 210 and 105 m, all of
    # it aloft goes (the bin from 200 to 220 m to the middle piece)
    st.plid[:] = 100.001
    parents, _ = model._split_puffs(st, idx)
    assert parents.tolist() == [0, 0]
    assert st.mres == pytest.approx([0.0, 2.0, 1.2])
    # the same column settled 30 m: its top is about 397 m, so the lid is over a quarter
    st = _even_column(100.0, 420.0)
    st.plid[:], st.rset[:] = 100.001, 30.0
    assert len(model._split_puffs(st, idx)[0]) == 0


@pytest.mark.parametrize(
    ("start", "lon", "hours", "expect"),
    [
        ("2026-11-19T18:00-06:00", -91.27, 0.0, 18),  # Iowa: UTC - 6
        ("2026-11-19T18:00-06:00", -91.27, 23.5, 17),
        ("2024-06-01T08:00-06:00", -104.99, 0.0, 7),  # Denver in summer: MST, UTC - 7
        ("2024-06-01T08:00-06:00", -104.99, 13.0, 20),
    ],
)
def test_the_split_hour_is_local_standard_time(
    start: str, lon: float, hours: float, expect: int
) -> None:
    """IRESPLIT's hour is local standard time at the release, with no daylight saving."""
    when = dt.datetime.fromisoformat(start)
    assert model.local_standard_hour(when, hours * 3600.0, lon) == expect


# --- HYSPLIT's particles ---


def _column(kind: str, n: int) -> tuple[np.ndarray, ...]:
    """u*, L, w*, z_i for ``n`` particles in an unstable or a stable boundary layer."""
    if kind == "unstable":
        u_star, obukhov, w_star = 0.35, -30.0, 2.0
    else:
        u_star, obukhov, w_star = 0.25, 80.0, 0.0
    one = np.ones(n)
    return u_star * one, obukhov * one, w_star * one, 1000.0 * one


@pytest.mark.parametrize("kind", ["unstable", "stable"])
def test_sigma_w_follows_kantha_and_clayson(kind: str) -> None:
    """The nodes hold HYSPLIT's variances (Eqs. 61, 64, 71, 73), at least the minimum."""
    u_star, obukhov, w_star, zi = _column(kind, 1)
    sw_min = np.array([SIGMA_W_MIN[3]])
    nodes = sigma_w_nodes(u_star, obukhov, w_star, zi, sw_min)[0]
    eta = PROFILE_ETA
    if kind == "unstable":
        surface = 1.74 * 0.35**2 * (1 + 3 * eta * 1000 / 30) ** (2 / 3)
        mixed = 4.0 * eta ** (2 / 3) * (1 - eta) ** (2 / 3) * (1 + 0.5 * 0.2 ** (2 / 3))
        want = np.sqrt(np.where(eta <= 0.1, surface, mixed))
    else:
        want = np.sqrt(3.0 * 0.25**2 * np.where(eta <= 0.1, 1.0, (1 - eta) ** 1.5))
    assert nodes == pytest.approx(np.maximum(want, sw_min[0]), rel=1e-12)
    # linear between the nodes, the minimum above the lid
    sw, grad, spacing = sigma_w_profile(
        np.array([150.0, 1200.0]), zi[:1].repeat(2), np.stack([nodes, nodes]), np.repeat(sw_min, 2)
    )
    assert sw[0] == pytest.approx(0.5 * (nodes[3] + nodes[4]))
    assert grad[0] == pytest.approx((nodes[4] - nodes[3]) / 100.0)
    assert spacing.tolist() == [100.0, 100.0]
    assert (sw[1], grad[1]) == (sw_min[0], 0.0)


@pytest.mark.slow
@pytest.mark.parametrize("kind", ["unstable", "stable"])
def test_particles_stay_well_mixed(kind: str) -> None:
    """Particles spread evenly through the boundary layer stay evenly spread.

    That holds however the turbulence varies with height (the well-mixed condition).
    Without Eq. 57's drift term, they gather where it is weak (Legg and Raupach 1982, as
    given by Draxler and Hess 1997).

    References
    ----------
    Draxler and Hess (1997), Eq. 57; Legg and Raupach (1982), as given by Draxler and Hess
    (1997).
    """
    n = 20000
    rng = np.random.default_rng(7)
    u_star, obukhov, w_star, zi = _column(kind, n)
    sw_min = np.full(n, SIGMA_W_MIN[3])
    nodes = sigma_w_nodes(u_star, obukhov, w_star, zi, sw_min)
    tl = np.full(n, 200.0 if kind == "unstable" else 5.0)
    z = rng.uniform(0.0, 1000.0, n)
    wn = rng.standard_normal(n)
    wp = wn * sigma_w_profile(z, zi, nodes, sw_min)[0]
    for _ in range(40):
        move_vertically(z, wn, wp, (zi, nodes, sw_min, tl, np.zeros(n)), 60.0, rng)
    assert np.min(z) >= 0.0
    assert np.max(z) <= 1000.0
    counts = np.histogram(z, bins=20, range=(0.0, 1000.0))[0]
    expected = n / 20
    # each bin within 5 standard errors of an even spread (about 0.16 of it at 20000)
    assert np.abs(counts - expected).max() < 5 * math.sqrt(expected)


@pytest.mark.slow
def test_particles_stay_well_mixed_near_the_ground() -> None:
    """In a convective layer, the bottom 10, 50 and 100 m don't gather particles.

    With 150,000 particles, the layers hold no more than 3 standard errors over their even
    share. A step longer than Eq. 55's, where sigma_w changes fast near the ground,
    gathered 5 to 11% too many there (4 to 7 standard errors). Eq. 55's steps leave them
    about 2% short (2 to 3 standard errors over 8 seeds), so a shortfall may reach 5.

    References
    ----------
    Draxler and Hess (1997), Eqs. 55 and 57.
    """
    n = 150000
    rng = np.random.default_rng(11)
    one = np.ones(n)
    zi = 1000.0 * one
    sw_min = np.full(n, SIGMA_W_MIN[0])
    nodes = sigma_w_nodes(0.3 * one, -37.5 * one, 2.5 * one, zi, sw_min)
    z = rng.uniform(0.0, 1000.0, n)
    wn = rng.standard_normal(n)
    wp = wn * sigma_w_profile(z, zi, nodes, sw_min)[0]
    for _ in range(30):
        move_vertically(z, wn, wp, (zi, nodes, sw_min, 200.0 * one, np.zeros(n)), 60.0, rng)
    for layer in (10.0, 50.0, 100.0):
        even = layer / 1000.0
        off = (np.mean(z < layer) - even) / math.sqrt(even * (1 - even) / n)
        assert -5.0 < off < 3.0


@pytest.mark.slow
def test_coarse_particles_settle_to_the_same_layer_at_any_model_step() -> None:
    """Coarse lead that settles onto the ground gathers in the same layer at any model step.

    With no deposition, it gathers in a layer K / v_s deep, K = sigma_w^2 T_L, whatever
    the model's step. With only one settling move per step, the layer gets thinner
    (Draxler and Hess 1997, Eqs. 53 and 57).

    References
    ----------
    Draxler and Hess (1997), Eqs. 53 and 57.
    """
    n = 20000
    u_star, obukhov, w_star, zi = _column("stable", n)
    sw_min = np.full(n, SIGMA_W_MIN[3])
    nodes = sigma_w_nodes(u_star, obukhov, w_star, zi, sw_min)
    vs = np.full(n, 0.3)
    tl = np.full(n, 5.0)
    k = (math.sqrt(3.0) * u_star[0]) ** 2 * 5.0  # m2/s in the surface layer
    expect = 1.0 - math.exp(-10.0 * 0.3 / k)  # share in the bottom 10 m
    shares = []
    for step in (60.0, 600.0):
        rng = np.random.default_rng(5)
        z = rng.uniform(0.0, 50.0, n)
        wn = rng.standard_normal(n)
        wp = wn * sigma_w_profile(z, zi, nodes, sw_min)[0]
        for _ in range(round(1800.0 / step)):
            move_vertically(z, wn, wp, (zi, nodes, sw_min, tl, vs), step, rng)
        shares.append(float(np.mean(z < 10.0)))
    assert shares[0] == pytest.approx(expect, abs=0.02)
    assert shares[1] == pytest.approx(shares[0], abs=0.02)


@pytest.mark.slow
def test_particles_keep_the_budget_and_track_the_puffs() -> None:
    """With particles the mass budget closes, and deposition is near the puff model's.

    In steady weather the lead deposited is within a fifth of the puff model's.
    """
    argv = [
        *STEADY,
        "--release-height",
        "50",
        "--release-duration",
        "0",
        "--particle-diameter",
        "1um:0.5,30um:0.5",
        "--rain",
        "0.2",
    ]
    _, puffs = run_puff(argv)
    _, parts = run_puff([*argv, "--vertical", "particles", "--particles-per-puff", "400"])
    for hour in parts["hours"]:
        total = hour["airborne"] + hour["dry"] + hour["wet"]
        assert total == pytest.approx(hour["released"], rel=1e-12)
    fell = parts["hours"][-1]["dry"] + parts["hours"][-1]["wet"]
    fell_puffs = puffs["hours"][-1]["dry"] + puffs["hours"][-1]["wet"]
    assert fell == pytest.approx(fell_puffs, rel=0.2)


def test_merged_particles_keep_their_amounts_center_and_spread() -> None:
    """Particles of a puff laid down as one keep their air, center and second moment.

    merge_records merges those that give air apart from those that only lose mass, and
    weights each by what it gives. So the map of either kind is within about 1% of the map
    they make one by one, even where the two kinds share a cell.
    """
    rng = np.random.default_rng(3)
    n = 400
    owner = rng.integers(0, 5, n)
    x, y = rng.normal(0.0, 60.0, n), rng.normal(0.0, 60.0, n)
    # a dense cell where both kinds lie, the ones that give air on one side
    x[:40], y[:40] = rng.uniform(0.0, 10.0, 40), rng.uniform(0.0, 10.0, 40)
    owner[:40] = 0
    sy = rng.uniform(40.0, 60.0, n)
    mass = rng.uniform(0.5, 1.5, n)
    gives_air = rng.random(n) < 0.7
    gives_air[:40] = x[:40] < 3.0
    air = mass * gives_air
    lost = 0.01 * mass * np.where(gives_air, 1.0, rng.uniform(0.0, 3.0, n))
    own, xm, ym, sm, air_m, lost_m = merge_records(owner, x, y, sy, air, lost)
    assert len(own) < n
    for q, qm in ((air, air_m), (lost, lost_m)):
        assert qm.sum() == pytest.approx(q.sum(), rel=1e-12)
    for p in range(5):
        a, b = (owner == p) & gives_air, (own == p) & (air_m > 0)
        assert air_m[b].sum() == pytest.approx(air[a].sum(), rel=1e-12)
        for q, qm in ((x, xm), (y, ym)):
            assert np.dot(air_m[b], qm[b]) == pytest.approx(np.dot(air[a], q[a]), rel=1e-9)
        second = np.dot(air[a], 2 * sy[a] ** 2 + x[a] ** 2 + y[a] ** 2)
        second_m = np.dot(air_m[b], 2 * sm[b] ** 2 + xm[b] ** 2 + ym[b] ** 2)
        assert second_m == pytest.approx(second, rel=1e-9)
    edges = np.linspace(-500.0, 500.0, 401)

    def field(xs: np.ndarray, ys: np.ndarray, s: np.ndarray, w: np.ndarray) -> np.ndarray:
        gx, gy = cell_weights(edges, xs, s), cell_weights(edges, ys, s)
        out: np.ndarray = (gy * w[:, None]).T @ gx
        return out

    for q, qm in ((air, air_m), (lost, lost_m)):
        one_by_one = field(x, y, sy, q)
        merged = field(xm, ym, sm, qm)
        assert np.abs(merged - one_by_one).max() < 0.01 * one_by_one.max()
    same = merge_records(owner, x, y, sy, air, lost, share=0.0)
    assert len(same[0]) == n


@pytest.mark.parametrize(
    "extra",
    [
        ["--vertical", "particles", "--puff-split", "calpuff"],
        ["--vertical", "particles", "--transport-height", "lid"],
        ["--vertical", "particles", "--particles-per-puff", "0"],
        ["--vertical", "particles", "--particle-layer", "100"],
        ["--particles-per-puff", "200"],
        ["--particle-seed", "3"],
        ["--puff-split", "calpuff", "--transport-height", "lid"],
        ["--puff-split", "calpuff", "--transport-height", "center"],
        ["--puff-split", "calpuff", "--no-residual-layer"],
        ["--transport-height", "depth", "--no-residual-layer"],
    ],
)
def test_options_that_do_not_go_together_are_refused(extra: list[str]) -> None:
    with pytest.raises(SystemExit):
        run_puff([*STEADY, *extra])
