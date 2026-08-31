from __future__ import annotations

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download


def fetch_model(*, model_id: str, model_dir: Path) -> Path:
    snapshot_download(repo_id=model_id, local_dir=str(model_dir))
    if not (model_dir / "modules.json").is_file():
        raise RuntimeError(f"downloaded model is incomplete: {model_dir}")
    return model_dir


def fetch_model_main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--model-dir", required=True, type=Path)
    args = parser.parse_args()
    fetch_model(model_id=args.model_id, model_dir=args.model_dir)
