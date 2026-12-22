#!/usr/bin/env bash
# Chạy trọn quy trình LoRA: sinh dữ liệu -> kiểm tra -> đo model gốc -> huấn luyện -> đo lại.
# Dùng:  bash lora/run_pipeline.sh [MODEL_MLX]
set -euo pipefail
cd "$(dirname "$0")/.."
MODEL="${1:-mlx-community/Qwen3-4B-Instruct-2507-4bit}"
ADAPTER="adapters/localqa-v2"
RUN="runs/$(date +%Y%m%d-%H%M%S)"
# Dùng môi trường .venv nếu có, để không cần "source .venv/bin/activate" trước.
if [ -x .venv/bin/python3 ]; then export PATH="$PWD/.venv/bin:$PATH"; fi
mkdir -p "$RUN"

python3 lora/build_dataset.py
python3 lora/validate_dataset.py lora/data
cp lora/data/manifest.json "$RUN/"

python3 lora/evaluate.py --model "$MODEL" --out "$RUN/base.json"
# Không trộn checkpoint của lần chạy cũ vào lần chạy mới.
if [ -d "$ADAPTER" ]; then mv "$ADAPTER" "$ADAPTER.prev-$(date +%Y%m%d-%H%M%S)"; fi
mlx_lm.lora -c lora/config.yaml --model "$MODEL" --adapter-path "$ADAPTER" 2>&1 | tee "$RUN/train.log"
python3 lora/evaluate.py --model "$MODEL" --adapter "$ADAPTER" --out "$RUN/lora.json" --show-failures
cp "$ADAPTER/adapter_config.json" "$RUN/"

echo "Kết quả lưu trong $RUN (base.json, lora.json, train.log, manifest.json)"
