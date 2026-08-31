#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$project_dir"

skip_model=false
if [ "${1:-}" = "--skip-model" ]; then
  skip_model=true
fi

. venv/bin/activate
uv sync --extra test --active

setting() {
  venv/bin/python -c "from embedder.config import Settings; print(getattr(Settings.load(), '$1'))"
}

device=$(setting device)
case "$device" in
  cpu|mps|cuda) ;;
  *)
    echo "device must be one of: cpu, mps, cuda" >&2
    exit 2
    ;;
esac

case "$device" in
  cpu)
    if [ "$(uname -s)" = "Linux" ]; then
      uv pip install --python venv/bin/python --reinstall \
        --index-url https://download.pytorch.org/whl/cpu 'torch>=2.5,<3'
    fi
    ;;
  mps)
    if [ "$(uname -s)" != "Darwin" ]; then
      echo "device=mps requires native macOS" >&2
      exit 2
    fi
    ;;
  cuda)
    if [ "$(uname -s)" != "Linux" ]; then
      echo "device=cuda requires a Linux host with NVIDIA CUDA" >&2
      exit 2
    fi
    cuda_index=$(setting pytorch_cuda_index)
    uv pip install --python venv/bin/python --reinstall \
      --index-url "https://download.pytorch.org/whl/${cuda_index}" 'torch>=2.5,<3'
    ;;
esac

export SETUP_DEVICE="$device"
venv/bin/python - <<'PY'
import os
import sys

import torch

device = os.environ["SETUP_DEVICE"]
if device == "mps":
    assert sys.platform == "darwin" and torch.backends.mps.is_available(), "MPS is unavailable"
if device == "cuda":
    assert torch.cuda.is_available(), "CUDA is unavailable"
print(f"PyTorch {torch.__version__}: {device} setup is ready")
PY

model_dir=$(setting model_dir)
if [ "$skip_model" = false ] && [ ! -f "$model_dir/modules.json" ]; then
  echo "Downloading embedding model to $model_dir..."
  venv/bin/dzen-embedder-fetch-model \
    --model-id "$(setting model_id)" \
    --model-dir "$model_dir"
fi
