#!/bin/bash
# C and D of the operator's message of 2026-12-30 ~23:15: "C. Then a first look at the two untested models: Muse-Glimmer-1.5-30B, then
# Qwen4-35B-A3B-FP8, each on one GPU with the 131,072 window, on the same three stored calls, through the same replay. [...] At most 45
# minutes a model: if one does not start or does not hold the window, stop it and report that. No harness change for it. No head test
# tonight. D. Flash-Next back with boot.sh's exact line."
# Flash-Next is stopped (tmux vllm: the model server; no session may run and the server must be idle); each model is served on GPU 6 by
# start_vllm036_one.sh and gets the three calls one at a time through replay_calls.py send (OUT = its folder: picks.json and forms.json of
# flash_next_head/off); 45 minutes from its start to the end of its replay, else it is stopped where it is. Then Flash-Next back with
# boot.sh's exact line, ready when /v1/models lists it. One log: look_c.log; each start's server log in its folder (server.log).
#     look_c.sh        (about 100 minutes; run in the background)
set -u
P=$HOME/project; T=$P/checks/model_trial; PY=$HOME/miniforge3/bin/python3; LOG=$T/look_c.log; VLOG=$HOME/research/vllm036_18000.log
G6=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1; G7=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4
say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }
on_gpus() { nvidia-smi --query-compute-apps=gpu_uuid,pid,used_memory --format=csv,noheader | grep -E "$G6|$G7"; }
served() { curl -s -m 5 http://127.0.0.1:18000/v1/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
stop_server() {
  tmux kill-session -t vllm 2>/dev/null
  for i in $(seq 180); do [ -z "$(on_gpus)" ] && { say "GPUs 6 and 7 empty"; return 0; }; sleep 1; done
  say "GPUs 6 and 7 still hold after 180 s: $(on_gpus | tr '\n' ' ')"; return 1
}
look() {   # look MODEL FOLDER
  local model=$1 out=$T/$2 t0 limit=$((45 * 60)) ready="" l0 left rc
  t0=$(date +%s); l0=$(wc -l < "$VLOG" 2>/dev/null || echo 0)
  say "$model: starting on GPU 6 (vLLM 0.36.0, 131,072)"
  tmux new-session -d -s vllm "bash -ic \"exec $T/start_vllm036_one.sh $model 6\""
  while [ $(( $(date +%s) - t0 )) -lt $limit ]; do
    ready=$(served); [ -n "$ready" ] && break
    tmux has-session -t vllm 2>/dev/null || break
    sleep 10
  done
  tail -n +$((l0 + 1)) "$VLOG" > "$out/server.log" 2>/dev/null
  grep -E 'KV cache size|Maximum concurrency|Available KV|model weights took|Error|error:' "$out/server.log" | tail -6 | cut -c1-220 | sed 's/^/    /' | tee -a "$LOG"
  if [ -z "$ready" ]; then
    say "$model: DID NOT START: $(( ($(date +%s) - t0) / 60 )) min, the server $(tmux has-session -t vllm 2>/dev/null && echo 'still loading' || echo 'had ended')"
    stop_server; return 1
  fi
  say "$model: ready after $(( $(date +%s) - t0 )) s, serving: $ready"
  case "$ready" in *" 131072") ;; *) say "$model: DOES NOT HOLD the 131,072 window ($ready)"; stop_server; return 1 ;; esac
  left=$(( limit - ($(date +%s) - t0) ))
  say "$model: the three calls, one at a time, at most $left s left"
  (cd $T && timeout $left $PY -I replay_calls.py send "$out") 2>&1 | cut -c1-230 | tee -a "$LOG"; rc=${PIPESTATUS[0]}
  say "$model: replay exit $rc ($([ $rc = 124 ] && echo 'stopped at the 45 minutes' || echo ended)), $(( ($(date +%s) - t0) / 60 )) min from its start"
  stop_server
}
say "=== C and D"
st=$(curl -s -m 5 http://127.0.0.1:8600/api/status | $PY -I -c "import json,sys; print(bool((json.load(sys.stdin).get('session') or {}).get('running')))")
[ "$st" = False ] || { say "a session runs: stopped"; exit 1; }
busy=$(curl -s -m 5 http://127.0.0.1:18000/metrics | grep -E '^vllm:num_requests_running\{' | awk '{s += $2} END {print s + 0}')
[ "$busy" = 0 ] || { say "the model server has $busy requests running: stopped"; exit 1; }
say "Flash-Next stopped (tmux vllm)"; stop_server || exit 1
look meta-models/Muse-Glimmer-1.5-30B muse-glimmer-1.5-30b
look Qwen/Qwen4-35B-A3B-FP8 qwen4-35b-a3b-fp8
say "D: Flash-Next back with boot.sh's exact line"
t0=$(date +%s)
tmux new-session -d -s vllm "bash -ic \"exec $HOME/start_vllm.sh Qwen/Qwen3.8-Flash-Next-FP8\""
while [ $(( $(date +%s) - t0 )) -lt 1800 ]; do
  case "$(served)" in "Qwen/Qwen3.8-Flash-Next-FP8 131072") say "D: Flash-Next ready after $(( $(date +%s) - t0 )) s"; break ;; esac
  sleep 10
done
case "$(served)" in "Qwen/Qwen3.8-Flash-Next-FP8 131072") say "=== C and D DONE" ;; *) say "=== D: FLASH-NEXT NOT READY after 30 min"; exit 2 ;; esac
