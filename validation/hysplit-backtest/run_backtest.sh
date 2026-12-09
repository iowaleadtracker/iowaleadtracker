#!/usr/bin/env bash
# Run HYSPLIT on the four days of TURBULENCE.md's Check 2 and score it as the maps are.
# See README.md in this folder.
#
#   HYSPLIT_DIR=/path/to/hysplit.v5.4.2 validation/hysplit-backtest/run_backtest.sh WORK
#
# Run from the repository root. For each day it runs the published inputs (inputs/*.CONTROL,
# each size settling at its fixed deposition speed) and the same inputs with HYSPLIT
# working out settling from the particles and dry deposition by its resistance scheme
# (tools/hysplit_control.py --deposition resistance; one run a day, as the deposition
# speeds no longer enter). The published runs check the scoring: they should give the
# numbers in tools/four_day_hysplit.py's HYSPLIT table. Writes WORK/hysplit_scores.json.
# Needs HYSPLIT_DIR (the folder holding exec/hycs_std and bdyfiles/), about 14 GB for
# NOAA ARL's four archived HRRR files, and about 10 CPU-minutes a run; JOBS runs at once
# (default 4). Steps whose outputs are already in WORK are skipped.
set -euo pipefail
: "${HYSPLIT_DIR:?set HYSPLIT_DIR to the HYSPLIT distribution folder}"
WORK=$(mkdir -p "${1:?work folder}" && cd "$1" && pwd)
JOBS=${JOBS:-4}
HERE=validation/hysplit-backtest
BUCKET=https://noaa-oar-arl-hysplit-pds.s3.amazonaws.com/hrrr/2026/11
#: each case of tools/four_day_hysplit.py, and its inputs' name
declare -A DATES=([overcast]=2026-11-23-noon [sunny]=2026-11-19-noon [windy]=2026-11-22-noon \
  [evening]=2026-11-19-6pm)

met() {  # met CONTROL: the weather file the inputs name
  sed -n 10p "$1"
}

fetch() {  # fetch FILE: download one archived HRRR file and check its size
  local f=$1 want
  want=$(curl -sfI "$BUCKET/$f" | tr -d '\r' | awk 'tolower($1)=="content-length:"{print $2}')
  if [[ -f $WORK/$f && $(stat -c %s "$WORK/$f") == "$want" ]]; then return; fi
  echo "downloading $f ($want bytes)"
  curl -fL --retry 5 -C - -o "$WORK/$f" "$BUCKET/$f"
  [[ $(stat -c %s "$WORK/$f") == "$want" ]] || { echo "size mismatch for $f" >&2; exit 1; }
}

run() {  # run NAME INPUTS MODE: one HYSPLIT run in WORK/hysplit/NAME
  local r=$WORK/hysplit/$1
  [[ -s $r/cdump ]] && return
  mkdir -p "$r"
  python3 tools/hysplit_control.py --deposition "$3" "$HERE/inputs/$2.CONTROL" --out "$r/CONTROL"
  cp "$HERE/inputs/SETUP.CFG" "$r/"
  for f in ASCDATA.CFG LANDUSE.ASC ROUGLEN.ASC; do ln -sf "$HYSPLIT_DIR/bdyfiles/$f" "$r/$f"; done
  ln -sf "$WORK/$(met "$r/CONTROL")" "$r/"
  (cd "$r" && "$HYSPLIT_DIR/exec/hycs_std" > hycs_std.log 2>&1) && echo "$1 done"
}

# 1. The weather, and this model's maps of the four days (offline; their grid is the one
#    HYSPLIT is scored on)
for date in "${DATES[@]}"; do fetch "$(met "$HERE/inputs/$date-zhang.CONTROL")"; done
[[ -f $WORK/ours/scores.json ]] || python3 tools/four_day_hysplit.py "$WORK/ours" > /dev/null

# 2. HYSPLIT: the published inputs, then computed settling with the resistance scheme
for c in "${!DATES[@]}"; do
  d=${DATES[$c]}
  for name in "$c-zhang:$d-zhang:fixed" "$c-emerson:$d-emerson:fixed" \
      "$c-resistance:$d-zhang:resistance"; do
    IFS=: read -r n inputs mode <<< "$name"
    run "$n" "$inputs" "$mode" &
    (( $(jobs -r | wc -l) < JOBS )) || wait -n
  done
done
wait

# 3. Scores, on each case's map
rm -f "$WORK/hysplit_scores.json"
for c in "${!DATES[@]}"; do
  python3 tools/score_hysplit.py "$WORK/ours/$c-zhang-turbulence.html" "$WORK/hysplit/$c-zhang" \
    "$WORK/hysplit/$c-emerson" "$WORK/hysplit/$c-resistance" --into "$WORK/hysplit_scores.json"
done
echo "scores: $WORK/hysplit_scores.json"
