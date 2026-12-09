"""Atmospheric dispersion: stability, puff growth and ground reflection.

The module has:

- Pasquill (1961) stability classes as tabulated by Turner (1970);
- Briggs (1973) rural sigma curves with CALPUFF's virtual-distance growth (Scire et al. 2000);
- ground and mixing-lid reflection;
- the error function that integrates Gaussians.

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
# Pasquill classes A-F, checked against Briggs. His App. D (p. 38) gives the half-widths R,
# which he sets at 1.25 sigma (p. 50). Thus c is his coefficient divided by 1.25 and rounded
# to two decimals (class F's sz, 0.016, is not rounded). k and e are his.
SY_C = np.array([0.22, 0.16, 0.11, 0.08, 0.06, 0.04])


SY_K = np.full(6, 1e-4)


SY_E = np.full(6, -0.5)


SZ_C = np.array([0.20, 0.12, 0.08, 0.06, 0.03, 0.016])


SZ_K = np.array([0.0, 0.0, 2e-4, 1.5e-3, 3e-4, 3e-4])


SZ_E = np.array([0.0, 0.0, -0.5, -0.5, -1.0, -1.0])


# Wind-profile power-law exponents by class A-F: the ISC3 models' rural defaults (EPA 1995,
# User's Guide for the ISC3 Dispersion Models, Vol. II, EPA-454/B-95-003b, Sec. 1.1.3,
# p. 1-5). The model uses them where the weather has no wind at the height that it needs
# (MODEL.md, Model).
PROFILE_P = np.array([0.07, 0.07, 0.10, 0.15, 0.35, 0.55])


# Mixing height (m) by class A-F, used only where neither the weather model nor its stand-in
# (met.MIXING_HEIGHT_FROM) gives one. These are round values assumed here, deep by day and
# shallow at night. They do not come from a source.
DEFAULT_BLH = np.array([1500.0, 1200.0, 1000.0, 800.0, 400.0, 200.0])


# When sigma_z exceeds 1.6 times the mixing height, the model takes the puff as uniformly
# mixed between the ground and the lid. This is the ISC3 models' criterion (EPA 1995, User's
# Guide for the ISC3 Dispersion Models, Vol. II, EPA-454/B-95-003b, Sec. 1.1.6.1, Eq. 1-51,
# p. 1-33).
WELL_MIXED_SIGMA_Z = 1.6
# Below that, the ground factor sums images of the puff reflected between the ground and
# the lid, this many on each side. Six reach double precision (within 3e-15) all the way up
# to sigma_z = 1.6 lid. Two, as before December 2026, were off by up to 0.4% there.
LID_IMAGES = 6
# matching_cut searches for a virtual cut in at most this many steps of regula falsi. The
# permit map at 9:00 needs 9 at most (2 to 9 per search).
MATCH_STEPS = 60
# matching_cut's search cannot tell apart ground factors (1/m) at or below this. Thus
# nothing can match a target there (or within rounding of it).
MATCH_FLOOR = 1e-300


# Pasquill (1961) stability classes as tabulated by Turner (1970), Table 3-1, p. 6 (checked
# against the original). Rows: 10 m wind bands split at WIND_BANDS (m/s). Day columns:
# strong, moderate, slight insolation. Night columns: cloudy (>= 50 %), clear. Turner's
# night columns are thinly overcast or >= 4/8 low cloud, and <= 3/8 cloud. Overcast skies
# (>= 90 % here) are neutral (D) day and night, as in Turner.
#
# These choices are the model's, not Turner's:
# - The model resolves his half classes (A-B, B-C, C-D) to the more unstable class.
# - At night, he gives no class below 2 m/s (p. 7: estimates there are "nearly
#   impossible"). The model uses E and F as for 2-3 m/s.
# - The model sets the day and insolation thresholds below on shortwave radiation. Turner
#   goes by the sun's height (strong above 60 degrees and slight at 15-35 degrees with
#   clear skies, lowered by cloud). He counts the hour after sunrise and the hour before
#   sunset as night (p. 6).
WIND_BANDS = [2.0, 3.0, 5.0, 6.0]


DAY_TABLE = np.array([[0, 0, 1], [0, 1, 2], [1, 1, 2], [2, 2, 3], [2, 3, 3]])


NIGHT_TABLE = np.array([[4, 5], [4, 5], [3, 4], [3, 3], [3, 3]])


DAYTIME_SW = 10.0  # W/m2: sun up (assumed here, not from Turner)


STRONG_SW = 600  # W/m2 of shortwave radiation for "strong" insolation (assumed here)


MODERATE_SW = 300  # W/m2 for "moderate" (assumed here)


NIGHT_CLOUDY = 50  # % cloud cover


OVERCAST = 90


def stability_class(u: ArrayOrFloat, sw: ArrayOrFloat, cloud: ArrayOrFloat) -> IntArray:
    """Return the Pasquill stability class index 0..5 (A..F) from wind, sunshine and cloud.

    The function uses the screening method of Pasquill (1961) as tabulated by Turner (1970).
    Incoming shortwave radiation takes the place of insolation. The function uses
    :data:`DAY_TABLE` by day, :data:`NIGHT_TABLE` by night, and neutral (D) under overcast
    skies.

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
    """Return the Briggs (1973) curve ``sigma = c x (1 + k x)^e`` at downwind distance x (m).

    References
    ----------
    Briggs (1973), App. D, p. 38, and p. 50 (checked against the original).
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

    The function matches each puff's current sigma to the distance at which the Briggs
    curve for its present stability class gives that sigma (bisection on log10 x). The puff
    then grows along that curve. Sigma never shrinks when the class changes.

    This is CALPUFF's virtual source. The distance is "defined implicitly by the
    requirement that the sigmas match those at the end of the previous step". Thus a puff's
    growth depends "only on the current size of the puff and not on how it reached that
    size". The ISC3 models solve the same curves for a virtual distance to start a source
    with an initial size (EPA 1995).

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
    """Return the vertical Gaussian density at the ground (1/m) for puffs at height ``h``.

    The density includes the ground reflection. Under a finite mixing lid, it also includes
    the images reflected between ground and lid (``LID_IMAGES`` on each side). When
    ``sz > 1.6 * lid``, the function takes the puff as uniformly mixed, ``1 / lid``. The
    full image sum is then within 7e-6 of that.

    The image sum and the switch at 1.6 are the ISC3 models' (checked against EPA 1995).
    The ISC3 models write the images as an infinite series and drop the lid images for
    classes E and F. This model keeps them for every class. Turner (1970) gives the ground
    reflection only.

    References
    ----------
    Turner (1970), Eq. 3.1, p. 5; EPA (1995), User's Guide for the ISC3 Dispersion Models,
    Vol. II, EPA-454/B-95-003b, Sec. 1.1.6.1, Eqs. 1-50 and 1-51, pp. 1-32 to 1-33.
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

    The function uses erfc on the side away from zero. Thus a sliver far out in either tail
    keeps its digits, and is not the difference of two numbers next to 1.
    """
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    up, down = lo >= 0, hi <= 0
    # both ends in the upper tail: Q(lo) - Q(hi); both in the lower: Q(-hi) - Q(-lo);
    # across zero: 1 - Q(hi) - Q(-lo), with Q(v) = erfc(v / sqrt 2) / 2
    e1 = special.erfc(np.where(up, lo, np.where(down, -hi, hi)) / math.sqrt(2))
    e2 = special.erfc(np.where(up, hi, -lo) / math.sqrt(2))
    out: FloatArray = np.where(up | down, 0.5 * (e1 - e2), 1.0 - 0.5 * (e1 + e2))
    return out


def _image_centers(h: FloatArray, ref: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Return the centers and weights of a ground-reflected puff's images under a lid ``ref``.

    The puff is at height ``h``. It reflects at the ground and, under a finite ``ref``,
    between the ground and that lid (``LID_IMAGES`` each way). The centers are
    ``+-h + 2 m ref``. Without a lid, only ``+-h`` count (weight 0 for the rest). Shapes
    (..., 2 (2 LID_IMAGES + 1)).
    """
    m = np.arange(-LID_IMAGES, LID_IMAGES + 1)
    finite = np.isfinite(ref)[..., None]
    shift = 2 * m * np.where(finite, np.asarray(ref)[..., None], 0.0)
    shift = np.where(finite, shift, 0.0)
    weight = np.where(finite | (m == 0), 1.0, 0.0)
    h = np.asarray(h)[..., None]
    centers = np.concatenate([h + shift, -h + shift], axis=-1)
    weights = np.concatenate([weight, weight], axis=-1) * np.ones_like(centers)
    return centers, weights


def share_below(top: FloatArray, h: FloatArray, sz: FloatArray, ref: FloatArray) -> FloatArray:
    """Return the share of a puff's vertical profile between the ground and ``top``.

    The profile is the puff at height ``h`` (sigma ``sz``), reflected at the ground. Under a
    finite ``ref``, it also reflects between the ground and that lid, as
    :func:`ground_factor` sums it (``top`` <= ``ref``). With ``ref`` infinite, the profile
    is the ground-reflected Gaussian.
    """
    a, w = _image_centers(h, ref)
    s = np.asarray(sz)[..., None]
    t = np.asarray(top)[..., None]
    out: FloatArray = np.sum(w * phi_between(-a / s, (t - a) / s), axis=-1)
    return out


def _wall_images(lid: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Return the offsets ``2 n lid`` of the walls' images between the ground and ``lid``.

    These are the images that a puff makes as it spreads between the walls: ``LID_IMAGES``
    each way, with weights. Under no lid (inf), only the puff itself counts. Shapes
    (..., 2 LID_IMAGES + 1).
    """
    n = np.arange(-LID_IMAGES, LID_IMAGES + 1)
    lid = np.asarray(lid, float)[..., None]
    finite = np.isfinite(lid)
    c = np.where(finite, 2 * n * np.where(finite, lid, 0.0), 0.0)
    weight = np.where(finite | (n == 0), 1.0, 0.0) * np.ones_like(c)
    return c, weight


def ground_factor_cut(
    h: FloatArray,
    sz: FloatArray,
    sz_cut: FloatArray,
    ref: FloatArray,
    top: FloatArray,
    lid: FloatArray,
) -> FloatArray:
    """Return the ground factor (1/m) of a puff whose top was cut off, as it spread since then.

    At the cut (sigma_z ``sz_cut``), the puff's profile lost everything above ``top``. This
    profile is the one that :func:`share_below` describes for ``ref`` (the lid it was
    under, or none). After the cut, it spread by ``w = sqrt(sz^2 - sz_cut^2)`` between the
    ground and the lid ``lid`` (>= ``top``). Both of these reflect.

    The result is the heat equation's exact solution for this start: each image of the
    start, cut at ``top``, convolved with the walls' images. Every term is a Gaussian times
    the share of a narrower Gaussian on ``[0, top]``.

    Exactly at the cut, the factor is the profile's density at the ground divided by its
    share below ``top`` (the cut leaves the air at the ground as it was). As ``w`` grows, it
    tends to the image sum under ``lid`` (:func:`ground_factor`) and to ``1/lid``. With
    nothing cut off (``top = ref = lid``), it is the image sum exactly.

    When ``w > 1.6 lid``, the factor is ``1/lid``. The result is the image sum of width
    ``w`` from each height in the start, averaged over the start. Each of those sums is
    then within 7e-6 of ``1/lid`` (:func:`ground_factor`). If the switch used ``sz``
    instead, the factor can jump by up to 15% for a puff cut just under the switch. The
    part of that puff below the cut is not yet even.
    """
    a, wt = _image_centers(h, ref)  # (..., K): the start's images
    c, cw = _wall_images(lid)  # (..., N): the walls' images
    s = np.asarray(sz)[..., None, None]
    sc = np.asarray(sz_cut)[..., None, None]
    w2 = np.maximum(s**2 - sc**2, 1e-24 * s**2)
    aa = a[..., :, None]
    cc = c[..., None, :]
    mu = (aa * w2 + cc * sc**2) / s**2
    tau = sc * np.sqrt(w2) / s
    dens = np.exp(-0.5 * ((aa - cc) / s) ** 2) / (math.sqrt(2 * math.pi) * s)
    inside = phi_between(-mu / tau, (np.asarray(top)[..., None, None] - mu) / tau)
    total = np.sum(wt[..., :, None] * cw[..., None, :] * dens * inside, axis=(-2, -1))
    kept = share_below(top, h, sz_cut, ref)
    g = 2.0 * total / np.where(kept > 0, kept, 1.0)
    mixed = spread_since_cut(sz, sz_cut) > WELL_MIXED_SIGMA_Z * np.asarray(lid)
    out: FloatArray = np.where(mixed, 1.0 / np.asarray(lid), np.where(kept > 0, g, 0.0))
    return out


def spread_since_cut(sz: FloatArray, sz_cut: FloatArray) -> FloatArray:
    """Return how far a puff cut at sigma_z ``sz_cut`` spread since then, m: sqrt(sz² - sz_cut²)."""
    out: FloatArray = np.sqrt(np.maximum(np.asarray(sz) ** 2 - np.asarray(sz_cut) ** 2, 0.0))
    return out


# Gauss-Legendre nodes for _spread_shares, per piece of the start it integrates over
_GL_NODES, _GL_WEIGHTS = np.polynomial.legendre.leggauss(24)


def _spread_shares(
    new_top: FloatArray,
    h: FloatArray,
    sz: FloatArray,
    sz_cut: FloatArray,
    ref: FloatArray,
    top: FloatArray,
    lid: FloatArray,
) -> tuple[FloatArray, FloatArray]:
    """Return the shares below and above ``new_top`` of a cut puff's profile after it spread.

    :func:`share_below_cut` and :func:`share_above_cut` give the two shares. The function
    calculates each share directly, not as 1 minus the other. Thus a share far out in a
    tail keeps its digits.

    A part of the start at height x ends below (or above) ``new_top`` with the probability
    that the walls' images give. Thus each share is that probability averaged over the
    start. Nothing from below ``new_top - 9 w`` (``x0``) reaches above ``new_top``. Thus the
    start below ``x0`` counts in full in the share below (:func:`share_below`). Above
    ``x0``, the function integrates over x, with 24 Gauss-Legendre nodes in each of five
    pieces. The pieces split around the start's peak, at ``new_top`` and at 9 w above it.

    When the spread is more than 1.6 times ``lid``, :func:`ground_factor_cut` takes the
    profile as mixed evenly up to ``lid``. The shares are then ``new_top / lid`` and the
    rest. Thus the shares and the ground factor describe one profile.
    """
    h, sz, sz_cut, ref, top, lid, new_top = (
        np.asarray(v, float) for v in (h, sz, sz_cut, ref, top, lid, new_top)
    )
    w = np.maximum(spread_since_cut(sz, sz_cut), 1e-12 * sz)
    x0 = np.minimum(np.maximum(new_top - 9.0 * w, 0.0), top)
    x1 = np.maximum(top, x0)
    ends = [x0, new_top, new_top + 9.0 * w, h - 6.0 * sz_cut, h + 6.0 * sz_cut, x1]
    cuts = np.sort(np.stack([np.clip(e, x0, x1) for e in ends], axis=-1), axis=-1)
    mid, half = 0.5 * (cuts[..., 1:] + cuts[..., :-1]), 0.5 * (cuts[..., 1:] - cuts[..., :-1])
    x = (mid[..., None] + half[..., None] * _GL_NODES).reshape(*mid.shape[:-1], -1)
    weight = (half[..., None] * _GL_WEIGHTS).reshape(*mid.shape[:-1], -1)
    a, wt = _image_centers(h, ref)
    start = np.sum(
        wt[..., None, :]
        * np.exp(-0.5 * ((x[..., :, None] - a[..., None, :]) / sz_cut[..., None, None]) ** 2),
        axis=-1,
    ) / (math.sqrt(2 * math.pi) * sz_cut[..., None])
    c, cw = _wall_images(lid)
    xx, cc, ww = x[..., :, None], c[..., None, :], w[..., None, None]
    t, ll = new_top[..., None, None], lid[..., None, None]
    # each image of x, reflected at the ground (+x) and as -x, between the walls
    up = phi_between((t - xx - cc) / ww, (ll - xx - cc) / ww)
    up += phi_between((t + xx - cc) / ww, (ll + xx - cc) / ww)
    down = phi_between((-xx - cc) / ww, (t - xx - cc) / ww)
    down += phi_between((xx - cc) / ww, (t + xx - cc) / ww)
    reach_up = np.sum(cw[..., None, :] * up, axis=-1)
    reach_down = np.sum(cw[..., None, :] * down, axis=-1)
    kept = share_below(top, h, sz_cut, ref)
    norm = np.where(kept > 0, kept, 1.0)
    above = np.sum(weight * start * reach_up, axis=-1) / norm
    below = (share_below(x0, h, sz_cut, ref) + np.sum(weight * start * reach_down, axis=-1)) / norm
    mixed = spread_since_cut(sz, sz_cut) > WELL_MIXED_SIGMA_Z * lid
    even = np.clip(new_top / lid, 0.0, 1.0)
    below = np.where(mixed, even, np.clip(below, 0.0, 1.0))
    above = np.where(mixed, 1.0 - even, np.clip(above, 0.0, 1.0))
    return below, above


def share_below_cut(
    new_top: FloatArray,
    h: FloatArray,
    sz: FloatArray,
    sz_cut: FloatArray,
    ref: FloatArray,
    top: FloatArray,
    lid: FloatArray,
) -> FloatArray:
    """Return the share below ``new_top`` of a cut puff's profile after it spread.

    The profile is :func:`ground_factor_cut`'s. The start is the profile that
    :func:`share_below` describes, cut off above ``top``. It spread by ``w`` between the
    ground and ``lid``. :func:`_spread_shares` gives the method. Up to the spread at which
    the puff counts as mixed (1.6 times the lid), the result agrees with adaptive
    quadrature to 1e-10 of the puff, and to 1e-6 of itself far out in the tail
    (tests/test_dispersion.py).
    """
    return _spread_shares(new_top, h, sz, sz_cut, ref, top, lid)[0]


def share_above_cut(
    new_top: FloatArray,
    h: FloatArray,
    sz: FloatArray,
    sz_cut: FloatArray,
    ref: FloatArray,
    top: FloatArray,
    lid: FloatArray,
) -> FloatArray:
    """Return the share above ``new_top`` (below ``lid``) of a cut puff's profile after it spread.

    The profile is :func:`ground_factor_cut`'s (see :func:`share_below_cut`). Up to the
    spread at which the puff counts as mixed (1.6 times the lid), the result agrees with
    adaptive quadrature to 1e-10 of the puff (tests/test_dispersion.py). Past that spread,
    the share is ``(lid - new_top) / lid``, as for a puff mixed evenly.
    """
    return _spread_shares(new_top, h, sz, sz_cut, ref, top, lid)[1]


def _require(*, ok: bool | np.bool_, what: str) -> None:
    """Raise :class:`FloatingPointError` for :func:`matching_cut` unless ``ok``."""
    if not ok:
        msg = f"matching_cut: {what}"
        raise FloatingPointError(msg)


def matching_cut(
    h: FloatArray,
    sz: FloatArray,
    sz_cut: FloatArray,
    ref: FloatArray,
    last_lid: FloatArray,
    top_max: FloatArray,
    lid: FloatArray,
    target: FloatArray,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Find a virtual cut (its height, sigma_z and lid then) with the ground factor ``target``.

    After its last cut (at sigma_z ``sz_cut``, under ``ref``), a puff spreads under
    ``last_lid``. If the model cuts it again, no single cut describes its profile. The
    function describes what stays below the new cut as one cut. This is the profile that
    :func:`share_below` gives for some lid, cut at some height when its sigma_z had some
    value. That profile then spread to ``sz`` under ``lid`` (:func:`ground_factor_cut`).
    The function chooses it to give the ground factor that the cut leaves.

    The choice runs along one path, and the function takes the first match on it. Thus a
    small cut changes the description a little. The path has four legs:

    1. the last cut, lower than ``top_max`` (the lower the cut, the nearer the ground what
       is left): the shape it had, with less on top;
    2. cut at ``top_max``, with its sigma_z from the last cut's up to ``sz``: less and less
       spread since, for what was just cut off sharply;
    3. cut at ``top_max`` just now, reflected under a lid that moves from ``ref`` to
       ``last_lid`` (evenly in 1/lid): the profile as the last lid folded it;
    4. that, lower than ``top_max``.

    This is the virtual-source idea that the puff's growth uses (Scire et al. 2000,
    Sec. 2.2). The profile's further spread depends on where it is now, not on how it got
    there.

    The function searches each leg in 8 steps, then by regula falsi to 1e-13 of the ground
    factor (or to ``MATCH_STEPS`` steps). The cuts go down as low as the profile reaches
    (25 sigma_z below its center, or ``top_max`` if that is lower). For a target off the
    path, the function takes the point searched that comes nearest.

    A target at or below 1e-300 (a puff far above the ground for its sigma_z) gives nothing
    to match. Any cut leaves the puff's air at the ground as it was, nil. Also, the point on
    the path where a ground factor falls through 1e-300 says little about how the profile
    will spread. The function describes such a puff as the Gaussian it is, reflected at the
    ground only and cut at ``top_max`` now, as a puff is at its release. It uses no lid
    image there, because a lid image folds back below the cut what the last lid already cut
    off, when that lid is below the puff's center.

    The function returns the height of the cut, its sigma_z and its lid (inf for no lid).

    An earlier version, never on the site, counted two ground factors below 1e-300 as a
    match, at the first point searched. Its lowest cut searched was at most half
    ``top_max``, which could be tens of sigma_z below the center. Thus it could describe a
    puff far above the ground as cut where it keeps nothing. The puff's air at the ground
    then stayed zero until it filled the layer.

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), Sec. 2.2, the virtual source.
    """
    h, sz, sz_cut, ref, last_lid, top_max, lid, target = (
        np.asarray(v, float) for v in (h, sz, sz_cut, ref, last_lid, top_max, lid, target)
    )
    _require(ok=np.isfinite(target).all(), what="a target ground factor is not finite")
    _require(ok=np.isfinite(h).all(), what="a puff's height is not finite")
    lo_old, lo_now = (np.log(np.clip(h - 25.0 * w, 1e-6 * top_max, top_max)) for w in (sz_cut, sz))
    hi, inv_old, inv_last = np.log(top_max), 1.0 / ref, 1.0 / last_lid

    def at(s: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Return the cut (log height, sigma_z, lid) at a point 0..4 along the path."""
        s = np.asarray(s, float)

        def leg(i: int) -> FloatArray:
            out: FloatArray = np.clip(s - i, 0.0, 1.0)
            return out

        log_top = np.where(
            s < 1,
            lo_old[..., None] + leg(0) * (hi - lo_old)[..., None],
            hi[..., None] + leg(3) * (lo_now - hi)[..., None],
        )
        g = sz_cut[..., None] + leg(1) * (sz - sz_cut)[..., None]
        inv = inv_old[..., None] + leg(2) * (inv_last - inv_old)[..., None]
        with np.errstate(divide="ignore"):
            r = np.where(inv > 0, 1.0 / np.where(inv > 0, inv, 1.0), np.inf)
        return log_top, g, r

    def miss(s: FloatArray) -> FloatArray:
        log_top, g, r = at(s)
        f = ground_factor_cut(h[..., None], sz[..., None], g, r, np.exp(log_top), lid[..., None])
        _require(ok=not np.isnan(f).any(), what="a ground factor on the path is not a number")
        t = target[..., None]
        out: FloatArray = np.log(np.maximum(f, MATCH_FLOOR) / np.maximum(t, MATCH_FLOOR))
        return out

    grid = np.linspace(0.0, 4.0, 33)
    m = miss(np.broadcast_to(grid, (*h.shape, grid.size)))
    # a match at a point searched (to rounding), or between two
    hit = np.abs(m) <= 1e-12
    change = (m[..., :-1] * m[..., 1:] <= 0) | hit[..., :-1]
    found = change.any(axis=-1)
    first = np.argmax(change, axis=-1)
    on_point = np.take_along_axis(hit, first[..., None], axis=-1)[..., 0]
    a, b = grid[first], grid[first + 1]
    m_a = np.take_along_axis(m, first[..., None], axis=-1)[..., 0]
    m_b = np.take_along_axis(m, first[..., None] + 1, axis=-1)[..., 0]
    # nothing to match (see above), and no point searched taken as a hit for it
    blind = target <= MATCH_FLOOR * (1.0 + 1e-6)
    # regula falsi, Illinois variant: the root stays between a and b. The search halves the
    # value at an end that it kept twice, so that it does not close in from one side only.
    done = ~found | on_point | blind
    for _ in range(MATCH_STEPS):
        done |= (np.abs(m_b) <= 1e-13) | (np.abs(b - a) <= 1e-13)
        if done.all():
            break
        slope = m_b - m_a
        c = np.where(slope != 0, b - m_b * (b - a) / np.where(slope != 0, slope, 1.0), b)
        c = np.clip(c, np.minimum(a, b), np.maximum(a, b))
        m_c = miss(c[..., None])[..., 0]
        cross = m_c * m_b < 0
        a = np.where(done, a, np.where(cross, b, a))
        m_a = np.where(done, m_a, np.where(cross, m_b, 0.5 * m_a))
        b = np.where(done, b, c)
        m_b = np.where(done, m_b, m_c)
    nearest = grid[np.argmin(np.abs(m), axis=-1)]
    s = np.where(found, np.where(on_point, grid[first], b), nearest)
    log_top, g, r = at(s[..., None])
    top = np.where(blind, top_max, np.minimum(np.exp(log_top[..., 0]), top_max))
    return top, np.where(blind, sz, g[..., 0]), np.where(blind, np.inf, r[..., 0])


def erf(v: FloatArray) -> FloatArray:
    """Return scipy's error function, accurate to double precision (about 1e-16).

    NumPy has no erf of its own, and ``math.erf`` takes one number at a time. Until
    December 2026, the model used Abramowitz and Stegun's (1964) formula 7.1.26 wherever
    scipy was not installed (CI and the site build among them). That formula is good only to
    1.5e-7, with no correct digits for arguments near zero.

    References
    ----------
    Abramowitz and Stegun (1964), formula 7.1.26.
    """
    out: FloatArray = special.erf(v)
    return out
