from __future__ import annotations

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download


SYSTEMD_UNIT = """[Unit]
Description=Dzen embedding service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User={user}
Group={group}
WorkingDirectory={working_directory}
Environment=DZEN_EMBEDDER_MODEL_ID={model_id}
Environment=DZEN_EMBEDDER_MODEL_DIR={model_dir}
Environment=CUDA_VISIBLE_DEVICES={cuda_visible_devices}
Environment=TOKENIZERS_PARALLELISM=false
ExecStart={python} -m dzen_embedder.app
Restart=always
RestartSec=5
TimeoutStopSec=90

[Install]
WantedBy=multi-user.target
"""


def fetch_model(*, model_id: str, model_dir: Path) -> Path:
    snapshot_download(repo_id=model_id, local_dir=str(model_dir))
    if not (model_dir / "modules.json").is_file():
        raise RuntimeError(f"downloaded model is incomplete: {model_dir}")
    return model_dir


def render_systemd_unit(**values: str) -> str:
    return SYSTEMD_UNIT.format(**values)


def fetch_model_main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--model-dir", required=True, type=Path)
    args = parser.parse_args()
    fetch_model(model_id=args.model_id, model_dir=args.model_dir)


def render_systemd_main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", required=True)
    parser.add_argument("--group", required=True)
    parser.add_argument("--working-directory", required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--cuda-visible-devices", default="0")
    args = parser.parse_args()
    print(render_systemd_unit(**vars(args)), end="")
