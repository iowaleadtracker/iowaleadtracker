"""Particle settling: Stokes' law with the Cunningham slip correction and inertial drag.

The reference values are hand calculations that do not use the model:

- the slip correction from the ISC3 models' formula (EPA 1995, Vol. II, Eq. 1-85, with
  its mean free path of 0.065 um);
- the settling speed of unit-density spheres from Stokes' law,
  ``v = rho g d^2 Cc / (18 mu)``, with the model's g = 9.81 m/s2 and mu = 1.81e-5 Pa s.

ISC3's Eq. 1-84 has ``rho - rho_air`` where this has ``rho``, 0.12% less here. The
model's Stokes regime uses ``rho``.

References
----------
EPA (1995), Vol. II, Eqs. 1-84 and 1-85, p. 1-61; Stokes (1851), as given by EPA (1995).
"""

import math

import pytest

from dispersal.constants import MU_AIR, RHO_AIR, G
from dispersal.particles import (
    NEWTON_DRAG,
    NEWTON_RE_MIN,
    STOKES_RE_MAX,
    _drag_coefficient,
    cunningham_slip,
    particle_properties,
)


def sphere_mass(d_m: float, rho: float = 1000.0) -> float:
    return rho * math.pi * d_m**3 / 6.0


@pytest.mark.parametrize(
    ("d_um", "expected"),
    [(0.1, 2.85721), (1.0, 1.16342), (10.0, 1.01634)],
)
def test_cunningham_slip_correction(d_um: float, expected: float) -> None:
    assert cunningham_slip(d_um * 1e-6) == pytest.approx(expected, rel=1e-5)


def test_slip_correction_vanishes_for_large_particles() -> None:
    assert cunningham_slip(100e-6) == pytest.approx(1.0, abs=2e-3)


@pytest.mark.parametrize(
    ("d_um", "expected_cm_s"),
    [(1.0, 3.5031e-3), (10.0, 0.30603)],
)
def test_settling_velocity_unit_density(d_um: float, expected_cm_s: float) -> None:
    d, v, _ = particle_properties(sphere_mass(d_um * 1e-6), 1000.0)
    assert d == pytest.approx(d_um * 1e-6, rel=1e-12)
    assert v * 100 == pytest.approx(expected_cm_s, rel=1e-4)


def test_stokes_law_in_its_regime() -> None:
    """Below Re = 0.1 the velocity is exactly rho g d^2 Cc / (18 mu)."""
    d = 3e-6
    _, v, re_ = particle_properties(sphere_mass(d, 2650.0), 2650.0)
    assert re_ < STOKES_RE_MAX
    stokes = 2650.0 * G * d**2 * cunningham_slip(d) / (18 * MU_AIR)
    assert v == pytest.approx(stokes, rel=1e-12)


def test_large_particles_fall_slower_than_stokes_predicts() -> None:
    """Inertial (Schiller-Naumann) drag slows particles beyond the Stokes regime."""
    d = 100e-6
    _, v, re_ = particle_properties(sphere_mass(d), 1000.0)
    stokes = 1000.0 * G * d**2 / (18 * MU_AIR)
    assert re_ > STOKES_RE_MAX
    assert 0.6 * stokes < v < stokes
    # the force balance holds at the solution: weight = drag
    cd = _drag_coefficient(re_)
    weight = (1000.0 - RHO_AIR) * G * math.pi * d**3 / 6
    drag = 0.5 * RHO_AIR * v**2 * cd * math.pi * d**2 / 4
    assert drag == pytest.approx(weight, rel=1e-6)


@pytest.mark.parametrize("rho", [1000.0, 2650.0, 9500.0])
def test_step_at_the_stokes_cut_off(rho: float) -> None:
    """At Re = 0.1 the speed drops 3.5-3.8%, as particles.py and MODEL.md say."""
    lo, hi = 1e-6, 1e-3  # diameter (m) at which the Stokes speed has Re = 0.1
    for _ in range(100):
        mid = math.sqrt(lo * hi)
        v = rho * G * mid**2 * cunningham_slip(mid) / (18 * MU_AIR)
        lo, hi = (mid, hi) if RHO_AIR * v * mid / MU_AIR < STOKES_RE_MAX else (lo, mid)
    below = particle_properties(sphere_mass(lo * (1 - 1e-6), rho), rho)
    above = particle_properties(sphere_mass(lo * (1 + 1e-6), rho), rho)
    assert below[2] < STOKES_RE_MAX  # Stokes just below; the drag law just above
    step = above[1] / below[1] - 1
    assert -0.0385 < step < -0.0345


def test_drag_law_continuity() -> None:
    """Schiller-Naumann meets Newton's constant drag near Re = 1000 within 5%."""
    below = _drag_coefficient(NEWTON_RE_MIN * 0.999)
    assert below == pytest.approx(NEWTON_DRAG, rel=0.05)


def test_settling_increases_with_size() -> None:
    velocities = [
        particle_properties(sphere_mass(d * 1e-6), 1000.0)[1]
        for d in (0.03, 0.1, 0.3, 1, 3, 10, 30, 100, 300)
    ]
    assert velocities == sorted(velocities)


def test_lead_oxide_settles_faster_than_unit_density() -> None:
    d = 1e-6
    v_unit = particle_properties(sphere_mass(d), 1000.0)[1]
    v_pbo = particle_properties(sphere_mass(d, 9500.0), 9500.0)[1]
    assert v_pbo / v_unit == pytest.approx(9.5, rel=1e-9)  # Stokes: v proportional to rho
