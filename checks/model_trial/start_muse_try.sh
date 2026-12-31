#!/usr/bin/env bash
# Muse-Glimmer-1.5-30B's tries at keeping the answer form (the operator, 2026-12-31 ~14:20, B: "GPU 7, its own port: try them in that
# order, smallest change first, on the same three stored calls ... without touching A"). The look's server line (start_vllm036_one.sh, left
# as it is: A's Qwen4 runs from it on GPU 6, port 18000) on GPU 7, port 18001, with ONE change per try:
#   hf        --reasoning-parser hf instead of muse_glimmer (the checkpoint's own response_template decides where reasoning ends)
#   inreason  --structured-outputs-config '{"enable_in_reasoning": true}' added (the form applies from the first token)
#   noparser  --reasoning-parser left out (no reasoning phase: the form applies from the first token)
#   plugin    --reasoning-parser-plugin muse_answer_parser.py --reasoning-parser muse_answer (reasoning ends at the answer header to=user)
#   dflash    plugin + Muse's own drafter (the operator, 12-31 evening): --speculative-config
#             '{"method":"dflash","model":"meta-models/Muse-Glimmer-1.5-30B-assistant","num_speculative_tokens":15}'
#   dflashglimmer  vLLM's own muse_glimmer parser + the same drafter (the operator, 12-31 ~19:40, way 1: speed only)
#   dflashsite     dflash + the startup file muse_site/sitecustomize.py (PYTHONPATH and MUSE_ANSWER_PARSER for this server only), so
#                  the plugin's name is known in the engine before the drafter loads (way 2)
#   dflashglimmereager, dflashsiteeager   the same two with --enforce-eager added, nothing else changed (the operator, 12-31 ~20:00, C)
#   tmux new-session -d -s muse7 "bash -ic \"exec ~/project/checks/model_trial/start_muse_try.sh TRY\""
set -euo pipefail
TRY="${1:?usage: $0 hf|inreason|noparser|plugin|dflash|dflashglimmer|dflashsite|dflashglimmereager|dflashsiteeager}"
MODEL=meta-models/Muse-Glimmer-1.5-30B
PORT=18001
UUID=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4   # GPU 7
HERE=$(cd "$(dirname "$0")" && pwd)
PARSER=(--reasoning-parser muse_glimmer); EXTRA=()
SPEC='{"method":"dflash","model":"meta-models/Muse-Glimmer-1.5-30B-assistant","num_speculative_tokens":15}'
case "$TRY" in
  hf) PARSER=(--reasoning-parser hf) ;;
  inreason) EXTRA=(--structured-outputs-config '{"enable_in_reasoning": true}') ;;
  noparser) PARSER=() ;;
  plugin) PARSER=(--reasoning-parser-plugin "$HERE/muse_answer_parser.py" --reasoning-parser muse_answer) ;;
  dflash) PARSER=(--reasoning-parser-plugin "$HERE/muse_answer_parser.py" --reasoning-parser muse_answer)
          EXTRA=(--speculative-config '{"method":"dflash","model":"meta-models/Muse-Glimmer-1.5-30B-assistant","num_speculative_tokens":15}') ;;
  dflashglimmer) EXTRA=(--speculative-config "$SPEC") ;;
  dflashsite) PARSER=(--reasoning-parser-plugin "$HERE/muse_answer_parser.py" --reasoning-parser muse_answer)
          EXTRA=(--speculative-config "$SPEC")
          export PYTHONPATH="$HERE/muse_site" MUSE_ANSWER_PARSER="$HERE/muse_answer_parser.py" ;;
  dflashglimmereager) EXTRA=(--speculative-config "$SPEC" --enforce-eager) ;;
  dflashsiteeager) PARSER=(--reasoning-parser-plugin "$HERE/muse_answer_parser.py" --reasoning-parser muse_answer)
          EXTRA=(--speculative-config "$SPEC" --enforce-eager)
          export PYTHONPATH="$HERE/muse_site" MUSE_ANSWER_PARSER="$HERE/muse_answer_parser.py" ;;
  *) echo "unknown try: $TRY" >&2; exit 1 ;;
esac
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export CUDA_VISIBLE_DEVICES=$UUID
export HF_HOME=/raid/grp_silbmark/chunguck.kim/hf_cache
export HF_HUB_OFFLINE=1
exec > >(tee -a "$HOME/research/vllm036_${PORT}.log") 2>&1
echo "=== $(date '+%F %T') try $TRY: vllm 0.36.0 serve $MODEL on GPU 7, port $PORT: ${PARSER[*]} ${EXTRA[*]}${PYTHONPATH:+ (PYTHONPATH=$PYTHONPATH)}"
exec /research/silbmark/chunguck.kim/venvs/vllm-0.36.0/bin/vllm serve "$MODEL" \
  --host 127.0.0.1 --port "$PORT" \
  --tensor-parallel-size 1 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --enable-prefix-caching \
  "${PARSER[@]}" \
  --language-model-only "${EXTRA[@]}"
