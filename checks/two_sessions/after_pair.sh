#!/bin/bash
# GPU 6 after Inkling 2 Mini's first pair, s229 and s230 (the operator, 2027-01-02 ~00:00, which replaces every earlier message about GPU 6
# after them, with the answers of ~00:05 to the three waiting questions). Runs by itself in tmux afterpair; it replaces inkling_pair.sh's last
# step (Qwen4 again on GPU 6 and its lanes). Never stops a session.
#  1. waits until s229 and s230 have ended ("do not stop them") and the page server (8600) lists neither as running (at most 20 min);
#  2. "first a fair test of Gemma 4 26B on GPU 6, 30 minutes at most: thinking on, the no-blanks option on, three stored requests of
#     trial-picture-mf30-2 (its two largest researcher requests and its latest review) ... If its server does not come up, skip it": served by
#     start_vllm036_one.sh with THINK=1 NO_BLANKS=1; the requests picked when the test starts and their forms taken from the trial's own crash
#     replay while the server loads (~/research/tools/long30/send_calls.py), sent one at a time through the trial harness's loop.ask; valid:
#     form_check_full.py; everything stops 30 minutes after the test's start; kept in ~/research/tools/looktest/gemma-4-26b-a4b-it-mf30-2-0102;
#  3. "Then, with Inkling 2 Mini on GPU 6": an agreed finding in the shared picture of a long session on GPU 7 (agreed_finding.py: the trial
#     harness's picture_state of trial-picture-mf30-2 and trial-picture-ts30-2)?
#     - yes (A or B): "restart it with the no-blanks option ... before A or B. First send it the same three stored calls as in its look test
#       [s171/80, s182/71, s182/72]. If all three answers are valid, start A or B on it. If not, serve it as it is now, start A or B on that, and
#       tell me." Then S3 ready (~/research/tools/long30/S3_READY and start_A.sh, made only once S3 is built, checked and merged into
#       trial-missing)? A: start_A.sh (three long sessions on long-cable-multi-flow-30, mixed and Inkling-only). B: two long sessions with Inkling 2
#       Mini in both roles (long-cable-multi-flow-30, long-cable-two-sites-30) from the trial worktree with the GPU 7 sessions' switches
#       (trial30.sh with TRIAL_API, TRIAL_MODEL);
#     - no (C): "a second Inkling 2 Mini pair like s229 and s230": Inkling served as for them (no option), lanes.py with Inkling's model,
#       stopped after both starts;
#  4. "If the start of A, B or C fails: the fallback of ~21:58 (Qwen4 on GPU 6 again and its lanes), said in the log."
#     checks/two_sessions/after_pair.sh      (in tmux afterpair; log checks/two_sessions/after_pair.log)
set -uo pipefail
P=$HOME/project; D=$P/checks/two_sessions; MT=$P/checks/model_trial; LOG=$D/after_pair.log; LL=$D/lanes.log; L=$HOME/research/tools/long30
LT=$HOME/research/tools/looktest; TW=/research/silbmark/chunguck.kim/tools/missing_trial/home/project
PY=$HOME/miniforge3/bin/python3; VPY=/research/silbmark/chunguck.kim/venvs/vllm-0.36.0/bin/python
API=http://127.0.0.1:18000/v1; VLOG=$HOME/research/vllm036_18000.log
G6=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1
INK=thinkingmachines/Inkling-2-Mini; Q4=Qwen/Qwen4-35B-A3B-FP8; GEM=google/gemma-4-26B-A4B-it
PAIR="s229:1872143 s230:1872263"
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG" >&2; }
tell() { say "$*"; echo "$(date '+%F %T') after_pair.sh: $*" >> "$LL"; }
on6() { nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep "$G6"; }
served() { curl -s -m 5 $API/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
running() { curl -s -m 10 http://127.0.0.1:8600/api/status | $PY -I -c "import json,sys; print(' '.join(x.get('id','?') for x in json.load(sys.stdin).get('running_now') or []))" 2>/dev/null || echo "?"; }
alive() { local st; st=$(awk '/^State:/{print $2}' /proc/$1/status 2>/dev/null); [ -n "$st" ] && [ "$st" != Z ]; }
options() { local pid; pid=$(pgrep -f -a "vllm serve" | grep -- "--port 18000" | head -1 | cut -d' ' -f1); [ -n "$pid" ] && tr '\0' ' ' < /proc/$pid/cmdline | grep -oE -- '--(reasoning-parser|structured-outputs-config|default-chat-template-kwargs|trust-remote-code)( [^-][^ ]*)?' | tr '\n' ' '; }
empty6() {
  tmux kill-session -t vllm 2>/dev/null
  for i in $(seq 240); do [ -z "$(on6)" ] && return 0; sleep 1; done
  tell "GPU 6 still holds after 240 s: $(on6 | tr '\n' ' ')"; return 1
}
serve() {   # serve MODEL WAIT [ENV=VALUE ...]: GPU 6 emptied, MODEL started in tmux vllm by start_vllm036_one.sh; waits at most WAIT seconds
  local m=$1 w=$2 t0 r="" l0 mc; shift 2
  empty6 || return 1
  l0=$(wc -l < "$VLOG" 2>/dev/null || echo 0)
  tmux new-session -d -s vllm "bash -ic \"exec env $* ~/project/checks/model_trial/start_vllm036_one.sh $m 6\""
  t0=$(date +%s)
  while [ $(( $(date +%s) - t0 )) -lt $w ]; do r=$(served); [ -n "$r" ] && break; tmux has-session -t vllm 2>/dev/null || break; sleep 10; done
  [ -n "$r" ] || { tell "$m ${*:+($*) }DID NOT COME UP on GPU 6 ($(( $(date +%s) - t0 )) s; the server $(tmux has-session -t vllm 2>/dev/null && echo 'still loading' || echo 'had ended'))"; return 1; }
  mc=$(tail -n +$((l0 + 1)) "$VLOG" | grep -oE 'Maximum concurrency for [0-9,]+ tokens per request: [0-9.]+x' | tail -1 | grep -oE '[0-9.]+x$' | tr -d x)
  say "$m serving on GPU 6 after $(( $(date +%s) - t0 )) s: $r; options: $(options); requests of 131,072 at once: ${mc:-not in the log}"
}
lanes() {   # lanes MODEL: lanes.py in tmux lanes with the pairs' command and MODEL (inkling_pair.sh's own)
  tmux kill-session -t lanes 2>/dev/null
  tmux new-session -d -s lanes -c "$D" "$PY -I lanes.py long-cable-multi-flow long-cable-explore --mode both --first --model $1 --on both_agree"
  sleep 5; pgrep -f "lanes.py long-cable-multi-flow long-cable-explore --mode both --first --model $1" | head -1
}
fallback() {   # the operator's answer 3 (~00:05): after a failed start of A, B or C, ~21:58's fallback; ends the script
  tell "FAILED: $1. The fallback of ~21:58 (the operator's answer 3, 01-02 ~00:05): Qwen4 on GPU 6 again and its lanes"
  tmux kill-session -t lanes 2>/dev/null
  if [ "$(served)" = "$Q4 131072" ]; then say "Qwen4 is still serving"
  else serve $Q4 1800 || { sleep 60; serve $Q4 1800; } || { tell "FALLBACK FAILED: Qwen4 did not start on GPU 6 (twice): GPU 6 serves nothing. A person is needed"; exit 1; }
  fi
  local lp; lp=$(lanes $Q4); tell "lanes.py started again with Qwen4, the command of 20:47 (pid ${lp:-?})"
  exit 0
}
fresh() { local d=$1 i=2; while [ -e "$d" ]; do d=$1-$i; i=$((i + 1)); done; echo "$d"; }

gemma_test() {   # the fair test of Gemma 4 26B: 30 minutes at most from its start
  local g0 go left fpid rc
  g0=$(date +%s); go=$(fresh $LT/gemma-4-26b-a4b-it-mf30-2-0102); mkdir -p "$go"
  tell "Gemma 4 26B's fair test on GPU 6 (30 minutes at most; thinking on, the no-blanks option on): the three requests of trial-picture-mf30-2 into $go"
  ( $PY -I $L/send_calls.py pick trial-picture-mf30-2 --tree $TW --out "$go" && $PY -I $L/send_calls.py forms trial-picture-mf30-2 --tree $TW --out "$go" ) > "$go/forms.log" 2>&1 &
  fpid=$!
  serve $GEM 1500 THINK=1 NO_BLANKS=1 || { wait $fpid; tell "Gemma 4 26B's server did not come up: its test is skipped"; empty6; return 0; }
  wait $fpid; cut -c1-200 "$go/forms.log" >> "$LOG"
  left=$(( g0 + 1800 - $(date +%s) ))
  if [ $left -lt 60 ]; then tell "Gemma 4 26B: no time left of its 30 minutes for the requests"
  elif [ ! -s "$go/forms.json" ] || [ "$(cat "$go/forms.json")" = "{}" ]; then tell "Gemma 4 26B: no answer form was found for the requests: none sent"
  else
    timeout $left $PY -I $L/send_calls.py send "$go" --tree $TW --api $API > "$go/send.log" 2>&1; rc=$?
    [ $rc = 124 ] && say "Gemma 4 26B: its 30 minutes ended during the requests (the ones not done are not sent)"
    cut -c1-240 "$go/send.log" | tee -a "$LOG" >&2
    [ -s "$go/answers.jsonl" ] && (cd $MT && timeout 300 $VPY -I form_check_full.py "$go") 2>&1 | tail -4 | tee -a "$LOG" >&2
    $PY -I - "$go" >> "$LL" 2>&1 <<'EOF'
import json, sys
from pathlib import Path
go = Path(sys.argv[1])
res = json.loads((go / "results.json").read_text())["calls"] if (go / "results.json").is_file() else []
chk = json.loads((go / "form_check_full.json").read_text())["calls"] if (go / "form_check_full.json").is_file() else {}
picks = json.loads((go / "picks.json").read_text())["picks"]
for p in picks:
    k = f"{p['session']}/{p['n']}"
    r = next((x for x in res if x["call"] == k), None)
    if not r:
        print(f"GEMMA {k} ({p['why']}): not sent (the 30 minutes ended first)")
    elif r.get("error"):
        print(f"GEMMA {k} ({p['why']}): {r['error']}")
    else:
        v = chk.get(k)
        print(f"GEMMA {k} ({p['why']}): tokens read {r['read']}, thinking tokens {r['thinking_tokens']} (counted {r['thinking_tokens_counted']}), "
              f"written {r['written']}, ended {r['ended']}, {'VALID' if v == 'holds' else 'NOT valid: ' + str(v)}")
EOF
    grep '^GEMMA ' "$LL" | tail -3 | tee -a "$LOG" >&2
  fi
  empty6; tell "Gemma 4 26B's test done after $(( ($(date +%s) - g0) / 60 )) min; GPU 6 empty"
}

inkling_noblanks() {   # the operator's answer 2: Inkling with the no-blanks option, tested on its look test's three calls; else as it is now
  local io v=""
  io=$(fresh $LT/inkling-2-mini-noblanks-0102); mkdir -p "$io"
  cp $MT/qwen4-35b-a3b-fp8-r2/picks.json $MT/qwen4-35b-a3b-fp8-r2/forms.json "$io/"
  if serve $INK 1800 NO_BLANKS=1; then
    (cd $MT && REPLAY_API=$API timeout 3600 $PY -I replay_calls.py send "$io") 2>&1 | cut -c1-230 | tail -6 | tee -a "$LOG" >&2
    v=$( (cd $MT && timeout 300 $VPY -I form_check_full.py "$io") 2>&1 | tee -a "$LOG" | grep -oE '^valid [0-9]+ of [0-9]+' )
    if [ "$v" = "valid 3 of 3" ]; then tell "Inkling 2 Mini with the no-blanks option: $v on its look test's three calls ($io): A or B on it"; return 0; fi
    tell "Inkling 2 Mini with the no-blanks option: ${v:-no check}, not all three valid ($io): served as it is now (no option) for A or B"
  else
    tell "Inkling 2 Mini with the no-blanks option did not come up: served as it is now (no option) for A or B"
  fi
  serve $INK 1800
}

start_B() {
  tmux kill-session -t trial30i 2>/dev/null
  tmux new-session -d -s trial30i "TRIAL_API=$API TRIAL_MODEL=$INK TRIAL_MORE='--flows-per-server on' bash $L/trial30.sh trial-inkling-mf30-1:long-cable-multi-flow-30:trial30imf trial-inkling-ts30-1:long-cable-two-sites-30:trial30its; echo trial30 exited \$?; sleep 86400"
  local n=0; for i in $(seq 30); do n=$(grep -cE 'STARTED trial-inkling-(mf30|ts30)-1 ' $L/trial30.log); [ "$n" -ge 2 ] && break; sleep 10; done
  [ "$n" -ge 1 ] || return 1
  tell "B started ($n of 2): $(grep -E 'STARTED trial-inkling-(mf30|ts30)-1 ' $L/trial30.log | tail -2 | cut -c21- | tr '\n' ' ')"
  [ "$n" -ge 2 ] || tell "B: only $n of 2 started (see $L/trial30.log)"
}
start_C() {
  local n0 lp got=""; n0=$(wc -l < $P/checks/explore_sessions/started.jsonl)
  lp=$(lanes $INK); tell "C: lanes.py started for Inkling's second pair (pid ${lp:-?})"
  for i in $(seq 90); do
    got=$(tail -n +$((n0 + 1)) $P/checks/explore_sessions/started.jsonl | $PY -I -c "
import json, sys
rows = [json.loads(l) for l in sys.stdin if l.strip()]
ink = {r['brief']: r for r in rows if r.get('model') == '$INK' and r.get('brief') in ('long-cable-multi-flow', 'long-cable-explore')}
print(' '.join(f\"{r['sid']}:{r['pid']}\" for r in ink.values()) if len(ink) == 2 else '')" 2>/dev/null)
    [ -n "$got" ] && break; sleep 20
  done
  tmux kill-session -t lanes 2>/dev/null; [ -n "${lp:-}" ] && kill "$lp" 2>/dev/null
  [ -n "$got" ] || return 1
  tell "C started: $got (lanes.py stopped after both starts, so no third Inkling pair)"
}

tell "=== armed: after s229 and s230 (the operator, 01-02 ~00:00 and ~00:05): Gemma 4 26B's test, then A, B or C with Inkling 2 Mini on GPU 6"
for x in $PAIR; do pid=${x##*:}; while alive "$pid"; do sleep 30; done; say "${x%%:*} ended (pid $pid)"; done
for i in $(seq 120); do [ -z "$(running)" ] && break; sleep 10; done
[ -z "$(running)" ] && say "the page server lists no running session" || say "the page server still lists $(running) 20 min after the pair ended (their processes have ended): going on"
sleep 60
gemma_test
finding=$($PY -I $L/agreed_finding.py $TW trial-picture-mf30-2 trial-picture-ts30-2 2>>"$LOG" | tr '\n' ' ')
if [ -n "$finding" ]; then
  tell "an agreed finding in a long session on GPU 7: $finding: A or B, on Inkling 2 Mini with the no-blanks option if it passes its test"
  inkling_noblanks || fallback "Inkling 2 Mini did not come up on GPU 6 (with the option, nor as it is now)"
  if [ -f $L/S3_READY ] && [ -f $L/start_A.sh ]; then
    tell "DECISION A: S3 is ready (S3_READY, start_A.sh); Inkling's options: $(options)"
    bash $L/start_A.sh >> "$LOG" 2>&1 || fallback "A did not start (start_A.sh; see this log)"
  else
    tell "DECISION B: S3 is not ready; Inkling's options: $(options)"
    start_B || fallback "B did not start"
  fi
else
  tell "DECISION C: no agreed finding in either long session on GPU 7: Inkling 2 Mini served as for s229 and s230 (no option), a second pair"
  serve $INK 1800 || fallback "C: Inkling 2 Mini did not come up on GPU 6"
  start_C || fallback "C did not start within 30 min"
fi
tell "=== done"
