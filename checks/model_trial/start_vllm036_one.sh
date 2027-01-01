#!/usr/bin/env bash
# The first look at the two untested models (the operator, 2026-12-30 ~23:15, C: "each on one GPU with the 131,072 window ... No harness
# change for it. No head test tonight"): ~/research/tools/model_trial/start_vllm_one_131072.sh (the 27B's acceptance test) with vLLM 0.36.0
# (its own environment; 0.32.0 does not know these models) and each model's own reasoning parser in vLLM 0.36.0; no speed-up head.
#   tmux new-session -d -s vllm "bash -ic \"exec ~/project/checks/model_trial/start_vllm036_one.sh MODEL 6\""
set -euo pipefail
MODEL="${1:?usage: $0 <model> <gpu 6|7>}"
GPU="${2:?usage: $0 <model> <gpu 6|7>}"
PORT=18000
case "$GPU" in
  6) UUID=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1 ;;
  7) UUID=GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4 ;;
  *) echo "GPU must be 6 or 7 (0-5 are not mine)" >&2; exit 1 ;;
esac
# Qwen4 (2026-12-31, the operator: "start it so that the harness's requests are accepted ... Change only how the server is started"): its
# tokenizer is the checkpoint's own code (tokenization_qwen4.py, encoding_qwen4.py: auto_map), loaded only with --trust-remote-code; without
# it transformers gives a generic tokenizer and vLLM 0.36.0's qwen4 mode refuses every chat request ("requires native chat encoding").
EXTRA=()
case "$MODEL" in
  meta-models/Muse-Glimmer-1.5-30B) PARSER=muse_glimmer
    # MUSE_PARSER=plugin (12-31 ~20:00, round 6): the repaired plugin parser in place of muse_glimmer, as start_muse_try.sh plugin
    if [ "${MUSE_PARSER:-}" = plugin ]; then PARSER=muse_answer; EXTRA=(--reasoning-parser-plugin "$(cd "$(dirname "$0")" && pwd)/muse_answer_parser.py"); fi ;;
  Qwen/Qwen4-35B-A3B-FP8) PARSER=qwen4; EXTRA=(--trust-remote-code) ;;
  # Inkling-2-Mini (2027-01-01 ~21:35, the operator: "Inkling's first pair runs on GPU 6 after s227 and s228, by lanes, in place of another
  # Qwen4 pair"): served as for its look test of 01-01 (~/research/tools/looktest/start_look7.sh: its own parser, no --trust-remote-code)
  thinkingmachines/Inkling-2-Mini) PARSER=inkling ;;
  # Gemma 4 26B (2027-01-02 ~00:00, the operator: "a fair test of Gemma 4 26B on GPU 6 ... thinking on, the no-blanks option on"): its own
  # parser, as in its look tests on GPU 7 (~/research/tools/looktest/start_look7.sh)
  google/gemma-4-26B-A4B-it) PARSER=gemma4 ;;
  *) echo "only the untested models named here" >&2; exit 1 ;;
esac
# Two server options, each only when asked for (2027-01-02 ~00:00, the operator's GOs for the Gemma test and Inkling's no-blanks test);
# without them every model is served as before:
#   NO_BLANKS=1  the no-blanks option: the answer form's grammar leaves no room for blanks between its parts (as Qwen4 on GPU 7 since 01-01)
#   THINK=1      the chat template's enable_thinking true by default (as start_look7.sh THINK=1; a request's own value still wins)
[ "${NO_BLANKS:-}" = 1 ] && EXTRA+=(--structured-outputs-config '{"backend":"xgrammar","disable_any_whitespace":true}')
[ "${THINK:-}" = 1 ] && EXTRA+=(--default-chat-template-kwargs '{"enable_thinking": true}')
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export CUDA_VISIBLE_DEVICES=$UUID
export HF_HOME=/raid/grp_silbmark/chunguck.kim/hf_cache
export HF_HUB_OFFLINE=1
exec > >(tee -a "$HOME/research/vllm036_${PORT}.log") 2>&1
echo "=== $(date '+%F %T') starting vllm 0.36.0 serve $MODEL on GPU $GPU, port $PORT (model files: $HF_HOME) ${EXTRA[*]}"
exec /research/silbmark/chunguck.kim/venvs/vllm-0.36.0/bin/vllm serve "$MODEL" \
  --host 127.0.0.1 --port "$PORT" \
  --tensor-parallel-size 1 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --enable-prefix-caching \
  --reasoning-parser "$PARSER" \
  --language-model-only "${EXTRA[@]}"
