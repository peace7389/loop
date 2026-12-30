#!/usr/bin/env bash
# The page checks of --both-agree, on a scratch copy of TREE's page (its harness, viewer and briefs; checks/ from ~/project without the private
# files; sessions: two replayed here with --both-agree on from their stored answers, nothing runs, and copies of s006 and s024 for ev_live.py):
#   form_agree.py   the box on the RDMA form            page_agree.py   the head, turn by turn, the live view (s199: held back twice, then not
#   form_bundle.py  the six earlier boxes                                agreed; s212: both agreed)
#   evidence_checks/ev_live.py   the live view of a running session (its default parts; never "real", which would start a session)
# About 5 minutes (ev_live.py 3 min 54 s on 2026-12-30). The scratch server is stopped at the end.
#     page_checks.sh TREE PORT SCRATCH      PORT: a free scratch port (8611-8616, 8630-8632); SCRATCH: a folder of its own, "scratch" in its path
set -u
TREE="$(cd "$1" && pwd)"; PORT="$2"; SCR="$3"; PY=/home/chunguck.kim/miniforge3/bin/python3; P="$HOME/project"
case "$SCR" in *scratch*) ;; *) echo "SCRATCH must have \"scratch\" in its path: stopped"; exit 1;; esac
[ -e "$SCR" ] && [ ! -e "$SCR/.both_agree_page" ] && [ -n "$(ls -A "$SCR" 2>/dev/null)" ] && { echo "$SCR is not empty and not an earlier run of this script: stopped"; exit 1; }
curl -s -m 2 -o /dev/null "http://127.0.0.1:$PORT/api/status" && { echo "port $PORT is in use: stopped"; exit 1; }
tmux has-session -t "scratch$PORT" 2>/dev/null && { echo "a tmux session scratch$PORT exists: stopped"; exit 1; }
rm -rf "$SCR"; mkdir -p "$SCR/home/project/sessions" "$SCR/given"; touch "$SCR/.both_agree_page"
echo '{"agree_to_end": {"missing": ["F2 is still open: nothing reaches it yet."], "agree": "no"}}' > "$SCR/given/no.json"
R199=$(cd "$TREE/checks/after_s116" && $PY -I crash_replay.py "$SCR/r199" s199 --both-agree on --given "$SCR/given/no.json" --report-again on 2>&1 | grep '^RESULT')
R212=$(cd "$TREE/checks/after_s116" && $PY -I crash_replay.py "$SCR/r212" s212 --both-agree on 2>&1 | grep '^RESULT')
echo "replays for the page: s199 $R199; s212 $R212"
rsync -a --exclude __pycache__ "$TREE/harness" "$TREE/viewer" "$TREE/briefs" "$SCR/home/project/"
rsync -a --exclude exports --exclude access.json --exclude traffic.jsonl --exclude people.jsonl --exclude sessions --exclude scores --exclude reviews --exclude audit "$P/checks" "$SCR/home/project/"
ln -s "$P/ns-3.49" "$SCR/home/project/ns-3.49"
rsync -a --exclude drafts.jsonl --exclude flowmon.xml "$SCR/r199/home/project/sessions/s199" "$SCR/r212/home/project/sessions/s212" "$P/sessions/s006" "$P/sessions/s024" "$SCR/home/project/sessions/"
[ "$(find "$SCR/home" -name drafts.jsonl | wc -l)" = 0 ] || { echo "drafts.jsonl in the scratch copy of the page: stopped"; exit 1; }
# the full page by default, as evidence_checks/ev_all.sh makes its copy (the older checks read the parts the lean page does not draw)
$PY - "$SCR/home/project/viewer/evidence_page.js" <<'EOF'
import sys; p = sys.argv[1]; t = open(p).read(); old = "LEAN: !/[?&]page=full(&|$)/.test(location.search),"
if old in t: open(p, 'w').write(t.replace(old, "LEAN: /[?&]page=lean(&|$)/.test(location.search),"))
EOF
tmux new-session -d -s "scratch$PORT" -c "$SCR/home/project" "HOME=$SCR/home $PY harness/control.py --port $PORT 2>&1 | tee $SCR/control.log"
for i in $(seq 1 60); do curl -s -o /dev/null "http://127.0.0.1:$PORT/api/status" && break; sleep 1; done
export LD_LIBRARY_PATH="$HOME/research/tools/chromelibs/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
PW="$HOME/research/tools/pw/bin/python"; URL="http://127.0.0.1:$PORT/viewer/index.html"; BAD=0
one() { local name="$1"; shift; "$@" > "$SCR/$name.txt" 2>&1; local r; r="$(grep -E '^RESULT' "$SCR/$name.txt" | tail -1)"; printf '%-12s %s (%s ok)\n' "$name" "${r:-RESULT none}" "$(grep -cE '^  ok' "$SCR/$name.txt")"; [[ "$r" == "RESULT: PASS" || "$r" == "RESULT PASS" ]] || BAD=1; }
one form_agree $PW -I "$TREE/checks/both_agree/form_agree.py" "$URL"
one page_agree $PW -I "$TREE/checks/both_agree/page_agree.py" "$URL" "$SCR/home/project"
one form_bundle $PW -I "$TREE/checks/after_s116/form_bundle.py" "$URL"
one ev_live env EV_PORT=$PORT EV_ROOT="$SCR/home/project" EV_SCRIPT=ev_live.py "$HOME/research/tools/evidence_checks/ev.sh"
tmux kill-session -t "scratch$PORT"
[[ "$R199" == "RESULT PASS" && "$R212" == "RESULT PASS" ]] || BAD=1
echo "outputs in $SCR/*.txt"; echo "RESULT $([ $BAD = 0 ] && echo PASS || echo FAIL)"; exit $BAD
