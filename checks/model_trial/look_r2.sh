#!/bin/bash
# The model look again (the operator, 2026-12-31 ~09:00: "When round 2 (s217, s218) ends, do not start the next pair yet. First redo the model
# look for the two new models, at most 30 minutes each, then Flash-Next back and the pairs go on. - Qwen4-35B-A3B-FP8: start it so that the
# harness's requests are accepted [...]. Change only how the server is started, not the harness. - Muse-Glimmer-1.5-30B: [...] Send the same
# three calls with reasoning on. Say exactly what you changed.").
# Waits until both sessions' processes have ended (the pids given) and the model server is idle; then as look_c.sh: Flash-Next stopped, each
# model on GPU 6 by start_vllm036_one.sh (Qwen4 now with --trust-remote-code, the one change; Muse's line unchanged: its template already asks
# for its strongest reasoning, "Reasoning strength: 512", in the prompts of 05:21 as rendered), the three calls one at a time through
# replay_calls.py send into a new folder (<model>-r2, the first look's picks.json and forms.json; answers kept, missing fields and the size of
# the part before the answer recorded), at most 30 minutes from its start to the end of its replay; then Flash-Next back with boot.sh's exact
# line, and the pairs again: lanes.py in tmux lanes (--mode both --first --on both_agree), unless checks/two_sessions/STOP exists.
#     look_r2.sh PID1 PID2      (run in the background; about 60 minutes)
set -u
P=$HOME/project; T=$P/checks/model_trial; PY=$HOME/miniforge3/bin/python3; LOG=$T/look_r2.log; VLOG=$HOME/research/vllm036_18000.log
G6=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1; G7=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4
LIMIT=$((30 * 60))
say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }
on_gpus() { nvidia-smi --query-compute-apps=gpu_uuid,pid,used_memory --format=csv,noheader | grep -E "$G6|$G7"; }
served() { curl -s -m 5 http://127.0.0.1:18000/v1/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
alive() { local st; st=$(awk '/^State:/{print $2}' /proc/$1/status 2>/dev/null); [ -n "$st" ] && [ "$st" != Z ]; }
stop_server() {
  tmux kill-session -t vllm 2>/dev/null
  for i in $(seq 180); do [ -z "$(on_gpus)" ] && { say "GPUs 6 and 7 empty"; return 0; }; sleep 1; done
  say "GPUs 6 and 7 still hold after 180 s: $(on_gpus | tr '\n' ' ')"; return 1
}
look() {   # look MODEL FOLDER FIRST_FOLDER
  local model=$1 out=$T/$2 t0 ready="" l0 left rc
  mkdir -p "$out"; cp "$T/$3/picks.json" "$T/$3/forms.json" "$out/"
  t0=$(date +%s); l0=$(wc -l < "$VLOG" 2>/dev/null || echo 0)
  say "$model: starting on GPU 6 (vLLM 0.36.0, 131,072)"
  tmux new-session -d -s vllm "bash -ic \"exec $T/start_vllm036_one.sh $model 6\""
  while [ $(( $(date +%s) - t0 )) -lt $LIMIT ]; do
    ready=$(served); [ -n "$ready" ] && break
    tmux has-session -t vllm 2>/dev/null || break
    sleep 10
  done
  tail -n +$((l0 + 1)) "$VLOG" > "$out/server.log" 2>/dev/null
  grep -E '=== |KV cache size|Maximum concurrency|model weights took|Error|error:' "$out/server.log" | tail -6 | cut -c1-220 | sed 's/^/    /' | tee -a "$LOG"
  if [ -z "$ready" ]; then
    say "$model: DID NOT START: $(( ($(date +%s) - t0) / 60 )) min, the server $(tmux has-session -t vllm 2>/dev/null && echo 'still loading' || echo 'had ended')"
    stop_server; return 1
  fi
  say "$model: ready after $(( $(date +%s) - t0 )) s, serving: $ready"
  case "$ready" in *" 131072") ;; *) say "$model: DOES NOT HOLD the 131,072 window ($ready)"; stop_server; return 1 ;; esac
  left=$(( LIMIT - ($(date +%s) - t0) ))
  say "$model: the three calls, one at a time, at most $left s left"
  (cd $T && timeout $left $PY -I replay_calls.py send "$out") 2>&1 | cut -c1-230 | tee -a "$LOG"; rc=${PIPESTATUS[0]}
  tail -n +$((l0 + 1)) "$VLOG" > "$out/server.log" 2>/dev/null
  say "$model: replay exit $rc ($([ $rc = 124 ] && echo 'stopped at the 30 minutes' || echo ended)), $(( ($(date +%s) - t0) / 60 )) min from its start"
  stop_server
}
say "=== the look again (r2), waiting for pids $* to end"
for pid in "$@"; do while alive "$pid"; do sleep 20; done; done
say "both sessions' processes have ended"
sleep 60   # as the runner and lanes.py wait after an end
busy=$(curl -s -m 5 http://127.0.0.1:18000/metrics | grep -E '^vllm:num_requests_running\{' | awk '{s += $2} END {print s + 0}')
[ "$busy" = 0 ] || { say "the model server has $busy requests running: stopped, nothing changed"; exit 1; }
say "Flash-Next stopped (tmux vllm)"; stop_server || exit 1
look meta-models/Muse-Glimmer-1.5-30B muse-glimmer-1.5-30b-r2 muse-glimmer-1.5-30b
look Qwen/Qwen4-35B-A3B-FP8 qwen4-35b-a3b-fp8-r2 qwen4-35b-a3b-fp8
say "Flash-Next back with boot.sh's exact line"
t0=$(date +%s)
tmux new-session -d -s vllm "bash -ic \"exec $HOME/start_vllm.sh Qwen/Qwen3.8-Flash-Next-FP8\""
while [ $(( $(date +%s) - t0 )) -lt 1800 ]; do
  case "$(served)" in "Qwen/Qwen3.8-Flash-Next-FP8 131072") say "Flash-Next ready after $(( $(date +%s) - t0 )) s"; break ;; esac
  sleep 10
done
case "$(served)" in "Qwen/Qwen3.8-Flash-Next-FP8 131072") ;; *) say "=== FLASH-NEXT NOT READY after 30 min: no pair started"; exit 2 ;; esac
if [ -e $P/checks/two_sessions/STOP ]; then say "=== checks/two_sessions/STOP exists: no pair started"; exit 0; fi
tmux new-session -d -s lanes "cd $P && $PY -I checks/two_sessions/lanes.py long-cable-multi-flow long-cable-explore --mode both --first --on both_agree; echo lanes exited; sleep 86400"
sleep 90
say "the pairs again (tmux lanes): $(tail -2 $P/checks/two_sessions/lanes.log | tr '\n' ' ')"
say "=== the look again DONE"
