#!/bin/bash
# A TRIAL session of the compact record, never a scored one (the operator, 2026-12-31 ~20:40: "When the compact-record build has passed its
# own checks, run its first trial session there, against Qwen4 on GPU 7 (port 18001), from its branch ... it is only in the branch's copy,
# the live tree and Muse's sessions are untouched, and the trial is stored and labelled as a trial, apart from the scored sessions").
# Branch compact-record-trial = compact-record + one commit of trial-only changes (this folder, LOOP_API in harness/loop.py, PORT in
# checks/model_trial/start_vllm036_one.sh); never merged. It runs from this worktree, which must lie at <home>/project: with HOME=<home> the
# harness's ROOT (Path.home() / "project") is this worktree, so the session, its runs and its log are written here and nowhere in ~/project.
# The flags are those every session of rounds 4 and 5 got from the page server (checks/sessions/s221.log, s223.log, s224.log: identical),
# with the session id, the 30-simulation copy of the brief and --compact-record on. Not started through any page server: the live page
# (8600) neither lists it nor counts it among its two sessions (control.py other_loops() counts only ~/project/harness/loop.py).
#   checks/compact_trial/run_trial.sh TRIAL_ID BRIEF      (in its own tmux; LOOP_API: default the Qwen4 server on GPU 7)
set -euo pipefail
T=$(cd "$(dirname "$0")/../.." && pwd)
SID=${1:?usage: run_trial.sh TRIAL_ID BRIEF [FLAG VALUE ...]}; BRIEF=${2:?usage: run_trial.sh TRIAL_ID BRIEF [FLAG VALUE ...]}; shift 2
# 01-01 (branch trial-missing): FLAG VALUE ... after the brief are added after --compact-record on (the new switch of the night)
case "$SID" in trial-*) ;; *) echo "a trial's id begins with trial- (so it is never taken for a scored session)" >&2; exit 1 ;; esac
[ "$(basename "$T")" = project ] || { echo "this worktree must lie at <home>/project, not $T" >&2; exit 1; }
[ "$T" != /home/chunguck.kim/project ] || { echo "never from the live tree" >&2; exit 1; }
export HOME=$(dirname "$T")
export LOOP_API=${LOOP_API:-http://127.0.0.1:18001/v1}
served=$(curl -s --max-time 10 "$LOOP_API/models" | python3 -c "import json,sys; print(json.load(sys.stdin)['data'][0]['id'])" 2>/dev/null || true)
M=${LOOP_MODEL:-Qwen/Qwen4-35B-A3B-FP8}   # LOOP_MODEL (01-01 ~23:55): the model LOOP_API must serve (the harness takes the served one)
[ "$served" = "$M" ] || { echo "$LOOP_API serves '${served:-nothing}', not $M" >&2; exit 1; }
[ ! -e "$T/sessions/$SID" ] || { echo "sessions/$SID exists already" >&2; exit 1; }
mkdir -p "$T/checks/sessions"
FLAGS=(--draft on --temperature 0.3 --policy share --baseline on --arm supervised --supervisor-model local --no-rival on --change-fixed on
  --evidence-checks on --picture on --idle-note on --not-yet-run on --gap-limit on --ideas on --look-for on --test-look on --keep-open on
  --close-part on --both-agree on --shown-by-reading on --shown-same-answer on --run-start on --findings-all on --close-by-idea on --trim on
  --one-name on --report-tree on --number-context on --untested-label on --report-lines on --records on --instruments on --run-labels on
  --ground-restated on --findings-first on)
CMD=(/home/chunguck.kim/miniforge3/bin/python3 "$T/harness/loop.py" --session "$SID" --brief "$BRIEF" "${FLAGS[@]}" --compact-record on "$@")
LOG=$T/checks/sessions/$SID.log
echo "# TRIAL (compact record; not scored), HOME=$HOME LOOP_API=$LOOP_API, $(date '+%F %T')" >> "$LOG"
echo "${CMD[*]}" >> "$LOG"
cd "$T/harness"
exec "${CMD[@]}" >> "$LOG" 2>&1
