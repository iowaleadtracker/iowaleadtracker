"""The Lagrangian Gaussian puff model.

The model covers release, transport, growth, settling, the residual layer (Stull 2017),
dry and wet deposition, spray removal, and the hourly mass budget.

References
----------
Stull (2017), Practical Meteorology, sec. 18.3, the residual layer.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass, fields, replace
from typing import TYPE_CHECKING

import numpy as np

from .constants import R_EARTH
from .deposition import (
    LAND_USE,
    REGULATORY_SCHEMES,
    calpuff_mixed_layer_factor,
    deposition_velocity,
    regulatory_deposition_velocity,
    schmidt_number,
    slinn_efficiency,
    spray_coefficient,
)
from .dispersion import (
    MATCH_FLOOR,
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
    share_below,
    share_below_cut,
    spread_since_cut,
)
from .hybrid import VERTICALS, run_particles
from .met import MetField, WindColumn, transport_wind
from .source_term import HOTSPOT_CLOUD_HEIGHTS, HOTSPOT_CLOUD_SHARES, HOTSPOT_SIGMA_Z_FRAC
from .turbulence import AVERAGING_DEFAULT_MIN, SIGMA_V_MIN_DEFAULT, T_AIR_DEFAULT, sigma_vw
from .turbulence import grow as turbulent_grow
from .turbulence import scaling as turbulence_scaling

if TYPE_CHECKING:
    import argparse
    from collections.abc import Sequence

    from .types import Bin, BoolArray, FloatArray, IntArray, Json, Record

    # u* (m/s), L (m), w* (m/s) and air temperature (K) at each active puff
    SurfaceLayer = tuple[FloatArray, FloatArray, FloatArray, FloatArray | float]


def build_puffs(a: argparse.Namespace, bins: Sequence[Bin]) -> dict[str, FloatArray]:
    """Build the initial puff set: release times x cloud layers x particle-size bins.

    An explosion is one instant release, started as HotSpot starts it (Homann and Aluzzi
    2014, pp. 7-27 to 7-28). Five layers from the ground to 0.8 x the Church cloud top hold
    4, 16, 25, 35 and 20% of the material. Each layer has a vertical sigma of 0.2 x the top
    and a horizontal sigma of ``--sigma-y-frac`` x the top. Other releases are a train
    of puffs at ``--release-height`` over ``--release-duration``.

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
    the layer, to the depth ``dmix`` (NaN when there is none). The rest of ``m`` keeps the
    puff's Gaussian profile. After the lid cuts that profile, ``gtop`` is the height of the
    cut, ``gsz`` is its sigma_z then and ``gref`` is the lid it was reflected under (inf:
    the ground only). ``gtop`` is inf for a profile never cut. ``plid`` is last step's
    mixing height, NaN before a puff's first step.

    With the residual layer on, ``mres`` is the mass cut off above the lid, held by height
    in ``RES_DZ`` bins. ``rm`` is the mass in each bin, between ``rlo`` and ``rhi``. With
    ``--residual-return height``, ``msin`` is held mass that settled back below the lid, by
    height in bins of its own. ``sm`` is the mass in each of these bins, between ``slo``
    and ``shi``. ``sv`` is the puff's sigma_z squared (m2) when the mass settled in
    (weighted by mass). All of them ride on the puff's settling: a height there is ``rset``
    above the air's.

    For ``--puff-split calpuff``, ``split_on`` is whether the puff may split
    (:func:`_split_puffs`).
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
    msin: FloatArray
    sm: FloatArray
    slo: FloatArray
    shi: FloatArray
    sv: FloatArray
    split_on: BoolArray

    @classmethod
    def initial(cls, puffs: dict[str, FloatArray], *, residual: bool = True) -> PuffState:
        """Return unreleased puffs at the source with their starting heights and sizes."""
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
            msin=np.zeros(n),
            sm=np.zeros((n, bins)),
            slo=np.full((n, bins), np.inf),
            shi=np.full((n, bins), -np.inf),
            sv=np.zeros((n, bins)),
            split_on=np.ones(n, bool),
        )

    def extend(self, parents: IntArray) -> IntArray:
        """Append a copy of each puff in ``parents``; return the new puffs' indices."""
        n = len(self.x)
        for f in fields(self):
            arr = getattr(self, f.name)
            setattr(self, f.name, np.concatenate((arr, arr[parents])))
        out: IntArray = np.arange(n, n + len(parents))
        return out


@dataclass
class _DryDeposition:
    """How each puff deposits: its particles and the ``--deposition`` scheme.

    ``sc`` is the Schmidt number of Zhang's and Emerson's schemes. ``fixed`` is
    ``v_g + --vd-extra``, which replaces any scheme.
    """

    scheme: str
    land_use: str
    d: FloatArray
    vs: FloatArray
    sc: FloatArray | None
    fixed: FloatArray | None

    @property
    def regulatory(self) -> bool:
        """Whether the scheme is ISC3's, CALPUFF's or AERMOD's, from u*, L and w*."""
        return self.fixed is None and self.scheme in REGULATORY_SCHEMES

    def velocities(
        self,
        met: MetField,
        where: tuple[FloatArray, FloatArray, FloatArray],
        idx: IntArray,
        blh: FloatArray,
        surface: SurfaceLayer | None,
    ) -> tuple[FloatArray, FloatArray]:
        """Return v_d (m/s) of each active puff's Gaussian share and of its mixed share.

        They differ only with CALPUFF's scheme, which slows the deposition of mass mixed
        through the layer (:func:`deposition.calpuff_mixed_layer_factor`).
        """
        if self.fixed is not None:
            return self.fixed[idx], self.fixed[idx]
        if self.regulatory:
            if surface is None:
                msg = f"the {self.scheme} deposition scheme needs u*, L and w*"
                raise ValueError(msg)
            u_star, obukhov, w_star, t_air = surface
            vd = regulatory_deposition_velocity(
                self.scheme,
                self.d[idx],
                self.vs[idx],
                u_star,
                obukhov,
                w_star,
                LAND_USE[self.land_use][0],
                t_air,
            )
            if self.scheme == "calpuff":
                return vd, vd * calpuff_mixed_layer_factor(vd, u_star, w_star, blh)
            return vd, vd
        if self.sc is None:
            msg = "Zhang's and Emerson's schemes need the Schmidt numbers"
            raise ValueError(msg)
        th, lat, lon = where
        u10 = np.hypot(met.sample("u", th, lat, lon), met.sample("v", th, lat, lon))
        vd = deposition_velocity(
            self.d[idx], self.vs[idx], self.sc[idx], u10, self.land_use, self.scheme
        )
        return vd, vd


def _grow_dry(dry: _DryDeposition, parents: IntArray) -> _DryDeposition:
    """Return ``dry`` with each new puff, a piece of a ``parents`` puff, given its particles."""

    def ext(arr: FloatArray) -> FloatArray:
        return np.concatenate((arr, arr[parents]))

    def ext_or_none(arr: FloatArray | None) -> FloatArray | None:
        return None if arr is None else ext(arr)

    return replace(
        dry, d=ext(dry.d), vs=ext(dry.vs), sc=ext_or_none(dry.sc), fixed=ext_or_none(dry.fixed)
    )


@dataclass
class _Budget:
    """Running totals of mass removed, kg, and of cuts that missed their ground factor."""

    dry: float = 0.0
    wet: float = 0.0
    spray: float = 0.0
    missed_cuts: int = 0


# The residual-layer step acts on changes in the mixing height from one step to the next.
# Thus it needs a floor below which a change is rounding, not weather. The model
# interpolates the lid in space and time. Where the lid holds steady, the result can still
# differ from the last step's in the last bits, either way (about 1e-13 m at 800 m). A
# fall, or a rise into the residual layer, counts only when it is more than this share of
# the lid. This is a micrometer at 1 km, far too little to matter on a map and millions of
# times the rounding.
#
# The model doesn't carry a smaller fall over to the next step, so at most a micrometer a
# step goes unseen. It does carry a smaller rise over, because the residual mass stays
# where it was cut.
LID_RTOL = 1e-9
# The model leaves a transfer to the residual layer in the puff if the transfer is smaller
# than this share of the puff's mass. Such a transfer changes nothing on a map, and a
# residual layer made of rounding error only makes work for every later step.
RESIDUAL_MIN_SHARE = 1e-9
# The lowest a cut profile's top sinks to, m (see :func:`_settled_top`).
SETTLED_TOP_MIN = 1.0
# A repeated cut misses when it changes the air at the ground by more than this share of
# itself (:func:`_cut_gaussian`). matching_cut's search ends at 1e-13. But at 1.6 lids of
# spread, the switch to an even profile moves a ground factor by up to 7e-6
# (:func:`ground_factor`), and no cut on the path can give the values in between.
CUT_MATCH_RTOL = 1e-5
# The least spread (m) of lead settled in below the lid (see :func:`_settled_in`). This is a
# guard: with it, a bin with no depth (all its mass at one height) still has a profile. No
# known path makes one, and the thinnest seen in the validation runs is 6 micrometers.
SETTLED_SPREAD_MIN = 1e-6
# The model holds the residual layer by height, in bins this deep (m) up to RES_TOP (m)
# above the ground. It keeps mass cut off higher in the top bin, with its true bounds. A
# bin keeps the bounds of the mass in it. Thus if a lid that wobbles within a bin cuts off
# mass and mixes it back down, the mass goes back as it came. 20 m is a few steps of an
# evening's fall.
RES_DZ = 20.0
RES_TOP = 5000.0
RES_BINS = round(RES_TOP / RES_DZ)


#: ``--residual-return``: where held mass goes when it is under the lid.
#:
#: - ``height`` (the default): what the lid grows up to mixes evenly. What settles below
#:   the lid stays at its own height. From then on, it spreads as the puff does, until it
#:   spreads through the layer.
#: - ``mixed``: all of it mixes evenly through the layer (an earlier version of this rule,
#:   never on the site).
#: - ``held``: held mass doesn't settle, so only a lid that rises brings it back (an
#:   extreme, not an estimate).
RESIDUAL_RETURNS = ("height", "mixed", "held")


def _residual_layer_step(
    st: PuffState,
    idx: IntArray,
    blh: FloatArray,
    returns: str = "height",
    budget: _Budget | None = None,
) -> FloatArray:
    """Move mass between the mixed layer and the residual layer for one step.

    Every puff is under the lid ``blh``. The step cuts off from the ground whatever part of
    the puff is above the lid. This happens at release, and whenever the lid falls below
    where the puff has spread (around sunset). The step holds the cut-off mass where it was
    cut, by height (:data:`RES_DZ` bins). This mass rides along with the puff and settles
    with it (unless ``returns`` is ``"held"``). It neither deposits nor adds to ground-level
    air, but rain still washes it out.

    The part that the lid grows back up to, or that settles down to the lid, comes back.
    Without this step, a lid that falls folds the whole puff into the shallow night layer
    and overstates ground levels downwind.

    The step entrains the mass that the lid grows back up to. This mass mixes evenly
    through the layer it rejoins (``mmix``), as CALPUFF entrains its layer aloft into the
    mixed layer (Scire et al. 2000, p. 2-114). With ``returns`` ``"mixed"``, mass that
    settles down below the lid also mixes evenly.

    With ``"height"``, the step doesn't entrain the mass that settles down. This mass moves
    to the settled-in bins at its own height (``msin``). There, :func:`_deposit_settled_in`
    gives it air at the ground and deposition as a Gaussian at that height. The Gaussian
    spreads as the puff spread since the mass settled in. When that spread is
    ``WELL_MIXED_SIGMA_Z`` times the lid, the mass joins the mixed share
    (:func:`_mix_settled_in`). If the lid falls below some of it again, the step holds that
    part again.

    The rest of the puff keeps the profile it had, until the puff fills the layer and all
    of it counts as mixed. The step cuts each share by its own profile: the mixed share
    evenly, the Gaussian share by :func:`_cut_gaussian`.

    The function updates ``st`` in place. It returns the ground factor (1/m) of the mixed
    share for the active puffs, 0 where a puff has none. The Gaussian share's ground factor
    is :func:`_gaussian_ground_factor`'s. With ``budget``, it adds the cuts that missed
    their ground factor to ``budget.missed_cuts`` (:func:`_cut_gaussian`).

    References
    ----------
    Stull (2017), Practical Meteorology, sec. 18.3, the residual layer; Scire, Strimaitis
    and Yamartino (2000), sec. 2.7.1, p. 2-114.
    """
    mi, mx, dm = st.m[idx], st.mmix[idx], st.dmix[idx]
    if returns == "height":
        # held mass below both the last lid and this lid settled in (none at a puff's first
        # step). Settled-in mass that the lid fell below is held again. Then what is still
        # held below the lid is what the lid grew up to.
        pl = st.plid[idx]
        _move_bins(st, idx, np.where(np.isnan(pl), -np.inf, np.minimum(pl, blh)), settle=True)
        _move_bins(st, idx, blh, settle=False)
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
    res_g = _cut_gaussian(st, idx, blh, mi - mx, mi, budget)
    st.m[idx] = mi - res_x - res_g + back
    # mass that mixes back down joins the mixed share. All the coupled mass counts as mixed
    # through the layer when the puff fills it. For a puff cut by the lid, this is when it
    # spread that far since the cut (see :func:`ground_factor_cut`).
    sz, gtop = st.sz[idx], st.gtop[idx]
    spread = np.where(np.isfinite(gtop), spread_since_cut(sz, st.gsz[idx]), sz)
    mixed_now = spread > WELL_MIXED_SIGMA_Z * blh
    settled = _mix_settled_in(st, idx, blh)
    st.m[idx] += settled
    back = back + settled
    st.mmix[idx] = np.where(mixed_now, st.m[idx], np.minimum(mx - res_x + back, st.m[idx]))
    if mixed_now.any():
        k = idx[mixed_now]
        st.gtop[k], st.gsz[k], st.gref[k] = np.inf, np.nan, np.inf
    dm = np.where(lay | mixed_now | (back > 0), blh, np.nan)
    st.dmix[idx] = dm
    st.plid[idx] = blh
    out: FloatArray = np.where(np.isfinite(dm), 1.0 / np.where(np.isfinite(dm), dm, 1.0), 0.0)
    return out


#: ``--transport-height``: the height whose wind moves a puff. ``center``: the puff's
#: center (at least half its sigma_z, below the lid). ``lid``: that, but no higher than the
#: lid (a test of how much the height matters after sunset, not a fix or a bound).
#: ``depth``: the wind averaged over the depth the puff's mass fills, as CALPUFF moves a
#: puff (see :func:`_transport_depth`).
TRANSPORT_HEIGHTS = ("center", "lid", "depth")
# Transport heights stop here, m: the top of the weather sources' useful winds.
TRANSPORT_TOP = 3000.0


def _transport(
    met: MetField,
    st: PuffState,
    idx: IntArray,
    where: tuple[FloatArray, FloatArray, FloatArray],
    cls: IntArray,
    blh: FloatArray,
    mode: str,
) -> tuple[FloatArray, FloatArray]:
    """Return the wind (m/s, east and north) that moves each active puff this step.

    This is the wind at the puff's transport height (:func:`met.transport_wind`). The
    height is the puff's center, but at least half its sigma_z below the lid, between 10
    and 3000 m. With ``mode`` ``"lid"``, that height is no higher than the lid. Either way,
    the whole puff, with the mass held above the lid, moves with one wind.

    With ``mode`` ``"depth"``, the function averages the wind over the depth that the puff's
    mass fills instead (:func:`_transport_depth`), as CALPUFF moves a puff (Scire et al.
    2000, sec. 2.2.4). ``--puff-split calpuff`` then also lets the mass held aloft go its
    own way (:func:`_split_puffs`).

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), sec. 2.2.4, p. 2-37.
    """
    if mode == "depth":
        return _transport_depth(met, st, idx, where, cls, blh)
    th, lat, lon = where
    zt = np.clip(np.maximum(st.z[idx], 0.5 * np.minimum(st.sz[idx], blh)), 10.0, TRANSPORT_TOP)
    if mode != "center":
        zt = np.minimum(zt, np.clip(blh, 10.0, TRANSPORT_TOP))
    u, v = transport_wind(met, th, lat, lon, zt, cls, blh)
    return u, v


def _transport_depth(
    met: MetField,
    st: PuffState,
    idx: IntArray,
    where: tuple[FloatArray, FloatArray, FloatArray],
    cls: IntArray,
    blh: FloatArray,
) -> tuple[FloatArray, FloatArray]:
    """Return the wind averaged over the depth each active puff's mass fills (m/s, u and v).

    CALPUFF moves each puff with the wind averaged from the bottom to the top of the puff
    (Scire et al. 2000, sec. 2.2.4; CALPUFF 5.8.5's PUFFDZ):

    - for a puff Gaussian in the vertical, from z - sigma_z to z + sigma_z, cut at the
      ground, and in classes A to D at the mixing height;
    - for a puff mixed through the layer, over the layer.

    This model holds a puff's mass in shares. Thus it averages each share's wind over the
    depth that share fills. It does this exactly with :meth:`WindColumn.mean`, over the
    profile that :func:`met.transport_wind` uses, up to ``TRANSPORT_TOP``. The depths are:

    - the Gaussian share: from z - sigma_z to z + sigma_z, under the lid in every class,
      and under its cut if the lid cut it. The lid limit is the model's choice, because the
      bins hold what is above the lid. For a share whose center is above that limit, the
      depth is from sigma_z below the limit up to the limit.
    - the mixed share: from the ground to the depth it is mixed to;
    - each bin of mass held aloft or settled in below the lid: over that bin.

    The puff moves with the mean of these winds weighted by mass, so its mass's center
    moves as the mass does. CALPUFF's two-layer puff (code 6) has one layer for both
    shares, from the ground to the top of its column (ZIMAX). CALPUFF raises the bottom of
    that layer when the layer aloft holds more than twice the mass of the one below. This
    is a coarser weighting by mass.

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), sec. 2.2.4, p. 2-37.
    """
    th, lat, lon = where
    n = len(idx)
    col = WindColumn.sample(met, th, lat, lon, cls, blh)
    rows = np.arange(n)
    top = TRANSPORT_TOP
    mx = st.mmix[idx]
    mg = np.maximum(st.m[idx] - mx, 0.0)
    sz = st.sz[idx]
    cap = np.minimum(blh, st.gtop[idx])
    c = np.minimum(st.z[idx], cap)
    gu, gv = col.mean(
        np.minimum(np.maximum(c - sz, 0.0), top), np.minimum(np.minimum(c + sz, cap), top), rows
    )
    dm = np.where(np.isfinite(st.dmix[idx]), st.dmix[idx], blh)
    xu, xv = col.mean(np.zeros(n), np.minimum(dm, top), rows)
    su, sv, w = mg * gu + mx * xu, mg * gv + mx * xv, mg + mx
    for held, bm, blo, bhi in ((st.mres, st.rm, st.rlo, st.rhi), (st.msin, st.sm, st.slo, st.shi)):
        has = np.nonzero(held[idx] > 0)[0]
        if not len(has):
            continue
        k = idx[has]
        r, b = np.nonzero(bm[k] > 0)
        pos, row = has[r], k[r]
        off = st.rset[row]
        lo = np.clip(blo[row, b] - off, 0.0, top)
        hi = np.clip(bhi[row, b] - off, 0.0, top)
        bu, bv = col.mean(lo, hi, pos)
        mass = bm[row, b]
        su += np.bincount(pos, mass * bu, n)
        sv += np.bincount(pos, mass * bv, n)
        w += np.bincount(pos, mass, n)
    some = w > 0
    zt = np.clip(np.maximum(st.z[idx], 0.5 * np.minimum(sz, blh)), 10.0, top)
    u0, v0 = col.at(zt, rows)
    u = np.where(some, su / np.where(some, w, 1.0), u0)
    v = np.where(some, sv / np.where(some, w, 1.0), v0)
    return u, v


#: ``--puff-split``: ``none`` (the default) or ``calpuff``, CALPUFF's vertical puff
#: splitting (:func:`_split_puffs`).
PUFF_SPLITS = ("none", "calpuff")
# CALPUFF's defaults (Scire et al. 2000, Input Group 12):
# - NSPLIT: the pieces a split makes;
# - ZISPLIT: the least mixing height (m) a split needs;
# - ROLDMAX: the most the mixing height may be of the highest the puff has seen;
# - IRESPLIT: the hour of the day (local) at which every puff may split again.
SPLIT_PIECES = 3
SPLIT_MIN_LID = 100.0
SPLIT_MAX_RATIO = 0.25
SPLIT_HOUR = 17


def _column_top(st: PuffState, idx: IntArray) -> FloatArray:
    """Return the top (m) of the column the puffs ``idx`` fill, CALPUFF's ZIMAX for a split.

    This is the top of a top-hat with the column's mass, mean height and highest density.
    The function takes the mass under the lid (settled-in lead too) as spread evenly up to
    the lid at the last step. It takes the mass held aloft in its bins where they are now.

    For lead mixed evenly through a layer, the top is the layer's top, where CALPUFF holds
    ZIMAX for a mixed puff. For a Gaussian, the top is its center plus (pi/2)^(1/2)
    sigma_z. This is the top-hat top (PTOP0) that CALPUFF takes for a puff in two layers
    (Exponent 2015, VMASS). A far tail of the held mass doesn't raise the top. The top is
    at least the lid.

    References
    ----------
    Exponent (2015), CALPUFF 5.8.5, subroutine VMASS (ZIMAX, PTOP0 and HLID).
    """
    lid = np.maximum(st.plid[idx], 1.0)
    under = st.m[idx] + st.msin[idx]
    rm = st.rm[idx]
    held = rm > 0
    lo = np.where(held, st.rlo[idx], 0.0)
    hi = np.where(held, st.rhi[idx], 0.0)
    mid = 0.5 * (lo + hi) - st.rset[idx][:, None]
    total = under + rm.sum(axis=1)
    some = total > 0
    mean = (0.5 * under * lid + (rm * mid).sum(axis=1)) / np.where(some, total, 1.0)
    dense = np.where(held, rm / np.maximum(hi - lo, 1.0), 0.0).max(axis=1, initial=0.0)
    peak = np.maximum(np.maximum(under / lid, dense), 1e-300)
    top: FloatArray = np.maximum(lid, np.where(some, mean + 0.5 * total / peak, lid))
    return top


def _split_puffs(st: PuffState, idx: IntArray) -> tuple[IntArray, FloatArray]:
    """Split, as CALPUFF does, the puffs ``idx`` whose lid has collapsed under them.

    CALPUFF splits a puff that is mixed evenly through the layer (code 6, mass both under
    and above the lid). It does this when the puff's mixing height falls to a small part of
    the top of the column that the puff fills. CALPUFF cuts the column, of depth H, at H/2,
    H/4, ... into ``SPLIT_PIECES`` pieces. Thus only the thinnest piece, at the bottom,
    touches the ground. Each piece then moves with the wind averaged over its own depth. The
    other pieces reach the ground only when a mixing height that rises reaches them.

    Once an hour, a puff splits if these conditions are true:

    - its split flag is on;
    - it has mass under the lid;
    - the lid at its last step was more than ``SPLIT_MIN_LID`` and less than
      ``SPLIT_MAX_RATIO`` of H.

    Every piece's flag is then off until the hour from ``SPLIT_HOUR`` local standard time
    (Scire et al. 2000, sec. 2.2.4; CALPUFF 5.8.5's SPLIT). A puff still Gaussian in the
    vertical does not split.

    H is CALPUFF's ZIMAX, the top of the column that the puff fills (:func:`_column_top`).
    The conditions are as given by Scire et al. (2000), with two differences. The guide
    uses the last hour's mixing height, and the model the lid at the puff's last step. The
    guide compares it with the highest mixing height that the puff met, and the model with
    H. For a puff mixed through a layer, H is that layer's top.
    Here the puff's mass under the lid is mixed through the layer (all of ``m`` is the
    mixed share). The mass above the lid is the residual layer's. The bins hold it at the
    heights where the lid left it as it fell (``rset`` below them now).

    These stay in the puff, which becomes the bottom piece: the mass under the lid,
    anything settled in below it, and the bins whose middles are under H/4. Each piece
    above is a new puff that holds the bins whose middles are in its slice. The top piece
    holds everything above H/2. A bin goes whole to one piece. A bin is ``RES_DZ`` deep, so
    a piece's share is off by at most half a bin's mass at each cut.

    As in CALPUFF, a piece starts where the puff is, with its sizes and center height. A
    slice with no mass makes no puff. A puff with no mass above H / 2^(SPLIT_PIECES - 1)
    does not split. The function returns the parent of each new puff and its share of the
    parent's mass.

    References
    ----------
    Scire, Strimaitis and Yamartino (2000), sec. 2.2.4, pp. 2-37 to 2-39, and Input
    Group 12.
    """
    m = st.m[idx]
    column = _column_top(st, idx)
    go = (
        st.split_on[idx]
        & (m > 0)
        & (st.mmix[idx] >= m * (1.0 - 1e-9))
        & (st.mres[idx] > 0)
        & (st.plid[idx] > SPLIT_MIN_LID)
        & (st.plid[idx] < SPLIT_MAX_RATIO * column)
    )
    none = (np.zeros(0, int), np.zeros(0))
    if not go.any():
        return none
    k = idx[go]
    h = column[go]
    total = st.m[k] + st.mres[k] + st.msin[k]
    rm, rlo, rhi = st.rm[k], st.rlo[k], st.rhi[k]
    # each bin goes whole to the piece its middle is in, so the pieces hold the bins the
    # puff held (a bin is at most RES_DZ deep)
    left = rm > 0
    mid = np.where(left, 0.5 * (np.where(left, rlo, 0.0) + np.where(left, rhi, 0.0)), -np.inf)
    mid -= st.rset[k][:, None]
    pieces = []
    for j in range(1, SPLIT_PIECES):  # the top piece first: cut at H/2, then H/4, ...
        sel = left & (mid >= (h / 2.0**j)[:, None])
        left &= ~sel
        pieces.append(
            (np.where(sel, rm, 0.0), np.where(sel, rlo, np.inf), np.where(sel, rhi, -np.inf))
        )
    rm, rlo, rhi = (
        np.where(left, rm, 0.0),
        np.where(left, rlo, np.inf),
        np.where(left, rhi, -np.inf),
    )
    took = np.stack([p[0].sum(axis=1) for p in pieces], axis=1)  # (puffs, pieces)
    splits = took.sum(axis=1) > 0
    if not splits.any():
        return none
    st.split_on[k[splits]] = False
    parents, shares = [], []
    for j, (out, o_lo, o_hi) in enumerate(pieces):
        make = splits & (took[:, j] > 0)
        if not make.any():
            continue
        par = k[make]
        new = st.extend(par)
        st.m[new], st.mmix[new], st.dmix[new] = 0.0, 0.0, np.nan
        st.gtop[new], st.gsz[new], st.gref[new] = np.inf, np.nan, np.inf
        st.rm[new], st.rlo[new], st.rhi[new] = out[make], o_lo[make], o_hi[make]
        st.mres[new] = st.rm[new].sum(axis=1)
        st.sm[new], st.slo[new], st.shi[new], st.sv[new] = 0.0, np.inf, -np.inf, 0.0
        st.msin[new] = 0.0
        st.split_on[new] = False
        parents.append(par)
        shares.append(st.mres[new] / total[make])
    keep = splits
    st.rm[k[keep]], st.rlo[k[keep]], st.rhi[k[keep]] = rm[keep], rlo[keep], rhi[keep]
    st.mres[k[keep]] = st.rm[k[keep]].sum(axis=1)
    return np.concatenate(parents), np.concatenate(shares)


def _split_bins(
    m: FloatArray, lo: FloatArray, hi: FloatArray, level: FloatArray, *, below: bool
) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]:
    """Split bins of mass ``m``, spread evenly between ``lo`` and ``hi``, at ``level``.

    The function returns the part below ``level`` (``below``) or above it, as each bin's
    mass and bounds. Then it returns the rest in the same way. An empty bin's bounds are
    inf and -inf.
    """
    held = m > 0
    if below:
        full = held & (hi <= level)
        part = held & ~full & (lo < level)
        cut = np.where(part, (level - lo) / np.where(part, hi - lo, 1.0), 0.0)
        t_lo, t_hi, r_lo, r_hi = lo, np.where(full, hi, level), np.where(part, level, lo), hi
    else:
        full = held & (lo >= level)
        part = held & ~full & (hi > level)
        cut = np.where(part, (hi - level) / np.where(part, hi - lo, 1.0), 0.0)
        t_lo, t_hi, r_lo, r_hi = np.where(full, lo, level), hi, lo, np.where(part, level, hi)
    out = m * np.where(full, 1.0, cut)
    took, gone = out > 0, full | ~held
    return (
        out,
        np.where(took, t_lo, np.inf),
        np.where(took, t_hi, -np.inf),
        np.where(full, 0.0, m - out),
        np.where(gone, np.inf, r_lo),
        np.where(gone, -np.inf, r_hi),
    )


def _residual_return(st: PuffState, idx: IntArray, blh: FloatArray) -> FloatArray:
    """Take out of the residual layer the mass the lid ``blh`` is now above, and return it, kg.

    Within a bin, the mass is spread evenly between its bounds. Thus a lid partway through
    a bin takes the share below it and leaves the bin's bottom at the lid.
    """
    back = np.zeros(len(idx))
    has = st.mres[idx] > 0
    if not has.any():
        return back
    k = idx[has]
    # the lid in the residual mass's frame, which rides on the puff's settling
    level = (blh[has] * (1.0 - LID_RTOL) + st.rset[k])[:, None]
    out, _, _, st.rm[k], st.rlo[k], st.rhi[k] = _split_bins(
        st.rm[k], st.rlo[k], st.rhi[k], level, below=True
    )
    st.mres[k] = st.rm[k].sum(axis=1)
    back[has] = out.sum(axis=1)
    return back


def _move_bins(st: PuffState, idx: IntArray, height: FloatArray, *, settle: bool) -> None:
    """Move mass between the residual layer's bins and the settled-in bins.

    With ``settle``, held mass below ``height`` (m) moves to the settled-in bins. Without
    it, settled-in mass above ``height`` moves back to the held bins. A piece keeps its bin
    (they ride in the same frame), and a bin that gets a piece takes in its bounds.
    """
    src = (st.rm, st.rlo, st.rhi) if settle else (st.sm, st.slo, st.shi)
    dst = (st.sm, st.slo, st.shi) if settle else (st.rm, st.rlo, st.rhi)
    has = (st.mres if settle else st.msin)[idx] > 0
    if not has.any():
        return
    k = idx[has]
    level = (height[has] * (1.0 - LID_RTOL) + st.rset[k])[:, None]
    out, t_lo, t_hi, src[0][k], src[1][k], src[2][k] = _split_bins(
        src[0][k], src[1][k], src[2][k], level, below=settle
    )
    if settle:
        # what settles in starts to spread from here: the puff's sigma_z^2 now, by mass
        both = st.sm[k] + out
        sz2 = np.broadcast_to((st.sz[k] ** 2)[:, None], both.shape)
        st.sv[k] = np.where(
            out > 0, (st.sm[k] * st.sv[k] + out * sz2) / np.where(out > 0, both, 1.0), st.sv[k]
        )
    dst[0][k] += out
    dst[1][k] = np.minimum(dst[1][k], t_lo)
    dst[2][k] = np.maximum(dst[2][k], t_hi)
    st.mres[k], st.msin[k] = st.rm[k].sum(axis=1), st.sm[k].sum(axis=1)


def _settled_in(
    st: PuffState, idx: IntArray
) -> tuple[IntArray, IntArray, FloatArray, FloatArray, FloatArray]:
    """Find the mass that settled in below the lid, by bin (see :func:`_move_bins`).

    The function returns these values for each settled-in bin of the active puffs with
    mass:

    - its puff (a position in ``idx``);
    - its bin;
    - its mass (kg);
    - the height (m) of its middle, at least 0;
    - its spread (m).

    The spread starts as deep as the bin's mass was when it settled in (its depth over
    sqrt 12). Since then, it grew as the puff's spread grew (its growth in sigma_z squared
    since then). This is how the share that the lid cut spreads from its cut
    (:func:`spread_since_cut`). The spread is at least ``SETTLED_SPREAD_MIN``.
    """
    has = np.nonzero(st.msin[idx] > 0)[0]
    k = idx[has]
    r, c = np.nonzero(st.sm[k] > 0)
    rows = k[r]
    lo, hi = st.slo[rows, c], st.shi[rows, c]
    z = np.maximum(0.5 * (lo + hi) - st.rset[rows], 0.0)
    spread = np.sqrt(np.maximum(st.sz[rows] ** 2 - st.sv[rows, c], 0.0) + (hi - lo) ** 2 / 12.0)
    return has[r], c, st.sm[rows, c], z, np.maximum(spread, SETTLED_SPREAD_MIN)


def _mix_settled_in(st: PuffState, idx: IntArray, blh: FloatArray) -> FloatArray:
    """Mix through the layer the settled-in mass that spread through it, and return it, kg.

    A bin counts as mixed through the layer when its spread (:func:`_settled_in`) is
    ``WELL_MIXED_SIGMA_Z`` times the mixing height ``blh``, as a whole puff does.
    """
    out = np.zeros(len(idx))
    if not st.msin[idx].any():
        return out
    pos, col, m_in, _, spread = _settled_in(st, idx)
    go = spread > WELL_MIXED_SIGMA_Z * blh[pos]
    if go.any():
        rows, cols = idx[pos[go]], col[go]
        st.sm[rows, cols], st.slo[rows, cols], st.shi[rows, cols] = 0.0, np.inf, -np.inf
        st.msin[idx] = st.sm[idx].sum(axis=1)
        out += np.bincount(pos[go], m_in[go], len(idx))
    return out


def _deposit_settled_in(
    st: PuffState, idx: IntArray, lid: FloatArray, vd: FloatArray, dt_s: float
) -> tuple[FloatArray, FloatArray]:
    """Deposit the mass that settled in below the lid, for one step.

    Each settled-in bin's mass (:func:`_settled_in`) is a Gaussian at its own height, with
    the spread it got since it settled in. The Gaussian reflects at the ground and the lid,
    and deposits at ``vd`` (m/s, the Gaussian share's speed). The function updates ``st``
    in place. For each active puff, it returns the mass deposited (kg) and the mid-step
    mass times ground factor (kg/m) of what is left, for the air at the ground.
    """
    dep, air = np.zeros(len(idx)), np.zeros(len(idx))
    if not st.msin[idx].any():
        return dep, air
    pos, col, m_in, z_in, s_in = _settled_in(st, idx)
    g_in = ground_factor(z_in, s_in, lid[pos])
    lost = m_in * (1.0 - np.exp(-vd[pos] * g_in * dt_s))
    st.sm[idx[pos], col] -= lost
    st.msin[idx] = st.sm[idx].sum(axis=1)
    dep += np.bincount(pos, lost, len(idx))
    air += np.bincount(pos, (m_in - 0.5 * lost) * g_in, len(idx))
    return dep, air


def _add_band(
    st: PuffState,
    k: IntArray,
    lo: FloatArray,
    hi: FloatArray,
    mass: FloatArray,
    profile: tuple[FloatArray, FloatArray, FloatArray] | None,
) -> None:
    """Add ``mass`` (kg) cut off between heights ``lo`` and ``hi`` to puffs ``k``'s residual layer.

    The function spreads the mass over the bins as ``profile`` has it: ``(h, sz, ref)`` for
    the share of a reflected Gaussian (:func:`share_below`; ``hi`` may be inf), ``None`` for
    evenly.
    """
    top = hi
    if profile is not None:
        h, sz, ref = profile
        top = np.where(np.isfinite(hi), hi, np.maximum(lo, h + 8.0 * sz))
    rset = st.rset[k]
    s_lo, s_hi = lo + rset, top + rset
    b_lo = np.clip(np.floor(s_lo / RES_DZ), 0, RES_BINS - 1).astype(int)
    b_hi = np.floor(s_hi / RES_DZ)
    # a top on (or within rounding above) a bin's edge ends the band in the bin below it.
    # Thus no piece is a bare edge. The last piece also takes the profile's tail above top.
    b_hi = np.where((s_hi - b_hi * RES_DZ < 1e-9 * RES_DZ) & (b_hi > b_lo), b_hi - 1, b_hi)
    b_hi = np.clip(b_hi, b_lo, RES_BINS - 1).astype(int)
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
    st: PuffState,
    idx: IntArray,
    blh: FloatArray,
    mg: FloatArray,
    mi: FloatArray,
    budget: _Budget | None = None,
) -> FloatArray:
    """Cut off the Gaussian share above the lid ``blh``, and return the mass cut off, kg.

    The function cuts the share when a puff is released (its profile is then the
    ground-reflected Gaussian). It also cuts the share when the lid fell since the last
    step. Under a lid, a puff never cut has the Gaussian reflected between the ground and
    that lid (:func:`ground_factor`'s profile). Thus its cut is exact, and what stays is
    that profile below the new lid.

    A puff cut before spread since then from its cut profile (:func:`ground_factor_cut`),
    up toward the last lid. The function keeps the share of that profile below the new lid
    (:func:`share_below_cut`), even where the lid stays above the last cut. No single cut
    describes what stays. Thus the function describes it as one cut at a virtual height and
    time that gives the air at the ground it had (:func:`matching_cut`).

    Either way, the cut leaves the air at the ground as it was, however far the lid falls
    and wherever it is against the puff's center. A version never on the site cut a puff
    cut before as one of two profiles near its own, the nearer at the ground. There, a cut
    could change the air at the ground by up to 3 times in one step.

    A cut misses when :func:`matching_cut` finds no cut on its path with that air at the
    ground, and takes the nearest. With ``budget``, the function counts each cut that
    changes the air at the ground by more than 1e-5 of itself (``budget.missed_cuts``).
    The run log gives the count. A version never on the site took the share kept as
    1 minus the share above the lid. Far out in the tail, that left no digits, and the cut
    missed. It also took that share from an image sum past the spread at which the image
    sum is exact. There, the cut could miss by up to 5%.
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
        kept[s] = share_below_cut(lid[s], z[s], sz[s], gsz[s], gref[s], gtop[s], pl[s])
    res = mg[act] * (1.0 - kept)
    moves = res > RESIDUAL_MIN_SHARE * mi[act]
    if moves.any():
        c = moves
        # a profile never cut is cut at the lid now. One cut before keeps its own shape
        # and is cut lower, where the air at the ground stays what it was.
        new_top, new_sz, new_ref = lid.copy(), sz.copy(), ref.copy()
        again = c & spread
        if again.any():
            a = np.nonzero(again)[0]
            now = ground_factor_cut(z[a], sz[a], gsz[a], gref[a], gtop[a], pl[a])
            target = now / np.maximum(kept[a], 1e-300)
            top_max = np.minimum(lid[a], gref[a])
            new_top[a], new_sz[a], new_ref[a] = matching_cut(
                z[a], sz[a], gsz[a], gref[a], pl[a], top_max, lid[a], target
            )
            if budget is not None:
                got = ground_factor_cut(z[a], sz[a], new_sz[a], new_ref[a], new_top[a], lid[a])
                aim = target > MATCH_FLOOR * (1.0 + 1e-6)
                off = np.abs(got - target) > CUT_MATCH_RTOL * target
                budget.missed_cuts += int(np.count_nonzero(aim & off))
            # matching_cut describes a puff with no air at the ground to match (below
            # 1e-300) as the Gaussian it is, cut far below its center. That cut can keep
            # none of it. What it kept then, with no air at the ground, is cut off with the
            # rest. It comes back when the lid rises or it settles.
            none = share_below(new_top[a], z[a], new_sz[a], new_ref[a]) <= 0
            res[a[none]] = mg[act][a[none]]
        # what is cut off is held by the shape of the profile under the last lid
        _add_band(st, k[c], lid[c], ref[c], res[c], (z[c], sz[c], ref[c]))
        st.gtop[k[c]], st.gsz[k[c]], st.gref[k[c]] = new_top[c], new_sz[c], new_ref[c]
    out[act] = np.where(moves, res, 0.0)
    return out


def _settled_top(gtop: FloatArray, sank: FloatArray) -> FloatArray:
    """Return the top of each cut profile after its particles sank ``sank`` m.

    The whole profile sinks with its center (the tilted puff), and the residual layer above
    it sinks as fast. Thus the cut stays where it was against both. A top that sinks to the
    ground stays at 1 m instead. What is left is then a thin layer that deposits within
    minutes.

    In a version never on the site, the top stayed where it was cut while the center sank.
    Thus the part kept was a lower and lower part of the profile. For example, a puff at
    75 m (sigma_z 25 m) cut at 65 m kept 0.69 times the air at the ground after it sank
    10 m (about 6 minutes for 10 micrometer lead oxide). It kept 0.44 times after 30 m.
    """
    out: FloatArray = np.where(
        np.isfinite(gtop), np.maximum(gtop - sank, np.minimum(gtop, SETTLED_TOP_MIN)), gtop
    )
    return out


def _lid_over(st: PuffState, idx: IntArray, blh: FloatArray, *, residual: bool) -> FloatArray:
    """Return the mixing lid over each active puff, m: inf for a puff in the free air above it.

    With the residual layer on, every puff is under the lid. Whatever part of it is above
    the lid is in the residual layer (:func:`_residual_layer_step`). Without the residual
    layer, a puff whose center is above the mixing height is in the free air.

    Until December 2026, this was also true with the residual layer on, for a puff released
    above the lid. That puff stayed whole in the free air. A lid that rose past its center
    doubled the air at the ground in a step. But a puff that the lid fell below lost its top
    to the residual layer.
    """
    lid: FloatArray = np.where(residual | (st.z[idx] <= blh), blh, np.inf)
    return lid


def _gaussian_ground_factor(st: PuffState, idx: IntArray, lid: FloatArray) -> FloatArray:
    """Return the ground factor (1/m) of each active puff's Gaussian share under ``lid``.

    This is :func:`ground_factor`'s, with the images reflected under a finite lid. If the
    lid cut a puff (``gtop`` finite, :func:`_cut_gaussian`), only the part below the cut is
    left. That part spread since then between the ground and the lid, so the factor is
    :func:`ground_factor_cut`'s.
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

    ``lam`` is each puff's scavenging coefficient (1/s). The spray runs from ``t_on`` to
    ``t_off`` seconds after the release, from the ground to ``height`` m.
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
    """Set up ``--spray-flow``, and record ``a.spray_info`` for the page."""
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


def _spray_share(zone: SprayZone, st: PuffState, idx: IntArray, lid: FloatArray) -> FloatArray:
    """Return the share of each puff's two shares between the ground and the spray's top.

    Row 0 is the Gaussian share, with the profile :func:`_gaussian_ground_factor` uses: cut
    by the lid (:func:`share_below_cut`), or else reflected at the ground and under the lid,
    and even through a layer it fills. Row 1 is the mixed share, even to its depth ``dmix``.
    """
    z, sz = st.z[idx], st.sz[idx]
    top = np.minimum(zone.height, lid)
    fz_g = share_below(top, z, sz, lid)
    fills = np.isfinite(lid) & (sz > WELL_MIXED_SIGMA_Z * lid)
    fz_g = np.where(fills, top / np.where(np.isfinite(lid), lid, 1.0), fz_g)
    cut = np.isfinite(st.gtop[idx])
    if cut.any():
        k = idx[cut]
        fz_g[cut] = share_below_cut(
            top[cut], z[cut], sz[cut], st.gsz[k], st.gref[k], st.gtop[k], lid[cut]
        )
    depth = np.where(np.isfinite(st.dmix[idx]), st.dmix[idx], lid)
    fz_x = np.where(
        np.isfinite(depth),
        np.minimum(zone.height, depth) / np.where(np.isfinite(depth), depth, 1.0),
        0.0,
    )
    out: FloatArray = np.clip(np.stack([fz_g, fz_x]), 0.0, 1.0)
    return out


def _spray_capture(
    zone: SprayZone,
    st: PuffState,
    idx: IntArray,
    wind: tuple[FloatArray, FloatArray],
    lid: FloatArray,
    when: tuple[float, float],
) -> FloatArray:
    """Return the mass (kg) that the spray captures from each active puff this step.

    The function moves each puff along its path in sub-steps (``wind``: u and v, m/s;
    ``when``: the step's start and length, s). At each sub-step, each share loses its
    overlap with the spray box times ``1 - exp(-lambda tau)``. Row 0 is what the Gaussian
    share loses and row 1 what the mixed share loses. :func:`_spray_share` gives each
    share's part below the spray's top, with the profile that its ground factor uses.

    Until December 2026, both shares had the uncut Gaussian's part below the top, reflected
    at the ground only. That ignored the lid's cut and the mixed share's even profile. The
    published maps don't use the spray.
    """
    u, v = wind
    t, dt_s = when
    tau = dt_s / zone.n_sub
    fz = _spray_share(zone, st, idx, lid)
    m = st.m[idx]
    mx = np.minimum(st.mmix[idx], m)
    start = np.stack([m - mx, mx])
    cap = np.zeros_like(start)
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
        cap += (start - cap) * fx * fy * fz * (1.0 - np.exp(-zone.lam[idx] * tau))
    return cap


def _hour_summary(
    st: PuffState,
    m0: FloatArray,
    lat0: float,
    lon0: float,
    coslat0: float,
    budget: _Budget,
) -> Json:
    """Return the puff positions, mass budget and mass-weighted centroid at the end of an hour."""
    mt = st.m + st.mres + st.msin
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
        "missed_cuts": budget.missed_cuts,
        "centroid": cen,
    }


def _surface_layer(
    a: argparse.Namespace,
    met: MetField,
    where: tuple[FloatArray, FloatArray, FloatArray],
    blh: FloatArray,
) -> SurfaceLayer:
    """Return u*, L, w* and the air temperature at each active puff.

    u*, L and w* come from the weather (:func:`turbulence.scaling`). The air temperature is
    ``--air-temperature-c`` when given, else the weather source's 2 m temperature, else
    the standard atmosphere's 288.15 K.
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
    return u_star, obukhov, w_star, t_air


def _turbulent_growth(
    a: argparse.Namespace,
    st: PuffState,
    idx: IntArray,
    surface: SurfaceLayer,
    cls: IntArray,
    blh: FloatArray,
    dt_s: float,
) -> tuple[FloatArray, FloatArray]:
    """Return new sigma_y, sigma_z for the puffs ``idx`` under ``--spread turbulence``.

    The function gets sigma_v and sigma_w at each puff's height (:func:`turbulence.sigma_vw`)
    from the surface layer (:func:`_surface_layer`). Then it makes one growth step
    (:func:`turbulence.grow`).
    """
    u_star, obukhov, w_star, _ = surface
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


def _vertical_options(a: argparse.Namespace, *, resid: bool) -> tuple[str, str, bool]:
    """Check ``--vertical``, ``--residual-return``, ``--transport-height``, ``--puff-split``.

    The function returns the residual return, the transport height and whether puffs
    split. It raises ValueError for an unknown value or for settings that don't go
    together.
    """
    vertical = getattr(a, "vertical", "puff")
    returns = getattr(a, "residual_return", "height")
    transport = getattr(a, "transport_height", "center")
    split_by = getattr(a, "puff_split", "none")
    if (
        vertical not in VERTICALS
        or returns not in RESIDUAL_RETURNS
        or transport not in TRANSPORT_HEIGHTS
        or split_by not in PUFF_SPLITS
    ):
        msg = (
            f"unknown --vertical {vertical!r}, --residual-return {returns!r}, "
            f"--transport-height {transport!r} or --puff-split {split_by!r}"
        )
        raise ValueError(msg)
    split = split_by == "calpuff"
    if vertical == "particles" and (
        split
        or getattr(a, "spray_flow", 0)
        or transport != "center"
        or returns != "height"
        or not resid
    ):
        msg = (
            "--vertical particles has its own vertical: use it with the residual layer on "
            "and the default --transport-height and --residual-return, without "
            "--puff-split and the spray zone"
        )
        raise ValueError(msg)
    if (transport == "depth" or split) and not resid:
        msg = "--transport-height depth and --puff-split need the residual layer"
        raise ValueError(msg)
    if split and transport != "depth":
        msg = (
            "--puff-split calpuff moves each piece with the wind over its depth: use it "
            "with --transport-height depth"
        )
        raise ValueError(msg)
    return returns, transport, split


def local_standard_hour(start: dt.datetime, t_s: float, lon: float) -> int:
    """Return the hour of the day (0 to 23) ``t_s`` s after ``start``, local standard time.

    Local standard time is UTC plus the longitude's whole hours, round(lon / 15). The
    function ignores daylight saving time, as in CALPUFF's base time zone.
    """
    utc = start.astimezone(dt.timezone.utc)
    clock = utc.hour * 3600 + utc.minute * 60 + utc.second + t_s
    return int((math.floor(clock / 3600.0) + round(lon / 15.0)) % 24)


def _split_hour(
    st: PuffState,
    per_puff: tuple[FloatArray, FloatArray, FloatArray, FloatArray],
    dry: _DryDeposition,
    spray: SprayZone | None,
    clock: tuple[dt.datetime, float, float, float],
) -> tuple[tuple[FloatArray, FloatArray, FloatArray, FloatArray], _DryDeposition]:
    """At the first step of each hour, split the puffs that may split (:func:`_split_puffs`).

    ``clock`` is the run's start, the step's time and length (s) and the release
    longitude. In the hour from ``SPLIT_HOUR`` local standard time, every puff may split
    again. ``per_puff`` is each puff's starting mass, release time, settling speed and
    particle mass. Each piece gets its parent's values, and its share of the parent's
    starting mass moves to it. The function returns these and ``dry``, grown the same way.
    ``spray`` grows in place.
    """
    start, t, dt_s, lon = clock
    hour = local_standard_hour(start, t, lon)
    if t > 0 and hour == local_standard_hour(start, t - dt_s, lon):
        return per_puff, dry
    if hour == SPLIT_HOUR:
        st.split_on[:] = True
    m0 = per_puff[0]
    live = np.nonzero(st.released & ((st.m + st.mres + st.msin) > m0 * 1e-9))[0]
    parents, shares = _split_puffs(st, live)
    if not len(parents):
        return per_puff, dry
    new_m0 = m0[parents] * shares
    m0 = m0.copy()
    np.subtract.at(m0, parents, new_m0)
    rel_times, vs_all, pm_all = (np.concatenate((q, q[parents])) for q in per_puff[1:])
    if spray:
        spray.lam = np.concatenate((spray.lam, spray.lam[parents]))
    grown = (np.concatenate((m0, new_m0)), rel_times, vs_all, pm_all)
    return grown, _grow_dry(dry, parents)


def run_model(
    a: argparse.Namespace,
    met: MetField,
    bins: Sequence[Bin],
    lat0: float,
    lon0: float,
) -> tuple[list[Record], list[Json]]:
    """Run the model: puffs, or HYSPLIT's particles in the vertical.

    With ``--vertical particles``, :func:`hybrid.run_particles` runs it. Otherwise,
    :func:`_run_puffs` runs it.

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
    _vertical_options(a, resid=getattr(a, "residual_layer", True))
    if getattr(a, "vertical", "puff") == "particles":
        return run_particles(a, met, bins, lat0, lon0)
    return _run_puffs(a, met, bins, lat0, lon0)


def _run_puffs(  # noqa: PLR0915 - one time step, kept in one place on purpose
    a: argparse.Namespace,
    met: MetField,
    bins: Sequence[Bin],
    lat0: float,
    lon0: float,
) -> tuple[list[Record], list[Json]]:
    """Run the puff model.

    Each time step has these parts:

    1. Release the puffs that are due.
    2. Look up stability, mixing height, rain and the wind at each puff's transport height.
    3. Grow sigma along the Briggs curves.
    4. Settle.
    5. Move mass to and from the residual layer.
    6. Remove mass by dry deposition (Zhang et
       al. 2001, or a fixed velocity), rain and the optional spray.
    7. Record what the gridder needs.
    8. Advect.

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
    resid = getattr(a, "residual_layer", True)
    returns, transport, split = _vertical_options(a, resid=resid)
    dt_s = a.dt
    n_steps = round(a.hours * 3600 / dt_s)
    steps_per_hour = round(3600 / dt_s)
    t_off = (a.start - met.t0).total_seconds() / 3600.0  # start offset in met hours

    puffs = build_puffs(a, bins)
    rel_times, m0, vs_all, pm_all = puffs["t"], puffs["m0"], puffs["vs"], puffs["pm"]
    st = PuffState.initial(puffs, residual=resid)
    budget = _Budget()
    rho_of = getattr(a, "rho_of", {})
    rho_all = np.array([rho_of.get(pm_, a.density) for pm_ in pm_all])
    d_all = (6.0 * pm_all / (math.pi * rho_all)) ** (1.0 / 3.0)
    size_resolved = getattr(a, "vd_extra", None) is None  # a scheme, not --vd-extra
    dry = _DryDeposition(
        getattr(a, "deposition", "zhang"),
        getattr(a, "land_use", "grass"),
        d_all,
        vs_all,
        schmidt_number(d_all, rho_all) if size_resolved else None,
        None if size_resolved else vs_all + a.vd_extra,
    )
    coslat0 = math.cos(math.radians(lat0))
    spray = _spray_zone(a, bins, pm_all, rho_of)

    spread_turbulence = getattr(a, "spread", "briggs") == "turbulence"
    records: list[Record] = []
    hourly: list[Json] = []
    for step in range(n_steps):
        t = step * dt_s
        hour = step // steps_per_hour
        if split:  # once an hour, before new puffs, as CALPUFF splits
            clock = (a.start, t, dt_s, lon0)
            per_puff, dry = _split_hour(st, (m0, rel_times, vs_all, pm_all), dry, spray, clock)
            m0, rel_times, vs_all, pm_all = per_puff
        new = (~st.released) & (rel_times <= t + 1e-6)
        st.m[new] = m0[new]
        st.released |= new
        idx = np.nonzero(st.released & ((st.m + st.mres + st.msin) > m0 * 1e-9))[0]
        if len(idx):
            lat = lat0 + np.degrees(st.y[idx] / R_EARTH)
            lon = lon0 + np.degrees(st.x[idx] / (R_EARTH * coslat0))
            th = np.full(len(idx), t_off + (t + 0.5 * dt_s) / 3600.0)
            cls = met.sample("stab", th, lat, lon, nearest=True).astype(int)
            blh = met.sample("blh", th, lat, lon)
            pr = met.sample("precip", th, lat, lon)
            steer = transport if resid else "center"
            u, v = _transport(met, st, idx, (th, lat, lon), cls, blh, steer)
            ds = np.maximum(np.hypot(u, v), 0.5) * dt_s
            surface = (
                _surface_layer(a, met, (th, lat, lon), blh)
                if spread_turbulence or dry.regulatory
                else None
            )
            if surface is not None and spread_turbulence:
                st.sy[idx], st.sz[idx] = _turbulent_growth(a, st, idx, surface, cls, blh, dt_s)
            else:
                st.sy[idx] = grow_sigma(st.sy[idx], cls, ds, SY_C, SY_K, SY_E)
                st.sz[idx] = grow_sigma(st.sz[idx], cls, ds, SZ_C, SZ_K, SZ_E)
            # Tilted puff: the center sinks and stops at the ground. The reflected ground
            # factor alone returns settled particles to the air. Thus v_d (below) includes
            # settling to remove them, and the model counts settling once (Ermak 1977;
            # tests/test_dispersion.py).
            z_was = st.z[idx]
            st.z[idx] = np.maximum(z_was - vs_all[idx] * dt_s, 0.0)
            # a cut profile's top sinks with its center (inf, never cut, stays inf)
            st.gtop[idx] = _settled_top(st.gtop[idx], z_was - st.z[idx])
            # the residual layer's mass settles too, until the lid is above it
            if returns != "held":
                st.rset[idx] += vs_all[idx] * dt_s
            lid = _lid_over(st, idx, blh, residual=resid)
            # ground factors (1/m) of the share mixed evenly through the layer (residual
            # mass that mixed back down, or all of a puff that fills the layer) and of the
            # Gaussian share, as the residual-layer step leaves them
            gzx = (
                _residual_layer_step(st, idx, blh, returns, budget) if resid else np.zeros(len(idx))
            )
            gz = _gaussian_ground_factor(st, idx, lid)
            vd_now, vd_mixed = dry.velocities(met, (th, lat, lon), idx, blh, surface)
            # without the residual layer, a puff has no mixed share. When it fills the layer,
            # its Gaussian share is the one mixed through it.
            fills = (not resid) & (st.sz[idx] > WELL_MIXED_SIGMA_Z * lid)
            vd_now = np.where(fills, vd_mixed, vd_now)
            kd = vd_now * gz
            kdx = vd_mixed * gzx
            kw = a.scavenging * pr
            inv_mass = 1.0 / pm_all[idx]
            cap: FloatArray | None = None
            if spray and t + dt_s > spray.t_on and t < spray.t_off:
                caps = _spray_capture(spray, st, idx, (u, v), lid, (t, dt_s))
                cap = caps.sum(axis=0)
                st.mmix[idx] = np.maximum(np.minimum(st.mmix[idx], st.m[idx]) - caps[1], 0.0)
                st.m[idx] -= cap
                budget.spray += float(cap.sum())
                budget.wet += float(cap.sum())
            # each share loses mass at its own rate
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
            # with ``height``, held mass settled in below the lid (rain washes it below)
            dep_in, air_in = _deposit_settled_in(st, idx, lid, vd_now, dt_s)
            budget.dry += float(dep_in.sum())
            lost = lost + dep_in
            fell = lost
            if resid and np.any(kw > 0):
                held = st.mres[idx] + st.msin[idx]
                st.rm[idx] *= np.exp(-kw * dt_s)[:, None]
                st.sm[idx] *= np.exp(-kw * dt_s)[:, None]
                st.mres[idx] = st.rm[idx].sum(axis=1)
                st.msin[idx] = st.sm[idx].sum(axis=1)
                washed = held - st.mres[idx] - st.msin[idx]
                budget.wet += float(washed.sum())
                fell = lost + washed  # washed-out residual lead lands under the puff too
            # One record per step with an active puff, so the gridder's running 60-minute
            # window counts steps.
            # Concentration uses mid-step mass. Deposition is what fell this step. What the
            # spray caught is in extra entries centered on the spray zone.
            x, y, sy = st.x[idx].copy(), st.y[idx].copy(), st.sy[idx].copy()
            air = ((mg - 0.5 * lost_g) * gz + (mx - 0.5 * lost_x) * gzx + air_in) * dt_s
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
