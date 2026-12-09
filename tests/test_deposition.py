"""Dry deposition and drop scavenging.

The schemes are Zhang et al. (2001), Emerson et al. (2020), the regulatory schemes of ISC3
(EPA 1995), AERMOD (EPA 2004) and CALPUFF (Scire, Strimaitis and Yamartino 2000), and
Slinn (1984) for drops. Some tests compare the schemes with their sources' numbers:
Emerson et al.'s Table S1 and Fig. 2B, and the regulatory guides' equations, which the
tests write out again independently. The other tests check the qualitative behavior of
the schemes:

- Deposition velocity is lowest around 1 um, where neither Brownian diffusion (small
  particles) nor settling and impaction (large ones) is efficient.
- Deposition velocity never falls below gravitational settling, and rises with wind
  speed.
- Drop collection efficiency has the "Greenfield gap" minimum between
  diffusion-dominated small particles and impaction-dominated large ones, as in
  Slinn (1984), Fig. 11.5.

References
----------
Zhang, Gong, Padro and Barrie (2001); Emerson et al. (2020); EPA (1995), Vol. II;
EPA (2004); Scire, Strimaitis and Yamartino (2000); Slinn (1984), Fig. 11.5, p. 475.
"""

import math

import numpy as np
import pytest

from dispersal.constants import VON_KARMAN
from dispersal.deposition import (
    LAND_USE,
    REGULATORY_SCHEMES,
    _calpuff_psi_h,
    _dyer_unstable,
    calpuff_mixed_layer_factor,
    deposition_velocity,
    regulatory_deposition_velocity,
    schmidt_number,
    slinn_efficiency,
    spray_coefficient,
)
from dispersal.particles import particle_properties

SIZES_UM = np.array([0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0])


def deposition(
    sizes_um: np.ndarray, u10: float, land_use: str = "grass"
) -> tuple[np.ndarray, np.ndarray]:
    d = sizes_um * 1e-6
    rho = 1000.0
    vg = np.array([particle_properties(rho * math.pi * x**3 / 6, rho)[1] for x in d])
    sc = schmidt_number(d, rho)
    return deposition_velocity(d, vg, sc, np.full_like(d, u10), land_use), vg


def test_deposition_never_below_settling() -> None:
    for land_use in LAND_USE:
        vd, vg = deposition(SIZES_UM, 5.0, land_use)
        assert np.all(vd >= vg), land_use


def test_deposition_minimum_near_one_micrometer() -> None:
    fine = np.array([0.01, 0.03, 0.1, 0.3, 0.5, 1.0, 2.0, 3.0, 10.0, 30.0])
    vd, _ = deposition(fine, 5.0)
    low = int(np.argmin(vd))
    assert 0.3 <= fine[low] <= 3.0
    assert vd[0] > 5 * vd[low]  # diffusion takes over below
    assert vd[-1] > 5 * vd[low]  # settling and impaction take over above


def test_deposition_rises_with_wind() -> None:
    calm, _ = deposition(SIZES_UM, 2.0)
    windy, _ = deposition(SIZES_UM, 10.0)
    assert np.all(windy >= calm)
    assert windy[SIZES_UM == 1.0][0] > calm[SIZES_UM == 1.0][0]


def test_settling_is_the_largest_term_for_coarse_particles() -> None:
    """At 30 um, settling outweighs everything the surface resistance adds."""
    vd, vg = deposition(np.array([30.0]), 5.0)
    assert vg[0] > vd[0] - vg[0] > 0


def test_schmidt_number_grows_with_size() -> None:
    """Brownian diffusivity falls with size, so Sc = nu / D rises."""
    sc = schmidt_number(SIZES_UM * 1e-6, 1000.0)
    assert np.all(np.diff(sc) > 0)


def test_slinn_efficiency_bounds_and_greenfield_gap() -> None:
    drop = 1e-3  # 1 mm drop
    eff = {d: slinn_efficiency(d * 1e-6, 1000.0, drop) for d in SIZES_UM}
    assert all(0.0 < e <= 1.0 for e in eff.values())
    gap = min(eff, key=lambda d: eff[d])
    assert 0.1 <= gap <= 3.0
    assert eff[0.01] > eff[gap]  # diffusion wins for the smallest
    assert eff[30.0] > eff[gap]  # impaction wins for the largest


def test_spray_coefficient_formula() -> None:
    """Below-drop scavenging coefficient = 3 J E / (2 D)."""
    d_p, rho, flux, drop = 1e-6, 9500.0, 2e-4, 1e-3
    expected = 1.5 * flux * slinn_efficiency(d_p, rho, drop) / drop
    assert spray_coefficient(d_p, rho, flux, drop) == pytest.approx(expected, rel=1e-15)


def test_land_use_constants_match_zhang_table_3_late_autumn() -> None:
    """Zhang et al. (2001) Table 3, seasonal category 3 (late autumn after frost, no snow).

    References
    ----------
    Zhang, Gong, Padro and Barrie (2001), Table 3.
    """
    assert LAND_USE["grass"] == (0.05, 5e-3, 1.2, 0.54)  # LUC 6
    assert LAND_USE["crops"] == (0.02, 5e-3, 1.2, 0.54)  # LUC 7, crops and mixed farming
    assert LAND_USE["forest"] == (1.15, 5e-3, 0.8, 0.56)  # LUC 5, mixed forest
    assert LAND_USE["urban"] == (1.0, 10e-3, 1.5, 0.56)  # LUC 15
    assert LAND_USE["desert"] == (0.04, None, 50.0, 0.54)  # LUC 8
    assert LAND_USE["water"][1:] == (None, 100.0, 0.50)  # LUC 13/14 (z0 a function of wind)


def test_emerson_coefficients_match_table_s1() -> None:
    """Emerson et al. (2020), SI Appendix Table S1, "Revised" column.

    References
    ----------
    Emerson et al. (2020), SI Appendix Table S1.
    """
    from dispersal import deposition as dep  # noqa: PLC0415

    assert (dep.EMERSON_C_B, dep.EMERSON_GAMMA) == (0.2, 2.0 / 3.0)
    assert (dep.EMERSON_C_IN, dep.EMERSON_NU) == (2.5, 0.8)
    assert (dep.EMERSON_C_IM, dep.EMERSON_BETA) == (0.4, 1.7)
    assert dep.ZHANG_SCHEMES == ("zhang", "emerson")


def test_zhang_is_the_default_and_unchanged() -> None:
    d = SIZES_UM * 1e-6
    vg = np.array([particle_properties(1000.0 * math.pi * x**3 / 6, 1000.0)[1] for x in d])
    sc = schmidt_number(d, 1000.0)
    u = np.full_like(d, 5.0)
    default = deposition_velocity(d, vg, sc, u, "crops")
    assert np.array_equal(default, deposition_velocity(d, vg, sc, u, "crops", "zhang"))


def test_emerson_matches_its_figure_2b() -> None:
    """Emerson et al. (2020) Fig. 2B (needleleaf forest, u* = 0.4 m/s, 1,500 kg/m3).

    Fig. 2B has its minimum near 0.05 um, at about 0.1-0.2 cm/s. It shows about 0.6 cm/s
    at 1 um and about 3 cm/s at 10 um. Zhang's minimum (Fig. 2A) is near 1-2 um. The
    figure's curves seem to leave out the aerodynamic resistance. Without it, the model's
    Zhang curve gives the figure's 5 cm/s at 0.01 um, and with it, 3 cm/s. The Emerson
    curve changes by under 10%.

    References
    ----------
    Emerson et al. (2020), Fig. 2.
    """
    from dispersal import deposition as dep  # noqa: PLC0415

    rho = 1500.0
    sizes = np.array([0.01, 0.03, 0.05, 0.1, 0.3, 1.0, 2.0, 3.0, 10.0])
    d = sizes * 1e-6
    vg = np.array([particle_properties(rho * math.pi * x**3 / 6, rho)[1] for x in d])
    sc = schmidt_number(d, rho)
    dep.LAND_USE["_needleleaf"] = (1.15, 2e-3, 1.0, 0.56)  # LUC 1 alpha and A (Table 3)
    try:
        u10 = np.full_like(d, 0.4 * math.log(10 / 1.15) / VON_KARMAN)  # u* = 0.4 m/s
        em = deposition_velocity(d, vg, sc, u10, "_needleleaf", "emerson") * 100
        zh = deposition_velocity(d, vg, sc, u10, "_needleleaf", "zhang") * 100
    finally:
        del dep.LAND_USE["_needleleaf"]
    assert sizes[np.argmin(em)] in (0.03, 0.05, 0.1)
    assert sizes[np.argmin(zh)] in (1.0, 2.0)
    assert 0.08 < float(np.min(em)) < 0.25
    assert 0.4 < em[sizes == 1.0][0] < 0.9
    assert 2.0 < em[sizes == 10.0][0] < 4.5
    assert em[sizes == 0.01][0] < zh[sizes == 0.01][0]  # less Brownian loss
    assert em[sizes == 1.0][0] > 3 * zh[sizes == 1.0][0]  # more interception


def test_unknown_scheme_is_refused() -> None:
    d = np.array([1e-6])
    with pytest.raises(ValueError, match="unknown deposition scheme"):
        deposition_velocity(d, d, d, d, "grass", "other")


# --- The regulatory models' particle schemes. The tests check each against its guide's
# equations, written out here in the guide's own units, apart from the code.


def _scf(d_um: float) -> float:
    """ISC3's slip correction, EPA (1995), Vol. II, Eq. 1-85 (d_p in um, x2 in cm).

    References
    ----------
    .. [1] EPA, 1995: User's Guide for the Industrial Source Complex (ISC3) Dispersion Models,
        Vol. II. EPA-454/B-95-003b.
    """
    x2, a1, a2, a3 = 6.5e-6, 1.257, 0.4, 0.55e-4
    return 1.0 + 2.0 * x2 * (a1 + a2 * math.exp(-a3 * d_um / x2)) / (1e-4 * d_um)


def _isc3_cgs(d_um: float, vg_cm: float, us_cm: float, ell: float, z0: float, t: float) -> float:
    """ISC3's v_d in cm/s, EPA (1995), Vol. II, Eqs. 1-80 to 1-83 and 1-86 and p. 1-63.

    References
    ----------
    .. [1] EPA, 1995: User's Guide for the Industrial Source Complex (ISC3) Dispersion Models,
        Vol. II. EPA-454/B-95-003b.
    """
    zd = max(1.0, 20.0 * z0)
    ell = math.copysign(max(abs(ell), 1.0), ell)
    if ell > 0:
        ra = (math.log(zd / z0) + 4.7 * zd / ell) / (0.4 * us_cm)
    else:
        sz, s0 = math.sqrt(1 + 16 * zd / abs(ell)), math.sqrt(1 + 16 * z0 / abs(ell))
        ra = math.log((sz - 1) * (s0 + 1) / ((sz + 1) * (s0 - 1))) / (0.4 * us_cm)
    nu, g = 0.15, 981.0
    db = 8.09e-10 * t * _scf(d_um) / d_um
    st = (vg_cm / g) * (us_cm**2 / nu)
    rd = 1.0 / (((nu / db) ** (-2 / 3) + 10 ** (-3 / st)) * us_cm)
    return float(1.0 / (ra + rd + ra * rd * vg_cm) + vg_cm + 0.01)


def _aermod_si(
    d_um: float, vg: float, us: float, ell: float, ws: float, z0: float, t: float
) -> float:
    """AERMOD Method 1's v_d in m/s, EPA (2004), Eqs. 2 to 5, 7 and 9, P = P0.

    References
    ----------
    .. [1] EPA, 2004: AERMOD Deposition Algorithms - Science Document (Revised Draft).
    """
    zr = z0 + 1.0
    if ell > 0:
        ra = (math.log(zr / z0) + 5 * zr / ell) / (0.4 * us)
    else:
        sz, s0 = math.sqrt(1 - 16 * zr / ell), math.sqrt(1 - 16 * z0 / ell)
        ra = math.log((sz - 1) * (s0 + 1) / ((sz + 1) * (s0 - 1))) / (0.4 * us)
    nu = 0.1505e-4 * (t / 273.16) ** 1.772
    db = 8.09e-10 * t * _scf(d_um) / d_um * 1e-4  # cm2/s to m2/s
    st = (vg / 9.80616) * (us**2 / nu)
    rp = 1.0 / (((nu / db) ** (-2 / 3) + 10 ** (-3 / st)) * (1 + 0.24 * ws**2 / us**2) * us)
    return float(1.0 / (ra + rp + ra * rp * vg) + vg)


def _calpuff_si(d_um: float, vg: float, us: float, ell: float, z0: float) -> float:
    """CALPUFF's v_d in m/s, Scire et al. (2000), Eqs. 2-237, 2-247 and 2-249, and the code.

    The code (Exponent 2015) gives z_s, psi_H and the diffusivity's fixed temperature.

    References
    ----------
    .. [1] Scire, J. S., D. G. Strimaitis, and R. J. Yamartino, 2000: A User's Guide for the
        CALPUFF Dispersion Model (Version 5).
    .. [2] Exponent, 2015: CALPUFF Version 5.8.5, level 151214 (source code).
    """
    zs = 10.0
    if abs(ell) >= 9990:
        psi = 0.0
    elif ell < 0:
        lr = math.log(min(-zs / ell, 1.0))
        psi = math.exp(0.598 + 0.39 * lr - 0.090 * lr * lr)
    else:
        psi = -5.0 * min(zs / ell, 1.0)
    ra = max((math.log(zs / z0) - psi) / (0.4 * us), 1.0)
    diamcm = 1e-4 * d_um
    sfc = 3 * math.pi * 1.81e-4 * diamcm / _scf(d_um)  # its VDP1, at 293.15 K
    diff = 1.38e-16 * 293.15 / sfc * 1e-4  # cm2/s to m2/s
    nu = 0.15e-4
    st = (vg / 9.81) * (us**2 / nu)
    rd = 1.0 / (us * ((nu / diff) ** (-2 / 3) + 10 ** (-3 / st)))
    return float(1.0 / (ra + rd + ra * rd * vg) + vg)


CASES = [
    (1.0, 0.3, 50.0, 0.0),
    (1.0, 0.3, -20.0, 1.2),
    (10.0, 0.15, 15.0, 0.0),
    (3.0, 0.5, -300.0, 2.0),
]


@pytest.mark.parametrize(("d_um", "us", "ell", "ws"), CASES)
def test_regulatory_schemes_follow_their_guides(
    d_um: float, us: float, ell: float, ws: float
) -> None:
    """Each scheme matches its guide's equations, in the guide's units.

    The code's Brownian diffusivity is ISC3's and AERMOD's 8.09e-10 T SCF / d_p to 0.05%,
    and CALPUFF's code's own form with its constants to 0.04%.

    References
    ----------
    EPA (1995), Vol. II, Eqs. 1-80 to 1-86, pp. 1-58 to 1-61, and p. 1-63; EPA (2004),
    Eqs. 2 to 5, 7 and 9; Scire, Strimaitis and Yamartino (2000), Eqs. 2-237, 2-247 and
    2-249; Exponent (2015).
    """
    rho, z0, t = 9500.0, 0.02, 280.0
    d = d_um * 1e-6
    vg = particle_properties(rho * math.pi * d**3 / 6, rho)[1]
    one = np.array([1.0])

    def ours(scheme: str) -> float:
        return float(
            regulatory_deposition_velocity(
                scheme, d * one, vg * one, us * one, ell * one, ws * one, z0, t * one
            )[0]
        )

    assert ours("isc3") == pytest.approx(
        _isc3_cgs(d_um, vg * 100, us * 100, ell, z0, t) / 100, rel=5e-4
    )
    assert ours("aermod") == pytest.approx(_aermod_si(d_um, vg, us, ell, ws, z0, t), rel=2e-4)
    assert ours("calpuff") == pytest.approx(_calpuff_si(d_um, vg, us, ell, z0), rel=5e-4)


def test_regulatory_schemes_never_below_settling_and_rise_with_u_star() -> None:
    d = SIZES_UM * 1e-6
    vg = np.array([particle_properties(9500.0 * math.pi * x**3 / 6, 9500.0)[1] for x in d])
    for scheme in REGULATORY_SCHEMES:
        args = (np.full_like(d, -50.0), np.zeros_like(d), 0.02, 285.0)
        calm = regulatory_deposition_velocity(scheme, d, vg, np.full_like(d, 0.1), *args)
        windy = regulatory_deposition_velocity(scheme, d, vg, np.full_like(d, 0.6), *args)
        assert np.all(calm >= vg), scheme
        assert np.all(windy >= calm), scheme


def test_dyer_profile_is_neutral_far_from_convection() -> None:
    """As |L| grows, the unstable resistance tends to the neutral ln(z/z0)."""
    got = _dyer_unstable(1.02, 0.02, np.array([-1e9]))[0]
    assert got == pytest.approx(math.log(1.02 / 0.02), rel=1e-6)


def test_calpuff_psi_h_as_its_code_has_it() -> None:
    ell = np.array([-10.0, -1000.0, 100.0, 5.0, 1e4, -1e4])
    psi = _calpuff_psi_h(10.0, ell)
    lr = math.log(0.01)
    expected = [math.exp(0.598), math.exp(0.598 + 0.39 * lr - 0.09 * lr**2), -0.5, -5.0, 0.0, 0.0]
    assert psi == pytest.approx(expected, rel=1e-12)


def test_isc3_adds_its_phoretic_term_and_aermod_its_convective_one() -> None:
    d, vg = np.array([0.5e-6]), np.array([1e-5])
    us, ell, z0, t = np.array([0.3]), np.array([-30.0]), 0.02, 285.0
    calm, sunny = np.array([0.0]), np.array([1.5])
    isc3 = regulatory_deposition_velocity("isc3", d, vg, us, ell, sunny, z0, t)
    assert isc3[0] == pytest.approx(
        regulatory_deposition_velocity("isc3", d, vg, us, ell, calm, z0, t)[0], rel=1e-15
    )  # ISC3 has no w* term
    still = regulatory_deposition_velocity("aermod", d, vg, us, ell, calm, z0, t)[0]
    mixed = regulatory_deposition_velocity("aermod", d, vg, us, ell, sunny, z0, t)[0]
    assert mixed > still
    assert isc3[0] - 1e-4 > 0


def test_calpuff_mixed_layer_factor() -> None:
    """Eqs. 2-232 to 2-234: D = 0.01 u* h stable, max(0.01 u* h, 0.1 w* h) unstable."""
    vd, us, h = np.array([0.01, 0.01]), np.array([0.2, 0.2]), np.array([200.0, 200.0])
    f = calpuff_mixed_layer_factor(vd, us, np.array([0.0, 1.5]), h)
    assert f == pytest.approx([0.4 / (0.4 + 0.01 * 190), 30.0 / (30.0 + 0.01 * 190)], rel=1e-12)
    assert calpuff_mixed_layer_factor(np.array([1e-12]), us[:1], np.array([0.0]), h[:1])[
        0
    ] == pytest.approx(1.0)
