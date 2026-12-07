"""Physical constants and unit conversions shared by the model."""

from __future__ import annotations

R_EARTH = 6371000.0  # m, mean Earth radius


G = 9.81  # m/s2


# Air at 20 C and 1013.25 hPa, from the U.S. Standard Atmosphere, 1976 (NOAA, NASA and USAF,
# NOAA-S/T 76-1562), checked against it: density from its Eq. 42 (p. 15), 1.204 kg/m3;
# viscosity from Sutherland's law, its Eq. 51 (p. 19), 1.813e-5 Pa s; mean free path from
# its Eq. 47 (p. 17), 0.0675 um. The ISC3 models use the same 1.2 kg/m3 and 1.81e-5 Pa s
# (EPA 1995, Vol. II, Eq. 1-84, p. 1-61). The mean free path defined from the viscosity,
# 2 mu / (rho c) with c the mean molecular speed, is 0.065 um, the value ISC3 (Eq. 1-85)
# and CALPUFF (Scire et al. 2000, Eq. 2-251, p. 2-121) use with the same slip-correction
# coefficients as particles.py.
RHO_AIR = 1.2  # kg/m3


MU_AIR = 1.81e-5  # Pa s, dynamic viscosity of air


MFP_AIR = 0.068e-6  # m, mean free path of air molecules


MU_WATER = 1.0e-3  # Pa s, dynamic viscosity of water (for the drop collection efficiency)


RHO_WATER = 1000.0  # kg/m3


K_BOLTZ = 1.380649e-23  # J/K


VON_KARMAN = 0.4


T_REF = 288.15  # K, temperature used for particle diffusivity


CLASSES = "ABCDEF"


TNT_MJ_PER_KG = 4.184  # energy-equivalence definition of TNT


KG_PER_LB = 0.45359237


M2_PER_FT2 = 0.09290304
