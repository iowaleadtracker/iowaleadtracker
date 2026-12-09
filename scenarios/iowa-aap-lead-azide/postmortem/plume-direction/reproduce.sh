#!/usr/bin/env bash
# Make the plume-direction report again from its saved inputs.
#
#   scenarios/iowa-aap-lead-azide/postmortem/plume-direction/reproduce.sh WORK
#
# Run it from the repository root. WORK is a scratch folder. The script needs no network.
# It needs the packages in requirements.txt, plus matplotlib and Pillow. It uses the saved
# weather in data/weather. To make the NOAA analyses there again from NOAA's archive (this
# needs the network and downloads about 2.5 GB), first run
#
#   python3 scenarios/iowa-aap-lead-azide/postmortem/plume-direction/analyses.py OUT_DIR
#
# and copy OUT_DIR/weather and OUT_DIR/skill into data/. To fill ERA5's pressure levels
# again from ARCO-ERA5 (network, about 0.5 GB), run era5_levels.py.
#
# 1. steer.py turns the analyses to the stations' winds (WORK/weather, data/steering.json).
# 2. run_members.py runs the tracker 252 times (WORK/members). A run whose file is there
#    already is kept, so you can stop the script and start it again.
# 3. measure.py measures every run (data/measure.json, footprints.npz, sites.json).
# 4. station_skill.py scores the analyses at the stations (data/skill.json).
# 5. report.py writes numbers.json, the README's tables, the figures and the page.
#
# JOBS sets the runs at a time (default 4). With 4, step 2 takes about 18 minutes.
# Then compare the files in data/ with git: `git diff --stat -- <this folder>`.
set -euo pipefail
WORK=$(mkdir -p "${1:?work folder}" && cd "$1" && pwd)
D=scenarios/iowa-aap-lead-azide/postmortem/plume-direction
[[ -f $D/report.py ]] || { echo "run this from the repository root" >&2; exit 2; }

python3 "$D/steer.py" "$WORK"
python3 "$D/run_members.py" "$WORK" --jobs "${JOBS:-4}"
python3 "$D/measure.py" "$WORK"
python3 "$D/station_skill.py"
python3 "$D/report.py"
echo "done: $D/data, $D/numbers.json, $D/figures and $D/plume_direction.html"
