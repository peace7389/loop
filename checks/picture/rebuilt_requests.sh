#!/bin/bash
# The requests of stored sessions rebuilt by this tree's harness, every switch off, against what the sessions were sent (rebuilt_requests.py).
#   rebuilt_requests.sh SCRATCH_DIR SID [SID ...]
# Each session gets a scratch home of its own (its path must contain "scratch"): the tree's harness copied, the briefs linked, no session.
# The flags are the session's own, from the first line of checks/sessions/<sid>.log. The sessions run at once; one JSON per session in SCRATCH_DIR.
set -e
PY=/home/chunguck.kim/miniforge3/bin/python3
S=$(realpath -m "$1"); shift; [[ "$S" == *scratch* ]] || { echo "SCRATCH_DIR must be a scratch folder"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd); TREE=$(cd "$HERE/../.." && pwd); REAL=$HOME/project
for sid in "$@"; do
  h=$S/home_$sid; rm -rf "$h"; mkdir -p "$h/project/sessions" "$h/project/checks/sessions"
  cp -r "$TREE/harness" "$h/project/harness"; rm -rf "$h/project/harness/__pycache__"; ln -s "$REAL/briefs" "$h/project/briefs"
  read -r -a FL <<< "$(head -1 "$REAL/checks/sessions/$sid.log" | sed 's/^.*loop\.py //')"
  HOME=$h PYTHONDONTWRITEBYTECODE=1 $PY -I "$HERE/rebuilt_requests.py" "$REAL/sessions/$sid" "$S/$sid.json" -- "${FL[@]}" > "$S/$sid.out" 2>&1 &
done
wait
for sid in "$@"; do tail -1 "$S/$sid.out"; done
