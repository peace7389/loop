#!/bin/bash
# Round 2 of the operator's advance GO (12-31 ~00:00): "Round 2, by itself when round 1 ends: the same two questions and switches on a new
# model. [...] Serve it as in the look (one GPU, 131,072). If that leaves room for one session at a time, run long-cable-explore first,
# then long-cable-multi-flow. If its first session ends without a report, put Flash-Next back with boot.sh's exact line and go on with
# round 1's questions. After round 2: Flash-Next back the same way".
#   round2.sh start MODEL   no session may run and the model server must be idle: the server (tmux vllm) is stopped and MODEL served on GPU
#                           6 as in the look (start_vllm036_one.sh MODEL 6); it must list "MODEL 131072" within 45 minutes. vLLM's own
#                           "Maximum concurrency for 131,072 tokens per request" decides (my criterion, to confirm): 2.0 or more -> both
#                           sessions now, side by side; below -> long-cable-explore only. If MODEL is not served: Flash-Next back, exit 2.
#   round2.sh second MODEL  long-cable-multi-flow on MODEL (one at a time: after long-cable-explore has ended with a report).
#   round2.sh flashnext     no session may run: the server is stopped and Flash-Next started with boot.sh's exact line, ready within 30 min.
# Each start: checks/two_sessions/start_two.py BRIEF --on both_agree --model MODEL (it prints one line of JSON with sid and pid). One log:
# round2.log; the new server's start in round2_server_start.log.
set -u
P=$HOME/project; T=$P/checks/model_trial; PY=$HOME/miniforge3/bin/python3; LOG=$T/round2.log; VLOG=$HOME/research/vllm036_18000.log
G6=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1; G7=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4
FN="Qwen/Qwen3.8-Flash-Next-FP8"
say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }
on_gpus() { nvidia-smi --query-compute-apps=gpu_uuid,pid,used_memory --format=csv,noheader | grep -E "$G6|$G7"; }
served() { curl -s -m 5 http://127.0.0.1:18000/v1/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
stop_server() {
  tmux kill-session -t vllm 2>/dev/null
  for i in $(seq 180); do [ -z "$(on_gpus)" ] && { say "GPUs 6 and 7 empty"; return 0; }; sleep 1; done
  say "GPUs 6 and 7 still hold after 180 s: $(on_gpus | tr '\n' ' ')"; return 1
}
idle() {
  local run busy
  run=$(curl -s -m 10 http://127.0.0.1:8600/api/status | $PY -I -c "import json,sys; print(len(json.load(sys.stdin).get('running_now') or []))" 2>/dev/null)
  [ "$run" = 0 ] || { say "sessions running: '${run}' (or the page server did not answer): stopped"; return 1; }
  busy=$(curl -s -m 5 http://127.0.0.1:18000/metrics | grep -E '^vllm:num_requests_running\{' | awk '{s += $2} END {print s + 0}')
  [ "$busy" = 0 ] || { say "the model server has $busy requests running: stopped"; return 1; }
}
flashnext() {
  local t0
  say "Flash-Next back with boot.sh's exact line"
  stop_server || return 1
  t0=$(date +%s)
  tmux new-session -d -s vllm "bash -ic \"exec $HOME/start_vllm.sh $FN\""
  while [ $(( $(date +%s) - t0 )) -lt 1800 ]; do
    case "$(served)" in "$FN 131072") say "Flash-Next ready after $(( $(date +%s) - t0 )) s"; return 0 ;; esac
    sleep 10
  done
  say "FLASH-NEXT NOT READY after 30 min"; return 2
}
start_one() {   # start_one BRIEF MODEL
  local out rc
  out=$(cd "$P" && $PY -I checks/two_sessions/start_two.py "$1" --on both_agree --model "$2" 2>&1); rc=$?
  say "start_two.py $1 --on both_agree --model $2: exit $rc: $(echo "$out" | tail -2 | tr '\n' ' ' | cut -c1-400)"
  return $rc
}
case "${1:-}" in
  start)
    model=${2:?usage: round2.sh start MODEL}
    case "$model" in meta-models/Muse-Glimmer-1.5-30B|Qwen/Qwen4-35B-A3B-FP8) ;; *) say "not one of the two new models: $model"; exit 1 ;; esac
    idle || exit 1
    say "=== round 2 on $model"
    stop_server || exit 1
    t0=$(date +%s); l0=$(wc -l < "$VLOG" 2>/dev/null || echo 0); ready=""
    say "$model: starting on GPU 6 (vLLM 0.36.0, 131,072), as in the look"
    tmux new-session -d -s vllm "bash -ic \"exec $T/start_vllm036_one.sh $model 6\""
    while [ $(( $(date +%s) - t0 )) -lt 2700 ]; do
      ready=$(served); [ -n "$ready" ] && break
      tmux has-session -t vllm 2>/dev/null || break
      sleep 10
    done
    tail -n +$((l0 + 1)) "$VLOG" > "$T/round2_server_start.log" 2>/dev/null
    grep -E 'KV cache size|Maximum concurrency|model weights took' "$T/round2_server_start.log" | tail -4 | cut -c1-220 | sed 's/^/    /' | tee -a "$LOG"
    if [ "$ready" != "$model 131072" ]; then
      say "$model: NOT SERVED at 131,072 after $(( ($(date +%s) - t0) / 60 )) min ('$ready'): Flash-Next back, then round 1's questions"
      flashnext; exit 2
    fi
    mc=$(grep -oE 'Maximum concurrency for [0-9,]+ tokens per request: [0-9.]+x' "$T/round2_server_start.log" | tail -1 | grep -oE '[0-9.]+x$' | tr -d x)
    say "$model: ready after $(( $(date +%s) - t0 )) s; requests of 131,072 at once (vLLM): ${mc:-not found}"
    start_one long-cable-explore "$model" || exit 3
    if [ -n "$mc" ] && awk "BEGIN {exit !($mc >= 2.0)}"; then
      sleep 10
      start_one long-cable-multi-flow "$model" || exit 3
      say "round 2: both side by side"
    else
      say "round 2: one at a time; long-cable-multi-flow after long-cable-explore ends with a report (round2.sh second $model)"
    fi ;;
  second)
    model=${2:?usage: round2.sh second MODEL}
    [ "$(served)" = "$model 131072" ] || { say "the server does not serve $model at 131,072: stopped"; exit 1; }
    start_one long-cable-multi-flow "$model" || exit 3 ;;
  flashnext)
    idle || exit 1
    flashnext || exit 2 ;;
  *) echo "usage: round2.sh start MODEL | second MODEL | flashnext" >&2; exit 1 ;;
esac
