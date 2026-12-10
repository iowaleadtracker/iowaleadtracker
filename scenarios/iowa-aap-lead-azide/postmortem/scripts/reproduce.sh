#!/usr/bin/env bash
# Rebuild every number and figure in the first comparison.
#
#   HYSPLIT_DIR=/path/to/hysplit scenarios/iowa-aap-lead-azide/postmortem/scripts/reproduce.sh WORK
#
# Run it from the repository root. WORK is a scratch folder. The script skips steps whose
# outputs are already there. It needs HYSPLIT 5.4.2 with ecCodes (for the weather
# conversion), and the packages in requirements.txt plus matplotlib, scipy and Pillow.
#
# FETCH_EPA=1 downloads EPA's layers again, in place of the copy in data/epa.
# LOW_TOP_FIELDS=/path/file.npz also saves the lower-cloud fields for the monitor-placement
# brief (see low_top.py). TOP115_FIELDS=/path/file.npz saves the fields with the top at
# 115 m, and top115.json (top115.py).
# HYSPLIT_FORECAST_FIELDS=/path/file.npz saves HYSPLIT's runs on the forecast weather
# (hysplit_forecast.py).
# SENSITIVITY_FIELDS=/path/file.npz saves the sensitivity runs' fields (sensitivity.py).
# HYSPLIT_DEPOSITION=resistance runs every HYSPLIT run with settling worked out from the
# particles, and dry deposition by HYSPLIT's resistance scheme. This replaces the inputs'
# fixed speeds (tools/hysplit_control.py; use a new WORK folder).
set -euo pipefail
: "${HYSPLIT_DIR:?set HYSPLIT_DIR to the HYSPLIT distribution folder}"
WORK=$(mkdir -p "${1:?work folder}" && cd "$1" && pwd)
P=scenarios/iowa-aap-lead-azide/postmortem
BD=validation/hysplit-backtest/blast-day
FORECAST_COMMIT=c9f8e59   # the forecast the site showed at 9 a.m. (pulled 8:36 a.m. CST)
ARL=hrrr_nowcast_20261125.arl

# 1. The site's maps from the forecast it showed at 9 a.m.
if [[ ! -d $WORK/forecast ]]; then
  git worktree add "$WORK/forecast" "$FORECAST_COMMIT"
  (cd "$WORK/forecast" && python3 scenarios/iowa-aap-lead-azide/make_map_picker.py --build)
fi
FC=$WORK/forecast/scenarios/iowa-aap-lead-azide/outputs/site/maps

# 2. The tracker on analyzed weather, and the sensitivity runs (no network)
[[ -f $WORK/maps/an_low_top115.html ]] || "$P/scripts/run_tracker.sh" "$WORK/maps"
# ... and the 9 a.m. forecast map for the lowest case with the cloud top at 61 m
[[ -f $WORK/maps/fc_low_top61.html ]] || python3 "$P/scripts/run_forecast_case.py" \
  "$WORK/forecast" low "$WORK/maps/fc_low_top61.html" --church-factor 0.12155
[[ -f $WORK/maps/fc_low_top115.html ]] || python3 "$P/scripts/run_forecast_case.py" \
  "$WORK/forecast" low "$WORK/maps/fc_low_top115.html" --church-factor 0.22917

# 3. HYSPLIT, 9 a.m. to 5 p.m. Reference runs: NOAA ARL's archived HRRR on native levels.
#    Sensitivity run: the raw hourly analyses on pressure levels.
ARCHIVE=(20261125_12-17_hrrr 20261125_18-23_hrrr)
for f in "${ARCHIVE[@]}"; do
  [[ -f $WORK/$f ]] || curl -fL --retry 5 -C - -o "$WORK/$f" \
    "https://noaa-oar-arl-hysplit-pds.s3.amazonaws.com/hrrr/2026/11/$f"
done
[[ -f $WORK/$ARL ]] || WORK=$WORK "$BD/nowcast_hrrr.sh" 15 23
hysplit() {  # hysplit RUN_NAME CONTROL_NAME WEATHER_FILE...
  # Runs named src* release from the modeled sources. The others release from the nominal
  # point.
  local r=$WORK/$1
  [[ -s $r/cdump ]] && return
  mkdir -p "$r"
  cp "$BD/$2.CONTROL" "$r/CONTROL"
  python3 tools/hysplit_control.py --deposition "${HYSPLIT_DEPOSITION:-fixed}" "$r/CONTROL"
  if [[ $1 == src* ]]; then (cd "$P/scripts" && python3 place_sources.py "$r/CONTROL"); fi
  cp "$BD/SETUP.CFG" "$r/"
  for f in ASCDATA.CFG LANDUSE.ASC ROUGLEN.ASC; do ln -sf "$HYSPLIT_DIR/bdyfiles/$f" "$r/$f"; done
  for f in "${@:3}"; do ln -sf "$WORK/$f" "$r/$f"; done
  (cd "$r" && "$HYSPLIT_DIR/exec/hycs_std" > hycs_std.log 2>&1)
}
hysplit run_arl_zhang 2026-11-25-9am-zhang "${ARCHIVE[@]}" &
hysplit run_arl_emerson 2026-11-25-9am-emerson "${ARCHIVE[@]}" &
hysplit run_analyses_zhang 2026-11-25-9am-zhang-analyses "$ARL" &
wait
hysplit src_arl_zhang 2026-11-25-9am-zhang "${ARCHIVE[@]}" &
hysplit src_arl_emerson 2026-11-25-9am-emerson "${ARCHIVE[@]}" &
hysplit src_analyses_zhang 2026-11-25-9am-zhang-analyses "$ARL" &
wait
hysplit src_arl_coarse 2026-11-25-9am-coarse-early2h "${ARCHIVE[0]}" &  # coarse sizes, 2 hours
hysplit src_arl_lofted 2026-11-25-9am-zhang-lofted "${ARCHIVE[@]}" &  # released at 251-502 m, 4 hours
hysplit src_arl_top61 2026-11-25-9am-zhang-top61 "${ARCHIVE[@]}" &  # cloud top at 61 m, not 251 m
wait
hysplit src_arl_top115 2026-11-25-9am-zhang-top115 "${ARCHIVE[@]}"  # ... and at 115 m
# The six cases again with 5-minute means on the main grid, for maps and animation
five() {  # five RUN_NAME CONTROL_NAME: as hysplit(), with both kinds of weather file linked
  hysplit "$1" "$2" "${ARCHIVE[@]}" "$FCST"
}
FCST=hrrr_forecast_20261125_t13z.arl
[[ -f $WORK/$FCST ]] || WORK=$WORK "$BD/forecast_hrrr.sh" 13
five src5_an_251 2026-11-25-9am-zhang-5min &
five src5_fc_251 2026-11-25-9am-zhang-forecast-5min &
wait
for top in 115 61; do
  five "src5_an_$top" "2026-11-25-9am-zhang-top$top-5min" &
  five "src5_fc_$top" "2026-11-25-9am-zhang-forecast-top$top-5min" &
  wait
done
# Sensitivity runs of the published case, also with 5-minute means (sens_control.py lists them)
sens() {  # sens NAME
  local r=$WORK/sens_$1
  [[ -s $r/cdump ]] && return
  python3 "$P/scripts/sens_control.py" "$1" "$WORK/src_arl_zhang/CONTROL" "$BD/SETUP.CFG" "$r"
  for f in ASCDATA.CFG LANDUSE.ASC ROUGLEN.ASC; do ln -sf "$HYSPLIT_DIR/bdyfiles/$f" "$r/$f"; done
  for f in "${ARCHIVE[@]}"; do ln -sf "$WORK/$f" "$r/$f"; done
  (cd "$r" && "$HYSPLIT_DIR/exec/hycs_std" > hycs_std.log 2>&1)
}
for name in $(python3 -c "import sys; sys.path.insert(0, '$P/scripts'); import sens_control
print(' '.join(sens_control.VARIANTS))"); do
  sens "$name" &
  (( $(jobs -r | wc -l) < 4 )) || wait -n
done
wait
# The by-height runs for KBLT 1 and 3 need their SETUP.CFG, so the script sets them up and
# runs them here
for n in kblt1 kblt1_top115 kblt3 kblt3_top115; do
  r=$WORK/vert_$n
  [[ -s $r/cvert ]] && continue
  mkdir -p "$r"
  python3 "$P/scripts/vertical_control.py" "$WORK/sens_$n/CONTROL" "$r/CONTROL"
  cp "$WORK/sens_$n/SETUP.CFG" "$r/"
  for f in ASCDATA.CFG LANDUSE.ASC ROUGLEN.ASC; do ln -sf "$HYSPLIT_DIR/bdyfiles/$f" "$r/$f"; done
  for f in "${ARCHIVE[@]}"; do ln -sf "$WORK/$f" "$r/$f"; done
  (cd "$r" && "$HYSPLIT_DIR/exec/hycs_std" > hycs_std.log 2>&1)
done
(cd "$P/scripts" && python3 by_height.py "kblt1=$WORK/vert_kblt1" "kblt1_top115=$WORK/vert_kblt1_top115" \
  "kblt3=$WORK/vert_kblt3" "kblt3_top115=$WORK/vert_kblt3_top115") \
  > "$P/monitor-placement-brief/data/turbulence_by_height.json"
# HYSPLIT on the weather that was FORECAST: the 13Z HRRR cycle, the one the site's 9 a.m.
# forecast matches (forecast_cycle.py), on pressure levels, converted like the analyses.
FCST=hrrr_forecast_20261125_t13z.arl
[[ -f $WORK/$FCST ]] || WORK=$WORK "$BD/forecast_hrrr.sh" 13
for cc in 12 14; do  # the cycles before and after it, to compare
  [[ -f $WORK/hrrr_forecast_20261125_t${cc}z.arl ]] || WORK=$WORK "$BD/forecast_hrrr.sh" $cc
done
hysplit src_fcst_zhang 2026-11-25-9am-zhang-forecast "$FCST" &
hysplit src_fcst_top115 2026-11-25-9am-zhang-forecast-top115 "$FCST" &
hysplit src_fcst_top61 2026-11-25-9am-zhang-forecast-top61 "$FCST" &
wait
vertical() {  # vertical RUN_NAME SOURCE_RUN: the same release for 2 hours, lead by height
  local r=$WORK/$1
  [[ -s $r/cvert ]] && return
  mkdir -p "$r"
  python3 "$P/scripts/vertical_control.py" "$WORK/$2/CONTROL" "$r/CONTROL"
  cp "$BD/SETUP.CFG" "$r/"
  for f in ASCDATA.CFG LANDUSE.ASC ROUGLEN.ASC; do ln -sf "$HYSPLIT_DIR/bdyfiles/$f" "$r/$f"; done
  for f in "${ARCHIVE[@]}"; do ln -sf "$WORK/$f" "$r/$f"; done
  (cd "$r" && "$HYSPLIT_DIR/exec/hycs_std" > hycs_std.log 2>&1)
}
vertical vert_arl_zhang src_arl_zhang &
vertical vert_arl_top61 src_arl_top61 &
vertical vert_arl_top115 src_arl_top115 &
wait

# 4. EPA's public layers
if [[ ${FETCH_EPA:-0} == 1 ]]; then python3 "$P/monitor-placement-brief/epa_fetch.py" "$P/data/epa"; fi

# 5. Numbers
cache=$WORK/forecast/scenarios/iowa-aap-lead-azide/met_cache/map_met_all.json
(cd "$P/scripts" && python3 compare.py "$FC" "$WORK/maps" "$WORK/run_arl_zhang" "$WORK/run_arl_emerson" \
  "$WORK/run_analyses_zhang" ../data/epa "$WORK/src_arl_zhang" "$WORK/src_arl_emerson" \
  "$WORK/src_analyses_zhang") > "$P/data/compare.json"
(cd "$P/scripts" && python3 army_map.py ../data/army "$FC/mid-0900.html" "$WORK/maps/an_mid.html") > "$P/data/army_map.json"
python3 "$P/scripts/forecast_vs_analysis.py" "$cache" "$WORK" "$ARL" > "$P/data/forecast_vs_analysis.json"
python3 "$P/scripts/station_vs_hrrr.py" "$WORK" "$ARL" "$P/data/obs" > "$P/data/station_vs_hrrr.json"
(cd "$P/scripts" && python3 monitor_coverage.py "$FC" "$WORK/maps" "$WORK/src_arl_zhang" ../data/epa "$WORK/src_arl_lofted") > "$P/data/monitor_coverage.json"
# Which HRRR cycle each saved pull matches, level by level: the 8:36 a.m. pull the site
# showed at 9 a.m., and the 9:05 a.m. pull (182e5e9) behind the "forecast" maps
git show 182e5e9:scenarios/iowa-aap-lead-azide/met_cache/map_met_all.json > "$WORK/met_182e5e9.json"
(cd "$P/scripts" && python3 forecast_cycle.py "$cache" "$WORK" hrrr_forecast_20261125_t12z.arl "$FCST" \
  hrrr_forecast_20261125_t14z.arl --pull "$FORECAST_COMMIT=$cache" --pull "182e5e9=$WORK/met_182e5e9.json") \
  > "$P/data/forecast_cycle.json"
# The same case with the cloud top at 61 m. A ninth argument, a file name, also saves the
# fields the monitor-placement brief reads (its data/low_top_fields.npz).
(cd "$P/scripts" && python3 low_top.py "$FC" "$WORK/maps" "$WORK/src_arl_zhang" "$WORK/src_arl_top61" \
  ../data/epa "$WORK/vert_arl_zhang" "$WORK/vert_arl_top61" ${LOW_TOP_FIELDS:+"$LOW_TOP_FIELDS"}) > "$P/data/low_top.json"
# The runs with the top at 115 m (the tracker's two and HYSPLIT's), saved for the brief when
# TOP115_FIELDS is set, with HYSPLIT's shares by height beside the fields (top115.json)
if [[ -n ${TOP115_FIELDS:-} ]]; then
  (cd "$P/scripts" && python3 top115.py "$WORK/maps" "$WORK/src_arl_top115" "$TOP115_FIELDS" \
    "$WORK/vert_arl_top115") > "$(dirname "$TOP115_FIELDS")/top115.json"
fi
# HYSPLIT's three runs on the forecast weather, saved for the brief when set
if [[ -n ${HYSPLIT_FORECAST_FIELDS:-} ]]; then
  (cd "$P/scripts" && python3 hysplit_forecast.py "$WORK/src_fcst_zhang" "$WORK/src_fcst_top115" \
    "$WORK/src_fcst_top61" "$HYSPLIT_FORECAST_FIELDS")
fi
# The tracker's short averages at EPA's sites, and its cloud started as wide as news video
# shows: six runs that save every model step, and four with the other starting width
STEPS=$WORK/steps
mkdir -p "$STEPS"
for spec in "251:" "115:--church-factor 0.22917" "61:--church-factor 0.12155" \
    "251w35:--cloud-radius-frac 0.1395" "115w35:--church-factor 0.22917 --cloud-radius-frac 0.3043"; do
  n=${spec%%:*}
  read -r -a extra <<< "${spec#*:}"
  [[ -f $STEPS/an_$n.npz ]] || python3 "$P/scripts/step_run.py" analysis "$STEPS/an_$n.html" \
    "$STEPS/an_$n.npz" "${extra[@]}"
  [[ -f $STEPS/fc_$n.npz ]] || python3 "$P/scripts/step_run.py" forecast "$STEPS/fc_$n.html" \
    "$STEPS/fc_$n.npz" "$WORK/forecast" "${extra[@]}"
done
# The six runs of Table 4 on map cells four times finer, in a fixed square around the plant
FINE=$WORK/fine
mkdir -p "$FINE"
for spec in "251:" "115:--church-factor 0.22917" "61:--church-factor 0.12155" \
    "251w35:--cloud-radius-frac 0.1395" "115w35:--church-factor 0.22917 --cloud-radius-frac 0.3043"; do
  n=${spec%%:*}
  read -r -a extra <<< "${spec#*:}"
  [[ -f $FINE/an_$n.npz ]] || python3 "$P/scripts/step_run.py" analysis "$FINE/an_$n.html" \
    "$FINE/an_$n.npz" --grid 600 --extent-km 50 "${extra[@]}"
  [[ -f $FINE/fc_$n.npz ]] || python3 "$P/scripts/step_run.py" forecast "$FINE/fc_$n.html" \
    "$FINE/fc_$n.npz" "$WORK/forecast" --grid 600 --extent-km 50 "${extra[@]}"
done
# ... and the published top with the blast ten minutes late and (on the forecast) early.
# The saved analyzed weather can't serve an 8:50 start (sensitivity.py).
[[ -f $FINE/an_t0910.npz ]] || python3 "$P/scripts/step_run.py" analysis "$FINE/an_t0910.html" \
  "$FINE/an_t0910.npz" --grid 600 --extent-km 50 --time 2026-11-25T09:10-06:00
for t in 0850 0910; do
  [[ -f $FINE/fc_t$t.npz ]] || python3 "$P/scripts/step_run.py" forecast "$FINE/fc_t$t.html" \
    "$FINE/fc_t$t.npz" "$WORK/forecast" --grid 600 --extent-km 50 \
    --time "2026-11-25T${t:0:2}:${t:2:2}-06:00"
done
(cd "$P/scripts" && python3 fine_grid.py "$STEPS" "$FINE" ../data/epa) > "$P/data/fine_grid.json"
# The brief reads the tracker on the fine cells: its short averages, the width runs, and
# the fields in its data folder (after low_top.py and top115.py wrote the coarse ones)
(cd "$P/scripts" && python3 short_peaks.py "$FINE" ../data/epa) > "$P/data/short_peaks.json"
(cd "$P/scripts" && python3 start_width.py "$FINE" ../data/epa) > "$P/data/start_width.json"
(cd "$P/scripts" && python3 fine_fields.py "$FINE" ../monitor-placement-brief/data)
# The brief's Table 19: the published case on two other analyses of the day's weather (RAP
# and ERA5), and on the HRRR's with the cloud top at Church's height, not halved (502 m)
[[ -f $FINE/rap_251.npz ]] || python3 "$P/scripts/step_run.py" rap "$FINE/rap_251.html" \
  "$FINE/rap_251.npz" --grid 600 --extent-km 50
[[ -f $FINE/era5_251.npz ]] || python3 "$P/scripts/step_run.py" era5 "$FINE/era5_251.html" \
  "$FINE/era5_251.npz" --grid 600 --extent-km 50
[[ -f $FINE/an_502.npz ]] || python3 "$P/scripts/step_run.py" analysis "$FINE/an_502.html" \
  "$FINE/an_502.npz" --grid 600 --extent-km 50 --church-factor 1.0
# ... and on each of the three analyses turned to the winds of stations near the plant: the
# three airports, and the airports with two road stations
(cd "$P/scripts" && python3 turn_weather.py "$FINE/turned") > "$P/data/turned_weather.json"
for wx in hrrr rap era5; do
  kind=$wx
  [[ $wx == hrrr ]] && kind=analysis
  for set in airports five; do
    [[ -f $FINE/${set}_${wx}_251.npz ]] || python3 "$P/scripts/step_run.py" "$kind" \
      "$FINE/${set}_${wx}_251.html" "$FINE/${set}_${wx}_251.npz" --grid 600 --extent-km 50 \
      --met-cache "$FINE/turned/${set}_${wx}.json"
  done
done
(cd "$P/scripts" && python3 other_weather.py "$FINE" ../data/epa ../monitor-placement-brief/data) \
  > "$P/data/other_weather.json"
# ... and, once brief.py has run on those fields, the twelve pictures for its page's viewer
# (set DRAWN in brief_runs.py first if the fields changed):
#   python3 "$P/monitor-placement-brief/brief_runs.py"
# ... and those ten runs' fields in a small form, for drawing other maps (data/fields)
(cd "$P/scripts" && python3 save_fields.py "$STEPS" ../data/fields)
# The tracker's sensitivity fields, saved for the brief when set
if [[ -n ${SENSITIVITY_FIELDS:-} ]]; then
  (cd "$P/scripts" && python3 sensitivity.py "$FINE" "$SENSITIVITY_FIELDS")
fi
# HYSPLIT's runs as fields for maps and animation (data/fields/README.md), each checked
# against its hourly run where there is one
hy=()
for wx in an fc; do
  for top in 251 115 61; do
    case $wx-$top in
      an-251) ref=src_arl_zhang ;; an-*) ref=src_arl_top$top ;;
      fc-251) ref=src_fcst_zhang ;; *) ref=src_fcst_top$top ;;
    esac
    hy+=("hy_${wx}_$top=$WORK/src5_${wx}_$top,$WORK/$ref")
  done
done
for name in $(python3 -c "import sys; sys.path.insert(0, '$P/scripts'); import sens_control
print(' '.join(sens_control.VARIANTS))"); do
  hy+=("hy_an_$name=$WORK/sens_$name")
done
hy+=("hy_an_split=$WORK/src5_an_251+$WORK/sens_slow61")
(cd "$P/scripts" && python3 save_hysplit_fields.py ../data/fields "${hy[@]}") > "$P/data/fields/hysplit_check.json"
# ... and their 5-minute record: every value around EPA's sites, and every frame
(cd "$P/scripts" && python3 save_hysplit_5min.py sites ../data/epa ../data/fields/hy_sites_5min.npz "${hy[@]}")
(cd "$P/scripts" && python3 save_hysplit_5min.py frames ../data/fields "${hy[@]}")
AN_CACHE=$(ls "$PWD/$P"/data/met_hrrr_asof_*.json)
(cd "$P/scripts" && python3 coarse.py "$AN_CACHE" ../data/epa "$WORK/src_arl_coarse") > "$P/data/coarse.json"
(cd "$P/scripts" && python3 snapshots.py "$cache" "$AN_CACHE" "$WORK/run_arl_zhang" "$WORK/run_analyses_zhang") > "$P/data/snapshots.json"

(cd "$P/scripts" && python3 georeference.py ../data/army > ../data/army_georef.json)

# 6 and 7. Figures, and the tables in the paper's README.md. The paper's text and figures
#    are not in this repository (the paper is a separate work in progress). Without them,
#    the script skips these two steps.
if [[ -f $P/README.md ]]; then
  mkdir -p "$P/figures"
  (cd "$P/scripts" && python3 figure.py "$FC" "$WORK/maps" "$WORK/src_arl_zhang" ../data/army ../data/epa \
    ../data/monitor_coverage.json "$cache" "$AN_CACHE" ../figures)
  (cd "$P/scripts" && python3 aerial_map.py "$FC" "$WORK/maps" "$WORK/src_arl_zhang" ../data/army ../data/epa ../figures/fig7_aerial.png)
  python3 "$P/scripts/tables.py"
  echo "done: $P/data, $P/figures, tables in $P/README.md"
else
  echo "done: $P/data (no $P/README.md here, so the figures and its tables were skipped)"
fi
