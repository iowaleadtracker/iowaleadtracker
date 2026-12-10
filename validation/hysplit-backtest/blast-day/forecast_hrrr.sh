#!/usr/bin/env bash
# Build an ARL weather file for the blast from one cycle of NOAA's raw HRRR FORECAST on
# AWS. This is what the model forecast before the blast, for the hours of the blast. See
# README.md, "HRRR forecast".
#
#   ./forecast_hrrr.sh CYCLE_UTC [FIRST_VALID_HOUR_UTC] [LAST_VALID_HOUR_UTC]   default 15 23
#
# For each valid hour, it downloads hrrr.tCCz.wrfprsfFF.grib2 (the forecast on pressure
# levels, FF hours after the cycle). It converts the file with HYSPLIT's api2arl_v4 as
# nowcast_hrrr.sh does, and appends it to $WORK/hrrr_forecast_20261125_tCCz.arl. It needs
# HYSPLIT_DIR (exec/api2arl_v4) and the ecCodes library.
set -euo pipefail
: "${HYSPLIT_DIR:?set HYSPLIT_DIR to the HYSPLIT distribution folder}"
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HERE/work}
DAY=20261125
cc=$(printf %02d "$((10#${1:?cycle hour, UTC}))")
first=${2:-15} last=${3:-23}
SRC=https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.$DAY/conus
OUT=$WORK/hrrr_forecast_${DAY}_t${cc}z.arl
mkdir -p "$WORK/forecast_t${cc}z" && cd "$WORK/forecast_t${cc}z"

for ((h = 10#$first; h <= 10#$last; h++)); do
  hh=$(printf %02d "$h")
  ff=$(printf %02d "$((h - 10#$cc))")
  if [[ -f done_$hh ]]; then echo "${hh}Z already in $OUT"; continue; fi
  curl -sfL --retry 5 -o in.grib2 "$SRC/hrrr.t${cc}z.wrfprsf$ff.grib2"
  if [[ ! -f $OUT ]]; then
    rm -f arldata.cfg  # first hour defines the record layout; later hours reuse it
    "$HYSPLIT_DIR/exec/api2arl_v4" -iin.grib2 -oDATA.ARL -gHRRR -t50 > "api2arl_$hh.log" 2>&1
  else
    "$HYSPLIT_DIR/exec/api2arl_v4" -earldata.cfg -iin.grib2 -oDATA.ARL -gHRRR -t50 > "api2arl_$hh.log" 2>&1
  fi
  grep -q "Finished:.*$h" "api2arl_$hh.log" || { echo "conversion of ${hh}Z failed; see api2arl_$hh.log" >&2; exit 1; }
  cat DATA.ARL >> "$OUT" && rm -f DATA.ARL in.grib2 && touch "done_$hh"
  echo "$(date -u +%H:%MZ) added ${hh}Z (t${cc}z f$ff) to $OUT"
done
