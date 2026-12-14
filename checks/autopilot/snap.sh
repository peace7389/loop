#!/bin/bash
# Commit a running session's folder and log at once and every 15 min until its loop ends (autopilot; survives a restart of Claude Code: run in tmux).
# Pathspec only; drafts, calls, live_call go too (on GitHub since 12-04 at the operator's word); files over 50 MB skipped.
#   snap.sh SID PID
SID=$1; PID=$2; P=$HOME/project; cd $P
snap() {
  local big; big=$(find sessions/$SID -type f -size +50M 2>/dev/null)
  git add -- sessions/$SID checks/sessions/$SID.log 2>/dev/null
  for f in $big; do git reset -q -- "$f"; done
  git diff --cached --quiet -- sessions/$SID checks/sessions/$SID.log && return 0
  local t; t=$(grep -c '"type": "turn"' sessions/$SID/ledger.jsonl 2>/dev/null)
  git commit -q -m "$SID $1 (turn records: ${t:-0})" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- sessions/$SID checks/sessions/$SID.log && git push -q origin main 2>&1 | grep -v '^remote:' | tail -1
  echo "$(date +%H:%M) committed: $1, turn records ${t:-0}"
}
snap "running"; next=$(( $(date +%s) + 900 ))
while :; do
  st=$(awk '/^State:/{print $2}' /proc/$PID/status 2>/dev/null)
  if [ -z "$st" ] || [ "$st" = Z ]; then sleep 20; snap "ended"; echo "$(date +%H:%M) $SID ended"; exit 0; fi
  [ $(date +%s) -ge $next ] && { snap "running"; next=$(( $(date +%s) + 900 )); }
  sleep 30
done
