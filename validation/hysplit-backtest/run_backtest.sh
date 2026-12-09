#!/usr/bin/env bash
# Run HYSPLIT on the four days of TURBULENCE.md's Check 2 and score it in the same way as
# the maps.
# See README.md in this folder.
#
#   HYSPLIT_DIR=/path/to/hysplit.v5.4.2 validation/hysplit-backtest/run_backtest.sh WORK
#
# Run it from the repository root. For each day, it runs the inputs with fixed deposition
# speeds (inputs/*.CONTROL). There is one input for each of five schemes: Zhang, Emerson,
# ISC3, CALPUFF and AERMOD. In these inputs, each size settles at its fixed deposition
# speed. It also runs the Zhang inputs with settling that HYSPLIT works out from the
# particles, and dry deposition by its resistance scheme (tools/hysplit_control.py
# --deposition resistance). This mode makes one run a day, because the deposition speeds
# no longer enter. That is six runs a day and 24 runs in all.
#
# The Zhang and Emerson runs check the scoring: they should give the numbers in
# tools/four_day_hysplit.py's HYSPLIT table. The script writes WORK/hysplit_scores.json.
# It needs HYSPLIT_DIR (the folder that holds exec/hycs_std and bdyfiles/), about 14 GB for
# NOAA ARL's four archived HRRR files, and about 10 CPU-minutes a run. It makes JOBS runs
# at once (default 4). It skips steps whose outputs are already in WORK.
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

# 2. HYSPLIT: the inputs with fixed speeds, then computed settling with the resistance scheme
for c in "${!DATES[@]}"; do
  d=${DATES[$c]}
  for name in "$c-zhang:$d-zhang:fixed" "$c-emerson:$d-emerson:fixed" \
      "$c-resistance:$d-zhang:resistance" "$c-isc3:$d-isc3:fixed" \
      "$c-calpuff:$d-calpuff:fixed" "$c-aermod:$d-aermod:fixed"; do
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
    "$WORK/hysplit/$c-emerson" "$WORK/hysplit/$c-resistance" "$WORK/hysplit/$c-isc3" \
    "$WORK/hysplit/$c-calpuff" "$WORK/hysplit/$c-aermod" --into "$WORK/hysplit_scores.json"
done
echo "scores: $WORK/hysplit_scores.json"
