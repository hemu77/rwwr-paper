#!/usr/bin/env bash
# Invoke under the researcher's scheduler/wall-clock cap; no installs or downloads.
set -euo pipefail
if [[ $# != 3 ]]; then
  printf '%s\n' 'Usage: bash run_slot.sh /absolute/parent /absolute/identity.json /absolute/new-output'
  exit 2
fi
model="$1"
identity="$2"
result="$3"
[[ "$model" = /* && -d "$model" && "$identity" = /* && -f "$identity" && "$result" = /* && ! -e "$result" ]]
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export WANDB_DISABLED=true PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
# Set CUDA_VISIBLE_DEVICES to the assigned GPU before invoking, not an arbitrary GPU.
python selfcheck.py
python -m pip freeze
nvidia-smi --query-gpu=name,uuid,driver_version,memory.total,memory.used --format=csv
python run_feasibility.py run --model "$model" --identity "$identity" --out "$result" --minutes 90
