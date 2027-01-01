#!/bin/bash
# The committer of a TRIAL session (checks/compact_trial/run_trial.sh): as checks/two_sessions/snap_two.sh (the session's folder and log,
# pathspec only, at once, every 15 min and at the end; files over 50 MB left out; every git step under the lock that every snap_two.sh
# shares), but in this worktree, on its own branch compact-record-trial, pushed to that branch only: never main, never ~/project's files.
#   checks/compact_trial/snap_trial.sh TRIAL_ID PID
SID=$1; PID=$2; T=$(cd "$(dirname "$0")/../.." && pwd); cd "$T" || exit 1
B=$(git rev-parse --abbrev-ref HEAD)   # a trial branch only (compact-record-trial, 12-31; trial-missing, 01-01): never main
case "$B" in compact-record-trial|trial-missing) ;; *) echo "not on a trial branch ($B)" >&2; exit 1 ;; esac
LOCKF=$(git rev-parse --git-common-dir)/snap_two.lock
LOG=$T/checks/compact_trial/snap_trial.log
say() { echo "$(date '+%m-%d %H:%M:%S') $SID $*" | tee -a "$LOG"; }
paths() { local p; for p in "sessions/$SID" "checks/sessions/$SID.log"; do [ -e "$p" ] && echo "$p"; done; }
once() {
  local ps; ps=$(paths); [ -z "$ps" ] && return 0
  (
    flock -w 600 9 || exit 1
    git add -- $ps $(find "sessions/$SID" -type f -size +50M -printf ':!%p ' 2>/dev/null) || exit 1
    git diff --cached --quiet -- $ps && exit 0
    git commit -q -m "TRIAL $SID $1 (compact record, not scored)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $ps || exit 1
    git push -q origin "$B" 2>&1 | grep -v '^remote:' | tail -1
  ) 9>"$LOCKF"
}
say "watching pid $PID"
once "at the start" || say "commit refused at the start"
last=$(date +%s)
while kill -0 "$PID" 2>/dev/null; do
  sleep 30
  if [ $(( $(date +%s) - last )) -ge 900 ]; then once "every 15 min" || say "commit refused"; last=$(date +%s); fi
done
sleep 5
once "at the end" && say "ended; committed and pushed" || say "ended; the last commit was refused"
