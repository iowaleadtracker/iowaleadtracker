"""The Lagrangian Gaussian puff model.

Release, transport, growth, settling, the residual layer (Stull 1988), dry and wet
deposition, spray removal, and the hourly mass budget.

References
----------
Stull (1988), the residual layer.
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
    ground_factor_below_lid,
    grow_sigma,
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

    ``m`` is the ground-coupled mass. With the residual layer on, ``mres`` is mass cut
    off above a falling mixing height, held between ``rbot`` and ``rtop``. ``mmix`` is
    the share of ``m`` mixed evenly through the layer, to the depth ``dmix`` (NaN when
    there is none), and the rest of ``m`` keeps the puff's Gaussian profile. ``plid``
    is last step's mixing height over a puff under it, NaN for a puff in the free air
    above it (and for every puff without the residual layer).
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
    rbot: FloatArray
    rtop: FloatArray
    mmix: FloatArray

    @classmethod
    def initial(cls, puffs: dict[str, FloatArray]) -> PuffState:
        """Unreleased puffs at the source with their starting heights and sizes."""
        n = len(puffs["t"])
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
            rbot=np.full(n, np.inf),
            rtop=np.zeros(n),
            mmix=np.zeros(n),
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
# step goes unseen; a smaller rise is, since the residual layer's bottom stays put.
LID_RTOL = 1e-9
# A transfer to the residual layer smaller than this share of the puff's mass is left in
# the puff: it changes nothing on a map, and a residual layer made of rounding error
# would only have its bottom decide when later real transfers mix back down.
RESIDUAL_MIN_SHARE = 1e-9


def _residual_layer_step(
    st: PuffState, idx: IntArray, blh: FloatArray, lid: FloatArray
) -> FloatArray:
    """Move mass between the mixed layer and the residual layer for one step.

    When the mixing height falls (around sunset), the share of a puff above the new
    top is cut off from the ground: it rides along with the puff but neither deposits
    nor adds to ground-level air until the mixing height grows back up into it. Rain
    still washes it out. Without this, a falling lid would fold the whole puff into
    the shallow night layer and overstate ground levels downwind.

    Mass that mixes back down is mixed evenly through the layer it rejoins (``mmix``),
    and the rest of the puff keeps the profile it had, until the puff fills the layer
    and all of it counts as mixed. Each share is cut off by its own profile when the
    lid falls, the Gaussian share also when the lid falls below its centre (see
    :func:`_lid_over`).

    Updates ``st`` in place and returns the ground factor (1/m) of the mixed share for
    the active puffs, 0 where a puff has none; the Gaussian share's is
    :func:`_gaussian_ground_factor`'s.

    References
    ----------
    Stull (1988), the residual layer.
    """
    mi, mx, dm, pl = st.m[idx], st.mmix[idx], st.dmix[idx], st.plid[idx]
    mg = mi - mx
    lay = np.isfinite(dm)
    # the mixed share: uniform in [0, dm]
    fall = lay & (blh < dm * (1.0 - LID_RTOL))
    res_x = np.where(fall, mx * (1.0 - blh / np.where(lay, dm, 1.0)), 0.0)
    res_g = np.zeros(len(idx))
    res_lo = np.where(fall, blh, np.inf)
    res_hi = np.where(fall, dm, 0.0)
    # the Gaussian share, under a lid that fell since the last step
    gfall = (mg > 0) & np.isfinite(lid) & np.isfinite(pl) & (blh < pl * (1.0 - LID_RTOL))
    if gfall.any():
        s2 = math.sqrt(2) * st.sz[idx]
        zz = st.z[idx]
        keep = np.clip(
            _share_below(blh, zz, s2)
            / np.maximum(_share_below(np.where(gfall, pl, blh), zz, s2), 1e-30),
            0.0,
            1.0,
        )
        res_g = np.where(gfall, mg * (1.0 - keep), 0.0)
        res_lo = np.where(gfall, blh, res_lo)
        res_hi = np.where(gfall, np.maximum(pl, res_hi), res_hi)
    to_res = res_x + res_g
    moves = to_res > RESIDUAL_MIN_SHARE * mi
    to_res = np.where(moves, to_res, 0.0)
    res_x = np.where(moves, res_x, 0.0)
    # residual mass mixes back down where the layer has grown into it
    mr, lo_r, hi_r = st.mres[idx], st.rbot[idx], st.rtop[idx]
    grow = (mr > 0) & (blh > lo_r * (1.0 + LID_RTOL))
    back = np.where(grow, mr * np.clip((blh - lo_r) / np.maximum(hi_r - lo_r, 1.0), 0.0, 1.0), 0.0)
    r_left = mr - back
    lo_after = np.where(grow, np.minimum(np.maximum(lo_r, blh), hi_r), lo_r)
    has_new = to_res > 0
    st.rbot[idx] = np.where(
        has_new, np.where(r_left > 0, np.minimum(lo_after, res_lo), res_lo), lo_after
    )
    st.rtop[idx] = np.where(has_new, np.maximum(np.where(r_left > 0, hi_r, 0.0), res_hi), hi_r)
    st.mres[idx] = r_left + to_res
    st.m[idx] = mi - to_res + back
    # mass that mixes back down joins the mixed share, and all the coupled mass counts as
    # mixed through the layer once the puff fills it
    mixed_now = np.isfinite(lid) & (st.sz[idx] > WELL_MIXED_SIGMA_Z * lid)
    st.mmix[idx] = np.where(mixed_now, st.m[idx], np.minimum(mx - res_x + back, st.m[idx]))
    dm = np.where(lay | mixed_now | (back > 0), blh, np.nan)
    st.dmix[idx] = dm
    st.plid[idx] = np.where(np.isfinite(lid), blh, np.nan)
    out: FloatArray = np.where(np.isfinite(dm), 1.0 / np.where(np.isfinite(dm), dm, 1.0), 0.0)
    return out


def _lid_over(st: PuffState, idx: IntArray, blh: FloatArray) -> FloatArray:
    """Return the mixing lid over each active puff, m: inf for a puff in the free air above it.

    A puff whose centre is above the mixing height is in the free air, unless it was under
    the lid the step before (``plid``, kept only with the residual layer on). Then the lid
    has fallen below its centre: :func:`_residual_layer_step` moves the share above the
    new top to the residual layer, and what stays, the puff's lower part, is under the new
    lid (its ground factor is :func:`ground_factor_below_lid`'s). Until December 2026 such
    a puff counted as in the free air and none of its Gaussian share moved, while a puff
    centred just under the new top lost about half.
    """
    lid: FloatArray = np.where((st.z[idx] <= blh) | np.isfinite(st.plid[idx]), blh, np.inf)
    return lid


def _gaussian_ground_factor(st: PuffState, idx: IntArray, lid: FloatArray) -> FloatArray:
    """Return the ground factor (1/m) of each active puff's Gaussian share under ``lid``.

    :func:`ground_factor`'s, with the images reflected under a finite lid. Of a puff whose
    centre the lid has fallen below (see :func:`_lid_over`), only the lower part of the
    Gaussian is under the lid, and the factor is :func:`ground_factor_below_lid`'s.
    """
    z, sz = st.z[idx], st.sz[idx]
    gz = ground_factor(z, sz, lid)
    cut = np.isfinite(lid) & (z > lid) & (sz <= WELL_MIXED_SIGMA_Z * lid)
    if cut.any():
        gz = np.where(cut, ground_factor_below_lid(z, sz, lid), gz)
    return gz


def _share_below(h: FloatArray, zz: FloatArray, s2: FloatArray) -> FloatArray:
    """Share of a ground-reflected Gaussian (center zz, sqrt(2) sigma = s2) between 0 and h."""
    out: FloatArray = 0.5 * (erf((h - zz) / s2) + erf((h + zz) / s2))
    return out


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
    st = PuffState.initial(puffs)
    resid = getattr(a, "residual_layer", True)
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
            st.z[idx] = np.maximum(st.z[idx] - vs_all[idx] * dt_s, 0.0)
            lid = _lid_over(st, idx, blh)
            # ground factors (1/m) of the Gaussian share and of the share mixed evenly
            # through the layer (residual mass that mixed back down, or all of a puff
            # that fills the layer)
            gz = _gaussian_ground_factor(st, idx, lid)
            gzx = _residual_layer_step(st, idx, blh, lid) if resid else np.zeros(len(idx))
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
            zeros = np.zeros(len(idx))
            if spray and t + dt_s > spray.t_on and t < spray.t_off:
                cap = _spray_capture(spray, st, idx, u, v, t, dt_s)
                held = st.m[idx]
                st.mmix[idx] -= cap * np.where(
                    held > 0, st.mmix[idx] / np.where(held > 0, held, 1.0), 0.0
                )
                st.m[idx] -= cap
                budget.spray += float(cap.sum())
                budget.wet += float(cap.sum())
                # captured mass lands in the spray zone
                records.append(
                    (hour, zeros, zeros, np.full(len(idx), spray.half), zeros, cap, inv_mass, False)
                )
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
            # Concentration uses mid-step mass; deposition is what fell this step.
            records.append(
                (
                    hour,
                    st.x[idx].copy(),
                    st.y[idx].copy(),
                    st.sy[idx].copy(),
                    ((mg - 0.5 * lost_g) * gz + (mx - 0.5 * lost_x) * gzx) * dt_s,
                    lost,
                    inv_mass,
                    (step + 1) % steps_per_hour == 0,
                )
            )
            st.m[idx] = mm - lost
            st.mmix[idx] = np.minimum(mx - lost_x, st.m[idx])
            if resid and np.any(kw > 0):
                washed = st.mres[idx] * (1.0 - np.exp(-kw * dt_s))
                st.mres[idx] -= washed
                budget.wet += float(washed.sum())
                # washed-out residual lead lands under the puff like other wet deposition
                records.append(
                    (
                        hour,
                        st.x[idx].copy(),
                        st.y[idx].copy(),
                        st.sy[idx].copy(),
                        zeros,
                        washed,
                        inv_mass,
                        False,
                    )
                )
            st.x[idx] += u * dt_s
            st.y[idx] += v * dt_s
        if (step + 1) % steps_per_hour == 0:
            hourly.append(_hour_summary(st, m0, lat0, lon0, coslat0, budget))
    return records, hourly
