"""Physical constants and unit conversions shared by the model."""

from __future__ import annotations

R_EARTH = 6371000.0  # m, mean Earth radius


G = 9.81  # m/s2


# Air at 20 C and 1013.25 hPa, from the U.S. Standard Atmosphere, 1976 (NOAA, NASA and USAF,
# NOAA-S/T 76-1562), checked against it. Its Eq. 42 (p. 15) gives a density of 1.204 kg/m3.
# Sutherland's law, its Eq. 51 (p. 19), gives a viscosity of 1.813e-5 Pa s. The ISC3 models
# use the same 1.2 kg/m3 and 1.81e-5 Pa s (EPA 1995, Vol. II, Eq. 1-84, p. 1-61).
RHO_AIR = 1.2  # kg/m3


MU_AIR = 1.81e-5  # Pa s, dynamic viscosity of air


# Mean free path of air molecules, defined from the viscosity as 2 mu / (rho c), with c the
# mean molecular speed. This gives 0.0651 um at 20 C. ISC3 (EPA 1995, Vol. II, Eq. 1-85,
# p. 1-61) uses 0.065 um with the slip-correction coefficients in particles.py, so the model
# also uses 0.065 um. CALPUFF's guide (Scire et al. 2000, Eq. 2-251, p. 2-121) gives
# 0.0653 um with the same coefficients. But the code of CALPUFF 5.8.5 (Exponent 2015, VDP1)
# uses 0.065 um. The Standard Atmosphere's kinetic definition (its Eq. 47, p. 17) gives
# 0.0675 um, about 4% more.
MFP_AIR = 0.065e-6  # m


MU_WATER = 1.0e-3  # Pa s, dynamic viscosity of water (for the drop collection efficiency)


RHO_WATER = 1000.0  # kg/m3


K_BOLTZ = 1.380649e-23  # J/K


VON_KARMAN = 0.4


T_REF = 288.15  # K, temperature used for particle diffusivity


CLASSES = "ABCDEF"


TNT_MJ_PER_KG = 4.184  # energy-equivalence definition of TNT


KG_PER_LB = 0.45359237


M2_PER_FT2 = 0.09290304
