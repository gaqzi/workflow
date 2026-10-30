#!/bin/sh
# Runs the majordomo eval infrastructure's own tests: the pure-function
# units (drive.py, grade.py) and the fixture service's suite. Fails if
# either fails.
cd "$(dirname "$0")/../.." || exit 2

evals=workflow/skills/majordomo/evals
status=0

/usr/bin/python3 -I -m unittest discover -s "$evals" -t "$evals" || status=1
(cd "$evals/files/fixture-service" && /usr/bin/python3 -I -m unittest) || status=1

exit $status
