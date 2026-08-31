from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any, Literal

import yaml
from expandvars import expandvars
from pydantic import BaseModel, ConfigDict, Field, ValidationError as PydanticError


YamlLoader = yaml.CSafeLoader


class ValidationError(Exception):
    """Raised when the service configuration is invalid."""


def yaml_load(source: Any, loader: type[yaml.CSafeLoader] = YamlLoader) -> Any:
    """Load YAML with boolean-like scalar and ``!env`` support."""

    class Loader(loader):
        pass

    def str_to_bool(value: Any) -> Any:
        if isinstance(value, str):
            if value.lower() in ("true", "yes", "on", "1"):
                return True
            if value.lower() in ("false", "no", "off", "0"):
                return False
        return value

    def construct_yaml_str(instance: Loader, node: yaml.Node) -> Any:
        return str_to_bool(instance.construct_scalar(node))

    def construct_yaml_env(instance: Loader, node: yaml.Node) -> Any:
        return str_to_bool(expandvars(instance.construct_scalar(node)))

    Loader.add_constructor("tag:yaml.org,2002:str", construct_yaml_str)
    Loader.add_constructor("!env", construct_yaml_env)
    try:
        return yaml.load(source, Loader=Loader)  # nosec B506
    finally:
        if hasattr(source, "close"):
            source.close()


class Settings(BaseModel):
    """Typed runtime configuration for one embedding process."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model_id: str = Field(default="deepvk/USER-bge-m3", min_length=1)
    model_dir: Path = Path("models/user-bge-m3")
    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8091, ge=1, le=65535)
    realtime_batch_max_inputs: int = Field(default=32, ge=1)
    realtime_batch_max_chars: int = Field(default=24000, ge=1)
    batch_max_inputs: int = Field(default=8, ge=1)
    batch_max_chars: int = Field(default=12000, ge=1)
    request_timeout_seconds: float = Field(default=30, gt=0)
    dashboard_enabled: bool = False
    device: Literal["cpu", "mps", "cuda"] = "cpu"
    pytorch_cuda_index: str = "cu126"

    @classmethod
    def load(cls) -> "Settings":
        default_path = Path(__file__).with_name("config.yaml")
        local_path = default_path.parent.parent / "local.yaml"
        with default_path.open(encoding="utf-8") as source:
            config = yaml_load(source) or {}
        if local_path.exists():
            with local_path.open(encoding="utf-8") as source:
                config = _merge(config, yaml_load(source) or {})

        fields = set(cls.model_fields)
        for name, value in os.environ.items():
            field = name.lower()
            if field in fields:
                config[field] = yaml_load(io.StringIO(value))
        try:
            return cls.model_validate(config)
        except PydanticError as exc:
            lines = ["Config validation failed:"]
            for error in exc.errors():
                path = ".".join(str(part) for part in error["loc"]) or "<root>"
                lines.append(f"- {path}: {error['msg']}")
            raise ValidationError("\n".join(lines)) from exc


def _merge(defaults: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    result = defaults.copy()
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result
