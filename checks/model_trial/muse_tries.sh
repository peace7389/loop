#!/bin/bash
# Muse-Glimmer-1.5-30B: keeping the answer form (the operator, 2026-12-31 ~14:20, B.2: "GPU 7, its own port: try them in that order,
# smallest change first, on the same three stored calls. Per try: valid or not, missing fields, size before the answer, speed. Stop at the
# first with three valid answers. At most four tries, 20 minutes each.").
# Each try: start_muse_try.sh TRY in tmux muse7 (GPU 7, port 18001; the one change listed there), then the three calls of the first look
# (its picks.json and forms.json) one at a time through replay_calls.py send with REPLAY_API=http://127.0.0.1:18001/v1, into
# muse-glimmer-1.5-30b-tN-TRY; at most 20 minutes for the three calls from the moment the server serves (its load time is written beside;
# decided for the operator, to confirm: this morning's load alone took 535 s); then the server stopped. After a try with three valid
# answers (results.json: valid true for all three) nothing more is tried. No try starts while checks/two_sessions/FALLBACK is there (A
# needs GPU 7 for Flash-Next); A's port 18000 and GPU 6 are never touched.
#     muse_tries.sh TRY [TRY ...]      (in the background; e.g. hf inreason noparser plugin)
set -u
T=$HOME/project/checks/model_trial; PY=$HOME/miniforge3/bin/python3; LOG=$T/muse_tries.log; VLOG=$HOME/research/vllm036_18001.log
G7=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4; API=http://127.0.0.1:18001/v1; FIRST=$T/muse-glimmer-1.5-30b
say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }
served() { curl -s -m 5 $API/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
stop7() {
  tmux kill-session -t muse7 2>/dev/null
  for i in $(seq 180); do nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$G7" || { say "GPU 7 empty"; return 0; }; sleep 1; done
  say "GPU 7 still holds after 180 s"; return 1
}
say "=== Muse's tries: $*"
n=0
for try in "$@"; do
  n=$((n + 1)); out=$T/muse-glimmer-1.5-30b-t$n-$try
  [ -e $HOME/project/checks/two_sessions/FALLBACK ] && { say "=== FALLBACK is there (A needs GPU 7): no more tries"; exit 3; }
  nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$G7" && { say "=== GPU 7 is not empty: try $n ($try) not started"; exit 2; }
  mkdir -p "$out"; cp "$FIRST/picks.json" "$FIRST/forms.json" "$out/"
  t0=$(date +%s); l0=$(wc -l < "$VLOG" 2>/dev/null || echo 0); ready=""
  say "try $n ($try): starting on GPU 7, port 18001"
  tmux new-session -d -s muse7 "bash -ic \"exec $T/start_muse_try.sh $try\""
  while [ $(( $(date +%s) - t0 )) -lt 2400 ]; do
    ready=$(served); [ -n "$ready" ] && break
    tmux has-session -t muse7 2>/dev/null || break
    sleep 10
  done
  tail -n +$((l0 + 1)) "$VLOG" > "$out/server.log" 2>/dev/null
  if [ -z "$ready" ]; then
    say "try $n ($try): DID NOT START ($(( ($(date +%s) - t0) / 60 )) min; $(grep -E 'Error|error:' "$out/server.log" | tail -1 | cut -c1-200))"
    stop7; continue
  fi
  load=$(( $(date +%s) - t0 ))
  say "try $n ($try): ready after $load s, serving: $ready; the three calls, one at a time, at most 20 min"
  (cd $T && REPLAY_API=$API timeout 1200 $PY -I replay_calls.py send "$out") 2>&1 | cut -c1-230 | tee -a "$LOG"; rc=${PIPESTATUS[0]}
  tail -n +$((l0 + 1)) "$VLOG" > "$out/server.log" 2>/dev/null
  echo "{\"try\": \"$try\", \"load_s\": $load, \"replay_exit\": $rc}" > "$out/try.json"
  say "try $n ($try): replay exit $rc ($([ $rc = 124 ] && echo 'stopped at the 20 minutes' || echo ended))"
  stop7
  /research/silbmark/chunguck.kim/venvs/vllm-0.36.0/bin/python -I $T/form_check_full.py "$out" 2>&1 | cut -c1-230 | tee -a "$LOG"
  valid=$($PY -I -c "import json; c=json.load(open('$out/form_check_full.json'))['calls']; print(sum(v == 'holds' for v in c.values()), len(c))" 2>/dev/null)
  say "try $n ($try): valid (the full check holds) $valid"
  [ "$valid" = "3 3" ] && { say "=== three valid answers with try $n ($try): nothing more tried"; exit 0; }
done
say "=== no try gave three valid answers"
