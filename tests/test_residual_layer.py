"""The residual-layer step on one puff (``dispersal.model._residual_layer_step``).

The step cuts off whatever of a puff is above the mixing height from the ground, until
the layer grows back into it (Stull 2017). This happens at release, and when the mixing
height falls. The cut-off mass is held where it was cut, by height. Mass that mixes back
down becomes mixed through the layer it rejoins (ground factor 1/depth). The rest of the
puff keeps its profile until the puff fills the layer.

The step works on the change in the lid between steps, and the model interpolates the
lid. So a steady lid can still come out a rounding error lower or higher than last
step's. That must move nothing.

References
----------
Stull (2017), Practical Meteorology, sec. 18.3, the residual layer.
"""

import itertools
import math

import numpy as np
import pytest

from dispersal.dispersion import ground_factor, ground_factor_cut, share_above_cut, share_below
from dispersal.model import (
    LID_RTOL,
    RES_DZ,
    RESIDUAL_MIN_SHARE,
    SETTLED_SPREAD_MIN,
    SETTLED_TOP_MIN,
    PuffState,
    SprayZone,
    _Budget,
    _deposit_settled_in,
    _gaussian_ground_factor,
    _lid_over,
    _residual_layer_step,
    _settled_in,
    _settled_top,
    _spray_capture,
)
from tests.conftest import column_under_a_falling_lid

LID = 800.0  # last step's mixing height, m
ONE = np.array([0])


def puff(z: float, sz: float, *, mixed: bool = False, released: bool = True) -> PuffState:
    """One 1 kg puff under the lid ``LID``; ``mixed``: already mixed from 0 to the lid.

    ``released=False``: the puff's first step, before which it had no lid.
    """
    st = PuffState.initial(
        {"t": np.zeros(1), "z": np.array([z]), "sy": np.array([100.0]), "sz": np.array([sz])}
    )
    st.m[0], st.released[0] = 1.0, True
    if released:
        st.plid[0] = LID
    if mixed:
        st.mmix[0], st.dmix[0] = 1.0, LID
    return st


def step(st: PuffState, blh: float, returns: str = "mixed") -> float:
    """One step under mixing height ``blh``, which, with the residual layer on, is every puff's lid.

    ``returns`` as ``--residual-return``: ``mixed`` (an earlier version, never on the site)
    unless a test is about ``height``. Returns the ground factor of the puff's mixed share (0 if
    it has none).
    """
    return float(_residual_layer_step(st, ONE, np.array([blh]), returns)[0])


def air(st: PuffState, gzx: float, blh: float) -> float:
    """Return the puff's air at the ground per kg, 1/m: each share's mass times its own factor."""
    gz = float(_gaussian_ground_factor(st, ONE, np.array([blh]))[0])
    m, mx = st.m[0], st.mmix[0]
    return float((m - mx) * gz + mx * gzx)


def image_share(h: float, z: float, sz: float, ref: float = LID) -> float:
    """Return the share between 0 and ``h`` of a Gaussian at ``z``, reflected at 0 and at ``ref``.

    It sums over the images here, apart from the model's code. ``ref`` inf means the ground
    only.
    """
    s2 = math.sqrt(2) * sz
    cs = [z, -z] if math.isinf(ref) else [c + 2 * n * ref for n in range(-30, 31) for c in (z, -z)]
    return sum(0.5 * (math.erf((h - c) / s2) - math.erf(-c / s2)) for c in cs)


def held_between(st: PuffState) -> tuple[float, float]:
    """Return the bottom and top of the residual mass, m above the air's frame."""
    full = st.rm[0] > 0
    return float(st.rlo[0][full].min() - st.rset[0]), float(st.rhi[0][full].max() - st.rset[0])


def state(st: PuffState) -> tuple[object, ...]:
    """Return everything the step may change, to compare before and after."""
    return (
        st.m[0],
        st.mmix[0],
        st.mres[0],
        st.gtop[0],
        st.rm[0].tolist(),
        st.rlo[0].tolist(),
        st.rhi[0].tolist(),
    )


@pytest.mark.parametrize("profile", ["gaussian", "mixed"])
@pytest.mark.parametrize("noise", [1e-16, 1e-15, 1e-13, 1e-10])
def test_rounding_in_a_steady_lid_moves_nothing(profile: str, noise: float) -> None:
    """A lid a rounding error lower, then back up, leaves the puff as it was.

    Before the tolerance, this moved about ``noise`` of the puff's mass to the residual
    layer. When the lid came back up, the step marked the Gaussian puff as mixed. In
    validate_explosion check 2, that changed the ratios from 0.89-1.00 to 0.99-1.08.
    """
    mixed = profile == "mixed"
    st = puff(700.0, 200.0, mixed=mixed)
    for blh in (LID * (1 - noise), LID):
        gzx = step(st, blh)
        assert st.mres[0] == 0.0
        assert st.m[0] == 1.0
        assert st.mmix[0] == (1.0 if mixed else 0.0)
        assert st.gtop[0] == np.inf
        assert math.isnan(st.dmix[0]) != mixed
        assert gzx == (1.0 / blh if mixed else 0.0)


@pytest.mark.parametrize("profile", ["gaussian", "mixed"])
def test_a_real_fall_cuts_off_the_share_above_the_new_top(profile: str) -> None:
    """The share above the new top goes to the residual layer, and comes back from where it was cut.

    The ground and the lid reflect the Gaussian share's profile under the lid. When the
    layer grows halfway back, the residual mass below 600 m mixes back down. For the mixed
    share, that is half of its residual mass. For the Gaussian share, it is the third of it
    cut between 400 and 600 m. Until December 2026, the residual mass was held evenly
    between its bottom and top. Then half of the Gaussian share's came back: 1.5 times as
    much.
    """
    mixed = profile == "mixed"
    st = puff(700.0, 200.0, mixed=mixed)
    step(st, 400.0)
    above = 0.5 if mixed else 1 - image_share(400.0, 700.0, 200.0)
    assert st.mres[0] == pytest.approx(above, rel=1e-12)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)
    assert st.mmix[0] == (st.m[0] if mixed else 0.0)
    assert held_between(st) == pytest.approx((400.0, LID), abs=1e-9)
    held = st.mres[0]
    back = 0.25 if mixed else image_share(600.0, 700.0, 200.0) - image_share(400.0, 700.0, 200.0)
    assert step(st, 600.0) == 1.0 / 600.0
    assert st.mres[0] == pytest.approx(held - back, rel=1e-6)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)
    if mixed:
        assert st.mmix[0] == st.m[0]
    else:
        assert back / held == pytest.approx(0.326, abs=1e-3)
        assert st.mmix[0] == pytest.approx(back, rel=1e-6)
        assert st.m[0] - st.mmix[0] == pytest.approx(1 - held, rel=1e-12)


def test_mass_cut_off_above_a_puff_comes_back_only_from_there() -> None:
    """A narrow puff high in a layer that falls far below it: a small rise returns almost nothing.

    The lid falls from 800 m to 300 m under a puff at 700 m (sigma_z 50 m): nearly all of
    it is held aloft, around 700 m. A rise back to 400 m returns what the lid cut between
    300 and 400 m, about 3e-9 of it. Until December 2026, the model held it evenly between
    300 and 800 m. Then a fifth of it came back, and the air at the ground jumped a hundred
    million times.
    """
    st = puff(700.0, 50.0)
    step(st, 300.0)
    held = st.mres[0]
    assert held == pytest.approx(1 - image_share(300.0, 700.0, 50.0), rel=1e-12)
    step(st, 400.0)
    back = held - st.mres[0]
    assert back == pytest.approx(
        image_share(400.0, 700.0, 50.0) - image_share(300.0, 700.0, 50.0), rel=1e-6
    )
    assert back < 1e-8


@pytest.mark.parametrize("profile", ["gaussian", "mixed"])
@pytest.mark.parametrize("noise", [-1e-10, -1e-15, -1e-16, 1e-16, 1e-15, 1e-13, 1e-10])
def test_rounding_after_a_real_fall_moves_nothing_back(profile: str, noise: float) -> None:
    """Once a residual layer exists, a lid a rounding error off its new top moves nothing.

    Before the tolerance, a lid a rounding error higher returned that sliver of the
    residual layer to the puff. That then marked a Gaussian puff as mixed and multiplied
    its ground factor by 2.5.
    """
    mixed = profile == "mixed"
    st = puff(700.0, 200.0, mixed=mixed)
    step(st, 400.0)
    before = state(st)
    gzx = step(st, 400.0 * (1 + noise))
    assert state(st) == before
    assert math.isnan(st.dmix[0]) != mixed
    assert gzx == (1.0 / (400.0 * (1 + noise)) if mixed else 0.0)


def test_a_small_return_mixes_only_what_returns() -> None:
    """A real but tiny return changes the puff's air at the ground in proportion to its mass.

    Before, any return marked the whole puff as mixed through the layer. With that rule,
    its ground factor here goes up 24 times, for a millionth of the residual layer.
    """
    st = puff(300.0, 100.0)
    lid = 400.0
    before = air(st, step(st, lid), lid)
    held, kept = st.mres[0], st.m[0]
    first_bin = st.rm[0][round(lid / RES_DZ)]
    lid = 400.0 * (1 + 1e-6)
    gzx = step(st, lid)
    back = first_bin * (lid * (1 - LID_RTOL) - 400.0) / RES_DZ
    assert held - st.mres[0] == pytest.approx(back, rel=1e-9)
    assert st.mmix[0] == pytest.approx(back, rel=1e-9)
    assert st.m[0] - st.mmix[0] == pytest.approx(kept, rel=1e-15)
    assert gzx == 1.0 / lid
    assert st.mmix[0] / st.m[0] < 2e-6
    assert abs(air(st, gzx, lid) / before - 1) < 5e-5


def test_each_share_is_cut_off_by_its_own_profile() -> None:
    """When the lid falls again, each share loses its own part above the new top.

    The mixed share loses 1 - h_new/h_old of itself. The Gaussian share loses what lies
    above the new top in its profile. Here, the Gaussian share did not spread since its
    first cut (same sigma_z), so its profile is the one under the first lid, cut off at
    400 m. Both join the residual layer, and what stays of the Gaussian share is that
    profile cut at 300 m.
    """
    st = puff(300.0, 100.0)
    step(st, 400.0)
    assert (st.gtop[0], st.gsz[0], st.gref[0]) == (400.0, 100.0, LID)
    step(st, 600.0)
    mx, mg, held = st.mmix[0], st.m[0] - st.mmix[0], st.mres[0]
    assert 0 < mx < st.m[0]
    step(st, 300.0)
    from_mixed = mx * (1 - 300.0 / 600.0)
    from_gaussian = mg * (1 - image_share(300.0, 300.0, 100.0) / image_share(400.0, 300.0, 100.0))
    assert st.mmix[0] == pytest.approx(mx - from_mixed, rel=1e-12)
    assert st.m[0] - st.mmix[0] == pytest.approx(mg - from_gaussian, rel=1e-12)
    assert st.mres[0] == pytest.approx(held + from_mixed + from_gaussian, rel=1e-12)
    assert held_between(st) == pytest.approx((300.0, LID), abs=1e-9)
    assert (st.gtop[0], st.gsz[0], st.gref[0]) == pytest.approx((300.0, 100.0, LID), rel=1e-12)


def spray_over(st: PuffState, lid: float, height: float = 30.0) -> tuple[float, float, float]:
    """Return what one sub-step of spray takes from each share of the puff, and the rate.

    The spray box covers the puff's center, from the ground to ``height``. The function
    returns the Gaussian share's loss, the mixed share's loss and the loss of a share
    that the spray holds whole: the box's overlap times ``1 - exp(-lambda tau)``.
    """
    zone = SprayZone(half=50.0, height=height, lam=np.array([1e-3]), t_on=0.0, t_off=1e9, n_sub=1)
    still = np.zeros(1)
    cap = _spray_capture(zone, st, ONE, (still, still), np.array([lid]), (0.0, 60.0))
    across = math.erf(50.0 / (math.sqrt(2) * st.sy[0]))
    return float(cap[0, 0]), float(cap[1, 0]), across**2 * (1.0 - math.exp(-0.06))


def test_the_spray_takes_from_each_share_by_its_own_profile() -> None:
    """The spray takes from each share what lies below its top, as that share's profile has it.

    The mixed share is even to its depth: 30 m of 800 m. The Gaussian share is reflected at
    the ground and under the lid, and is even in a puff that fills the layer. After the lid
    cuts it at 400 m, it is that profile cut off there. Until December 2026, the spray took
    the uncut ground-reflected Gaussian's part from both shares.
    """
    st = puff(20.0, 600.0)
    st.mmix[0], st.dmix[0] = 0.25, LID
    gauss, mixed, whole = spray_over(st, LID)
    assert mixed == pytest.approx(0.25 * whole * 30.0 / LID, rel=1e-12)
    assert gauss == pytest.approx(0.75 * whole * image_share(30.0, 20.0, 600.0), rel=1e-12)
    # the lid's images matter here: the ground-reflected Gaussian alone gives 5% less
    assert image_share(30.0, 20.0, 600.0, math.inf) < 0.96 * image_share(30.0, 20.0, 600.0)
    # past 1.6 lids of spread, the Gaussian share is even through the layer too
    wide = puff(20.0, 1.7 * LID)
    assert spray_over(wide, LID)[0] == pytest.approx(spray_over(wide, LID)[2] * 30.0 / LID)

    cut = puff(300.0, 100.0)
    step(cut, 400.0)
    assert (cut.gtop[0], cut.gsz[0]) == (400.0, 100.0)
    gauss, mixed, whole = spray_over(cut, 400.0, height=250.0)
    below = image_share(250.0, 300.0, 100.0) / image_share(400.0, 300.0, 100.0)
    assert mixed == 0.0
    assert gauss == pytest.approx(cut.m[0] * whole * below, rel=1e-9)

    free = puff(20.0, 15.0)
    gauss, _, whole = spray_over(free, math.inf)
    assert gauss == pytest.approx(whole * image_share(30.0, 20.0, 15.0, math.inf), rel=1e-12)


def test_a_puff_that_fills_the_layer_is_all_mixed() -> None:
    """Once sigma_z passes 1.6 times the lid, the Gaussian share counts as mixed too."""
    st = puff(300.0, 100.0)
    step(st, 400.0)
    step(st, 600.0)
    assert 0 < st.mmix[0] < st.m[0]
    st.sz[0] = 1.7 * 600.0
    assert step(st, 600.0) == 1.0 / 600.0
    assert st.mmix[0] == st.m[0]
    assert st.gtop[0] == np.inf


def test_a_fall_under_the_tolerance_moves_nothing_even_at_the_lid() -> None:
    """The lid tolerance, not the mass floor, is what ignores a sub-micrometer fall.

    A narrow puff centered on the lid has enough mass at the top. Without the tolerance,
    even a fall of half the tolerance, 0.4 micrometers, moves 6e-8 of it. That is well
    over the mass floor. A fall of twice the tolerance moves its share.
    """
    for rel, moves in ((0.5 * LID_RTOL, False), (2 * LID_RTOL, True)):
        new_top = LID * (1 - rel)
        above = 1 - image_share(new_top, LID, 10.0)
        assert above > 10 * RESIDUAL_MIN_SHARE
        st = puff(LID, 10.0)
        step(st, new_top)
        assert st.mres[0] == (pytest.approx(above, rel=1e-6) if moves else 0.0)


def test_a_small_real_fall_still_counts() -> None:
    """A fall of 0.8 mm is far above the tolerance (0.8 µm at 800 m) and moves its share."""
    assert LID_RTOL * LID < 1e-6
    st = puff(700.0, 200.0, mixed=True)
    step(st, LID - 8e-4)
    assert st.mres[0] == pytest.approx(1e-6, rel=1e-6)


def test_a_negligible_transfer_stays_in_the_puff() -> None:
    """Under 1e-9 of the puff above the new top: nothing moves and the puff stays Gaussian.

    A ground-level puff with sigma_z 60 m has about 3e-11 of its mass above 400 m.
    """
    assert 1 - image_share(400.0, 0.0, 60.0) < RESIDUAL_MIN_SHARE
    st = puff(0.0, 60.0)
    for blh in (400.0, LID):
        assert step(st, blh) == 0.0
        assert st.mres[0] == 0.0
        assert st.m[0] == 1.0
        assert st.mmix[0] == 0.0
        assert st.gtop[0] == np.inf
        assert math.isnan(st.dmix[0])


@pytest.mark.parametrize("new_top", [395.0, 399.99, 400.01, 405.0, 450.0])
def test_a_cut_leaves_the_air_at_the_ground_as_it_was(new_top: float) -> None:
    """However close the lid falls to a puff's center, the air at the ground stays what it was.

    The share above the new top goes to the residual layer, and what stays is the profile
    below it. So the same air stays at the ground. Until December 2026, a lid that fell
    just above the center left a puff reflected under the new lid instead. At 405 m, the
    puff lost 0.65 of its air at the ground in that step; at 395 m, it lost none.
    """
    st = puff(400.0, 50.0)
    before = air(st, 0.0, LID)
    after = air(st, step(st, new_top), new_top)
    assert st.mres[0] == pytest.approx(1 - image_share(new_top, 400.0, 50.0), rel=1e-12)
    assert after == pytest.approx(before, rel=1e-12)


def test_a_lid_falling_above_the_last_cut_still_cuts_the_spread_profile() -> None:
    """A puff cut at 400 m spreads up under a lid that rose to 600 m; the lid falls to 500 m.

    Since the cut, the Gaussian share spread above its old cut. It loses what is above
    500 m (:func:`share_above_cut`), 9% of the puff here, besides a sixth of the mixed
    share. The air at the ground stays what it was. Until December 2026, only a lid below
    the last cut cut the Gaussian share, so this one lost none of it.
    """
    st = puff(300.0, 100.0)
    step(st, 400.0)
    st.sz[0] = 200.0
    lid = 600.0
    before = air(st, step(st, lid), lid)
    mg, mx, held = st.m[0] - st.mmix[0], st.mmix[0], st.mres[0]
    spread = (st.sz[0], st.gsz[0], st.gref[0], st.gtop[0])
    assert spread == (200.0, 100.0, LID, 400.0)
    lid = 500.0
    after = air(st, step(st, lid), lid)
    args = (lid, 300.0, *spread[:3], spread[3], 600.0)
    above = float(share_above_cut(*(np.array([v]) for v in args))[0])
    assert mg * above > 0.08
    assert st.mres[0] - held == pytest.approx(mg * above + mx / 6, rel=1e-12)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)
    assert after == pytest.approx(before, rel=1e-9)
    assert held_between(st)[0] == pytest.approx(lid, abs=1e-9)


def test_a_cut_top_sinks_with_its_particles() -> None:
    """The top of a cut profile sinks as far as its center, down to 1 m; never cut stays so.

    The whole profile sinks with its particles, and the residual layer above sinks with it.
    If the top stays where the cut was, it leaves a smaller and smaller part of the
    profile. Take a puff at 75 m (sigma_z 25 m) cut at 65 m: it then has 0.69 times the
    air at the ground once it sinks 10 m, and 0.44 times after 30 m. That was so in a
    version never on the site.
    """
    tops = np.array([np.inf, 65.0, 65.0, 65.0, 0.5])
    sank = np.array([10.0, 10.0, 64.5, 80.0, 3.0])
    expected = [np.inf, 55.0, SETTLED_TOP_MIN, SETTLED_TOP_MIN, 0.5]  # a top under 1 m stays
    assert _settled_top(tops, sank).tolist() == expected
    for sunk, sz, ratio in ((10.0, 26.0, 0.69), (30.0, 27.0, 0.44)):  # grown as it sank
        z = 75.0 - sunk
        top = float(_settled_top(np.array([65.0]), np.array([sunk]))[0])
        stayed, settled = (
            float(ground_factor_cut(*(np.array([v]) for v in (z, sz, 25.0, np.inf, t, 65.0)))[0])
            for t in (65.0, top)
        )
        assert stayed / settled == pytest.approx(ratio, abs=0.01)


def test_a_puff_released_above_the_lid_is_cut_at_release() -> None:
    """At release, whatever of a puff is above the lid goes to the residual layer.

    Here, 98% of a puff at 400 m (sigma_z 50 m) under a 300 m lid goes there. The air at
    the ground is the whole puff's, as in the free air. Until December 2026, such a puff
    stayed whole in the free air. Then a lid that rose past its center doubled that air in
    one step, while a puff cut by a falling lid lost its top for good.
    """
    st = puff(400.0, 50.0, released=False)
    whole = air(st, 0.0, np.inf)
    gzx = step(st, 300.0)
    assert st.mres[0] == pytest.approx(1 - image_share(300.0, 400.0, 50.0, ref=math.inf), rel=1e-12)
    assert st.mres[0] == pytest.approx(0.977, abs=1e-3)
    assert (st.gtop[0], st.gsz[0], st.gref[0]) == (300.0, 50.0, np.inf)
    assert held_between(st)[0] == pytest.approx(300.0, abs=1e-9)
    assert air(st, gzx, 300.0) == pytest.approx(whole, rel=1e-12)
    assert _lid_over(st, ONE, np.array([300.0]), residual=True)[0] == 300.0
    assert _lid_over(st, ONE, np.array([300.0]), residual=False)[0] == np.inf


@pytest.mark.parametrize(("rise", "worst"), [(1.0, 1.057), (0.5, 1.028)])
def test_a_rising_lid_returns_the_mass_cut_off_a_little_at_a_time(
    rise: float, worst: float
) -> None:
    """A lid that rises through mass cut off at release brings it down a step's rise at a time.

    The lid cuts the puff at release as above. Then the lid rises ``rise`` m a step to
    500 m. Each step returns what the lid cut in that rise. So the air at the ground
    changes by under 1% of the puff's well-mixed air a step. Once the air is over 5% of
    that, it grows at most 5.7% a step, and half that in steps half as big: there is no
    jump.

    Until December 2026, the puff stayed whole in the free air until the lid passed its
    center. The air at the ground then jumped 1.8 times in one step, however small the
    step.
    """
    st = puff(400.0, 50.0, released=False)
    gzx = step(st, 300.0)
    last, most = air(st, gzx, 300.0), 0.0
    for blh in np.arange(300.0 + rise, 500.0 + rise / 2, rise):
        gzx = step(st, blh)
        now = air(st, gzx, blh)
        assert abs(now - last) * blh < 0.01
        if last * blh > 0.05:
            most = max(most, now / last)
        last = now
        assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-14)
    assert most == pytest.approx(worst, abs=1e-3)
    assert st.mres[0] == pytest.approx(1 - image_share(500.0, 400.0, 50.0, ref=math.inf), rel=1e-6)


@pytest.mark.parametrize(
    ("z", "sz", "profile"),
    [(700.0, 200.0, "mixed"), (700.0, 200.0, "gaussian"), (450.0, 50.0, "gaussian")],
)
def test_a_wobbling_lid_mixes_down_less_than_one_bin(z: float, sz: float, profile: str) -> None:
    """A lid that wobbles by 10 m mixes down less than the 20 m bin it wobbles in, then nothing.

    The lid falls from 800 m to 400 m, then wobbles between 410 and 400 m twenty times.
    Each rise mixes what it returns through the layer, and each fall cuts off the layer's
    share above 400 m. A mixed share is as dense as the mass it held above, so nothing
    moves (1e-9 of the puff). A Gaussian share held more there, in the bin from 400 to
    420 m. Of that, 95% comes down over the first ten wobbles: 1.5% of the puff at 700 m
    (sigma_z 200 m), 11% at 450 m (50 m). After that, a wobble moves under 1e-7.

    Until December 2026, the residual mass was held evenly through 400-800 m, and each
    wobble brought down 1/40 of it more than it cut.
    """
    mixed = profile == "mixed"
    st = puff(z, sz, mixed=mixed)
    step(st, 400.0)
    held, in_bin = st.mres[0], st.rm[0][round(400.0 / RES_DZ)]
    for _ in range(20):
        step(st, 410.0)
        step(st, 400.0)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-14)
    brought_down = held - st.mres[0]
    if mixed:
        assert abs(brought_down) < 1e-8
    else:
        assert 0.9 * in_bin < brought_down < in_bin
    before = st.mres[0]
    step(st, 410.0)
    step(st, 400.0)
    assert abs(st.mres[0] - before) < 1e-7


def test_residual_mass_settles_back_into_the_layer() -> None:
    """Residual mass sinks with the puff's particles, and mixes back down once below the lid.

    The run moves ``rset`` by the settling speed each step. Here the mass cut off evenly
    between 400 and 800 m sinks 100 m: what is now below 400 m, a quarter, comes back.
    Until December 2026 the residual mass never settled.
    """
    st = puff(700.0, 200.0, mixed=True)
    step(st, 400.0)
    held = st.mres[0]
    st.rset[0] += 100.0
    step(st, 400.0)
    assert st.mres[0] == pytest.approx(0.75 * held, rel=1e-8)
    assert held_between(st) == pytest.approx((400.0, LID - 100.0), abs=1e-6)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)


def settled_in(st: PuffState) -> tuple[float, float, float]:
    """Return the mass settled in below the lid and its lowest and highest bin middle, m."""
    _, _, mass, z, _ = _settled_in(st, ONE)
    return float(np.sum(mass)), float(np.min(z)), float(np.max(z))


def test_with_height_settled_mass_stays_at_its_height_until_the_lid_rises_past_it() -> None:
    """With ``--residual-return height``, a lid that rises entrains only what it grows through.

    The mass cut off evenly between 400 and 800 m sinks 100 m. Under a lid that stays at
    400 m, none of it comes back. The quarter now below 400 m settles in at its height,
    between 300 and 400 m. The lid then rises to 500 m and takes in what is between 400 and
    500 m, another quarter. The quarter below 400 m stays where it is. When the lid falls
    back to 350 m, it holds again the half of that quarter that it is now below.
    """
    st = puff(700.0, 200.0, mixed=True)
    step(st, 400.0)
    held, m_was = st.mres[0], st.m[0]
    st.rset[0] += 100.0
    step(st, 400.0, "height")
    assert st.mres[0] == pytest.approx(0.75 * held, rel=1e-8)
    mass, z_lo, z_hi = settled_in(st)
    assert mass == pytest.approx(0.25 * held, rel=1e-8)
    assert (z_lo, z_hi) == pytest.approx((300.0 + RES_DZ / 2, 400.0 - RES_DZ / 2), abs=1e-6)
    step(st, 500.0, "height")
    assert st.mres[0] == pytest.approx(0.5 * held, rel=1e-8)
    assert st.m[0] == pytest.approx(m_was + 0.25 * held, rel=1e-8)
    assert settled_in(st)[0] == pytest.approx(0.25 * held, rel=1e-8)
    assert held_between(st) == pytest.approx((500.0, LID - 100.0), abs=1e-6)
    assert st.m[0] + st.mres[0] + st.msin[0] == pytest.approx(1.0, rel=1e-15)
    step(st, 350.0, "height")
    assert settled_in(st)[0] == pytest.approx(0.125 * held, rel=1e-6)
    assert st.m[0] + st.mres[0] + st.msin[0] == pytest.approx(1.0, rel=1e-15)


@pytest.mark.parametrize("dz", [5.0, 1.0, 0.25])
def test_with_height_a_lid_rising_in_small_steps_takes_in_all_held_mass(dz: float) -> None:
    """A lid that rises back up in steps smaller than a bin takes in all the mass held below it.

    The mass cut off evenly between 400 and 800 m does not settle. The lid rises back to
    800 m by ``dz`` a step. None of the mass stays held or counts as settled in. Before a
    fix in December 2026, a bin that the lid was partway through kept its old bounds. So
    22-36% of it stayed behind as settled in.
    """
    st = puff(700.0, 200.0, mixed=True)
    step(st, 400.0)
    for lid in np.arange(400.0 + dz, LID + dz / 2, dz):
        step(st, float(lid), "height")
    # all but the top 8e-7 m (LID_RTOL of the lid), which a lid back at 800 m still holds
    assert st.mres[0] == pytest.approx(0.0, abs=1e-8)
    assert st.msin[0] == pytest.approx(0.0, abs=1e-12)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-12)


def test_with_height_settled_mass_stays_at_its_height_in_a_puff_wider_than_the_layer() -> None:
    """Lead that settles in keeps its height even in a puff already wider than the layer.

    A puff spread to sigma_z 800 m (twice the 400 m lid) has its held lead settle 100 m.
    The quarter of it now under the lid stays there, as deep as its 20 m bins, because it
    did not spread since then. Until a fix in December 2026, it took the puff's own
    sigma_z. So in a puff grown wide by day, it mixed to the ground at once, as with
    ``mixed``.
    """
    st = puff(700.0, 200.0, mixed=True)
    step(st, 400.0)
    held, m_was = st.mres[0], st.m[0]
    st.rset[0] += 100.0
    st.sz[0] = 2.0 * 400.0
    gzx = step(st, 400.0, "height")
    assert st.mres[0] == pytest.approx(0.75 * held, rel=1e-8)
    assert st.msin[0] == pytest.approx(0.25 * held, rel=1e-8)
    assert st.m[0] == m_was
    assert gzx == pytest.approx(1.0 / 400.0)
    _, _, _, z, spread = _settled_in(st, ONE)
    assert np.all((z > 300.0) & (z < 400.0))
    assert np.all(spread <= RES_DZ / math.sqrt(12.0) + 1e-9)
    assert st.m[0] + st.mres[0] + st.msin[0] == pytest.approx(1.0, rel=1e-15)


def test_with_height_settled_mass_mixes_once_it_has_spread_through_the_layer() -> None:
    """Settled-in lead joins the mixed share once it spreads 1.6 times the lid after it settles in.

    The lead of the test above stays while the puff grows from sigma_z 800 to 1,000 m
    (600 m of spread since, under 1.6 x 400 m). It mixes when the puff grows to 1,100 m
    (755 m since). This is the same rule as for a share that the lid cut: it counts as
    mixed once it spreads that far after its cut.
    """
    st = puff(700.0, 200.0, mixed=True)
    step(st, 400.0)
    held = st.mres[0]
    st.rset[0] += 100.0
    st.sz[0] = 800.0
    step(st, 400.0, "height")
    settled, m_was = st.msin[0], st.m[0]
    st.sz[0] = 1000.0
    step(st, 400.0, "height")
    assert st.msin[0] == pytest.approx(settled, rel=1e-12)
    st.sz[0] = 1100.0
    step(st, 400.0, "height")
    assert st.msin[0] == 0.0
    assert settled == pytest.approx(0.25 * held, rel=1e-8)
    assert st.m[0] == pytest.approx(m_was + settled, rel=1e-12)
    assert st.mmix[0] == st.m[0]
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)


@pytest.mark.slow
def test_second_cuts_leave_the_air_at_the_ground_as_it_was() -> None:
    """A puff cut, spread since and cut again keeps its air at the ground, to 2e-9.

    There are 3,456 puffs at 30-600 m (sigma_z 10-150 m), released under a lid of
    80-900 m (or under it a step before). They grow by 1.05-3 times while the lid rises by
    up to 3 times, and then the lid falls by 0.1-50%.

    The fall cuts again the 2,376 that the first lid cut, and the step conserves mass. The
    test compares the air where it is over 1e-6 of the puff's well-mixed air. Where it is
    less, it changes by under 1e-15 of that. In a version never on the site, such a second
    cut took a profile near the puff's own, and the air changed by up to 3 times in one
    step.
    """
    grid = itertools.product(
        (30.0, 100.0, 250.0, 600.0),
        (10.0, 50.0, 150.0),
        (80.0, 200.0, 450.0, 900.0),
        (1.05, 1.5, 3.0),
        (1.0, 1.5, 3.0),
        (0.999, 0.95, 0.7, 0.5),
        (False, True),
    )
    z, sz, lid, grow, rise, drop, released = np.array(list(grid)).T
    n = len(z)
    st = PuffState.initial(
        {"t": np.zeros(n), "z": z.copy(), "sy": np.full(n, 100.0), "sz": sz.copy()}
    )
    st.m[:], st.released[:] = 1.0, True
    st.plid[:] = np.where(released > 0, 2000.0, st.plid)
    every = np.arange(n)

    def air_now(blh: np.ndarray) -> np.ndarray:
        gzx = _residual_layer_step(st, every, blh)
        gz = _gaussian_ground_factor(st, every, blh)
        out: np.ndarray = (st.m - st.mmix) * gz + st.mmix * gzx
        return out

    air_now(lid)
    cut = np.isfinite(st.gtop)
    st.sz[:] = sz * grow
    before = air_now(lid * rise)
    mass = st.m + st.mres
    after = air_now(lid * rise * drop)
    assert cut.sum() == 2376
    assert np.abs(st.m + st.mres - mass).max() < 1e-15
    seen = cut & (before * lid * rise > 1e-6)
    assert seen.sum() > 2000
    assert np.abs(after[seen] / before[seen] - 1).max() < 2e-9
    assert (np.abs(after - before) * lid * rise)[cut & ~seen].max() < 1e-15


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_random_repeated_cuts_keep_the_air_at_the_ground(seed: int) -> None:
    """Puffs cut again and again under a random lid keep their air at the ground, to 1e-5.

    There are 300 puffs at 5-1,500 m (sigma_z 2-300 m) under a lid of 50-2,500 m. In each
    of 30 steps, sigma_z grows by up to 15%, and the lid changes by -40% to +30%. The test
    compares the Gaussian share's air at the ground before and after each fall, where it
    is over 1e-30 per m. No cut misses (``_Budget.missed_cuts``).

    The air changes by more than 1e-5 of itself only where it is less than 1e-8 of the
    puff's well-mixed air. There, the step leaves in the puff a transfer under 1e-9 of its
    mass (``RESIDUAL_MIN_SHARE``), and the new lid folds that part back.

    A version never on the site took the share kept as 1 minus the share above the new
    lid, and summed images past 1.6 lids of spread. With 8 seeds of 400 puffs and 40 steps,
    108 cuts then missed by more than 0.1%, some by 5%.
    """
    rng = np.random.default_rng(seed)
    n = 300
    st = PuffState.initial(
        {
            "t": np.zeros(n),
            "z": rng.uniform(5.0, 1500.0, n),
            "sy": np.full(n, 50.0),
            "sz": rng.uniform(2.0, 300.0, n),
        }
    )
    st.m[:], st.released[:] = 1.0, True
    every = np.arange(n)
    lid = rng.uniform(50.0, 2500.0, n)
    budget = _Budget()
    seen = 0
    for _ in range(30):
        pl, cut_before = st.plid.copy(), np.isfinite(st.gtop)
        known = np.isfinite(pl)
        under = np.where(known, pl, lid)
        mass = st.m.copy()
        before = (st.m - st.mmix) * _gaussian_ground_factor(st, every, under)
        _residual_layer_step(st, every, lid, "height", budget)
        after = (st.m - st.mmix) * _gaussian_ground_factor(st, every, lid)
        fell = known & (lid < pl * (1.0 - 1e-9)) & cut_before & np.isfinite(st.gtop)
        check = fell & (before > 1e-30)
        seen += int(check.sum())
        change = np.abs(after - before)[check]
        allowed = np.maximum(1e-5 * before, 1e-8 * mass / lid)[check]
        assert (change <= allowed).all()
        st.sz *= rng.uniform(1.0, 1.15, n)
        lid = np.clip(lid * rng.choice([0.6, 0.85, 0.97, 1.0, 1.05, 1.3], n), 30.0, 3000.0)
    assert seen > 500
    assert budget.missed_cuts == 0


def _far_above_the_ground() -> PuffState:
    """Return a puff at 1,210 m (sigma_z 10 m) cut at 1,230 m, then grown to 19 m under 2,400 m."""
    st = puff(1210.0, 10.0, released=False)
    step(st, 1230.0)
    st.sz[0] = 19.0
    step(st, 2400.0)
    return st


def test_a_puff_with_no_air_at_the_ground_is_cut_again_as_it_is() -> None:
    """A second cut with nothing to match keeps the profile, and the air comes down later.

    The puff of :func:`_far_above_the_ground` has no air at the ground to double precision.
    So a lid that falls to 1,270 m gives the search for a virtual cut nothing to match. The
    model describes the puff as cut at 1,270 m now, and the puff keeps nearly all of its
    profile. Once it spreads to sigma_z 400 m under that lid, its air at the ground is
    within 2% of an uncut puff's.

    In a version never on the site, two ground factors below 1e-300 counted as a match.
    That version put the cut at 635 m, 59 sigma_z below the center, where it keeps
    nothing. The puff had no air at the ground until it filled the layer.
    """
    st = _far_above_the_ground()
    step(st, 1270.0)
    assert st.gtop[0] == pytest.approx(1270.0)
    assert st.gsz[0] == pytest.approx(19.0)
    assert float(share_below(st.gtop[0], st.z[0], st.gsz[0], st.gref[0])) > 0.99
    st.sz[0] = 400.0
    step(st, 1270.0)
    m = st.m[0] - st.mmix[0]
    gauss = m * float(_gaussian_ground_factor(st, ONE, np.array([1270.0]))[0])
    uncut = m * float(ground_factor(np.array([1210.0]), np.array([400.0]), np.array([1270.0]))[0])
    assert uncut > 1e-5
    assert gauss / uncut == pytest.approx(1.0, abs=0.02)


def test_a_second_cut_with_its_air_at_the_ground_below_1e_300_spreads_as_it_should() -> None:
    """A puff whose air at the ground is below 1e-300 is cut again at the lid now.

    The puff is at 400 m with sigma_z 10 m, and has a cut at 420 m. Then it is under a lid
    of 880 m while it grows to 10.7 m, and then under one of 405 m. Its air at the ground
    (about 1e-303 per m) is too small to match, though the search's path passes ground
    factors above 1e-300.

    The model cuts it at 405 m now. Once it spreads to sigma_z 100 m, its air at the
    ground is within 1% of a direct solution on a 1 m grid. A search for where the path
    falls through 1e-300 put the cut at 360 m, which kept 3e-5 of the profile and gave 2.9
    times the air.
    """
    z, steps = 400.0, [(420.0, 10.0), (880.0, 10.7), (405.0, 10.7), (405.0, 100.0)]
    st = puff(z, steps[0][1])
    for lid, sz in steps:
        st.sz[0] = sz
        step(st, lid)
    assert st.gtop[0] == pytest.approx(405.0)
    m = st.m[0] - st.mmix[0]
    gauss = m * float(_gaussian_ground_factor(st, ONE, np.array([405.0]))[0])
    direct = column_under_a_falling_lid(z, steps)[-1][1]
    assert gauss == pytest.approx(direct, rel=0.01)


@pytest.mark.parametrize("returns", ["height", "mixed"])
def test_what_a_virtual_cut_cannot_keep_is_cut_off_with_the_rest(
    monkeypatch: pytest.MonkeyPatch, returns: str
) -> None:
    """A virtual cut that keeps none of the puff it describes: all of it is cut off.

    That happens when a puff with no air at the ground to match gets a cut tens of
    sigma_z below its center. Then the cut at the lid now keeps nothing. Here the test
    makes the search answer a cut at 1 m. What the puff keeps under the lid, with no air
    at the ground, goes into the residual layer with what was cut off, by the profile
    above the lid. So every held bin has some depth. The mass stays whole, and once it
    settles back below the lid, it deposits as a number.

    In a version never on the site, it was held at the lid itself, in a band of no depth.
    That band settled in with no spread and made the air at the ground not a number with
    ``--residual-return height``.
    """
    from dispersal import model  # noqa: PLC0415 - patched here only

    st = _far_above_the_ground()
    total = st.m[0] + st.mres[0]

    def at_the_ground(h: np.ndarray, sz: np.ndarray, *_: np.ndarray) -> tuple[np.ndarray, ...]:
        return np.ones_like(h), sz, np.full_like(h, np.inf)

    monkeypatch.setattr(model, "matching_cut", at_the_ground)
    step(st, 1270.0, returns)
    assert st.m[0] - st.mmix[0] == pytest.approx(0.0, abs=1e-15)
    assert st.m[0] + st.mres[0] == pytest.approx(total, rel=1e-15)
    assert held_between(st)[0] == pytest.approx(1270.0, rel=1e-12)
    held = st.rm[0] > 0
    assert (st.rhi[0] - st.rlo[0])[held].min() > 0
    st.rset[0] += 100.0  # it settles 100 m back below the lid
    step(st, 1270.0, returns)
    dep, gz = _deposit_settled_in(st, ONE, np.array([1270.0]), np.array([0.01]), 60.0)
    assert np.isfinite([*dep, *gz, st.msin[0], st.m[0]]).all()
    assert st.m[0] + st.mres[0] + st.msin[0] + dep[0] == pytest.approx(total, rel=1e-14)


def test_a_puff_a_lid_falls_far_below_is_held_whole_and_settles_back_as_a_number() -> None:
    """A lid that falls in one step from 1,220 m to 500 m below a puff at 1,210 m (sigma_z 10 m).

    The puff, cut once at 1,220 m, has no air at the ground to match, and the cut at
    500 m keeps none of it. So all of it is held, by its profile above the lid. After it
    settles 2 cm, it settles back in as a number. In a version never on the site, what the
    first cut kept was held in a band of no depth at 500 m. That band settled in with no
    spread. With ``--residual-return height``, the air at the ground and the mass
    deposited were not numbers.
    """
    st = puff(1210.0, 10.0)
    for lid in (4000.0, 1220.0, 500.0):
        step(st, lid, "height")
    assert st.m[0] == 0.0
    assert st.mres[0] == pytest.approx(1.0, rel=1e-14)
    st.rset[0] += 0.02
    step(st, 500.0, "height")
    dep, gz = _deposit_settled_in(st, ONE, np.array([500.0]), np.array([1e-3]), 60.0)
    assert np.isfinite([*dep, *gz, st.msin[0], st.mres[0]]).all()
    assert st.mres[0] + st.msin[0] + dep[0] == pytest.approx(1.0, rel=1e-14)


def test_a_lid_falling_past_a_high_narrow_puff_keeps_what_a_direct_solution_keeps() -> None:
    """A lid that falls 2 m a step from 1,300 m past a puff at 1,210 m (sigma_z 10 to 14 m).

    The puff has no air at the ground to match at any cut. So the model describes the puff
    at each cut as the Gaussian it is, cut at the lid now. The share it keeps is within 5%
    of a direct solution on a 0.25 m grid wherever that is over 1e-6 (5.2e-7 against
    5.4e-7 after the 80 steps).

    In a version never on the site, such a cut was reflected under the last lid, though
    that lid was below the puff's center. This folded back what it cut off: the puff kept
    0.098, 180,000 times too much.
    """
    seq = [(1300.0 - 2.0 * i, 10.0 + 0.05 * i) for i in range(80)]
    direct = column_under_a_falling_lid(1210.0, seq, dz=0.25)
    st = puff(1210.0, 10.0)
    for (lid, sz), (held, _) in zip(seq, direct, strict=True):
        st.sz[0] = sz
        step(st, lid, "height")
        if 1.0 - held > 1e-6:
            assert st.m[0] - st.mmix[0] == pytest.approx(1.0 - held, rel=0.05)
    assert st.m[0] - st.mmix[0] < 1e-6


def test_a_band_cut_off_to_a_bin_edge_has_no_piece_of_no_depth() -> None:
    """A band cut off whose top falls on a bin's edge ends in the bin below it.

    The puff is at 10 m (sigma_z 38 m), and its residual layer settled 1,860 m. The lid
    cuts it at 20 m and then at 19.979 m. With its settling, the band cut off reaches
    1,880 m to rounding, a bin's edge.

    Its last piece, which also takes the profile's tail above the band, is in the bin
    below, with depth. Once it settles in, its spread is a number. In a version never on
    the site, that piece was the edge itself, a bin of no depth. With
    ``--residual-return height``, its air at the ground was not a number.
    """
    st = puff(10.0, 38.0)
    st.rset[0] = 1860.0
    step(st, 20.000000000000032, "height")
    back = st.mres[0]
    st.rm[0], st.rlo[0], st.rhi[0], st.mres[0] = 0.0, np.inf, -np.inf, 0.0
    st.m[0] += back
    st.mmix[0] += back
    step(st, 19.97944851620754, "height")
    held = st.rm[0] > 0
    assert held.any()
    assert (st.rhi[0] - st.rlo[0])[held].min() > 0
    st.rset[0] += 0.05
    step(st, 19.97944851620754, "height")
    _, _, mass, _, spread = _settled_in(st, ONE)
    assert mass.sum() > 0
    assert float(np.min(spread)) > SETTLED_SPREAD_MIN


def test_settled_in_lead_with_no_depth_has_the_least_spread() -> None:
    """A settled-in bin with no depth, all its mass at one height, still has a profile.

    No known path makes one; the spread's floor keeps the air at the ground a number.
    """
    st = puff(500.0, 20.0)
    st.sm[0, 5], st.slo[0, 5], st.shi[0, 5] = 0.25, 100.0, 100.0
    st.sv[0, 5], st.msin[0] = 400.0, 0.25
    _, _, _, _, spread = _settled_in(st, ONE)
    assert spread.tolist() == [SETTLED_SPREAD_MIN]
    dep, gz = _deposit_settled_in(st, ONE, np.array([300.0]), np.array([0.01]), 60.0)
    assert np.isfinite([*dep, *gz]).all()


@pytest.mark.slow
@pytest.mark.parametrize("steps", [15, 60, 240])
def test_a_falling_lid_keeps_close_to_a_direct_solution(steps: int) -> None:
    """The lid falls from 800 m to 300 m past a puff at 450 m, in ``steps`` steps.

    sigma_z grows from 27 m to 275 m as the lid falls (sigma_z squared evenly in time).
    It grows on for half as long again under the lid at 300 m. One cut describes a cut
    puff's profile, so each later cut takes a little too much. Against the direct solution
    (:func:`tests.conftest.column_under_a_falling_lid`), the share held aloft is up to
    0.031 too high. The air at the ground (where it is over 1e-3 of the well-mixed air) is
    up to 6% too low. That doesn't grow as the steps get shorter: 0.019 and 4% in 15
    steps, 0.030 and 6% in 60, 0.031 and 6% in 240.
    """
    t = np.arange(steps * 3 // 2 + 1) / steps
    sz = np.sqrt(27.0**2 + (275.0**2 - 27.0**2) * t)
    lid = np.where(t < 1, 800.0 + (300.0 - 800.0) * t, 300.0)
    st = PuffState.initial(
        {"t": np.zeros(1), "z": np.array([450.0]), "sy": np.array([100.0]), "sz": sz[:1]}
    )
    st.m[0], st.released[0], st.plid[0] = 1.0, True, 800.0
    held, got = [], []
    for blh, s in zip(lid, sz, strict=True):
        st.sz[0] = s
        got.append(air(st, step(st, blh), blh))
        held.append(st.mres[0])
        assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-14)
    direct = column_under_a_falling_lid(450.0, list(zip(lid, sz, strict=True)))
    off = np.array(held) - [d[0] for d in direct]
    ratio = np.array(got) / [d[1] for d in direct]
    seen = np.array([d[1] for d in direct]) * lid > 1e-3
    assert min(off) > -0.001
    assert max(off) < (0.02 if steps == 15 else 0.032)
    assert min(ratio[seen]) > (0.959 if steps == 15 else 0.94)
    assert max(ratio[seen]) < 1.0001
