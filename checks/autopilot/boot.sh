#!/bin/bash
# After this machine starts (crontab @reboot; the operator, 2026-12-21, after a shutdown cut s139 off: "I want it keeps running without
# my permission"): bring back the model server (GPUs 6 and 7 only), the live server and the runner, each only if it is not there yet,
# and commit what the cut-off sessions left (their committers died with the machine). Safe to run by hand at any time.
# Not the public tunnel: a new address only at the operator's word. Log: checks/autopilot/boot.log.
#   boot.sh            BOOT_DRY=1 boot.sh: say what it would start, start nothing (BOOT_MODEL, BOOT_LIVE, BOOT_TMUX, BOOT_LOG: for that check)
P=$HOME/project; L=${BOOT_LOG:-$P/checks/autopilot/boot.log}
MODEL=${BOOT_MODEL:-http://127.0.0.1:18000/v1/models}; LIVE=${BOOT_LIVE:-http://127.0.0.1:8600/api/status}; T=${BOOT_TMUX:-}
G6=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1; G7=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4   # GPUs 6 and 7 (start_vllm.sh)
umask 077
set -a; [ -r /etc/environment ] && . /etc/environment; set +a   # the system PATH an ssh login gets (cron gives /usr/bin:/bin)
say() { echo "$(date '+%m-%d %H:%M:%S') $*" >> "$L"; [ -n "$BOOT_DRY" ] && echo "$*"; }
start() { local name=$1; shift; if [ -n "$BOOT_DRY" ]; then say "would start tmux $T$name: $*"; else tmux new-session -d -s "$T$name" "$@" && say "started tmux $T$name"; fi; }
there() { tmux has-session -t "$T$1" 2>/dev/null; }
say "boot.sh (machine up $(cut -d. -f1 /proc/uptime) s)"

# Each is started through an interactive bash (bash -ic): .bashrc stops early otherwise, and under cron the tmux server would carry cron's
# bare environment (PATH /usr/bin:/bin) to everything started in it (2026-12-21: tonight's restart ran with the login environment).
# 1. the model server, once the driver lists GPUs 6 and 7 (up to 10 min), and only if they hold nothing (another user's job: left alone)
for i in $(seq 60); do nvidia-smi -L 2>/dev/null | grep -q "$G6" && nvidia-smi -L 2>/dev/null | grep -q "$G7" && break; sleep 10; done
if curl -s -m 5 -o /dev/null "$MODEL" || there vllm; then say "model server: already there"
else
  used=$(nvidia-smi --query-gpu=uuid,memory.used --format=csv,noheader,nounits 2>/dev/null | awk -F', ' -v a=$G6 -v b=$G7 '$1==a||$1==b{s+=$2} END{print s+0}')
  if [ "${used:-0}" -gt 2000 ]; then say "model server: NOT started: GPUs 6 and 7 already hold $used MiB"
  else start vllm "bash -ic \"exec $HOME/start_vllm.sh Qwen/Qwen3.8-Flash-Next-FP8\""; fi
fi
# 2. the live server (umask 022 inside: the tmux server may carry another; bash -i for the key in .bashrc)
if curl -s -m 5 -o /dev/null "$LIVE" || there control; then say "live server: already there"
else start control -c "$P" "bash -ic \"umask 022; exec $HOME/miniforge3/bin/python3 harness/control.py --network on\""; fi
# 3. the runner, in the loop that restarts it (it waits by itself for the live and model servers)
if there runner; then say "runner: already there"
else start runner "bash -ic 'umask 022; while :; do $HOME/miniforge3/bin/python3 -I $P/checks/autopilot/runner.py; echo \"runner exited (\$?), restarting in 30 s\"; sleep 30; done'"; fi
# 4. every session folder the shutdown left with changes (two sessions may run at once since 2026-12-30: the operator's "5. Yes"), except the
#    sessions running now; files over 50 MB are skipped, as snap.sh does (a folder whose only change is such a file is left alone). One commit each.
cd "$P" || exit 0
running=$(curl -s -m 5 "$LIVE" 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); s=d.get('session') or {}; print(' '.join({x.get('id') or '' for x in d.get('running_now') or []} | ({s.get('id')} if s.get('running') else set())))" 2>/dev/null)
changed=$(git status --porcelain --untracked-files=all -- sessions 2>/dev/null | cut -c4- | while read -r f; do
  [ -f "$f" ] && [ "$(stat -c %s "$f")" -gt 52428800 ] && continue; echo "$f" | cut -d/ -f2; done | grep -E '^s[0-9]+$' | sort -u -V)
for sid in $changed; do
  case " $running " in *" $sid "*) say "sessions/$sid: running, left to its committer"; continue ;; esac
  if [ -n "$BOOT_DRY" ]; then say "would commit sessions/$sid as it stood"; continue; fi
  git add -- "sessions/$sid" 2>/dev/null; [ -e "checks/sessions/$sid.log" ] && git add -- "checks/sessions/$sid.log" 2>/dev/null
  for f in $(find "sessions/$sid" -type f -size +50M 2>/dev/null); do git reset -q -- "$f"; done
  git commit -q -m "$sid as the machine's shutdown left it (committed at boot)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- "sessions/$sid" $([ -e "checks/sessions/$sid.log" ] && echo "checks/sessions/$sid.log") \
    && { git push -q origin main 2>&1 | grep -v '^remote:' | tail -1; say "committed sessions/$sid ($(git log -1 --format=%h))"; } || say "sessions/$sid: nothing committed"
done
say "boot.sh done"
