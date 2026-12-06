"""The residual-layer step on one puff (``dispersal.model._residual_layer_step``).

When the mixing height falls, the share of a puff above the new top is cut off from the
ground until the layer grows back into it (Stull 1988). The step works on the change in
the lid between steps, and the lid is interpolated, so a steady lid can still come out a
rounding error lower than last step's. That must move nothing: mass that goes to the
residual layer and later mixes back down marks the whole puff as mixed through the layer,
which changes its ground factor from the Gaussian profile to 1/depth.
"""

import math

import numpy as np
import pytest

from dispersal.model import LID_FALL_RTOL, RESIDUAL_MIN_SHARE, PuffState, _residual_layer_step

LID = 800.0  # last step's mixing height, m
GZ = 1.0e-3  # stand-in for the Gaussian ground factor the step is handed, 1/m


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
    )


def step(st: PuffState, blh: float) -> float:
    """One step under mixing height ``blh`` (the puff is below it); return the ground factor."""
    h = np.array([blh])
    return float(_residual_layer_step(st, np.array([0]), h, h, np.array([GZ]))[0])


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
        g = step(st, blh)
        assert st.mres[0] == 0.0
        assert st.m[0] == 1.0
        assert math.isnan(st.dmix[0]) != mixed
        assert g == (1.0 / blh if mixed else GZ)


@pytest.mark.parametrize("profile", ["gaussian", "mixed"])
def test_a_real_fall_cuts_off_the_share_above_the_new_top(profile: str) -> None:
    """The share above the new top goes to the residual layer and comes back as it grows."""
    mixed = profile == "mixed"
    st = puff(700.0, 200.0, mixed=mixed)
    step(st, 400.0)
    above = 0.5 if mixed else 1 - share_below(400.0, 700.0, 200.0) / share_below(LID, 700.0, 200.0)
    assert st.mres[0] == pytest.approx(above, abs=1e-6)  # the model's erf is good to 1.5e-7
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)
    assert (st.rbot[0], st.rtop[0]) == (400.0, LID)
    held = st.mres[0]
    # the layer grows halfway back into the residual layer: half of it mixes back down,
    # and the puff counts as mixed through the layer from then on
    assert step(st, 600.0) == 1.0 / 600.0
    assert st.mres[0] == pytest.approx(held / 2, rel=1e-12)
    assert st.m[0] + st.mres[0] == pytest.approx(1.0, rel=1e-15)


def test_a_small_real_fall_still_counts() -> None:
    """A fall of 0.8 mm is far above the tolerance (0.8 µm at 800 m) and moves its share."""
    assert LID_FALL_RTOL * LID < 1e-6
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
        assert step(st, blh) == GZ
        assert st.mres[0] == 0.0
        assert st.m[0] == 1.0
        assert math.isnan(st.dmix[0])
