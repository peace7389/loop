#!/bin/bash
# The committer of a session that runs beside another (two at once; build 2 of 2026-12-30; start_two.py starts it in tmux snap-<sid>).
# snap.sh's work (the session's folder and log, pathspec only, at once, every 15 min and at the end; files over 50 MB left out), with two
# differences: every git step runs under one lock that every snap_two.sh shares (flock), and a commit that git refuses (another git holds
# the index: a person's commit, a filing) is tried again, up to 6 times, 20 s apart. At the end it checks that nothing of the session is
# left uncommitted or unpushed, and says so in its log if something is. snap.sh stays as it is for one session at a time.
#   snap_two.sh SID PID     (TWO_PROJECT, TWO_LOCK, TWO_LOGDIR, TWO_EVERY_S, TWO_WAIT_S, TWO_RETRY_S, TWO_POLL_S: for the checks only)
SID=$1; PID=$2; P=${TWO_PROJECT:-$HOME/project}; cd "$P" || exit 1
LOCKF=${TWO_LOCK:-$(git rev-parse --git-common-dir)/snap_two.lock}
LOGD=${TWO_LOGDIR:-$HOME/research/tools/two_sessions}; mkdir -p "$LOGD"; LOG=$LOGD/snap_two.log
EVERY=${TWO_EVERY_S:-900}; WAIT=${TWO_WAIT_S:-20}; RETRY=${TWO_RETRY_S:-20}; POLL=${TWO_POLL_S:-30}; TRIES=6
say() { echo "$(date '+%m-%d %H:%M:%S') $SID $*" | tee -a "$LOG"; }
paths() { local p; for p in "sessions/$SID" "checks/sessions/$SID.log"; do [ -e "$p" ] && echo "$p"; done; }
big() { find "sessions/$SID" -type f -size +50M 2>/dev/null; }
once() {   # one try, under the lock: 0 committed (and pushed) or nothing to commit; 1 git refused
  local ps t f; ps=$(paths); [ -z "$ps" ] && return 0
  git add -- $ps || return 1
  for f in $(big); do git reset -q -- "$f" || return 1; done
  git diff --cached --quiet -- $ps && return 0
  t=$(grep -c '"type": "turn"' "sessions/$SID/ledger.jsonl" 2>/dev/null)
  git commit -q -m "$SID $1 (turn records: ${t:-0})" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $ps || return 1
  say "committed: $1, turn records ${t:-0}"
  git push -q origin main 2>&1 | grep -v '^remote:' | tail -1   # refused: the next push carries this commit too
  return 0
}
snap() {
  local i
  for i in $(seq $TRIES); do
    ( flock -w 600 9 || exit 1; once "$1" ) 9>"$LOCKF" && return 0
    say "git refused the commit ($1, try $i of $TRIES); again in $RETRY s"
    sleep "$RETRY"
  done
  say "NOT COMMITTED after $TRIES tries ($1)"; return 1
}
unpushed() { git rev-list origin/main..main 2>/dev/null | head -1; }
snap "running"; next=$(( $(date +%s) + EVERY ))
while :; do
  st=$(awk '/^State:/{print $2}' /proc/$PID/status 2>/dev/null)
  if [ -z "$st" ] || [ "$st" = Z ]; then
    sleep "$WAIT"; snap "ended"
    left=$(git status --porcelain --untracked-files=all -- $(paths) 2>/dev/null | cut -c4- | grep -v -x -F "$(big)")
    for i in $(seq $TRIES); do
      [ -z "$(unpushed)" ] && break
      ( flock -w 600 9 || exit 1; git push -q origin main 2>&1 | grep -v '^remote:' | tail -1 ) 9>"$LOCKF"
      [ -z "$(unpushed)" ] && break
      sleep "$RETRY"
    done
    [ -n "$left" ] && { say "ENDED, BUT NOT ALL COMMITTED: $(echo "$left" | wc -l) path(s), the first $(echo "$left" | head -1)"; exit 1; }
    [ -n "$(unpushed)" ] && { say "ENDED and committed, NOT PUSHED: $(git rev-list --count origin/main..main) commit(s) wait"; exit 1; }
    say "ended: all committed and pushed"; exit 0
  fi
  [ $(date +%s) -ge $next ] && { snap "running"; next=$(( $(date +%s) + EVERY )); }
  sleep "$POLL"
done
