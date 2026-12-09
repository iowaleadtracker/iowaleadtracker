"""Removal at the ground and by water drops.

The module computes size-resolved dry deposition after Zhang et al. (2001). The drop
collection efficiency follows Slinn (1984), Fig. 11.5. One factor of its interception term
is as given by Wang, Zhang and Moran (2014), Table 1 (see :func:`slinn_efficiency`).

References
----------
Zhang, Gong, Padro and Barrie (2001); Slinn (1984); Wang, Zhang and Moran (2014).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from .constants import K_BOLTZ, MU_AIR, MU_WATER, RHO_AIR, RHO_WATER, T_REF, VON_KARMAN, G
from .particles import _cunningham_slip_array, cunningham_slip, particle_properties

if TYPE_CHECKING:
    from .types import FloatArray


# Zhang et al. (2001) dry-deposition parameters by land use: roughness length z0 (m),
# collector radius A (m; None = smooth surface), alpha, gamma. The values come from the
# paper's Table 3 (p. 553), seasonal category 3, "late autumn after frost, no snow" (its
# Table 2), for a late-November blast. Checked against the paper on Nov. 23, 2026.
# Land-use categories: grass 6, crops 7 ("crops, mixed farming"), forest 5 ("mixed
# broadleaf and needleleaf trees"), urban 15, desert 8, water 13/14. For water, the paper
# gives z0 as a function of wind speed. The model uses a fixed calm-sea value in its place.
LAND_USE: dict[str, tuple[float, float | None, float, float]] = {
    "grass": (0.05, 5e-3, 1.2, 0.54),
    "crops": (0.02, 5e-3, 1.2, 0.54),
    "forest": (1.15, 5e-3, 0.8, 0.56),
    "urban": (1.0, 10e-3, 1.5, 0.56),
    "desert": (0.04, None, 50.0, 0.54),
    "water": (0.0002, None, 100.0, 0.50),
}

# Emerson et al. (2020), SI Appendix Table S1, "Revised". It has the same resistance
# framework and land-use table as Zhang et al. (2001). Emerson et al. refit its six
# collection-efficiency coefficients, independent of land use, to size-resolved flux
# measurements over forest, grassland and water. The terms are (the paper's Eqs. 3 to 5):
# Brownian C_B Sc^-gamma; interception C_In (d/A)^nu; impaction C_Im (St/(alpha + St))^beta.
#
# tests/test_deposition.py checks the curve against the paper's Fig. 2B. The six values and
# the use of Zhang's land-use parameters unchanged were checked against the paper and its
# SI Appendix (Table S1 and Sec. S1) on Dec. 8, 2026.
#
# The scheme moves the deposition minimum from about 1-2 um down to about 0.05 um. The
# smallest particles deposit more slowly than with Zhang. Particles from about 0.5-1 um up
# deposit faster.
EMERSON_C_B = 0.2
EMERSON_GAMMA = 2.0 / 3.0
EMERSON_C_IN = 2.5
EMERSON_NU = 0.8
EMERSON_C_IM = 0.4
EMERSON_BETA = 1.7
#: Size-resolved schemes from the 10 m wind: the default and its observational revision.
#: ``--deposition-spread`` runs the other one of this pair.
ZHANG_SCHEMES = ("zhang", "emerson")
#: The particle schemes of EPA's regulatory models ISC3, CALPUFF and AERMOD (Method 1),
#: from u*, L and w* (:func:`regulatory_deposition_velocity`), for comparison.
REGULATORY_SCHEMES = ("isc3", "calpuff", "aermod")
DEPOSITION_SCHEMES = ZHANG_SCHEMES + REGULATORY_SCHEMES
DEPOSITION_CITES = {
    "zhang": "Zhang et al. (2001)",
    "emerson": "Emerson et al. (2020)",
    "isc3": "EPA (1995), ISC3",
    "calpuff": "Scire et al. (2000), CALPUFF",
    "aermod": "EPA (2004), AERMOD Method 1",
}

# The regulatory schemes' constants, each from its own guide. Where CALPUFF's guide gives
# none, the constant comes from the code of CALPUFF 5.8.5, the version EPA approved
# (Exponent 2015). All three schemes use v_d = 1 / (r_a + r_d + r_a r_d v_g) + v_g (Slinn
# and Slinn 1980 and Pleim et al. 1984, as given by EPA 1995 and Scire et al. 2000). They
# take r_d from the Schmidt and Stokes numbers (Pleim et al. 1984, with Slinn's 1982
# impaction term, as given by EPA 1995).
# ISC3: EPA (1995), Vol. II, Sec. 1.3.2.
ISC3_Z_D_MIN = 1.0  # m, deposition reference height max(1 m, 20 z0) (p. 1-38)
ISC3_Z_D_PER_Z0 = 20.0
ISC3_BETA = 4.7  # stable r_a, Eq. 1-81 (p. 1-59), Dyer's (1974) coefficient
ISC3_L_MIN = 1.0  # m, minimum |L| for rural sites (p. 1-60)
ISC3_NU = 0.15e-4  # m2/s, "viscosity of air" in Sc and St (p. 1-60)
ISC3_PHORETIC = 1.0e-4  # m/s, the "+ 0.01 cm/s" for phoretic effects (p. 1-63)
# AERMOD Method 1: EPA (2004), Eqs. 1 to 5 and 7.
AERMOD_Z_R_ABOVE_Z0 = 1.0  # m, reference height z_r = z0 + 1 (p. 1)
AERMOD_BETA = 5.0  # stable and neutral r_a, Eq. 3a
AERMOD_CONVECTIVE = 0.24  # r_p's (1 + 0.24 w*^2 / u*^2), Eq. 4
AERMOD_NU_0 = 0.1505e-4  # m2/s at T0, Eq. 5
AERMOD_T_0 = 273.16  # K, Eq. 5
AERMOD_G = 9.80616  # m/s2, its gravity in St (p. 2); the other two use the model's 9.81
AERMOD_NU_EXPONENT = 1.772  # Eq. 5
# CALPUFF: Scire et al. (2000), Sec. 2.7, and its code (subroutines DRYI, VDP1 and VDCOMP).
CALPUFF_Z_S = 10.0  # m, z_s: the lowest grid point, at most 10 m (DRYI)
CALPUFF_NU = 0.15e-4  # m2/s, viscosity of air at 20 C (VDP1)
CALPUFF_T = 293.15  # K, temperature of the Brownian diffusivity (VDP1)
CALPUFF_NEUTRAL_L = 9990.0  # m, |L| from which psi_H = 0 (VDCOMP)
CALPUFF_RA_MIN = 1.0  # s/m (VDCOMP)
CALPUFF_K1 = 0.01  # boundary-layer diffusivity k1 u* h, Eq. 2-232 (p. 2-115)
CALPUFF_K2 = 0.1  # and k2 w* h, Eq. 2-233
# A u* below this can make the resistances infinite. This is CALPUFF's own floor (VDCOMP),
# used for all three schemes. The model's u* is above it (its wind has a floor of 0.5 m/s).
U_STAR_MIN = 1.0e-5  # m/s
DYER_GAMMA = 16.0  # unstable r_a, ISC3 Eq. 1-82 and AERMOD Eq. 3b


def schmidt_number(d_p: FloatArray, rho_p: FloatArray | float, T: float = T_REF) -> FloatArray:
    """Return the Schmidt number, the per-particle constant of Zhang's and Emerson's schemes.

    ``Sc = nu / D_B``, with the Stokes-Einstein Brownian diffusivity
    ``D_B = k T Cc / (3 pi mu d_p)``. This is the ISC3 models' ``8.09e-10 T SCF / d_p``
    (cm2/s, d_p in um) with their air viscosity. The function accepts ``rho_p`` for a
    uniform signature.

    References
    ----------
    Zhang, Gong, Padro and Barrie (2001); EPA (1995), Vol. II, Eq. 1-86, p. 1-61.
    """
    del rho_p  # the Schmidt number does not depend on density
    cc = _cunningham_slip_array(d_p)
    diff = K_BOLTZ * T * cc / (3.0 * math.pi * MU_AIR * d_p)
    out: FloatArray = (MU_AIR / RHO_AIR) / diff
    return out


def deposition_velocity(
    d_p: FloatArray,
    v_g: FloatArray,
    schmidt: FloatArray,
    u10: FloatArray,
    land_use: str,
    scheme: str = "zhang",
) -> FloatArray:
    """Return the size-resolved dry deposition velocity (m/s).

    ``v_d = v_g + 1 / (R_a + R_s)``: gravitational settling plus transfer through two
    resistances. R_a is a neutral-stability aerodynamic resistance from the 10 m wind. R_s
    is a surface resistance from Brownian diffusion, impaction and interception. Arrays
    broadcast together.

    The model's puffs also sink at ``v_g``. The ``v_g`` here removes what settles onto the
    ground. Without it, the puff's ground reflection returns that mass to the air. Thus the
    model counts settling once (Ermak 1977; see MODEL.md, Vertical).

    Parameters
    ----------
    d_p, v_g, schmidt
        Particle diameter (m), settling velocity (m/s) and Schmidt number.
    u10
        10 m wind speed, m/s (floored at 0.5).
    land_use
        Key of :data:`LAND_USE` (roughness length and collector parameters).
    scheme
        ``"zhang"`` (Zhang et al. 2001) or ``"emerson"`` (the revised collection
        efficiencies of Emerson et al. 2020, SI Table S1).

    References
    ----------
    Zhang, Gong, Padro and Barrie (2001); Emerson et al. (2020); Ermak (1977), as given
    by Lushi and Stockie (2010).
    """
    z0, A, alpha, gamma = LAND_USE[land_use]
    if scheme not in ZHANG_SCHEMES:
        raise ValueError(f"unknown deposition scheme {scheme!r}")
    emerson = scheme == "emerson"
    ustar = np.maximum(VON_KARMAN * np.maximum(u10, 0.5) / math.log(10.0 / z0), 0.01)
    r_a = math.log(10.0 / z0) / (VON_KARMAN * ustar)
    e_b = EMERSON_C_B * schmidt ** (-EMERSON_GAMMA) if emerson else schmidt ** (-gamma)
    if A is None:  # smooth surface
        st = v_g * ustar**2 / (G * MU_AIR / RHO_AIR)
        e_in: FloatArray | float = 0.0
    else:
        st = v_g * ustar / (G * A)
        e_in = EMERSON_C_IN * (d_p / A) ** EMERSON_NU if emerson else 0.5 * (d_p / A) ** 2
    if emerson:
        e_im = EMERSON_C_IM * (st / (alpha + st)) ** EMERSON_BETA
    else:
        e_im = (st / (alpha + st)) ** 2
    r1 = np.exp(-np.sqrt(st))  # fraction that sticks
    r_s = 1.0 / (3.0 * ustar * np.maximum((e_b + e_im + e_in) * r1, 1e-12))
    out: FloatArray = v_g + 1.0 / (r_a + r_s)
    return out


def _dyer_unstable(z: FloatArray | float, z0: float, ell: FloatArray) -> FloatArray:
    """Return ``ln[((s_z - 1)(s_0 + 1)) / ((s_z + 1)(s_0 - 1))]``, ``s = sqrt(1 + 16 z / |L|)``.

    This is the integrated unstable profile of ISC3's Eq. 1-82 and AERMOD's Eq. 3b. The
    function writes ``s - 1`` as ``x / (sqrt(1 + x) + 1)`` so that it keeps its digits as
    |L| grows.

    References
    ----------
    EPA (1995), Vol. II, Eq. 1-82, p. 1-59; EPA (2004), Eq. 3b.
    """
    x_z = DYER_GAMMA * z / np.abs(ell)
    x_0 = DYER_GAMMA * z0 / np.abs(ell)
    s_z, s_0 = np.sqrt(1.0 + x_z), np.sqrt(1.0 + x_0)
    out: FloatArray = np.log(
        (x_z / (s_z + 1.0)) * (s_0 + 1.0) / ((s_z + 1.0) * (x_0 / (s_0 + 1.0)))
    )
    return out


def _calpuff_psi_h(z: float, ell: FloatArray) -> FloatArray:
    """Return CALPUFF's stability term of its atmospheric resistance, Eq. 2-237 (phi_H there).

    The guide gives no formula for it. CALPUFF 5.8.5's code (subroutine VDCOMP, psih) uses:

    - ``exp(0.598 + 0.39 ln(r) - 0.090 ln(r)^2)`` with ``r = min(-z/L, 1)`` when unstable;
    - ``-5 min(z/L, 1)`` when stable;
    - 0 when |L| is 9990 m or more.

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), Eq. 2-237, p. 2-116; Exponent (2015).
    """
    neutral = np.abs(ell) >= CALPUFF_NEUTRAL_L
    ln_r = np.log(np.minimum(np.abs(z / ell), 1.0))
    unstable = np.exp(0.598 + 0.39 * ln_r - 0.090 * ln_r**2)
    stable = -5.0 * np.minimum(z / np.abs(ell), 1.0)
    out: FloatArray = np.where(neutral, 0.0, np.where(ell < 0, unstable, stable))
    return out


def regulatory_deposition_velocity(
    scheme: str,
    d_p: FloatArray,
    v_g: FloatArray,
    u_star: FloatArray,
    obukhov: FloatArray,
    w_star: FloatArray,
    z0: float,
    t_air: FloatArray | float,
) -> FloatArray:
    """Return the particles' dry deposition velocity (m/s) by ISC3's, CALPUFF's or AERMOD's scheme.

    All three use ``v_d = 1 / (r_a + r_d + r_a r_d v_g) + v_g`` (Slinn and Slinn 1980 and
    Pleim et al. 1984). The deposition-layer resistance is
    ``r_d = 1 / ((Sc^-2/3 + 10^(-3/St)) u*)`` (Pleim et al. 1984, with Slinn's 1982
    impaction term). AERMOD divides it further by ``1 + 0.24 w*^2 / u*^2``. Here
    ``Sc = nu / D_B``, ``St = v_g u*^2 / (g nu)`` and ``D_B = k T C_c / (3 pi mu d_p)``.
    ISC3's and AERMOD's guides give D_B as ``8.09e-10 T SCF / d_p`` in cm2/s. CALPUFF's
    code computes it as here.

    The schemes differ in the aerodynamic resistance r_a, its reference height and
    stability terms, nu, and the temperature of D_B. ISC3 also adds 0.01 cm/s for phoretic
    effects. The differences are:

    - ``isc3``: r_a at ``z_d = max(1 m, 20 z0)``, ``ln(z_d/z0) + 4.7 z_d/L`` when stable
      and Dyer's unstable form, with |L| at least 1 m; nu = 0.15 cm2/s; D_B at the air
      temperature.
    - ``calpuff``: r_a at z_s = 10 m, ``ln(z_s/z0) - psi_H``, at least 1 s/m
      (:func:`_calpuff_psi_h`); nu = 0.15 cm2/s; D_B at 20 C. For a puff mixed through the
      layer, the model also applies :func:`calpuff_mixed_layer_factor`.
    - ``aermod``: r_a at ``z_r = z0 + 1 m``, ``ln(z_r/z0) + 5 z_r/L`` when stable and
      Dyer's unstable form; nu from Eq. 5 at the air temperature (with the pressure at its
      reference 101.3 kPa: the model has no surface pressure); D_B at the air temperature;
      g = 9.80616 m/s2 in St, as its guide gives it.

    The settling velocity, slip correction and air viscosity are the model's
    (:mod:`dispersal.particles`). Thus the puff sinks at the v_g that it deposits with
    (Ermak 1977). The guides' Stokes v_g is the same below about 10 um and faster above,
    where drag matters. The ISC3 models' slip correction is the model's (EPA 1995,
    Eq. 1-85). The plume depletion of ISC3 and AERMOD and CALPUFF's average over a size
    distribution do not apply, because the model depletes each puff and tracks each
    particle size.

    Parameters
    ----------
    scheme
        ``"isc3"``, ``"calpuff"`` or ``"aermod"``.
    d_p, v_g
        Particle diameter (m) and settling velocity (m/s).
    u_star, obukhov, w_star
        Friction velocity (m/s), Obukhov length (m) and convective velocity (m/s), from
        the model's surface layer (:func:`dispersal.turbulence.scaling`) for all three.
    z0
        Roughness length, m.
    t_air
        Air temperature, K.

    References
    ----------
    EPA (1995), Vol. II, Sec. 1.3.2, Eqs. 1-80 to 1-86, pp. 1-58 to 1-63, and p. 1-38;
    Scire, Strimaitis and Yamartino (2000), Sec. 2.7, Eqs. 2-237, 2-247 and 2-249,
    pp. 2-116 to 2-121; Exponent (2015), subroutines DRYI, VDP1 and VDCOMP; EPA (2004),
    Eqs. 1 to 5 and 7; EPA (2026a), App. B, Table B-1; Slinn and Slinn (1980), Slinn
    (1982) and Pleim et al. (1984), as given by EPA (1995); Ermak (1977), as given by
    Lushi and Stockie (2010).
    """
    if scheme not in REGULATORY_SCHEMES:
        raise ValueError(f"unknown regulatory deposition scheme {scheme!r}")
    u_s = np.maximum(u_star, U_STAR_MIN)
    t = np.asarray(t_air, float)
    if scheme == "isc3":
        z_ref = max(ISC3_Z_D_MIN, ISC3_Z_D_PER_Z0 * z0)
        ell = np.where(obukhov < 0, -1.0, 1.0) * np.maximum(np.abs(obukhov), ISC3_L_MIN)
        stable = math.log(z_ref / z0) + ISC3_BETA * z_ref / np.abs(ell)
        r_a = np.where(ell > 0, stable, _dyer_unstable(z_ref, z0, ell)) / (VON_KARMAN * u_s)
        nu: FloatArray | float = ISC3_NU
        t_d = t
    elif scheme == "aermod":
        z_ref = z0 + AERMOD_Z_R_ABOVE_Z0
        ell = obukhov
        stable = math.log(z_ref / z0) + AERMOD_BETA * z_ref / np.abs(ell)
        r_a = np.where(ell > 0, stable, _dyer_unstable(z_ref, z0, ell)) / (VON_KARMAN * u_s)
        nu = AERMOD_NU_0 * (t / AERMOD_T_0) ** AERMOD_NU_EXPONENT
        t_d = t
    else:
        r_a = (math.log(CALPUFF_Z_S / z0) - _calpuff_psi_h(CALPUFF_Z_S, obukhov)) / (
            VON_KARMAN * u_s
        )
        r_a = np.maximum(r_a, CALPUFF_RA_MIN)
        nu = CALPUFF_NU
        t_d = np.asarray(CALPUFF_T)
    diff = K_BOLTZ * t_d * _cunningham_slip_array(d_p) / (3.0 * math.pi * MU_AIR * d_p)
    sc = nu / diff
    st = v_g * u_s**2 / ((AERMOD_G if scheme == "aermod" else G) * nu)
    # 10^(-3/St) is under 1e-300 when St < 0.01, and underflows to 0 a little below that.
    # St = 0 (no settling) gives 0.
    inertial = np.where(st > 0, 10.0 ** (-3.0 / np.where(st > 0, st, 1.0)), 0.0)
    transfer = (sc ** (-2.0 / 3.0) + inertial) * u_s
    if scheme == "aermod":
        transfer = transfer * (1.0 + AERMOD_CONVECTIVE * (w_star / u_s) ** 2)
    r_d = 1.0 / transfer
    out: FloatArray = 1.0 / (r_a + r_d + r_a * r_d * v_g) + v_g
    if scheme == "isc3":
        out = out + ISC3_PHORETIC
    return out


def calpuff_mixed_layer_factor(
    v_d: FloatArray, u_star: FloatArray, w_star: FloatArray, mixing_height: FloatArray
) -> FloatArray:
    """Return CALPUFF's ``v_d' / v_d`` for mass mixed evenly through the layer, Eq. 2-234.

    ``v_d' = D v_d / (D + v_d (h - z_s))`` is the deposition velocity of a puff mixed
    through the layer of depth h. The transfer through that layer slows it. The layer's
    eddy diffusivity is ``D = k1 u* h`` when stable and ``max(k1 u* h, k2 w* h)`` otherwise
    (Eqs. 2-232 and 2-233, k1 = 0.01, k2 = 0.1).

    CALPUFF applies the factor only to a puff uniformly mixed through the layer. Here, the
    model applies it to the share mixed evenly (:func:`dispersal.model._residual_layer_step`).
    A Gaussian puff keeps v_d (p. 2-115). ``h - z_s`` is at least 1e-5 m, as in CALPUFF's
    code.

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), Eqs. 2-231 to 2-235, p. 2-115; Exponent
    (2015), subroutine DRY.
    """
    h = mixing_height
    diff = np.where(
        w_star > 0,
        np.maximum(CALPUFF_K1 * u_star * h, CALPUFF_K2 * w_star * h),
        CALPUFF_K1 * u_star * h,
    )
    dz = np.maximum(h - CALPUFF_Z_S, 1e-5)
    out: FloatArray = diff / (diff + v_d * dz)
    return out


def slinn_efficiency(d_p: float, rho_p: float, drop_d: float, T: float = T_REF) -> float:
    """Return the collection efficiency of a falling water drop for an aerosol particle.

    The efficiency is the sum of the Brownian diffusion, interception and inertial
    impaction terms (impaction only above the critical Stokes number), capped at 1.

    A check against Slinn (1984), Fig. 11.5, p. 475, found the same items:

    - the diffusion and impaction terms;
    - the Reynolds number on the drop radius, and ``Pe = Re Sc``;
    - the Stokes number ``tau (V_t - v_p) / R`` and the critical Stokes number.

    Slinn writes the interception term ``4 phi [f + (1 + 2 Re^0.5) phi]``. Here ``f`` is the
    drop's peak internal circulation speed over its fall speed. It depends on the ratio of
    the viscosities of water and air (p. 474), but the figure leaves it general. This code
    uses ``f = mu_air / mu_water``, as Wang, Zhang and Moran (2014), Table 1, p. 802, give
    Slinn's formula. They use the same Reynolds, Schmidt and Stokes numbers. Their
    relaxation time has ``rho_p - rho_air`` where the code has ``rho_p``.

    For the lead preset's particles (9,500 kg/m3) and 0.5-2 mm drops, ``4 phi f`` is 8-28%
    of the efficiency at 0.3-1 um. It is under 0.15% at 1.5-10 um.

    Parameters
    ----------
    d_p, rho_p
        Particle diameter (m) and density (kg/m3).
    drop_d
        Drop diameter, m.
    T
        Air temperature, K.

    References
    ----------
    Slinn (1984), Fig. 11.5, p. 475, and p. 474; Wang, Zhang and Moran (2014), Table 1,
    p. 802.
    """
    _, u_t, _ = particle_properties(RHO_WATER * math.pi * drop_d**3 / 6.0, RHO_WATER)  # drop
    _, v_p, _ = particle_properties(rho_p * math.pi * d_p**3 / 6.0, rho_p)
    cc = cunningham_slip(d_p)
    diff = K_BOLTZ * T * cc / (3.0 * math.pi * MU_AIR * d_p)
    re_ = drop_d * u_t * RHO_AIR / (2.0 * MU_AIR)
    sc = MU_AIR / (RHO_AIR * diff)
    phi = d_p / drop_d
    omega = MU_WATER / MU_AIR
    tau = rho_p * d_p**2 * cc / (18.0 * MU_AIR)
    st = 2.0 * tau * (u_t - v_p) / drop_d
    s_star = (1.2 + math.log(1 + re_) / 12.0) / (1.0 + math.log(1 + re_))
    e = 4.0 / (re_ * sc) * (
        1 + 0.4 * re_**0.5 * sc ** (1 / 3) + 0.16 * re_**0.5 * sc**0.5
    ) + 4.0 * phi * (1.0 / omega + (1 + 2 * re_**0.5) * phi)
    if st > s_star:
        e += ((st - s_star) / (st - s_star + 2.0 / 3.0)) ** 1.5
    efficiency: float = min(e, 1.0)
    return efficiency


def spray_coefficient(d_p: float, rho_p: float, flux_m_s: float, drop_d: float) -> float:
    """Return the below-drop scavenging coefficient (1/s) for a water spray: ``3 J E / (2 D)``.

    ``J`` is the water flux (m/s), ``E`` is the Slinn collection efficiency and ``D`` is the
    drop diameter (m). For drops of one size, this is Slinn's scavenging rate divided by his
    rainfall rate, times ``J``. His scavenging rate, Eq. 11.29, is ``E A_x v_t N`` with
    cross-section ``A_x = pi R^2``. His rainfall rate, Eq. 11.31, is ``(4/3) pi R^3 v_t N``.

    References
    ----------
    Slinn (1984), Eqs. 11.22, 11.29 and 11.31, pp. 473-475.
    """
    return 1.5 * flux_m_s * slinn_efficiency(d_p, rho_p, drop_d) / drop_d
