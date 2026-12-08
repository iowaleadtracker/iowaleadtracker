"""Dispersion: Briggs sigma curves, puff growth, ground reflection and stability classes.

Briggs (1973) rural curves, his App. D (p. 38) half-widths over 1.25 (p. 50), as
dispersion.py explains; the Pasquill (1961) stability table as given by Turner (1970);
the tilted puff's settling and deposition against the exact solution of Ermak (1977), as
given by Lushi and Stockie (2010).

References
----------
Pasquill (1961); Turner (1970); Briggs (1973), App. D, p. 38, and p. 50; Ermak (1977),
as given by Lushi and Stockie (2010).
"""

from __future__ import annotations

import itertools
import math
from typing import TYPE_CHECKING

import numpy as np
import pytest
from scipy import integrate

from dispersal.constants import CLASSES
from dispersal.dispersion import (
    DAY_TABLE,
    NIGHT_TABLE,
    SY_C,
    SY_E,
    SY_K,
    SZ_C,
    SZ_E,
    SZ_K,
    WELL_MIXED_SIGMA_Z,
    briggs,
    erf,
    ground_factor,
    ground_factor_below_lid,
    grow_sigma,
    stability_class,
)

if TYPE_CHECKING:
    from dispersal.types import FloatArray

# Briggs (1973), open-country (rural) conditions, x in metres:
#   sigma_y = a x (1 + 0.0001 x)^-1/2 for every class
#   sigma_z: A 0.20x, B 0.12x, C 0.08x(1+0.0002x)^-1/2, D 0.06x(1+0.0015x)^-1/2,
#            E 0.03x(1+0.0003x)^-1, F 0.016x(1+0.0003x)^-1
BRIGGS_SIGMA_Y = {"A": 0.22, "B": 0.16, "C": 0.11, "D": 0.08, "E": 0.06, "F": 0.04}
BRIGGS_SIGMA_Z = {
    "A": (0.20, 0.0, 0.0),
    "B": (0.12, 0.0, 0.0),
    "C": (0.08, 2e-4, -0.5),
    "D": (0.06, 1.5e-3, -0.5),
    "E": (0.03, 3e-4, -1.0),
    "F": (0.016, 3e-4, -1.0),
}


@pytest.mark.parametrize("k", range(6))
def test_briggs_coefficients_as_published(k: int) -> None:
    cls = CLASSES[k]
    assert (SY_C[k], SY_K[k], SY_E[k]) == (BRIGGS_SIGMA_Y[cls], 1e-4, -0.5)
    assert (SZ_C[k], SZ_K[k], SZ_E[k]) == BRIGGS_SIGMA_Z[cls]


def test_briggs_neutral_one_kilometre() -> None:
    """Class D at 1 km: sigma_y = 80/sqrt(1.1) m, sigma_z = 60/sqrt(2.5) m."""
    d = 3
    assert briggs(SY_C[d], SY_K[d], SY_E[d], 1000.0) == pytest.approx(80 / math.sqrt(1.1))
    assert briggs(SZ_C[d], SZ_K[d], SZ_E[d], 1000.0) == pytest.approx(60 / math.sqrt(2.5))


def test_unstable_spreads_faster_than_stable() -> None:
    x = 5000.0
    sy = [briggs(SY_C[k], SY_K[k], SY_E[k], x) for k in range(6)]
    sz = [briggs(SZ_C[k], SZ_K[k], SZ_E[k], x) for k in range(6)]
    assert sy == sorted(sy, reverse=True)
    assert sz == sorted(sz, reverse=True)


@pytest.mark.parametrize("k", range(6))
def test_virtual_distance_growth_follows_the_curve(k: int) -> None:
    """Growing a puff from sigma(x1) by ds gives sigma(x1 + ds) in a steady class."""
    cls = np.array([k])
    for c, kk, e, sig_name in (
        (SY_C, SY_K, SY_E, "y"),
        (SZ_C, SZ_K, SZ_E, "z"),
    ):
        start = briggs(c[k], kk[k], e[k], np.array([1000.0]))
        grown = grow_sigma(start, cls, np.array([500.0]), c, kk, e)
        assert grown[0] == pytest.approx(briggs(c[k], kk[k], e[k], 1500.0), rel=1e-9), sig_name


def test_sigma_never_shrinks_when_air_stabilizes() -> None:
    """A wide unstable puff entering class F keeps its size."""
    wide = np.array([400.0])
    grown = grow_sigma(wide, np.array([5]), np.array([10.0]), SZ_C, SZ_K, SZ_E)
    assert grown[0] >= wide[0]


def test_erf_is_accurate_to_double_precision() -> None:
    """The model's erf (scipy's) matches the C library's to double precision.

    The approximation it replaced, Abramowitz and Stegun's 7.1.26, was off by up to 1.5e-7,
    and had no correct digits at all for arguments near zero.
    """
    x = np.concatenate([np.linspace(-6.0, 6.0, 2401), np.geomspace(1e-12, 1e-3, 50)])
    exact = np.array([math.erf(v) for v in x])
    assert np.abs(erf(x) - exact).max() < 1e-15
    small = (x > 0) & (x < 1e-3)
    assert np.abs(erf(x[small]) / exact[small] - 1).max() < 1e-15
    assert np.array_equal(erf(-x), -erf(x))


def test_ground_factor_no_lid() -> None:
    """At the ground, a reflected Gaussian is doubled: 2 exp(-h^2/2s^2) / (sqrt(2 pi) s)."""
    h, sz = np.array([0.0, 50.0]), np.array([30.0, 30.0])
    g = ground_factor(h, sz, np.full(2, np.inf))
    expected = 2 * np.exp(-0.5 * (h / sz) ** 2) / (math.sqrt(2 * math.pi) * sz)
    assert g == pytest.approx(expected, rel=1e-12)


def test_ground_factor_well_mixed_limit() -> None:
    """Once sigma_z > 1.6 lid, the puff is uniform through the layer: 1 / lid."""
    lid = np.array([800.0])
    g = ground_factor(np.array([100.0]), np.array([1.7 * 800.0]), lid)
    assert g[0] == pytest.approx(1 / 800.0, rel=1e-12)


def test_ground_factor_has_no_jump_at_the_well_mixed_switch() -> None:
    """Just below the switch, the image sum is within 7e-6 of 1 / lid at every height.

    With two image pairs each side, as before December 2026, it was up to 0.4% off.
    """
    lid = 800.0
    h = np.linspace(0.0, lid, 81)
    sz = np.full(h.shape, WELL_MIXED_SIGMA_Z * lid * (1 - 1e-9))
    just_below = ground_factor(h, sz, np.full(h.shape, lid))
    assert np.abs(just_below * lid - 1).max() < 7e-6


def test_ground_factor_matches_the_cosine_series() -> None:
    """The image sum is the reflecting-walls solution to double precision, up to the switch.

    Between a reflecting ground and lid, the same solution can be written as a cosine
    series, (1 + 2 sum_k exp(-(k pi sz / lid)^2 / 2) cos(k pi h / lid)) / lid at the
    ground, which converges quickly where the image sum converges slowly.
    """
    lid = 800.0
    h, sz = (
        a.ravel() for a in np.meshgrid(np.linspace(0, lid, 81), np.linspace(0.3, 1.6, 53) * lid)
    )
    k = np.arange(1, 101)[:, None]
    cosine = 1 + 2 * np.sum(
        np.exp(-0.5 * (k * np.pi * sz / lid) ** 2) * np.cos(k * np.pi * h / lid), 0
    )
    assert np.abs(ground_factor(h, sz, np.full(h.shape, lid)) * lid / cosine - 1).max() < 1e-13


def test_the_part_below_a_fallen_lid_keeps_the_air_at_the_ground() -> None:
    """Cutting off the part of a puff above a lid under its centre leaves its air at the ground.

    What stays is the lower part of the ground-reflected Gaussian; its share, checked here
    by numerical integration, times its ground factor is the whole puff's ground factor.
    """
    lid = 300.0
    for z, sz in itertools.product((310.0, 350.0, 450.0, 600.0), (25.0, 100.0, 250.0)):

        def density(h: float, z: float = z, sz: float = sz) -> float:
            return (math.exp(-0.5 * ((h - z) / sz) ** 2) + math.exp(-0.5 * ((h + z) / sz) ** 2)) / (
                math.sqrt(2 * math.pi) * sz
            )

        share = integrate.quad(density, 0.0, lid, epsabs=0.0, epsrel=1e-13)[0]
        whole = ground_factor(np.array([z]), np.array([sz]), np.array([np.inf]))[0]
        part = ground_factor_below_lid(np.array([z]), np.array([sz]), np.array([lid]))[0]
        assert share * part == pytest.approx(whole, rel=1e-9)


def test_the_part_below_a_fallen_lid_meets_the_image_sum_at_the_lid() -> None:
    """With its centre at the lid, the part below matches the puff reflected under the lid.

    So a puff's ground factor doesn't jump as a falling lid passes its centre: to within 1e-4
    while sigma_z is up to half the lid, 4.5% up to the well-mixed switch at 1.6 times it.
    """
    lid = 300.0
    sz = np.linspace(0.05, WELL_MIXED_SIGMA_Z, 3000) * lid
    at = np.full(sz.shape, lid)
    under = ground_factor(at, sz, at)
    part = ground_factor_below_lid(at, sz, at)
    assert np.all(under > 0)
    rel = np.abs(part / under - 1)
    assert rel[sz <= 0.5 * lid].max() < 1e-4
    assert rel.max() < 0.045


def test_the_part_below_a_fallen_lid_far_out_in_the_tail() -> None:
    """Far above the lid the ground factor falls away smoothly; it never blows up.

    erf would round the share below the lid to nothing (or to rounding noise) about six
    sigma out; erfc keeps it, and where everything underflows the result is 0, not NaN.
    """
    lid, sz = 300.0, 20.0
    z = lid + np.linspace(0.0, 60.0, 601) * sz
    g = ground_factor_below_lid(z, np.full(z.shape, sz), np.full(z.shape, lid))
    assert np.all(np.isfinite(g))
    assert np.all(np.diff(g) <= 0)
    assert g[0] == pytest.approx(ground_factor(z[:1], np.array([sz]), np.array([lid]))[0], rel=1e-9)
    assert g[-1] == 0.0


def _ermak_airborne(h: float, k: float, t: float, v_s: float, v_d: float) -> float:
    """Share of a unit puff still airborne after ``t`` s in Ermak's (1977) exact solution.

    The solution of the advection-diffusion equation with constant vertical diffusivity
    ``k``, settling at ``v_s``, and the ground condition ``k dC/dz + v_s C = v_d C``, where
    ``v_d`` is the total deposition velocity, settling included; written for a puff
    (``sigma^2 = 2 k t``) as Lushi and Stockie (2010, eqs. 8 and 9) give it, then
    integrated over height.

    References
    ----------
    Ermak (1977), as given by Lushi and Stockie (2010), Eqs. 8 and 9.
    """
    s = math.sqrt(2 * k * t)
    v_o = v_d - 0.5 * v_s
    z = np.linspace(0.0, h + 12 * s, 4001)
    log_pre = -v_s * (z - h) / (2 * k) - v_s**2 * s**2 / (8 * k**2)
    images = np.exp(log_pre - (z - h) ** 2 / (2 * s**2)) + np.exp(
        log_pre - (z + h) ** 2 / (2 * s**2)
    )
    b = (z + h) / (math.sqrt(2) * s) + v_o * s / (math.sqrt(2) * k)
    a = v_o * (z + h) / k + v_o**2 * s**2 / (2 * k**2)
    erfc_b = np.array([math.erfc(x) for x in b])
    absorbed = math.sqrt(2 * math.pi) * v_o * s / k * np.exp(log_pre + a) * erfc_b
    c = (images - absorbed) / (math.sqrt(2 * math.pi) * s)
    return float(np.sum(c[1:] + c[:-1]) * 0.5 * (z[1] - z[0]))


# Release height (m), vertical diffusivity (m2/s), settling velocity (m/s; about 3, 10 and
# 19 um at the lead-azide preset's 9,500 kg/m3), and the rest of the deposition velocity (m/s).
SETTLING_CASES = np.array(
    list(
        itertools.product((20.0, 100.0, 300.0), (1.0, 5.0, 20.0), (0.003, 0.03, 0.1), (0.0, 0.005))
    )
)
SETTLING_TIMES = (3600.0, 14400.0)


def _tilted_puff_deposited(*, with_settling: bool, dt: float = 120.0) -> dict[float, FloatArray]:
    """Share deposited by the model's vertical step for every case in SETTLING_CASES.

    The step in ``run_model``: grow sigma_z, sink the centre at v_s (stopping at the
    ground), take the reflected ground factor, and remove ``1 - exp(-v_d g dt)`` of the
    mass. It starts one step after release from the exact solution's airborne share.
    """
    h, k, v_s, v_t = SETTLING_CASES.T
    v_d = v_t + (v_s if with_settling else 0.0)
    m = np.array([_ermak_airborne(hi, ki, dt, vi, vi + ti) for hi, ki, vi, ti in SETTLING_CASES])
    z = np.maximum(h - v_s * dt, 0.0)
    t, out = dt, {}
    while t < max(SETTLING_TIMES) - 1e-6:
        t += dt
        z = np.maximum(z - v_s * dt, 0.0)
        g = ground_factor(z, np.sqrt(2 * k * t), np.full(len(z), np.inf))
        m = m * np.exp(-v_d * g * dt)
        out.update({when: 1.0 - m for when in SETTLING_TIMES if abs(t - when) < 1e-6})
    return out


def _exact_deposited() -> dict[float, FloatArray]:
    return {
        when: np.array(
            [1.0 - _ermak_airborne(h, k, when, v_s, v_s + v_t) for h, k, v_s, v_t in SETTLING_CASES]
        )
        for when in SETTLING_TIMES
    }


def test_tilted_puff_deposits_as_the_exact_solution() -> None:
    """Settling is counted once: the tilted puff with v_d including v_s matches Ermak (1977).

    The ground reflection would return the settling flux to the air; the v_s in v_d is
    what takes it out. Over 108 cases (1 and 4 hours) the share deposited is within 0.081
    of the exact solution, with a median of 0.015 (MODEL.md, Limitations).

    References
    ----------
    Ermak (1977), as given by Lushi and Stockie (2010).
    """
    exact, model = _exact_deposited(), _tilted_puff_deposited(with_settling=True)
    err = np.concatenate([np.abs(model[when] - exact[when]) for when in SETTLING_TIMES])
    assert err.max() < 0.085
    assert np.median(err) < 0.02


def test_settling_belongs_in_the_deposition_velocity() -> None:
    """Without v_s in v_d, the reflected puff keeps nearly all of its settling particles."""
    exact, without = _exact_deposited(), _tilted_puff_deposited(with_settling=False)
    _, _, v_s, v_t = SETTLING_CASES.T
    settling_only = (v_t == 0) & (v_s >= 0.03)
    for when in SETTLING_TIMES:
        assert np.all(without[when][settling_only] < 0.3 * exact[when][settling_only])


# Pasquill (1961) as tabulated by Turner (1970): rows are 10 m wind < 2, 2-3, 3-5, 5-6, > 6 m/s;
# day columns strong / moderate / slight insolation; night columns >= 4/8 low cloud / <= 3/8.
TURNER_DAY: list[list[str]] = [
    ["A", "A-B", "B"],
    ["A-B", "B", "C"],
    ["B", "B-C", "C"],
    ["C", "C-D", "D"],
    ["C", "D", "D"],
]
TURNER_NIGHT: list[list[str | None]] = [
    [None, None],  # the table gives no class below 2 m/s at night
    ["E", "F"],
    ["D", "E"],
    ["D", "D"],
    ["D", "D"],
]


def resolve(entry: str) -> int:
    """Resolve a Turner entry the way the model does: half classes to the more unstable."""
    return CLASSES.index(entry.split("-", maxsplit=1)[0])


def test_day_table_matches_turner() -> None:
    expected = [[resolve(e) for e in row] for row in TURNER_DAY]
    assert DAY_TABLE.tolist() == expected


def test_night_table_matches_turner() -> None:
    for row, model in zip(TURNER_NIGHT, NIGHT_TABLE.tolist(), strict=True):
        if row[0] is None:  # below 2 m/s the model uses the 2-3 m/s row
            assert model == [resolve("E"), resolve("F")]
        else:
            assert model == [resolve(str(e)) for e in row]


@pytest.mark.parametrize(
    ("u", "sw", "cloud", "cls"),
    [
        (1.5, 700.0, 10.0, "A"),  # light wind, strong sun
        (4.0, 400.0, 10.0, "B"),  # moderate wind, moderate sun (B-C -> B)
        (7.0, 200.0, 10.0, "D"),  # strong wind, slight sun
        (2.5, 0.0, 20.0, "F"),  # clear night, light wind
        (2.5, 0.0, 70.0, "E"),  # cloudy night, light wind
        (7.0, 0.0, 20.0, "D"),  # windy night
        (1.5, 700.0, 95.0, "D"),  # overcast is neutral by day
        (2.5, 0.0, 95.0, "D"),  # and by night
    ],
)
def test_stability_class(u: float, sw: float, cloud: float, cls: str) -> None:
    got = stability_class(np.array([u]), np.array([sw]), np.array([cloud]))
    assert CLASSES[int(got[0])] == cls
