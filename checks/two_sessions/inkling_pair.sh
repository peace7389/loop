#!/bin/bash
# Inkling 2 Mini's first pair on GPU 6 (the operator, 2027-01-01 ~21:35 and ~21:36: "GPU 6: Inkling 2 Mini's first pair after s227 and
# s228, by lanes, in place of another Qwen4 pair"). Runs by itself in tmux inkpair, replacing the lanes.py that waited for s227/s228 (the same
# command is started again at the end), so no step waits on a person or on Claude's session:
#  1. waits until s227 and s228 have ended and the page server (8600) lists no session as running;
#  2. stops the Qwen4 server on GPU 6 (tmux vllm) and serves Inkling-2-Mini there, port 18000, as for its look test
#     (checks/model_trial/start_vllm036_one.sh thinkingmachines/Inkling-2-Mini 6); vLLM's "Maximum concurrency" under 2 = no pair;
#  3. the pair by lanes: lanes.py long-cable-multi-flow long-cable-explore --mode both --first --model thinkingmachines/Inkling-2-Mini
#     --on both_agree (the Qwen4 pairs' own command with the model changed); once both sessions are started, lanes.py is stopped, so that it
#     starts no second Inkling pair;
#  4. when both have ended and the page server lists neither as running: Inkling stopped, Qwen4 served again on GPU 6 exactly as before
#     (start_vllm036_one.sh Qwen/Qwen4-35B-A3B-FP8 6, tmux vllm), and lanes.py again with the Qwen4 command of 20:47 (tmux lanes).
# If a step fails (Inkling does not start, two full requests do not fit, the pair does not start within 30 min, the page server keeps listing a
# session), it falls back by itself (the operator, 01-01 ~21:58: "GPU 6 must not stand idle tonight"): Qwen4 served on GPU 6 again and its lanes
# restarted, said in lanes.log and its own log; a running Inkling session is waited for first (it uses the server).
#     checks/two_sessions/inkling_pair.sh          (in tmux inkpair; log checks/two_sessions/inkling_pair.log)
set -u
P=$HOME/project; D=$P/checks/two_sessions; LOG=$D/inkling_pair.log; LL=$D/lanes.log
PY=$HOME/miniforge3/bin/python3; API=http://127.0.0.1:18000/v1; VLOG=$HOME/research/vllm036_18000.log
G6=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1
INK=thinkingmachines/Inkling-2-Mini; Q4=Qwen/Qwen4-35B-A3B-FP8
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG" >&2; }   # to the log and stderr: stdout carries only what serve() returns
tell() { say "$*"; echo "$(date '+%F %T') inkling_pair.sh: $*" >> "$LL"; }
on6() { nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep "$G6"; }
served() { curl -s -m 5 $API/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
running() { curl -s -m 10 http://127.0.0.1:8600/api/status | $PY -I -c "import json,sys; print(' '.join(x.get('id','?') for x in json.load(sys.stdin).get('running_now') or []))" 2>/dev/null || echo "?"; }
alive() { local st; st=$(awk '/^State:/{print $2}' /proc/$1/status 2>/dev/null); [ -n "$st" ] && [ "$st" != Z ]; }
serve() {   # serve MODEL: GPU 6 emptied, MODEL started in tmux vllm as start_vllm036_one.sh starts it; prints "model window|requests at once"
  local m=$1 t0 r="" l0 mc
  tmux kill-session -t vllm 2>/dev/null
  for i in $(seq 240); do [ -z "$(on6)" ] && break; sleep 1; done
  [ -z "$(on6)" ] || { tell "GPU 6 still holds after 240 s: $(on6 | tr '\n' ' '): $m NOT started"; return 1; }
  l0=$(wc -l < "$VLOG" 2>/dev/null || echo 0)
  tmux new-session -d -s vllm "bash -ic \"exec ~/project/checks/model_trial/start_vllm036_one.sh $m 6\""
  t0=$(date +%s)
  while [ $(( $(date +%s) - t0 )) -lt 1800 ]; do r=$(served); [ -n "$r" ] && break; tmux has-session -t vllm 2>/dev/null || break; sleep 10; done
  [ -n "$r" ] || { tell "$m DID NOT START on GPU 6 ($(( $(date +%s) - t0 )) s)"; return 1; }
  mc=$(tail -n +$((l0 + 1)) "$VLOG" | grep -oE 'Maximum concurrency for [0-9,]+ tokens per request: [0-9.]+x' | tail -1 | grep -oE '[0-9.]+x$' | tr -d x)
  say "$m serving on GPU 6 after $(( $(date +%s) - t0 )) s: $r; requests of 131,072 at once: ${mc:-not in the log}"
  echo "$r|$mc"
}
fallback() {   # fallback WHY: Qwen4 on GPU 6 again and its lanes (the operator, ~21:58: GPU 6 must not stand idle tonight); ends the script
  tell "FALLBACK: $1. Qwen4 is served on GPU 6 again and its lanes restarted"
  tmux kill-session -t lanes 2>/dev/null
  for x in ${STARTED_INK:-}; do local pid=${x##*:}; while alive "$pid"; do sleep 30; done; say "${x%%:*} ended (pid $pid)"; done
  case "$(served)" in "$Q4 131072") say "Qwen4 is still serving" ;;
    *) local out=""; for t in 1 2; do out=$(serve $Q4) && break; sleep 60; done
       [ -n "$out" ] || { tell "FALLBACK FAILED: Qwen4 did not start on GPU 6 (twice): GPU 6 serves nothing. A person is needed"; exit 1; }
       tell "Qwen4 serving again: ${out%%|*}" ;;
  esac
  local lp; lp=$(lanes $Q4); tell "lanes.py started again with Qwen4, the command of 20:47 (pid ${lp:-?})"
  exit 0
}
lanes() {   # lanes MODEL: lanes.py in tmux lanes with the pairs' command and MODEL
  tmux kill-session -t lanes 2>/dev/null
  tmux new-session -d -s lanes -c "$D" "$PY -I lanes.py long-cable-multi-flow long-cable-explore --mode both --first --model $1 --on both_agree"
  sleep 5; pgrep -f "lanes.py long-cable-multi-flow long-cable-explore --mode both --first --model $1" | head -1
}

tell "=== armed: Inkling-2-Mini's first pair on GPU 6 after s227 and s228 (the operator, 01-01 ~21:35), then Qwen4 and its lanes again"
for sid in s227 s228; do
  pid=$($PY -I -c "import json; print(next(r['pid'] for r in reversed([json.loads(l) for l in open('$P/checks/explore_sessions/started.jsonl') if l.strip()]) if r.get('sid')=='$sid'))" 2>/dev/null)
  [ -n "$pid" ] || fallback "$sid is not in started.jsonl"
  while alive "$pid"; do sleep 30; done
  say "$sid ended (pid $pid)"
done
for i in $(seq 120); do [ -z "$(running)" ] && break; sleep 10; done
[ -z "$(running)" ] || fallback "the page server still lists a running session ($(running)) 20 min after s227 and s228 ended: no Inkling pair"
sleep 60   # as lanes.py and the runner wait after an end
tell "s227 and s228 have ended: stopping Qwen4 on GPU 6, starting Inkling-2-Mini"
out=$(serve $INK) || fallback "Inkling-2-Mini did not start on GPU 6"
r=${out%%|*}; MC=${out##*|}
case "$r" in "$INK 131072") ;; *) fallback "GPU 6 serves '$r', not $INK with 131,072" ;; esac
awk -v m="${MC:-0}" 'BEGIN { exit !(m >= 2) }' || fallback "two full requests do not fit GPU 6 with Inkling (requests of 131,072 at once: ${MC:-not in the log})"
n0=$(wc -l < $P/checks/explore_sessions/started.jsonl)
lp=$(lanes $INK); tell "lanes.py started for Inkling's pair (pid ${lp:-?})"
got=""
for i in $(seq 90); do
  got=$(tail -n +$((n0 + 1)) $P/checks/explore_sessions/started.jsonl | $PY -I -c "
import json, sys
rows = [json.loads(l) for l in sys.stdin if l.strip()]
ink = {r['brief']: r for r in rows if r.get('model') == '$INK' and r.get('brief') in ('long-cable-multi-flow', 'long-cable-explore')}
print(' '.join(f\"{r['sid']}:{r['pid']}\" for r in ink.values()) if len(ink) == 2 else '')" 2>/dev/null)
  [ -n "$got" ] && break; sleep 20
done
tmux kill-session -t lanes 2>/dev/null; [ -n "$lp" ] && kill "$lp" 2>/dev/null
if [ -z "$got" ]; then   # a session of the pair that did start is waited for (it uses the server), then the fallback
  STARTED_INK=$(tail -n +$((n0 + 1)) $P/checks/explore_sessions/started.jsonl | $PY -I -c "
import json, sys
print(' '.join(f\"{r['sid']}:{r['pid']}\" for r in (json.loads(l) for l in sys.stdin if l.strip()) if r.get('model') == '$INK'))" 2>/dev/null)
  fallback "Inkling's pair did not start within 30 min (started: ${STARTED_INK:-none}; lanes.py stopped, see lanes.log)"
fi
tell "Inkling's pair started: $got (lanes.py stopped after both starts, so no second Inkling pair)"
for x in $got; do
  sid=${x%%:*}; pid=${x##*:}
  while alive "$pid"; do sleep 30; done
  say "$sid ended (pid $pid)"
done
for i in $(seq 120); do [ -z "$(running)" ] && break; sleep 10; done
[ -z "$(running)" ] && say "the page server lists no running session" || say "the page server still lists $(running) 20 min after Inkling's pair ended (their processes have ended): Qwen4 comes back all the same"
sleep 60
tell "Inkling's pair has ended: stopping Inkling on GPU 6, starting Qwen4 again as before"
out=$(serve $Q4) || { sleep 60; out=$(serve $Q4); } || { tell "Qwen4 DID NOT START again on GPU 6 (twice): GPU 6 serves nothing, no lanes. A person is needed"; exit 1; }
tell "Qwen4 serving again: ${out%%|*}"
lp=$(lanes $Q4); tell "lanes.py started again with Qwen4, the command of 20:47 (pid ${lp:-?}): the 14-simulation Qwen4 pairs go on"
