from __future__ import annotations

from typing import Protocol

import numpy as np
from sentence_transformers import SentenceTransformer

from .config import Settings


class Encoder(Protocol):
    def encode(
        self,
        texts: list[str],
        *,
        normalize_embeddings: bool,
        batch_size: int,
        show_progress_bar: bool,
    ): ...


class SentenceTransformerEncoder:
    def __init__(self, settings: Settings) -> None:
        if not settings.model_dir.is_dir():
            raise RuntimeError(f"embedding model directory is missing: {settings.model_dir}")
        self.model = SentenceTransformer(
            str(settings.model_dir),
            device=settings.device,
            trust_remote_code=True,
        )

    def encode(
        self,
        texts: list[str],
        *,
        normalize_embeddings: bool,
        batch_size: int,
        show_progress_bar: bool,
    ):
        return self.model.encode(
            texts,
            normalize_embeddings=normalize_embeddings,
            batch_size=batch_size,
            show_progress_bar=show_progress_bar,
        )


def vectors_from_result(value) -> list[list[float]]:
    vectors = np.asarray(value)
    if vectors.ndim != 2 or np.isnan(vectors).any():
        raise RuntimeError("embedding model returned invalid vectors")
    return vectors.tolist()
