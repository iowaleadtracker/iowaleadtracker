"""The release: explosion source term, material and size presets, release cases.

The cloud top follows Church (1969), as used in LLNL HotSpot. The starting cloud is
HotSpot's. The model converts energy to TNT equivalent at 4.184 MJ/kg.

References
----------
Church (1969); Homann and Aluzzi (2014), HotSpot 3.0 user's guide.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .constants import KG_PER_LB, TNT_MJ_PER_KG

if TYPE_CHECKING:
    from .types import Json


# Church (1969) stabilized cloud-top height of a chemical detonation, as used in LLNL
# HotSpot (Homann and Aluzzi 2014): H_top [m] = 76 * W^(1/4), W in pounds of TNT (checked
# against both). Church recommends K = 76 and P = 1/4 (p. 14), fitted to 22 shots of 118 to
# 2,800 lb. The two 500-ton shots fall within 10% of it. Church expects heights within about
# 20%. HotSpot gives the same formula (pp. 7-27 to 7-28).
CHURCH_COEFF_M = 76.0


CHURCH_EXPONENT = 0.25


# HotSpot's starting cloud for a chemical explosion (Homann and Aluzzi 2014, pp. 7-27 to
# 7-28, checked): the material at five heights, as fractions of the cloud top, with these
# shares of it. Each part starts with a vertical sigma of 0.2 x the cloud top. Its horizontal
# sigma is half the cloud radius, which HotSpot takes as 0.2 x the cloud top. The guide says
# that the shares are based on experiments with "100+ pounds" of high explosive (p. 3-5),
# the Green Field tests (Sharon et al. 2010, as cited by HotSpot). HotSpot also lowers the
# cloud in its first 2 minutes, while it rises (p. 7-28). The model starts it at its full
# height.
HOTSPOT_CLOUD_HEIGHTS = (0.0, 0.2, 0.4, 0.6, 0.8)


HOTSPOT_CLOUD_SHARES = (0.04, 0.16, 0.25, 0.35, 0.20)


HOTSPOT_SIGMA_Z_FRAC = 0.2


HOTSPOT_SIGMA_Y_FRAC = 0.1  # half the cloud radius of 0.2 x the cloud top


# Particle-size choices, by DIAMETER (um) and mass fraction. All three are assumptions. No
# value here comes from a measurement of a particular event. Run more than one preset and
# compare the results.
SIZE_PRESETS: dict[str, tuple[str, list[tuple[float, float]], float | None]] = {
    "fume": (
        "condensed metal fume, mostly respirable (assumed)",
        [(0.3, 0.3), (1.0, 0.4), (3.0, 0.2), (10.0, 0.1)],
        None,
    ),
    "mixed": (
        "even split across 1-30 um (assumed)",
        [(1.0, 0.25), (3.0, 0.25), (10.0, 0.25), (30.0, 0.25)],
        None,
    ),
    "soil-bound": (
        "carried on entrained soil dust, 10-100 um at 2650 kg/m3 (assumed)",
        [(10.0, 1 / 3), (30.0, 1 / 3), (100.0, 1 / 3)],
        2650.0,
    ),
}


# Coarse remainder for the respirable/coarse split: carried on soil and debris (assumed).
COARSE_BINS = [(30.0, 0.5), (100.0, 0.5)]


COARSE_DENSITY = 2650.0


# Documented reference cases for how much of the tracked substance is respirable.
RELEASE_CASES = {
    "upper-bound": "all of it lofted with the chosen size mix (bounding; no data behind it)",
    "tnt-equivalent": (
        "respirable mass equal to the TNT-equivalent mass of the charge, the "
        "bounding rule in DOE-HDBK-3010 for detonations in or next to solid "
        "metal; the rest coarse"
    ),
    "20-percent": (
        "20% respirable, the general upper-bound precedent quoted in DOE-HDBK-3010; the rest coarse"
    ),
    # All-fine cases: only this share of the tracked substance gets airborne, all of it in
    # respirable 'fume' sizes. The rest stays at the site. These cases come from the EPA
    # AP-42 Ch. 15 blasting-cap tests (EO 07, 2008). In those tests, 96-98% of the airborne
    # dust from the plain caps (M6, M7, M11) was PM-10, and lead was 27-51% of it.
    # See scenarios/iowa-aap-lead-azide/README.md.
    "ap42-floor": (
        "7% of the lead airborne, all respirable: the lowest share consistent with "
        "EPA AP-42 Ch. 15 blasting-cap tests (low case)"
    ),
    "army-26": (
        "26% of the lead airborne, all respirable: the emission factor of 0.26 in the Army's "
        "Nov. 24, 2026 'Mitigated 0.26' plume maps, for blasts in bunkers with added "
        "countermeasures (middle case)"
    ),
    "tnt-fine": (
        "airborne respirable mass equal to the TNT-equivalent mass, the DOE-HDBK-3010 "
        "bounding rule for detonations, all respirable (high case)"
    ),
    "permit-100": (
        "all of the lead airborne, all respirable: the emission factor of 1.00 that "
        "EPA's Nov. 13, 2026 emergency permit requires for the Army's plume modeling"
    ),
}


FINE_CASES: dict[str, float | None] = {
    "ap42-floor": 0.07,
    "army-26": 0.26,
    "tnt-fine": None,  # None = TNT-equivalent
    "permit-100": 1.00,
}


TNT_EQUIVALENT_CASE = "tnt-equivalent"


TWENTY_PERCENT_CASE = "20-percent"


# Material presets: what is tracked, how much of the material it is, and its benchmarks.
MATERIALS: dict[str, dict[str, Any]] = {
    "lead-azide": {
        "tracked_name": "lead",
        "tracked_fraction": 207.2 / 291.24,  # Pb in Pb(N3)2, standard atomic weights
        # MJ/kg: explosion heat 391 kcal/kg = 1638 kJ/kg (Meyer et al. 2007, p. 195)
        "specific_energy": 1.64,
        "density": 9500.0,  # lead oxide; lead metal is 11340
        "size_preset": "mixed",
        "units": "ugft2",
        "loc": "0.15ug,1.5ug,32ug",
        "loc_labels": (
            "Lead NAAQS (a 3-month average)|10 x NAAQS (the pre-2008 standard)|"
            "DOE PAC-1 for lead, 60 min (DOE PAC/TEEL database, Dec 2025)"
        ),
        "dep_loc": "5ug/ft2,40ug/ft2,100ug/ft2",
        "dep_loc_labels": (
            "EPA dust-lead action level, floors; permit line to stay indoors|"
            "EPA dust-lead action level, window sills|EPA dust-lead action level, "
            "window troughs; permit line to also wet-clean surfaces"
        ),
        # EPA's cleanup levels (40 CFR 745.227, from Jan 12, 2026) are for lead on surfaces,
        # so threat zones default to deposition for lead.
        "zone_metric": "dep",
    },
}


# Confinement: (default multiplier on the open-air Church cloud height, description).
CONFINEMENT = {
    "open": (1.0, "open-air surface burst"),
    "earth-covered": (
        0.5,
        (
            "earth-covered or bermed charge; cloud top taken as half the "
            "open-air Church height (a screening assumption, not validated)"
        ),
    ),
}


def explosion_source(
    mass_kg: float,
    specific_mj_per_kg: float,
    church_factor: float = 1.0,
    shots: int = 1,
    confinement: str = "open",
) -> Json:
    """Return the energy, TNT equivalent and stabilized cloud-top height of a detonation.

    The cloud top follows Church (1969), as used by LLNL HotSpot for chemical explosives:
    ``H_top [m] = 76 * W**0.25``. Here ``W`` is the TNT equivalent in pounds, on an energy
    basis (1 kg TNT = 4.184 MJ). Church also converts by energy, with the ratio of the heats
    of explosion (pp. 13-14). But he takes TNT's heat as 1080 cal/g (4.52 MJ/kg). On that
    basis, ``W`` is 7.4% smaller and the cloud top is 1.9% lower.

    With several simultaneous shots at one place, the material is the total of all shots.
    But the cloud height comes from ONE shot's charge, because each charge lofts its own
    cloud.

    Parameters
    ----------
    mass_kg
        Mass of material that detonates, kg (all shots together).
    specific_mj_per_kg
        Energy released per kg of material, MJ/kg.
    church_factor
        Multiplier on the open-air Church height (for example 0.5 for an earth-covered charge).
    shots
        Number of equal charges fired together.
    confinement
        Key of :data:`CONFINEMENT`, recorded with its description.

    Returns
    -------
    dict
        ``mass``, ``specificEnergy``, ``energyJ``, ``tntKg``, ``cloudTop`` (m), ``shots``,
        ``churchFactor``, ``confinement`` and ``confinementNote``.

    References
    ----------
    Church (1969), Conclusion, p. 14, and pp. 13-14 (checked against the original);
    Homann and Aluzzi (2014), HotSpot 3.0 user's guide, pp. 7-27 to 7-28 (checked).
    """
    energy_j = mass_kg * specific_mj_per_kg * 1e6
    tnt_kg = energy_j / (TNT_MJ_PER_KG * 1e6)
    shots = max(1, int(shots))
    h_top = church_factor * CHURCH_COEFF_M * (tnt_kg / shots / KG_PER_LB) ** CHURCH_EXPONENT
    return {
        "mass": mass_kg,
        "specificEnergy": specific_mj_per_kg,
        "energyJ": energy_j,
        "tntKg": tnt_kg,
        "cloudTop": h_top,
        "shots": shots,
        "churchFactor": church_factor,
        "confinement": confinement,
        "confinementNote": CONFINEMENT[confinement][1],
    }
