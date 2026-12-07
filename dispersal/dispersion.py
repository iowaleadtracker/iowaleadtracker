"""Atmospheric dispersion: stability, puff growth and ground reflection.

Pasquill (1961) stability classes as tabulated by Turner (1970), Briggs (1973) rural
sigma curves with CALPUFF's virtual-distance growth (Scire et al. 2000), ground and
mixing-lid reflection, and the error function used to integrate Gaussians.

References
----------
Pasquill (1961); Turner (1970); Briggs (1973); Scire, Strimaitis and Yamartino (2000).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
from scipy import special

if TYPE_CHECKING:
    from .types import ArrayOrFloat, FloatArray, IntArray


# Briggs (1973) rural dispersion curves, sigma = c * x * (1 + k x)^e (x in m), for
# Pasquill classes A-F, as tabulated in Seinfeld and Pandis (2016). Checked against Briggs:
# his App. D (p. 38) gives the half-widths R, which he sets at 1.25 sigma (p. 50), so c is
# his coefficient divided by 1.25 and rounded to two decimals (class F's sz, 0.016, is
# not rounded); k and e are his.
SY_C = np.array([0.22, 0.16, 0.11, 0.08, 0.06, 0.04])


SY_K = np.full(6, 1e-4)


SY_E = np.full(6, -0.5)


SZ_C = np.array([0.20, 0.12, 0.08, 0.06, 0.03, 0.016])


SZ_K = np.array([0.0, 0.0, 2e-4, 1.5e-3, 3e-4, 3e-4])


SZ_E = np.array([0.0, 0.0, -0.5, -0.5, -1.0, -1.0])


# Wind-profile power-law exponents by class A-F: the ISC3 models' rural defaults (EPA 1995,
# User's Guide for the ISC3 Dispersion Models, Vol. II, EPA-454/B-95-003b, Sec. 1.1.3,
# p. 1-5). Used where the weather has no wind at the height wanted (MODEL.md, Model).
PROFILE_P = np.array([0.07, 0.07, 0.10, 0.15, 0.35, 0.55])


# Mixing height (m) by class A-F, used only where neither the weather model nor its stand-in
# (met.MIXING_HEIGHT_FROM) gives one. Round values assumed here, deep by day and shallow
# at night, not taken from a source.
DEFAULT_BLH = np.array([1500.0, 1200.0, 1000.0, 800.0, 400.0, 200.0])


# Once sigma_z exceeds 1.6 times the mixing height, the puff is taken as uniformly mixed
# between the ground and the lid: the ISC3 models' criterion (EPA 1995, User's Guide for
# the ISC3 Dispersion Models, Vol. II, EPA-454/B-95-003b, Sec. 1.1.6.1, Eq. 1-51, p. 1-33).
WELL_MIXED_SIGMA_Z = 1.6
# Below that, the ground factor sums images of the puff reflected between the ground and
# the lid, this many on each side. Six reach double precision (within 3e-15) all the way up
# to sigma_z = 1.6 lid; two, as before December 2026, were off by up to 0.4% there.
LID_IMAGES = 6


# Pasquill (1961) stability classes as tabulated by Turner (1970), Table 3-1, p. 6 (checked
# against the original). Rows: 10 m wind bands split at WIND_BANDS (m/s). Day columns:
# strong, moderate, slight insolation. Night columns: cloudy (>= 50 %), clear; Turner's are
# thinly overcast or >= 4/8 low cloud, and <= 3/8 cloud. Overcast skies (>= 90 % here) are
# neutral (D) day and night, as in Turner. These choices are the model's, not Turner's:
# his half classes (A-B, B-C, C-D) are resolved to the more unstable class; at night he
# gives no class below 2 m/s (p. 7: estimates there are "nearly impossible"), and E and F
# are used as for 2-3 m/s; and the day and insolation thresholds below are set on
# shortwave radiation, where Turner goes by the sun's height (strong above 60 degrees and
# slight at 15-35 degrees with clear skies, lowered by cloud) and counts the hour after
# sunrise and the hour before sunset as night (p. 6).
WIND_BANDS = [2.0, 3.0, 5.0, 6.0]


DAY_TABLE = np.array([[0, 0, 1], [0, 1, 2], [1, 1, 2], [2, 2, 3], [2, 3, 3]])


NIGHT_TABLE = np.array([[4, 5], [4, 5], [3, 4], [3, 3], [3, 3]])


DAYTIME_SW = 10.0  # W/m2: sun up (assumed here, not from Turner)


STRONG_SW = 600  # W/m2 of shortwave radiation for "strong" insolation (assumed here)


MODERATE_SW = 300  # W/m2 for "moderate" (assumed here)


NIGHT_CLOUDY = 50  # % cloud cover


OVERCAST = 90


def stability_class(u: ArrayOrFloat, sw: ArrayOrFloat, cloud: ArrayOrFloat) -> IntArray:
    """Pasquill stability class index 0..5 (A..F) from wind, sunshine and cloud.

    The screening method of Pasquill (1961) as tabulated by Turner (1970), with
    incoming shortwave radiation standing in for insolation: :data:`DAY_TABLE` by day,
    :data:`NIGHT_TABLE` by night, and neutral (D) under overcast skies.

    Parameters
    ----------
    u
        10 m wind speed, m/s.
    sw
        Incoming shortwave radiation, W/m2 (above 10 counts as day).
    cloud
        Total cloud cover, %.

    References
    ----------
    Pasquill (1961); Turner (1970), Table 3-1, p. 6.
    """
    u = np.asarray(u, float)
    sw = np.asarray(sw)
    cloud = np.asarray(cloud)
    day = sw > DAYTIME_SW
    ins = np.where(sw > STRONG_SW, 0, np.where(sw > MODERATE_SW, 1, 2))
    ub = np.digitize(u, WIND_BANDS)  # 0..4
    cls = np.where(day, DAY_TABLE[ub, ins], NIGHT_TABLE[ub, (cloud < NIGHT_CLOUDY).astype(int)])
    out: IntArray = np.where(cloud >= OVERCAST, 3, cls)
    return out


def briggs(c: ArrayOrFloat, k: ArrayOrFloat, e: ArrayOrFloat, x: ArrayOrFloat) -> FloatArray:
    """Briggs (1973) dispersion curve ``sigma = c x (1 + k x)^e`` at downwind distance x (m).

    References
    ----------
    Briggs (1973), App. D, p. 38, and p. 50 (checked against the original); Seinfeld and
    Pandis (2016).
    """
    out: FloatArray = c * x * (1.0 + k * x) ** e
    return out


def grow_sigma(
    sig: FloatArray,
    cls: IntArray,
    ds: FloatArray,
    C: FloatArray,
    K: FloatArray,
    E: FloatArray,
) -> FloatArray:
    """Advance puff sizes by travel distance ``ds`` with the virtual-distance method.

    Each puff's current sigma is matched to the distance at which the Briggs curve for
    its present stability class gives that sigma (bisection on log10 x); the puff
    then grows along that curve. Sigma never shrinks when the class changes.

    This is CALPUFF's virtual source: the distance is "defined implicitly by the
    requirement that the sigmas match those at the end of the previous step", so a
    puff's growth depends "only on the current size of the puff and not on how it
    reached that size". The ISC3 models solve the same curves for a virtual distance to
    start a source with an initial size (EPA 1995).

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), Sec. 2.2, Eqs. 2-37 and 2-38, pp. 2-23 to
    2-24; EPA (1995), Vol. II, Sec. 1.1.5.2, Eqs. 1-35 and 1-36; Briggs (1973).
    """
    c, k, e = C[cls], K[cls], E[cls]
    lo = np.full_like(sig, -3.0)
    hi = np.full_like(sig, 8.0)
    for _ in range(45):  # bisection on log10(x)
        mid = 0.5 * (lo + hi)
        below = briggs(c, k, e, 10.0**mid) < sig
        lo = np.where(below, mid, lo)
        hi = np.where(below, hi, mid)
    xv = 10.0**hi
    out: FloatArray = np.maximum(sig, briggs(c, k, e, xv + ds))
    return out


def ground_factor(h: FloatArray, sz: FloatArray, lid: FloatArray) -> FloatArray:
    """Vertical Gaussian density at the ground (1/m) for puffs at height ``h``.

    Includes the ground reflection and, under a finite mixing lid, the images reflected
    between ground and lid (``LID_IMAGES`` on each side). Once ``sz > 1.6 * lid`` the
    puff is taken as uniformly mixed, ``1 / lid``: the full image sum is then within
    7e-6 of that.

    The image sum and the switch at 1.6 are the ISC3 models' (checked against EPA 1995),
    which write the images as an infinite series and drop the lid images for classes E
    and F; here they are kept for every class. Turner (1970) gives the ground reflection
    only.

    References
    ----------
    Turner (1970), Eq. 3.1, p. 5; EPA (1995), User's Guide for the ISC3 Dispersion Models,
    Vol. II, EPA-454/B-95-003b, Sec. 1.1.6.1, Eqs. 1-50 and 1-51, pp. 1-32 to 1-33;
    Seinfeld and Pandis (2016).
    """
    out = np.zeros_like(sz)
    for n in range(-LID_IMAGES, LID_IMAGES + 1):
        if n == 0:
            out += np.exp(-0.5 * (h / sz) ** 2)
        else:
            out += np.where(np.isfinite(lid), np.exp(-0.5 * ((h + 2 * n * lid) / sz) ** 2), 0.0)
    g = 2.0 * out / (math.sqrt(2 * math.pi) * sz)
    mixed = np.isfinite(lid) & (sz > WELL_MIXED_SIGMA_Z * lid)
    result: FloatArray = np.where(mixed, 1.0 / np.where(np.isfinite(lid), lid, 1.0), g)
    return result


def ground_factor_below_lid(h: FloatArray, sz: FloatArray, lid: FloatArray) -> FloatArray:
    """Ground factor (1/m) of the part of a puff at height ``h`` below a lower ``lid``.

    When the mixing height falls below a puff's centre, the part above it is cut off (the
    residual layer), and what stays is the lower part of the ground-reflected Gaussian. Its
    density at the ground, per unit of its own mass, is the whole puff's (no lid) divided
    by the share of it below the lid, so the cut leaves the air at the ground as it was.
    At ``h = lid`` this is :func:`ground_factor` under the lid to within 1e-4 for ``sz`` up
    to half the lid, and within 4.5% up to 1.6 times it, where both switch to well mixed.
    The share is written with erfc, which keeps its digits far out in the tail, where
    erf's round to nothing.
    """
    s2 = math.sqrt(2) * sz
    share = 0.5 * (special.erfc((h - lid) / s2) - special.erfc((h + lid) / s2))
    free = ground_factor(h, sz, np.full(np.shape(sz), np.inf))
    out: FloatArray = np.where(share > 0, free / np.where(share > 0, share, 1.0), 0.0)
    return out


def erf(v: FloatArray) -> FloatArray:
    """Error function, scipy's: accurate to double precision (about 1e-16).

    NumPy has no erf of its own, and ``math.erf`` takes one number at a time. Until
    December 2026, wherever scipy wasn't installed (CI and the site build among them), the
    model used Abramowitz and Stegun's (1964) formula 7.1.26 instead: good only to 1.5e-7,
    with no correct digits for arguments near zero.

    References
    ----------
    Abramowitz and Stegun (1964), formula 7.1.26.
    """
    out: FloatArray = special.erf(v)
    return out
