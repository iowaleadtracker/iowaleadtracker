"""Dispersion: Briggs sigma curves, puff growth, ground reflection and stability classes.

The tests check:

- the Briggs (1973) rural curves: his App. D (p. 38) half-widths over 1.25 (p. 50), as
  dispersion.py explains;
- the Pasquill (1961) stability table, as given by Turner (1970);
- the tilted puff's settling and deposition against the exact solution of Ermak (1977),
  as given by Lushi and Stockie (2010).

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
from scipy import integrate, special, stats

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
    ground_factor_cut,
    grow_sigma,
    matching_cut,
    phi_between,
    share_above_cut,
    share_below,
    share_below_cut,
    stability_class,
)

if TYPE_CHECKING:
    from dispersal.types import FloatArray

# Briggs (1973), open-country (rural) conditions, x in meters:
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


def test_briggs_neutral_one_kilometer() -> None:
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
    """A puff that grows from sigma(x1) by ds gets sigma(x1 + ds) in a steady class."""
    cls = np.array([k])
    for c, kk, e, sig_name in (
        (SY_C, SY_K, SY_E, "y"),
        (SZ_C, SZ_K, SZ_E, "z"),
    ):
        start = briggs(c[k], kk[k], e[k], np.array([1000.0]))
        grown = grow_sigma(start, cls, np.array([500.0]), c, kk, e)
        assert grown[0] == pytest.approx(briggs(c[k], kk[k], e[k], 1500.0), rel=1e-9), sig_name


def test_sigma_never_shrinks_when_air_stabilizes() -> None:
    """A wide unstable puff that enters class F keeps its size."""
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

    Between a reflecting ground and lid, you can write the same solution as a cosine
    series, (1 + 2 sum_k exp(-(k pi sz / lid)^2 / 2) cos(k pi h / lid)) / lid at the
    ground. This series converges quickly where the image sum converges slowly.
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


def _start(y: float, z: float, sz: float, ref: float) -> float:
    """Return the density at ``y`` of a puff at ``z``, reflected at 0 and, if finite, at ``ref``."""
    cs = [z, -z] if math.isinf(ref) else [c + 2 * n * ref for n in range(-30, 31) for c in (z, -z)]
    return sum(math.exp(-0.5 * ((y - c) / sz) ** 2) for c in cs) / (math.sqrt(2 * math.pi) * sz)


def _cut_by_quadrature(
    z: float, sz: float, sz_cut: float, ref: float, top: float, lid: float
) -> float:
    """Return a cut puff's ground factor, integrated: the start below ``top``, spread by w.

    A spread by ``w`` between the ground and ``lid`` takes the start at height y to the
    ground. For each y, it does this with the image sum's density there,
    2 sum_n N(y; 2 n lid, w).
    """
    w = math.sqrt(sz**2 - sz_cut**2)

    def to_ground(y: float) -> float:
        return (
            2
            * sum(math.exp(-0.5 * ((y - 2 * n * lid) / w) ** 2) for n in range(-30, 31))
            / (math.sqrt(2 * math.pi) * w)
        )

    def start(y: float) -> float:
        return _start(y, z, sz_cut, ref)

    kept = integrate.quad(start, 0.0, top, epsabs=0.0, epsrel=1e-13, limit=200)[0]
    spread = integrate.quad(
        lambda y: start(y) * to_ground(y),
        0.0,
        top,
        epsabs=0.0,
        epsrel=1e-12,
        limit=400,
        points=[min(z, top)],
    )[0]
    return float(spread / kept)


def _cut(*args: float) -> float:
    return float(ground_factor_cut(*(np.array([v]) for v in args))[0])


@pytest.mark.parametrize(
    ("z", "sz", "sz_cut", "ref", "top", "lid"),
    [
        (400.0, 120.0, 50.0, math.inf, 405.0, 405.0),  # cut at release just above the center
        (600.0, 150.0, 100.0, math.inf, 300.0, 300.0),  # ... and far below it
        (400.0, 200.0, 100.0, 800.0, 450.0, 450.0),  # cut by a falling lid
        (200.0, 350.0, 300.0, 800.0, 300.0, 500.0),  # and the lid rose since then
        (100.0, 80.0, 60.0, 600.0, 250.0, 700.0),
    ],
)
def test_a_cut_puff_spreads_as_the_heat_equation_has_it(
    z: float, sz: float, sz_cut: float, ref: float, top: float, lid: float
) -> None:
    """The closed form for a cut puff's ground factor matches the integral it sums."""
    assert _cut(z, sz, sz_cut, ref, top, lid) == pytest.approx(
        _cut_by_quadrature(z, sz, sz_cut, ref, top, lid), rel=1e-9
    )


def test_a_cut_keeps_the_air_at_the_ground() -> None:
    """Right at the cut, a puff's ground factor is its profile's at the ground over the share kept.

    So the share kept times its ground factor is the whole profile's. The cut leaves the
    air at the ground as it was, wherever the cut is, above or below the center.
    """
    for z, sz, ref, top in itertools.product(
        (310.0, 350.0, 450.0, 600.0), (25.0, 100.0, 250.0), (math.inf, 800.0), (300.0, 400.0)
    ):
        kept = integrate.quad(_start, 0.0, top, args=(z, sz, ref), epsabs=0.0, epsrel=1e-13)[0]
        whole = ground_factor(np.array([z]), np.array([sz]), np.array([ref]))[0]
        assert kept == pytest.approx(
            share_below(np.array([top]), np.array([z]), np.array([sz]), np.array([ref]))[0],
            rel=1e-12,
        )
        assert kept * _cut(z, sz, sz, ref, top, top) == pytest.approx(whole, rel=1e-9)


def test_with_nothing_cut_off_a_puff_is_the_image_sum() -> None:
    """Cut at the lid that reflected it, a puff is the one :func:`ground_factor` gives.

    This is true however far it spread since and wherever it is, up to the well-mixed
    switch.
    """
    lid = 800.0
    for z, sz, sz_cut in itertools.product(
        (0.0, 300.0, 700.0, 790.0), (30.0, 150.0, 400.0, 1200.0), (0.01, 0.5, 0.99)
    ):
        got = _cut(z, sz, sz_cut * sz, lid, lid, lid)
        assert got == pytest.approx(
            ground_factor(np.array([z]), np.array([sz]), np.array([lid]))[0], rel=1e-12, abs=1e-300
        )


def test_a_cut_puff_is_well_mixed_once_it_has_spread_far_enough() -> None:
    """Once its spread since the cut passes 1.6 times the lid, a cut puff is mixed through it.

    Just under the switch, it is already within 1e-5 of that, whatever was cut, so the
    switch doesn't jump. A switch on sigma_z itself jumps, by up to 15% here. A puff cut
    just under the switch keeps the uneven profile that it had below the cut.
    """
    lid = 500.0
    worst = 0.0
    for z, top, ref, frac in itertools.product(
        np.linspace(0.0, 1500.0, 16),
        (25.0, 100.0, 400.0, 500.0),
        (math.inf, 500.0, 2000.0),
        (0.01, 0.5, 1.0),
    ):
        sz_cut = frac * WELL_MIXED_SIGMA_Z * top
        if (
            share_below(np.array([top]), np.array([z]), np.array([sz_cut]), np.array([ref]))[0]
            < 1e-9
        ):
            continue
        under = math.hypot(WELL_MIXED_SIGMA_Z * lid * (1 - 1e-12), sz_cut)
        worst = max(worst, abs(_cut(z, under, sz_cut, ref, top, lid) * lid - 1))
        assert _cut(z, under * (1 + 1e-9), sz_cut, ref, top, lid) == 1.0 / lid
    assert worst < 1e-5
    assert _cut(1500.0, WELL_MIXED_SIGMA_Z * lid, 800.0, 2000.0, 500.0, lid) * lid == pytest.approx(
        0.85, abs=0.01
    )


def test_a_cut_puff_far_out_in_the_tail() -> None:
    """Far above the cut the ground factor falls away smoothly; it never blows up.

    The code writes the kept share with erfc, which keeps its digits about six sigma out,
    where erf's round to nothing. Where everything underflows, the result is 0, not NaN.
    """
    lid, sz = 300.0, 20.0
    z = lid + np.linspace(0.0, 60.0, 601) * sz
    n = z.shape
    g = ground_factor_cut(
        z, np.full(n, sz), np.full(n, sz), np.full(n, np.inf), np.full(n, lid), np.full(n, lid)
    )
    assert np.all(np.isfinite(g))
    assert np.all(np.diff(g) <= 0)
    whole = ground_factor(z[:1], np.array([sz]), np.array([np.inf]))[0]
    assert g[0] * share_below(np.array([lid]), z[:1], np.array([sz]), np.array([np.inf]))[
        0
    ] == pytest.approx(whole, rel=1e-9)
    assert g[-1] == 0.0


def test_a_cut_puff_under_no_lid_spreads_into_the_free_air() -> None:
    """Under no lid (inf) only the ground reflects a cut puff; it doesn't come out NaN.

    The result is the same as under a lid too far up to reach. Before December 2026, the
    lid's images, at 2 n lid, made inf - inf there.
    """
    for z, sz, sz_cut, top in itertools.product(
        (0.0, 300.0), (150.0, 400.0), (100.0,), (250.0, 450.0)
    ):
        free = _cut(z, sz, sz_cut, math.inf, top, math.inf)
        assert math.isfinite(free)
        assert free == pytest.approx(_cut(z, sz, sz_cut, math.inf, top, 1e9), rel=1e-12)


def _above_by_quadrature(
    new_top: float, z: float, sz: float, sz_cut: float, ref: float, top: float, lid: float
) -> float:
    """Return the share above ``new_top`` of a cut puff spread since, integrated.

    The start below ``top`` spreads by w between the ground and ``lid``. From height y,
    it reaches between ``new_top`` and ``lid`` with the probability that the image sum
    gives there.
    """
    w = math.sqrt(sz**2 - sz_cut**2)
    s2 = math.sqrt(2) * w

    def reach(y: float) -> float:
        out = 0.0
        for n in range(-30, 31):
            for x in (y + 2 * n * lid, -y + 2 * n * lid):
                out += 0.5 * (math.erf((lid - x) / s2) - math.erf((new_top - x) / s2))
        return out

    def start(y: float) -> float:
        return _start(y, z, sz_cut, ref)

    near = (new_top - 9 * w, new_top, new_top + 9 * w, z - 6 * sz_cut, z, z + 6 * sz_cut)
    points = sorted({min(max(p, 0.0), top) for p in near} - {0.0, top})
    kept = integrate.quad(start, 0.0, top, epsabs=0.0, epsrel=1e-13, limit=200)[0]
    spread = integrate.quad(
        lambda y: start(y) * reach(y),
        0.0,
        top,
        epsabs=1e-16,
        epsrel=1e-11,
        limit=500,
        points=points,
    )[0]
    return float(spread / kept)


def _above(*args: float) -> float:
    return float(share_above_cut(*(np.array([v]) for v in args))[0])


def _spread_cuts() -> list[tuple[float, ...]]:
    """Return cut puffs spread since, and new tops below their cut, as the model meets them.

    Each case is (new_top, z, sz, sz_cut, ref, top, lid): a few chosen by hand, then 40 at
    random. In the random ones, the spread since the cut is short of where the puff counts
    as mixed (1.6 lids).
    """
    cases: list[tuple[float, ...]] = [
        (172.5, 100.0, 79.17, 25.0, math.inf, 65.0, 174.2),  # the lid back down near the top
        (170.8, 100.0, 79.31, 79.17, 174.2, 172.5, 172.5),  # cut again a step later
        (396.0, 400.0, 50.2, 50.0, 800.0, 400.0, 400.0),  # hardly spread since
        (300.0, 300.0, 100.0, 99.9, 800.0, 400.0, 600.0),
        (100.0, 50.0, 300.0, 5.0, math.inf, 60.0, 400.0),  # a sharp cut, far spread since
        (300.0, 600.0, math.hypot(300.0, 1.0), 300.0, math.inf, 1000.0, 1000.0),  # far below
        (500.0, 450.0, math.hypot(200.0, 0.3), 200.0, 900.0, 900.0, 900.0),
        (40.0, 30.0, 60.0, 10.0, math.inf, 45.0, 50.0),
    ]
    rng = np.random.default_rng(7)
    while len(cases) < 48:
        lid = rng.uniform(50.0, 1500.0)
        top = rng.uniform(0.2, 1.0) * lid
        sz_cut = rng.uniform(0.01, 1.2) * lid
        sz = sz_cut * rng.choice([1.000001, 1.0001, 1.01, 1.1, 1.5, 3.0])
        ref = max(top, lid * rng.uniform(1.0, 2.0)) if rng.random() < 0.5 else math.inf
        case = (
            rng.uniform(0.3, 0.999) * top,
            rng.uniform(0.0, 1.3) * lid,
            sz,
            sz_cut,
            ref,
            top,
            lid,
        )
        if math.sqrt(sz**2 - sz_cut**2) < WELL_MIXED_SIGMA_Z * lid:
            cases.append(case)
    return cases


def test_the_share_above_a_new_top_matches_quadrature() -> None:
    """:func:`share_above_cut` against adaptive quadrature: within 1e-10 of the puff.

    While it split the integral only at the peak and the new top, it counted 6e-4 of the
    puff too much. That happened for a puff hardly spread since its cut and cut again far
    below it.
    """
    for case in _spread_cuts():
        assert _above(*case) == pytest.approx(_above_by_quadrature(*case), rel=0, abs=1e-10)
    z, sz, sz_cut, ref, top, lid = 100.0, 79.0, 25.0, math.inf, 65.0, 174.2
    assert _above(1e-9, z, sz, sz_cut, ref, top, lid) == pytest.approx(1.0, abs=1e-9)
    assert _above(lid, z, sz, sz_cut, ref, top, lid) == 0.0
    # just above the ground, the share below is the ground factor times the height
    eps = 1e-3
    below = 1 - _above(eps, z, sz, sz_cut, ref, top, lid)
    assert below / eps == pytest.approx(_cut(z, sz, sz_cut, ref, top, lid), rel=1e-5)


def _below_by_quadrature(
    new_top: float, z: float, sz: float, sz_cut: float, ref: float, top: float, lid: float
) -> float:
    """Return the share below ``new_top`` of a cut puff spread since, integrated.

    From height y, the start reaches between the ground and ``new_top`` with the
    probability that the image sum gives there. Far out in the tail, ``scipy.special.erfc``
    keeps the digits of each term.
    """
    w = math.sqrt(sz**2 - sz_cut**2)
    s2 = math.sqrt(2) * w

    def between(lo: float, hi: float) -> float:
        if lo >= 0:
            return 0.5 * (float(special.erfc(lo / s2)) - float(special.erfc(hi / s2)))
        if hi <= 0:
            return 0.5 * (float(special.erfc(-hi / s2)) - float(special.erfc(-lo / s2)))
        return 1.0 - 0.5 * (float(special.erfc(hi / s2)) + float(special.erfc(-lo / s2)))

    def reach(y: float) -> float:
        out = 0.0
        for n in range(-30, 31):
            for x in (y + 2 * n * lid, -y + 2 * n * lid):
                out += between(-x, new_top - x)
        return out

    def start(y: float) -> float:
        return _start(y, z, sz_cut, ref)

    near = (new_top - 9 * w, new_top, new_top + 9 * w, z - 6 * sz_cut, z, z + 6 * sz_cut)
    hi = min(top, new_top + 40 * w)
    points = sorted({min(max(p, 0.0), hi) for p in near} - {0.0, hi})
    kept = integrate.quad(start, 0.0, top, epsabs=0.0, epsrel=1e-13, limit=200)[0]
    spread = integrate.quad(
        lambda y: start(y) * reach(y), 0.0, hi, epsabs=0.0, epsrel=1e-11, limit=500, points=points
    )[0]
    return float(spread / kept)


def _below(*args: float) -> float:
    return float(share_below_cut(*(np.array([v]) for v in args))[0])


def test_the_share_below_a_new_top_matches_quadrature() -> None:
    """:func:`share_below_cut` against adaptive quadrature: within 1e-10 of the puff.

    The function calculates each share directly. Thus the shares below and above also add
    up to 1 to within 1e-10, the sum of their errors.
    """
    for case in _spread_cuts():
        assert _below(*case) == pytest.approx(_below_by_quadrature(*case), rel=0, abs=1e-10)
        assert _below(*case) + _above(*case) == pytest.approx(1.0, abs=1e-10)


@pytest.mark.parametrize("top", [804.0, 760.0, 700.0, 650.0])
def test_a_share_below_far_out_in_the_tail_keeps_its_digits(top: float) -> None:
    """The share below a new top keeps its digits where it is below 1e-8, to 1e-8 of itself.

    The puff is at 1,153 m (sigma_z 68.9 m). It was cut at ``top`` (sigma_z 66.8 m, under a
    lid of 1,577 m), spread under 804 m, and the lid falls to 483 m. A version never on the
    site took this share as 1 minus the share above. For a cut at 804 m, that gave 0, not
    1.36e-15, and 5.39e-14, not 5.89e-14, for a cut at 760 m. The cut then missed the air
    at the ground that it had to keep.
    """
    case = (482.66574525312643, 1152.906241937316, 68.92237496420368)
    rest = (66.78468431577166, 1577.339036774923, top, 804.4429087552107)
    want = _below_by_quadrature(*case, *rest)
    assert want < 1e-8
    assert _below(*case, *rest) == pytest.approx(want, rel=1e-8)


def test_past_the_spread_of_a_mixed_puff_the_shares_are_even() -> None:
    """Past 1.6 lids of spread since the cut, the shares are those of an even profile.

    :func:`ground_factor_cut` takes such a profile as mixed evenly up to the lid. Thus the
    share below a new top is ``new_top / lid``, exactly. A version never on the site summed
    the images there. It gave 0.373919 above 60 m under a lid of 100 m at 7 lids of spread,
    not 0.4. A second cut there could then miss the air at the ground by up to 5%.
    """
    sz_cut, top, lid, z, new_top = 60.0, 100.0, 100.0, 120.0, 60.0
    for k in (1.61, 2.0, 3.0, 5.0, 7.0):
        sz = math.hypot(sz_cut, k * lid)
        args = (new_top, z, sz, sz_cut, 100.0, top, lid)
        assert _below(*args) == new_top / lid
        assert _above(*args) == 1.0 - new_top / lid
        assert _cut(z, sz, sz_cut, 100.0, top, lid) == 1.0 / lid


def test_a_virtual_cut_gives_the_ground_factor_asked_for() -> None:
    """:func:`matching_cut` finds a cut whose ground factor is the target, to 1e-9.

    The target is what a cut by a lid ``drop`` times lower leaves, as the model asks for
    it. That is the ground factor over the share kept. Along the path, the test finds a
    cut:

    - at its first leg (the last cut lower);
    - at its second or third (cut just now);
    - at its last.
    """
    legs = set()
    for drop in (0.999, 0.9, 0.6):
        for new_top, z, sz, sz_cut, ref, top, lid in _spread_cuts()[:24]:
            cut = new_top * drop
            kept = 1 - _above(cut, z, sz, sz_cut, ref, top, lid)
            if kept < 1e-6:
                continue
            target = _cut(z, sz, sz_cut, ref, top, lid) / kept
            top_max = min(cut, ref)
            got = matching_cut(
                *(np.array([v]) for v in (z, sz, sz_cut, ref, lid, top_max, cut, target))
            )
            t, g, r = (float(v[0]) for v in got)
            assert _cut(z, sz, g, r, t, cut) == pytest.approx(target, rel=1e-9)
            legs.add((t < top_max * (1 - 1e-9), g == sz_cut, g == sz))
    assert len(legs) >= 3


def test_a_virtual_cut_of_a_puff_not_spread_since_is_the_cut() -> None:
    """With no spread since its cut, the part a lower lid leaves is that profile cut there."""
    z, sz, ref, top = 300.0, 100.0, 800.0, 400.0
    kept = share_below(np.array([300.0]), np.array([z]), np.array([sz]), np.array([ref]))[0]
    target = _cut(z, sz, sz, ref, 300.0, 300.0)
    got = matching_cut(*(np.array([v]) for v in (z, sz, sz, ref, top, 300.0, 300.0, target)))
    assert tuple(float(v[0]) for v in got) == pytest.approx((300.0, sz, ref), rel=1e-12)
    assert kept > 0


def test_a_target_off_the_path_takes_a_cut_on_it() -> None:
    """A ground factor that no cut on the path gives takes a cut on it that comes near.

    If the target is too high, it takes one at least as high as the cut at the top, before
    or after the spread. If the target is too low, it takes one at least as low.
    """
    z, sz, sz_cut, ref, last, cut = 100.0, 80.0, 25.0, math.inf, 174.2, 170.0
    corners = [_cut(z, sz, sz_cut, ref, cut, cut), _cut(z, sz, sz, ref, cut, cut)]
    corners.append(_cut(z, sz, sz, last, cut, cut))
    for target in (1e30, 1e-30):
        got = matching_cut(*(np.array([v]) for v in (z, sz, sz_cut, ref, last, cut, cut, target)))
        t, g, r = (float(v[0]) for v in got)
        assert 0 < t <= cut
        assert sz_cut <= g <= sz
        assert last <= r
        f = _cut(z, sz, g, r, t, cut)
        assert f >= max(corners) if target > 1 else f <= min(corners)


def test_a_virtual_cut_with_nothing_to_match_is_a_cut_now() -> None:
    """With every ground factor below 1e-300, the model describes the puff as cut at top_max now.

    The puff here is at 1,210 m, with sigma_z 19 m. It had a cut before, at sigma_z 10 m
    with no lid, and since then it is under a lid of 2,400 m. Cut at 1,270 m, it has no
    air at the ground to match. So the model takes it as the Gaussian it is: cut at
    1,270 m, with its sigma_z now and no lid image, as at release. A target within
    rounding of 1e-300 is the same: no point searched counts as a hit. In a version never
    on the site, the first point searched counted as a match: a cut at 635 m that keeps
    nothing.
    """
    for target in (0.0, 1e-300, 1.0000000000001e-300):
        got = matching_cut(
            *(np.array([v]) for v in (1210.0, 19.0, 10.0, math.inf, 2400.0, 1270.0, 1270.0, target))
        )
        assert tuple(float(v[0]) for v in got) == pytest.approx((1270.0, 19.0, math.inf))


def test_a_virtual_cut_for_a_target_that_is_not_a_number_is_an_error() -> None:
    """A ground factor to match, or a height, that is not a number stops the run."""
    with pytest.raises(FloatingPointError, match="target"):
        matching_cut(
            *(
                np.array([v])
                for v in (1210.0, 19.0, 10.0, math.inf, 2400.0, 1270.0, 1270.0, math.nan)
            )
        )
    with pytest.raises(FloatingPointError, match="height"):
        matching_cut(
            *(np.array([v]) for v in (math.nan, 19.0, 10.0, math.inf, 2400.0, 1270.0, 1270.0, 1e-5))
        )


def test_phi_between_keeps_its_digits_in_both_tails() -> None:
    """The normal probability between two points, to double precision, far out in the tails too."""
    for lo, hi in (
        (-1.0, 2.0),
        (3.0, 3.5),
        (12.0, 13.0),
        (-13.0, -12.0),
        (-40.0, 40.0),
        (0.0, 0.0),
    ):
        want = (
            float(stats.norm.sf(lo) - stats.norm.sf(hi))
            if lo >= 0
            else float(stats.norm.cdf(hi) - stats.norm.cdf(lo))
        )
        assert float(phi_between(np.array(lo), np.array(hi))) == pytest.approx(
            want, rel=1e-13, abs=1e-300
        )


def _ermak_airborne(h: float, k: float, t: float, v_s: float, v_d: float) -> float:
    """Share of a unit puff still airborne after ``t`` s in Ermak's (1977) exact solution.

    This is the solution of the advection-diffusion equation with constant vertical
    diffusivity ``k`` and settling at ``v_s``. Its ground condition is
    ``k dC/dz + v_s C = v_d C``, where ``v_d`` is the total deposition velocity, settling
    included. The function writes it for a puff (``sigma^2 = 2 k t``) as Lushi and
    Stockie (2010, eqs. 8 and 9) give it, then integrates it over height.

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

    The step in ``run_model``:

    - grow sigma_z;
    - sink the center at v_s, and stop at the ground;
    - take the reflected ground factor;
    - remove ``1 - exp(-v_d g dt)`` of the mass.

    It starts one step after release from the exact solution's airborne share.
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
    """The model counts settling once: the tilted puff with v_s in v_d matches Ermak (1977).

    The ground reflection returns the settling flux to the air, and the v_s in v_d is what
    takes it out. Over 108 cases (1 and 4 hours), the share deposited is within 0.081 of
    the exact solution, with a median of 0.015 (MODEL.md, Limitations).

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
