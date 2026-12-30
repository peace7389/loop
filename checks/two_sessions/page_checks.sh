#!/bin/bash
# The page checks of build 2 on a tree (2026-12-30): ev_all.sh's home, page, lean, polish, words and board; the four RDMA form checks;
# this folder's ev_usable.py (the evidence check with only its SHARED part expecting two sessions at a time, the operator's answer 2) for
# its default parts and for "shared plain task network" as ev_all.sh runs them; and check_wait_notice.py. On the scratch copy ev_all.sh
# builds (the tree's harness, viewer and briefs; the live sessions s000-s019 and s024, s069, s074, never drafts), served on PORT.
#   page_checks.sh TREE PORT OUT     TREE: the tree to check; PORT: a free scratch port; OUT: a new folder for the results and the copy
# OUT/summary.txt ends with one line per check; the scratch server is stopped at the end. About 35 min (the copy alone about 13).
TREE=$(cd "${1:?usage: page_checks.sh TREE PORT OUT}" && pwd) || exit 2; PORT=${2:?port}; OUT=${3:?folder}
EVC=$HOME/research/tools/evidence_checks; PW=$HOME/research/tools/pw/bin/python; HERE=$TREE/checks/two_sessions
ss -ltn | grep -q ":$PORT " && { echo "port $PORT is in use: choose another"; exit 2; }
tmux has-session -t "scratch$PORT" 2>/dev/null && { echo "tmux scratch$PORT exists (ev_all.sh would stop it): choose another port"; exit 2; }
mkdir -p "$OUT/extra" || exit 2
T0=$(date +%s)
rsync -a --exclude drafts.jsonl --exclude flowmon.xml "$HOME/project/sessions/s024" "$HOME/project/sessions/s069" "$HOME/project/sessions/s074" "$OUT/extra/"
(cd "$EVC" && EV_SRC="$TREE" EV_SCRATCH_PORT=$PORT EV_SCRATCH="$OUT/scratch" EV_EXTRA="$OUT/extra" EV_ONLY="home page lean polish words board" ./ev_all.sh "$OUT") > "$OUT/ev_all.log" 2>&1
export EV_PORT=$PORT EV_ROOT="$OUT/scratch/home/project" LD_LIBRARY_PATH="$HOME/research/tools/chromelibs/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
for c in rdmaform rdmafix rdmatask rdmabrief; do (cd "$EVC" && EV_SCRIPT=ev_$c.py ./ev.sh) > "$OUT/$c.txt" 2>&1; echo "exit $?" >> "$OUT/$c.txt"; done
mine() { local name=$1; shift; (cd "$HOME/research/tools" && "$PW" -I "$@") > "$OUT/$name.txt" 2>&1; echo "exit $?" >> "$OUT/$name.txt"; }
mine usable "$HERE/ev_usable.py"
mine shared "$HERE/ev_usable.py" shared plain task network
mine wait_notice "$HERE/check_wait_notice.py"
tmux kill-session -t "scratch$PORT" 2>/dev/null
{ echo "--- page_checks.sh: $TREE ($(git -C "$TREE" log -1 --format=%h 2>/dev/null)), port $PORT"
  for n in home page lean polish words board rdmaform rdmafix rdmatask rdmabrief usable shared wait_notice; do
    f=$OUT/$n.txt; [ -f "$f" ] || { echo "MISSING $n"; continue; }
    ex=$(grep -E '^exit [0-9]+' "$f" | tail -1 | cut -d' ' -f2); fails=$(grep -c -E '^ *FAIL' "$f"); oks=$(grep -c -E '^ *ok ' "$f")
    errs=$(grep -E '^errors:' "$f" | tail -1)
    if [ "$ex" = 0 ] && [ "$fails" = 0 ] && { [ -z "$errs" ] || [ "$errs" = "errors: []" ]; }; then echo "PASS $n (ok $oks)"; else echo "FAIL $n (exit ${ex:-none}, FAIL lines $fails${errs:+, $errs})"; fi
  done
  echo "ALL DONE in $(( $(date +%s) - T0 )) s"; } >> "$OUT/summary.txt"
tail -16 "$OUT/summary.txt"
