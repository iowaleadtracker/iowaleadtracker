"""Puffs across, particles up and down: HYSPLIT's hybrid of the two (``--vertical particles``).

HYSPLIT can carry a release as particles in the vertical that are each a Gaussian puff in
the horizontal (Draxler and Hess 1997, sec. 4.5 to 4.7). Each puff of this model is cut
into ``--particles-per-puff`` such particles. Each moves with the wind at its own height,
and up and down with HYSPLIT's turbulent velocity: a Langevin equation in the velocity
scaled by the local sigma_w (Eq. 57), with the Kantha and Clayson (2000) variances HYSPLIT
uses by default (Eqs. 61 to 73), HYSPLIT's vertical Lagrangian time scales and least
mixing depth (User's Guide S625), its step rule (Eqs. 54 and 55), full reflection at the
ground and the model top, and the mixed layer's top as a lid to the turbulence (but not
to settling). There is no residual-layer bookkeeping: particles the lid falls below are
simply above it, in the weak turbulence of the free air, until it rises past them again.
The air at the ground is the mass of the particles in the bottom ``--particle-layer``
meters over that depth (Eq. 86), a layer mean, not the air at the ground itself; dry
deposition takes mass from the particles in the surface layer at v_d over its depth
(Eqs. 88 and 94).

Where HYSPLIT's documents are silent or this mode differs from HYSPLIT, the choices are:

- The turbulence is integrated in steps short against both T_L and the variance's
  gradient, so it mixes as sigma_w^2 T_L (:func:`turbulence_step_length`). HYSPLIT's
  advection step is 1 to 60 minutes, set each hour from the fastest transport speed and
  the grid spacing (Eq. 20; User's Guide S610, DELT and TRATIO). The memo sets its
  particles' step from the vertical grid spacing (Eqs. 54 and 55), and the User's Guide
  names a separate "dispersion time step" (S640, KRAND) that it ties to T_L only in the
  STILT scheme (TLFRAC, 0.1). Neither says whether the default scheme keeps that step
  short against T_L. The memo says its time scales give "a random walk (R~0) vertical
  dispersion for most of the longer time steps", and a random walk in steps of length dt
  mixes as sigma_w^2 dt / 2: with T_L 5 s, a 60 s step mixes six times faster than
  sigma_w^2 T_L, so in stable and neutral air HYSPLIT may mix the layer faster than this
  mode does.
- A boundary layer with L >= 0 (stable or neutral) takes the stable time scale, 5 s.
- sigma_w has a floor, and above the lid is that floor with the stable time scale: the
  floor is the puff model's least sigma_w for the class
  (``turbulence.SIGMA_W_MIN``); the memo states none.
- Settling acts in each turbulence step, before the turbulence, reflected at the ground;
  the memo applies it "to the pollutant's vertical position each time step" without the
  order.
- Each particle's sigma_y grows as its puff's would (Briggs or the turbulence spread),
  not by Eq. 80; particles move with the model's horizontal wind at their height, one
  forward step at a time, without Eqs. 18 and 19's averaging or vertical motion; puffs
  don't split across.
- Rain removes lead at every height, as in the puff model, with no cloud layer
  (Eqs. 95 to 97 are not used).
- z/L is kept within -2 to 10 at the surface layer's top, as in Eq. 25, for the variances.
- Particles of one puff close together are laid on the map as one Gaussian
  (:func:`merge_records`); HYSPLIT lays each down.

References
----------
Draxler and Hess (1997), Description of the HYSPLIT_4 modeling system, NOAA Tech. Memo.
ERL ARL-224, rev. 2014; NOAA ARL (2025), HYSPLIT User's Guide, version 5.4, S610,
S625 and S640; Kantha and Clayson (2000), as given by Draxler and Hess (1997); Wilson,
Legg and Thomson (1983), as given by Draxler and Hess (1997).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from .constants import R_EARTH
from .deposition import schmidt_number
from .dispersion import SY_C, SY_E, SY_K, grow_sigma
from .met import WindColumn
from .turbulence import AVERAGING_DEFAULT_MIN, SIGMA_V_MIN_DEFAULT, SIGMA_W_MIN, sigma_vw
from .turbulence import grow as turbulent_grow

if TYPE_CHECKING:
    import argparse
    from collections.abc import Sequence

    from .met import MetField
    from .types import Bin, BoolArray, FloatArray, IntArray, Json, Record

#: ``--vertical``: ``puff`` (the default), each puff Gaussian in the vertical; or
#: ``particles``, HYSPLIT's particles in the vertical (:func:`run_particles`).
VERTICALS = ("puff", "particles")
#: ``--particles-per-puff`` and ``--particle-layer`` (m) defaults.
PARTICLES_PER_PUFF = 1000
PARTICLE_LAYER = 10.0
# HYSPLIT's defaults (User's Guide S625): the vertical Lagrangian time scales (s) in an
# unstable (VSCALEU) and a stable (VSCALES) boundary layer, and the least mixing depth (m,
# KMIX0).
TL_UNSTABLE = 200.0
TL_STABLE = 5.0
MIN_MIXING_DEPTH = 150.0
# Kantha and Clayson's ratio of the heat flux at the inversion to that at the surface,
# "assumed to be constant at about 0.2" (Draxler and Hess 1997, Eq. 71).
KC_FLUX_RATIO = 0.2
# The variances' surface layer is the bottom tenth of the boundary layer, where HYSPLIT's
# diffusivities switch to their surface form (Draxler and Hess 1997, Eqs. 41 and 42; the
# memo doesn't say where Eqs. 64 and 73 take over).
SURFACE_LAYER = 0.1
# HYSPLIT's surface layer, "usually defined internally to the model as the second
# meteorological data level" (Draxler and Hess 1997, sec. 5.2), at 75 m on its default
# levels (its Eq. 2); m. Dry deposition takes mass from the particles in it, and z/L at
# its top is kept within -2 to 10 (Eq. 25).
DEPOSITION_LAYER = 75.0
ZL_MIN, ZL_MAX = -2.0, 10.0
# The heights (fractions of the mixing depth) where the variances are worked out; sigma_w
# is linear between them, as HYSPLIT's is between its weather's levels, so its gradient
# (Eq. 57's drift) is defined everywhere, and their spacing is Eq. 55's grid spacing.
PROFILE_ETA = np.array([0.0, 0.025, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
# HYSPLIT's model top (m), where particles reflect too (CONTROL's default 10000 m).
MODEL_TOP = 10000.0
# Two limits on the turbulence step besides Eq. 55's. At most this share of T_L: the
# memo's particles grow as dsigma_z^2/dt = 2 sigma_w^2 T_L (its Eq. 79) only for steps
# short against T_L; a step of half T_L spreads them 2% faster, one of T_L 8%, and one
# of 60 s with T_L 5 s six times (a random walk, sigma_w dt a step), and in long steps the
# drift no longer keeps them well mixed. And at most this share of 1/|dsigma_w/dz|, so
# sigma_w changes by at most a few percent of itself within a step, near the ground and
# under the lid where it changes fastest. Both were set by the well-mixed test
# (tests/test_vertical_options.py).
STEP_TL_SHARE = 0.5
STEP_GRADIENT = 0.05
# The shortest turbulence step, s: a guard on the run time. Eq. 55 asks for less near the
# ground of a shallow convective layer (0.035 s at the bottom of a 150 m one, sigma_w
# 0.5 m/s), the gradient limit where sigma_w changes by more than 0.5 m/s a meter; the
# well-mixed tests pass with it.
DT_MIN = 0.1
# Transport heights stop here, m, as in ``model.TRANSPORT_TOP``.
TRANSPORT_TOP = 3000.0
# The map lays each particle near the ground down as its puff (HYSPLIT's Gaussian in the
# horizontal); a step's particles of one puff that lie within this share of their
# smallest sigma_y of each other are laid down as one (:func:`merge_records`).
MERGE_SHARE = 0.25


def sigma_w_nodes(
    u_star: FloatArray,
    obukhov: FloatArray,
    w_star: FloatArray,
    zi: FloatArray,
    sw_min: FloatArray,
) -> FloatArray:
    """sigma_w (m/s) at the heights ``PROFILE_ETA`` x ``zi`` over each point, (points, nodes).

    Kantha and Clayson's variances as HYSPLIT gives them: in a stable or neutral boundary
    layer (L >= 0) w'^2 = 3.0 u*^2 (1 - z/z_i)^(3/2) (Eq. 61), and 3.0 u*^2 in its surface
    layer (Eq. 64); in an unstable one w'^2 = w*^2 (z/z_i)^(2/3) (1 - z/z_i)^(2/3)
    (1 + 0.5 R^(2/3)) with R = 0.2 (Eq. 71), and 1.74 u*^2 (1 - 3 z/L)^(2/3) in its surface
    layer (Eq. 73); at least ``sw_min``.

    References
    ----------
    Draxler and Hess (1997), Eqs. 61, 64, 71 and 73, after Kantha and Clayson (2000).
    """
    eta = PROFILE_ETA[None, :]
    us2 = (u_star**2)[:, None]
    surface = eta <= SURFACE_LAYER
    stable2 = 3.0 * us2 * np.where(surface, 1.0, (1.0 - eta) ** 1.5)
    unstable = (obukhov < 0)[:, None]
    neg_zl = np.clip(-eta * zi[:, None] / np.where(unstable, obukhov[:, None], -1.0), 0.0, None)
    bl = (
        (w_star**2)[:, None]
        * eta ** (2 / 3)
        * (1.0 - eta) ** (2 / 3)
        * (1.0 + 0.5 * KC_FLUX_RATIO ** (2 / 3))
    )
    unstable2 = np.where(surface, 1.74 * us2 * (1.0 + 3.0 * neg_zl) ** (2 / 3), bl)
    sw = np.sqrt(np.where(unstable, unstable2, stable2))
    out: FloatArray = np.maximum(sw, sw_min[:, None])
    return out


def sigma_w_profile(
    z: FloatArray, zi: FloatArray, nodes: FloatArray, sw_min: FloatArray
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """sigma_w (m/s), its gradient (1/s) and the local grid spacing (m) at heights ``z``.

    Linear between the nodes (:func:`sigma_w_nodes`) up to the mixing depth ``zi``; above
    it ``sw_min``, with no gradient and a spacing of a tenth of ``zi``.
    """
    eta = z / zi
    k = np.clip(np.searchsorted(PROFILE_ETA, eta, side="right") - 1, 0, len(PROFILE_ETA) - 2)
    rows = np.arange(len(z))
    e0, e1 = PROFILE_ETA[k], PROFILE_ETA[k + 1]
    s0, s1 = nodes[rows, k], nodes[rows, k + 1]
    inside = eta < 1.0
    sw = np.where(inside, s0 + (np.clip(eta, 0.0, 1.0) - e0) / (e1 - e0) * (s1 - s0), sw_min)
    grad = np.where(inside, (s1 - s0) / ((e1 - e0) * zi), 0.0)
    spacing = np.where(inside, (e1 - e0) * zi, 0.1 * zi)
    return sw, grad, spacing


def langevin_step(
    z: FloatArray,
    wn: FloatArray,
    wp: FloatArray,
    profile: tuple[FloatArray, FloatArray, FloatArray],
    tl: FloatArray,
    h: FloatArray,
    rng: np.random.Generator,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """One turbulence step of ``h`` s: return the new height and velocities, unreflected.

    ``wn`` is W'/sigma_w and ``wp`` is W' (m/s) at the last step; ``profile`` is sigma_w, its
    gradient and the spacing at ``z`` (:func:`sigma_w_profile`). Eq. 57:
    W'/sigma_w(t+h) = R W'/sigma_w(t) + lambda (1 - R^2)^(1/2) + T_L (1 - R) dsigma_w/dz with
    R = exp(-h / T_L) (Eq. 58) and lambda a standard Gaussian; sigma_w(t+h) = sigma_w(t) +
    W'(t) h dsigma_w/dz (Wilson et al. 1983); then the height moves by W'(t+h) h (Eq. 53).

    References
    ----------
    Draxler and Hess (1997), Eqs. 53, 57 and 58; Wilson, Legg and Thomson (1983), as given
    by Draxler and Hess (1997).
    """
    sw, grad, _ = profile
    r = np.exp(-h / tl)
    wn = r * wn + rng.standard_normal(len(z)) * np.sqrt(1.0 - r * r) + tl * (1.0 - r) * grad
    sw_new = np.maximum(sw + wp * h * grad, 1e-6)
    wp = wn * sw_new
    return z + wp * h, wn, wp


def turbulence_step_length(
    profile: tuple[FloatArray, FloatArray, FloatArray], tl: FloatArray
) -> FloatArray:
    """Return the turbulence step (s) for each particle.

    HYSPLIT's Eq. 55, dt = dz^2 / (8 sigma_w^2 T_L) with dz the grid spacing, so that a
    step spreads particles by less than half of it (Eq. 54); at most ``STEP_TL_SHARE``
    T_L and ``STEP_GRADIENT`` / |dsigma_w/dz|, and at least ``DT_MIN``. (A longer step,
    dz / (2 sigma_w), where that is longer than Eq. 55's, ran faster but gathered 6 to
    14% too many particles in the bottom 10 m of a convective layer.)

    References
    ----------
    Draxler and Hess (1997), Eqs. 54 and 55.
    """
    sw, grad, spacing = profile
    eq55 = spacing**2 / (8.0 * sw**2 * tl)
    limit = np.minimum(STEP_TL_SHARE * tl, STEP_GRADIENT / np.maximum(np.abs(grad), 1e-12))
    out: FloatArray = np.maximum(np.minimum(eq55, limit), DT_MIN)
    return out


def move_vertically(
    z: FloatArray,
    wn: FloatArray,
    wp: FloatArray,
    turbulence: tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray],
    dt_s: float,
    rng: np.random.Generator,
) -> None:
    """Move particles up and down by settling and turbulence for ``dt_s`` s, in place.

    ``turbulence`` is, for each particle, the mixing depth z_i (m), sigma_w at the
    profile's nodes (:func:`sigma_w_nodes`), the least sigma_w (m/s, above z_i), the
    Lagrangian time scale (s) in the boundary layer (above it the stable one) and the
    settling speed (m/s). Each particle takes steps (:func:`turbulence_step_length`) at
    its own height until ``dt_s`` is used up: in each it settles, reflected at the ground,
    then moves by the turbulence. Particles reflect at the ground and the model top, and
    at z_i, which is a lid to the turbulence (but not to settling) on both sides: a
    particle that is under it after settling stays under it, one above stays above.

    References
    ----------
    Draxler and Hess (1997), sec. 4.5 and 5.1; NOAA ARL (2025), HYSPLIT User's Guide, S625
    (KMIXD).
    """
    zi, nodes, sw_min, tl_bl, vs = turbulence
    left = np.full(len(z), float(dt_s))
    act = np.nonzero(left > 0)[0]
    while len(act):
        za, zia = z[act], zi[act]
        prof = sigma_w_profile(za, zia, nodes[act], sw_min[act])
        tl = np.where(za >= zia, TL_STABLE, tl_bl[act])
        h = np.minimum(turbulence_step_length(prof, tl), left[act])
        za = np.abs(za - vs[act] * h)  # settling, reflected at the ground
        above = za >= zia
        zn, wn_a, wp_a = langevin_step(za, wn[act], wp[act], prof, tl, h, rng)
        # full reflection: off the lid (from whichever side the particle started on), the
        # ground and the model top; a step can't jump the boundary layer twice (Eq. 54)
        flip = np.where(above, zn < zia, zn > zia)
        zn = np.where(flip, 2.0 * zia - zn, zn)
        low = zn < 0.0
        zn = np.where(low, -zn, zn)
        high = zn > MODEL_TOP
        zn = np.where(high, 2.0 * MODEL_TOP - zn, zn)
        sign = np.where(flip ^ low ^ high, -1.0, 1.0)
        # a particle the reflections can't place (a step over a whole layer) stays put
        zn = np.where(np.where(above, zn >= zia, zn <= zia) & (zn >= 0), zn, za)
        z[act], wn[act], wp[act] = zn, wn_a * sign, wp_a * sign
        left[act] -= h
        act = act[left[act] > 1e-9]


def merge_records(
    owner: IntArray,
    x: FloatArray,
    y: FloatArray,
    sy: FloatArray,
    air: FloatArray,
    lost: FloatArray,
    share: float = MERGE_SHARE,
) -> tuple[IntArray, FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]:
    """Merge one step's particles of each puff that lie close together into one Gaussian.

    Each puff's particles are put in square cells ``share`` times their smallest sigma_y
    across, those that give air at the ground (``air`` > 0) apart from those that only
    lose mass (``lost``, to the ground or the rain). A cell's particles of each kind become
    one record at their center weighted by what they give (the air, or else the mass
    lost), with the air and the mass lost summed and a sigma_y whose square is their
    weighted mean square plus half their centers' weighted variance about the center, so
    the merged Gaussian keeps their amount, center and spread (second moment). Particles
    of one puff that give air are all in the surface layer (``--particle-layer`` is at most
    ``DEPOSITION_LAYER``), and in one cell they lose about the same share of their mass, so
    the mass a record of that kind lost lies where its air does. With ``share`` 0.25 the centers lie
    within a third of sigma_y of each other and the merged shape is within about 1% of
    theirs. ``share`` 0 merges nothing.

    Returns each record's puff, x, y, sigma_y, air and mass lost.
    """
    if share <= 0 or len(owner) < 2:
        return owner, x, y, sy, air, lost
    n_own = int(np.max(owner)) + 1
    cell = np.full(n_own, np.inf)
    np.minimum.at(cell, owner, sy)
    size = share * cell[owner]
    ix = np.floor(x / size).astype(np.int64)
    iy = np.floor(y / size).astype(np.int64)
    gives_air = air > 0
    key = np.stack((owner, ix, iy, gives_air.astype(np.int64)))
    _, group = np.unique(key, axis=1, return_inverse=True)
    group = group.ravel()
    n = int(np.max(group)) + 1
    w = np.maximum(np.where(gives_air, air, lost), 1e-300)
    wt = np.bincount(group, w, n)
    xm = np.bincount(group, w * x, n) / wt
    ym = np.bincount(group, w * y, n) / wt
    spread = (x - xm[group]) ** 2 + (y - ym[group]) ** 2
    s2 = np.bincount(group, w * (sy**2 + 0.5 * spread), n) / wt
    own = np.zeros(n, np.int64)
    own[group] = owner
    return own, xm, ym, np.sqrt(s2), np.bincount(group, air, n), np.bincount(group, lost, n)


def run_particles(  # noqa: PLR0915 - one time step, kept in one place on purpose
    a: argparse.Namespace,
    met: MetField,
    bins: Sequence[Bin],
    lat0: float,
    lon0: float,
) -> tuple[list[Record], list[Json]]:
    """Run the model with HYSPLIT's particles in the vertical (see the module's docstring).

    The puffs (:func:`model.build_puffs`) are released as before; each is cut into
    ``--particles-per-puff`` particles of equal mass with heights drawn from its starting
    profile (reflected at the ground). Each step: release; weather at each particle;
    sigma_y grown as the puff's would be; settling, then turbulence
    (:func:`move_vertically`); dry deposition at v_d / (surface-layer depth) for the
    particles in the surface layer and washout for all; record the air at the ground
    (the particles in the bottom ``--particle-layer`` meters) and what fell; advect each
    particle with the wind at its height.

    References
    ----------
    Draxler and Hess (1997), sec. 4.5 to 5.2, Eqs. 53, 55, 57, 58, 86, 88 and 94.
    """
    from .model import _Budget, _DryDeposition, _surface_layer, build_puffs  # noqa: PLC0415

    dt_s = a.dt
    n_steps = round(a.hours * 3600 / dt_s)
    steps_per_hour = round(3600 / dt_s)
    t_off = (a.start - met.t0).total_seconds() / 3600.0
    per = int(getattr(a, "particles_per_puff", PARTICLES_PER_PUFF))
    layer = float(getattr(a, "particle_layer", PARTICLE_LAYER))
    rng = np.random.default_rng(getattr(a, "particle_seed", 0))
    merge = float(getattr(a, "particle_merge", MERGE_SHARE))
    if per < 1 or not 0 < layer <= DEPOSITION_LAYER:
        # every particle that gives air must deposit at the same rate, so a merged record's
        # lost mass lies where its air does (:func:`merge_records`)
        msg = (
            "--particles-per-puff must be at least 1 and --particle-layer above 0 and at "
            f"most {DEPOSITION_LAYER:g} m"
        )
        raise ValueError(msg)

    puffs = build_puffs(a, bins)
    n_puffs = len(puffs["t"])
    owner = np.repeat(np.arange(n_puffs), per)
    n = len(owner)
    rel_times = puffs["t"][owner]
    mp0 = puffs["m0"][owner] / per
    vs_all, pm_all = puffs["vs"][owner], puffs["pm"][owner]
    z = np.abs(rng.normal(puffs["z"][owner], puffs["sz"][owner]))
    x, y = np.zeros(n), np.zeros(n)
    sy = puffs["sy"][owner].copy()
    sz = puffs["sz"][owner].copy()  # only to feed the crosswind growth law
    wn = rng.standard_normal(n)
    wp = np.zeros(n)
    m = np.zeros(n)
    released = np.zeros(n, bool)
    rho_of = getattr(a, "rho_of", {})
    rho_all = np.array([rho_of.get(pm_, a.density) for pm_ in pm_all])
    d_all = (6.0 * pm_all / (math.pi * rho_all)) ** (1.0 / 3.0)
    size_resolved = getattr(a, "vd_extra", None) is None
    dry = _DryDeposition(
        getattr(a, "deposition", "zhang"),
        getattr(a, "land_use", "grass"),
        d_all,
        vs_all,
        schmidt_number(d_all, rho_all) if size_resolved else None,
        None if size_resolved else vs_all + a.vd_extra,
    )
    budget = _Budget()
    coslat0 = math.cos(math.radians(lat0))
    spread_turbulence = getattr(a, "spread", "briggs") == "turbulence"
    sv_min = getattr(a, "sigma_v_min", SIGMA_V_MIN_DEFAULT)
    averaging = getattr(a, "spread_averaging", AVERAGING_DEFAULT_MIN)
    records: list[Record] = []
    hourly: list[Json] = []
    for step in range(n_steps):
        t = step * dt_s
        hour = step // steps_per_hour
        new = (~released) & (rel_times <= t + 1e-6)
        m[new] = mp0[new]
        released |= new
        idx = np.nonzero(released & (m > mp0 * 1e-9))[0]
        if len(idx):
            lat = lat0 + np.degrees(y[idx] / R_EARTH)
            lon = lon0 + np.degrees(x[idx] / (R_EARTH * coslat0))
            th = np.full(len(idx), t_off + (t + 0.5 * dt_s) / 3600.0)
            cls = met.sample("stab", th, lat, lon, nearest=True).astype(int)
            blh = met.sample("blh", th, lat, lon)
            pr = met.sample("precip", th, lat, lon)
            zi = np.maximum(blh, MIN_MIXING_DEPTH)
            surface = _surface_layer(a, met, (th, lat, lon), zi)
            u_star, obukhov, w_star, _ = surface
            rows = np.arange(len(idx))
            col = WindColumn.sample(met, th, lat, lon, cls, blh)
            zp = z[idx]
            u, v = col.at(np.clip(zp, 0.0, TRANSPORT_TOP), rows)
            ds = np.maximum(np.hypot(u, v), 0.5) * dt_s
            if spread_turbulence:
                sv, sw_ = sigma_vw(u_star, obukhov, w_star, zp, blh, cls, sv_min)
                sy[idx], sz[idx] = turbulent_grow(
                    sy[idx], sz[idx], sv, sw_, obukhov > 0, dt_s, averaging
                )
            else:
                sy[idx] = grow_sigma(sy[idx], cls, ds, SY_C, SY_K, SY_E)
            sw_min = SIGMA_W_MIN[cls]
            # z/L at the surface layer's top within Eq. 25's limits
            obukhov_h = np.where(
                obukhov < 0,
                np.minimum(obukhov, DEPOSITION_LAYER / ZL_MIN),
                np.maximum(obukhov, DEPOSITION_LAYER / ZL_MAX),
            )
            nodes = sigma_w_nodes(u_star, obukhov_h, w_star, zi, sw_min)
            tl_bl = np.where(obukhov < 0, TL_UNSTABLE, TL_STABLE)
            wn_a, wp_a = wn[idx], wp[idx]
            # a particle's first W' is drawn at its release (HYSPLIT's VINIT = 1)
            first = new[idx]
            if first.any():
                prof = sigma_w_profile(zp[first], zi[first], nodes[first], sw_min[first])
                wp_a[first] = wn_a[first] * prof[0]
            turbulence = (zi, nodes, sw_min, tl_bl, vs_all[idx])
            move_vertically(zp, wn_a, wp_a, turbulence, dt_s, rng)
            z[idx], wn[idx], wp[idx] = zp, wn_a, wp_a
            vd, _ = dry.velocities(met, (th, lat, lon), idx, blh, surface)
            # dry deposition within the surface layer, over its depth (Eqs. 88, 94)
            kd = np.where(zp < DEPOSITION_LAYER, vd / DEPOSITION_LAYER, 0.0)
            kw = a.scavenging * pr
            mm = m[idx]
            lost = mm * (1.0 - np.exp(-(kd + kw) * dt_s))
            dry_share = np.where(kd + kw > 0, kd / np.maximum(kd + kw, 1e-30), 1.0)
            budget.dry += float(np.sum(lost * dry_share))
            budget.wet += float(np.sum(lost * (1.0 - dry_share)))
            m[idx] = mm - lost
            # the air at the ground: the particles' mass in the bottom layer over its
            # depth (Eq. 86), at mid-step
            air = np.where(zp < layer, (mm - 0.5 * lost) / layer, 0.0) * dt_s
            keep = (air > 0) | (lost > 0)
            k = idx[keep]
            own, xr, yr, syr, air_r, lost_r = merge_records(
                owner[k], x[k], y[k], sy[k], air[keep], lost[keep], merge
            )
            records.append(
                (
                    hour,
                    xr,
                    yr,
                    syr,
                    air_r,
                    lost_r,
                    1.0 / puffs["pm"][own],
                    (step + 1) % steps_per_hour == 0,
                )
            )
            x[idx] += u * dt_s
            y[idx] += v * dt_s
        if (step + 1) % steps_per_hour == 0:
            hourly.append(
                _hour_summary(
                    (x, y, z, sy, m, released), owner, puffs["m0"], (lat0, lon0, coslat0), budget
                )
            )
    return records, hourly


def _hour_summary(
    state: tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray, BoolArray],
    owner: IntArray,
    m0: FloatArray,
    origin: tuple[float, float, float],
    budget: object,
) -> Json:
    """Summarize the hour as :func:`model._hour_summary` does, each puff from its particles.

    A puff's position and height are its particles' mass-weighted means, its sigma_y theirs.
    """
    x, y, z, sy, m, released = state
    lat0, lon0, coslat0 = origin
    n_puffs = len(m0)
    w = np.where(released, m, 0.0)
    mt = np.bincount(owner, w, n_puffs)
    rel = np.bincount(owner, released, n_puffs) > 0

    def mean(q: FloatArray) -> FloatArray:
        out: FloatArray = np.bincount(owner, w * q, n_puffs) / np.where(mt > 0, mt, 1.0)
        return out

    lat = lat0 + np.degrees(mean(y) / R_EARTH)
    lon = lon0 + np.degrees(mean(x) / (R_EARTH * coslat0))
    act = rel & (mt > m0 * 1e-6)
    k = np.nonzero(act)[0]
    air = float(w.sum())
    cen = None
    if air > 0 and len(k):
        wk = mt[k] / mt[k].sum()
        cen = [round(float(np.dot(wk, lat[k])), 5), round(float(np.dot(wk, lon[k])), 5)]
    msy, mz = mean(sy), mean(z)
    return {
        "puffs": [
            [
                round(float(lat[i]), 5),
                round(float(lon[i]), 5),
                round(float(msy[i]), 1),
                round(float(mt[i] / m0[i]), 4),
                round(float(mz[i]), 1),
            ]
            for i in k
        ],
        "released": float(m0[rel].sum()),
        "airborne": air,
        "dry": budget.dry,  # type: ignore[attr-defined]
        "wet": budget.wet,  # type: ignore[attr-defined]
        "spray": budget.spray,  # type: ignore[attr-defined]
        "centroid": cen,
    }
