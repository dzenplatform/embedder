from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Settings(BaseModel):
    """Typed runtime configuration for one embedding process."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model_id: str = Field(default="deepvk/USER-bge-m3", min_length=1)
    model_dir: Path = Path("models/embedder")
    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8091, ge=1, le=65535)
    realtime_batch_max_inputs: int = Field(default=32, ge=1)
    realtime_batch_max_chars: int = Field(default=24000, ge=1)
    batch_max_inputs: int = Field(default=8, ge=1)
    batch_max_chars: int = Field(default=12000, ge=1)
    dashboard_enabled: bool = False
    device: Literal["cpu", "mps", "cuda"] = "cpu"

    @classmethod
    def from_env(cls) -> "Settings":
        keys = {
            "model_id": "DZEN_EMBEDDER_MODEL_ID",
            "model_dir": "DZEN_EMBEDDER_MODEL_DIR",
            "host": "DZEN_EMBEDDER_HOST",
            "port": "DZEN_EMBEDDER_PORT",
            "realtime_batch_max_inputs": "DZEN_EMBEDDER_REALTIME_BATCH_MAX_INPUTS",
            "realtime_batch_max_chars": "DZEN_EMBEDDER_REALTIME_BATCH_MAX_CHARS",
            "batch_max_inputs": "DZEN_EMBEDDER_BATCH_MAX_INPUTS",
            "batch_max_chars": "DZEN_EMBEDDER_BATCH_MAX_CHARS",
            "dashboard_enabled": "DZEN_EMBEDDER_DASHBOARD_ENABLED",
            "device": "DZEN_EMBEDDER_DEVICE",
        }
        return cls.model_validate(
            {field: os.environ[name] for field, name in keys.items() if name in os.environ}
        )
