#!/usr/bin/env bash
# Run majordomo evals once each and grade them by script.
#
# Usage: run_loop.sh OUT_DIR [EVAL_NAME...]
#
# With no names, runs every eval in evals.json. BJORNSTACK_PLUGIN_DIR
# must name bjornstack's plugin directory (drive.py exits 2 without it).
# MODEL (default sonnet) and JOBS (default 4) are read from the
# environment. Each eval's run folder is OUT_DIR/runs/NAME; its driver
# log, script grades and exit codes go to OUT_DIR/logs/NAME.*, and
# OUT_DIR/summary.txt lists drive= and grade= per eval. Judgment rows
# (JUDGMENT in NAME.grade.txt) are left for a model grader.
set -euo pipefail
if [ $# -lt 1 ]; then
  sed -n 4,4p "$0" | sed 's/^# //' >&2
  exit 2
fi
EV=$(cd "$(dirname "$0")" && pwd)
OUT=$1
shift
if [ -e "$OUT" ]; then
  echo "$OUT exists; give a new folder" >&2
  exit 2
fi
mkdir -p "$OUT/logs"
if [ $# -gt 0 ]; then
  names=$(printf '%s\n' "$@")
else
  names=$(python3 -I -c "import json,sys;[print(e['name']) for e in json.load(open(sys.argv[1]))['evals']]" "$EV/evals.json")
fi
one() {
  n=$1
  l=$OUT/logs/$n
  set +e
  python3 -I "$EV/drive.py" "$n" "$OUT/runs/$n" --model "$MODEL" >"$l.drive.log" 2>&1
  echo "drive=$?" >"$l.status"
  python3 -I "$EV/grade.py" "$n" "$OUT/runs/$n" --json "$l.grading.json" >"$l.grade.txt" 2>&1
  echo "grade=$?" >>"$l.status"
}
export -f one
export EV OUT MODEL=${MODEL:-sonnet}
mkdir -p "$OUT/runs"
echo "$names" | xargs -P "${JOBS:-4}" -I{} bash -c 'one "$1"' _ {}
for n in $names; do
  echo "$n $(tr '\n' ' ' <"$OUT/logs/$n.status")"
done >"$OUT/summary.txt"
cat "$OUT/summary.txt"
