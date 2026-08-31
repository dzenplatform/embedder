from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from aiohttp import web

from .config import Settings
from .runtime import Encoder, SentenceTransformerEncoder
from .scheduler import EmbeddingScheduler, Priority


def _parse_input(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
        return value
    raise web.HTTPBadRequest(text="input must be a string or non-empty array of strings")


async def embeddings(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict):
        raise web.HTTPBadRequest(text="request body must be an object")
    settings: Settings = request.app["settings"]
    if body.get("model") != settings.model_id:
        raise web.HTTPBadRequest(text="unknown embedding model")
    if body.get("encoding_format", "float") != "float":
        raise web.HTTPBadRequest(text="only encoding_format=float is supported")
    priority: Priority = "batch" if request.headers.get("X-Dzen-Embedding-Priority") == "batch" else "realtime"
    scheduler: EmbeddingScheduler = request.app["scheduler"]
    try:
        vectors = await scheduler.submit(_parse_input(body.get("input")), priority)
    except RuntimeError as exc:
        raise web.HTTPServiceUnavailable(text=str(exc)) from exc
    return web.json_response(
        {
            "object": "list",
            "data": [
                {"object": "embedding", "index": index, "embedding": vector}
                for index, vector in enumerate(vectors)
            ],
            "model": settings.model_id,
            "usage": {"prompt_tokens": 0, "total_tokens": 0},
        }
    )


async def live(_request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def ready(request: web.Request) -> web.Response:
    scheduler: EmbeddingScheduler = request.app["scheduler"]
    if scheduler.draining:
        raise web.HTTPServiceUnavailable(text="embedding service is draining")
    return web.json_response({"status": "ok", "queues": scheduler.queue_sizes})


async def startup(app: web.Application) -> None:
    scheduler: EmbeddingScheduler = app["scheduler"]
    app["scheduler_task"] = asyncio.create_task(scheduler.run())


async def cleanup(app: web.Application) -> None:
    scheduler: EmbeddingScheduler = app["scheduler"]
    scheduler.draining = True
    task: asyncio.Task[None] = app["scheduler_task"]
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


def create_app(settings: Settings, encoder: Encoder) -> web.Application:
    scheduler = EmbeddingScheduler(
        encoder,
        realtime_max_inputs=settings.realtime_batch_max_inputs,
        realtime_max_chars=settings.realtime_batch_max_chars,
        batch_max_inputs=settings.batch_max_inputs,
        batch_max_chars=settings.batch_max_chars,
    )
    app = web.Application()
    app["settings"] = settings
    app["scheduler"] = scheduler
    app.router.add_get("/live", live)
    app.router.add_get("/ready", ready)
    app.router.add_post("/v1/embeddings", embeddings)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app


def main() -> None:
    settings = Settings.from_env()
    web.run_app(
        create_app(settings, SentenceTransformerEncoder(settings)),
        host=settings.host,
        port=settings.port,
    )
