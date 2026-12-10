"""Explosion source term: TNT equivalence, the Church cloud-top height, the starting cloud.

HotSpot's user's guide (Homann and Aluzzi 2014) uses ``H_top = 76 W^(1/4)`` (m, W in
pounds of TNT) for the cloud top. The script validate_explosion.py checks its worked
examples, and the model uses its starting cloud (pp. 7-27 to 7-28).

References
----------
Church (1969), cloud rise from high-explosives detonations; Homann and Aluzzi
(2014), HotSpot 3.0 user's guide.
"""

import argparse

import numpy as np
import pytest

import puff_dispersal as puff
import validate_explosion
from dispersal.constants import TNT_MJ_PER_KG
from dispersal.model import build_puffs
from dispersal.source_term import explosion_source

LB = 0.45359237


def test_tnt_energy_equivalence() -> None:
    """1 kg of TNT is defined as 4.184 MJ."""
    src = explosion_source(1.0, 4.184)
    assert src["energyJ"] == pytest.approx(4.184e6)
    assert src["tntKg"] == pytest.approx(1.0)


@pytest.mark.parametrize(("tnt_lb", "published_m"), [(113, 248), (40, 191)])
def test_church_height_matches_hotspot_examples(tnt_lb: float, published_m: float) -> None:
    """HotSpot's worked examples, which report whole meters."""
    src = explosion_source(tnt_lb * LB, TNT_MJ_PER_KG)
    assert src["cloudTop"] == pytest.approx(published_m, abs=validate_explosion.HOTSPOT_TOL_M)


def test_church_formula() -> None:
    src = explosion_source(1000.0, TNT_MJ_PER_KG)
    assert src["cloudTop"] == pytest.approx(76.0 * (1000.0 / LB) ** 0.25, rel=1e-12)


def test_height_grows_as_fourth_root_of_energy() -> None:
    lo = explosion_source(5000, 1.4)["cloudTop"]
    hi = explosion_source(5000, 1.64)["cloudTop"]
    assert hi / lo == pytest.approx((1.64 / 1.4) ** 0.25, rel=1e-12)


def test_shots_share_the_material_but_each_lofts_its_own_cloud() -> None:
    one = explosion_source(4400, 1.64)
    two = explosion_source(4400, 1.64, shots=2)
    assert two["tntKg"] == pytest.approx(one["tntKg"])  # total energy unchanged
    assert two["cloudTop"] == pytest.approx(one["cloudTop"] / 2**0.25)


def test_earth_covered_halves_the_cloud() -> None:
    a = puff.parse_args(
        ["--lat", "40", "--lon", "-91", "--explosive-mass", "1t", "--confinement", "earth-covered"]
    )
    open_air = explosion_source(1000, a.specific_energy)["cloudTop"]
    assert a.explosion["cloudTop"] == pytest.approx(0.5 * open_air)


def test_iowa_cloud_top() -> None:
    """The site's case: 9,700 lb at 1.64 MJ/kg, two shots, earth-covered."""
    src = explosion_source(9700 * LB, 1.64, church_factor=0.5, shots=2)
    tnt_lb_per_shot = 9700 * 1.64 / TNT_MJ_PER_KG / 2
    assert src["cloudTop"] == pytest.approx(0.5 * 76.0 * tnt_lb_per_shot**0.25, rel=1e-12)


def test_validation_script_source_checks_pass() -> None:
    assert validate_explosion.check_source()


def test_the_cloud_starts_as_hotspot_starts_it() -> None:
    """HotSpot's starting cloud, as in its figure on p. 7-27.

    4, 16, 25, 35 and 20% of the material start at the ground and at 0.2, 0.4, 0.6 and
    0.8 x the cloud top. Its sigma-z is 0.2 x the top, and its sigma-y is half the cloud
    radius of 0.2 x the top. The model splits each layer's mass across the size bins.
    """
    a = argparse.Namespace(
        dt=60.0, explosion={"cloudTop": 250.0}, source_sigma=5.0, cloud_radius_frac=0.1
    )
    a.release_mass = 8.0
    bins = [(1e-15, 0.25, 1e-4), (1e-12, 0.75, 1e-2)]
    p = build_puffs(a, bins)
    assert p["z"][:5] == pytest.approx([0.0, 50.0, 100.0, 150.0, 200.0])
    assert p["m0"][:5] / (8.0 * 0.25) == pytest.approx([0.04, 0.16, 0.25, 0.35, 0.20])
    assert p["m0"][5:] / (8.0 * 0.75) == pytest.approx([0.04, 0.16, 0.25, 0.35, 0.20])
    assert p["m0"].sum() == pytest.approx(8.0)
    assert np.all(p["sz"] == 50.0)
    assert np.all(p["sy"] == 25.0)
    assert np.all(p["t"] == 0.0)


def test_the_default_starting_width_is_hotspots() -> None:
    """``--sigma-y-frac`` defaults to 0.1 x the cloud top, half HotSpot's cloud radius."""
    a = puff.parse_args(["--lat", "40", "--lon", "-91", "--explosive-mass", "5t"])
    assert a.cloud_radius_frac == pytest.approx(0.1)
    # the old name sets the same option
    for name in ("--sigma-y-frac", "--cloud-radius-frac"):
        a = puff.parse_args(["--lat", "40", "--lon", "-91", "--explosive-mass", "5t", name, "0.3"])
        assert a.cloud_radius_frac == pytest.approx(0.3)
