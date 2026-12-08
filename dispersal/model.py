"""The Lagrangian Gaussian puff model.

Release, transport, growth, settling, the residual layer (Stull 2017), dry and wet
deposition, spray removal, and the hourly mass budget.

References
----------
Stull (2017), Practical Meteorology, sec. 18.3, the residual layer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from .constants import R_EARTH
from .deposition import (
    LAND_USE,
    deposition_velocity,
    schmidt_number,
    slinn_efficiency,
    spray_coefficient,
)
from .dispersion import (
    SY_C,
    SY_E,
    SY_K,
    SZ_C,
    SZ_E,
    SZ_K,
    WELL_MIXED_SIGMA_Z,
    erf,
    ground_factor,
    ground_factor_cut,
    grow_sigma,
    matching_cut,
    share_above_cut,
    share_below,
    spread_since_cut,
)
from .met import MetField, transport_wind
from .source_term import HOTSPOT_CLOUD_HEIGHTS, HOTSPOT_CLOUD_SHARES, HOTSPOT_SIGMA_Z_FRAC
from .turbulence import AVERAGING_DEFAULT_MIN, SIGMA_V_MIN_DEFAULT, T_AIR_DEFAULT, sigma_vw
from .turbulence import grow as turbulent_grow
from .turbulence import scaling as turbulence_scaling

if TYPE_CHECKING:
    import argparse
    from collections.abc import Sequence

    from .types import Bin, BoolArray, FloatArray, IntArray, Json, Record


def build_puffs(a: argparse.Namespace, bins: Sequence[Bin]) -> dict[str, FloatArray]:
    """Build the initial puff set: release times x cloud layers x particle-size bins.

    An explosion is one instant release, started as HotSpot starts it (Homann and Aluzzi
    2014, pp. 7-27 to 7-28): five layers from the ground to 0.8 x the Church cloud top
    holding 4, 16, 25, 35 and 20% of the material, each with a vertical sigma of 0.2 x the
    top and a horizontal sigma of ``--cloud-radius-frac`` x the top. Other releases are a
    train of puffs at ``--release-height`` over ``--release-duration``.

    References
    ----------
    Church (1969); Homann and Aluzzi (2014), HotSpot 3.0 user's guide, pp. 7-27 to 7-28.
    """
    dt_s = a.dt
    if a.explosion:
        rel_times = np.array([0.0])
        h = a.explosion["cloudTop"]
        heights = np.array(HOTSPOT_CLOUD_HEIGHTS) * h
        shares = np.array(HOTSPOT_CLOUD_SHARES)
        n = len(heights)
        sz0 = np.full(n, max(HOTSPOT_SIGMA_Z_FRAC * h, a.source_sigma))
        sy0 = np.full(n, max(a.cloud_radius_frac * h, a.source_sigma))
    else:
        if a.release_duration <= 0:
            rel_times = np.array([0.0])
        else:
            n = int(min(math.ceil(a.release_duration * 3600 / dt_s), a.max_puffs))
            rel_times = np.arange(n) * (a.release_duration * 3600 / n)
        heights = np.array([a.release_height])
        shares = np.ones(1)
        sz0 = sy0 = np.array([a.source_sigma])
    n_times, n_layers = len(rel_times), len(heights)
    out: dict[str, list[float]] = {k: [] for k in ("t", "z", "sy", "sz", "m0", "vs", "pm")}
    for pm, frac, vs in bins:
        for ti in range(n_times):
            for li in range(n_layers):
                out["t"].append(rel_times[ti])
                out["z"].append(heights[li])
                out["sy"].append(sy0[li])
                out["sz"].append(sz0[li])
                out["m0"].append(a.release_mass * frac * shares[li] / n_times)
                out["vs"].append(vs)
                out["pm"].append(pm)
    return {k: np.array(v, float) for k, v in out.items()}


@dataclass
class PuffState:
    """Positions, sizes and masses of every puff during a run (arrays over puffs).

    ``m`` is the ground-coupled mass. ``mmix`` is the share of ``m`` mixed evenly through
    the layer, to the depth ``dmix`` (NaN when there is none), and the rest of ``m`` keeps
    the puff's Gaussian profile. Once the lid has cut that profile, ``gtop`` is the height
    it was cut at, ``gsz`` its sigma_z then and ``gref`` the lid it was reflected under
    (inf: the ground only); ``gtop`` is inf for a profile never cut. ``plid`` is last
    step's mixing height, NaN before a puff's first step.

    With the residual layer on, ``mres`` is the mass cut off above the lid, held by height
    in ``RES_DZ`` bins: ``rm`` the mass in each, between ``rlo`` and ``rhi``. All three
    ride on the puff's settling: a height there is ``rset`` above the air's.
    """

    x: FloatArray
    y: FloatArray
    z: FloatArray
    sy: FloatArray
    sz: FloatArray
    m: FloatArray
    released: BoolArray
    dmix: FloatArray
    plid: FloatArray
    mres: FloatArray
    mmix: FloatArray
    gtop: FloatArray
    gsz: FloatArray
    gref: FloatArray
    rm: FloatArray
    rlo: FloatArray
    rhi: FloatArray
    rset: FloatArray

    @classmethod
    def initial(cls, puffs: dict[str, FloatArray], *, residual: bool = True) -> PuffState:
        """Unreleased puffs at the source with their starting heights and sizes."""
        n = len(puffs["t"])
        bins = RES_BINS if residual else 0
        return cls(
            x=np.zeros(n),
            y=np.zeros(n),
            z=puffs["z"].copy(),
            sy=puffs["sy"].copy(),
            sz=puffs["sz"].copy(),
            m=np.zeros(n),
            released=np.zeros(n, bool),
            dmix=np.full(n, np.nan),
            plid=np.full(n, np.nan),
            mres=np.zeros(n),
            mmix=np.zeros(n),
            gtop=np.full(n, np.inf),
            gsz=np.full(n, np.nan),
            gref=np.full(n, np.inf),
            rm=np.zeros((n, bins)),
            rlo=np.full((n, bins), np.inf),
            rhi=np.full((n, bins), -np.inf),
            rset=np.zeros(n),
        )


@dataclass
class _Budget:
    """Running totals of mass removed, kg."""

    dry: float = 0.0
    wet: float = 0.0
    spray: float = 0.0


# The residual-layer step acts on changes in the mixing height from one step to the next,
# so it needs a floor below which a change is rounding, not weather. The lid is
# interpolated in space and time, and where it holds steady the result can still differ
# from the last step's in the last bits, either way (about 1e-13 m at 800 m). A fall, or a
# rise into the residual layer, counts only when it is more than this share of the lid: a
# micrometre at 1 km, far too little to matter on a map and millions of times the
# rounding. A smaller fall isn't carried over to the next step, so at most a micrometre a
# step goes unseen; a smaller rise is, since the residual mass stays where it was cut.
LID_RTOL = 1e-9
# A transfer to the residual layer smaller than this share of the puff's mass is left in
# the puff: it changes nothing on a map, and a residual layer made of rounding error
# would only make work for every later step.
RESIDUAL_MIN_SHARE = 1e-9
# The lowest a cut profile's top sinks to, m (see :func:`_settled_top`).
SETTLED_TOP_MIN = 1.0
# The residual layer is held by height, in bins this deep (m) up to RES_TOP (m) above the
# ground; mass cut off higher is kept in the top bin, with its true bounds. A bin keeps
# the bounds of the mass in it, so mass cut off and mixed back down by a lid that wobbles
# within a bin goes back as it came; 20 m is a few steps of an evening's fall.
RES_DZ = 20.0
RES_TOP = 5000.0
RES_BINS = round(RES_TOP / RES_DZ)


def _residual_layer_step(st: PuffState, idx: IntArray, blh: FloatArray) -> FloatArray:
    """Move mass between the mixed layer and the residual layer for one step.

    Every puff is under the lid ``blh``. Whatever of it is above the lid is cut off from
    the ground: when it is released, and whenever the lid falls below where the puff has
    spread (around sunset). The cut-off mass is held where it was cut, by height
    (:data:`RES_DZ` bins), rides along with the puff and settles with it, but neither
    deposits nor adds to ground-level air; rain still washes it out. Whatever of it the
    lid has grown back up to (or the mass has settled down to) mixes back down. Without
    this, a falling lid would fold the whole puff into the shallow night layer and
    overstate ground levels downwind.

    Mass that mixes back down is mixed evenly through the layer it rejoins (``mmix``),
    and the rest of the puff keeps the profile it had, until the puff fills the layer
    and all of it counts as mixed. Each share is cut by its own profile: the mixed share
    evenly, the Gaussian share by :func:`_cut_gaussian`.

    Updates ``st`` in place and returns the ground factor (1/m) of the mixed share for
    the active puffs, 0 where a puff has none; the Gaussian share's is
    :func:`_gaussian_ground_factor`'s.

    References
    ----------
    Stull (2017), Practical Meteorology, sec. 18.3, the residual layer.
    """
    mi, mx, dm = st.m[idx], st.mmix[idx], st.dmix[idx]
    back = _residual_return(st, idx, blh)
    # the mixed share: even in [0, dm]
    lay = np.isfinite(dm)
    res_x = np.where(
        lay & (blh < dm * (1.0 - LID_RTOL)), mx * (1.0 - blh / np.where(lay, dm, 1.0)), 0.0
    )
    res_x = np.where(res_x > RESIDUAL_MIN_SHARE * mi, res_x, 0.0)
    cut = res_x > 0
    if cut.any():
        _add_band(st, idx[cut], blh[cut], dm[cut], res_x[cut], None)
    res_g = _cut_gaussian(st, idx, blh, mi - mx, mi)
    st.m[idx] = mi - res_x - res_g + back
    # mass that mixes back down joins the mixed share, and all the coupled mass counts as
    # mixed through the layer once the puff fills it: a puff cut by the lid, once it has
    # spread that far since (see :func:`ground_factor_cut`)
    sz, gtop = st.sz[idx], st.gtop[idx]
    spread = np.where(np.isfinite(gtop), spread_since_cut(sz, st.gsz[idx]), sz)
    mixed_now = spread > WELL_MIXED_SIGMA_Z * blh
    st.mmix[idx] = np.where(mixed_now, st.m[idx], np.minimum(mx - res_x + back, st.m[idx]))
    if mixed_now.any():
        k = idx[mixed_now]
        st.gtop[k], st.gsz[k], st.gref[k] = np.inf, np.nan, np.inf
    dm = np.where(lay | mixed_now | (back > 0), blh, np.nan)
    st.dmix[idx] = dm
    st.plid[idx] = blh
    out: FloatArray = np.where(np.isfinite(dm), 1.0 / np.where(np.isfinite(dm), dm, 1.0), 0.0)
    return out


def _residual_return(st: PuffState, idx: IntArray, blh: FloatArray) -> FloatArray:
    """Take out of the residual layer the mass the lid ``blh`` is now above; return it, kg.

    Within a bin the mass is spread evenly between its bounds, so a lid partway through
    a bin takes the share below it and leaves the bin's bottom at the lid.
    """
    back = np.zeros(len(idx))
    has = st.mres[idx] > 0
    if not has.any():
        return back
    k = idx[has]
    # the lid in the residual mass's frame, which rides on the puff's settling
    level = (blh[has] * (1.0 - LID_RTOL) + st.rset[k])[:, None]
    rm, lo, hi = st.rm[k], st.rlo[k], st.rhi[k]
    held = rm > 0
    full = held & (hi <= level)
    part = held & ~full & (lo < level)
    share = np.where(full, 1.0, 0.0)
    share = np.where(part, (level - lo) / np.where(part, hi - lo, 1.0), share)
    out = rm * share
    st.rm[k] = np.where(full, 0.0, rm - out)
    st.rlo[k] = np.where(full, np.inf, np.where(part, level, lo))
    st.rhi[k] = np.where(full, -np.inf, hi)
    st.mres[k] = st.rm[k].sum(axis=1)
    back[has] = out.sum(axis=1)
    return back


def _add_band(
    st: PuffState,
    k: IntArray,
    lo: FloatArray,
    hi: FloatArray,
    mass: FloatArray,
    profile: tuple[FloatArray, FloatArray, FloatArray] | None,
) -> None:
    """Add ``mass`` (kg) cut off between heights ``lo`` and ``hi`` to puffs ``k``'s residual layer.

    It is spread over the bins as ``profile`` has it: ``(h, sz, ref)`` for the share of a
    reflected Gaussian (:func:`share_below`; ``hi`` may be inf), ``None`` for evenly.
    """
    top = hi
    if profile is not None:
        h, sz, ref = profile
        top = np.where(np.isfinite(hi), hi, np.maximum(lo, h + 8.0 * sz))
    rset = st.rset[k]
    s_lo, s_hi = lo + rset, top + rset
    b_lo = np.clip(np.floor(s_lo / RES_DZ), 0, RES_BINS - 1).astype(int)
    b_hi = np.clip(np.floor(s_hi / RES_DZ), 0, RES_BINS - 1).astype(int)
    j = np.arange(int((b_hi - b_lo).max()) + 1)
    b = b_lo[:, None] + j
    valid = b <= b_hi[:, None]
    b = np.minimum(b, RES_BINS - 1)
    p_lo = np.where(j == 0, s_lo[:, None], np.maximum(s_lo[:, None], b * RES_DZ))
    last = b == b_hi[:, None]
    p_hi = np.where(last, s_hi[:, None], np.minimum(s_hi[:, None], (b + 1) * RES_DZ))
    p_lo, p_hi = np.where(valid, p_lo, s_hi[:, None]), np.where(valid, p_hi, s_hi[:, None])
    if profile is None:
        part = p_hi - p_lo
    else:
        # the share of each piece; the last reaches to hi, which may be above ``top``
        y_hi = np.where(last & valid, hi[:, None], p_hi - rset[:, None])
        below = share_below(
            np.stack([p_lo - rset[:, None], y_hi]), h[:, None], sz[:, None], ref[:, None]
        )
        part = np.maximum(below[1] - below[0], 0.0)
    part = np.where(valid, part, 0.0)
    total = part.sum(axis=1)
    # a band too thin (or too far out in a tail) to weigh goes into its first bin
    part = np.where((total > 0)[:, None], part, np.where(j == 0, 1.0, 0.0))
    add = mass[:, None] * part / np.where(total > 0, total, 1.0)[:, None]
    put = valid & (add > 0)
    rows = np.broadcast_to(k[:, None], b.shape)[put]
    cols = b[put]
    np.add.at(st.rm, (rows, cols), add[put])
    np.minimum.at(st.rlo, (rows, cols), p_lo[put])
    np.maximum.at(st.rhi, (rows, cols), p_hi[put])
    st.mres[k] = st.rm[k].sum(axis=1)


def _cut_gaussian(
    st: PuffState, idx: IntArray, blh: FloatArray, mg: FloatArray, mi: FloatArray
) -> FloatArray:
    """Cut off the Gaussian share above the lid ``blh``; return the mass cut off, kg.

    The share is cut when a puff is released (its profile then the ground-reflected
    Gaussian) and when the lid has fallen since the last step. A puff never cut has, under
    a lid, the Gaussian reflected between the ground and that lid (:func:`ground_factor`'s
    profile), so its cut is exact, and what stays is that profile below the new lid.

    A puff cut before has spread since from its cut profile (:func:`ground_factor_cut`),
    up toward the last lid. The share of that profile above the new lid is cut off
    (:func:`share_above_cut`), even where the lid stays above the last cut. What stays
    isn't a profile one cut describes, so it is described as one cut at a virtual height
    and time that gives the air at the ground it had (:func:`matching_cut`).
    Either way the cut leaves the air at the ground as it was, however far the lid falls
    and wherever against the puff's centre. Until December 2026 a puff cut before was
    cut as one of two profiles near its own, the nearer at the ground, and a cut could
    change the air at the ground by up to 3 times in one step.
    """
    n = len(idx)
    z, sz, pl = st.z[idx], st.sz[idx], st.plid[idx]
    first = np.isnan(pl)
    fell = ~first & (blh < np.where(first, 0.0, pl) * (1.0 - LID_RTOL))
    act = (mg > 0) & (first | fell)
    out = np.zeros(n)
    if not act.any():
        return out
    k, z, sz, lid = idx[act], z[act], sz[act], blh[act]
    pl, first = pl[act], first[act]
    # the profile cut: the ground-reflected Gaussian at release, else under the last lid
    ref = np.where(first, np.inf, pl)
    kept = np.clip(share_below(lid, z, sz, ref) / share_below(ref, z, sz, ref), 0.0, 1.0)
    gtop, gsz, gref = st.gtop[k], st.gsz[k], st.gref[k]
    spread = ~first & np.isfinite(gtop)
    if spread.any():
        s = spread
        above = share_above_cut(lid[s], z[s], sz[s], gsz[s], gref[s], gtop[s], pl[s])
        kept[s] = 1.0 - above
    res = mg[act] * (1.0 - kept)
    moves = res > RESIDUAL_MIN_SHARE * mi[act]
    if moves.any():
        c = moves
        # what is cut off is held by the shape of the profile under the last lid
        _add_band(st, k[c], lid[c], ref[c], res[c], (z[c], sz[c], ref[c]))
        # a profile never cut is cut at the lid now; one cut before keeps its own shape
        # and is cut lower, where the air at the ground stays what it was
        new_top, new_sz, new_ref = lid.copy(), sz.copy(), ref.copy()
        again = c & spread
        if again.any():
            a = again
            now = ground_factor_cut(z[a], sz[a], gsz[a], gref[a], gtop[a], pl[a])
            target = now / np.maximum(kept[a], 1e-300)
            top_max = np.minimum(lid[a], gref[a])
            new_top[a], new_sz[a], new_ref[a] = matching_cut(
                z[a], sz[a], gsz[a], gref[a], pl[a], top_max, lid[a], target
            )
        st.gtop[k[c]], st.gsz[k[c]], st.gref[k[c]] = new_top[c], new_sz[c], new_ref[c]
    out[act] = np.where(moves, res, 0.0)
    return out


def _settled_top(gtop: FloatArray, sank: FloatArray) -> FloatArray:
    """Return the top of each cut profile once its particles have sunk ``sank`` m.

    The whole profile sinks with its centre (the tilted puff), and the residual layer above
    it sinks as fast, so the cut stays where it was against both. A top that would sink
    to the ground stays at 1 m: what is left is then a thin layer that deposits within
    minutes. Until December 2026 the top stayed where it was cut while the centre sank, so
    what was kept was the lower and lower part of the profile: for a puff at 75 m (sigma_z
    25 m) cut at 65 m, 0.69 times the air at the ground once it had sunk 10 m (about 6
    minutes for 10 micrometre lead oxide), 0.44 times after 30 m.
    """
    out: FloatArray = np.where(
        np.isfinite(gtop), np.maximum(gtop - sank, np.minimum(gtop, SETTLED_TOP_MIN)), gtop
    )
    return out


def _lid_over(st: PuffState, idx: IntArray, blh: FloatArray, *, residual: bool) -> FloatArray:
    """Return the mixing lid over each active puff, m: inf for a puff in the free air above it.

    With the residual layer on, every puff is under the lid: whatever of it is above the
    lid is in the residual layer (:func:`_residual_layer_step`). Without it, a puff whose
    centre is above the mixing height is in the free air. Until December 2026 that held
    with the residual layer on too, for a puff released above the lid: it stayed whole
    in the free air, and a lid rising past its centre doubled the air at the ground in a
    step, while a puff the lid had fallen below lost its top to the residual layer.
    """
    lid: FloatArray = np.where(residual | (st.z[idx] <= blh), blh, np.inf)
    return lid


def _gaussian_ground_factor(st: PuffState, idx: IntArray, lid: FloatArray) -> FloatArray:
    """Return the ground factor (1/m) of each active puff's Gaussian share under ``lid``.

    :func:`ground_factor`'s, with the images reflected under a finite lid. Of a puff the
    lid has cut (``gtop`` finite, :func:`_cut_gaussian`), only the part below the cut is
    left, spreading since between the ground and the lid: :func:`ground_factor_cut`'s.
    """
    z, sz = st.z[idx], st.sz[idx]
    gz = ground_factor(z, sz, lid)
    cut = np.isfinite(st.gtop[idx])
    if cut.any():
        k = idx[cut]
        gz[cut] = ground_factor_cut(z[cut], sz[cut], st.gsz[k], st.gref[k], st.gtop[k], lid[cut])
    return gz


@dataclass
class SprayZone:
    """A water-spray zone at the source: a square of the same area as the wetted disk.

    ``lam`` is each puff's scavenging coefficient (1/s); spraying runs from ``t_on``
    to ``t_off`` seconds after the release, from the ground to ``height`` m.
    """

    half: float
    height: float
    lam: FloatArray
    t_on: float
    t_off: float
    n_sub: int = 24


def _spray_zone(
    a: argparse.Namespace, bins: Sequence[Bin], pm_all: FloatArray, rho_of: dict[float, float]
) -> SprayZone | None:
    """Set up ``--spray-flow``; also records ``a.spray_info`` for the page."""
    if not (getattr(a, "spray_flow", 0) and a.spray_flow > 0):
        return None
    area = math.pi * a.spray_radius**2
    flux = a.spray_flow / 1000.0 / 60.0 / area  # m3/s per m2 = m/s
    half = 0.5 * math.sqrt(area)
    lam_bin = {}
    for pm, _frac, _vs in bins:
        rho_b = rho_of.get(pm, a.density)
        d_p = (6.0 * pm / (math.pi * rho_b)) ** (1.0 / 3.0)
        lam_bin[pm] = spray_coefficient(d_p, rho_b, flux, a.spray_drop / 1000.0)
    lam_all = np.array([lam_bin[pm_] for pm_ in pm_all])
    a.spray_info = {
        "fluxMmH": flux * 3.6e6,
        "lambda": {f"{pm:.3g}": lam for pm, lam in lam_bin.items()},
        "efficiency": {
            f"{pm:.3g}": slinn_efficiency(
                (6.0 * pm / (math.pi * rho_of.get(pm, a.density))) ** (1 / 3),
                rho_of.get(pm, a.density),
                a.spray_drop / 1000.0,
            )
            for pm in lam_bin
        },
    }
    return SprayZone(
        half=half,
        height=a.spray_height,
        lam=lam_all,
        t_on=a.spray_start * 60.0,
        t_off=(a.spray_start + a.spray_duration) * 60.0,
    )


def _spray_capture(
    zone: SprayZone,
    st: PuffState,
    idx: IntArray,
    u: FloatArray,
    v: FloatArray,
    t: float,
    dt_s: float,
) -> FloatArray:
    """Mass (kg) the spray captures from each active puff this step.

    Each puff is sub-stepped along its path; at each sub-step the captured share is
    the overlap of the puff with the spray box times ``1 - exp(-lambda tau)``.
    """
    idx_z, idx_sz = st.z[idx], st.sz[idx]
    tau = dt_s / zone.n_sub
    fz = 0.5 * (
        erf((zone.height - idx_z) / (math.sqrt(2) * idx_sz)) - erf(-idx_z / (math.sqrt(2) * idx_sz))
    )
    fz += 0.5 * (
        erf((zone.height + idx_z) / (math.sqrt(2) * idx_sz)) - erf(idx_z / (math.sqrt(2) * idx_sz))
    )  # ground image
    fz = np.clip(fz, 0.0, 1.0)
    cap = np.zeros(len(idx))
    half = zone.half
    for k_ in range(zone.n_sub):
        tk = t + (k_ + 0.5) * tau
        if not (zone.t_on <= tk < zone.t_off):
            continue
        xs = st.x[idx] + u * (k_ + 0.5) * tau
        ys = st.y[idx] + v * (k_ + 0.5) * tau
        r2 = math.sqrt(2) * st.sy[idx]
        fx = 0.5 * (erf((half - xs) / r2) - erf((-half - xs) / r2))
        fy = 0.5 * (erf((half - ys) / r2) - erf((-half - ys) / r2))
        left = st.m[idx] - cap
        cap += left * fx * fy * fz * (1.0 - np.exp(-zone.lam[idx] * tau))
    return cap


def _hour_summary(
    st: PuffState,
    m0: FloatArray,
    lat0: float,
    lon0: float,
    coslat0: float,
    budget: _Budget,
) -> Json:
    """Puff positions, mass budget and mass-weighted centroid at the end of an hour."""
    mt = st.m + st.mres
    act = st.released & (mt > m0 * 1e-6)
    k = np.nonzero(act)[0]
    lat = lat0 + np.degrees(st.y[k] / R_EARTH)
    lon = lon0 + np.degrees(st.x[k] / (R_EARTH * coslat0))
    air = float(mt[st.released].sum())
    cen = None
    if air > 0 and len(k):
        w = mt[k] / mt[k].sum()
        cen = [round(float(np.dot(w, lat)), 5), round(float(np.dot(w, lon)), 5)]
    return {
        "puffs": [
            [
                round(float(a_), 5),
                round(float(b_), 5),
                round(float(s_), 1),
                round(float(f_), 4),
                round(float(h_), 1),
            ]
            for a_, b_, s_, f_, h_ in zip(lat, lon, st.sy[k], mt[k] / m0[k], st.z[k], strict=True)
        ],
        "released": float(m0[st.released].sum()),
        "airborne": air,
        "dry": budget.dry,
        "wet": budget.wet,
        "spray": budget.spray,
        "centroid": cen,
    }


def _turbulent_growth(
    a: argparse.Namespace,
    met: MetField,
    st: PuffState,
    idx: IntArray,
    where: tuple[FloatArray, FloatArray, FloatArray],
    cls: IntArray,
    blh: FloatArray,
    dt_s: float,
) -> tuple[FloatArray, FloatArray]:
    """Return new sigma_y, sigma_z for the puffs ``idx`` under ``--spread turbulence``.

    u*, L and w* from the weather at each puff (:func:`turbulence.scaling`), sigma_v
    and sigma_w at its height (:func:`turbulence.sigma_vw`), then one growth step
    (:func:`turbulence.grow`). Air temperature is ``--air-temperature-c`` when given,
    else the weather source's 2 m temperature, else the standard atmosphere's 288.15 K.
    """
    th, lat, lon = where
    u10 = np.hypot(met.sample("u", th, lat, lon), met.sample("v", th, lat, lon))
    fixed = getattr(a, "air_temperature_c", None)
    if fixed is not None:
        t_air: FloatArray | float = fixed + 273.15
    elif "t2" in met.f:
        t_air = met.sample("t2", th, lat, lon)
    else:
        t_air = T_AIR_DEFAULT
    u_star, obukhov, w_star = turbulence_scaling(
        u10,
        met.sample("sw", th, lat, lon),
        met.sample("cloud", th, lat, lon),
        blh,
        LAND_USE[getattr(a, "land_use", "grass")][0],
        t_air,
    )
    sv, sw = sigma_vw(
        u_star,
        obukhov,
        w_star,
        st.z[idx],
        blh,
        cls,
        getattr(a, "sigma_v_min", SIGMA_V_MIN_DEFAULT),
    )
    return turbulent_grow(
        st.sy[idx],
        st.sz[idx],
        sv,
        sw,
        obukhov > 0,
        dt_s,
        getattr(a, "spread_averaging", AVERAGING_DEFAULT_MIN),
    )


def run_model(  # noqa: PLR0915 - one time step, kept in one place on purpose
    a: argparse.Namespace,
    met: MetField,
    bins: Sequence[Bin],
    lat0: float,
    lon0: float,
) -> tuple[list[Record], list[Json]]:
    """Run the puff model.

    Each time step: release due puffs; look up stability, mixing height, rain and the
    wind at each puff's transport height; grow sigma along the Briggs curves; settle;
    move mass to and from the residual layer; remove mass by dry deposition (Zhang et
    al. 2001, or a fixed velocity), rain and the optional spray; record what the
    gridder needs; advect.

    Parameters
    ----------
    a
        Parsed options (see :func:`parse_args`).
    met
        Weather for the run.
    bins
        [(particle mass kg, mass fraction, settling velocity m/s)].
    lat0, lon0
        Release location.

    Returns
    -------
    tuple
        Per-step records for :func:`grid_fields`, and one summary per hour.
    """
    dt_s = a.dt
    n_steps = round(a.hours * 3600 / dt_s)
    steps_per_hour = round(3600 / dt_s)
    t_off = (a.start - met.t0).total_seconds() / 3600.0  # start offset in met hours

    puffs = build_puffs(a, bins)
    rel_times, m0, vs_all, pm_all = puffs["t"], puffs["m0"], puffs["vs"], puffs["pm"]
    resid = getattr(a, "residual_layer", True)
    st = PuffState.initial(puffs, residual=resid)
    budget = _Budget()
    rho_of = getattr(a, "rho_of", {})
    rho_all = np.array([rho_of.get(pm_, a.density) for pm_ in pm_all])
    d_all = (6.0 * pm_all / (math.pi * rho_all)) ** (1.0 / 3.0)
    size_resolved = getattr(a, "vd_extra", None) is None  # Zhang or Emerson, not --vd-extra
    if size_resolved:
        sc_all = schmidt_number(d_all, rho_all)
    else:
        vd_all = vs_all + a.vd_extra
    coslat0 = math.cos(math.radians(lat0))
    spray = _spray_zone(a, bins, pm_all, rho_of)

    spread_turbulence = getattr(a, "spread", "briggs") == "turbulence"
    records: list[Record] = []
    hourly: list[Json] = []
    for step in range(n_steps):
        t = step * dt_s
        hour = step // steps_per_hour
        new = (~st.released) & (rel_times <= t + 1e-6)
        st.m[new] = m0[new]
        st.released |= new
        idx = np.nonzero(st.released & ((st.m + st.mres) > m0 * 1e-9))[0]
        if len(idx):
            lat = lat0 + np.degrees(st.y[idx] / R_EARTH)
            lon = lon0 + np.degrees(st.x[idx] / (R_EARTH * coslat0))
            th = np.full(len(idx), t_off + (t + 0.5 * dt_s) / 3600.0)
            cls = met.sample("stab", th, lat, lon, nearest=True).astype(int)
            blh = met.sample("blh", th, lat, lon)
            pr = met.sample("precip", th, lat, lon)
            zt = np.clip(np.maximum(st.z[idx], 0.5 * np.minimum(st.sz[idx], blh)), 10.0, 3000.0)
            u, v = transport_wind(met, th, lat, lon, zt, cls, blh)
            ds = np.maximum(np.hypot(u, v), 0.5) * dt_s
            if spread_turbulence:
                st.sy[idx], st.sz[idx] = _turbulent_growth(
                    a, met, st, idx, (th, lat, lon), cls, blh, dt_s
                )
            else:
                st.sy[idx] = grow_sigma(st.sy[idx], cls, ds, SY_C, SY_K, SY_E)
                st.sz[idx] = grow_sigma(st.sz[idx], cls, ds, SZ_C, SZ_K, SZ_E)
            # Tilted puff: the centre sinks and stops at the ground. The reflected ground
            # factor would return settled particles to the air, so v_d (below) includes
            # settling to remove them: counted once (Ermak 1977; tests/test_dispersion.py).
            z_was = st.z[idx]
            st.z[idx] = np.maximum(z_was - vs_all[idx] * dt_s, 0.0)
            # a cut profile's top sinks with its centre (inf, never cut, stays inf)
            st.gtop[idx] = _settled_top(st.gtop[idx], z_was - st.z[idx])
            # the residual layer's mass settles too, until the lid is above it
            st.rset[idx] += vs_all[idx] * dt_s
            lid = _lid_over(st, idx, blh, residual=resid)
            # ground factors (1/m) of the share mixed evenly through the layer (residual
            # mass that mixed back down, or all of a puff that fills the layer) and of the
            # Gaussian share, as the residual-layer step leaves them
            gzx = _residual_layer_step(st, idx, blh) if resid else np.zeros(len(idx))
            gz = _gaussian_ground_factor(st, idx, lid)
            if size_resolved:
                u10 = np.hypot(met.sample("u", th, lat, lon), met.sample("v", th, lat, lon))
                vd_now = deposition_velocity(
                    d_all[idx],
                    vs_all[idx],
                    sc_all[idx],
                    u10,
                    a.land_use,
                    getattr(a, "deposition", "zhang"),
                )
            else:
                vd_now = vd_all[idx]
            kd = vd_now * gz
            kdx = vd_now * gzx
            kw = a.scavenging * pr
            inv_mass = 1.0 / pm_all[idx]
            cap: FloatArray | None = None
            if spray and t + dt_s > spray.t_on and t < spray.t_off:
                cap = _spray_capture(spray, st, idx, u, v, t, dt_s)
                held = st.m[idx]
                st.mmix[idx] -= cap * np.where(
                    held > 0, st.mmix[idx] / np.where(held > 0, held, 1.0), 0.0
                )
                st.m[idx] -= cap
                budget.spray += float(cap.sum())
                budget.wet += float(cap.sum())
            # each share is depleted at its own rate
            mm, mx = st.m[idx], st.mmix[idx]
            mg = mm - mx
            lost_g = mg * (1.0 - np.exp(-(kd + kw) * dt_s))
            lost_x = mx * (1.0 - np.exp(-(kdx + kw) * dt_s))
            lost = lost_g + lost_x
            dry_g = np.where(kd + kw > 0, kd / np.maximum(kd + kw, 1e-30), 1.0)
            dry_x = np.where(kdx + kw > 0, kdx / np.maximum(kdx + kw, 1e-30), 1.0)
            budget.dry += float(np.sum(lost_g * dry_g + lost_x * dry_x))
            budget.wet += float(np.sum(lost_g * (1 - dry_g) + lost_x * (1 - dry_x)))
            st.m[idx] = mm - lost
            st.mmix[idx] = np.minimum(mx - lost_x, st.m[idx])
            fell = lost
            if resid and np.any(kw > 0):
                held = st.mres[idx]
                st.rm[idx] *= np.exp(-kw * dt_s)[:, None]
                st.mres[idx] = st.rm[idx].sum(axis=1)
                washed = held - st.mres[idx]
                budget.wet += float(washed.sum())
                fell = lost + washed  # washed-out residual lead lands under the puff too
            # One record per step, so the gridder's running 60-minute window counts steps.
            # Concentration uses mid-step mass; deposition is what fell this step, with
            # what the spray caught as extra entries centred on the spray zone.
            x, y, sy = st.x[idx].copy(), st.y[idx].copy(), st.sy[idx].copy()
            air = ((mg - 0.5 * lost_g) * gz + (mx - 0.5 * lost_x) * gzx) * dt_s
            if spray and cap is not None:
                zeros = np.zeros(len(idx))
                x, y = np.concatenate((x, zeros)), np.concatenate((y, zeros))
                sy = np.concatenate((sy, np.full(len(idx), spray.half)))
                air = np.concatenate((air, zeros))
                fell = np.concatenate((fell, cap))
                inv_mass = np.concatenate((inv_mass, inv_mass))
            records.append((hour, x, y, sy, air, fell, inv_mass, (step + 1) % steps_per_hour == 0))
            st.x[idx] += u * dt_s
            st.y[idx] += v * dt_s
        if (step + 1) % steps_per_hour == 0:
            hourly.append(_hour_summary(st, m0, lat0, lon0, coslat0, budget))
    return records, hourly
