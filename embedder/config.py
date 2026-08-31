from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    model_id: str
    model_dir: Path
    host: str
    port: int
    realtime_batch_max_inputs: int
    realtime_batch_max_chars: int
    batch_max_inputs: int
    batch_max_chars: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            model_id=os.environ.get("DZEN_EMBEDDER_MODEL_ID", "deepvk/USER-bge-m3"),
            model_dir=Path(os.environ.get("DZEN_EMBEDDER_MODEL_DIR", "models/embedder")),
            host=os.environ.get("DZEN_EMBEDDER_HOST", "127.0.0.1"),
            port=int(os.environ.get("DZEN_EMBEDDER_PORT", "8091")),
            realtime_batch_max_inputs=int(os.environ.get("DZEN_EMBEDDER_REALTIME_BATCH_MAX_INPUTS", "32")),
            realtime_batch_max_chars=int(os.environ.get("DZEN_EMBEDDER_REALTIME_BATCH_MAX_CHARS", "24000")),
            batch_max_inputs=int(os.environ.get("DZEN_EMBEDDER_BATCH_MAX_INPUTS", "8")),
            batch_max_chars=int(os.environ.get("DZEN_EMBEDDER_BATCH_MAX_CHARS", "12000")),
        )
