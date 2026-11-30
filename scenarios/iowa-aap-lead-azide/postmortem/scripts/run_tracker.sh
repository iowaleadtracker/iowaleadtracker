#!/usr/bin/env bash
# Rerun the tracker on HRRR's analyzed hours, and the sensitivity variants.
#
#   scripts/run_tracker.sh OUT_DIR            (from the repository root)
#
# Uses the weather saved in data/met_hrrr_asof_20261126_0051Z.json: Open-Meteo's HRRR
# as served at 6:51 p.m. CST on Nov. 25, after all eight modeled hours (9 a.m. to 5 p.m.)
# had passed. No network is used. Settings are
# the site's (make_map_picker.py MODEL_ARGS), with HRRR only and no deposition spread.
set -euo pipefail
OUT=${1:?output folder}
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"
run() {
  local name=$1; shift
  PUFF_MET_CACHE_ONLY=1 python3 puff_dispersal.py --lat 40.825518 --lon -91.266502 \
    --time 2026-11-25T09:00-06:00 --material lead-azide --explosive-mass 9700lb \
    --specific-energy 1.64 --shots 2 --confinement earth-covered --land-use crops \
    --spread turbulence --hours 8 --dt 60 --grid 360 --scale-min 0.15ug --decades 4 \
    --weather-model ncep_hrrr_conus --as-of 2026-11-26T00:51:31+00:00 \
    --met-cache "$HERE/../data/met_hrrr_asof_20261126_0051Z.json" "$@" -o "$OUT/$name.html" 2>&1 |
    grep -E "Error|Traceback" || true
}
run an_low --release-case ap42-floor
run an_mid --release-case army-26
run an_permit --release-case permit-100
# Sensitivity, 26% airborne: sizes, deposition and cloud height
run an_mid_mixed --airborne-fraction 0.26 --size-preset mixed
run an_mid_soil --airborne-fraction 0.26 --size-preset soil-bound
run an_mid_half --airborne-fraction 0.26 --respirable-fraction 0.5
run an_mid_vd1 --release-case army-26 --vd-extra 0.01
run an_mid_emerson --release-case army-26 --deposition emerson
run an_mid_low_cloud --release-case army-26 --church-factor 0.3
# The lowest case with the cloud top at 61.0 m (200 ft) in place of 250.9 m: the default
# factor for an earth-covered charge is 0.5, and 0.5 x 61.0 / 250.9 = 0.12155 (low_top.py)
run an_low_top61 --release-case ap42-floor --church-factor 0.12155
# ... and at 115.0 m, near what news video shows half a minute after the blast:
# 0.5 x 115.0 / 250.9 = 0.22917 (top115.py)
run an_low_top115 --release-case ap42-floor --church-factor 0.22917
# The blast ten minutes later than 9:00 (sensitivity.py); a later --time wins. Ten minutes
# earlier can't be run here: it ends before midnight UTC, so the tracker asks for one day of
# weather, and this file holds only the two-day request the 9:00 run made.
run an_low_t0910 --release-case ap42-floor --time 2026-11-25T09:10-06:00
