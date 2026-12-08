"""The residual-layer step on one puff (``dispersal.model._residual_layer_step``).

When the mixing height falls, the share of a puff above the new top is cut off from the
ground until the layer grows back into it (Stull 2017). Mass that mixes back down is mixed
through the layer it rejoins (ground factor 1/depth), and the rest of the puff keeps its
Gaussian profile until the puff fills the layer. The step works on the change in the lid
between steps, and the lid is interpolated, so a steady lid can still come out a rounding
error lower or higher than last step's. That must move nothing.

References
----------
Stull (2017), Practical Meteorology, sec. 18.3, the residual layer.
"""

import math

import numpy as np
import pytest

from dispersal.model import (
    LID_RTOL,
    RESIDUAL_MIN_SHARE,
    PuffState,
    _lid_over,
    _residual_layer_step,
)

LID = 800.0  # last step's mixing height, m
# Stand-in for the Gaussian share's ground factor, 1/m, to weigh the two shares in ground():
# the step works out only the mixed share's.
GZ = 1.0e-3


def puff(z: float, sz: float, *, mixed: bool = False) -> PuffState:
    """One released 1 kg puff under the lid; ``mixed``: already mixed from 0 to the lid."""
    one = np.ones(1)
    return PuffState(
        x=0 * one,
        y=0 * one,
        z=z * one,
        sy=100 * one,
        sz=sz * one,
        m=one.copy(),
        released=np.ones(1, bool),
        dmix=np.full(1, LID if mixed else np.nan),
        plid=np.full(1, LID),
        mres=np.zeros(1),
        rbot=np.full(1, np.inf),
        rtop=np.zeros(1),
        mmix=one.copy() if mixed else np.zeros(1),
    )


def step(st: PuffState, blh: float) -> float:
    """One step under mixing height ``blh``, which is also the puff's lid.

    That is the lid :func:`_lid_over` gives a puff that was under the lid the step before,
    whether its centre is below the new top or above it.

    Returns the ground factor of the puff's mixed share (0 if it has none).
    """
    h = np.array([blh])
    return float(_residual_layer_step(st, np.array([0]), h, h)[0])


def ground(st: PuffState, gzx: float) -> float:
    """Return the whole puff's ground factor: each share's, weighted by its mass."""
    m, mx = st.m[0], st.mmix[0]
    return float(((m - mx) * GZ + mx * gzx) / m)


def share_below(h: float, z: float, sz: float) -> float:
    """Exact share of a ground-reflected Gaussian between 0 and h."""
    s2 = math.sqrt(2) * sz
    return 0.5 * (math.erf((h - z) / s2) + math.erf((h + z) / s2))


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
        assert math.isnan(st.dmix[0]) != mixed
        assert gzx == (1.0 / blh if mixed else 0.0)


@pytest.mark.parametrize("profile", ["gaussian", "mixed"])
def test_a_real_fall_cuts_off_the_share_above_the_new_top(profile: str) -> None:
    """The share above the new top goes to the residual layer and comes back as it grows."""
    mixed = profile == "mixed"
    st = puff(700.0, 200.0, mixed=mixed)
    step(st, 400.0)
    above = 0.5 if mixed else 1 - share_below(400.0, 700.0, 200.0) / share_below(LID, 700.0, 200.0)
    assert st.mres[0] == pytest.approx(above, rel=1e-12)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)
    assert st.mmix[0] == (st.m[0] if mixed else 0.0)
    assert (st.rbot[0], st.rtop[0]) == (400.0, LID)
    held = st.mres[0]
    # the layer grows halfway back into the residual layer: half of it mixes back down,
    # mixed through the layer, and the rest of the puff keeps its profile
    assert step(st, 600.0) == 1.0 / 600.0
    assert st.mres[0] == pytest.approx(held / 2, rel=1e-12)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)
    if mixed:
        assert st.mmix[0] == st.m[0]
    else:
        assert st.mmix[0] == pytest.approx(held / 2, rel=1e-12)
        assert st.m[0] - st.mmix[0] == pytest.approx(1 - held, rel=1e-12)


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
    before = (st.m[0], st.mres[0], st.rbot[0], st.rtop[0], st.mmix[0])
    gzx = step(st, 400.0 * (1 + noise))
    assert (st.m[0], st.mres[0], st.rbot[0], st.rtop[0], st.mmix[0]) == before
    assert math.isnan(st.dmix[0]) != mixed
    assert gzx == (1.0 / (400.0 * (1 + noise)) if mixed else 0.0)


def test_a_small_return_mixes_only_what_returns() -> None:
    """A real but tiny return changes the puff's ground factor in proportion to its mass.

    Before, any return marked the whole puff as mixed through the layer: here its ground
    factor would have gone from GZ to 1/400 m, 2.5 times as much, for a millionth of the
    residual layer.
    """
    st = puff(300.0, 100.0)
    step(st, 400.0)
    held, kept = st.mres[0], st.m[0]
    gzx = step(st, 400.0 * (1 + 1e-6))
    back = held * 400e-6 / (LID - 400.0)
    assert st.mmix[0] == pytest.approx(back, rel=1e-9)
    assert st.m[0] - st.mmix[0] == pytest.approx(kept, rel=1e-15)
    assert gzx == 1.0 / (400.0 * (1 + 1e-6))
    share = st.mmix[0] / st.m[0]
    assert share < 1e-6
    assert ground(st, gzx) == pytest.approx(GZ + share * (gzx - GZ), rel=1e-12)
    assert ground(st, gzx) / GZ - 1 < 2e-6


def test_each_share_is_cut_off_by_its_own_profile() -> None:
    """When the lid falls again, each share loses its own part above the new top.

    The mixed share loses 1 - h_new/h_old of itself, the Gaussian share what lies above the
    new top in its profile, and both join the residual layer.
    """
    st = puff(300.0, 100.0)
    step(st, 400.0)
    step(st, 600.0)
    mx, mg, held = st.mmix[0], st.m[0] - st.mmix[0], st.mres[0]
    assert 0 < mx < st.m[0]
    step(st, 300.0)
    from_mixed = mx * (1 - 300.0 / 600.0)
    from_gaussian = mg * (1 - share_below(300.0, 300.0, 100.0) / share_below(600.0, 300.0, 100.0))
    assert st.mmix[0] == pytest.approx(mx - from_mixed, rel=1e-12)
    assert st.m[0] - st.mmix[0] == pytest.approx(mg - from_gaussian, rel=1e-12)
    assert st.mres[0] == pytest.approx(held + from_mixed + from_gaussian, rel=1e-12)
    assert (st.rbot[0], st.rtop[0]) == (300.0, LID)


def test_a_puff_that_fills_the_layer_is_all_mixed() -> None:
    """Once sigma_z passes 1.6 times the lid, the Gaussian share counts as mixed too."""
    st = puff(300.0, 100.0)
    step(st, 400.0)
    step(st, 600.0)
    assert 0 < st.mmix[0] < st.m[0]
    st.sz[0] = 1.7 * 600.0
    assert step(st, 600.0) == 1.0 / 600.0
    assert st.mmix[0] == st.m[0]


def test_a_fall_under_the_tolerance_moves_nothing_even_at_the_lid() -> None:
    """The lid tolerance, not the mass floor, is what ignores a sub-micrometre fall.

    A narrow puff centred on the lid has enough mass at the top that even half the
    tolerance, 0.4 micrometres, would move 3e-8 of it, well over the mass floor. A fall of
    twice the tolerance moves its share.
    """
    for rel, moves in ((0.5 * LID_RTOL, False), (2 * LID_RTOL, True)):
        new_top = LID * (1 - rel)
        above = 1 - share_below(new_top, LID, 10.0) / share_below(LID, LID, 10.0)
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
    assert 1 - share_below(400.0, 0.0, 60.0) < RESIDUAL_MIN_SHARE
    st = puff(0.0, 60.0)
    for blh in (400.0, LID):
        assert step(st, blh) == 0.0
        assert st.mres[0] == 0.0
        assert st.m[0] == 1.0
        assert st.mmix[0] == 0.0
        assert math.isnan(st.dmix[0])


def test_a_puff_stays_under_a_lid_that_falls_below_its_centre() -> None:
    """Once under the lid, a puff stays under it when the lid falls below its centre.

    Its share above the new top then goes to the residual layer, the same share as the
    profile gives just below the centre. Until December 2026 the puff counted as in the
    free air instead, and none of it moved. A puff that wasn't under the lid the step
    before (``plid`` NaN: released above it, or the residual layer off) is in the free air.
    """
    idx = np.array([0])
    for z in (399.99, 400.01):
        st = puff(z, 100.0)
        lid = _lid_over(st, idx, np.array([400.0]))
        assert lid[0] == 400.0
        _residual_layer_step(st, idx, np.array([400.0]), lid)
        above = 1 - share_below(400.0, z, 100.0) / share_below(LID, z, 100.0)
        assert st.mres[0] == pytest.approx(above, rel=1e-12)
        assert st.mres[0] == pytest.approx(0.5, abs=1e-4)  # half: the centre is at the new top
    st = puff(400.01, 100.0)
    st.plid[0] = np.nan
    assert _lid_over(st, idx, np.array([400.0]))[0] == np.inf
    assert _lid_over(puff(399.99, 100.0), idx, np.array([400.0]))[0] == 400.0
