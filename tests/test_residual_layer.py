"""The residual-layer step on one puff (``dispersal.model._residual_layer_step``).

Whatever of a puff is above the mixing height is cut off from the ground until the layer
grows back into it (Stull 1988): at release, and when the mixing height falls. The cut-off
mass is held where it was cut, by height. Mass that mixes back down is mixed through the
layer it rejoins (ground factor 1/depth), and the rest of the puff keeps its profile until
the puff fills the layer. The step works on the change in the lid between steps, and the
lid is interpolated, so a steady lid can still come out a rounding error lower or higher
than last step's. That must move nothing.
"""

import math

import numpy as np
import pytest

from dispersal.model import (
    LID_RTOL,
    RES_DZ,
    RESIDUAL_MIN_SHARE,
    PuffState,
    _gaussian_ground_factor,
    _lid_over,
    _residual_layer_step,
)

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


def step(st: PuffState, blh: float) -> float:
    """One step under mixing height ``blh``, which, with the residual layer on, is every puff's lid.

    Returns the ground factor of the puff's mixed share (0 if it has none).
    """
    return float(_residual_layer_step(st, ONE, np.array([blh]))[0])


def air(st: PuffState, gzx: float, blh: float) -> float:
    """Return the puff's air at the ground per kg, 1/m: each share's mass times its own factor."""
    gz = float(_gaussian_ground_factor(st, ONE, np.array([blh]))[0])
    m, mx = st.m[0], st.mmix[0]
    return float((m - mx) * gz + mx * gzx)


def image_share(h: float, z: float, sz: float, ref: float = LID) -> float:
    """Return the share between 0 and ``h`` of a Gaussian at ``z``, reflected at 0 and at ``ref``.

    Summed over the images here, apart from the model's code; ``ref`` inf: the ground only.
    """
    s2 = math.sqrt(2) * sz
    cs = [z, -z] if math.isinf(ref) else [c + 2 * n * ref for n in range(-30, 31) for c in (z, -z)]
    return sum(0.5 * (math.erf((h - c) / s2) - math.erf(-c / s2)) for c in cs)


def held_between(st: PuffState) -> tuple[float, float]:
    """Bottom and top of the residual mass, m above the air's frame."""
    full = st.rm[0] > 0
    return float(st.rlo[0][full].min() - st.rset[0]), float(st.rhi[0][full].max() - st.rset[0])


def state(st: PuffState) -> tuple[object, ...]:
    """Everything the step may change, to compare before and after."""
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
    layer, and when the lid came back up, the Gaussian puff was marked as mixed: in
    validate_explosion check 2 that changed the ratios from 0.89-1.00 to 0.99-1.08.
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

    The Gaussian share's profile under the lid is reflected at the ground and the lid.
    When the layer grows halfway back, the residual mass below 600 m mixes back down: half
    of the mixed share's, and for the Gaussian share the third of it cut between 400 and
    600 m. Until December 2026 the residual mass was held evenly between its bottom and
    top, and half of the Gaussian share's came back: 1.5 times as much.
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
    it is held aloft, around 700 m. A rise back to 400 m returns what was cut between 300
    and 400 m, about 3e-9 of it. Held evenly between 300 and 800 m, as until December 2026,
    a fifth of it came back, and the air at the ground jumped a hundred million times.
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
    residual layer to the puff, which then marked a Gaussian puff as mixed and multiplied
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

    Before, any return marked the whole puff as mixed through the layer: here its ground
    factor would have gone up 24 times, for a millionth of the residual layer.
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

    The mixed share loses 1 - h_new/h_old of itself, the Gaussian share what lies above the
    new top in its profile: here, not yet spread since its first cut (same sigma_z), the
    profile under the first lid cut off at 400 m. Both join the residual layer.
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
    assert (st.gtop[0], st.gsz[0], st.gref[0]) == (300.0, 100.0, LID)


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
    """The lid tolerance, not the mass floor, is what ignores a sub-micrometre fall.

    A narrow puff centred on the lid has enough mass at the top that even half the
    tolerance, 0.4 micrometres, would move 6e-8 of it, well over the mass floor. A fall of
    twice the tolerance moves its share.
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
    """However close the lid falls to a puff's centre, the air at the ground stays what it was.

    The share above the new top goes to the residual layer, and what stays is the profile
    below it, so the same air is left at the ground. Until December 2026 a lid that fell
    just above the centre left a puff reflected under the new lid instead: at 405 m it
    lost 0.65 of its air at the ground in that step, at 395 m none.
    """
    st = puff(400.0, 50.0)
    before = air(st, 0.0, LID)
    after = air(st, step(st, new_top), new_top)
    assert st.mres[0] == pytest.approx(1 - image_share(new_top, 400.0, 50.0), rel=1e-12)
    assert after == pytest.approx(before, rel=1e-12)


def test_a_puff_released_above_the_lid_is_cut_at_release() -> None:
    """At release, whatever of a puff is above the lid goes to the residual layer.

    Here 98% of a puff at 400 m (sigma_z 50 m) under a 300 m lid. The air at the ground
    is the whole puff's, as in the free air. Until December 2026 such a puff stayed whole
    in the free air, and then a lid rising past its centre doubled that air in one step,
    while a puff cut by a falling lid lost its top for good.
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
    """A lid rising through mass cut off at release brings it down a step's rise at a time.

    The puff is cut at release as above; then the lid rises ``rise`` m a step to 500 m.
    Each step returns what was cut in that rise, so the air at the ground changes by under
    1% of the puff's well-mixed air a step; once it is over 5% of that, it grows at most
    5.7% a step, and half that in steps half as big: there is no jump. Until December 2026
    the puff stayed whole in the free air until the lid passed its centre, and the air at
    the ground then jumped 1.8 times in one step, however small the step.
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


def test_a_wobbling_lid_pumps_nothing_down() -> None:
    """A lid wobbling by 10 m under a residual layer leaves the masses all but as they were.

    The lid falls from 800 m to 400 m, then wobbles between 410 and 400 m twenty times.
    Each fall cuts a band off the mixed share and each rise returns it, from the bins the
    residual mass is held in. Within a 20 m bin the mass is taken as even, so the first
    wobbles move a little of the bin's mass that was above 410 m; then it settles. Until
    December 2026 the residual mass was held evenly through 400-800 m, and each wobble
    brought down 1/40 of it more than it cut.
    """
    st = puff(700.0, 200.0, mixed=True)
    step(st, 400.0)
    held = st.mres[0]
    for _ in range(20):
        step(st, 410.0)
        step(st, 400.0)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-14)
    # at most about half of one bin's share (1/80 of the 0.5 held) moves for good
    assert abs(st.mres[0] - held) < 0.004
    before = state(st)
    step(st, 410.0)
    step(st, 400.0)
    assert st.mres[0] == pytest.approx(before[2], rel=1e-9)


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
