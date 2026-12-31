#!/bin/bash
# Round 6, step 1 (the operator, 2026-12-31 ~20:00: "Now, on GPU 7 and port 18001: Muse with the repaired plugin; replay the both-agree
# questions as you did for Qwen4. At least 15 of 16 usable answers is enough."). Muse served by start_muse_try.sh plugin (tmux muse7, GPU 7,
# port 18001), then Qwen4's 16 requests of 14:32 (round4/replay_q/requests.jsonl, copied unchanged) sent one at a time by
# checks/both_agree/replay_questions.py send with REPLAY_API on port 18001, at most 90 minutes; the table; the server stopped.
# GPU 6 and port 18000 are never touched.     muse_both_agree.sh   (in the background)
set -u
T=$HOME/project/checks/model_trial; PY=$HOME/miniforge3/bin/python3; LOG=$T/muse_both_agree.log; VLOG=$HOME/research/vllm036_18001.log
G7=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4; API=http://127.0.0.1:18001/v1; OUT=/research/silbmark/chunguck.kim/tools/round6/replay_q_muse
say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }
served() { curl -s -m 5 $API/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
stop7() {
  tmux kill-session -t muse7 2>/dev/null
  for i in $(seq 180); do nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$G7" || { say "GPU 7 empty"; return 0; }; sleep 1; done
  say "GPU 7 still holds after 180 s"; return 1
}
say "=== round 6 step 1: Muse (repaired plugin) answers the both-agree questions"
nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$G7" && { say "=== GPU 7 is not empty: not started"; exit 2; }
t0=$(date +%s); l0=$(wc -l < "$VLOG" 2>/dev/null || echo 0); ready=""
tmux new-session -d -s muse7 "bash -ic \"exec $T/start_muse_try.sh plugin\""
while [ $(( $(date +%s) - t0 )) -lt 1200 ]; do
  ready=$(served); [ -n "$ready" ] && break
  tmux has-session -t muse7 2>/dev/null || break
  sleep 10
done
tail -n +$((l0 + 1)) "$VLOG" > "$OUT/server.log" 2>/dev/null
[ -z "$ready" ] && { say "=== the server DID NOT START: $(grep -E 'Error' "$OUT/server.log" | tail -1 | cut -c1-300)"; stop7; exit 4; }
say "ready after $(( $(date +%s) - t0 )) s, serving: $ready; 16 requests, one at a time, at most 90 min"
(cd $HOME/project/checks/both_agree && REPLAY_API=$API timeout 5400 $PY -I replay_questions.py send "$OUT") 2>&1 | cut -c1-260 | tee -a "$LOG"; rc=${PIPESTATUS[0]}
tail -n +$((l0 + 1)) "$VLOG" > "$OUT/server.log" 2>/dev/null
say "send exit $rc"
stop7
(cd $HOME/project/checks/both_agree && $PY -I replay_questions.py table "$OUT") > "$OUT/table.txt" 2>&1
tail -3 "$OUT/table.txt" | tee -a "$LOG"
