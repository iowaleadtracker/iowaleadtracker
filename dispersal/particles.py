"""Single-particle physics: diameter, slip correction and settling velocity.

Stokes (1851) settling with the Cunningham (1910) slip correction, then the Schiller and
Naumann (1933) drag law beyond the Stokes regime. Stokes' law is as given by EPA (1995),
Vol. II, Eq. 1-84, and the drag law as given by Musser and Carney (2020), Eq. B-4; the
switch between them is inside the range Mailler et al. (2023) give for Stokes' law.

References
----------
Stokes (1851), as given by EPA (1995), Vol. II, Eq. 1-84, p. 1-61; Cunningham (1910);
Schiller and Naumann (1933), as given by Musser and Carney (2020), Eq. B-4, p. 89;
Mailler et al. (2023), pp. 1120-1121 and 1124.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from .constants import MFP_AIR, MU_AIR, RHO_AIR, G

if TYPE_CHECKING:
    from .types import FloatArray


# Cunningham slip correction, Cc = 1 + Kn (A1 + A2 exp(-A3 / Kn)) with Kn = 2 lambda / d.
# Cunningham (1910, p. 360) gives 1 + 1.63 Kn, less if gas molecules leave the particle in
# random directions (p. 361), with his own mean free path; A1-A3 are the later empirical
# fit used, checked, in the ISC3 models and
# CALPUFF (EPA 1995, Vol. II, Eq. 1-85, p. 1-61; Scire et al. 2000, Eq. 2-251, p. 2-121),
# with mean free paths of 0.065 um (ISC3, as in the model) and 0.0653 um (CALPUFF's guide;
# its code uses 0.065 um); see
# constants.py.
CUNNINGHAM_A1 = 1.257


CUNNINGHAM_A2 = 0.4


CUNNINGHAM_A3 = 1.1


# Settling regimes: Stokes (1851) drag below a particle Reynolds number of 0.1 on the
# diameter; above it, the Schiller and Naumann (1933) drag law,
# Cd = 24/Re (1 + 0.15 Re^0.687), up to Re = 1000, then Newton's constant Cd = 0.44, both
# as given by Musser and Carney (2020, DOE/NETL-2020/2100, Eq. B-4, p. 89).
# Mailler et al. (2023, p. 1121) give Stokes' law as holding for Re < 0.1 with Re on the
# radius (their Eq. 3, p. 1120), which is Re < 0.2 on the diameter, so this switches at half
# their limit: 17 um at 9,500 kg/m3, 27 um at 2,650 kg/m3. The maps' particles (0.3-10 um)
# stay below it; the coarse sizes (30 and 100 um at 2,650 kg/m3) are above it.
# At the switch the settling speed drops by 3.5-3.8% (densities of 1,000-9,500 kg/m3;
# tests/test_particles.py): about 3% from the drag law, and under 1% because the drag-law
# branch leaves out the slip correction, which is under 1.01 there. Mailler et al. (2023,
# p. 1124) find that applying the slip correction above their Re = 0.1 or not makes little
# difference, as it is 1 to 1.02 there.
STOKES_RE_MAX = 0.1


SCHILLER_NAUMANN_A = 0.15


SCHILLER_NAUMANN_B = 0.687


NEWTON_RE_MIN = 1000.0


NEWTON_DRAG = 0.44


def cunningham_slip(d_p: float) -> float:
    """Cunningham slip correction factor for a particle of diameter ``d_p`` (m).

    ``Cc = 1 + Kn (1.257 + 0.4 exp(-1.1 / Kn))`` with Knudsen number ``Kn = 2 lambda / d_p``.

    Cunningham (1910, p. 360) derived the factor as ``1 + 1.63 l / a`` for a sphere of
    radius ``a`` (``l / a`` is ``Kn``), with ``l`` the mean free path as he defines it from
    the viscosity, and 1/2 to 2/3 of the correction if molecules leave the surface in
    random directions (p. 361). The coefficients here are not his but the later empirical
    fit.

    References
    ----------
    Cunningham (1910), pp. 360-361 (checked against the original); coefficients as in
    EPA (1995), Vol. II, Eq. 1-85, and Scire et al. (2000), Eq. 2-251 (both checked).
    """
    kn = 2.0 * MFP_AIR / d_p
    return 1.0 + kn * (CUNNINGHAM_A1 + CUNNINGHAM_A2 * math.exp(-CUNNINGHAM_A3 / kn))


def _cunningham_slip_array(d_p: FloatArray) -> FloatArray:
    """Array form of :func:`cunningham_slip` (numpy's exp, kept separate on purpose).

    numpy's and the C library's ``exp`` can differ in the last bit, so the scalar and
    array forms are not interchangeable if results must reproduce exactly.
    """
    kn = 2.0 * MFP_AIR / d_p
    out: FloatArray = 1.0 + kn * (CUNNINGHAM_A1 + CUNNINGHAM_A2 * np.exp(-CUNNINGHAM_A3 / kn))
    return out


def _drag_coefficient(re_: float) -> float:
    """Sphere drag: Schiller and Naumann (1933) below Re = 1000, Newton's 0.44 above.

    References
    ----------
    Schiller and Naumann (1933), as given by Musser and Carney (2020), Eq. B-4, p. 89.
    """
    if re_ < NEWTON_RE_MIN:
        drag: float = 24.0 / re_ * (1 + SCHILLER_NAUMANN_A * re_**SCHILLER_NAUMANN_B)
        return drag
    return NEWTON_DRAG


def particle_properties(mass_kg: float, density: float) -> tuple[float, float, float]:
    """Equivalent-sphere diameter and terminal settling velocity of one particle.

    Stokes (1851) settling with the Cunningham (1910) slip correction,
    ``v = rho g d^2 Cc / (18 mu)``. Beyond the Stokes regime (Re > 0.1 on the
    diameter, inside the Re < 0.1 on the radius that Mailler et al. (2023) give for it)
    the velocity is found by iterating the force balance with the Schiller and Naumann
    (1933) drag law, without the slip correction; the speed drops by 3.5-3.8% at the
    switch.

    Parameters
    ----------
    mass_kg
        Mass of one particle, kg.
    density
        Particle density, kg/m3.

    Returns
    -------
    tuple
        Diameter (m), settling velocity (m/s) and particle Reynolds number.

    References
    ----------
    Stokes (1851), as given by EPA (1995), Eq. 1-84; Cunningham (1910); Schiller and
    Naumann (1933), as given by Musser and Carney (2020), Eq. B-4; EPA (1995), Vol. II,
    Eqs. 1-84 and 1-85; Mailler et al. (2023), pp. 1120-1121 and 1124.
    """
    d = (6.0 * mass_kg / (math.pi * density)) ** (1.0 / 3.0)
    cc = cunningham_slip(d)
    v = density * G * d * d * cc / (18.0 * MU_AIR)
    re_ = RHO_AIR * v * d / MU_AIR
    if re_ > STOKES_RE_MAX:
        for _ in range(200):
            re_ = max(RHO_AIR * v * d / MU_AIR, 1e-9)
            cd = _drag_coefficient(re_)
            v_new = math.sqrt(4.0 * G * d * (density - RHO_AIR) / (3.0 * cd * RHO_AIR))
            if abs(v_new - v) < 1e-9:
                break
            v = 0.5 * (v + v_new)
    return d, v, RHO_AIR * v * d / MU_AIR
