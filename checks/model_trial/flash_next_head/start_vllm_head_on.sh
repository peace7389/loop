#!/usr/bin/env bash
# Start the vLLM server for ADRS/OpenEvolve on ece-silbmark2. Run inside tmux 'vllm':
#   tmux new-session -d -s vllm "~/start_vllm.sh [model]"      (default model: Qwen/Qwen3.8-27B)
# GPUs 6 and 7 ONLY (0-5 belong to SLURM/other users), one copy split over both (tensor parallel 2),
# with the model's own draft head (MTP) where it has one: the fastest setup in the 2026-10-21 speed
# test (~/research/vllm_test/SUMMARY.md). Port 18000 (port 8000 is another user's vLLM).
set -euo pipefail
MODEL="${1:-Qwen/Qwen3.8-27B}"

export CUDA_DEVICE_ORDER=PCI_BUS_ID
# GPU UUIDs, not numbers (see start_ollama.sh)
export CUDA_VISIBLE_DEVICES=GPU-adb0116e-ca81-5076-2b61-2d9dab3692f1,GPU-2e4c1f1f-00b3-2a60-cbfe-c12abba5e5b4
# Model files: the copy on this server's local disk (fast to load) if it has this model, else the
# shared network drive (~/research, the originals; loading can take 15 min when the drive is busy)
LOCAL=/raid/grp_silbmark/chunguck.kim/hf_cache
if [[ -d "$LOCAL/hub/models--${MODEL//\//--}" ]]; then export HF_HOME="$LOCAL"; else export HF_HOME="$HOME/research/hf_cache"; fi
export HF_HUB_OFFLINE=1

# Qwen models: the qwen3 reasoning parser separates thinking from the answer, and Qwen3.8 has a draft head.
# gpt-oss needs neither (vLLM handles its reasoning format itself).
EXTRA=()
case "$MODEL" in
  Qwen/*) EXTRA+=(--reasoning-parser qwen3) ;;
esac
case "$MODEL" in
  # Flash-Next on A100: no FP8 code for experts split over both GPUs, so whole experts per GPU
  # (expert parallel); its cache has room for 213 requests at once, so at most 64 (2026-10-21 test).
  # The tool flags are for the coding agents on 18000 (Qwen Code): without them it cannot call tools.
  # Both names are served: the real one (what agentloop and bakeoff.sh ask for, and the metrics name)
  # plus the alias the coding agents' config already uses. Aliases are resolved by vLLM to one model.
  Qwen/Qwen3.8-Flash-Next*) EXTRA+=(--speculative-config '{"method":"mtp","num_speculative_tokens":3}' --enable-expert-parallel --max-num-seqs 64
                                    --enable-auto-tool-choice --tool-call-parser qwen3_coder
                                    --served-model-name "$MODEL" qwen-flash-next) ;;
  Qwen/Qwen3.8-*) EXTRA+=(--speculative-config '{"method":"mtp","num_speculative_tokens":3}') ;;
esac

exec > >(tee -a "$HOME/research/vllm.log") 2>&1
echo "=== $(date '+%F %T') starting vllm serve $MODEL (model files: $HF_HOME)"
exec "$HOME/research/venvs/vllm/bin/vllm" serve "$MODEL" \
  --host 127.0.0.1 --port 18000 \
  --tensor-parallel-size 2 \
  --language-model-only \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --enable-prefix-caching \
  "${EXTRA[@]}"
