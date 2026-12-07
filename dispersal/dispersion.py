"""Atmospheric dispersion: stability, puff growth and ground reflection.

Pasquill (1961) stability classes as tabulated by Turner (1970), Briggs (1973) rural
sigma curves with virtual-distance growth, ground and mixing-lid reflection, and the
error function used to integrate Gaussians.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
from scipy import special

if TYPE_CHECKING:
    from .types import ArrayOrFloat, FloatArray, IntArray


# Briggs (1973) rural dispersion curves, sigma = c * x * (1 + k x)^e (x in m), for
# Pasquill classes A-F, as tabulated in Seinfeld and Pandis (2016).
SY_C = np.array([0.22, 0.16, 0.11, 0.08, 0.06, 0.04])


SY_K = np.full(6, 1e-4)


SY_E = np.full(6, -0.5)


SZ_C = np.array([0.20, 0.12, 0.08, 0.06, 0.03, 0.016])


SZ_K = np.array([0.0, 0.0, 2e-4, 1.5e-3, 3e-4, 3e-4])


SZ_E = np.array([0.0, 0.0, -0.5, -0.5, -1.0, -1.0])


# Wind-profile power-law exponents (rural) and fallback mixing heights by class.
PROFILE_P = np.array([0.07, 0.07, 0.10, 0.15, 0.35, 0.55])


DEFAULT_BLH = np.array([1500.0, 1200.0, 1000.0, 800.0, 400.0, 200.0])


# Once sigma_z exceeds 1.6 times the mixing height, the puff is taken as uniformly mixed
# between the ground and the lid (a standard screening-model criterion).
WELL_MIXED_SIGMA_Z = 1.6
# Below that, the ground factor sums images of the puff reflected between the ground and
# the lid, this many on each side. Six reach double precision (within 3e-15) all the way up
# to sigma_z = 1.6 lid; two, as before December 2026, were off by up to 0.4% there.
LID_IMAGES = 6


# Pasquill (1961) stability classes as tabulated by Turner (1970). Rows: 10 m wind bands
# split at WIND_BANDS (m/s). Day columns: strong, moderate, slight insolation. Night
# columns: cloudy (>= 50 %), clear. Turner's half classes (A-B, B-C, C-D) are resolved here
# to the more unstable class. Overcast skies (>= 90 %) are neutral (D) day and night.
WIND_BANDS = [2.0, 3.0, 5.0, 6.0]


DAY_TABLE = np.array([[0, 0, 1], [0, 1, 2], [1, 1, 2], [2, 2, 3], [2, 3, 3]])


NIGHT_TABLE = np.array([[4, 5], [4, 5], [3, 4], [3, 3], [3, 3]])


DAYTIME_SW = 10.0  # W/m2: sun up


STRONG_SW = 600  # W/m2 of shortwave radiation for "strong" insolation


MODERATE_SW = 300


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
    Pasquill (1961); Turner (1970).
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
    Briggs (1973); Seinfeld and Pandis (2016).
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

    References
    ----------
    Turner (1970); Seinfeld and Pandis (2016).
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


def phi_between(lo: FloatArray, hi: FloatArray) -> FloatArray:
    """Return the standard normal probability between ``lo`` and ``hi`` (lo <= hi).

    Written with erfc on the side away from zero, so a sliver far out in either tail keeps
    its digits instead of being the difference of two numbers next to 1.
    """
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    up, down = lo >= 0, hi <= 0
    # both ends in the upper tail: Q(lo) - Q(hi); both in the lower: Q(-hi) - Q(-lo);
    # across zero: 1 - Q(hi) - Q(-lo), with Q(v) = erfc(v / sqrt 2) / 2
    e1 = special.erfc(np.where(up, lo, np.where(down, -hi, hi)) / math.sqrt(2))
    e2 = special.erfc(np.where(up, hi, -lo) / math.sqrt(2))
    out: FloatArray = np.where(up | down, 0.5 * (e1 - e2), 1.0 - 0.5 * (e1 + e2))
    return out


def _image_centres(h: FloatArray, ref: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Centres and weights of a ground-reflected puff's images under a lid ``ref``.

    A puff at height ``h`` reflected at the ground and, under a finite ``ref``, between the
    ground and that lid (``LID_IMAGES`` each way): centres ``+-h + 2 m ref``. Without a lid
    only ``+-h`` count (weight 0 for the rest). Shapes (..., 2 (2 LID_IMAGES + 1)).
    """
    m = np.arange(-LID_IMAGES, LID_IMAGES + 1)
    finite = np.isfinite(ref)[..., None]
    shift = 2 * m * np.where(finite, np.asarray(ref)[..., None], 0.0)
    shift = np.where(finite, shift, 0.0)
    weight = np.where(finite | (m == 0), 1.0, 0.0)
    h = np.asarray(h)[..., None]
    centres = np.concatenate([h + shift, -h + shift], axis=-1)
    weights = np.concatenate([weight, weight], axis=-1) * np.ones_like(centres)
    return centres, weights


def share_below(top: FloatArray, h: FloatArray, sz: FloatArray, ref: FloatArray) -> FloatArray:
    """Share of a puff's vertical profile between the ground and ``top``.

    The profile is the puff at height ``h`` (sigma ``sz``) reflected at the ground and,
    under a finite ``ref``, between the ground and that lid, as :func:`ground_factor` sums
    it (``top`` <= ``ref``); with ``ref`` infinite, the ground-reflected Gaussian.
    """
    a, w = _image_centres(h, ref)
    s = np.asarray(sz)[..., None]
    t = np.asarray(top)[..., None]
    out: FloatArray = np.sum(w * phi_between(-a / s, (t - a) / s), axis=-1)
    return out


def ground_factor_cut(
    h: FloatArray,
    sz: FloatArray,
    sz_cut: FloatArray,
    ref: FloatArray,
    top: FloatArray,
    lid: FloatArray,
) -> FloatArray:
    """Ground factor (1/m) of a puff whose top was cut off, as it has spread since.

    At the cut (sigma_z ``sz_cut``), the puff's profile, the one :func:`share_below`
    describes for ``ref`` (the lid it was under, or none), lost everything above ``top``.
    Since then it has spread by ``w = sqrt(sz^2 - sz_cut^2)`` between the ground and the
    lid ``lid`` (>= ``top``), both of which reflect. That is the heat equation's exact
    solution for this start: each image of the start, cut at ``top``, convolved with the
    walls' images. Every term is a Gaussian times the share of a narrower Gaussian on
    ``[0, top]``. Right at the cut it is the profile's density at the ground divided by
    its share below ``top`` (the cut leaves the air at the ground as it was); as ``w``
    grows it tends to the image sum under ``lid`` (:func:`ground_factor`) and to
    ``1/lid``; with nothing cut off (``top = ref = lid``) it is the image sum exactly.
    Once ``w > 1.6 lid`` it is ``1/lid``: the result is the image sum of width ``w`` from
    each height in the start, averaged over the start, and each of those is then within
    7e-6 of ``1/lid`` (:func:`ground_factor`). Switching on ``sz`` instead would jump by up
    to 15% for a puff cut just under the switch, whose part below the cut isn't even yet.
    """
    a, wt = _image_centres(h, ref)  # (..., K): the start's images
    n = np.arange(-LID_IMAGES, LID_IMAGES + 1)
    c = 2 * n * np.asarray(lid)[..., None]  # (..., N): the walls' images
    s = np.asarray(sz)[..., None, None]
    sc = np.asarray(sz_cut)[..., None, None]
    w2 = np.maximum(s**2 - sc**2, 1e-24 * s**2)
    aa = a[..., :, None]
    cc = c[..., None, :]
    mu = (aa * w2 + cc * sc**2) / s**2
    tau = sc * np.sqrt(w2) / s
    dens = np.exp(-0.5 * ((aa - cc) / s) ** 2) / (math.sqrt(2 * math.pi) * s)
    inside = phi_between(-mu / tau, (np.asarray(top)[..., None, None] - mu) / tau)
    total = np.sum(wt[..., :, None] * dens * inside, axis=(-2, -1))
    kept = share_below(top, h, sz_cut, ref)
    g = 2.0 * total / np.where(kept > 0, kept, 1.0)
    mixed = spread_since_cut(sz, sz_cut) > WELL_MIXED_SIGMA_Z * np.asarray(lid)
    out: FloatArray = np.where(mixed, 1.0 / np.asarray(lid), np.where(kept > 0, g, 0.0))
    return out


def spread_since_cut(sz: FloatArray, sz_cut: FloatArray) -> FloatArray:
    """Return how far a puff cut at sigma_z ``sz_cut`` has spread since, m: sqrt(sz² - sz_cut²)."""
    out: FloatArray = np.sqrt(np.maximum(np.asarray(sz) ** 2 - np.asarray(sz_cut) ** 2, 0.0))
    return out


def erf(v: FloatArray) -> FloatArray:
    """Error function, scipy's: accurate to double precision (about 1e-16).

    NumPy has no erf of its own, and ``math.erf`` takes one number at a time. Until
    December 2026, wherever scipy wasn't installed (CI and the site build among them), the
    model used Abramowitz and Stegun's (1964) formula 7.1.26 instead: good only to 1.5e-7,
    with no correct digits for arguments near zero.
    """
    out: FloatArray = special.erf(v)
    return out
