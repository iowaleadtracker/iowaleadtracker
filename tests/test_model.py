"""End-to-end properties of the puff model (network-free runs).

The published maps rely on these properties:

- The model conserves mass.
- The model is linear in the mass released. The site's tooltip scales between release
  cases on that basis.
- The plume goes where the wind blows.
- The numerics agree with the closed-form Gaussian puff (Scire et al. 2000, Eqs. 2-1 and
  2-2; Turner 1970).

References
----------
Scire et al. (2000), Eqs. 2-1 and 2-2, p. 2-4; Turner (1970).
"""

import math
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest

import puff_dispersal as puff
import validate_explosion
from dispersal import met as dispersal_met
from dispersal import model
from dispersal.met import build_met, rotated_met
from dispersal.model import run_model
from dispersal.source_term import FINE_CASES

from .conftest import STEADY, column_under_a_falling_lid, run_puff

pytestmark = pytest.mark.slow


def budget(payload: dict[str, Any]) -> dict[str, Any]:
    last: dict[str, Any] = payload["hours"][-1]
    return last


@pytest.mark.parametrize(
    "extra",
    [
        [],  # dry deposition only
        ["--rain", "2"],  # plus wet removal
        ["--spray-flow", "20000", "--release-duration", "0"],  # plus the spray zone
        ["--no-residual-layer", "--rain", "1"],
    ],
)
def test_mass_is_conserved(extra: list[str]) -> None:
    """Airborne + dry + wet deposition = mass released, at every hour."""
    _, out = run_puff([*STEADY, "--particle-diameter", "1um:0.5,30um:0.5", *extra])
    for hour in out["hours"]:
        total = hour["airborne"] + hour["dry"] + hour["wet"]
        assert total == pytest.approx(hour["released"], rel=1e-9)
    assert budget(out)["dry"] > 0


def test_deposition_map_holds_the_deposited_mass() -> None:
    """The cumulative deposition field integrates to the dry + wet total."""
    _, out = run_puff([*STEADY, "--particle-diameter", "10um", "--rain", "1", "--grid", "200"])
    arrays = out["_arrays"]
    on_map = float(arrays["dep"][-1].sum() * arrays["dx"] ** 2)
    deposited = budget(out)["dry"] + budget(out)["wet"]
    assert on_map == pytest.approx(deposited, rel=0.02)


def test_linear_in_release_mass() -> None:
    """Every field scales exactly with the mass released.

    The site's tooltip turns one case's value into the range across release cases by
    this scaling (puff_dispersal sets ``caseRange`` for it).
    """
    _, full = run_puff([*STEADY, "--release-mass", "1kg", "--rain", "1"])
    _, part = run_puff([*STEADY, "--release-mass", "70g", "--rain", "1"])
    for name in ("conc", "peak", "snap", "dep"):
        a, b = full["_arrays"][name], part["_arrays"][name]
        assert np.allclose(b, 0.07 * a, rtol=1e-10, atol=0), name
    # The 60-minute mean is a running sum (add the new step, drop the oldest). This leaves
    # rounding residue of about 1e-16 of a cell's earlier peak. That residue isn't
    # proportional between runs, so the test compares values relative to the field's maximum.
    # The map shows only the 9 decades below it.
    a, b = full["_arrays"]["m60"], part["_arrays"]["m60"]
    assert np.allclose(b, 0.07 * a, rtol=1e-10, atol=1e-12 * b.max())


def test_release_cases_differ_only_in_mass() -> None:
    """The all-fine release cases share particle sizes, so only the mass changes."""
    base = ["--lat", "40.8", "--lon", "-91.3", "--material", "lead-azide"]
    cases = {}
    for case in FINE_CASES:
        a = puff.parse_args([*base, "--explosive-mass", "9700lb", "--release-case", case])
        cases[case] = a
    sizes = {tuple(m for m, _ in a.particle_mass) for a in cases.values()}
    assert len(sizes) == 1
    low = cases["ap42-floor"]
    assert low.case_range == [pytest.approx(0.07), pytest.approx(1.0)]
    for a in cases.values():
        assert a.release_mass == pytest.approx(
            a.explosive_mass * a.tracked_fraction * a.airborne_fraction
        )


def test_plume_travels_downwind() -> None:
    """Wind FROM the west carries the cloud east, along the source latitude."""
    _, out = run_puff([*STEADY, "--particle-diameter", "1um"])
    lat, lon = out["hours"][-1]["centroid"]
    assert lon > -100.0
    assert lat == pytest.approx(40.0, abs=0.01)
    # 5 m/s near the ground and faster aloft for 3 hours: 54-110 km
    km = (lon + 100.0) * 111.195 * math.cos(math.radians(40.0))
    assert 54 < km < 110


def test_turning_the_wind_turns_the_plume() -> None:
    a = puff.parse_args([*STEADY, "--particle-diameter", "1um"])
    bins = [(a.particle_mass[0][0], 1.0, 0.0)]
    _, met, _ = build_met(a.lat, a.lon, a.start, a.hours, 1, a.const_wind)
    _, straight = run_model(a, met, bins, a.lat, a.lon)
    _, turned = run_model(a, rotated_met(met, 20.0), bins, a.lat, a.lon)

    def bearing(hour: dict) -> float:
        la, lo = hour["centroid"]
        x = (lo - a.lon) * math.cos(math.radians(a.lat))
        return math.degrees(math.atan2(x, la - a.lat))

    assert bearing(turned[-1]) - bearing(straight[-1]) == pytest.approx(20.0, abs=0.5)


def test_averages_never_exceed_the_peak() -> None:
    """Means can't top the short-term peak they average.

    The running 60-minute mean reaches back into the previous hour. So in the hour after a
    cloud passes, its upper bound is the peak of that hour and the one before. The current
    hour's peak alone is not its bound (validate_explosion check 7).
    """
    _, out = run_puff([*STEADY, "--particle-diameter", "1um", "--release-duration", "1"])
    f = out["_arrays"]
    tol = 1 + 1e-12
    assert np.all(f["conc"] <= f["peak"] * tol)
    assert np.all(f["snap"] <= f["peak"] * tol)
    prev = np.concatenate([np.zeros_like(f["peak"][:1]), f["peak"][:-1]])
    assert np.all(f["m60"] <= np.maximum(f["peak"], prev) * tol + 1e-12 * f["m60"].max())
    assert np.all(f["m60"].max(axis=0) <= f["peak"].max(axis=0) * tol + 1e-12 * f["m60"].max())


def test_matches_the_analytic_gaussian_puff() -> None:
    """validate_explosion check 2: HotSpot's 5-layer cloud vs the closed form, beyond 5 km.

    This is a regression check: the pinned ratios are the model's own output. The check
    against the closed form is the tolerance (``validate_explosion.ANALYTIC_TOL``). The
    ratios are the ones in validation_output.txt and MODEL.md (0.87 to 0.99). The model
    reads lower near the source because each grid cell's value is an average. With the
    earlier cloud, five even layers 0.25 x the top wide, they were 0.89 to 1.00.

    The share of each layer above the 800 m lid at release (0.8% of the top one, see the
    next test) is held in the residual layer. The lid is steady, so that share stays there.
    Far out, the model reads 0.9948, where it read 0.9956 when the model reflected that
    share under the lid. Before the residual layer ignored rounding in the lid, the model
    moved a sliver of each puff there and back. This marked the puffs as mixed through the
    layer, and the ratios came out 0.99 to 1.08 with scipy's erf.
    """
    ratios = validate_explosion.check_analytic()
    assert max(abs(r - 1) for r in ratios) < validate_explosion.ANALYTIC_TOL
    assert ratios == pytest.approx([0.8733, 0.9419, 0.9715, 0.9915, 0.9948], abs=2e-4)


def test_a_steady_lid_cuts_its_puffs_only_at_release(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check 2's run, with one wind and a steady lid, cuts its puffs only at release.

    HotSpot's cloud starts at 0, 123, 246, 370 and 493 m, with sigma_z about 128 m by the
    first step. At release, each layer loses the share of its Gaussian, reflected at the
    ground, that is above the 800 m lid:

    - 8.4e-3 of the top layer;
    - 3.9e-4, 7.5e-6 and 5.4e-8 of the next three;
    - none of the layer at the ground (3e-10 of it, under the billionth that stays).

    That mass goes to the residual layer. After that, the lid holds, and no puff's held mass
    grows. The held mass only settles back, by under 1e-4 of it.
    """
    held, total = [], []
    real_step = model._residual_layer_step

    def spy(st: model.PuffState, *args: Any) -> Any:
        out = real_step(st, *args)
        held.append(st.mres.copy())
        total.append(st.m + st.mres)
        return out

    monkeypatch.setattr(model, "_residual_layer_step", spy)
    validate_explosion.check_analytic()
    h, m = np.array(held), np.array(total)
    share = h[0] / m[0]
    assert share[1:] == pytest.approx([5.41e-8, 7.46e-6, 3.92e-4, 8.36e-3], rel=0.01)
    assert share[0] == 0.0
    assert np.all(np.diff(h, axis=0) <= 0.0)
    cut = h[0] > 0
    assert np.all(h[-1][cut] > 0.9998 * h[0][cut])


def test_a_dipping_lid_mixes_back_only_what_returns(monkeypatch: pytest.MonkeyPatch) -> None:
    """The lid falls from 800 m to 300 m over an hour and grows back over the next.

    The model conserves mass, with dry and wet removal from both shares of a puff. Residual
    mass that mixes back down joins a mixed share, and the rest of the puff keeps its
    profile. So some puffs end up partly mixed. The mixed share never exceeds the puff.
    """
    steady = dispersal_met._constant_wind_met

    def dipping(*args: Any) -> Any:
        field = steady(*args)
        field.f["blh"][2] = 300.0  # hour 2 of the run
        return field

    monkeypatch.setattr(dispersal_met, "_constant_wind_met", dipping)
    seen: list[tuple[float, float, int]] = []
    real_step = model._residual_layer_step

    def spy(st: model.PuffState, *args: Any) -> Any:
        out = real_step(st, *args)
        partly = (st.mmix > 0) & (st.mmix < st.m)
        seen.append((float(np.max(st.mres)), float(np.max(st.mmix - st.m)), int(partly.sum())))
        return out

    monkeypatch.setattr(model, "_residual_layer_step", spy)
    argv = [*STEADY, "--hours", "4", "--particle-diameter", "1um:0.5,30um:0.5", "--rain", "0.5"]
    _, out = run_puff(argv)
    for hour in out["hours"]:
        total = hour["airborne"] + hour["dry"] + hour["wet"]
        assert total == pytest.approx(hour["released"], rel=1e-9)
    assert budget(out)["wet"] > 0
    assert max(s[0] for s in seen) > 0  # the dip moved mass to the residual layer
    assert max(s[2] for s in seen) > 0  # and some of it came back as a mixed share
    assert max(s[1] for s in seen) <= 0.0


@pytest.mark.parametrize(
    "extra",
    [
        ["--deposition", "isc3"],
        ["--deposition", "calpuff"],
        ["--deposition", "aermod"],
        ["--residual-return", "mixed"],
        ["--residual-return", "held"],
        ["--transport-height", "lid"],
        ["--deposition", "calpuff", "--residual-return", "mixed", "--transport-height", "lid"],
    ],
)
def test_every_option_conserves_mass_under_a_dipping_lid(
    monkeypatch: pytest.MonkeyPatch, extra: list[str]
) -> None:
    """The deposition schemes and the residual-layer options keep the budget closed."""
    steady = dispersal_met._constant_wind_met

    def dipping(*args: Any) -> Any:
        field = steady(*args)
        field.f["blh"][2] = 300.0
        return field

    monkeypatch.setattr(dispersal_met, "_constant_wind_met", dipping)
    argv = [*STEADY, "--hours", "4", "--particle-diameter", "1um:0.5,30um:0.5", "--rain", "0.5"]
    _, out = run_puff([*argv, *extra])
    for hour in out["hours"]:
        total = hour["airborne"] + hour["dry"] + hour["wet"]
        assert total == pytest.approx(hour["released"], rel=1e-9)
    assert budget(out)["dry"] > 0


def _ground_air_under_a_night_lid(monkeypatch: pytest.MonkeyPatch, returns: str) -> list[float]:
    """Ground-level air per kg each step: a 1 um puff at 500 m in class F, lid 1000 -> 520 m.

    The lid falls to just above the puff in its third hour and stays there (the case of
    referee report A1, Dec. 8, 2026).
    """
    steady = dispersal_met._constant_wind_met

    def night(*args: Any) -> Any:
        field = steady(*args)
        field.f["stab"][:] = 5
        field.f["blh"][:] = 1000.0
        field.f["blh"][2:] = 520.0
        return field

    monkeypatch.setattr(dispersal_met, "_constant_wind_met", night)
    air: list[float] = []
    real_step = model._residual_layer_step

    def spy(st: model.PuffState, idx: Any, blh: Any, *rest: Any) -> Any:
        gzx = real_step(st, idx, blh, *rest)
        gz = model._gaussian_ground_factor(st, idx, blh)
        m, mx = st.m[idx][0], st.mmix[idx][0]
        # with ``height``, residual lead settled in below the lid, at its own height
        pos, _, m_in, z_in, s_in = model._settled_in(st, idx)
        settled = float((m_in * model.ground_factor(z_in, s_in, blh[pos])).sum())
        total = m + st.mres[idx][0] + st.msin[idx][0]
        air.append(float(((m - mx) * gz[0] + mx * gzx[0] + settled) / total))
        return gzx

    monkeypatch.setattr(model, "_residual_layer_step", spy)
    argv = [*STEADY, "--hours", "4", "--release-height", "500", "--release-duration", "0"]
    run_puff([*argv, "--particle-diameter", "1um", "--residual-return", returns])
    return air


def test_held_lead_settling_under_a_steady_lid_keeps_its_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With ``--residual-return height``, the model doesn't mix settled lead to the ground at once.

    In this case, lead settles out of the residual layer under a lid that stays put. If the
    model mixes it evenly through the layer, it makes ground-level air of about 1e-6 per kg
    within an hour, even in class F. If the model keeps it at its own height under the lid,
    it spreads as the puff does from when it settled in. Then it stays near the puff's own
    1e-22.
    """
    mixed = _ground_air_under_a_night_lid(monkeypatch, "mixed")
    profile = _ground_air_under_a_night_lid(monkeypatch, "height")
    hour3 = slice(150, 180)
    assert min(mixed[hour3]) > 1e-7
    assert max(profile[hour3]) < 1e-15


def test_a_falling_lid_passes_a_puff_center_without_a_jump(monkeypatch: pytest.MonkeyPatch) -> None:
    """The lid falls from 800 m to 300 m over an hour, past a puff released at 450 m.

    The puff's share above the top keeps going to the residual layer after the lid passes
    its center. Its air at the ground carries on as before: the step-to-step change there
    is the same as in the steps before.

    Against a direct solution of the same spread on a 1 m grid
    (:func:`tests.conftest.column_under_a_falling_lid`), the share held aloft is at most
    0.027 too high. The air at the ground (once it is over 1e-3 of the well-mixed air) is
    between 5.1% too low and 0.05% too high. Once the lid holds, the top of the part kept
    sinks with the particles.

    Before the fixes of December 2026, the puff counted as in the free air once the lid
    passed its center, and nothing more of it moved. Then each later cut took one of two
    profiles near its own. The share held was up to 0.050 too low, and the air was up to
    11.6% too high.
    """
    steady = dispersal_met._constant_wind_met

    def falling(*args: Any) -> Any:
        field = steady(*args)
        field.f["blh"][1:] = 300.0  # from 800 m at the start to 300 m an hour later
        return field

    monkeypatch.setattr(dispersal_met, "_constant_wind_met", falling)
    rows: list[tuple[float, ...]] = []
    real_step = model._residual_layer_step

    def spy(st: model.PuffState, idx: Any, blh: Any, *rest: Any) -> Any:
        z, sz, top = float(st.z[idx][0]), float(st.sz[idx][0]), float(st.gtop[idx][0])
        gzx = real_step(st, idx, blh, *rest)
        gz = model._gaussian_ground_factor(st, idx, blh)
        m, mx, mres = st.m[idx][0], st.mmix[idx][0], st.mres[idx][0]
        air = float((m - mx) * gz[0] + mx * gzx[0])
        rows.append((float(blh[0]), z, sz, top, mres / (m + mres), air / (m + mres)))
        return gzx

    monkeypatch.setattr(model, "_residual_layer_step", spy)
    argv = [*STEADY, "--hours", "2", "--release-duration", "0", "--release-height", "450"]
    run_puff([*argv, "--particle-diameter", "1um"])
    lid, z, sz, top, held, air = (np.array(v) for v in zip(*rows, strict=True))
    k = int(np.argmax(z > lid))  # the lid passes the center
    assert 30 < k < 55
    assert air[k] / air[k - 1] == pytest.approx(air[k - 1] / air[k - 2], abs=0.05)
    direct = column_under_a_falling_lid(float(z[0]), list(zip(lid, sz, strict=True)))
    off = held - [d[0] for d in direct]
    ratio = air / [d[1] for d in direct]
    seen = np.array([d[1] for d in direct]) * lid > 1e-3
    assert off.min() > -0.001
    assert off.max() < 0.03
    assert ratio[seen].min() > 0.94
    assert ratio[seen].max() < 1.002
    end = 60  # the lid reaches 300 m, and holds
    assert lid[end] == pytest.approx(300.0)
    assert np.all(lid[end:] == lid[end])
    assert z[end] - z[-1] > 0.1
    assert np.diff(top[end + 1 :]) == pytest.approx(np.diff(z[end + 1 :]), abs=1e-9)


def _spy_on_shares(monkeypatch: pytest.MonkeyPatch, share: float) -> dict[str, list[Any]]:
    """Log what each step of the next run computes; give each puff a mixed share at its first step.

    The spy mixes the share from the ground to the lid, as the model mixes residual mass that
    came back down.
    """
    log: dict[str, list[Any]] = {"gz": [], "vd": [], "cap": [], "res": [], "runs": []}
    seen: set[int] = set()

    def spy(owner: Any, name: str, keep: Callable[[Any], None]) -> None:
        real = getattr(owner, name)

        def wrapper(*args: Any) -> Any:
            out = real(*args)
            keep(out)
            return out

        monkeypatch.setattr(owner, name, wrapper)

    spy(model, "_gaussian_ground_factor", lambda out: log["gz"].append(out.copy()))
    spy(model, "deposition_velocity", lambda out: log["vd"].append(np.asarray(out, float).copy()))
    # the spray acts after this step's residual step
    spy(model, "_spray_capture", lambda out: log["cap"].append((len(log["res"]) - 1, out.copy())))
    spy(puff, "run_model", lambda out: log["runs"].append(out[0]))
    real_step = model._residual_layer_step

    def spy_step(st: model.PuffState, idx: Any, blh: Any, *rest: Any) -> Any:
        entry = (st.m[idx].copy(), st.mmix[idx].copy())
        gzx = real_step(st, idx, blh, *rest)
        first = np.array([i not in seen for i in idx]) & (st.mmix[idx] == 0)
        seen.update(idx.tolist())
        st.mmix[idx] = np.where(first, share * st.m[idx], st.mmix[idx])
        st.dmix[idx] = np.where(first, blh, st.dmix[idx])
        gzx = np.where(first, 1.0 / blh, gzx)
        log["res"].append((idx.copy(), entry, st.m[idx].copy(), st.mmix[idx].copy(), gzx.copy()))
        return gzx

    monkeypatch.setattr(model, "_residual_layer_step", spy_step)
    return log


def test_each_share_deposits_and_counts_at_its_own_rate(monkeypatch: pytest.MonkeyPatch) -> None:
    """A puff's two shares are removed, and add to ground-level air, each at its own rate.

    At its first step, the test gives each puff a mixed share of 30%. It mixes this share
    from the ground to the 800 m lid, as for residual mass that came back down. The rest
    keeps its Gaussian profile. Over the next steps, under the spray and in rain, the
    model's own records must show these things for each puff that is still partly mixed:

    - each share loses what the spray takes from it (:func:`model._spray_capture`);
    - each share's removal rate differs from the other's only by its dry deposition,
      the deposition speed times its own ground factor (rain removes both alike);
    - the air recorded at the ground is each share's mid-step mass times its own ground
      factor.

    Mass conservation alone can't show any of this: it holds however the model splits the
    removal between the shares.
    """
    log = _spy_on_shares(monkeypatch, share=0.3)
    argv = [*STEADY, "--particle-diameter", "1um:0.5,30um:0.5", "--rain", "0.5"]
    a, _ = run_puff([*argv, "--spray-flow", "20000"])
    (records,) = log["runs"]
    steps = log["res"]
    assert len(log["gz"]) == len(log["vd"]) == len(steps)
    caps = dict(log["cap"])
    # The model writes one record per step: the air and deposition under each puff (rain's
    # wash-out of residual mass included), then, while the spray runs, what it caught.
    assert len(records) == len(steps)
    main = []
    for s, rec in enumerate(records):
        n = len(steps[s][0])
        assert len(rec[1]) == (2 * n if s in caps else n)
        if s in caps:
            assert np.array_equal(rec[5][n:], caps[s].sum(axis=0))
            assert not rec[4][n:].any()
        main.append(tuple(v[:n] if isinstance(v, np.ndarray) else v for v in rec))

    checked = sprayed = 0
    for s in range(len(steps) - 1):
        idx, _, m, mx, gzx = steps[s]
        nxt = steps[s + 1][0]
        assert np.all(np.isin(idx, nxt))  # no puff leaves this run
        at = np.searchsorted(nxt, idx)
        m_next, mx_next = (v[at] for v in steps[s + 1][1])
        cap = caps.get(s, np.zeros((2, len(idx))))
        # each share loses what the spray takes from it
        m_s = m - cap.sum(axis=0)
        mx_s = mx - cap[1]
        mg_s = m_s - mx_s
        lost_x = mx_s - mx_next
        lost_g = mg_s - (m_next - mx_next)
        part = (mx_s > 0.01 * m_s) & (mg_s > 0.01 * m_s)
        gz, vd = log["gz"][s], log["vd"][s]
        k_g = -np.log1p(-lost_g / mg_s) / a.dt
        k_x = -np.log1p(-lost_x / mx_s) / a.dt
        assert np.all(lost_x[part] > 0)
        assert k_g[part] - k_x[part] == pytest.approx(vd[part] * (gz - gzx)[part], rel=1e-6)
        conc = ((mg_s - 0.5 * lost_g) * gz + (mx_s - 0.5 * lost_x) * gzx) * a.dt
        assert main[s][4][part] == pytest.approx(conc[part], rel=1e-9)
        assert main[s][5][part] == pytest.approx((lost_g + lost_x)[part], rel=1e-9)
        checked += int(part.sum())
        sprayed += int((part & (cap[1] > 0)).sum())
    assert checked > 10000
    assert sprayed > 100


def test_running_hour_spans_an_hour_in_rain_and_under_the_spray() -> None:
    """The highest running 60-minute mean is never below the clock-hour mean.

    The gridder's window counts records, so each step must write exactly one, also while
    rain washes residual lead out and the spray runs. Until Dec. 8, 2026, those steps wrote
    extra records, and the window then spanned half an hour or less (check 7 of
    validate_explosion.py).
    """
    argv = [*STEADY, "--particle-diameter", "1um:0.5,30um:0.5", "--rain", "0.5"]
    _, out = run_puff([*argv, "--spray-flow", "20000"])
    fields = out["_arrays"]
    tol = 1e-9 * fields["peak"].max()
    assert np.all(fields["m60"].max(0) >= fields["conc"].max(0) - tol)


def test_validation_script_offline_checks_pass() -> None:
    """Material preset, winds aloft, ensemble envelope, deposition and release cases."""
    assert validate_explosion.check_new_features()
