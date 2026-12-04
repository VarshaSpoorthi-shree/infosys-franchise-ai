#!/bin/sh
# Resolves AI_MODE (auto | full | lite | off) for this computer, then starts the web server (it starts the agent worker itself).
# gpu.py re-checks the hardware and steps DOWN (FULL -> LITE -> OFF) if the requested mode does not fit.
set -e
MODE=$(printf '%s' "${AI_MODE:-off}" | tr 'A-Z' 'a-z')
GPU="none"
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
  VRAM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -n1 | tr -dc '0-9')
  GPU="$(nvidia-smi --query-gpu=name --format=csv,noheader | head -n1), ${VRAM} MiB"
fi
RAM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$MODE" = "auto" ]; then
  if [ "$GPU" != "none" ] && [ "${VRAM:-0}" -ge 12000 ]; then MODE=full
  elif [ "$GPU" != "none" ] && [ "${VRAM:-0}" -ge 4000 ]; then MODE=lite
  elif [ "$GPU" = "none" ] && [ "$RAM_MB" -ge 16000 ]; then MODE=lite
  else MODE=off; fi
fi
case "$MODE" in full|lite|off) ;; *) echo "Unknown AI_MODE '$MODE', using off"; MODE=off ;; esac
if [ "$MODE" != "off" ] && ! python -c "import torch" >/dev/null 2>&1; then
  echo "AI_MODE=$MODE needs the AI packages, which this image does not have (build with docker-compose.gpu.yml). Using OFF."
  MODE=off
fi
export AI_MODE_RESOLVED="$MODE"
echo "=================================================================="
echo " FranchiseOps AI   AI mode: $(echo "$MODE" | tr 'a-z' 'A-Z')   GPU: $GPU   RAM: ${RAM_MB} MB"
[ "$MODE" = "off" ] && echo " Language model + translation: disabled (SQL, knowledge base and taught answers only)"
echo " Data: ${APP_DATA_DIR:-/data}      Open http://localhost:${PORT:-8000}"
echo "=================================================================="
cd /app
exec python -m uvicorn server:app --host 0.0.0.0 --port 8000 --log-level info --no-access-log
