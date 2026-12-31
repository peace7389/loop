#!/bin/bash
# Muse-Glimmer-1.5-30B's writing speed (the operator, 2026-12-31 evening: "GO. Muse speed, on GPU 7 and port 18001 only; do not touch Qwen4
# on GPU 6 or the harness. No session."): 1 the repaired muse_answer_parser.py (try "plugin"), 2 then the same plus Muse's own drafter
# (try "dflash"), each on the same three stored calls as muse_tries.sh (its picks.json and forms.json), one at a time through
# replay_calls.py send with REPLAY_API on port 18001, at most 20 minutes for the three calls from the moment the server serves; then the
# server's spec-decode counters kept (metrics.txt), the server stopped, the full form check. The drafter try runs only if the first gave
# three answers in their form (it uses the same parser). A server that does not start: its error line written, nothing more tried (3).
# No try starts while checks/two_sessions/FALLBACK is there; GPU 6 and port 18000 are never touched.
#     [CAP=seconds] muse_speed.sh [TRY ...]   (in the background; default: plugin dflash; folders speed1-plugin, speed2-dflash,
#                                             speed3-dflashglimmer, speed4-dflashsite)
# 12-31 ~19:40 the operator: way 1 (dflashglimmer, speed only: its form is not checked as a condition), then, if its server started,
# way 2 (dflashsite); a server that does not start stops everything (exit 4).
# 19:32 the first dflash start found no drafter: downloaded at a fixed revision, the cache had no refs/main, and the server runs offline
# (HF_HUB_OFFLINE=1); refs/main written (the same revision), its folder kept as muse-glimmer-1.5-30b-speed2-dflash-first-start.
set -u
T=$HOME/project/checks/model_trial; PY=$HOME/miniforge3/bin/python3; LOG=$T/muse_speed.log; VLOG=$HOME/research/vllm036_18001.log
CAP=${CAP:-1200}   # seconds for the three calls from the moment the server serves (12-31 ~19:40: 2700 for ways 1 and 2)
G7=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4; API=http://127.0.0.1:18001/v1; FIRST=$T/muse-glimmer-1.5-30b
say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }
served() { curl -s -m 5 $API/models | $PY -I -c "import json,sys; d=json.load(sys.stdin)['data'][0]; print(d['id'], d.get('max_model_len'))" 2>/dev/null; }
stop7() {
  tmux kill-session -t muse7 2>/dev/null
  for i in $(seq 180); do nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$G7" || { say "GPU 7 empty"; return 0; }; sleep 1; done
  say "GPU 7 still holds after 180 s"; return 1
}
say "=== Muse's speed: ${*:-plugin dflash}"
TRIES=("$@"); [ ${#TRIES[@]} -eq 0 ] && TRIES=(plugin dflash)
for try in "${TRIES[@]}"; do
  case $try in plugin) n=1 ;; dflash) n=2 ;; dflashglimmer) n=3 ;; dflashsite) n=4 ;; dflashglimmereager) n=5 ;; dflashsiteeager) n=6 ;; *) say "unknown try $try"; exit 1 ;; esac
  if [ "$try" = dflashsiteeager ]; then   # C (12-31 ~20:00): way 2 with the flag only if way 1 with the flag wrote faster than 26.4 tokens/s
    w1=$($PY -I -c "import json,sys; sys.path.insert(0,'$T'); from look_table import speeds; c=json.load(open('$T/muse-glimmer-1.5-30b-speed5-dflashglimmereager/results.json'))['calls']; r,w=speeds([x for x in c if not x.get('error')]); print(f'{w:.1f}' if w else 0)" 2>/dev/null || echo 0)
    if ! $PY -I -c "import sys; sys.exit(0 if float('${w1:-0}') > 26.4 else 1)"; then say "=== way 1 with --enforce-eager wrote ${w1:-?} tokens/s, not faster than 26.4: way 2 not run (the operator's C)"; exit 0; fi
    say "way 1 with --enforce-eager wrote $w1 tokens/s (> 26.4): way 2 with the same flag"
  fi
  out=$T/muse-glimmer-1.5-30b-speed$n-$try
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
    err=$(grep -E 'Error|error:|ERROR' "$out/server.log" | grep -v -i 'warn' | tail -1 | cut -c1-400)
    echo "$err" > "$out/error_line.txt"
    say "try $n ($try): DID NOT START ($(( ($(date +%s) - t0) / 60 )) min): $err"
    stop7; say "=== stopped (the operator's rule 3)"; exit 4
  fi
  load=$(( $(date +%s) - t0 ))
  say "try $n ($try): ready after $load s, serving: $ready; the three calls, one at a time, at most $((CAP / 60)) min"
  (cd $T && REPLAY_API=$API timeout $CAP $PY -I replay_calls.py send "$out") 2>&1 | cut -c1-230 | tee -a "$LOG"; rc=${PIPESTATUS[0]}
  curl -s -m 10 http://127.0.0.1:18001/metrics | grep -E '^vllm:(spec_decode|generation_tokens_total|request_decode_time_seconds_(sum|count))' > "$out/metrics.txt"
  tail -n +$((l0 + 1)) "$VLOG" > "$out/server.log" 2>/dev/null
  echo "{\"try\": \"$try\", \"load_s\": $load, \"replay_exit\": $rc}" > "$out/try.json"
  say "try $n ($try): replay exit $rc ($([ $rc = 124 ] && echo "stopped at the $((CAP / 60)) minutes" || echo ended))"
  stop7
  /research/silbmark/chunguck.kim/venvs/vllm-0.36.0/bin/python -I $T/form_check_full.py "$out" 2>&1 | cut -c1-230 | tee -a "$LOG"
  valid=$($PY -I -c "import json; c=json.load(open('$out/form_check_full.json'))['calls']; print(sum(v == 'holds' for v in c.values()), len(c))" 2>/dev/null)
  say "try $n ($try): valid (the full check holds) $valid"
  case $try in dflashglimmer|dflashglimmereager) continue ;; esac   # way 1: speed only (the operator: "I know the answers will not hold their form")
  [ "$valid" = "3 3" ] || { say "=== try $n ($try) did not give three answers in their form: nothing more tried"; exit 5; }
done
say "=== both tries done"
